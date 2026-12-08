# CropKit

<img src="static/icons/icon-512.png" width="96" align="right" alt="CropKit icon">

**Join** split recordings, **cut in time**, **crop**, **resize**, change the **frame rate**, **convert to MP4** and **adjust brightness / contrast** of **videos and images** – one of these, or any combination – and save
them all in **one common format**: ready for tracking with [DeepLabCut](https://github.com/DeepLabCut/DeepLabCut),
smaller files to share, or clean clips and pictures for a **presentation**.

It runs **on your own computer** (Mac, Windows or Linux). The browser is only its window: nothing is uploaded anywhere.

- A **Home screen** where you pick what to do (Join / Cut in time / Crop / Resize / Frame rate / Convert & adjust) or a ready-made recipe.
- **Cut in time**: play and scrub even long 4K videos instantly (small preview copy), mark windows or keep X s before /
  Y s after a moment – frame-exact from the original; each window its own video or all in one.
- **One file or a whole folder**: open a single video/picture (“One file…”) or a folder.
- **Subfolders**: include the videos of all subfolders (one per day / animal…) and save all results in one folder
  (`day1/G12.MP4 → day1_G12.mp4`) or in the same subfolders.
- **Convert & adjust**: between file types and video formats (MP4/MOV/MKV/WebM/AVI; H.264, H.265, ProRes, lossless FFV1…),
  copied without loss when possible, with a clear quality report; brightness, contrast, midtones, colour, black & white.
- **Join split videos**: a recording that stopped and restarted (GoPro chapters `GX01…`/`GX02…`, `clip` + `clip_suite`,
  `part1`/`part2`…) becomes one video. Groups are suggested from names and recording times. Join only = lossless copy.
- Draw the area to keep: **circle**, **rectangle**, **square**, **polygon** (any shape) or the **whole frame**.
- Resize: fit inside a box, exact size (borders / fill / stretch) or a percentage.
- Outside the area: **black**, **white**, any **colour** or **transparent**.
- **Just the area** (smallest rectangle around it, no size to set) or **the same frame for every file**, area centred (DeepLabCut).
- Fast: preview frames load in the background; videos are processed in one ffmpeg pass,
  with the Mac's hardware decoder and several videos in parallel.
- Your original files are **never modified**.

Built-in help: click **? Help** in the app, or any **(i)** button next to a setting.

---

## Contents
1. [Install](#1-install)
2. [Start and stop](#2-start-and-stop)
3. [How to use it](#3-how-to-use-it)
4. [Settings](#4-settings)
5. [Output files](#5-output-files)
6. [DeepLabCut](#6-deeplabcut)
7. [Troubleshooting](#7-troubleshooting)
8. [Updating](#8-updating)
9. [For developers](#9-for-developers)
10. [Publishing a new version (maintainers)](#10-publishing-a-new-version-maintainers)

---

## 1. Install

You need **Python 3.10 or newer**. Everything else is installed automatically the first time.

### Mac
1. **Python**: open the Terminal app and type `python3 --version`. If it says `Python 3.10` or higher you're done;
   otherwise install it from <https://www.python.org/downloads/>.
2. **Get CropKit**: on GitHub click **Code → Download ZIP** and unzip it somewhere permanent
   (e.g. `Documents/CropKit`), or clone it: `git clone https://github.com/<your-name>/CropKit.git`.
3. **Double-click `start.command`.** The first time macOS may say it "can't be opened because it is from an
   unidentified developer": right-click the file → **Open** → **Open** (only needed once).
4. The first start takes about a minute (it installs what it needs). Then CropKit opens in its own window.

### Windows
1. **Python**: install it from <https://www.python.org/downloads/> and tick **"Add python.exe to PATH"**.
2. **Get CropKit** (Download ZIP, then right-click it → **Extract All…**, or `git clone`). Put it in a normal folder
   such as `C:\Users\<you>\CropKit` – better not inside OneDrive.
3. **Double-click `start.bat`.** If SmartScreen warns you: *More info* → *Run anyway*.
4. The first start shows its progress (1–3 minutes). CropKit's libraries are installed in `%USERPROFILE%\.cropkit\venv`,
   outside the CropKit folder, so OneDrive or linked folders can't get in the way.

### Video support (ffmpeg)
CropKit installs its own copy of ffmpeg (`imageio-ffmpeg`), so videos work out of the box. If you have ffmpeg
installed yourself (e.g. `brew install ffmpeg`), CropKit uses that one instead – it is usually faster on a Mac
because it supports the hardware video decoder. Check in **Help → System check**.

## 2. Start and stop

- **Install as an app (recommended)**: after the first start, open **⚙ Settings** (top right) →
  **Install CropKit as an app** and click **Install CropKit** in the browser tab that opens (needs Chrome, Edge or Brave).
  CropKit then has its own icon in the Dock / taskbar (Mac: Applications, Launchpad, Spotlight; Windows: Start menu), its own
  window and *Quit* in its menu – your normal browser windows never open with it. Keep it in the Dock: right-click its icon →
  Options → Keep in Dock.
  - If CropKit isn't running when you open the app, the app shows a **Start CropKit** button.
  - Optional: **Start CropKit in the background when I log in** (⚙ Settings), so the app opens instantly.
  - Without Chrome/Edge/Brave: ⚙ Settings → *Create a simple start icon instead*.
- **Start file**: double-click `start.command` (Mac) / `start.bat` (Windows). CropKit opens in a Chrome / Edge / Brave
  "app window" if one of them is installed, otherwise in your default browser, at <http://127.0.0.1:5056>.
- **Stop**: click **⏻ Quit** in the app, or close the Terminal window.
- If you close only the window, CropKit keeps running: double-click the start file again (it just reopens the window).
- If the folder is a `git clone`, the start file updates CropKit automatically (`git pull`).

## 3. How to use it

1. **Home** – click what you want to do: **🔗 Join split videos**, **⏳ Cut in time**, **✂️ Crop**, **⤡ Resize**, **⏱ Frame rate**, **🎨 Convert & adjust** (any combination), or a recipe.
2. **Choose your folder** (Open folder, or a recent folder). CropKit then guides you **one step at a time**
   (Back / Next at the bottom; click the CropKit logo to go back Home):
   **Join videos** (if you join) → **Files** (tick the files; *done before* = already processed) → **Cut in time** (if you cut) →
   **Draw areas** (if you crop) →
   **Settings** → **Review & process**.
   - **Join videos**: each group becomes one video, its parts played one after the other. CropKit suggests the groups
     (GoPro chapters, `…_suite`, `part 2`, consecutive recording times); rename, reorder (↑ ↓), remove (✕) or add (＋) parts.
     Parts must have the same picture size, frame rate and video format. From then on a joined video is one file: one area
     for the whole recording, the preview slider runs across all parts. Groups are saved in `joins.json` in your folder.
     With **only** Join chosen, the parts are copied end to end without re-encoding (same quality, same file type).
3. If you crop: **draw the area to keep** on each file, then **Save · next file** (<kbd>Enter</kbd>):

   | Shape | How |
   |---|---|
   | ◯ Circle | click 3 or more points on the edge (more = more precise) |
   | ▭ Rectangle / □ Square | click 2 opposite corners (click again to move the nearest corner) |
   | ⬠ Polygon | click the corners in order around the area |
   | ⛶ Whole frame | nothing to draw – only resize / reduce frame rate |

   - Drag a point to move it · drag the picture to move around · mouse wheel / pinch to zoom · <kbd>F</kbd> = fit.
   - For videos, the slider shows preview frames from start to end (<kbd>←</kbd> <kbd>→</kbd>); **🔍 Full resolution** loads the
     current moment at full size.
   - Camera didn't move? Choose **Same area for all files** at the top of the step: draw once, every file of the same
     size gets it (files of another size keep their own).
4. **Settings** – one card per thing you chose, with its main setting and a *How it's done* note; details under
   *More options*. Technical options (speed, app, updates) are in **⚙ Settings**.
5. **Review & process** – what will happen, in order. Files processed before? Choose: skip them, process them again, or
   save everything in a new folder. Then **▶ Process**.
6. **Done** – a summary of what was made, with *Show results*, *Process another folder* or *Change settings & run again*. One progress bar per file (%, time left, speed). New files go to `processed/` next to your files
   (or the output folder you chose).

**Turning (⟲ ⟳ ⇋ ↺)** – a camera mounted sideways or upside down? Use the buttons on the picture (in Cut in time,
Draw areas and Review) to turn a file by 90° or mirror it; *all files* does it for every selected file. Turning is
done first and is lossless: you draw on the turned picture and the result is saved turned. Turning after drawing an
area moves the area with the picture. The turn of each file is saved in `orientation.json`. In Cut in time you can
also zoom (+ / −, mouse wheel, drag).

The areas you draw are saved in `rois.json` next to your files, so you can stop and continue later,
or process the same files again with different settings.

**Order of the steps.** Whatever you combine, CropKit works in one pass in this order:
**join → cut in time → drop frames → turn → crop → resize → adjust → background / border → save** – frames first (every later step only touches the frames you
keep), crop before resize (exact area, no work on pixels that are thrown away), and the file is encoded only once.

**Recipes:** *DeepLabCut* (crop arena, 720 × 720, 10 fps) · *Clip for slides* (crop, transparent outside) ·
*Smaller videos* (max 1280 × 720, 30 fps) · *Only frame rate* (10 fps) · *Half size* (50 %).

## 4. Settings

| Setting | What it does |
|---|---|
| Output folder | Empty = `processed` next to your files (or choose one on Home, step 3). |
| Resize: fit inside a box | Scaled to fit inside W × H (proportions kept); optionally also enlarges smaller pictures. |
| Resize: exact size | Exactly W × H – add borders, fill the frame (cut the edges) or stretch. |
| Resize: percentage | e.g. 50 % = half width and height. |
| Size of the result (Crop card) | *Just the area*: the smallest rectangle around it (no size to set without Resize; with Resize the size is a maximum). *Same frame for every file*: identical size, area centred, border = background. Without Crop this is a checkbox in Resize. |
| Scaling between files | *Each ROI fills the frame* (same px/cm if the arena has the same real size) or *same zoom for every file*. |
| Background | black / white / any colour / transparent. |
| Transparent videos saved as | `.mov` ProRes 4444 (Keynote, Final Cut, Premiere…) or `.webm` VP9 (web). |
| Frame rate | Frames per second of the videos (extra frames are dropped). |
| Quality | x264 CRF: lower = better & bigger (18–22 recommended). |
| Keep sound | Copy the audio track. |
| Images: save as | same as original / PNG / JPEG / WebP / TIFF (transparent → PNG instead of JPEG). |
| Files without area | (crop) skip them, or process the whole frame. |
| ⚙ Settings | app, updates, hardware decoding, videos in parallel, encoding speed, preview frames. |

Settings are remembered in `~/.cropkit/settings.json`.

### What happens to your pictures
- **Crop**: pixels inside the area are copied exactly (no resampling); only the outline of a circle/polygon is softened over
  ~1 px. Outside = background colour or transparent.
- **Resize**: shrinking uses **area averaging** (each new pixel = plain average of the original pixels it covers – no
  sharpening, nothing invented); enlarging uses **bicubic** interpolation. Same method for images and videos.
- **Frame rate**: frames are **picked, never blended** – the original frame on screen at every 1/fps second is kept,
  starting with the first (result frame n = original frame at n/fps)
  (60 → 10 fps keeps every 6th frame); kept frames are unchanged and the duration stays the same.
- **Saving**: videos are encoded once (H.264 at the chosen quality, 4:2:0 colour; ProRes 4444 / VP9 when transparent);
  images PNG/TIFF lossless, JPEG/WebP slightly lossy. No colour correction, denoising or sharpening.
The app shows this live in a *How it's done* note in each card, with the numbers of the file you are looking at.

## 5. Output files

In the output folder:
- one file per input, **same name** (extension may change: `.mp4` for videos, `.mov`/`.webm` if transparent,
  images as chosen);
- `processing_params.json` – for every file: the turn (if any), the area, crop origin and size, scale and offset in the output; for joined
  videos also the parts and where each one starts (`part_start_s`);
- `_logs/` – ffmpeg logs of the videos (look here if one fails).

## 6. DeepLabCut

- Use the **DeepLabCut** recipe on the Home screen: crop the arena, black outside, all outputs 720 × 720, 10 fps, MP4 H.264.
- With *each ROI fills the frame*, if the arena has the same real size in all videos, one **pixel → cm** factor works for all.
- Back to original coordinates (values in `processing_params.json`):
  `x_original = (x_output − roi_offset_out_px[0]) / scale_out_per_in[0] + crop_origin_in_px[0]` (y with index 1).
- Frame *i* of an output video is at *i* / fps seconds of the original.
- `extras/DLC_video_prep.ipynb` is the same workflow as a Jupyter notebook, for scripting.

## 7. Troubleshooting

- **Windows: “Permission denied” when updating**: Windows doesn't let Python change the CropKit folder. Usually the
  folder is in *Program Files* (move it to `C:\Users\<you>\CropKit`), or Windows Security → Ransomware protection →
  *Controlled folder access* is on (allow `python.exe`/`pythonw.exe`, or move the folder out of Documents/Desktop), or an
  antivirus/OneDrive is busy with a file (try again in a minute). Since 1.11.2 the message names the file. You can always
  download the newest zip from GitHub and unzip it over the old folder (your settings and areas are kept).
- **Windows: “Actual environment location may have moved due to redirects, links or junctions” and nothing happens**
  (CropKit before 1.9.1): the CropKit folder was in OneDrive, a linked folder, still inside the .zip, or Python came from the
  Microsoft Store. Get the current version – start.bat now sets things up in `%USERPROFILE%\.cropkit\venv` and shows
  the progress. You can delete the `.venv` folder inside the CropKit folder. If it still fails, install Python from
  python.org (tick “Add python.exe to PATH”).

- **A video failed** – the reason is shown under its progress bar; the full log is in `_logs/` in the output folder.
- **Videos don't work / "ffmpeg not found"** – see *Help → System check*; install ffmpeg (`brew install ffmpeg`) and restart.
- **The folder dialog doesn't appear** – it may be behind the window; or paste the path in the box at the top.
- **Files are "skipped"** – an output already exists; tick *Advanced → Overwrite existing outputs*.
- **"Port 5056 is used by another program"** – start with `python app.py --port 5057`.

## 8. Updating

CropKit updates itself from this GitHub page:
- When a new version exists, a yellow **⬆ Update** button appears at the top: **Install update** → **Restart**.
  Your settings and drawn areas are kept; a backup of the old version goes to `~/.cropkit/backups`.
- By default new versions are also installed **automatically when CropKit starts**. Click the version number
  (top right) to check now or to turn this off.
- If your CropKit folder is a `git clone`, updating runs `git pull` (the start file does this too).

## 9. For developers

```
app.py        Flask server: API, background jobs, settings, updates (port 5056)
updater.py    checks GitHub for new versions and installs them (update.json = which repository)
media.py      processing engine: ROIs, masks, sizes, ffmpeg (videos) and Pillow (images)
launcher.py   opens the app window (Chrome/Edge/Brave --app) and creates the app icon (static/icons/)
static/       the interface: index.html, app.css, app.js, help.js (texts of Help and (i) buttons)
extras/       Jupyter notebook version
```

Run without the start files: `python -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python app.py`
(`--port N`, `--no-browser`).

The engine can also be used from Python:

```python
import media
roi = media.roi_from_points("circle", [(1000, 1080), (2900, 1080), (1950, 130)], 3840, 2160)
p = media.plan_outputs({"a": roi}, ["a"], dict(resize=True, resize_mode="fit", out_w=720, out_h=720))["a"]
media.process_video("in.mp4", "out.mp4", roi, p["size"], p["canvas"], fps=10, background="black", post=p["post"])
media.process_image("in.jpg", "out.png", roi, p["size"], p["canvas"], background="transparent", post=p["post"])
```

## 10. Publishing a new version (maintainers)

1. Make the changes, then raise the number in `VERSION` (e.g. `1.1.0` → `1.2.0`) and add a `## 1.2.0` section
   at the top of `CHANGELOG.md` (it becomes the "What's new" text shown in the app).
2. `git add -A && git commit -m "CropKit 1.2.0" && git push`
3. The GitHub Action in `.github/workflows/release.yml` creates the release `v1.2.0` with a zip by itself
   (see the *Actions* tab). Every installed CropKit then shows the Update button.

## Licence
[MIT](LICENSE). Uses [Flask](https://flask.palletsprojects.com), [Pillow](https://python-pillow.org),
[NumPy](https://numpy.org) and [FFmpeg](https://ffmpeg.org) (via [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)).
