"""CropKit processing engine: crop images and videos to a region of interest (ROI), mask the outside,
downsample (size and frame rate) and save them in one common format.

Videos are processed by ffmpeg in a single pass; images by Pillow.
All ROI coordinates are in pixels of the ORIGINAL file (after rotation metadata is applied).
"""
from __future__ import annotations

import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageOps

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".mpg", ".mpeg", ".wmv", ".webm", ".mts", ".m2ts"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
SHAPES = ("circle", "rectangle", "square", "polygon", "full")
OUTPUT_SUFFIX_IGNORE = (".partial",)


# ============================================================================ ffmpeg
def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):   # Finder-started apps lack PATH
        if os.path.exists(p):
            return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


FFMPEG = find_ffmpeg()


def _need_ffmpeg():
    if not FFMPEG:
        raise RuntimeError("ffmpeg not found. Install it (Mac: `brew install ffmpeg`) or run "
                           "`pip install imageio-ffmpeg` in the app's environment.")


def ffmpeg_version() -> str:
    if not FFMPEG:
        return "not found"
    try:
        out = subprocess.run([FFMPEG, "-version"], capture_output=True, text=True).stdout
        return out.splitlines()[0] if out else "unknown"
    except Exception as e:
        return f"error: {e}"


def _no_window():
    """subprocess flags: never pop up a console window on Windows."""
    return {"creationflags": 0x08000000} if os.name == "nt" else {}


# ============================================================================ joined recordings
JOIN_SUFFIX = ".join"


class Joined:
    """A recording that was split into several files, used as ONE video (parts played one after the other).
    Behaves enough like a Path for the rest of CropKit: .name, .stem, .suffix, .parent, .stat()."""

    def __init__(self, name: str, parts, sub: str = ""):
        self.parts = [Path(p) for p in parts]
        self.label = name
        self.stem = name
        self.suffix = JOIN_SUFFIX
        self.name = name + JOIN_SUFFIX
        self.parent = self.parts[0].parent
        self.key = (sub.strip("/") + "/" if sub.strip("/") else "") + self.name   # 'day1/G12_joined.join'

    def __str__(self):
        return "join:" + "|".join(str(p) for p in self.parts)

    def stat(self):
        st = [p.stat() for p in self.parts]
        return SimpleNamespace(st_mtime=max(x.st_mtime for x in st), st_size=sum(x.st_size for x in st))

    def concat_list(self, folder: Path, tag: str | None = None) -> Path:
        """ffmpeg concat-demuxer list of the parts, in order."""
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / f"_join_{tag or self.stem}.txt"
        f.write_text("".join("file '" + str(p.resolve()).replace("'", "'\\''") + "'\n" for p in self.parts))
        return f


# names of split recordings: GoPro chapters (GX010123 = chapter 01 of recording 0123), numbered parts
# (clip_1, clip (2), clip-part3) and continuation words (clip_suite, clip_cont)
_GOPRO = re.compile(r"^(G[HXLP]?)(\d{2})(\d{4})$", re.I)
_WORD = re.compile(r"^(.*?)[ _.-]*(suite|seguito|cont|continued|continuation|bis|next)[ _.-]*(\d{1,3})?$", re.I)
_NUM = re.compile(r"^(.*?)[ _.-]*(?:part|pt|seg|segment|chapter|ch|p)?[ _.-]*\(?(\d{1,3})\)?$", re.I)


def _split_name(stem: str):
    """(base, order, strong): files with the same base may be parts of one recording; strong = clear evidence."""
    m = _GOPRO.match(stem)
    if m:
        return f"{m.group(1).upper()}{m.group(3)}", int(m.group(2)), True
    m = _WORD.match(stem)
    if m and m.group(1):
        return m.group(1), 1 + int(m.group(3) or 1), True
    m = _NUM.match(stem)
    if m and m.group(1) and not m.group(1)[-1:].isdigit():
        return m.group(1), int(m.group(2)), False
    return stem, 0, False


def _parse_time(s):
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def suggest_joins(videos, folder=None) -> list[dict]:
    """Guess which videos are parts of one split recording. Returns [{name, parts: [file names in order], why}].
    Only parts with the same size and frame rate are grouped; plain numbered names (mouse1, mouse2…) are only grouped
    when the recordings follow each other in time (to avoid joining different animals or sessions)."""
    groups: dict = {}
    names = [(Path(v), _split_name(Path(v).stem)) for v in videos]
    strong_bases = {b.lower().rstrip(" _.-") for _, (b, _, st) in names if st}
    for v, (base, order, strong) in names:
        if v.stem.lower().rstrip(" _.-") in strong_bases:   # "clip" next to "clip_suite": clip is part 1
            base, order, strong = v.stem, 1, True
        groups.setdefault((str(v.parent), base.lower().rstrip(" _.-"), v.suffix.lower()), []).append((order, v, strong, base))
    out = []
    for (_, key, _), items in groups.items():
        if len(items) < 2 or not any(o or st for o, _, st, _ in items):
            continue
        items.sort(key=lambda x: (x[0], x[1].name.lower()))
        infos = [media_info(v) for _, v, _, _ in items]
        if len({tuple(i["size"] or ()) for i in infos}) > 1 or len({round(i["fps"] or 0, 2) for i in infos}) > 1:
            continue
        strong = any(st for _, _, st, _ in items)
        why = "names" + (" (GoPro chapters)" if _GOPRO.match(items[0][1].stem) else "")
        times = [_parse_time(i.get("created")) for i in infos]
        if all(t is not None for t in times):
            order = sorted(range(len(items)), key=lambda k: times[k])
            if strong:
                items = [items[k] for k in order]
            else:   # numbered names: each part must start soon after the previous one ended (< 10 min gap)
                ok = all(0 <= times[order[k + 1]] - (times[order[k]] + (infos[order[k]]["duration"] or 0)) < 600
                         for k in range(len(order) - 1))
                if not ok:
                    continue
                items = [items[k] for k in order]
                why = "names and recording times"
        elif not strong:
            continue
        base = items[0][3].rstrip(" _.-") or items[0][1].stem
        out.append({"name": f"{base}_joined", "parts": [rel_key(folder, v) if folder else v.name for _, v, _, _ in items],
                    "why": why})
    return out


def load_joins(folder) -> list[dict]:
    p = Path(folder) / "joins.json"
    try:
        return json.loads(p.read_text()).get("groups", [])
    except Exception:
        return []


def save_joins(folder, groups: list[dict]):
    p = Path(folder) / "joins.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"groups": groups}, indent=2))
    os.replace(tmp, p)


def joined_problems(info_parts: list[dict]) -> list[str]:
    """Why these parts can't be joined into one video (different size / frame rate / codec)."""
    probs = []
    if len({tuple(i["size"] or ()) for i in info_parts}) > 1:
        probs.append("the parts have different picture sizes")
    if len({round(i["fps"] or 0, 2) for i in info_parts}) > 1:
        probs.append("the parts have different frame rates")
    if len({i["codec"] for i in info_parts}) > 1:
        probs.append("the parts use different video formats")
    return probs


# ============================================================================ files
def media_kind(path) -> str | None:
    if isinstance(path, Joined) or str(path).endswith(JOIN_SUFFIX):
        return "video"
    ext = Path(path).suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in IMAGE_EXTS:
        return "image"
    return None


def _is_media_file(p: Path) -> bool:
    return (p.is_file() and not p.name.startswith(".") and bool(media_kind(p))
            and not any(s in p.name for s in OUTPUT_SUFFIX_IGNORE))


def _skip_dir(d: Path, exclude) -> bool:
    """Folders never searched: hidden/private ones, CropKit's own result folders (they contain processing_params.json,
    or are the chosen output folder) and the notebook's DLC_ready."""
    if d.name.startswith((".", "_")) or d.name in ("DLC_ready", "__pycache__", "node_modules"):
        return True
    if (d / "processing_params.json").exists():
        return True
    try:
        rd = d.resolve()
        return any(rd == Path(e).resolve() for e in exclude)
    except OSError:
        return True


def list_media(folder, recursive=False, exclude=(), max_depth=6) -> list[Path]:
    """Videos and images of the folder; recursive: also those in its subfolders (not in result folders)."""
    folder = Path(folder)
    out = []
    def walk(d: Path, depth: int):
        try:
            entries = sorted(d.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            return
        for p in entries:
            if p.is_dir():
                if recursive and depth < max_depth and not p.is_symlink() and not _skip_dir(p, exclude):
                    walk(p, depth + 1)
            elif _is_media_file(p):
                out.append(p)
    walk(folder, 0)
    return sorted(out, key=lambda p: rel_key(folder, p).lower())


def rel_key(folder, p) -> str:
    """The name CropKit uses for a file: its path inside the chosen folder ('G12.MP4' or 'day1/G12.MP4')."""
    if isinstance(p, Joined):
        return p.key
    try:
        return Path(p).relative_to(folder).as_posix()
    except ValueError:
        return Path(p).name


def count_in_subfolders(folder, exclude=()) -> tuple[int, int]:
    """(media files in subfolders, number of subfolders with media) – to offer 'Include subfolders'."""
    folder = Path(folder)
    files = [p for p in list_media(folder, recursive=True, exclude=exclude) if p.parent != folder]
    return len(files), len({p.parent for p in files})


def flat_stem(key: str) -> str:
    """'day1/mouse 3/G12.MP4' -> 'day1_mouse 3_G12' (results of all subfolders in one folder, no name clashes)."""
    k = Path(key)
    return "_".join([*k.parent.parts, k.stem]) if k.parent.parts else k.stem


_INFO_CACHE: dict = {}


def video_info(path) -> dict:
    """Duration (s), fps, codec, pixel format and size (rotation applied) parsed from `ffmpeg -i`."""
    _need_ffmpeg()
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       errors="replace", **_no_window())
    txt = r.stderr
    dur = None
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if m:
        h, mi, s = m.groups()
        dur = int(h) * 3600 + int(mi) * 60 + float(s)
    fps = None
    m = re.search(r"Video:.*?(\d+(?:\.\d+)?)\s*fps", txt)
    if m:
        fps = float(m.group(1))
    codec = pix = None
    prof = re.search(r"Video:\s*\w+\s*\(([^)]*)\)", txt)
    profile = prof.group(1) if prof else ""
    m = re.search(r"Video:\s*(\w+)[^,]*,\s*(\w+)", txt)
    if m:
        codec, pix = m.groups()
    size = None
    m = re.search(r"Video:.*?,\s(\d{2,5})x(\d{2,5})", txt)
    if m:
        size = (int(m.group(1)), int(m.group(2)))
        if re.search(r"rotat\w*\D{0,20}-?(90|270)", txt):
            size = size[::-1]
    am = re.search(r"Stream #\d+:\d+.*?: Audio:\s*(\w+)", txt)
    has_audio = bool(am)
    acodec = am.group(1) if am else None
    m = re.search(r"creation_time\s*:\s*(\S+)", txt)
    st = re.search(r"Duration:.*?start:\s*(-?\d+(?:\.\d+)?)", txt)
    return {"kind": "video", "duration": dur, "fps": fps, "codec": codec, "pix_fmt": pix,
            "size": size, "audio": has_audio, "created": m.group(1) if m else None,
            "start": float(st.group(1)) if st else 0.0, "profile": profile, "acodec": acodec}


def media_info(path) -> dict:
    if not isinstance(path, Joined):
        path = Path(path)
    st = path.stat()
    key = (str(path), st.st_mtime, st.st_size)
    if key in _INFO_CACHE:
        return _INFO_CACHE[key]
    kind = media_kind(path)
    if isinstance(path, Joined):
        parts = [media_info(p) for p in path.parts]
        start, plist = 0.0, []
        for p, i in zip(path.parts, parts):
            plist.append({"name": p.name, "start": round(start, 3), "duration": i["duration"] or 0})
            start += i["duration"] or 0
        info = dict(parts[0], duration=start, parts=plist, audio=all(i["audio"] for i in parts),
                    problems=joined_problems(parts), joined=True)
    elif kind == "video":
        info = video_info(path)
        if not info["size"]:
            f = grab_frame(path, 0)
            info["size"] = (f.width, f.height)
    else:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            info = {"kind": "image", "size": im.size, "mode": im.mode, "format": im.format}
    info["bytes"] = st.st_size
    _INFO_CACHE[key] = info
    return info


# ============================================================================ frames
def grab_frame(path, t=0.0, width=None, fast=False, alpha=False) -> Image.Image:
    """One frame of a video (or the image itself) as a PIL image.
    width: scale to this width. fast=True: nearest keyframe at/before t (much faster, no exact time)."""
    if isinstance(path, Joined):   # time t of the joined recording -> the right part
        for p, part in zip(path.parts, media_info(path)["parts"]):
            if t < part["start"] + part["duration"] or p == path.parts[-1]:
                return grab_frame(p, max(t - part["start"], 0), width, fast, alpha)
    if media_kind(path) == "image":
        im = ImageOps.exif_transpose(Image.open(path))
        im = im.convert("RGBA" if alpha else "RGB")
        if width and im.width > width:
            im = im.resize((width, max(1, round(im.height * width / im.width))), Image.LANCZOS)
        return im
    _need_ffmpeg()

    def run(t, hw):
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error"]
        if hw:
            cmd += ["-hwaccel", "videotoolbox" if sys.platform == "darwin" else "auto"]
        if fast:
            cmd += ["-noaccurate_seek"]
        if alpha and str(path).lower().endswith(".webm"):
            cmd += ["-c:v", "libvpx-vp9"]       # the native VP9 decoder ignores transparency
        cmd += ["-ss", f"{max(t, 0):.3f}", "-i", str(path), "-an", "-frames:v", "1"]
        if width:
            cmd += ["-vf", f"scale={int(width)}:-2:flags={'fast_bilinear' if fast else 'bicubic'}"]
        cmd += ["-f", "image2pipe", "-vcodec", "png" if alpha else "bmp", "-"]
        return subprocess.run(cmd, capture_output=True, **_no_window())

    r = None
    for hw in ((True, False) if fast and not alpha else (False,)):
        r = run(t, hw)
        if r.stdout:
            break
    if not r.stdout:
        r = run(0, False)        # t past the end -> first frame
    if not r.stdout:
        raise RuntimeError(f"Could not read a frame from {Path(path).name}: {r.stderr.decode(errors='replace')[-300:]}")
    return Image.open(io.BytesIO(r.stdout)).convert("RGBA" if alpha else "RGB")


# ============================================================================ ROIs
def fit_circle(pts):
    """Least-squares circle through >=3 points. Returns cx, cy, r."""
    pts = np.asarray(pts, float)
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[x, y, np.ones_like(x)]
    c, *_ = np.linalg.lstsq(A, x ** 2 + y ** 2, rcond=None)
    cx, cy = c[0] / 2, c[1] / 2
    return float(cx), float(cy), float(math.sqrt(max(c[2] + cx ** 2 + cy ** 2, 0)))


# ---------------------------------------------------------------------------- orientation (turn / mirror)
# Per file: {"rot": 0|90|180|270 (clockwise), "flip": bool (mirror left-right, after turning)}. Applied FIRST (before the
# crop), so areas are drawn on – and stored for – the turned picture. Only whole-pixel rearrangements: nothing is lost.
def clean_orient(o) -> dict | None:
    if not o:
        return None
    rot = int(o.get("rot", 0)) % 360
    rot = rot if rot in (0, 90, 180, 270) else 0
    flip = bool(o.get("flip"))
    return None if (rot == 0 and not flip) else {"rot": rot, "flip": flip}


def oriented_size(size, o) -> tuple:
    W, H = size
    o = clean_orient(o)
    return (H, W) if o and o["rot"] in (90, 270) else (W, H)


def _orient_matrix(o, W, H):
    """3×3 matrix: original pixel coordinates -> oriented (W, H = original size)."""
    o = clean_orient(o) or {"rot": 0, "flip": False}
    r = o["rot"]
    if r == 90:
        M, W2 = np.array([[0, -1, H], [1, 0, 0], [0, 0, 1]], float), H
    elif r == 180:
        M, W2 = np.array([[-1, 0, W], [0, -1, H], [0, 0, 1]], float), W
    elif r == 270:
        M, W2 = np.array([[0, 1, 0], [-1, 0, W], [0, 0, 1]], float), H
    else:
        M, W2 = np.eye(3), W
    if o["flip"]:
        M = np.array([[-1, 0, W2], [0, 1, 0], [0, 0, 1]], float) @ M
    return M


def reorient_roi(roi, old, new, orig_size):
    """An area drawn on the picture turned as `old`, moved to the picture turned as `new` – it stays on the same
    content. orig_size = (W, H) of the file as filmed."""
    if not roi:
        return roi
    W, H = orig_size
    T = _orient_matrix(new, W, H) @ np.linalg.inv(_orient_matrix(old, W, H))
    def tp(x, y):
        v = T @ np.array([x, y, 1.0])
        return round(float(v[0]), 2), round(float(v[1]), 2)
    W2, H2 = oriented_size(orig_size, new)
    r = dict(roi, W=int(W2), H=int(H2))
    sh = roi.get("shape")
    if sh == "circle":
        r["cx"], r["cy"] = tp(roi["cx"], roi["cy"])
    elif sh in ("rectangle", "square"):
        (xa, ya), (xb, yb) = tp(roi["x0"], roi["y0"]), tp(roi["x1"], roi["y1"])
        r.update(x0=min(xa, xb), y0=min(ya, yb), x1=max(xa, xb), y1=max(ya, yb))
    elif sh == "polygon":
        r["pts"] = [list(tp(x, y)) for x, y in roi["pts"]]
    if roi.get("points"):                      # the clicked points (used to show/edit the shape again)
        r["points"] = [list(tp(x, y)) for x, y in roi["points"]]
    return r


def turn_orient(o, action):
    """New orientation after a button press as seen on screen: right / left (90°), flip (mirror), reset."""
    o = clean_orient(o) or {"rot": 0, "flip": False}
    if action == "reset":
        return None
    rot, flip = o["rot"], o["flip"]
    if action in ("right", "left"):
        step = 90 if action == "right" else -90
        rot = (rot - step if flip else rot + step) % 360   # mirrored: the picture turns the other way round
    elif action == "flip":
        flip = not flip
    else:
        raise ValueError("unknown turn " + str(action))
    return clean_orient({"rot": rot, "flip": flip})


def orient_image(im, o):
    o = clean_orient(o)
    if not o:
        return im
    T = Image.Transpose
    im = {90: lambda i: i.transpose(T.ROTATE_270), 180: lambda i: i.transpose(T.ROTATE_180),
          270: lambda i: i.transpose(T.ROTATE_90)}.get(o["rot"], lambda i: i)(im)
    return im.transpose(T.FLIP_LEFT_RIGHT) if o["flip"] else im


def orient_filters(o) -> list:
    o = clean_orient(o)
    if not o:
        return []
    f = {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}.get(o["rot"], [])
    return f + (["hflip"] if o["flip"] else [])


def orient_words(o) -> str:
    o = clean_orient(o)
    if not o:
        return "as filmed"
    w = {0: "", 90: "turned 90° right", 180: "turned upside down (180°)", 270: "turned 90° left"}[o["rot"]]
    return ", ".join(x for x in (w, "mirrored" if o["flip"] else "") if x)


def load_orient(folder) -> dict:
    try:
        return json.loads((Path(folder) / "orientation.json").read_text()).get("files", {})
    except Exception:
        return {}


def save_orient(folder, d: dict):
    p = Path(folder) / "orientation.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"files": {k: v for k, v in d.items() if clean_orient(v)}}, indent=2))
    os.replace(tmp, p)


def roi_from_points(shape, pts, W, H) -> dict | None:
    """ROI dict from clicked points (original pixels); None if there are not enough points."""
    pts = [(float(x), float(y)) for x, y in pts]
    if shape == "full":
        roi = {}
    elif shape == "circle" and len(pts) >= 3:
        cx, cy, r = fit_circle(pts)
        roi = dict(cx=cx, cy=cy, r=r)
    elif shape in ("rectangle", "square") and len(pts) >= 2:
        (xa, ya), (xb, yb) = pts[-2:]
        if shape == "square":
            side = max(abs(xb - xa), abs(yb - ya))
            xb = xa + side * (1 if xb >= xa else -1)
            yb = ya + side * (1 if yb >= ya else -1)
        roi = dict(x0=min(xa, xb), y0=min(ya, yb), x1=max(xa, xb), y1=max(ya, yb))
    elif shape == "polygon" and len(pts) >= 3:
        roi = dict(pts=[[round(x, 2), round(y, 2)] for x, y in pts])
    else:
        return None
    roi = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in roi.items()}
    return dict(shape=shape, **roi, W=int(W), H=int(H))


def normalize_roi(roi: dict) -> dict:
    roi = dict(roi)
    roi.setdefault("shape", "circle")           # notebook circles.json had no shape
    if roi["shape"] not in SHAPES:
        raise ValueError(f"unknown shape {roi['shape']}")
    return roi


def roi_bbox(roi):
    s = roi["shape"]
    if s == "full":
        return 0.0, 0.0, float(roi["W"]), float(roi["H"])
    if s == "circle":
        return roi["cx"] - roi["r"], roi["cy"] - roi["r"], roi["cx"] + roi["r"], roi["cy"] + roi["r"]
    if s in ("rectangle", "square"):
        return roi["x0"], roi["y0"], roi["x1"], roi["y1"]
    a = np.array(roi["pts"], float)
    return a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()


def even(n) -> int:
    n = int(round(n))
    return n if n % 2 == 0 else n + 1


def crop_box(roi):
    """Crop rectangle in original pixels (even size/offsets): (x0, y0, w, h); x0/y0 may be < 0."""
    if roi["shape"] == "full":
        W, H = roi["W"], roi["H"]
        return 0, 0, W - W % 2, H - H % 2
    bx0, by0, bx1, by1 = roi_bbox(roi)
    if roi["shape"] == "circle":
        D = even(2 * roi["r"])
        x0, y0, w, h = int(round(roi["cx"] - D / 2)), int(round(roi["cy"] - D / 2)), D, D
    else:
        x0, y0 = int(math.floor(bx0)), int(math.floor(by0))
        w, h = even(bx1 - x0), even(by1 - y0)
    return x0 - x0 % 2, y0 - y0 % 2, max(w, 2), max(h, 2)


def load_rois(folder) -> dict:
    """{file name: roi} from <folder>/rois.json (also reads the notebook's DLC_ready/circles.json)."""
    folder = Path(folder)
    for p in (folder / "rois.json", folder / "DLC_ready" / "rois.json", folder / "DLC_ready" / "circles.json"):
        if p.exists():
            try:
                data = json.loads(p.read_text())
                return {k: normalize_roi(v) for k, v in data.items()}
            except Exception:
                continue
    return {}


def save_rois(folder, rois: dict):
    p = Path(folder) / "rois.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rois, indent=2))
    os.replace(tmp, p)


# ---------------------------------------------------------------------------- time windows (cut in time)
def load_cuts(folder) -> dict:
    """{video name: [[start_s, end_s], …]} from <folder>/cuts.json – the parts of each video to keep."""
    try:
        return json.loads((Path(folder) / "cuts.json").read_text()).get("files", {})
    except Exception:
        return {}


def save_cuts(folder, cuts: dict):
    p = Path(folder) / "cuts.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"files": {k: v for k, v in cuts.items() if v}}, indent=2))
    os.replace(tmp, p)


def clean_windows(windows, duration=None) -> list:
    """Sorted, non-overlapping [start, end] windows (seconds, ms precision) inside 0…duration."""
    out = []
    for w in windows or []:
        try:
            a, b = sorted(float(x) for x in w[:2])
        except (TypeError, ValueError):
            continue
        a = max(a, 0.0)
        if duration:
            b = min(b, float(duration))
        if b - a >= 0.005:          # at least one frame
            out.append([round(a, 3), round(b, 3)])
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def time_label(t: float) -> str:
    """12.5 -> '00m12.5s', 3725 -> '1h02m05s' (for file names)."""
    t = round(t, 1)
    h, rem = divmod(t, 3600)
    m, sec = divmod(rem, 60)
    sec_s = f"{sec:04.1f}".rstrip("0").rstrip(".") if sec % 1 else f"{int(sec):02d}"
    if len(sec_s.split(".")[0]) < 2:
        sec_s = "0" + sec_s
    return (f"{int(h)}h" if h else "") + f"{int(m):02d}m{sec_s}s"


def window_suffix(w) -> str:
    return f"_{time_label(w[0])}-{time_label(w[1])}"


# ============================================================================ sizes & masks
# ---------------------------------------------------------------------------- how pixels are resampled
# The same method for images and videos, so results are comparable:
#   shrinking  -> "area" averaging: each new pixel is the plain average of the original pixels it covers
#                 (no sharpening, no added detail, no aliasing)
#   enlarging  -> bicubic interpolation: new pixels are estimated from the 4 x 4 nearest original pixels
def resample_method(src_wh, dst_wh) -> str:
    """'area' when the picture gets smaller (or stays the same size), 'bicubic' when it gets bigger."""
    return "area" if dst_wh[0] * dst_wh[1] <= src_wh[0] * src_wh[1] else "bicubic"


def _even_floor(x) -> int:
    return max(2, int(x) // 2 * 2)


def _even_ceil(x) -> int:
    n = int(math.ceil(x - 1e-9))
    return max(2, n + n % 2)


def plan_outputs(rois: dict, names, opts: dict) -> dict:
    """How each file is resized and framed. Returns {name: {"size": (w, h), "post": (w, h) | None,
    "canvas": (w, h) | None}}:
      size   – the crop is scaled to this size (the mask is drawn at this size)
      post   – then the centre is cut to this size ("exact size: fill")
      canvas – then it is centred on a frame of this size, the rest = background

    opts: resize (bool), resize_mode "fit" | "exact" | "percent", out_w, out_h, percent,
          exact_fit "pad" | "fill" | "stretch", allow_upscale (bool), scale_mode "fit" | "same_scale",
          uniform (bool: all outputs the same frame size)."""
    boxes = {n: tuple(crop_box(rois[n])[2:]) for n in names}
    if not boxes:
        return {}
    OW, OH = int(opts.get("out_w", 720)), int(opts.get("out_h", 720))
    OW, OH = OW - OW % 2, OH - OH % 2
    mode = opts.get("resize_mode", "fit") if opts.get("resize", True) else "none"
    plan = {}
    if mode == "none":
        for n, (w, h) in boxes.items():
            plan[n] = dict(size=(w, h), post=None)
    elif mode == "percent":
        k = max(float(opts.get("percent", 50)), 1) / 100
        for n, (w, h) in boxes.items():
            plan[n] = dict(size=(_even_floor(w * k), _even_floor(h * k)), post=None)
    elif mode == "exact":
        how = opts.get("exact_fit", "pad")
        for n, (w, h) in boxes.items():
            if how == "stretch":
                plan[n] = dict(size=(OW, OH), post=None)
            elif how == "fill":
                k = max(OW / w, OH / h)
                plan[n] = dict(size=(max(_even_ceil(w * k), OW), max(_even_ceil(h * k), OH)), post=(OW, OH))
            else:
                k = min(OW / w, OH / h)
                plan[n] = dict(size=(min(_even_floor(w * k), OW), min(_even_floor(h * k), OH)), post=None)
    else:  # fit inside OW x OH
        fit = {n: min(OW / w, OH / h) for n, (w, h) in boxes.items()}
        if not opts.get("allow_upscale", False):
            fit = {n: min(k, 1.0) for n, k in fit.items()}
        if opts.get("scale_mode") == "same_scale":
            kk = min(fit.values())
            fit = {n: kk for n in names}
        for n, (w, h) in boxes.items():
            plan[n] = dict(size=(min(_even_floor(w * fit[n] + 1e-6), OW), min(_even_floor(h * fit[n] + 1e-6), OH)), post=None)
    # frame size
    if mode == "exact":
        canvas = (OW, OH)
    elif opts.get("uniform"):
        if mode == "fit":
            canvas = (OW, OH)
        else:
            canvas = (max(p["size"][0] for p in plan.values()), max(p["size"][1] for p in plan.values()))
    else:
        canvas = None
    for p in plan.values():
        final = p["post"] or p["size"]
        p["canvas"] = canvas if canvas and tuple(canvas) != tuple(final) else None
    return plan


def plan_sizes(rois: dict, names, out_w, out_h, size_mode="box", scale_mode="fit"):
    """Older API (kept for scripts): size of each ROI fitted into out_w x out_h, or original size."""
    plan = plan_outputs(rois, names, dict(resize=size_mode != "original", resize_mode="fit", out_w=out_w,
                                          out_h=out_h, scale_mode=scale_mode, allow_upscale=True))
    return {n: p["size"] for n, p in plan.items()}


def parse_color(c: str):
    return ImageColor.getrgb(c)[:3]


def roi_inside_mask(roi, size, clip_frame=True) -> Image.Image | None:
    """Grayscale mask at the output ROI size: 255 inside the ROI, 0 outside (anti-aliased).
    With clip_frame, parts of the ROI beyond the camera image are 0 too.
    None if nothing needs masking (rectangular ROI fully inside the frame)."""
    sw, sh = size
    x0, y0, w, h = crop_box(roi)
    W, H = roi["W"], roi["H"]
    off_frame = clip_frame and (x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H)
    if roi["shape"] in ("rectangle", "square", "full") and not off_frame:
        return None
    ss = 4
    kx, ky = sw / w * ss, sh / h * ss
    m = Image.new("L", (sw * ss, sh * ss), 0)
    d = ImageDraw.Draw(m)
    if roi["shape"] == "circle":
        cx, cy, r = (roi["cx"] - x0) * kx, (roi["cy"] - y0) * ky, roi["r"]
        d.ellipse([cx - r * kx, cy - r * ky, cx + r * kx, cy + r * ky], fill=255)
    elif roi["shape"] == "polygon":
        d.polygon([((x - x0) * kx, (y - y0) * ky) for x, y in roi["pts"]], fill=255)
    else:
        d.rectangle([0, 0, sw * ss, sh * ss], fill=255)
    if off_frame:
        valid = Image.new("L", m.size, 0)
        ImageDraw.Draw(valid).rectangle([-x0 * kx, -y0 * ky, (W - x0) * kx - 1, (H - y0) * ky - 1], fill=255)
        m = ImageChops.darker(m, valid)
    return m.resize((sw, sh), Image.LANCZOS)


# ============================================================================ output naming
# ---------------------------------------------------------------------------- video file types
# id -> (extension, video codec, name, what it's for)
VIDEO_FORMATS = {
    "mp4": (".mp4", "h264", "MP4 · H.264", "plays everywhere – computers, phones, PowerPoint, DeepLabCut"),
    "mp4_hevc": (".mp4", "hevc", "MP4 · H.265 (HEVC)", "about half the size of H.264 at the same quality; needs newer devices"),
    "mov": (".mov", "h264", "MOV · H.264", "Apple QuickTime / Final Cut; same pictures as MP4"),
    "mov_prores": (".mov", "prores", "MOV · ProRes 422 HQ", "for video editing: practically lossless, very big files"),
    "mkv": (".mkv", "h264", "MKV · H.264", "open format (VLC…); not for PowerPoint"),
    "mkv_ffv1": (".mkv", "ffv1", "MKV · FFV1 lossless", "every pixel kept exactly – huge files, for archiving or analysis"),
    "webm": (".webm", "vp9", "WebM · VP9", "for web pages"),
    "avi": (".avi", "mjpeg", "AVI · Motion JPEG", "for old programs; big files"),
    "same": (None, None, "Same type as the original", "keeps each file's type (MOV stays MOV…)"),
}
# which video codecs each file type can hold (to copy without re-compressing)
CONTAINER_CODECS = {".mp4": {"h264", "hevc", "mpeg4", "av1"}, ".m4v": {"h264", "hevc", "mpeg4"},
                    ".mov": {"h264", "hevc", "prores", "mjpeg", "mpeg4"}, ".webm": {"vp8", "vp9", "av1"},
                    ".avi": {"mjpeg", "mpeg4", "h264", "rawvideo"},
                    ".mkv": {"h264", "hevc", "prores", "mjpeg", "mpeg4", "ffv1", "vp8", "vp9", "av1", "rawvideo"}}
ENCODERS = {"h264": "libx264", "hevc": "libx265", "prores": "prores_ks", "ffv1": "ffv1", "vp9": "libvpx-vp9",
            "mjpeg": "mjpeg"}
CODEC_NAMES = {"h264": "H.264", "hevc": "H.265/HEVC", "prores": "ProRes", "ffv1": "FFV1 (lossless)", "vp9": "VP9",
               "vp8": "VP8", "mjpeg": "Motion JPEG", "mpeg4": "MPEG-4", "av1": "AV1", "rawvideo": "uncompressed"}
_ENC: list = []


def available_encoders() -> set:
    """The encoders this ffmpeg has (some builds lack libx265 or libvpx)."""
    if not _ENC:
        try:
            out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20,
                                 **_no_window()).stdout
            _ENC.append({m for m in re.findall(r"^\s*[VAS][\w.]{5}\s+(\S+)", out, re.M)})
        except Exception:  # noqa: BLE001
            _ENC.append({"libx264"})
    return _ENC[0]


def format_available(fid: str) -> bool:
    c = VIDEO_FORMATS.get(fid, (None, None))[1]
    return c is None or ENCODERS[c] in available_encoders()


def video_target(fmt: str, src) -> tuple:
    """(extension, video codec) of the result for this source and chosen file type."""
    if isinstance(src, Joined):
        src_ext = src.parts[0].suffix.lower()
    else:
        src_ext = Path(src).suffix.lower()
    if fmt == "same" or fmt not in VIDEO_FORMATS:
        try:
            sc = media_info(src).get("codec")
        except Exception:  # noqa: BLE001
            sc = None
        ext = src_ext if src_ext in CONTAINER_CODECS else ".mp4"
        ok = CONTAINER_CODECS[ext]
        codec = sc if sc in ENCODERS and sc in ok else ("vp9" if ext == ".webm" else "mjpeg" if ext == ".avi" else "h264")
    else:
        ext, codec = VIDEO_FORMATS[fmt][:2]
    if ENCODERS[codec] not in available_encoders():        # this ffmpeg can't make it: plain MP4 instead
        ext, codec = ".mp4", "h264"
    return ext, codec


def can_copy(src, ext: str, codec: str) -> bool:
    """The video is already in the chosen codec and that codec fits the new file type: its data can be copied
    unchanged (no re-compression, no loss). E.g. MOV with H.264 -> MP4 with H.264."""
    try:
        sc = media_info(src).get("codec")
    except Exception:  # noqa: BLE001
        return False
    return sc == codec and sc in CONTAINER_CODECS.get(ext, set())


def quality_verdict(kind, copy: bool, codec: str, crf=20, image_ext=None, jpeg_quality=92) -> dict:
    """Plain words about what saving does to the quality: {level: none|lossless|tiny|small|medium, text}."""
    if kind != "video":
        if image_ext in (".png", ".tif", ".bmp"):
            return dict(level="lossless", text="No loss: the picture is stored exactly, pixel for pixel "
                                               f"({image_ext[1:].upper()} keeps every pixel).")
        return dict(level="small", text=f"Small loss: {('JPEG' if image_ext == '.jpg' else 'WebP')} stores pictures "
                                         f"compressed (quality {jpeg_quality} of 100) – fine details the eye hardly sees "
                                         "are simplified.")
    if codec == "alpha":                       # transparent results: ProRes 4444 (.mov) or VP9 (.webm)
        codec = "prores" if image_ext == ".mov" else "vp9"
    if copy:
        return dict(level="none", text="No loss: the video data is copied unchanged into the new file – "
                                       "nothing is decoded or compressed again.")
    if codec == "ffv1":
        return dict(level="lossless", text="No compression loss: FFV1 stores every pixel of the result exactly "
                                           "(the files are very big).")
    if codec == "prores":
        return dict(level="tiny", text="Practically no loss: ProRes 422 HQ keeps almost all detail (very big files).")
    words = {"h264": "H.264", "hevc": "H.265", "vp9": "VP9", "mjpeg": "Motion JPEG"}.get(codec, codec)
    if codec == "mjpeg":
        return dict(level="small", text="Small loss: Motion JPEG compresses every frame on its own at high quality.")
    lvl = "small" if crf <= 23 else "medium"
    return dict(level=lvl, text=f"{'Small' if lvl == 'small' else 'Some'} loss: the video is compressed once more "
                                 f"({words}, quality {crf}{' – no visible difference' if crf <= 21 else ''}). Details the "
                                 "eye hardly notices are simplified; nothing moves or changes size because of this.")


def output_ext(kind, src, settings, copy=False) -> str:
    if copy:                                 # joined without re-encoding: same container as the parts
        ext = src.parts[0].suffix.lower() if isinstance(src, Joined) else Path(src).suffix.lower()
        return ext if ext in (".mp4", ".mov", ".mkv", ".m4v") else ".mkv"
    transparent = settings["background"] == "transparent" and settings["tasks"].get("crop")
    if kind == "video":
        return "." + settings["transparent_video_format"] if transparent \
            else video_target(settings.get("video_format", "mp4"), src)[0]
    fmt = settings["image_format"]
    ext = Path(src).suffix.lower() if fmt == "same" else "." + fmt
    ext = {".jpeg": ".jpg", ".tiff": ".tif"}.get(ext, ext)
    if transparent and ext in (".jpg", ".bmp"):
        ext = ".png"                         # these formats can't store transparency
    return ext


# ============================================================================ fast preview copies (proxies)
# A big 4K/HEVC file takes 0.3–2 s per picture to decode. For moving around in a video (Cut step) CropKit makes once a
# small copy – 360 px high, EVERY frame with its original time, short keyframe distance, sound – that the browser plays
# and scrubs instantly. Only the preview uses it; results are always made from the original.
PROXY_H = 360


def _ffmpeg_major() -> int:
    try:
        out = subprocess.run([FFMPEG, "-version"], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"version\s+n?(\d+)", out)
        return int(m.group(1)) if m else 4
    except Exception:
        return 4


_FFV = []


def passthrough_args() -> list:
    """Keep every frame with its own time stamp (no frames added or dropped)."""
    if not _FFV:
        _FFV.append(_ffmpeg_major())
    return ["-fps_mode", "passthrough"] if _FFV[0] >= 5 else ["-vsync", "passthrough"]


def proxy_key(src) -> str:
    import hashlib
    parts = src.parts if isinstance(src, Joined) else [Path(src)]
    sig = "|".join(f"{p.resolve()}:{p.stat().st_mtime_ns}:{p.stat().st_size}" for p in parts) + f"|h{PROXY_H}|v2"
    return hashlib.sha1(sig.encode()).hexdigest()[:20]


def browser_playable(src) -> bool:
    """Small H.264 files can be played by the browser directly – no preview copy needed."""
    if isinstance(src, Joined):
        return False
    i = media_info(src)
    w, h = i.get("size") or (0, 0)
    prof = (i.get("profile") or "").lower()
    return (Path(src).suffix.lower() in (".mp4", ".m4v", ".mov") and i.get("codec") == "h264"
            and (i.get("pix_fmt") or "yuv420p") in ("yuv420p", "yuvj420p") and max(w, h) <= 1920
            and not any(x in prof for x in ("4:4:4", "4:2:2", "high 10", "lossless")))


def make_proxy(src, dst: Path, progress=None, cancel: threading.Event | None = None, procs: set | None = None):
    """Make the preview copy (see above). Returns (ok, error)."""
    info = media_info(src)
    dur = info.get("duration") or 0
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".partial.mp4")
    joined = isinstance(src, Joined)
    src_args = ["-f", "concat", "-safe", "0", "-i", str(src.concat_list(dst.parent, dst.stem))] if joined \
        else ["-i", str(src)]
    hw = ["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []
    err = ""
    for dec in ([hw, []] if hw else [[]]):
        cmd = [FFMPEG, "-y", "-hide_banner", "-nostats", "-progress", "pipe:1", *dec, *src_args,
               "-map", "0:v:0", "-map", "0:a:0?",
               "-vf", f"scale=-2:{PROXY_H}:flags=fast_bilinear,format=yuv420p", *passthrough_args(),
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-g", "12", "-keyint_min", "12",
               "-sc_threshold", "0", "-tune", "fastdecode",
               "-c:a", "aac", "-b:a", "64k", "-ac", "1", "-movflags", "+faststart", str(tmp)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **_no_window())
        if procs is not None:
            procs.add(proc)
        errlines = []
        threading.Thread(target=lambda: errlines.extend(proc.stderr), daemon=True).start()
        for line in proc.stdout:
            if cancel is not None and cancel.is_set():
                proc.kill()
                break
            if line.startswith("out_time_us=") and dur and progress:
                try:
                    us = int(line.split("=")[1])
                    if us >= 0:
                        progress(min(us / 1e6 / dur, 1.0))
                except ValueError:
                    pass
        proc.wait()
        if procs is not None:
            procs.discard(proc)
        if cancel is not None and cancel.is_set():
            tmp.unlink(missing_ok=True)
            return False, "stopped"
        if proc.returncode == 0 and tmp.exists():
            os.replace(tmp, dst)
            return True, ""
        err = "".join(errlines[-6:])
        tmp.unlink(missing_ok=True)
    return False, err or "ffmpeg failed"


def make_filmstrip(video: Path, dst: Path, duration: float, n: int = 48, h: int = 54) -> bool:
    """n small pictures evenly spread over the video, side by side in one image (for the time bar)."""
    if not duration:
        return False
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
           "-vf", f"fps={n / duration:.6f},scale=-2:{h},tile={n}x1", "-frames:v", "1", "-q:v", "5", str(dst)]
    r = subprocess.run(cmd, capture_output=True, **_no_window())
    return r.returncode == 0 and Path(dst).exists()


# ============================================================================ picture adjustments
# One formula for videos (ffmpeg "eq" filter) and images (the same maths below), so both look the same:
#   brightness b (-1…1, added), contrast c (×, around mid-grey), gamma g (midtones; >1 brighter), saturation s (0 = grey)
#   luma:   v = c·(Y/255 − 0.5) + 0.5 + b ;  Y' = 255·v^(1/g)  (0 if v ≤ 0, clipped at 255)
#   colour: Cb' = (Cb − 128)·s + 128,  Cr' = (Cr − 128)·s + 128
ADJUST_NEUTRAL = {"brightness": 0.0, "contrast": 1.0, "gamma": 1.0, "saturation": 1.0}


def clean_adjust(adj) -> dict | None:
    """Adjustment values within range; None when nothing changes the picture."""
    if not adj:
        return None
    lim = {"brightness": (-1, 1), "contrast": (0, 4), "gamma": (0.1, 10), "saturation": (0, 3)}
    out = {}
    for k, (lo, hi) in lim.items():
        try:
            out[k] = round(min(max(float(adj.get(k, ADJUST_NEUTRAL[k])), lo), hi), 3)
        except (TypeError, ValueError):
            out[k] = ADJUST_NEUTRAL[k]
    if adj.get("grayscale"):
        out["saturation"] = 0.0
    return None if out == ADJUST_NEUTRAL else out


def eq_filter(adj) -> str | None:
    adj = clean_adjust(adj)
    if not adj:
        return None
    return "eq=brightness={brightness}:contrast={contrast}:saturation={saturation}:gamma={gamma}".format(**adj)


def adjust_image(im: Image.Image, adj) -> Image.Image:
    """Apply the adjustments to a PIL image (RGB/RGBA/L…); the alpha channel is kept."""
    adj = clean_adjust(adj)
    if not adj:
        return im
    alpha = im.getchannel("A") if im.mode in ("RGBA", "LA") else None
    y, cb, cr = (np.asarray(ch, dtype=np.float32) for ch in im.convert("RGB").convert("YCbCr").split())
    # videos are adjusted in "video range" (Y 16–235, colour 16–240), so the same is done here for identical results
    lut = 16 + np.arange(256, dtype=np.float64) * 219 / 255
    v = adj["contrast"] * (lut / 255 - 0.5) + 0.5 + adj["brightness"]
    v = np.where(v > 0, np.power(np.clip(v, 1e-9, None), 1 / adj["gamma"]), 0)
    v = (np.clip(v * 255, 0, 255) - 16) * 255 / 219
    lut = np.clip(np.rint(v), 0, 255).astype(np.uint8)
    y = lut[y.astype(np.uint8)]
    s = adj["saturation"]
    def chroma(c):
        c = (c - 128) * 224 / 255 * s + 128                              # to video range, scale around grey
        c = np.clip(c, 0, 255)
        return np.clip(np.rint((c - 128) * 255 / 224 + 128), 0, 255).astype(np.uint8)
    cb, cr = chroma(cb), chroma(cr)
    out = Image.merge("YCbCr", [Image.fromarray(a) for a in (y, cb, cr)]).convert("RGB")
    if alpha is not None:
        out.putalpha(alpha)
    return out


# ============================================================================ images
def process_image(src, dst, roi, size, canvas, background="black", quality=92, post=None, adjust=None, orient=None):
    """Crop + mask + resize one image with Pillow (post: centre cut after resizing)."""
    im = orient_image(ImageOps.exif_transpose(Image.open(src)).convert("RGBA"), orient)   # turned first
    x0, y0, w, h = crop_box(roi)
    crop = im.crop((x0, y0, x0 + w, y0 + h))           # beyond the image -> transparent
    method = Image.BOX if resample_method((w, h), size) == "area" else Image.BICUBIC   # BOX = area averaging
    if tuple(size) != (w, h):
        crop = crop.convert("RGBa").resize(tuple(size), method).convert("RGBA")
    crop = adjust_image(crop, adjust)                   # before the outside colour: borders keep their colour
    mask = roi_inside_mask(roi, size, clip_frame=False)
    alpha = crop.getchannel("A")
    if mask is not None:
        alpha = ImageChops.darker(alpha, mask)
    crop.putalpha(alpha)
    if post:
        pw, ph = post
        l, t = (crop.width - pw) // 2, (crop.height - ph) // 2
        crop = crop.crop((l, t, l + pw, t + ph))
    final = tuple(post) if post else tuple(size)
    transparent = background == "transparent"
    cw, ch = canvas if canvas else final
    if transparent:
        out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    else:
        out = Image.new("RGBA", (cw, ch), parse_color(background) + (255,))
    out.alpha_composite(crop, ((cw - final[0]) // 2, (ch - final[1]) // 2))
    ext = Path(dst).suffix.lower()
    tmp = Path(dst).with_name(Path(dst).stem + ".partial" + ext)
    if ext in (".jpg", ".bmp") or not transparent:
        out = out.convert("RGB")
    kw = {}
    if ext == ".jpg":
        kw = dict(quality=int(quality), subsampling=0 if quality >= 90 else 2, optimize=True)
    elif ext == ".webp":
        kw = dict(quality=int(quality), method=4)
    elif ext == ".png":
        kw = dict(optimize=False, compress_level=6)
    elif ext == ".tif":
        kw = dict(compression="tiff_lzw")
    fmt = {".jpg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".tif": "TIFF", ".bmp": "BMP"}[ext]
    out.save(tmp, fmt, **kw)
    os.replace(tmp, dst)
    return True


# ============================================================================ videos
def decode_modes(hwaccel):
    """Decoding strategies, fastest first: (name, ffmpeg input args, filter right after fps)."""
    modes = []
    if hwaccel and sys.platform == "darwin":
        # frames stay in the Apple hardware decoder; only the frames kept by fps= are copied out
        modes.append(("gpu", ["-hwaccel", "videotoolbox", "-hwaccel_output_format", "videotoolbox_vld"], "hwdownload"))
    if hwaccel:
        modes.append(("hw", ["-hwaccel", "auto"], None))
    modes.append(("cpu", [], None))
    return modes


_BEST_MODE: dict = {}


def build_filter(roi, size, canvas, fps, masked, background, after_fps=None, pix_fmt=None, post=None, adjust=None,
                 select=None, orient=None):
    """ffmpeg graph: fps -> [hw download] -> (pad if ROI leaves frame) -> crop -> scale -> [mask] -> [centre cut]
    -> [centre pad]. This order is the fastest: frames are dropped first, everything else works on fewer,
    smaller pictures."""
    W, H = roi["W"], roi["H"]
    x0, y0, w, h = crop_box(roi)
    sw, sh = size
    transparent = background == "transparent"
    rgb = (0, 0, 0) if transparent else parse_color(background)
    hexcol = "0x%02X%02X%02X" % rgb
    p = max(0, -x0, -y0, x0 + w - W, y0 + h - H)
    p += p % 2
    chain = []
    hw = ["hwdownload", "format=p010le" if pix_fmt and "10" in pix_fmt else "format=nv12"] if after_fps == "hwdownload" else []
    if select:          # several time windows joined: keep only their frames, then restart the clock without gaps
        chain += hw + [f"select='{select}'", "setpts=N/FRAME_RATE/TB"] + ([f"fps=fps={fps}:round=up"] if fps else [])
    else:
        if fps:
            # round=up: for every 1/fps tick the original frame shown at that moment (the last one at or before it),
            # so output frame n = original frame at time n/fps, starting with the very first frame
            chain.append(f"fps=fps={fps}:round=up")
        chain += hw
    chain += orient_filters(orient)      # turn / mirror first: the area was drawn on the turned picture
    if p > 0:
        chain.append(f"pad=iw+{2 * p}:ih+{2 * p}:{p}:{p}:{hexcol}")
        x0 += p
        y0 += p
    if (x0, y0, w, h) != (0, 0, W, H):
        chain.append(f"crop={w}:{h}:{x0}:{y0}")
    if (sw, sh) != (w, h):
        chain.append(f"scale={sw}:{sh}:flags={resample_method((w, h), (sw, sh))}")
    chain += ["setsar=1", "format=yuv444p" if transparent else "format=yuv420p"]
    eq = eq_filter(adjust)              # after crop/resize (fewer pixels), before the outside colour is added
    if eq:
        chain.append(eq)
    fmt = "yuva444p" if transparent else "yuv420p"
    tail = []
    fw, fh = (sw, sh)
    if post and tuple(post) != (sw, sh):
        fw, fh = post
        tail.append(f"crop={fw}:{fh}:{(sw - fw) // 2}:{(sh - fh) // 2}")
    if canvas and tuple(canvas) != (fw, fh):
        cw, ch = canvas
        tail.append(f"pad={cw}:{ch}:{(cw - fw) // 2}:{(ch - fh) // 2}:{'black@0' if transparent else hexcol}")
    tail.append(f"format={fmt}")
    tail = ",".join(tail)
    if transparent:
        if masked:
            return f"[0:v]{','.join(chain)}[v];[1:v]format=gray[m];[v][m]alphamerge,{tail}[out]"
        return f"[0:v]{','.join(chain)},format=yuva444p,{tail}[out]"
    if masked:
        return f"[0:v]{','.join(chain)}[v];[v][1:v]overlay=0:0:format=auto,{tail}[out]"
    return f"[0:v]{','.join(chain)},{tail}[out]"


def encoder_args(ext, crf=20, preset="veryfast", audio=False, codec="h264", alpha=False):
    """ffmpeg output options for this file type and video codec."""
    if alpha and ext == ".mov":      # ProRes 4444 with transparency
        v = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0"]
    elif alpha and ext == ".webm":   # VP9 with transparency
        v = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", str(min(crf + 10, 63)), "-b:v", "0",
             "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0"]
    elif codec == "hevc":
        v = ["-c:v", "libx265", "-preset", preset, "-crf", str(min(crf + 3, 51)), "-pix_fmt", "yuv420p",
             "-x265-params", "log-level=error"] + (["-tag:v", "hvc1"] if ext in (".mp4", ".mov") else [])
    elif codec == "prores":
        v = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-vendor", "apl0"]
    elif codec == "ffv1":
        v = ["-c:v", "ffv1", "-level", "3", "-g", "1", "-slicecrc", "1", "-pix_fmt", "yuv420p"]
    elif codec == "vp9":
        v = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", str(min(crf + 10, 63)), "-b:v", "0",
             "-deadline", "good", "-cpu-used", "4", "-row-mt", "1"]
    elif codec == "mjpeg":
        v = ["-c:v", "mjpeg", "-q:v", "3", "-pix_fmt", "yuvj420p"]
    else:
        v = ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]
    if ext in (".mp4", ".mov", ".m4v"):
        v += ["-movflags", "+faststart"]
    a = audio_args(ext, codec)
    return v + (a if audio else ["-an"])


def audio_args(ext, codec=None, src_acodec=None, copy=False) -> list:
    """Sound for this file type: copied when it fits, otherwise a suitable format."""
    fits = {".mp4": {"aac", "mp3", "alac", "ac3"}, ".m4v": {"aac"}, ".mov": {"aac", "pcm_s16le", "pcm_s24le", "alac", "mp3"},
            ".mkv": {"aac", "flac", "opus", "vorbis", "mp3", "pcm_s16le", "pcm_s24le", "ac3"},
            ".webm": {"opus", "vorbis"}, ".avi": {"pcm_s16le", "mp3", "ac3"}}
    if copy and src_acodec and src_acodec in fits.get(ext, set()):
        return ["-c:a", "copy"]
    if ext == ".webm":
        return ["-c:a", "libopus", "-b:a", "128k"]
    if ext == ".avi":
        return ["-c:a", "pcm_s16le"]
    if codec == "ffv1":
        return ["-c:a", "flac"]
    return ["-c:a", "aac", "-b:a", "160k"]


def make_video_mask(roi, size, path, background):
    inside = roi_inside_mask(roi, size, clip_frame=(background == "transparent"))
    if inside is None:
        return None
    if background == "transparent":
        inside.save(path)
    else:
        rgba = Image.new("RGBA", size, parse_color(background) + (0,))
        rgba.putalpha(inside.point(lambda v: 255 - v))
        rgba.save(path)
    return path


def process_video(src, dst, roi, size, canvas, fps=None, background="black", crf=20, preset="veryfast",
                  hwaccel=True, audio=False, work_dir=None, log_path=None, progress=None,
                  cancel: threading.Event | None = None, procs: set | None = None, post=None, copy=False,
                  adjust=None, windows=None, codec="h264", orient=None):
    """Crop + mask + downsample one video with ffmpeg.
    progress(fraction, text) is called while running. Returns (ok, decode_mode, error_text)."""
    _need_ffmpeg()
    work_dir = Path(work_dir or Path(dst).parent)
    work_dir.mkdir(parents=True, exist_ok=True)
    info = media_info(src)
    dur = info["duration"] or 0
    tag = Path(dst).stem                    # unique per result (two "G12" in different subfolders don't clash)
    mask = None if copy else make_video_mask(roi, size, work_dir / f"_mask_{tag}.png", background)
    ext = Path(dst).suffix.lower()
    tmp = Path(dst).with_name(Path(dst).stem + ".partial" + ext)
    log_path = Path(log_path or work_dir / (tag + ".log"))
    log_path.write_text("")
    keep_audio = audio and info.get("audio")
    out_fps = fps if (fps and (not info["fps"] or fps < info["fps"])) else None
    joined = isinstance(src, Joined)
    src_args = ["-f", "concat", "-safe", "0", "-i", str(src.concat_list(work_dir, tag))] if joined else ["-i", str(src)]
    # cut in time: one window = seek straight to it (accurate to the frame, because the video is re-encoded);
    # several windows joined into one video = keep only the frames inside them (select), sound likewise
    windows = clean_windows(windows, dur or None) if windows else None
    select = audio_filter = None
    # Window times are frame times (frame k at k/fps), stored to the ms – e.g. frame 119 at 30 fps = 3.96667 s -> 3.967.
    # Frames are kept by their ORIGINAL time stamps (-copyts): every boundary is moved back by half a frame, so it falls
    # between two frames – the start frame is always kept, the end frame always left out, at any frame rate.
    # A quick jump to 2 s before the first window avoids decoding the whole beginning of long videos.
    copyts = []
    if windows:
        half = 0.5 / info["fps"] if info.get("fps") else 0.0005
        t0 = info.get("start") or 0.0          # time stamp of the first frame (0 for nearly all files)
        select = "+".join(f"gte(t,{t0 + max(a - half, 0):.6f})*lt(t,{t0 + b - half:.6f})" for a, b in windows)
        audio_filter = f"aselect='{select}',asetpts=N/SR/TB"
        seek = max(windows[0][0] - 2.0, 0.0)
        read = windows[-1][1] - seek + 1.0           # and stop reading 1 s after the last window
        src_args = [*(["-ss", f"{seek:.3f}"] if seek > 0 else []), "-t", f"{read:.3f}", *src_args]
        copyts = ["-copyts"]
        dur = sum(b - a for a, b in windows)

    def run(name, in_args, after_fps):
        if name == "copy":   # joining and/or changing the file type only: video data copied, nothing re-encoded
            tag = ["-tag:v", "hvc1"] if info.get("codec") == "hevc" and ext in (".mp4", ".mov") else []
            cmd = [FFMPEG, "-y", "-hide_banner", "-nostats", "-progress", "pipe:1", *src_args,
                   "-map", "0:v:0", *(["-map", "0:a:0?"] if keep_audio else []), "-c:v", "copy", *tag,
                   *(audio_args(ext, info.get("codec"), info.get("acodec"), copy=True) if keep_audio else ["-an"]),
                   *(["-movflags", "+faststart"] if ext in (".mp4", ".mov", ".m4v") else []), str(tmp)]
        else:
            graph = build_filter(roi, size, canvas, out_fps, mask is not None, background, after_fps,
                                 info["pix_fmt"], post, adjust, select, orient)
            if keep_audio and audio_filter:
                graph += f";[0:a:0]{audio_filter}[aout]"
            cmd = [FFMPEG, "-y", "-hide_banner", "-nostats", "-progress", "pipe:1", *copyts, *in_args,
                   *src_args, *(["-i", str(mask)] if mask else []), "-filter_complex", graph,
                   "-map", "[out]", *((["-map", "[aout]"] if audio_filter else ["-map", "0:a:0?"]) if keep_audio else []),
                   *encoder_args(ext, crf, preset, keep_audio, codec, alpha=(codec == "alpha")),
                   str(tmp)]
        with open(log_path, "a") as lf:
            lf.write(f"\n===== decoding: {name} =====\n" + " ".join(cmd) + "\n\n")
            lf.flush()
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=lf, text=True, **_no_window())
            if procs is not None:
                procs.add(proc)
            speed = ""
            try:
                for line in proc.stdout:
                    if cancel is not None and cancel.is_set():
                        proc.kill()
                        break
                    key, _, val = line.strip().partition("=")
                    if key == "speed":
                        speed = val.strip()
                    elif key == "out_time_us" and progress:
                        try:
                            t = int(val) / 1e6
                        except ValueError:
                            continue
                        if 0 <= t <= dur + 5:       # ffmpeg reports a placeholder before the 1st frame
                            progress(min(t / dur, 1.0) if dur else 0.0, f"{speed} real-time · {name}".strip(" ·"))
                proc.wait()
            finally:
                if proc.poll() is None:
                    proc.kill()
                if procs is not None:
                    procs.discard(proc)
        return proc.returncode == 0

    modes = decode_modes(hwaccel) if not copy else [("copy", [], None)]
    best = _BEST_MODE.get("mode") if not copy else None
    if best:
        modes = [m for m in modes if m[0] == best] + [m for m in modes if m[0] != best]
    err = "ffmpeg failed"
    for name, in_args, after_fps in modes:
        if cancel is not None and cancel.is_set():
            err = "cancelled"
            break
        if progress:
            progress(0.0, f"starting · {name}")
        if run(name, in_args, after_fps):
            if name != "copy":
                _BEST_MODE["mode"] = name
            os.replace(tmp, dst)
            if mask:
                Path(mask).unlink(missing_ok=True)
            return True, name, ""
        if cancel is not None and cancel.is_set():
            err = "cancelled"
            break
        try:
            tail = [l for l in log_path.read_text(errors="replace").splitlines() if l.strip()][-3:]
            err = " | ".join(tail)[-300:]
        except OSError:
            pass
    if tmp.exists():
        tmp.unlink()
    if mask:
        Path(mask).unlink(missing_ok=True)
    return False, None, err
