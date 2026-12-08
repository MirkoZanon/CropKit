"""CropKit – crop images and videos to a region of interest, downsample them and save them in one
common format. Runs on your computer; the browser is only its window (http://127.0.0.1:5056).

Start:  python app.py            (or double-click start.command / start.bat)
Options: --port N   --no-browser
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import tempfile
import time
import urllib.request
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_file, send_from_directory
from PIL import Image

import media
import updater
import launcher
from launcher import open_ui

APP_DIR = Path(__file__).resolve().parent
VERSION = updater.read_version()
DATA_DIR = Path.home() / ".cropkit"
SETTINGS_FILE = DATA_DIR / "settings.json"
BACKUP_DIR = DATA_DIR / "backups"          # app backups made before each update
LOG_PATH = DATA_DIR / "cropkit.log"         # output when started from the app icon (no Terminal)
DEFAULT_PORT = 5056

DEFAULTS = {
    "tasks": {"join": False, "trim": False, "crop": True, "resize": True, "fps": True, "adjust": False},  # Home screen
    "trim_mode": "separate",
    "video_format": "mp4",        # file type of video results (see media.VIDEO_FORMATS); "same" = like the original
    "subfolders": False,          # also take the videos/images of the subfolders
    "subfolder_layout": "flat",   # their results: "flat" = all in one folder (day1_G12.mp4) | "mirror" = same subfolders     # cut in time: each window its own video ("separate") or all windows in one ("together")
    "output_dir": "",               # "" -> <input folder>/<output_subfolder>
    "output_subfolder": "processed",   # results folder next to your files (CropKit does much more than cropping)
    "resize_mode": "fit",           # "fit" inside out_w x out_h | "exact" out_w x out_h | "percent"
    "out_w": 720, "out_h": 720,
    "percent": 50,
    "exact_fit": "pad",             # exact size: "pad" (borders) | "fill" (cut edges) | "stretch"
    "allow_upscale": False,         # fit: also enlarge pictures smaller than the box
    "uniform": True,                # all outputs the same frame size (ROI centred)
    "scale_mode": "fit",            # "fit" | "same_scale"
    "fps": 10,
    # "Convert & adjust": picture adjustments (neutral = unchanged); the videos are always saved as MP4 (H.264)
    "brightness": 0.0, "contrast": 1.0, "gamma": 1.0, "saturation": 1.0, "grayscale": False,
    "background": "black",          # colour, or "transparent"
    "transparent_video_format": "mov",
    "image_format": "same",         # same | png | jpg | webp | tif
    "jpeg_quality": 92,
    "crf": 20,
    "preset": "veryfast",
    "audio": False,
    "hwaccel": True,
    "parallel": 2,
    "no_roi": "skip",               # files without ROI: "skip" | "full"
    "overwrite": False,
    "preview_n": 40,
    "default_shape": "circle",
    "same_area": False,             # draw step: one area for all selected files (fixed camera)
    "recent_folders": [],
    "update_check": True,           # look for new versions on GitHub (once every 12 h)
    "update_auto": True,            # install them automatically when CropKit starts
    "update_cache": {},
    "just_updated": {},
}

app = Flask(__name__, static_folder=str(APP_DIR / "static"), static_url_path="/static")
app.json.sort_keys = False


# ============================================================================ settings
def load_settings() -> dict:
    s = dict(DEFAULTS)
    try:
        old = json.loads(SETTINGS_FILE.read_text())
        if "tasks" not in old and old.get("size_mode") == "original":   # settings of version 1.0/1.1
            old["tasks"] = {"crop": True, "resize": False, "fps": True}
        s.update(old)
    except Exception:
        pass
    s["tasks"] = {**DEFAULTS["tasks"], **(s.get("tasks") or {})}
    if s.get("output_subfolder") == "cropped":          # name of versions before 1.16
        s["output_subfolder"] = "processed"
    return s


def save_settings(s: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2))
    os.replace(tmp, SETTINGS_FILE)


def clean_settings(new: dict, old: dict) -> dict:
    """Validate values coming from the page; keep the old value when one is invalid."""
    s = dict(old)
    def num(k, lo, hi, cast=int):
        try:
            v = cast(new[k])
            if lo <= v <= hi:
                s[k] = v
        except (KeyError, TypeError, ValueError):
            pass
    def choice(k, options):
        if new.get(k) in options:
            s[k] = new[k]
    def flag(k):
        if k in new:
            s[k] = bool(new[k])
    num("out_w", 16, 16384); num("out_h", 16, 16384)
    s["out_w"] -= s["out_w"] % 2; s["out_h"] -= s["out_h"] % 2
    num("fps", 1, 240, float)
    num("brightness", -1, 1, float); num("contrast", 0, 4, float); num("gamma", 0.1, 10, float)
    num("saturation", 0, 3, float)
    num("percent", 1, 1000, float)
    num("jpeg_quality", 10, 100); num("crf", 0, 51); num("parallel", 1, 8); num("preview_n", 5, 200)
    choice("resize_mode", ("fit", "exact", "percent")); choice("exact_fit", ("pad", "fill", "stretch"))
    choice("scale_mode", ("fit", "same_scale")); choice("trim_mode", ("separate", "together"))
    choice("subfolder_layout", ("flat", "mirror"))
    choice("video_format", tuple(media.VIDEO_FORMATS))
    if isinstance(new.get("tasks"), dict):
        s["tasks"] = {k: bool(new["tasks"].get(k, s["tasks"].get(k))) for k in ("join", "trim", "crop", "resize", "fps", "adjust")}
    choice("transparent_video_format", ("mov", "webm")); choice("image_format", ("same", "png", "jpg", "webp", "tif"))
    choice("preset", ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"))
    choice("no_roi", ("skip", "full")); choice("default_shape", media.SHAPES)
    for k in ("uniform", "audio", "hwaccel", "overwrite", "update_check", "update_auto", "allow_upscale", "same_area", "grayscale", "subfolders"):
        flag(k)
    if "background" in new:
        bg = str(new["background"]).strip()
        if bg == "transparent":
            s["background"] = bg
        else:
            try:
                media.parse_color(bg); s["background"] = bg
            except ValueError:
                pass
    if "output_dir" in new:
        s["output_dir"] = str(new["output_dir"]).strip()
    if "output_subfolder" in new and str(new["output_subfolder"]).strip():
        s["output_subfolder"] = str(new["output_subfolder"]).strip().strip("/\\")
    return s


SETTINGS = load_settings()
SETTINGS_LOCK = threading.Lock()


def output_dir_for(folder: Path, s: dict) -> Path:
    return Path(s["output_dir"]).expanduser() if s["output_dir"] else Path(folder) / s["output_subfolder"]


# ============================================================================ helpers
def _folder(arg) -> Path:
    p = Path(str(arg or "")).expanduser()
    if not p.is_dir():
        raise FileNotFoundError(f"Folder not found: {p}")
    return p


# "Just this file": a single video/image was opened -> the steps only see that file (its folder is used for
# rois.json / cuts.json and, by default, the results folder next to it). {folder path: {file names}}
FOCUS: dict = {}


def media_files(folder: Path, s=None, recursive=None) -> list[Path]:
    """The videos/images CropKit works on: the folder, and its subfolders when "Include subfolders" is on
    (never the result folder itself or older result folders). Only the opened file in "just this file" mode."""
    only = FOCUS.get(str(Path(folder).resolve()))
    if only:
        return [Path(folder) / n for n in sorted(only) if (Path(folder) / n).is_file()]
    s = s or SETTINGS
    rec = s.get("subfolders") if recursive is None else recursive
    return media.list_media(folder, recursive=rec, exclude=[output_dir_for(folder, s)])


def K(folder: Path, p) -> str:
    """File key used everywhere (rois.json, cuts.json, joins.json, the page): path inside the chosen folder."""
    return media.rel_key(folder, p)


def _groups(folder: Path) -> list[dict]:
    """Saved joined-video groups whose parts all still exist (at least 2 parts)."""
    names = {K(folder, p) for p in media_files(folder)}
    out = []
    for g in media.load_joins(folder):
        parts = [n for n in g.get("parts", []) if n in names]
        if len(parts) >= 2 and g.get("name"):
            out.append(dict(g, parts=parts))
    return out


def _joined(folder: Path, g: dict) -> "media.Joined":
    subs = {str(Path(n).parent.as_posix()) for n in g["parts"]}
    sub = subs.pop() if len(subs) == 1 else ""
    return media.Joined(g["name"], [folder / n for n in g["parts"]], sub="" if sub == "." else sub)


def only_join(s=None) -> bool:
    t = (s or SETTINGS)["tasks"]
    return t.get("join") and not (t.get("crop") or t.get("resize") or t.get("fps") or t.get("adjust") or t.get("trim"))


def sources(folder: Path, s=None) -> dict:
    """What the steps work on, by name: the files of the folder, where (when Join is on) the parts of each
    joined video are replaced by one joined video '<name>.join'. With only Join on: just the joined videos."""
    s = s or SETTINGS
    files = {K(folder, p): p for p in media_files(folder, s)}
    if not s["tasks"].get("join"):
        return files
    joined, used = {}, set()
    for g in _groups(folder):
        j = _joined(folder, g)
        joined[j.key] = j
        used.update(g["parts"])
    if only_join(s):
        return joined
    out = {n: p for n, p in files.items() if n not in used}
    out.update(joined)
    return dict(sorted(out.items(), key=lambda kv: kv[0].lower()))


def _file(folder, name):
    if str(name or "").endswith(media.JOIN_SUFFIX):
        folder = _folder(folder)
        for g in _groups(folder):
            j = _joined(folder, g)
            if j.key == name or j.name == name:
                return j
        raise FileNotFoundError(f"Joined video not found: {name}")
    base = _folder(folder).resolve()
    f = _folder(folder) / str(name or "")
    try:
        inside = f.resolve().relative_to(base)            # never outside the chosen folder
    except ValueError:
        inside = None
    if inside is None or ".." in Path(str(name)).parts or not f.is_file():
        raise FileNotFoundError(f"File not found: {name}")
    return f


@app.errorhandler(Exception)
def on_error(e):
    code = 404 if isinstance(e, FileNotFoundError) else getattr(e, "code", 500)
    if not isinstance(code, int):
        code = 500
    return jsonify(error=str(e)), code


def pick_folder_dialog(prompt="Choose a folder") -> str:
    """Native folder dialog, in its own process so it can never freeze the server."""
    if sys.platform == "darwin":
        r = subprocess.run(["osascript", "-e", "activate", "-e",
                            f'POSIX path of (choose folder with prompt "{prompt}")'],
                           capture_output=True, text=True)
        return r.stdout.strip().rstrip("/") if r.returncode == 0 else ""
    code = ("import tkinter as tk; from tkinter import filedialog; r = tk.Tk(); r.withdraw(); "
            "r.attributes('-topmost', True); "
            f"print(filedialog.askdirectory(title={prompt!r})); r.destroy()")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, **media._no_window())
    return r.stdout.strip()


def pick_file_dialog(prompt="Choose a video or picture") -> str:
    """Native dialog for ONE video or image (own process, never freezes the server)."""
    if sys.platform == "darwin":
        r = subprocess.run(["osascript", "-e", "activate", "-e",
                            f'POSIX path of (choose file with prompt "{prompt}" of type {{"public.movie", "public.image"}})'],
                           capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    exts = " ".join("*" + e for e in sorted(media.VIDEO_EXTS | media.IMAGE_EXTS))
    code = ("import tkinter as tk; from tkinter import filedialog; r = tk.Tk(); r.withdraw(); "
            "r.attributes('-topmost', True); "
            f"print(filedialog.askopenfilename(title={prompt!r}, filetypes=[('Videos and pictures', {exts!r}), ('All files', '*')])); r.destroy()")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, **media._no_window())
    return r.stdout.strip()


def reveal(path: Path):
    path = Path(path)
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    elif os.name == "nt":
        os.startfile(str(path))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(path)])


# ============================================================================ routes: basics
@app.get("/")
def index():
    return send_from_directory(APP_DIR / "static", "index.html")


@app.get("/api/ping")
def ping():
    return jsonify(app="CropKit", version=VERSION)


@app.get("/api/state")
def state():
    ucfg = updater.config()
    return jsonify(version=VERSION, settings=SETTINGS, update_repo=ucfg["repo"], git_copy=updater.is_git_checkout(),
                   shortcut=launcher.shortcut_exists(), defaults=DEFAULTS, platform=sys.platform,
                   ffmpeg=media.FFMPEG, ffmpeg_version=media.ffmpeg_version(),
                   video_exts=sorted(media.VIDEO_EXTS), image_exts=sorted(media.IMAGE_EXTS),
                   video_formats=[dict(id=k, ext=v[0], codec=v[1], name=v[2], desc=v[3], available=media.format_available(k))
                                  for k, v in media.VIDEO_FORMATS.items()],
                   python=sys.version.split()[0])


@app.post("/api/settings")
def set_settings():
    global SETTINGS
    with SETTINGS_LOCK:
        SETTINGS = clean_settings(request.get_json(force=True) or {}, SETTINGS)
        save_settings(SETTINGS)
    return jsonify(settings=SETTINGS)


@app.post("/api/settings/reset")
def reset_settings():
    global SETTINGS
    with SETTINGS_LOCK:
        recent = SETTINGS.get("recent_folders", [])
        SETTINGS = dict(DEFAULTS, recent_folders=recent, update_cache=SETTINGS.get("update_cache", {}))
        save_settings(SETTINGS)
    return jsonify(settings=SETTINGS)


@app.post("/api/pick-folder")
def pick_folder():
    prompt = (request.get_json(silent=True) or {}).get("prompt", "Choose a folder")
    return jsonify(path=pick_folder_dialog(prompt))


@app.post("/api/pick-file")
def pick_file():
    prompt = (request.get_json(silent=True) or {}).get("prompt", "Choose a video or picture")
    return jsonify(path=pick_file_dialog(prompt))


@app.post("/api/reveal")
def reveal_route():
    p = Path((request.get_json(force=True) or {}).get("path", "")).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"{p} does not exist (yet)")
    reveal(p)
    return jsonify(ok=True)


@app.post("/api/shortcut")
def make_shortcut():
    """Create the CropKit app icon (Mac: Applications + Desktop; Windows: Desktop + Start menu)."""
    port = int(request.host.rsplit(":", 1)[-1]) if ":" in (request.host or "") else DEFAULT_PORT
    desktop = (request.get_json(silent=True) or {}).get("desktop", True) is not False
    try:
        res = launcher.create_shortcut(port, LOG_PATH, VERSION, desktop=desktop)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError(f"The icon could not be created: {exc}") from exc
    return jsonify(res)


# ---------------------------------------------------------------------------- installable app (PWA)
SW_JS = r"""// CropKit service worker: only shows a "CropKit isn't running" page when the installed app is opened
// while CropKit is stopped. Nothing is cached: the app always loads fresh from this computer.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
const OFFLINE = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CropKit</title><style>
body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#f3f4f6;color:#1d2330;
font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;text-align:center}
.box{max-width:430px;padding:24px}h1{font-size:20px;margin:10px 0 8px}p{color:#6b7280;margin:6px 0 18px}
a.btn{display:inline-block;background:#2f6fde;color:#fff;text-decoration:none;font-weight:600;padding:10px 20px;border-radius:10px}
.small{font-size:12.5px}</style></head><body><div class="box"><div style="font-size:42px">✂️</div>
<h1>CropKit isn't running</h1><p>CropKit just needs to be started on this computer.</p>
<a class="btn" href="cropkit://start">▶ Start CropKit</a>
<p class="small">If the button does nothing: double-click <b>start.command</b> (Mac) or <b>start.bat</b> (Windows) in the
CropKit folder. This window opens CropKit as soon as it is running.</p></div>
<script>setInterval(()=>fetch('/api/ping',{cache:'no-store'}).then(r=>{if(r.ok)location.reload()}).catch(()=>{}),2000)</script>
</body></html>`;
self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(fetch(e.request).catch(() => new Response(OFFLINE, {headers: {'Content-Type': 'text/html; charset=utf-8'}})));
});
"""


@app.get("/sw.js")
def service_worker():
    return Response(SW_JS, mimetype="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def web_manifest():
    data = {"name": "CropKit", "short_name": "CropKit", "id": "/", "start_url": "/", "scope": "/",
            "display": "standalone", "launch_handler": {"client_mode": ["focus-existing", "auto"]},
            "background_color": "#f3f4f6", "theme_color": "#f3f4f6",
            "description": "Crop, resize and change the frame rate of videos and images",
            "icons": [{"src": f"/static/icons/icon-{n}.png?v={VERSION}", "sizes": f"{n}x{n}", "type": "image/png",
                       "purpose": "any"} for n in (192, 512)]}
    return Response(json.dumps(data), mimetype="application/manifest+json", headers={"Cache-Control": "no-cache"})


def _port_of_request() -> int:
    return int(request.host.rsplit(":", 1)[-1]) if ":" in (request.host or "") else DEFAULT_PORT


@app.get("/api/app-status")
def app_status():
    b = launcher.app_browser()
    return jsonify(installed=launcher.installed_app(), autostart=launcher.autostart_enabled(),
                   launcher=launcher.shortcut_exists(), browser=b and Path(str(b)).stem)


@app.post("/api/install-app")
def install_app():
    """Prepare everything for the installed app, then open CropKit in a normal browser tab, where the
    browser offers to install it ("Install CropKit")."""
    port = _port_of_request()
    try:   # the hidden helper that starts CropKit when the installed app is opened while CropKit is stopped
        launcher.create_shortcut(port, LOG_PATH, VERSION, desktop=False, reveal=False)
    except Exception:  # noqa: BLE001 - not essential for installing
        pass
    used = launcher.open_in_browser_tab(f"http://127.0.0.1:{port}/#install-app")
    return jsonify(ok=True, browser=used)


@app.post("/api/autostart")
def autostart():
    on = bool((request.get_json(silent=True) or {}).get("on"))
    try:
        res = launcher.set_autostart(on, _port_of_request(), LOG_PATH)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Could not change it: {exc}") from exc
    return jsonify(autostart=res)


@app.post("/api/quit")
def quit_app():
    cancel_all()
    PROXIES.cancel.set()                 # preview copies being made: stop (a half-made one is thrown away)
    for pr in list(PROXIES.procs):
        try:
            pr.kill()
        except Exception:  # noqa: BLE001
            pass
    threading.Timer(0.3, lambda: os._exit(0)).start()
    return jsonify(ok=True)


# ============================================================================ routes: folder & files
def next_free_dir(path: Path) -> Path:
    """processed -> processed_2, processed_3 … (the first one that doesn't exist yet)."""
    path = Path(path)
    if not path.exists():
        return path
    k = 2
    while (path.parent / f"{path.name}_{k}").exists():
        k += 1
    return path.parent / f"{path.name}_{k}"


def _previous_runs(out_dir: Path) -> dict:
    try:
        return json.loads((out_dir / "processing_params.json").read_text()).get("files", {})
    except Exception:
        return {}


def _describe_run(r: dict) -> str:
    """'2026-11-21 10:03 · crop · 720×720 · 10 fps' from a processing_params.json entry."""
    if not r:
        return ""
    t = r.get("tasks") or {}
    parts = [r.get("processed", "")[:16]]
    if t.get("crop", True) and (r.get("roi") or {}).get("shape") not in (None, "full"):
        parts.append(f"crop ({r['roi']['shape']})")
    if r.get("output_size"):
        parts.append("×".join(str(x) for x in r["output_size"]))
    if r.get("fps"):
        parts.append(f"{r['fps']:g} fps")
    if r.get("adjustments"):
        parts.append("adjusted")
    return " · ".join(p for p in parts if p)


def out_stems(srcs: dict, s) -> dict:
    """{key: result name without extension}. Files of subfolders: all in one folder with the subfolder in the name
    (day1/G12.MP4 -> day1_G12) or the same subfolders (day1/G12); a clash gets _2, _3…"""
    out, used = {}, set()
    for key, p in srcs.items():
        k = key[: -len(media.JOIN_SUFFIX)] if key.endswith(media.JOIN_SUFFIX) else str(Path(key).with_suffix("").as_posix())
        stem = k if s.get("subfolder_layout") == "mirror" else media.flat_stem(k + ".x")
        base, n = stem, 2
        while stem.lower() in used:
            stem = f"{base}_{n}"; n += 1
        used.add(stem.lower())
        out[key] = stem
    return out


def outputs_for(p, kind, s, cuts: dict, copy=False, key=None, stem=None) -> list:
    """[(output name, time windows or None, label)] – one per result. Cut in time on: one result per window
    ("separate") or one result with all windows ("together"); videos without windows stay whole."""
    ext = media.output_ext(kind, p, s, copy=copy)
    key = key or p.name
    stem = stem or p.stem
    wins = cuts.get(key) if (s["tasks"].get("trim") and kind == "video") else None
    if not wins:
        return [(stem + ext, None, "")]
    if s.get("trim_mode") == "together" and len(wins) > 1:
        lab = " + ".join(f"{media.time_label(a)}–{media.time_label(b)}" for a, b in wins)
        return [(stem + "_cut" + ext, wins, lab)]
    return [(stem + media.window_suffix(w) + ext, [w], f"{media.time_label(w[0])}–{media.time_label(w[1])}") for w in wins]


def file_list(folder: Path):
    rois = media.load_rois(folder)
    out_dir = output_dir_for(folder, SETTINGS)
    runs = _previous_runs(out_dir)
    files = []
    copy = only_join()
    cuts = media.load_cuts(folder)
    ors = {k: media.clean_orient(v) for k, v in media.load_orient(folder).items()}
    srcs = sources(folder)
    stems = out_stems(srcs, SETTINGS)
    for key, p in srcs.items():
        kind = media.media_kind(p)
        outs = [o for o, _, _ in outputs_for(p, kind, SETTINGS, cuts, copy, key, stems[key])]
        out = out_dir / outs[0]
        done = all((out_dir / o).exists() for o in outs)
        f = dict(name=key, kind=kind, bytes=p.stat().st_size, roi=rois.get(key), done=done, orient=ors.get(key),
                 output=outs[0] if len(outs) == 1 else f"{len(outs)} videos ({outs[0]}…)", outputs=outs,
                 cuts=cuts.get(key) or [],
                 done_info=(_describe_run(runs.get(key)) or
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(out.stat().st_mtime))) if done else "")
        if isinstance(p, media.Joined):
            f.update(label=(key[: -len(p.name)] + p.label), parts=[K(folder, q) for q in p.parts],
                     problems=media.media_info(p)["problems"])
        files.append(f)
    return files, rois


@app.post("/api/folder")
def open_folder():
    """Body: {path} – a folder, or ONE video/image ("just this file": its folder is opened, showing only that file)."""
    global SETTINGS
    arg = Path(str((request.get_json(force=True) or {}).get("path") or "")).expanduser()
    single = None
    if arg.is_file():
        if not media.media_kind(arg):
            raise ValueError(f"{arg.name} is not a video or picture CropKit can open.")
        folder, single = arg.parent, arg.name
        FOCUS[str(folder.resolve())] = {single}
    else:
        folder = _folder(arg)
        FOCUS.pop(str(folder.resolve()), None)
    files, _ = file_list(folder)
    opened = str(folder / single) if single else str(folder)
    with SETTINGS_LOCK:
        rec = [opened] + [r for r in SETTINGS.get("recent_folders", []) if r != opened]
        SETTINGS["recent_folders"] = rec[:8]
        save_settings(SETTINGS)
    out_dir = output_dir_for(folder, SETTINGS)
    n_sub, n_dirs = (0, 0) if single else media.count_in_subfolders(folder, exclude=[out_dir])
    return jsonify(path=str(folder), files=files, output_dir=str(out_dir), next_free_output=str(next_free_dir(out_dir)),
                   recent=SETTINGS["recent_folders"], in_subfolders=n_sub, subfolder_count=n_dirs, single=single)


@app.post("/api/files-info")
def files_info():
    """Body: {folder, names} -> {name: {kind, size, fps, duration, codec, bytes}} – for the list on Home.
    Read in parallel (each video needs a quick look by ffmpeg); results are cached."""
    from concurrent.futures import ThreadPoolExecutor
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    def one(n):
        try:
            f = _file(folder, n)
            i = media.media_info(f)
            return n, dict(kind=i.get("kind"), size=i.get("size"), fps=i.get("fps"), duration=i.get("duration"),
                           codec=i.get("codec"), audio=i.get("audio"), bytes=f.stat().st_size,
                           parts=len(f.parts) if isinstance(f, media.Joined) else 1)
        except Exception as exc:  # noqa: BLE001
            return n, dict(error=str(exc)[:200])
    with ThreadPoolExecutor(max_workers=6) as ex:
        out = dict(ex.map(one, (d.get("names") or [])[:200]))
    return jsonify(out)


@app.get("/api/info")
def info():
    folder = _folder(request.args.get("folder"))
    f = _file(folder, request.args.get("name"))
    i = dict(media.media_info(f))
    o = orient_of(folder, K(folder, f))
    i["orig_size"] = i.get("size")
    i["size"] = media.oriented_size(i["size"], o) if i.get("size") else i.get("size")
    i["orient"] = o
    if i["kind"] == "video":
        n = int(SETTINGS.get("preview_n", 40))
        dur = i.get("duration") or 0
        end = max(dur - 1.0, 0.0)                       # stay clear of the very last frame
        i["times"] = [round(end * k / max(n - 1, 1), 3) for k in range(n)] if dur > 1 else [0.0]
    return jsonify(i)


_FRAME_CACHE: "OrderedDict[tuple, bytes]" = OrderedDict()
_FRAME_LOCK = threading.Lock()


@app.get("/api/frame")
def frame():
    folder = _folder(request.args.get("folder"))
    f = _file(folder, request.args.get("name"))
    t = float(request.args.get("t", 0) or 0)
    w = int(request.args.get("w", 0) or 0)            # 0 = full resolution
    fast = request.args.get("fast", "1") == "1"
    o = orient_of(folder, K(folder, f))                # pictures are shown turned, as they will be processed
    key = (str(f), f.stat().st_mtime, round(t, 3), w, fast, json.dumps(o))
    with _FRAME_LOCK:
        data = _FRAME_CACHE.get(key)
        if data is not None:
            _FRAME_CACHE.move_to_end(key)
    if data is None:
        im = media.orient_image(media.grab_frame(f, t, width=w or None, fast=fast), o)
        if w and o and o["rot"] in (90, 270) and im.width > w:     # keep the asked width after turning
            im = im.resize((w, max(1, round(im.height * w / im.width))), Image.BOX)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88 if w else 93)
        data = buf.getvalue()
        with _FRAME_LOCK:
            _FRAME_CACHE[key] = data
            while len(_FRAME_CACHE) > 400:
                _FRAME_CACHE.popitem(last=False)
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/adjust-preview")
def adjust_preview():
    """One frame (the drawn area when there is one) with the adjustments in the query applied – the same maths
    as the processing. ?folder&name&t&brightness&contrast&gamma&saturation&grayscale&w"""
    folder = _folder(request.args.get("folder"))
    f = _file(folder, request.args.get("name"))
    t = float(request.args.get("t", 0) or 0)
    w = min(int(request.args.get("w", 520) or 520), 1600)
    im = media.orient_image(media.grab_frame(f, t, fast=True).convert("RGB"), orient_of(folder, K(folder, f)))
    roi = media.load_rois(folder).get(K(folder, f)) if SETTINGS["tasks"].get("crop") else None
    if roi and roi.get("shape") != "full":
        x0, y0, cw, ch = media.crop_box(roi)
        im = im.crop((x0, y0, x0 + cw, y0 + ch))
    if im.width > w:
        im = im.resize((w, max(1, round(im.height * w / im.width))), Image.BOX)
    q = request.args
    adj = {k: q.get(k) for k in ("brightness", "contrast", "gamma", "saturation")}
    adj["grayscale"] = q.get("grayscale") in ("1", "true")
    side = q.get("side", "after")
    out = im if side == "before" else media.adjust_image(im, adj)
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=90)
    return Response(buf.getvalue(), mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


# ============================================================================ fast preview copies
PROXY_DIR = DATA_DIR / "previews"
PROXY_MAX_BYTES = 4 * 1024 ** 3          # keep at most ~4 GB of preview copies (oldest used go first)


class Proxies:
    """Makes preview copies one at a time in the background; the video you look at goes first."""

    def __init__(self):
        self.lock = threading.Lock()
        self.queue: list = []            # [(key, src)]
        self.state: dict = {}            # key -> {"state": making|ready|failed|queued, "progress", "error"}
        self.cancel = threading.Event()
        self.procs: set = set()
        self.thread = None

    def path(self, key):
        return PROXY_DIR / f"{key}.mp4"

    def status(self, src, first=False) -> dict:
        key = media.proxy_key(src)
        if self.path(key).exists():
            try:
                os.utime(self.path(key))           # recently used: kept when cleaning up
            except OSError:
                pass
            return dict(state="ready", key=key, progress=1.0)
        with self.lock:
            st = self.state.get(key)
            if st and st["state"] == "failed":
                return dict(st, key=key)
            if not st:
                self.state[key] = st = dict(state="queued", progress=0.0)
                self.queue.append((key, src))
            if first:                      # the one on screen goes first
                self.queue.sort(key=lambda q: q[0] != key)
            if not self.thread or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._work, daemon=True)
                self.thread.start()
            return dict(st, key=key, waiting=[k for k, _ in self.queue].index(key) if key in [k for k, _ in self.queue] else 0)

    def _work(self):
        while True:
            with self.lock:
                if not self.queue:
                    return
                key, src = self.queue.pop(0)
                st = self.state[key]
                st["state"] = "making"
            def prog(f, st=st):
                st["progress"] = round(f, 3)
            try:
                ok, err = media.make_proxy(src, self.path(key), progress=prog, cancel=self.cancel, procs=self.procs)
            except Exception as exc:  # noqa: BLE001
                ok, err = False, str(exc)
            with self.lock:
                if ok:
                    st.update(state="ready", progress=1.0)
                    self.state.pop(key, None)
                else:
                    st.update(state="failed", error=err[-300:])
            self._cleanup()

    def _cleanup(self):
        try:
            files = sorted(PROXY_DIR.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)
            total = 0
            for f in files:
                total += f.stat().st_size
                if total > PROXY_MAX_BYTES:
                    f.unlink(missing_ok=True)
                    (f.with_suffix(".jpg")).unlink(missing_ok=True)
        except OSError:
            pass


PROXIES = Proxies()


@app.get("/api/preview-video")
def preview_video():
    """How the page can show this video quickly. ?folder&name ->
    {mode: "direct"|"proxy"|"making"|"frames", url, progress, waiting, filmstrip}"""
    folder = _folder(request.args.get("folder"))
    f = _file(folder, request.args.get("name"))
    if media.media_kind(f) != "video":
        return jsonify(mode="frames")
    info = media.media_info(f)
    if media.browser_playable(f):
        tok = _media_token(f, "direct")
        return jsonify(mode="direct", url=f"/api/media/{tok}", filmstrip=f"/api/filmstrip/{tok}",
                       duration=info.get("duration"), fps=info.get("fps"))
    st = PROXIES.status(f, first=True)
    if st["state"] == "ready":
        tok = _media_token(PROXIES.path(st["key"]), "proxy", duration=info.get("duration"))
        return jsonify(mode="proxy", url=f"/api/media/{tok}", filmstrip=f"/api/filmstrip/{tok}",
                       duration=info.get("duration"), fps=info.get("fps"))
    return jsonify(mode="making" if st["state"] in ("making", "queued") else "frames", progress=st.get("progress", 0),
                   waiting=st.get("waiting", 0), error=st.get("error"), state=st["state"])


@app.post("/api/preview-video/prepare")
def preview_prepare():
    """Body: {folder, names} – queue preview copies for these videos (in this order) so they are ready in time."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    n = 0
    for name in d.get("names") or []:
        try:
            f = _file(folder, name)
            if media.media_kind(f) == "video" and not media.browser_playable(f):
                PROXIES.status(f); n += 1
        except Exception:  # noqa: BLE001
            pass
    return jsonify(queued=n)


_MEDIA: dict = {}


def _media_token(path, kind, duration=None) -> str:
    """Short-lived name for a file the page may load (so no file paths travel in URLs)."""
    p = path if isinstance(path, media.Joined) else Path(path)
    tok = media.proxy_key(p) + ("d" if kind == "direct" else "p")
    _MEDIA[tok] = dict(path=str(p) if not isinstance(p, media.Joined) else None, src=p, duration=duration)
    return tok


@app.get("/api/media/<tok>")
def media_file(tok):
    """The video itself, with range requests (the browser seeks inside it)."""
    m = _MEDIA.get(tok)
    if not m or not m["path"]:
        return jsonify(error="unknown"), 404
    return send_file(m["path"], mimetype="video/mp4", conditional=True, max_age=0)


@app.get("/api/filmstrip/<tok>")
def filmstrip(tok):
    """Small pictures along the whole video for the time bar (made once, from the preview copy)."""
    m = _MEDIA.get(tok)
    if not m or not m["path"]:
        return jsonify(error="unknown"), 404
    PROXY_DIR.mkdir(parents=True, exist_ok=True)
    out = PROXY_DIR / f"{tok}.jpg"
    if not out.exists():
        dur = m.get("duration") or media.media_info(m["path"]).get("duration")
        if not media.make_filmstrip(Path(m["path"]), out, dur or 0):
            return jsonify(error="no filmstrip"), 404
    return send_file(out, mimetype="image/jpeg", max_age=3600)


# ============================================================================ routes: cut in time
@app.get("/api/cuts")
def get_cuts():
    folder = _folder(request.args.get("folder"))
    return jsonify(cuts=media.load_cuts(folder))


@app.post("/api/cuts")
def set_cuts():
    """Body: {folder, name, windows: [[start, end], …]} -> kept time windows of one video (cuts.json)."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    f = _file(folder, d.get("name"))
    wins = media.clean_windows(d.get("windows"), media.media_info(f).get("duration"))
    cuts = media.load_cuts(folder)
    cuts[K(folder, f)] = wins
    media.save_cuts(folder, cuts)
    return jsonify(windows=wins)


@app.post("/api/cuts/copy")
def copy_cuts():
    """Body: {folder, name, targets: [names]} -> the same windows on the other videos (shortened to their length)."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    cuts = media.load_cuts(folder)
    wins = cuts.get(d.get("name")) or []
    done = []
    for n in d.get("targets") or []:
        if n == d.get("name"):
            continue
        try:
            f = _file(folder, n)
        except Exception:  # noqa: BLE001
            continue
        if media.media_kind(f) != "video":
            continue
        cuts[K(folder, f)] = media.clean_windows(wins, media.media_info(f).get("duration"))
        done.append(K(folder, f))
    media.save_cuts(folder, cuts)
    return jsonify(copied=done, cuts=cuts)


# ============================================================================ routes: joined videos
def _video_row(folder: Path, p: Path) -> dict:
    i = media.media_info(p)
    return dict(name=K(folder, p), duration=i.get("duration"), size=i.get("size"), fps=i.get("fps"), codec=i.get("codec"),
                audio=i.get("audio"), created=i.get("created"), bytes=p.stat().st_size)


@app.get("/api/joins")
def get_joins():
    """Videos of the folder, the saved groups and suggested groups (split recordings)."""
    folder = _folder(request.args.get("folder"))
    vids = [p for p in media_files(folder) if media.media_kind(p) == "video"]
    rows, bad = [], []
    for p in vids:
        try:
            rows.append(_video_row(folder, p))
        except Exception:  # noqa: BLE001
            bad.append(K(folder, p))
    ok = [folder / r["name"] for r in rows]
    groups = _groups(folder)
    for g in groups:
        g["problems"] = media.joined_problems([media.media_info(folder / n) for n in g["parts"]])
    return jsonify(videos=rows, unreadable=bad, groups=groups, saved=(folder / "joins.json").exists(),
                   suggestions=media.suggest_joins(ok, folder))


@app.post("/api/joins")
def set_joins():
    """Body: {folder, groups: [{name, parts}]} -> saved in <folder>/joins.json."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    vids = {K(folder, p) for p in media_files(folder) if media.media_kind(p) == "video"}
    clean, seen, used = [], set(), set()
    for g in d.get("groups") or []:
        name = re.sub(r'[\\/:*?"<>|]+', "_", str(g.get("name") or "").strip()).strip(". ")
        parts = [n for n in g.get("parts") or [] if n in vids and n not in used]
        if not name or len(parts) < 2:
            continue
        k = 2
        base = name
        while name.lower() in seen:
            name = f"{base}_{k}"; k += 1
        seen.add(name.lower()); used.update(parts)
        clean.append(dict(name=name, parts=parts))
    media.save_joins(folder, clean)
    for g in clean:
        g["problems"] = media.joined_problems([media.media_info(folder / n) for n in g["parts"]])
    return jsonify(groups=clean)


# ============================================================================ routes: ROIs
_ROI_LOCK = threading.Lock()


@app.post("/api/roi")
def set_roi():
    """Body: {folder, name, shape, points} -> computed ROI saved in <folder>/rois.json.
    shape null -> ROI removed."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    f = _file(folder, d.get("name"))
    key = K(folder, f)
    with _ROI_LOCK:
        rois = media.load_rois(folder)
        if not d.get("shape"):
            rois.pop(key, None)
            roi = None
        else:
            W, H = osize(folder, f)
            roi = media.roi_from_points(d["shape"], d.get("points") or [], W, H)
            if roi is None:
                raise ValueError("Not enough points for this shape.")
            if d["shape"] != "full":
                roi["points"] = [[round(float(x), 2), round(float(y), 2)] for x, y in d["points"]]
            rois[key] = roi
        media.save_rois(folder, rois)
    return jsonify(roi=roi)


@app.post("/api/roi/copy")
def copy_roi():
    """Copy one file's ROI to other files. Body: {folder, name, targets: "missing"|"all", names: [optional subset]}"""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    f = _file(folder, d.get("name"))
    fk = K(folder, f)
    with _ROI_LOCK:
        rois = media.load_rois(folder)
        src = rois.get(fk)
        if not src:
            raise ValueError("This file has no saved ROI yet.")
        copied, skipped = [], []
        only = set(d["names"]) if isinstance(d.get("names"), list) else None
        for pk, p in sources(folder).items():
            if pk == fk or (only is not None and pk not in only) or (d.get("targets") != "all" and pk in rois):
                continue
            try:
                W, H = osize(folder, p)
            except Exception:
                skipped.append(pk); continue
            if (W, H) != (src["W"], src["H"]):
                skipped.append(pk); continue
            rois[pk] = dict(src)
            copied.append(pk)
        media.save_rois(folder, rois)
    return jsonify(copied=copied, skipped=skipped)


@app.post("/api/orient")
def set_orient():
    """Turn / mirror a file (and optionally others). Body: {folder, name, action: right|left|flip|reset,
    names: [other files to give the same orientation]}. Drawn areas move with the picture (stay on the same content)."""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    f = _file(folder, d.get("name"))
    key = K(folder, f)
    with _ROI_LOCK:
        ors = media.load_orient(folder)
        rois = media.load_rois(folder)
        old = media.clean_orient(ors.get(key))
        new = media.turn_orient(old, d.get("action")) if d.get("action") != "same" else old
        srcs = sources(folder)
        targets = [key] + [n for n in (d.get("names") or []) if n != key and n in srcs]
        for n in targets:
            o0 = media.clean_orient(ors.get(n))
            if rois.get(n):
                rois[n] = media.reorient_roi(rois[n], o0, new, media.media_info(srcs[n])["size"])
            if new:
                ors[n] = new
            else:
                ors.pop(n, None)
        media.save_orient(folder, ors)
        media.save_rois(folder, rois)
    W, H = osize(folder, f)
    return jsonify(orient=new, words=media.orient_words(new), roi=rois.get(key), size=[W, H], changed=targets)


# ============================================================================ processing jobs
class Runner:
    def __init__(self):
        self.lock = threading.Lock()
        self.jobs: list[dict] = []
        self.cancel = threading.Event()
        self.procs: set = set()
        self.batch = None

    def busy(self):
        return any(j["status"] in ("queued", "running") for j in self.jobs)


RUN = Runner()


def cancel_all():
    RUN.cancel.set()
    for p in list(RUN.procs):
        try:
            p.kill()
        except Exception:
            pass


def _job_update(job, **kw):
    with RUN.lock:
        job.update(kw)


def orient_of(folder: Path, key: str):
    return media.clean_orient(media.load_orient(folder).get(key))


def osize(folder: Path, f) -> tuple:
    """Width × height of the file as shown and processed – i.e. after turning it (orientation.json)."""
    return media.oriented_size(media.media_info(f)["size"], orient_of(folder, K(folder, f)))


def picture_changes(s) -> bool:
    """Does any chosen tool change the pictures/frames? (If not, videos can often be copied without any loss.)"""
    t = s["tasks"]
    return bool(t.get("trim") or t.get("crop") or t.get("resize") or t.get("fps") or adjust_of(s))


def video_plan(src, s, orient=None) -> tuple:
    """(extension, codec, copy) for one video: copy = the video data goes into the new file unchanged."""
    if only_join(s):
        return media.output_ext("video", src, s, copy=True), (media.media_info(src).get("codec") or "h264"), True
    if s["background"] == "transparent" and s["tasks"].get("crop"):
        return "." + s["transparent_video_format"], "alpha", False
    ext, codec = media.video_target(s.get("video_format", "mp4"), src)
    copy = not picture_changes(s) and not orient and media.can_copy(src, ext, codec)
    return ext, codec, copy


def result_info(kind, dst: Path) -> dict:
    """What the new file really is (read back from the file)."""
    try:
        if kind == "video":
            i = media.video_info(dst)
            return dict(w=i["size"][0] if i.get("size") else None, h=i["size"][1] if i.get("size") else None,
                        fps=i.get("fps"), duration=i.get("duration"), codec=i.get("codec"), audio=i.get("audio"),
                        bytes=dst.stat().st_size, ext=dst.suffix.lower())
        with Image.open(dst) as im:
            return dict(w=im.width, h=im.height, bytes=dst.stat().st_size, ext=dst.suffix.lower(), mode=im.mode)
    except Exception:  # noqa: BLE001
        return {}


def adjust_of(s) -> dict | None:
    """The picture adjustments of these settings (None: task off or nothing changed)."""
    if not s["tasks"].get("adjust"):
        return None
    return media.clean_adjust({k: s[k] for k in ("brightness", "contrast", "gamma", "saturation", "grayscale")})


def _run_job(job, s, folder: Path, out_dir: Path):
    if RUN.cancel.is_set():
        _job_update(job, status="cancelled"); return
    _job_update(job, status="running", started=time.time(), text="starting")
    src = _file(folder, job["name"])
    dst = out_dir / job["output"]
    dst.parent.mkdir(parents=True, exist_ok=True)      # "same subfolders" layout
    tag = Path(job["output"]).with_suffix("").as_posix().replace("/", "_")
    try:
        if job["kind"] == "image":
            media.process_image(src, dst, job["roi"], tuple(job["size"]), job["canvas"], s["background"],
                                s["jpeg_quality"], post=job["post"], adjust=adjust_of(s), orient=job.get("orient"))
            _job_update(job, status="done", progress=1.0, text="done", finished=time.time(),
                        result=result_info("image", dst),
                        quality=media.quality_verdict("image", False, None, image_ext=dst.suffix.lower(),
                                                      jpeg_quality=s["jpeg_quality"]))
            return
        def prog(frac, text):
            _job_update(job, progress=round(frac, 4), text=text)
        ok, mode, err = media.process_video(
            src, dst, job["roi"], tuple(job["size"]), job["canvas"], job["fps"], s["background"],
            s["crf"], s["preset"], s["hwaccel"], s["audio"], work_dir=out_dir / "_logs",
            log_path=out_dir / "_logs" / (tag + ".log"), progress=prog, cancel=RUN.cancel, procs=RUN.procs,
            post=job["post"], copy=job.get("copy", False), adjust=adjust_of(s), windows=job.get("windows"),
            codec=job.get("codec") or "h264", orient=job.get("orient"))
        if ok:
            _job_update(job, status="done", progress=1.0, text=f"done · {mode}", finished=time.time(),
                        result=result_info("video", dst),
                        quality=media.quality_verdict("video", job.get("copy", False), job.get("codec"), s["crf"],
                                                      image_ext=dst.suffix.lower()))
        elif RUN.cancel.is_set():
            _job_update(job, status="cancelled", text="cancelled")
        else:
            _job_update(job, status="failed", text=err or "failed", finished=time.time())
    except Exception as e:  # noqa: BLE001
        _job_update(job, status="failed", text=str(e)[:300], finished=time.time())


def _write_params(folder, out_dir, jobs, s):
    p = out_dir / "processing_params.json"
    try:
        params = json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        params = {}
    params.setdefault("files", {})
    for j in jobs:
        if j["status"] != "done":
            continue
        joined = None
        if j.get("parts"):
            joined = dict(parts=j["parts"], note="the parts were played one after the other; part_start_s = where "
                          "each part starts in the joined video (time 0 = start of the first part)")
        if j.get("copy"):
            params["files"][j.get("key", j["name"])] = dict(
                output=j["output"], tasks=s["tasks"], joined=joined, result=j.get("result"), quality=j.get("quality"),
                how=("parts copied one after the other" if joined else "video data copied into the new file") +
                    ", nothing re-encoded (pictures, frame rate and size unchanged, no quality loss)",
                processed=time.strftime("%Y-%m-%d %H:%M:%S"))
            continue
        x0, y0, w, h = media.crop_box(j["roi"])
        sw, sh = j["size"]
        fw, fh = j["post"] or j["size"]
        cw, ch = j["canvas"] or (fw, fh)
        # where pixel (0,0) of the scaled crop lands in the output (negative when "fill" cut the edges)
        ox = (cw - fw) // 2 - (sw - fw) // 2
        oy = (ch - fh) // 2 - (sh - fh) // 2
        params["files"][j.get("key", j["name"])] = dict(
            output=j["output"], tasks=s["tasks"],
            orientation=dict(j.get("orient") or {"rot": 0, "flip": False},
                             note="applied first: turned clockwise by rot degrees, then mirrored left-right if flip; "
                                  "the area (roi) and all pixel numbers below are in the turned picture"),
            roi=j["roi"], crop_origin_in_px=[x0, y0], crop_size_in_px=[w, h],
            roi_size_out_px=[sw, sh], scale_out_per_in=[sw / w, sh / h],
            roi_offset_out_px=[ox, oy], output_size=[cw, ch],
            fps=j["fps"] if j["kind"] == "video" else None, background=s["background"],
            resampling=("none (pixels copied)" if (sw, sh) == (w, h) else
                        "area averaging (each new pixel = mean of the original pixels it covers)"
                        if media.resample_method((w, h), (sw, sh)) == "area" else "bicubic interpolation (enlarged)"),
            adjustments=(dict(adjust_of(s), formula="luma: v = contrast·(Y/255 − 0.5) + 0.5 + brightness; "
                              "Y' = 255·v^(1/gamma) (video range); colour: (C − 128)·saturation + 128")
                         if adjust_of(s) else None),
            frame_selection=(f"original frame on screen at every 1/{j['fps']:g} s (last frame at or before each tick, "
                             f"first frame kept: result frame n = original frame at n/fps); no blending or interpolation"
                             if j["kind"] == "video" and j["fps"] else None),
            saved_as=dict(codec=j.get("codec"), quality_number=s["crf"] if j["kind"] == "video" else s["jpeg_quality"]),
            quality=j.get("quality"), result=j.get("result"),
            processed=time.strftime("%Y-%m-%d %H:%M:%S"))
        if joined:
            params["files"][j.get("key", j["name"])]["joined"] = joined
        if j.get("windows"):
            params["files"][j.get("key", j["name"])]["time_windows_s"] = dict(
                kept=j["windows"], how=("one window: the video starts at its start" if len(j["windows"]) == 1 else
                                        "the windows are put one after the other, without gaps"),
                note="time 0 in the result = the start of the first window in the original")
    params["how_to_map_back"] = ("x_original = (x_output - roi_offset_out_px[0]) / scale_out_per_in[0] + "
                                 "crop_origin_in_px[0]   (same for y with index 1)")
    p.write_text(json.dumps(params, indent=2))


def make_plan(folder: Path, s: dict, names=None) -> dict:
    """What a run would make, shared by Process and the before/after preview: the files, their areas, and per file
    the scaled size / centre cut / canvas (plan_outputs)."""
    tasks = s["tasks"]
    copy = only_join(s)
    rois = media.load_rois(folder) if tasks["crop"] else {}
    all_files = sources(folder, s)
    bad = [n for n, p in all_files.items() if isinstance(p, media.Joined) and media.media_info(p)["problems"]]
    if bad and names is not None and any(n in bad for n in names):
        raise ValueError("These videos can't be joined: " + "; ".join(
            f"{all_files[n].label}: {', '.join(media.media_info(all_files[n])['problems'])}" for n in bad if n in names)
            + ". Change the groups in the Join step.")
    names = [n for n in (names if names is not None else [n for n in all_files if n not in bad]) if n in all_files]
    ors = media.load_orient(folder)
    if copy and any(media.clean_orient(ors.get(n)) for n in names):
        copy = False                                   # a turned video has to be re-made, it can't be copied
    plan_rois, skipped = {}, []
    for n in names:
        roi = rois.get(n)
        if copy:
            plan_rois[n] = None; continue
        if roi is None and (not tasks["crop"] or s["no_roi"] == "full"):
            W, H = osize(folder, all_files[n])
            roi = media.roi_from_points("full", [], W, H)
        if roi is None:
            skipped.append(n); continue
        plan_rois[n] = roi
    if not plan_rois:
        raise ValueError("Nothing to process: none of the selected files has an area drawn "
                         "(draw one, or set 'Files without area' to 'whole frame').")
    if any(media.media_kind(n) == "video" for n in plan_rois) and not media.FFMPEG:
        raise RuntimeError("ffmpeg is needed for videos but was not found (see Help → System check).")
    # "same size for all" only means something when cropping or resizing (otherwise pictures keep their size)
    uniform = s["uniform"] and (tasks["crop"] or tasks["resize"])
    plan = {} if copy else media.plan_outputs(plan_rois, list(plan_rois),
                                              {**s, "resize": tasks["resize"], "uniform": uniform})
    return dict(all_files=all_files, plan_rois=plan_rois, skipped=skipped, plan=plan, copy=copy, names=names)


_PREVIEWS: dict = {}          # token -> what /api/result-preview has to draw


@app.post("/api/predict")
def predict():
    """Before → after for one file of the planned run (same planning as Process). Body: {folder, names, name}"""
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    s = dict(SETTINGS)
    t = s["tasks"]
    P = make_plan(folder, s, d.get("names"))
    name = d.get("name") if d.get("name") in P["plan_rois"] else next(iter(P["plan_rois"]))
    src = P["all_files"][name]
    info = media.media_info(src)
    kind = info["kind"]
    roi = P["plan_rois"][name]
    pl = P["plan"].get(name) or {}
    o = orient_of(folder, name)
    W, H = info["size"]
    before = dict(kind=kind, w=W, h=H, fps=info.get("fps"), duration=info.get("duration"), codec=info.get("codec"),
                  ext=(src.parts[0].suffix if isinstance(src, media.Joined) else src.suffix).lower().lstrip("."),
                  audio=info.get("audio"), parts=len(src.parts) if isinstance(src, media.Joined) else 1)
    cuts = media.load_cuts(folder)
    stems = out_stems(P["all_files"], s)
    outs = outputs_for(src, kind, s, cuts, P["copy"], name, stems[name])
    OW, OH = media.oriented_size((W, H), o)
    if P["copy"]:
        aw, ah = W, H
    else:
        size = pl.get("post") or pl.get("size") or (W, H)
        aw, ah = pl.get("canvas") or size
    fps_out = before["fps"]
    if kind == "video" and t.get("fps") and s.get("fps") and (not fps_out or s["fps"] < fps_out):
        fps_out = s["fps"]
    durs = [sum(b - a for a, b in w) if w else before["duration"] for _, w, _ in outs]
    x0, y0, cw, ch = media.crop_box(roi) if roi else (0, 0, OW, OH)
    ext = Path(outs[0][0]).suffix.lstrip(".")
    if kind == "video":
        _, vcodec, vcopy = video_plan(src, s, o)
        codec_out = before["codec"] if vcopy else ("prores" if vcodec == "alpha" and ext == "mov"
                                                   else "vp9" if vcodec == "alpha" else vcodec)
        quality = media.quality_verdict("video", vcopy, vcodec, s["crf"], image_ext="." + ext)
    else:
        vcopy, codec_out = False, ext
        quality = media.quality_verdict("image", False, None, image_ext="." + ext, jpeg_quality=s["jpeg_quality"])
    after = dict(kind=kind, w=aw, h=ah, scaled=list(pl.get("size") or (cw, ch)), area=[cw, ch],
                 area_shape=(roi or {}).get("shape", "full"), canvas=bool(pl.get("canvas")), fps=fps_out,
                 durations=durs, results=[o for o, _, _ in outs], ext=ext, codec=codec_out,
                 audio=bool(before["audio"] and s.get("audio")), copy=vcopy, quality=quality,
                 pictures_changed=picture_changes(s) or bool(o), orient=o, orient_words=media.orient_words(o))
    # picture: a frame (start of the first kept window, else a third into the video) made like the result
    w0 = outs[0][1][0][0] if outs[0][1] else ((before["duration"] or 0) / 3 if kind == "video" else 0)
    token = uuid.uuid4().hex[:12]
    _PREVIEWS[token] = dict(folder=str(folder), name=name, t=w0, roi=roi, pl=pl, copy=P["copy"], orient=o,
                            adjust=adjust_of(s), background=s["background"])
    while len(_PREVIEWS) > 40:
        _PREVIEWS.pop(next(iter(_PREVIEWS)))
    return jsonify(name=name, before=before, after=after, token=token, t=w0,
                   names=list(P["plan_rois"]), skipped=P["skipped"])


@app.get("/api/result-preview")
def result_preview():
    """?token&side=before|after – the original frame, or the same frame through crop, scale, adjust and borders."""
    pv = _PREVIEWS.get(request.args.get("token", ""))
    if not pv:
        raise FileNotFoundError("Preview expired – reload the page.")
    folder = Path(pv["folder"])
    f = _file(folder, pv["name"])
    im = media.grab_frame(f, max(pv["t"] - 0.001, 0)).convert("RGB")
    if request.args.get("side") == "after" and not pv["copy"]:
        pl = pv["pl"]
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "f.png", Path(tmp) / "r.png"
            im.save(src)
            media.process_image(src, dst, pv["roi"], tuple(pl.get("size")), pl.get("canvas"), pv["background"],
                                95, post=pl.get("post"), adjust=pv["adjust"], orient=pv.get("orient"))
            res = Image.open(dst)
            res.load()
        if res.mode in ("RGBA", "LA"):     # transparent outside: show it on a chequerboard
            board = Image.new("RGB", res.size, (235, 235, 235))
            sq = max(8, min(res.size) // 24)
            for yy in range(0, res.height, sq):
                for xx in range((yy // sq) % 2 * sq, res.width, 2 * sq):
                    board.paste((205, 205, 205), (xx, yy, xx + sq, yy + sq))
            board.paste(res, (0, 0), res)
            res = board
        im = res.convert("RGB")
    w = int(request.args.get("w", 640) or 640)
    if im.width > w:
        im = im.resize((w, max(1, round(im.height * w / im.width))), Image.BOX)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return Response(buf.getvalue(), mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/process")
def process():
    d = request.get_json(force=True) or {}
    folder = _folder(d.get("folder"))
    if RUN.busy():
        raise RuntimeError("Already processing – wait for it to finish or cancel it.")
    s = dict(SETTINGS)
    if s["background"] != "transparent":
        media.parse_color(s["background"])
    out_dir = output_dir_for(folder, s)
    # files that already have a result: "skip" them, "replace" them, or put everything in a "new" folder
    existing = d.get("existing", "replace" if s.get("overwrite") else "skip")
    if existing == "new":
        out_dir = next_free_dir(out_dir)
    s["overwrite"] = existing == "replace"
    if out_dir.resolve() == folder.resolve():
        raise ValueError("The output folder must be different from the input folder.")
    tasks = s["tasks"]
    if not any(tasks.values()):
        raise ValueError("Choose at least one thing to do on the Home screen (join, crop, resize or frame rate).")
    P = make_plan(folder, s, d.get("names"))
    all_files, plan_rois, skipped, plan, copy = P["all_files"], P["plan_rois"], P["skipped"], P["plan"], P["copy"]
    fps = (s["fps"] or None) if tasks["fps"] else None
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    cuts = media.load_cuts(folder)
    stems = out_stems(all_files, s)
    for n, roi in plan_rois.items():
        src = all_files[n]
        kind = media.media_kind(src)
        pl = plan.get(n) or dict(size=(0, 0), post=None, canvas=None)
        outs = outputs_for(src, kind, s, cuts, copy, n, stems[n])
        vcodec, vcopy = (video_plan(src, s, orient_of(folder, n))[1:] if kind == "video" else (None, False))
        for output, wins, wlabel in outs:
            job = dict(id=uuid.uuid4().hex[:8], name=n, kind=kind, output=output, roi=roi, size=list(pl["size"]),
                       post=list(pl["post"]) if pl["post"] else None, canvas=list(pl["canvas"]) if pl["canvas"] else None,
                       fps=fps if kind == "video" else None, status="queued", progress=0.0, text="waiting", copy=vcopy,
                       codec=vcodec, windows=wins, key=n if len(outs) == 1 else f"{n} [{wlabel}]",
                       orient=orient_of(folder, n))
            if isinstance(src, media.Joined):
                job.update(label=src.key[: -len(media.JOIN_SUFFIX)], parts=[dict(name=p["name"], part_start_s=p["start"], duration_s=p["duration"])
                                                   for p in media.media_info(src)["parts"]])
            if wins:
                job["label"] = f"{job.get('label') or n} · {wlabel}"
            if (out_dir / output).exists() and not s["overwrite"]:
                job.update(status="skipped", progress=1.0, text="done before – kept as it was")
            jobs.append(job)
    with RUN.lock:
        RUN.jobs = jobs
        RUN.cancel.clear()
        RUN.batch = dict(folder=str(folder), output_dir=str(out_dir), started=time.time(), skipped_no_roi=skipped)

    def go():
        todo = [j for j in jobs if j["status"] == "queued"]
        # images are quick: do them first, then the videos in parallel
        todo.sort(key=lambda j: j["kind"] != "image")
        with ThreadPoolExecutor(max_workers=max(1, int(s["parallel"]))) as ex:
            list(ex.map(lambda j: _run_job(j, s, folder, out_dir), todo))
        _write_params(folder, out_dir, jobs, s)
        with RUN.lock:
            RUN.batch["finished"] = time.time()
    threading.Thread(target=go, daemon=True).start()
    return jsonify(jobs=jobs, batch=RUN.batch)


@app.get("/api/jobs")
def jobs():
    with RUN.lock:
        return jsonify(jobs=[{k: v for k, v in j.items() if k != "roi"} for j in RUN.jobs],
                       batch=RUN.batch, busy=RUN.busy())


@app.post("/api/cancel")
def cancel():
    cancel_all()
    with RUN.lock:
        for j in RUN.jobs:
            if j["status"] == "queued":
                j.update(status="cancelled", text="cancelled")
    return jsonify(ok=True)


# ============================================================================ updates (see updater.py)
UPDATE_CACHE_HOURS = 12
SERVER = {"srv": None, "restart": False}
UPDATE_JOB = {"running": False, "result": None, "error": None}


def _set(**kw):
    with SETTINGS_LOCK:
        SETTINGS.update(kw)
        save_settings(SETTINGS)


@app.get("/api/update/check")
def update_check():
    """Ask GitHub whether a newer version exists. Cached for 12 hours unless ?force=1."""
    force = request.args.get("force") == "1"
    if not force and request.args.get("auto") == "1" and not SETTINGS.get("update_check"):
        return jsonify(skipped=True, current=VERSION)
    cached = SETTINGS.get("update_cache") or {}
    if not force and cached.get("current") == VERSION and time.time() - cached.get("ts", 0) < UPDATE_CACHE_HOURS * 3600:
        return jsonify({**cached, "cached_result": True})
    try:
        info = updater.check(current=VERSION)
    except updater.UpdateError as exc:
        return jsonify(error=str(exc)), 502
    info["ts"] = time.time()
    _set(update_cache=info)
    return jsonify(info)


def _remember_update(res, notes=""):
    _set(just_updated={"version": res.get("installed"), "previous": res.get("previous"),
                       "notes": notes or "", "warning": res.get("warning", "")}, update_cache={})


def _update_job(info):
    try:
        res = updater.install(info, BACKUP_DIR)
        _remember_update(res, info.get("notes", ""))
        res["restart"] = res.get("installed") != VERSION or bool(res.get("git"))
        UPDATE_JOB["result"] = res
    except updater.UpdateError as exc:
        UPDATE_JOB["error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - shown in the Updates window
        UPDATE_JOB["error"] = f"The update failed: {exc}"
    finally:
        updater._progress("done")
        UPDATE_JOB["running"] = False


@app.post("/api/update/install")
def update_install():
    """Install the newest version in the background; the page follows /api/update/progress."""
    if UPDATE_JOB["running"]:
        return jsonify(started=True, already=True)
    if RUN.busy():
        raise RuntimeError("Files are being processed – wait for them to finish (or cancel) before updating.")
    try:
        info = updater.check(current=VERSION)
    except updater.UpdateError as exc:
        return jsonify(error=str(exc)), 502
    if not info.get("available"):
        return jsonify(error=f"You already have the latest version ({VERSION})."), 400
    updater.PROGRESS.clear()
    updater._progress("start")
    UPDATE_JOB.update(running=True, result=None, error=None, latest=info.get("latest"))
    threading.Thread(target=_update_job, args=(info,), daemon=True).start()
    return jsonify(started=True, latest=info.get("latest"))


@app.get("/api/update/progress")
def update_progress():
    return jsonify(running=UPDATE_JOB["running"], result=UPDATE_JOB["result"], error=UPDATE_JOB["error"],
                   latest=UPDATE_JOB.get("latest"), **{k: v for k, v in updater.PROGRESS.items() if k != "t"})


@app.post("/api/update/seen")
def update_seen():
    _set(just_updated={})
    return jsonify(ok=True)


@app.post("/api/update/restart")
def update_restart():
    if SERVER["srv"] is None:
        raise RuntimeError("Restart CropKit yourself: close its Terminal window and open the start file again.")
    cancel_all()
    SERVER["restart"] = True
    threading.Timer(0.6, SERVER["srv"].shutdown).start()
    return jsonify(ok=True)


def startup_update(open_browser: bool):
    """Install a new version before the app starts, when "Install updates automatically" is on.
    Quick and silent when offline; never blocks the start for more than a few seconds.
    Git copies are updated by the start file (git pull) instead."""
    if updater.is_git_checkout() or not (SETTINGS.get("update_auto") and SETTINGS.get("update_check")):
        return
    cached = SETTINGS.get("update_cache") or {}
    if cached.get("current") == VERSION and not cached.get("available") and time.time() - cached.get("ts", 0) < 6 * 3600:
        return
    try:
        info = updater.check(current=VERSION, timeout=6)
        info["ts"] = time.time()
        _set(update_cache=info)
        if not info.get("available"):
            return
        print(f"  Installing CropKit {info['latest']} (you had {VERSION})...")
        res = updater.install(info, BACKUP_DIR)
        _remember_update(res, info.get("notes", ""))
    except Exception as exc:  # noqa: BLE001 - an update problem must never stop the app from starting
        print(f"  (Update check skipped: {exc})")
        return
    print("  Done - starting the new version.\n")
    updater.relaunch(browser=open_browser)


# ============================================================================ start
def running_version(port) -> str | None:
    """Version of the CropKit already running on this port (None if none)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1) as r:
            d = json.loads(r.read())
            return d.get("version") or "?" if d.get("app") == "CropKit" else None
    except Exception:
        return None


def already_running(port) -> bool:
    return running_version(port) is not None


def stop_old_version(port) -> bool:
    """An older CropKit (started before an update, e.g. in the background by the app icon) is still running:
    stop it, so this new version can take over. Not while it is processing files."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/jobs", timeout=2) as r:
            if json.loads(r.read()).get("busy"):
                print("  An older CropKit is still processing files – it keeps running until they are done.")
                return False
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/quit", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        return False
    for _ in range(50):
        if port_free(port):
            return True
        time.sleep(0.2)
    return False


def port_free(port) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def main():
    ap = argparse.ArgumentParser(description="CropKit")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.port}"
    if os.environ.pop("CROPKIT_WAIT_PORT", ""):     # started by an update: the old version is still closing
        for _ in range(150):
            if port_free(a.port):
                break
            time.sleep(0.2)
    old = running_version(a.port)
    if old and old != VERSION:
        print(f"  CropKit {old} is still running – replacing it with {VERSION}...")
        if stop_old_version(a.port):
            old = None
    if old:
        print(f"CropKit is already running - opening {url}")
        if not a.no_browser:
            open_ui(url)
        return
    if not port_free(a.port):
        sys.exit(f"Port {a.port} is used by another program. Start with: python app.py --port {a.port + 1}")
    startup_update(open_browser=not a.no_browser)
    print(f"\n  CropKit {VERSION} is running – {url}")
    print(f"  ffmpeg: {media.FFMPEG or 'NOT FOUND (videos will not work)'}")
    print("  Close this window (or use Quit in the app) to stop CropKit.\n")
    import logging
    logging.getLogger("werkzeug").setLevel(logging.WARNING)      # no line per request in the terminal
    if not a.no_browser:
        threading.Timer(0.8, lambda: open_ui(url)).start()

    def _refresh_icons():
        try:
            launcher.refresh_launchers(a.port, LOG_PATH, VERSION)
        except Exception:  # noqa: BLE001 - never stop the app for an icon
            pass
    threading.Thread(target=_refresh_icons, daemon=True).start()
    from werkzeug.serving import make_server
    srv = make_server("127.0.0.1", a.port, app, threaded=True)
    SERVER["srv"] = srv
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        return
    finally:
        srv.server_close()
    if SERVER["restart"]:
        print("\n  Restarting CropKit with the new version...\n")
        if os.name == "nt" and updater.spawn_detached():
            print("  CropKit restarted in the background with the new version – you can close this window.\n")
            sys.stdout.flush()
            os._exit(0)
        updater.relaunch()       # the open window reconnects by itself
    print("\n  CropKit has stopped. You can close this window.\n")


if __name__ == "__main__":
    main()
