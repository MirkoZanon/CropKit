# Changelog

## 1.18.0 – turn, mirror and zoom wherever you see the picture
- **Turn a file** (⟲ ⟳ 90°, ⇋ mirror, ↺ back to as filmed) with the buttons on the picture in every step that shows it:
  Cut in time, Draw areas and Review. **all files** gives every selected file the same turn. For cameras mounted
  sideways or upside down, or mirrored views.
- **Turning is done first** and saved with the file (`orientation.json` next to your files): what you see is what you
  work on – the area you draw, sizes, before → after and the result all belong to the turned picture, and the result
  is saved turned. Turning **after** drawing an area moves the area with the picture, so it stays on the same spot of
  the scene (checked for all 8 turn/mirror combinations).
- Lossless: 90° steps and mirroring only move whole pixels (ffmpeg transpose/hflip/vflip; same result for videos and
  images). A turned video is always re-made, never the plain copy. Review shows a 🔄 Orientation line;
  processing_params.json records the turn.
- **Zoom in Cut in time**: + / − / fit, mouse wheel, drag to move, double-click to fit – also while playing.
- **Files step** shows each file's pixels, frame rate, duration and video format again (and 🔄 if it is turned).

## 1.17.0 – convert between formats, with an honest quality report
- **Videos saved as** (in Convert & adjust, or Settings → Save): MP4 · H.264, MP4 · H.265, MOV · H.264,
  MOV · ProRes 422 HQ, MKV · H.264, MKV · FFV1 (lossless), WebM · VP9, AVI · Motion JPEG, or the same type as the
  original – so MOV → MP4, MP4 → MOV, anything → lossless, etc. Formats this ffmpeg can't make are greyed out.
- **No loss when nothing changes**: when no tool changes the pictures and a video is already in the chosen video
  format (e.g. a MOV with H.264 → MP4 · H.264), its data is copied into the new file – nothing re-compressed
  (checked: same pixels). Sound is copied, or converted only when the new file type can't hold it.
- **Quality report**: Review shows a ✨ Quality line for each file – “no loss”, “practically no loss”, “small loss”
  or “some loss” – with a plain explanation, and what changes in the file (type, video format, sound).
  Done lists what each new file really is (read back from the file): pixels, frame rate, duration, file type and
  format, sound, size, and the loss badge. All of it is also written to processing_params.json.

## 1.16.1
- Home is simpler: each tool tile has one short general description and what it leaves untouched – nothing more.
  The detailed “what will change” boxes (with your values, sliders and sizes) are shown in the Settings step only,
  where those values are chosen.

## 1.16.0 – Home as a pipeline
- Home now reads top to bottom: **① Choose your files → ② What do you want to do? → ③ Where to save → ▶ Start**
  (the Start bar stays at the bottom of the window and says what will happen, e.g. “12 files → Crop · Frame rate →
  saved in processed”).
- **①** After choosing a folder or one file, its files are listed right away with what matters: size in pixels,
  frame rate, duration, video format and file size (and the total). Subfolders can be included from there.
- **③** The results folder is shown before you start, with **Change…** and **Use the default**.
- The results folder is now called **processed** (was “cropped” – CropKit does much more than cropping). Earlier
  “cropped” folders are left as they are.

## 1.15.0
- **Work on just one file**: “🎞 One file…” on Home (or paste the path of a video/picture). CropKit then shows only that
  file in every step – “Just this file: … · Show the whole folder”. Results go to the usual results folder next to it.
  Recent files are listed next to recent folders.
- **Home**: the tools on the left, “Then choose your files” on the right – always in view, no more scrolling down to
  find it. Recipes on one line.

## 1.14.2
- **Home explains in general, Settings with your values**: the “What will change” boxes on Home now say what each tool
  does without numbers (they're chosen later); in Settings the same boxes, titled “With your settings”, show and explain
  your actual values (e.g. 50%, 720 × 720, 10 fps, quality 20).
- Fixed: **Brightness & colours** lit up only after moving a slider – now it shows as soon as Convert & adjust is chosen
  (in Settings: “sliders in the middle – not changed yet” until you move one).
- Fixed: in Draw areas the shape in use (circle, rectangle…) wasn't highlighted at first.
- Home: the six tools are six equal tiles in the order they are applied (Join, Cut in time, Crop, Resize, Frame rate,
  Convert & adjust); recipes on one line.

## 1.14.1 – explained for everyone
- **What will change in your files**: plain wording, and every box opens a short explanation (“what this means ›”) –
  e.g. what MP4 and H.264 are, why a video is compressed once when saving and what the quality number means
  (“20 – very high, no visible difference”), how frames are left out, what Crop and Resize do to the pixels.
- **Review → Before → after**: click any line for the same explanation; file types and quality written out.
- **Resize**: “Am I losing pixels? Is information thrown away or averaged?” – a small picture and plain answer
  (fewer pixels, each one the average of the block it replaces; fine details blend; nothing invented or moved).
- Settings → Save: the quality slider says what each number means.

## 1.14.0 – fast with big videos
- **Cut in time is instant, also for long 4K/HEVC files**: the first time you open a big video, CropKit makes a small
  preview copy in the background (360 px, every frame with its original time, sound). Then you can **play it** (¼× to
  16×, with sound), drag, click the time bar and step frame by frame without waiting (seeking ~0.02 s instead of
  ~0.4 s+ per picture). Small H.264 videos play directly. While the copy is being made, a bar shows the progress and you
  can already work with single pictures. All selected videos are prepared one after the other, the one on screen first.
- The **results are always made from the original** – full resolution, every frame. **🔍 Original** shows the current
  frame from the original file. Checked: the frame shown is exactly the frame marked, also after playing.
- **Pictures along the time bar** (48 thumbnails) to find moments quickly.
- **Around this moment**: keep X s/min before and Y s/min after the current frame, one click (or the A key) –
  e.g. 0 before + 5 min after = “start here, keep 5 min”.
- Space = play / pause. Preview copies are kept in .cropkit/previews (at most ~4 GB, oldest removed first).

## 1.13.0 – clearer: what changes, and what doesn't
- **“What will change in your files”** on Home and in Settings: six boxes – Duration, Frame rate, Picture area, Size in
  pixels, Brightness & colours, File type – blue with the tool that changes it, grey when it stays as the original.
- **Before → after** in Review: one of your files made exactly as it will be (real picture of the result) with a
  table: what it was, what it becomes, and which tool did it. Pick any file to check.
- Every tool says what it never touches: Join and Cut don't change pictures, size or frame rate; Crop doesn't scale;
  Resize doesn't cut; Frame rate keeps the duration; Adjust moves nothing. The Join and Cut steps show it on top.
- **Resize explained**: it is *scaling* (fewer or more pixels, nothing cut off) – with pictures for Fit in a box /
  Exact size / Percent. Crop's size choice is shown with pictures too (“Just the area” / “Same canvas for all”) and says
  it never scales.

## 1.12.0
- **Videos in subfolders**: when the folder you open has subfolders (one per day, per animal…), the Files step offers
  **Include subfolders** and shows how many files they contain. A folder with nothing directly inside but videos in its
  subfolders includes them automatically.
  - Files are listed with their subfolder in grey; the filter shows one subfolder at a time.
  - **Results all in one folder** (default): the subfolder goes into the name so nothing is overwritten –
    `day1/G12.MP4 → day1_G12.mp4`, `day2/G12.MP4 → day2_G12.mp4`. Or **the same subfolders as the originals**.
  - Every tool works on them (areas, time windows, joins – split recordings are joined within their subfolder).
    Areas, windows and groups are saved in the folder you opened, by subfolder path.
  - Result folders of earlier runs and hidden folders are never searched.

## 1.11.2
- **Updating on Windows**: no more bare “Permission denied”.
  - Read-only app files (left by some unzip tools) and left-overs of an interrupted update are handled.
  - The temporary download folder is removed without failing when an antivirus still holds a file (this error used
    to appear even though the files were already updated).
  - When Windows really blocks the change, CropKit says which file and why: folder in “Program Files”, Windows
    Security “Controlled folder access”, or an antivirus/OneDrive busy with the file – with what to do.
  - Git copies: a clear message for “Permission denied (publickey)” (SSH address without key).

## 1.11.1
- **Cut in time is now frame-exact in every case** (checked frame by frame at 30 and 59.94 fps): the start frame you
  mark is always the first frame kept and the end frame is never included – also for one-frame windows, windows at the
  very start or end, and frame times that don't round evenly (e.g. frame 119 = 3.9667 s). Before, a single window could
  start one frame late or repeat a frame. Cutting always works on the original full-resolution, full-frame-rate video;
  long videos are only read around the windows.
- The Cut step preview shows exactly the frame you mark (a quick "≈" preview while you move, then the exact frame), and
  **🔍 Full res** shows it at the original resolution.
- **Frame rate**: frames are now picked from the very first frame (result frame n = original frame at n/fps). Before,
  e.g. 30 → 10 fps kept frames 1, 4, 7… instead of 0, 3, 6…. With a cut, the first kept frame is your start frame.

## 1.11.0
- **Cut in time** – a new tool on Home (next to Join): keep only the time windows you choose.
  - Its own step after Files: scrub through each video (slider, click on the time bar, ← → one frame, Shift ± 1 s),
    press **⟦ Start here** and **End here ⟧** (or the [ and ] keys); as many windows as you like; times can be typed.
  - **Each window → its own video** (`name_00m10s-00m20s.mp4`) or **All windows → one video** (`name_cut.mp4`, gaps removed).
  - **Use for all videos**: the same windows on every selected video (shortened for shorter videos).
  - Frame-exact (start frame kept, end frame not), sound cut the same way, in the same single pass as the other tools;
    works on joined videos too. Saved in `cuts.json`; kept times written to `processing_params.json`.

## 1.10.0
- **Convert & adjust** – a new task on Home (and the recipe **Convert to MP4**):
  - **Convert**: MOV, AVI, MKV, GoPro HEVC… are saved as **MP4 (H.264)**, which plays everywhere and DeepLabCut reads.
    Choose only this task to just convert.
  - **Adjust**: brightness, contrast, midtones (gamma), colour (saturation) and black & white, with a live
    before/after preview of your file (the drawn area only).
  - One formula for videos (ffmpeg `eq`) and images (same maths, checked: within 1–3 levels of 255); applied after
    crop and resize, before the outside colour, so borders keep their colour. Values recorded in `processing_params.json`.

## 1.9.1
- **Windows setup fixed**: start.bat could stop at “Actual environment location may have moved due to redirects, links
  or junctions” (CropKit folder in OneDrive or a linked folder, run from inside the .zip, or Microsoft Store Python).
  - CropKit's libraries are now installed in `%USERPROFILE%\.cropkit\venv`, outside the CropKit folder.
  - The setup shows what it is doing and the download progress instead of a silent window.
  - Clear message when start.bat is run from inside the .zip; if a separate environment can't be made, the libraries
    are installed for your Python directly.
  - Shortcuts, start at login and updates follow the new location.

## 1.9.0
- **Join split videos** – a new task on Home, done first, before everything else: a recording that stopped and restarted
  (or a GoPro that cut it into chapters) becomes one video.
  - New first step **Join videos**: CropKit suggests the groups from the names (GoPro `GX01…/GX02…`, `clip` + `clip_suite`,
    `part1/part2`, `clip (2)`…) and recording times; rename, reorder, remove or add parts. Saved in `joins.json`.
  - Parts must have the same picture size, frame rate and video format (checked, with a clear message).
  - A joined video is then one file in every step: one area, preview slider across all parts (shows which part you see),
    one result. `processing_params.json` lists the parts and where each starts.
  - **Only** Join chosen: the parts are copied end to end **without re-encoding** – bit-for-bit the original frames, same
    file type (HEVC tagged so it plays on Mac).
- **Clearer result size.** The Crop card now asks *Size of the result*: **Just the area** (smallest rectangle around it) or
  **Same frame for every file** (area centred, borders). With *just the area* and no Resize there is no size to set any more;
  with Resize the box is labelled *Maximum size* or *Frame size* accordingly. Without Crop the same-size option is in Resize,
  and it is ignored when neither Crop nor Resize is chosen.
- Frame rate can no longer be saved as 0 (it showed 10 but did nothing).

## 1.8.0
- New last step **5 · Done**: when processing ends, CropKit moves there by itself – a summary (new results, kept, failed
  with the reason, time) and **Show results**, **Process another folder**, **Change settings & run again**.
- While processing, the Review step shows only the progress and **Stop** (no Process button, no "processed before"
  warning), so it no longer looks like something still has to be done.

## 1.7.2
- *Settings* step: cleaner layout – one full-width row per task in the order they are applied (Frame rate → Crop →
  Resize → Save to), settings on the left and *How it's done* on the right.

## 1.7.1
- *Draw areas*: the button under the picture always shows the one useful action – disabled until the area is complete,
  **Save area · next file** when there is something to save, **Next file without area** when this file is done, and it
  disappears when every file has its area. Only then does **Next: Settings ▶** appear (highlighted). Enter does the same.

## 1.7.0
- **Same area for all files** (top of the *Draw areas* step): when the camera didn't move, draw the area once and every
  selected file of the same pixel size gets it. Changing it later updates all of them. Files of another size are listed and
  keep their own area.

## 1.6.0
- **Step by step**: after choosing a folder CropKit guides you one step at a time – **Files → Draw areas → Settings →
  Review & process** – with Back / Next. Each step shows only what it needs; *Process* is only at the end, and *Next* unlocks
  when the step is complete (e.g. every file has an area – or choose *continue anyway*).
- **Files processed before** are marked *done before* (with when and how they were made). At the review step you choose:
  skip them, process them again (replace), or save everything in a **new folder** (`cropped_2`, …).
- The review step lists exactly what will happen, in the order it is done.

## 1.5.0
- **"How it's done"** notes in every Result card, live for the file you are looking at: exactly what happens to the pixels
  and frames (e.g. "about 1 of every 6 frames is kept (60 → 10 fps), never blended", "each new pixel is the average of
  3 × 3 original pixels"). Full explanation in Help → *What happens to your pictures*.
- Images and videos are now resized with exactly the same methods: **area averaging** when shrinking, **bicubic** when
  enlarging (images used Lanczos before). Files that keep their size are not resampled at all.
- `processing_params.json` also records the resampling method and the frame selection used for each file.
- All action buttons are blue.

## 1.4.1
- Fix: after an update, an older CropKit still running in the background (started by the app icon) kept answering, so new
  buttons failed with "404 Not Found". Starting CropKit now replaces an older running version automatically, and the window
  shows a **Restart CropKit** button if it ever talks to an outdated one.

## 1.4.0
- **Install CropKit as a real app** (⚙ Settings → *Install CropKit as an app*, with Chrome, Edge or Brave): its own icon in the
  Dock / taskbar, its own window and *Quit* in its menu – and your browser no longer opens together with CropKit.
- Once installed, CropKit always opens in that app (also from start.command and the start icon).
- If CropKit isn't running when you open the app, the app shows a **Start CropKit** button.
- New option: **start CropKit in the background when you log in**, so the app opens instantly.

## 1.3.0
- **Simpler, cleaner look** (in the style of PaperShelf).
- **Home**: first what to do (Crop / Resize / Frame rate, or a recipe), then your folder – recent folders are one click away.
- **Workspace**: files on the left, the picture in the middle with a line that always says what to do next
  (e.g. "3 of 4 drawn"), and on the right one **Result** card per thing you chose with only its main setting.
  Details are under *More options*.
- **⚙ Settings** window for the app icon, updates and technical options (speed, redoing finished files).

## 1.2.0
- **Home screen**: choose what to do – **Crop**, **Resize**, **Frame rate**, or any combination – or start from a recipe
  (DeepLabCut, Clip for slides, Smaller videos, Only frame rate, Half size). Only the steps and settings you need are shown.
- **Resize** is now a task of its own: fit inside a box (optionally enlarging), exact size (add borders / fill the frame /
  stretch) or a percentage. Works without cropping too.
- Everything is done in one pass in the best order: drop frames → crop → resize → background / border → save.
- **App icon**: Home → *Create app icon* makes CropKit a normal app (Applications / Dock on Mac, Desktop / Start menu on
  Windows) that starts without the Terminal window. Existing icons are refreshed after updates.
- New CropKit icon.

## 1.1.0
- **Updates from inside the app**: a yellow **⬆ Update** button appears when a new version is on GitHub;
  one click installs it (a backup of the old version is kept in `~/.cropkit/backups`) and restarts CropKit.
- New versions can also be installed automatically when CropKit starts (on by default; click the version
  number at the top right to change this).
- Folders that are a git clone are updated with `git pull`.
- Every new version is published automatically as a GitHub release (when `VERSION` changes).

## 1.0.0
First version.
- Crop videos and images to a circle, rectangle, square, polygon or the whole frame.
- Downsample resolution (fit into W × H or keep original) and frame rate.
- Background outside the area: any colour or transparent (.mov ProRes 4444 / .webm VP9 / .png).
- All outputs the same size (ROI centred) or just the crop.
- Fast video preview (keyframes, background loading) and fast processing (Mac hardware decoding,
  several videos in parallel).
- Quick setups: DeepLabCut, Presentation, Only downsample.
- Built-in help, (i) explanations next to every setting, system check.
