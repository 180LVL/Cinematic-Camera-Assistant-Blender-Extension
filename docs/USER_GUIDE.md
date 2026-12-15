# User Guide — Cinematic Camera Assistant Pro

Open the 3D Viewport sidebar (**N**) and choose the **Cinematic Cam** tab. The row of buttons at the top switches
between sections. **F7** in the viewport opens a quick menu with the most-used actions.

Everything the add-on creates goes into the `CINEMATIC_PRODUCTION` collection (sub-collections *CP Cameras*,
*CP Camera Rigs*, *CP Camera Targets*, *CP Camera Paths*, *CP Lighting*, *CP Shots*). Your own objects, lights,
collections, compositor nodes and animation are never deleted.

## 1. Home
Scene status (subject, active camera, rig, animation) and **One-Click Cinematic**: analyses the selection,
creates a hero camera and a gentle movement.

- **First Steps**: a six-step checklist (select product → backdrop → camera → light → movement → transparent
  PNG) that ticks itself as you go. **Open Demo Scene** builds a ready-made perfume commercial in a new scene.
- **History**: the last add-on steps, **Undo** / **Redo** (same as Ctrl+Z / Ctrl+Shift+Z),
  **Reset Settings** (panel options back to default; the scene is not changed) and **Reset Everything**.
- **Reset Everything** opens a confirmation window: *"Are you sure? All changes made with Cinematic Camera Pro
  in this Blender project will be reset and deleted, and the project will return to how it was before."*
  **No** closes it and nothing changes. **Yes** removes every camera, rig, light, backdrop, podium, card,
  shot, marker, music strip, FX node and demo scene the add-on made, and restores the render, frame and
  colour settings it changed and any of your cameras it converted. Your own objects are kept, and Ctrl+Z
  still brings everything back.
- The same Undo / Redo / Reset buttons are in the header of the **F7** menu.
- **Pro Angle Set (10 Cameras)**: hero, front, both three-quarters, profile, catalogue, top, low, detail and
  rear, each with the height and lens a commercial camera operator would use. Switch between them with the
  arrows in F7 or in the shot list. Also in Smart Camera, Library and F7.
- **Studio Templates**: pick a look and press **Build Studio** (details in section 13).

## 2. Smart Camera
1. **Target** — Active, Selected, Collection, Object or Empty. Choose *Geometry* (exact) or *Bounds* (fast)
   analysis and the subject's front direction (Auto works for most models; set it explicitly if the camera
   looks at the back).
2. **Analyze** shows width / depth / height and whether the subject is animated.
3. **Shot** — pick a category and shot, then **Generate Camera**. Generating the same shot for the same
   subject again updates that camera instead of making a copy.
4. **Advanced** — override lens, margin, placement, azimuth/elevation, roll, fit by distance or by lens.
   **Reframe** applies these to the active add-on camera. With *Live Preview* on, changes apply immediately.
5. **Rig** — select Target / Pivot / Aim / Camera to adjust by hand, convert an existing camera into a rig,
   duplicate or delete a rig, show the camera path.

## 3. Library
Multi-camera coverage (4/8/12/16 or a custom ring) and the preset list. Presets store the panel settings
(not scene objects). Saving over an existing name asks first.

## 4. Animation
Choose a movement, start frame, duration, amount and easing; optionally reverse, loop (ping-pong) or cycle.
**Mode** decides what happens to existing keys: *Replace*, *Extend* or *New Action*.
**Clear Movement** removes only the rig keys the add-on manages.
**Camera Shake**: pick a profile, intensity, frequency, seed, frame range and decay, then **Apply Shake**;
**Remove Shake** returns the camera to its exact previous state.

**Camera Path & A → B**:
- *New Path Curve* creates an editable arc starting at the camera. Edit it, then press **Follow Curve**; the
  camera keeps looking at the subject.
- For a pose move: frame the start, press **Set A**; frame the end, press **Set B**; then press
  **Animate A → B**.

**Wall Avoidance** (interiors): on each frame where something blocks the view, the camera moves in front of
it. *Keep Framing* widens the lens to compensate. **Clear** restores everything.

## 5. Lens & Focus
Pick a sensor body and a lens (or a lens kit). *Keep Framing* changes the distance so the subject keeps the
same size. Focus presets set the f-stop from the real subject depth; the panel shows the sharp range and warns
when part of the subject is soft. At close range (small products, macro) the sharp zone is physically thin:
use *Keep Subject Sharp*, move the camera back, or accept the shallow look. **Rack Focus** animates focus
between two objects.

## 6. FX
**Insert FX** adds the *CCA Cinematic FX* group between your render and the output; your existing nodes stay.
Toggle and tune each effect, pick a colour grade, **Reset** to defaults, **Remove** to take it out again.
Only effects supported by your Blender version are listed. Motion blur settings are here too.

## 7. Studio (backdrop and lighting)
**Studio Backdrop**: choose a style and press **Add Backdrop**. It is also in the F7 menu with a colour picker.

| Style | Use it for |
|---|---|
| *Sweep* | The classic L-curve paper roll. |
| *Cyclorama* | A rounded corner studio. |
| *Round Studio* | Orbits and 360° spins. |

- The backdrop opens towards the active camera and is sized to fill its view.
- Colour, roughness and *Self Light* change live. Size, curve and segments apply when you press
  **Rebuild Backdrop**.
- **Not Selectable** keeps you from clicking it by accident.

Lighting: pick a preset and **Build Lighting**. Lights are placed relative to the active camera and scaled to the subject.
Building again for the same subject replaces only that add-on rig. **Hide Other Lights** is reversible.

## 8. Composition
Choose a rule and **Apply** to re-place the subject; Blender's camera guides are synced, and the viewport
overlay draws the golden spiral, leading lines and aspect guides. Suggestions point out framing problems.

## 9. Shots
Add the active camera as a shot, edit its frame range and notes, reorder, duplicate (with an independent
camera), preview, **Sequence** shots back to back and **Rebuild Markers** so the timeline switches cameras.

**Render Queue & Storyboard**
- **Render Shots** renders each shot with its own camera and frame range into `renders/<shot>/` and marks it
  *Rendered*. *Stop Queue* stops after the current render.
- **Create Storyboard** writes `storyboard.html` (print it to PDF from the browser) and a PNG contact sheet.

**Live Director**
- Press **Start Live Take**: playback runs and keys **1–9** cut to the listed cameras. **Esc** finishes.
- The cuts are timeline markers bound to cameras; **To Shots** turns them into shots.

**Cut to the Music**
- Choose a WAV file, cut every N beats and press **Cut to the Beat**.
- The BPM is shown; the music can be added to the timeline and the scene length fitted to it.

## 10. Production
- **Product Production**: choose a commercial style and which steps to run (coverage, lighting, animation,
  FX, output); a single click builds the complete setup and reports each step.
- **360° Product Spin**: 24/36/72 frames all around the product (optionally the lights and backdrop turn
  along); **Render Images** writes numbered PNGs to `spin/`.
- **Film**: dialogue coverage for two characters, follow camera, action presets, whip transitions.

- **Studio Templates**: *Luxury Dark*, *Clean White Catalogue*, *Tech Launch*, *Soft Beauty*, *Bold Sport*,
  plus your own. **Build Studio From Template** runs every step; a step that fails is reported and skipped.
  Type a name and press **Save** to store the current settings and studio as your own template
  (Blender config folder ▸ `cinematic_camera_assistant/templates`).
- **Brand Kit & End Card**: brand name, slogan, logo (PNG/JPG; export SVG logos as PNG first), font and four
  colours. **Apply Brand Colours** colours the backdrop gradient and podium. **Add End Card** fades in a
  brand-colour plate, the logo and the slogan over the last *Card Length* frames of the active camera.
- **Exploded View**: select the product's parts (or use a product whose parts are children of the main
  object). *Outwards* or *Stacked*, distance, start and length. The parts fly apart, hold and come back;
  **Remove Exploded View** puts them back exactly.

## 11. Export
Resolution / platform output presets, **Export FBX** (cameras, with animation, or full rig), shot metadata
JSON, preset import/export, project save, and the *Cinematic Studio* workspace.

- **Output Formats**: tick 16:9, 9:16, 1:1 and 4:5 and press **Render All Formats** (still, or the animation).
  Files go to `formats/<16x9|9x16|1x1|4x5>/`; the subject keeps its size in each.
- **Animatic & Edit Export**: **Render Animatic** writes `animatic/<file>_animatic.mp4` with shot names,
  camera and frame burned in (and your note), including the timeline music. **Export Edit** writes EDL and
  FCP7 XML (Premiere Pro, DaVinci Resolve) and FCPXML (Final Cut Pro) to `edit/`. Press *Timeline Markers*
  in Shots first so each shot has its camera.

- **Render Quality**: *Draft* (50 %, 32 samples), *Normal* (128 samples) or *Final* (512 samples, more
  bounces) ▸ **Apply Quality**. **Estimate Render Time** renders two tiny test frames and shows the expected
  time per frame and for the whole animation on this computer.
- **YouTube Thumbnail** (Output Formats): finds the frame where the product is biggest and fully in view,
  slides it to the right and renders `thumbnail/thumbnail.png` (1280×720) with the title on the left.
- **After Effects (.jsx)** and **Unreal Engine (FBX)** in Production Export. In After Effects use
  *File ▸ Scripts ▸ Run Script File…*; a new comp with the cameras (position, point of interest, zoom,
  roll, focus distance) is created.
- **360° Product Spin ▸ Looping Video**: after *Render Images*, **Make Loop** writes a looping GIF and/or MP4
  next to the images. (Animated WebP cannot be written by Blender.)

## 12. New tools in other sections
- **Studio ▸ Podium & Cards**: a podium style (cylinder, box, steps, hexagon), size, height, colour and
  roughness; **Add Podium** puts it under the product. **Bounce Cards & Flags**: white bounce, black flag or
  both, side and distance; they stay outside the frame.
- **Studio ▸ Backdrop**: *Gradient* with a top colour and a *Halo* (strength and size).
- **Production ▸ Transparent PNG**: soft shadow on or off, keep the podium, samples and denoise;
  **Render Transparent PNG** writes `transparent/<product>.png`.
- **Production ▸ Batch Product Shoot**: products = a collection or the selection; choose backdrop, podium,
  lighting, transparent and whether to keep each setup. **Shoot All Products** renders `batch/<name>.png`.
- **Lens ▸ Anamorphic Look**: 2.39:1 frame, oval bokeh, horizontal flares, optional depth of field;
  **Remove Anamorphic Look** restores everything.
- **Smart Camera ▸ Camera From View & Live Recording**: find an angle in the viewport and press
  **Camera From View**. **Record Camera Live** starts playback; move the mouse to orbit (or pan), the wheel
  dollies, Esc or right-click stops. *Smoothing* evens out the hand movement.

- **Studio ▸ Reflective Floor & Atmosphere**: **Add Reflective Floor** (size, blur, colour — live) and
  **Add Atmosphere**: haze density, a light beam through it and floating dust. Light shafts look best in
  Cycles.
- **Animation ▸ Dolly Zoom & Speed Ramp**: **Push In** / **Pull Out** for the vertigo effect (the product
  keeps its size while the background stretches). **Speed Ramp** slows the camera move down around the
  *Slow Point* and speeds it up again with the same total length; **Remove Speed Ramp** restores the timing.
- **Shots ▸ Shot Transitions**: Zoom Punch, Spin, Fade Through Black / White / Brand Colour at every cut
  (press *Generate Shot Sequence* first).
- **Lighting**: the default *Professional Product Commercial* preset and all lights are calibrated for a
  correct exposure — nothing blows out at Light Power 1.0. Raise or lower *Light Power* to taste.

## Turkish interface
Edit ▸ Preferences ▸ Interface ▸ Translation ▸ Language: *Türkçe*. The whole add-on (panels, buttons,
tooltips, messages and the Reset Everything window with **Evet** / **Hayır**) is shown in Turkish.

## Tips
- *Undo* (Ctrl+Z, or the Undo button) works for every operator that changes the scene.
- Animated subjects: the rig target follows the subject, so cameras track it automatically.
- Very large or very small scenes work; distances are computed from the real geometry and scene units.
