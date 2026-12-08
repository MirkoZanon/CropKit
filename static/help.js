/* Texts for the (i) bubbles and the Help window. */
window.INFO = {
  video_format: `<p>The <b>file type</b> (MP4, MOV, MKV…) is the box; the <b>video format</b> inside it (H.264, H.265, ProRes…) is how the
    pictures are stored. Pick by where the videos go next:</p>
    <p>• <b>MP4 · H.264</b> – plays everywhere (computers, phones, PowerPoint, DeepLabCut). The safe choice.<br>
    • <b>MP4 · H.265</b> – about half the size, same quality; older computers may not play it.<br>
    • <b>MOV · H.264</b> – the same pictures in Apple's file type (QuickTime, Final Cut).<br>
    • <b>MOV · ProRes</b> – for video editing; practically lossless, very big.<br>
    • <b>MKV · FFV1</b> – truly lossless: every pixel stored exactly; huge files, for archiving or analysis.<br>
    • <b>WebM · VP9</b> – for web pages. • <b>AVI · Motion JPEG</b> – for old programs.<br>
    • <b>Same type as the original</b> – MOV stays MOV, MP4 stays MP4.</p>
    <p><b>No loss when nothing changes:</b> if no tool changes the pictures (only converting) and a video is already in the
    chosen video format – e.g. a MOV with H.264 to MP4 · H.264 – its data is simply put into the new file: nothing is
    compressed again, nothing is lost. Otherwise it is compressed once at the quality you set. Review shows, for each file,
    whether there is a loss; Done shows what each new file is.</p>`,
  resize_what: `<p><b>Resize = scaling.</b> It changes how many pixels the picture has – e.g. a 3840 × 2160 GoPro frame
    becomes 1280 × 720: the same scene, with fewer, bigger pixels (each new pixel is the average of the ones it covers).
    Nothing is cut off and the shape is kept.</p>
    <p>It is different from Crop's <i>Same canvas for all</i>, which only adds borders so that every result has the same
    width × height, without scaling. Use both together for DeepLabCut: crop the arena, scale it to fit 720 × 720, and every
    video gets the same 720 × 720 canvas.</p>`,
  subfolders: `<p>When the folder you open has subfolders (e.g. one per day or per animal), CropKit can take the videos and
    images inside them too. They are listed with their subfolder in grey; the filter lets you show one subfolder at a time.</p>
    <p><b>All in one folder</b>: every result goes to the same results folder, with the subfolder in its name so nothing is
    overwritten: <code>day1/G12.MP4 → day1_G12.mp4</code>, <code>day2/G12.MP4 → day2_G12.mp4</code>.<br>
    <b>Same subfolders as the originals</b>: <code>results/day1/G12.mp4</code>, <code>results/day2/G12.mp4</code>.</p>
    <p>Result folders of earlier runs (they contain processing_params.json), the results folder itself and hidden
    folders are never searched. Areas, time windows and joins are saved in the folder you opened, by subfolder path;
    split recordings are joined only within the same subfolder.</p>`,
  task_trim: `<p>Keep only the parts of a video you need – e.g. the 10 minutes of the test inside a long recording, or
    several trials. In its own step you scrub through each video and mark <b>⟦ Start</b> and <b>End ⟧</b> of one or more
    time windows.</p><p>Each window becomes its own video, or all the windows of a video are put together in one. Cutting is
    done in the same single pass as the other tools, exactly at the frames you chose.</p>`,
  trim: `<p><b>Fast preview</b>: the first time you open a big video here (4K, HEVC…), CropKit makes a small copy of it
    in the background – 360 px high, every frame, with sound – so you can play it (¼× to 16×), drag and step frame by frame
    without waiting. A bar on the picture shows the progress; meanwhile you can already work with single pictures. The
    copies are kept in your user folder (.cropkit/previews, at most ~4 GB, oldest removed first). <b>Your results are always
    made from the original file</b> – full resolution, every frame. <b>🔍 Original</b> shows the current frame from the
    original file.</p>
    <p><b>Around this moment</b>: stop at an event and keep e.g. 10 s before and 2 min after it – one click (or the A key).
    0 before = “start here and keep …”, 0 after = “keep … up to here”.</p>
    <p><b>How to mark a window</b>: move the slider (or click the time bar) to the first frame you want, press
    <b>⟦ Start here</b> (or the <kbd>[</kbd> key), go to the end, press <b>End here ⟧</b> (<kbd>]</kbd>). ← → move one
    frame, Shift+← → one second, Space plays / pauses.</p>
    <p>The start frame is kept, the end frame is not (a window 0:10.00 → 0:20.00 at 30 fps = exactly 300 frames). You can
    also type the times (m:ss.ss). Overlapping windows are merged.</p>
    <p><b>Each window → its own video</b>: <code>name_00m10s-00m20s.mp4</code>, one per window.<br>
    <b>All windows → one video</b>: <code>name_cut.mp4</code>, the windows one after the other without the gaps.</p>
    <p><b>Use for all videos</b> copies the windows to every selected video (same protocol timing); a shorter video gets
    them shortened. Videos without windows stay whole. Windows are saved in <code>cuts.json</code> in your folder, and the
    kept times are written to <code>processing_params.json</code>.</p>`,
  adjust: `<p><b>Convert</b>: videos are always saved as <b>MP4 (H.264)</b>, the format every player, PowerPoint and DeepLabCut
    read. So .mov, .avi, .mkv or GoPro HEVC files come out as .mp4. To only convert, choose just this task (or the
    <i>Convert to MP4</i> recipe) and leave the sliders in the middle.</p>
    <p><b>Adjust</b> (changes each pixel's value, never its position):</p>
    <p>• <b>Brightness</b> adds or removes the same amount everywhere (+10% = 10% of full white).<br>
    • <b>Contrast</b> stretches (&gt;100%) or squeezes (&lt;100%) the values around mid-grey.<br>
    • <b>Midtones (gamma)</b> lightens (&gt;1) or darkens (&lt;1) the greys while black stays black and white stays white –
      good for dark arenas without burning the bright parts.<br>
    • <b>Colour (saturation)</b>: 0% = black &amp; white, 200% = twice as colourful.</p>
    <p>Applied after crop and resize, before the outside colour, so borders keep their colour. Videos (ffmpeg <code>eq</code>)
    and images use the same formula; the values are written to <code>processing_params.json</code>.</p>`,
  task_join: `<p>For a recording that was <b>split into several files</b> – the camera stopped and was restarted, or a GoPro cut a long
    recording into chapters (GX01…, GX02…). The parts are put one after the other and become <b>one video</b>.</p>
    <p>It's a step of its own, <b>before</b> everything else: the joined video is then cropped, resized… like any other, with
    one area for the whole recording. Choose only Join to just glue the parts together – then nothing is re-encoded,
    the result is bit-for-bit the original frames.</p>`,
  join: `<p>CropKit suggests groups from the names (GoPro chapters <code>GX010123 → GX020123</code>, <code>clip</code> +
    <code>clip_suite</code>, <code>part1/part2</code>…) and the recording times. Check them: rename the result, change the order
    with ↑ ↓, take parts out with ✕, add videos with ＋.</p>
    <p>The parts must have the <b>same picture size, frame rate and video format</b> (they do when they come from the same camera
    recording). Groups are saved in <code>joins.json</code> in your folder. The times where each part starts in the joined
    video are written to <code>processing_params.json</code>.</p>
    <p>Videos not in a group stay separate and are processed as usual.</p>`,
  task_crop: `<p>Keep only part of the picture: a <b>circle</b>, <b>rectangle</b>, <b>square</b> or any <b>polygon</b> you draw
    on each file. Everything outside becomes black, a colour of your choice, or transparent.</p>
    <p>Example: cut a video down to the arena an animal moves in.</p>`,
  task_resize: `<p>Change the size of the pictures: <b>fit inside a box</b> (e.g. max 1280 × 720), an <b>exact size</b>,
    or a <b>percentage</b> (e.g. 50 %). Smaller = lighter files and faster analysis (downsampling); bigger is possible too.</p>`,
  task_fps: `<p>Videos only: keep fewer frames per second (60 fps → 10 fps keeps every 6th frame). The video lasts just as long,
    the file is much smaller, and tracking runs much faster.</p>`,
  order: `<p>Whatever you choose, CropKit always works in this order, in a single pass:</p>
    <p><b>⓪ join</b> split recordings (if chosen) – the parts are read one after the other as one video;<br>
    <b>① drop frames</b> first – every later step only touches the frames you keep (fastest);<br>
    <b>② crop</b> on the original pixels – the area is exactly what you drew;<br>
    <b>③ resize</b> only what's left – no time spent on pixels that are thrown away, best quality;<br>
    <b>④ background / border</b> – fill outside the area and pad to a common size;<br>
    <b>⑤ save</b> – encoded once (no quality loss from saving several times).</p>`,
  preview: `<p>Crop is off, so there is nothing to draw: this is just a preview of each file (scroll to zoom, drag to move).</p>
    <p>To crop, go back <b>Home</b> (logo at the top left) and tick <b>Crop</b>.</p>`,
  files: `<p>The files you selected in step 1. Click one to draw its area: ✅ = area drawn, ⬜️ = still to do.</p>
    <p><span style="color:#7ee2a5">ROI</span> = area drawn · <span style="color:#9cc0ff">done</span> = an output file already exists.</p>`,
  draw: `<p>Draw the part of the picture you want to <b>keep</b>. Everything outside it becomes the background colour (or transparent).</p>
    <p><b>Click</b> to place points · <b>drag a point</b> to move it · <b>drag the picture</b> to move around ·
    <b>scroll / pinch</b> to zoom.</p><p>Then press <b>Save &amp; next</b> (or <kbd>Enter</kbd>).</p>`,
  turn: `<p><b>Turning a picture</b> – for a camera mounted sideways or upside down, or a mirrored view.
    ⟲ ⟳ turn by 90°, ⇋ mirrors left ↔ right, ↺ goes back to how it was filmed. The buttons are on the picture in every step
    where you see it (Cut in time, Crop, Review); <b>all files</b> gives every selected file the same turn.</p>
    <p><b>It is done first.</b> The file is turned before anything else, so what you see is what you work on: the area you
    draw, the size and the result all belong to the turned picture, and the result is saved turned.
    If you turn after drawing an area, the area turns with the picture and stays on the same spot of the scene.</p>
    <p><b>No pixel is lost or blended</b>: turning by 90° or mirroring only moves whole pixels. (Tilts by other angles,
    e.g. straightening a 3° slant, are not offered – they would have to blend pixels.) A turned video is always made
    again, so it can't be the lossless copy that pure converting allows. processing_params.json records the turn.</p>`,
  shapes: `<p><b>◯ Circle</b> – click 3 or more points on the edge (more points = more precise).</p>
    <p><b>▭ Rectangle / □ Square</b> – click 2 opposite corners. Click again to move the nearest corner.</p>
    <p><b>⬠ Polygon</b> – click the corners in order around the area; it closes by itself.</p>
    <p><b>⛶ Whole frame</b> – no crop, the file is only resized / its frame rate reduced.</p>`,
  frames: `<p>For videos the slider shows small <b>preview frames</b> from start to end, so you can check the camera or arena didn't move.
    Your points stay when you change frame.</p><p><b>🔍 Full resolution</b> loads this moment at full size, for precise points.</p>
    <p>Keys: <kbd>←</kbd> <kbd>→</kbd></p>`,
  settings: `<p>One card for each thing you chose on the Home screen, with its main setting. Details are under
    <b>More options</b>. Everything is remembered for next time.</p>
    <p>Technical options (speed, overwriting) are in <b>⚙ Settings</b>.</p>`,
  output_dir: `<p>Folder for the new files. Leave it <b>empty</b> to use a folder called <code>processed</code> next to your files.</p>
    <p>New files keep the original name (only the extension may change). The original files are never modified.</p>`,
  size_box: `<p>The picture (or the cropped area) is scaled to <b>fit inside</b> this box, keeping its proportions:
    e.g. 3840 × 2160 in a 1280 × 720 box becomes 1280 × 720, a 2000 × 2000 crop becomes 720 × 720.</p>
    <p>Use a <b>square</b> box (e.g. 720 × 720) for circles and squares. For tracking an animal 480–1080 px is plenty.</p>`,
  size_exact: `<p>Every output is <b>exactly</b> this size. If the proportions differ you choose: add borders, fill the frame
    (cutting the edges) or stretch.</p>`,
  size_percent: `<p>Width and height are multiplied by this percentage: 50 % = half (a quarter of the pixels), 200 % = double.</p>`,
  allow_upscale: `<p>Off (default): pictures already smaller than the box are left as they are.
    On: they are enlarged to fill the box.</p>`,
  exact_fit: `<p><b>Add borders</b>: the whole picture is kept and centred; the empty sides get the background colour.</p>
    <p><b>Fill the frame</b>: the picture is enlarged until the frame is full; what sticks out is cut off.</p>
    <p><b>Stretch</b>: squeezed to the exact size – proportions change (circles become ovals).</p>`,
  uniform: `<p><b>This is not scaling.</b> Crop never changes the size of the pixels: it only decides how big the picture
    around your area is. Making pictures smaller or bigger is <b>Resize</b>.</p>
    <p><b>Just the area</b>: each result is the smallest rectangle around its area – no borders. Without Resize there
    is no size to set: the area keeps its original pixels. With Resize the size you set is a <b>maximum</b>.</p>
    <p><b>Same frame for every file</b>: every result has exactly the same size; the area is centred and the rest is filled with
    the background colour. <b>Needed for DeepLabCut</b> and handy for comparing files. With Resize “fit in box” the frame is the
    box; without Resize it's the size of the biggest area.</p>`,
  scale_mode: `<p><b>Each ROI fills the frame</b>: every area is scaled as big as possible. If the arena has the same real size in all
    videos, 1 pixel = the same distance in all outputs (one px → cm factor).</p>
    <p><b>Same zoom for every file</b>: all files are shrunk by the same factor, so areas that look smaller in the camera stay smaller.</p>`,
  background: `<p>What fills the space outside the area (and the border when outputs have the same size).</p>
    <p><b>Black</b> is best for tracking. <b>Transparent</b> = no background at all, for slides or video editing.
    MP4 and JPEG can't store transparency, so transparent videos become <b>.mov</b> or <b>.webm</b> and images <b>.png</b>.</p>`,
  transparent_format: `<p><b>.mov (ProRes 4444)</b>: opens in Keynote, Final Cut, Premiere, After Effects, DaVinci. Large files, top quality.</p>
    <p><b>.webm (VP9)</b>: for web pages and browsers; small files. Not supported by Keynote.</p>`,
  fps: `<p>Frames per second of the new videos. Frames are only <b>picked</b> – the one on screen at every 1/fps second, starting with
    the first frame – never blended (e.g. 60 → 10 keeps every 6th frame). Videos that already have fewer frames are not changed.</p>
    <p>For position tracking 10–15 fps is usually enough.</p>`,
  crf: `<p>Videos are always stored <b>compressed</b> (your camera already does it). CropKit changes the pictures, so it
    compresses them again <b>once</b> when it saves, as MP4 with H.264 – the most compatible video format.</p>
    <p>This number says how strongly: <b>lower = better quality and bigger files</b>.<br>
    18 – looks identical to the original · 20 – very high, no visible difference (default) · 23 – the usual standard for
    video · 28 – smaller files, fine details softer · 32 – small files, visible loss.</p>
    <p>Each step of 6 roughly halves or doubles the file size. Compression drops only details the eye hardly sees; it never
    moves, crops or rescales anything.</p>`,
  audio: `<p>Copy the sound track into the new videos. Off by default (not needed for tracking).</p>`,
  image_format: `<p>File type of the new images. <b>PNG / TIFF</b> are lossless, <b>JPEG / WebP</b> are small.</p>
    <p>With a transparent background JPEG is replaced by PNG automatically.</p>`,
  no_roi: `<p>What to do with files you didn't draw an area for: <b>skip</b> them, or process the <b>whole frame</b>
    (no crop, only the other steps).</p>`,
  hwaccel: `<p>Uses the computer's video chip to read the (huge) input videos – much faster. If it doesn't work on your computer
    CropKit switches to normal decoding by itself.</p>`,
  parallel: `<p>How many videos are processed at the same time. 2–3 is usually fastest; more can slow things down.</p>`,
  preset: `<p>MP4 encoding speed. Faster = slightly bigger files. <b>veryfast</b> is a good balance.</p>`,
  preview_n: `<p>How many preview frames the slider has for each video (spread from start to end). Fewer = loads faster.</p>`,
  same_area: `<p><b>Same area for all files</b>: when the camera didn't move, draw the area once – saving it gives the same
    area to every selected file. Change it later and save again: all files get the new one.</p>
    <p>Only files with the same pixel size get it (an area is in pixels). Files of another size are listed and keep their own.</p>
    <p>Tip: flip through the files (and the frames of each video) to check the area fits everywhere.</p>`,
  autostart: `<p>CropKit starts quietly when you log in (no window), so the app opens instantly when you click it.
    It uses almost no memory while waiting. Stop it any time with <b>Quit CropKit</b>.</p>`,
  update_check: `<p>CropKit asks GitHub (anonymously) about twice a day whether a newer version exists.
    When there is one, a yellow <b>⬆ Update</b> button appears at the top.</p>`,
  update_auto: `<p>When a new version exists, it is installed by itself the next time you start CropKit
    (a backup of the old version is kept in <code>~/.cropkit/backups</code>).</p>
    <p>If your CropKit folder is a <b>git clone</b>, the start file already updates it with <code>git pull</code>.</p>`,
  process: `<p>The last step shows exactly what will happen, in order. If some files were processed before, you choose
    whether to skip them, process them again, or save everything in a new folder. One bar per file shows progress, speed and
    time left.</p>`,
};

window.HELP = [
  ["Quick start", `
    <p>CropKit <b>crops</b>, <b>resizes</b> and changes the <b>frame rate</b> of videos and images – any one of these, or several
    together – and saves them all in the same format: e.g. ready for <b>DeepLabCut</b>, smaller files to share, or clean clips
    for a <b>presentation</b>.</p>
    <ol>
      <li><b>Home</b>: click what you want to do – <b>Crop</b>, <b>Resize</b>, <b>Frame rate</b> (one or more) – or a <b>recipe</b>,
        then choose your folder (Open folder, or a recent one).</li>
      <li>CropKit then guides you <b>one step at a time</b> (steps at the top, <b>Back / Next</b> at the bottom):
        <ol>
          <li><b>Files</b> – tick the files to use. Files processed before are marked <i>done before</i>.</li>
          <li><b>Draw areas</b> (only if you crop) – draw the area to keep on each file and press <b>Save · next file</b>.
            <b>Next</b> unlocks when every file has an area (or choose <i>continue anyway</i>).</li>
          <li><b>Settings</b> – one card per thing you chose, with a <i>How it's done</i> note. Details under <b>More options</b>.</li>
          <li><b>Review &amp; process</b> – a summary of exactly what will happen, then <b>▶ Process</b>.</li>
          <li><b>Done</b> – what was made (and anything that failed), with <b>Show results</b>, <b>Process another folder</b> or
            <b>Change settings &amp; run again</b>.</li>
        </ol></li>
    </ol>
    <p><b>Files done before?</b> At the review step CropKit lists them (when and how they were made) and asks: skip them, process
    them again and replace the results, or save everything in a new folder (e.g. <code>processed_2</code>).</p>
    <p>Click the <b>CropKit logo</b> (top left) to go back Home and change what to do or the folder.</p>
    <p class="tip">Your originals are never changed. Areas you draw are saved in <code>rois.json</code> next to your files, so you can
    stop and continue later, or process the same files again with other settings.</p>
    <p>Every setting has an <span class="info">i</span> button with a short explanation.</p>`],
  ["What to do & in which order", `
    <table>
      <tr><th>Task</th><th>What it does</th></tr>
      <tr><td>🔗 Join</td><td>Videos split in several files (camera restarted, GoPro chapters) become one video, before anything else.</td></tr>
      <tr><td>🎨 Convert &amp; adjust</td><td>Save videos as MP4 (from MOV, AVI…) and change brightness, contrast, midtones, colours.</td></tr>
      <tr><td>⏳ Cut in time</td><td>Keep only the time windows you choose – each as its own video, or together in one.</td></tr>
      <tr><td>✂️ Crop</td><td>Keep an area (circle, rectangle, square, polygon); outside = colour or transparent.</td></tr>
      <tr><td>⤡ Resize</td><td>Fit in a box, exact size (borders / fill / stretch) or percentage. Smaller = downsampling.</td></tr>
      <tr><td>⏱ Frame rate</td><td>Videos: keep fewer frames per second.</td></tr>
    </table>
    <p>Combine them freely. CropKit always applies them in one pass, in this order:</p>
    <p><b>⓪ join → cut in time → ① drop frames → ② crop → ③ resize → ③b adjust → ④ background / border → ⑤ save</b></p>
    <ul>
      <li><b>Frames first</b>: every later step only touches the frames you keep – the biggest speed-up.</li>
      <li><b>Crop before resize</b>: the area is exact in the original pixels, and no time or quality is spent resizing
        pixels that are thrown away.</li>
      <li><b>Saved once</b>: no quality loss from saving the file several times.</li>
    </ul>
    <h3>Recipes</h3>
    <ul>
      <li><b>DeepLabCut</b>: crop the arena, black outside, all 720 × 720, 10 fps, MP4.</li>
      <li><b>Clip for slides</b>: crop, transparent outside, max 1920 × 1080, original frame rate (.mov / .png).</li>
      <li><b>Smaller videos</b>: max 1280 × 720, 30 fps.</li>
      <li><b>Only frame rate</b>: 10 fps, picture unchanged.</li>
      <li><b>Half size</b>: all images and videos at 50 %.</li>
    </ul>`],
  ["What happens to your pictures", `
    <p>CropKit changes only what you ask for. Each card in <b>Result</b> shows a live <i>How it's done</i> note for the file you
    are looking at; here is the full picture.</p>
    <h3>🎨 Convert &amp; adjust</h3>
    <p>Videos are always re-encoded as MP4 (H.264). Brightness, contrast, midtones and colour change each pixel's value with one
    formula (no blur, no sharpening, nothing moves), after crop and resize and before the border colour.</p>
    <h3>⏳ Cut in time</h3>
    <p>With one window CropKit jumps straight to its start and reads only that part; with several windows in one video it keeps
    only the frames inside them and restarts the clock, so there are no gaps. Sound is cut the same way. Frame-exact,
    because the video is re-encoded anyway.</p>
    <h3>🔗 Join</h3>
    <p>The parts are read one after the other (ffmpeg “concat”) as one continuous video; nothing is blended at the joins. With
    only Join chosen, the compressed data is copied as it is – no decoding, no re-encoding, no quality change, same file type.
    With other tasks the joined video goes through them in the same single pass and is saved once.</p>
    <h3>✂️ Crop</h3>
    <p>Pixels inside the area are <b>copied exactly</b> – no resampling, no smoothing. Only the outline of a circle or polygon is
    softened over about 1 pixel (anti-aliasing), so the edge isn't jagged. Everything outside becomes the background colour
    (or transparent). The crop rectangle starts on an even pixel (needed by video colour formats), so it can be shifted by at
    most 1 pixel; the exact numbers are saved in <code>processing_params.json</code>.</p>
    <h3>⤡ Resize</h3>
    <ul>
      <li><b>Shrinking → area averaging.</b> Each new pixel is the plain average of the original pixels it covers: 3840 × 2160 →
        1280 × 720 means each new pixel is the mean of a 3 × 3 block (9 original pixels). No sharpening, no extra smoothing,
        nothing is invented; details smaller than one new pixel are averaged away. This avoids the jagged lines and flicker
        (aliasing) of simply skipping pixels.</li>
      <li><b>Enlarging → bicubic interpolation.</b> New pixels are estimated from the 4 × 4 nearest original pixels: the picture
        gets bigger but gains no real detail.</li>
      <li><b>Exact size:</b> <i>add borders</i> keeps everything; <i>fill the frame</i> cuts what sticks out; <i>stretch</i> scales width
        and height differently, so shapes are distorted.</li>
      <li>Images and videos use exactly the same methods.</li>
    </ul>
    <h3>⏱ Frame rate</h3>
    <p>Frames are only <b>picked, never blended or interpolated</b>. For every 1/fps second the original frame on screen at that
    moment is kept (the first frame is always kept, so result frame n = original frame at time n/fps); the others are dropped. 60 → 10 fps keeps every 6th frame; 60 → 30 every 2nd; 60 → 25 alternates gaps
    of 2 and 3 frames so the timing stays right. The kept frames are unchanged and the video lasts exactly as long as before.
    A video that already has fewer frames per second than you ask for is left as it is.</p>
    <h3>💾 Saving</h3>
    <ul>
      <li><b>MP4 (H.264)</b>: the video is encoded once, at the quality you choose (CRF, default 20): a slight compression loss,
        hard to see at 20 or lower. Colour is stored at half resolution (4:2:0), as in almost every video.</li>
      <li><b>.mov (ProRes 4444)</b> for transparent videos: practically lossless, full colour. <b>.webm (VP9)</b>: compressed.</li>
      <li>Images: <b>PNG / TIFF</b> lossless; <b>JPEG / WebP</b> slightly lossy at the chosen quality.</li>
      <li>Sound is removed unless you keep it. No colour correction, denoising or sharpening is ever applied.</li>
      <li>All steps run in a single pass, so the picture is compressed only once.</li>
    </ul>
    <p class="tip">Want to check? Each output folder has <code>processing_params.json</code> with, for every file, the crop, the scale,
    the resampling method and the frame selection used.</p>`],
  ["Use as an app", `
    <p>In <b>⚙ Settings</b>, <b>Install CropKit as an app</b> makes CropKit a real app on your computer (Chrome, Edge or Brave
    needed – they do the installing):</p>
    <ul>
      <li>its own icon in the <b>Dock</b> (Mac: in Applications, Launchpad and Spotlight) or <b>taskbar</b> (Windows: Start menu);</li>
      <li>its own window, and <i>Quit</i> in its menu – your normal browser windows never open with it.</li>
    </ul>
    <p>Click it, then click <b>Install CropKit</b> in the browser tab that opens. Keep the new app in the Dock
    (right-click its icon → Options → Keep in Dock).</p>
    <p>If CropKit isn't running when you open the app, the app shows a <b>Start CropKit</b> button. Tick
    <b>Start CropKit in the background when I log in</b> to have it always ready.</p>`],
  ["Settings", `
    <table>
      <tr><td><b>Output folder</b></td><td>Empty = <code>processed</code> next to your files. Same file names; extension may change.</td></tr>
      <tr><td><b>Resize: fit inside a box</b></td><td>Scaled to fit in W × H, keeping proportions (optionally enlarging small ones).</td></tr>
      <tr><td><b>Resize: exact size</b></td><td>Exactly W × H: add borders, fill (cut edges) or stretch.</td></tr>
      <tr><td><b>Resize: percentage</b></td><td>50 % = half width and height.</td></tr>
      <tr><td><b>All outputs the same size</b></td><td>On: identical frame size, area centred (DeepLabCut). Off: just the crop.</td></tr>
      <tr><td><b>Scaling between files</b></td><td>"Each ROI fills the frame" = same pixels per cm if the arena has the same real size.</td></tr>
      <tr><td><b>Background</b></td><td>Black / white / any colour / transparent (videos → .mov or .webm, images → .png).</td></tr>
      <tr><td><b>Frame rate</b></td><td>Frames per second of the videos (frames are dropped).</td></tr>
      <tr><td><b>Quality</b></td><td>Lower number = better quality, bigger files (18–22 recommended).</td></tr>
      <tr><td><b>Files without area</b></td><td>Skip, or process the whole frame.</td></tr>
    </table>`],
  ["DeepLabCut tips", `
    <ul>
      <li>Use the <b>DeepLabCut</b> recipe on the Home screen: crop the arena, black outside, every video 720 × 720, MP4 (H.264), 10 fps.</li>
      <li>With "each ROI fills the frame", if your arena has the same real size in all videos, <b>one px → cm factor</b> works for all.</li>
      <li><code>processing_params.json</code> in the output folder stores, for every file, the crop and the scale, so you can map
        DeepLabCut coordinates back to the original video:<br>
        <code>x_original = (x_output − roi_offset_out_px[0]) / scale_out_per_in[0] + crop_origin_in_px[0]</code> (same for y with [1]).</li>
      <li>Time: frame <i>i</i> of a new video is at <i>i</i> / fps seconds in the original.</li>
    </ul>`],
  ["Speed", `
    <ul>
      <li>Videos are processed by <b>ffmpeg</b> in a single pass. On a Mac the video chip decodes the input
        (<b>gpu</b> mode); only the frames you keep are copied out, which is much faster for 4K 60 fps recordings.</li>
      <li>Each bar shows <b>× real time</b> (e.g. 3× = a 3-minute video takes 1 minute) and the decoding mode
        (<b>gpu</b> → <b>hw</b> → <b>cpu</b>; CropKit falls back automatically if one doesn't work).</li>
      <li><b>Videos at the same time</b> (Advanced): 2–3 is usually fastest.</li>
      <li>Preview frames are small keyframes that load in the background; fewer preview frames (Advanced) = faster loading.</li>
    </ul>`],
  ["Troubleshooting", `
    <ul>
      <li><b>A video failed</b>: the bar shows the reason; the full ffmpeg log is in <code>_logs/</code> inside the output folder.</li>
      <li><b>"ffmpeg not found"</b>: install it (Mac: <code>brew install ffmpeg</code>) and restart CropKit. CropKit also
        installs a built-in copy (imageio-ffmpeg) automatically.</li>
      <li><b>The folder dialog doesn't appear</b>: it may be behind the window – or paste the path in the box at the top.</li>
      <li><b>Nothing happens on ▶ Process</b>: check the files are ticked and – if you crop – have an area (green "area" badge),
        or set "Files without area" to whole frame.</li>
      <li><b>Outputs are skipped</b>: they already exist; tick <b>Overwrite</b> in Advanced.</li>
      <li><b>CropKit window closed</b>: CropKit keeps running in the Terminal window; open
        <code>http://127.0.0.1:5056</code> again, or double-click start.command. <b>⏻ Quit</b> stops it.</li>
    </ul>`],
  ["Updates", `
    <p>CropKit updates itself from its GitHub page.</p>
    <ul>
      <li>When a new version exists, a yellow <b>⬆ Update</b> button appears at the top. Click it, then
        <b>Install update</b> and <b>Restart</b> – your settings and drawn areas are kept.</li>
      <li>Click the <b>version number</b> (top right) to check now and to switch automatic checking / installing on or off.</li>
      <li>By default new versions are installed automatically when CropKit starts.</li>
      <li>Before every update a backup of the old version is saved in <code>~/.cropkit/backups</code>.</li>
      <li>If the CropKit folder is a <b>git clone</b>, the update runs <code>git pull</code> (and so does the start file).</li>
    </ul>`],
  ["System check", `<div id="syscheck">loading…</div>`],
];
