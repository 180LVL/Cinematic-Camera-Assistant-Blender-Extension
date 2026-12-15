# Feature Reference — v1.0.0

## Subject analysis
- Targets: active object, selected objects, a collection, a picked object, or an empty (point target).
- Reads **evaluated** geometry (modifiers, scale, rotation, parenting) — mode *Geometry* (exact vertices)
  or *Bounds* (oriented bounding boxes, fast for heavy scenes).
- Measures width, depth, height, radius and centre in the subject's own frame; detects the subject's front
  (Auto, −Y, +Y, +X, −X, or world-aligned) and whether it is animated.
- Children of selected objects are included; the add-on's own helpers are ignored.

## Framing solver
- Closed-form perspective solve: the subject is fitted inside a chosen margin either by camera **distance**
  or by **focal length**, for any sensor and output aspect ratio.
- Subject placement in frame (rule of thirds etc.) uses lens shift so the subject keeps its framing.
- Ground clamp: low angles are raised in 2° steps until the camera is above the ground plane (reported).
- The camera is pushed back if it would end up inside the subject.

## Shot library — 36 shots
**Product (13):** Premium Product Hero, Luxury Commercial, Three-Quarter, Front, Side, Rear, Top, Macro Detail,
Beauty, Floating, Minimal Studio, Catalog, Rotating Presentation.
**Film (17):** Extreme Wide, Establishing, Wide, Medium Wide, Medium, Medium Close-Up, Close-Up, Extreme Close-Up,
Low Angle Hero, High Angle, Dutch Angle, Over-the-Shoulder, POV, Tracking Composition, Symmetrical,
Leading Lines, Dynamic Perspective.
**Hero (6):** Low Front, High Three-Quarter, Side, Dramatic Close-Up, Wide Environmental, Centered Symmetrical.

Each shot defines azimuth, elevation, lens, margin, placement, roll, framed region (full / upper part / detail),
aim point, f-stop, suggested lighting and movement.

## Camera rig
`Target` (shared per subject, follows animated subjects) → `Pivot` (orbit/offset) → `Aim` + `Base` →
`Camera` (roll in local Z, shake on delta channels only). Optional focus empty for focus pulls.
All parts are selectable from the panel. Rigs can be duplicated (independent data and actions), deleted
(only add-on objects), or created from an existing user camera (**Convert Camera** keeps the original
animation as a fake-user action).

## Multi-camera coverage
4, 8, 12 or 16 cameras, a custom ring, or the **Pro Product Angle Set (10)**: Hero (85 mm), Front (100 mm),
3/4 Right and Left (85 mm), Profile (100 mm), Catalogue High, Top Down (60 mm), Low Angle, Detail (105 mm)
and Rear 3/4. Existing cameras of the same shot/subject are reused, not duplicated. Pro Angle Set creates no
camera-binding markers and switches an existing backdrop to Round Studio.

## Movement — 27 types
Dolly In/Out, Truck Left/Right, Pedestal Up/Down, Crane Up/Down (jib arc), Orbit 90°/180°/360°, Circular Orbit
(cyclic), Arc, Tracking (along the subject's front), Push In (with slight lens change), Pull Back, Reveal,
Parallax, Focus Pull, Sweep, Slow Cinematic Rotation, Aerial Drone, Handheld, Steadicam, Product Turntable (cyclic),
Dolly Zoom In / Out (vertigo: lens keyed every frame so the subject keeps its size).

**Speed ramp:** re-times the camera move through a fast–slow–fast time curve with the same total length;
the original actions are kept and restored exactly. **Transitions** between shots: Zoom Punch, Spin, Fade
Through Black / White / Brand Colour.

Options: start frame, duration, distance/angle amount, easing (linear, ease in, ease out, ease in-out, smooth),
reverse, ping-pong loop, cycle. Modes: **Replace** (rig keys only), **Extend** (append after the last key)
or **New Action** (keeps the previous action with a fake user).

## Camera shake — 9 profiles
Handheld Documentary, Action, Horror, Explosion, Earthquake, Walking, Running, Subtle, Vehicle.
Implemented as named noise F-modifiers on delta location/rotation: seedable (reproducible), with intensity,
frequency, start/end and decay; **Remove Shake** restores the camera exactly.

## Lens, sensor and focus
- Lenses 14–135 mm, 8 lens kits; **Apply Lens** can keep the framing by compensating distance.
- Sensor presets: Blender default, Full Frame, Super 35, ARRI Alexa Mini, ARRI Alexa LF, RED V-Raptor,
  Sony Venice, Blackmagic URSA (sensor dimensions only).
- Depth of field with thin-lens maths (circle of confusion = sensor diagonal / 1500): presets Keep Subject Sharp,
  Product, Portrait, Background Separation, Macro, Film (anamorphic bokeh), Deep Focus, Manual.
  Shows near/far limits, hyperfocal distance and honest warnings when the subject is not fully sharp.
- Rack focus between two objects with keyframes.

## Studio backdrop
- **Styles:** Sweep (L-curve), Cyclorama (rounded corners) and Round Studio (360°).
- **Geometry:** generated with bmesh, with a flat floor and smooth coves.
- **Sizing:** from the subject's bounds and the active camera's frame corners, so the frame is covered. A Round
  Studio encloses every add-on camera over its whole movement and grows when a camera leaves it.
- **Material:** colour, roughness and self-light are live; the colour picker is also in the F7 menu.
- **Shape:** size, curve and segments apply on Rebuild.
- **Safety:** tagged, kept in its own collection, excluded from subject analysis and not selectable by default.

## Lighting — 15 presets
Professional Product Commercial (default), Three-Point, Hollywood, Luxury Product, Softbox Commercial, Automotive, Film Noir, Cyberpunk, Horror,
Moonlight, Dramatic Rim, High Key, Low Key, Product Showcase, Metallic.
Lights are placed relative to the camera direction and scaled to subject size. Energy is calibrated from a
target exposure (measured in Cycles): area `P = v·π²·(d²+X)`, spot/point `P = v·4π²·d²`, sun `v·π`, so the
key lands the subject at about 0.9 and product presets clip less than 3 % of the frame;
one light rig per subject, replaced only by a new add-on rig. Other scene lights can be hidden and restored.

## Composition
10 rules (rule of thirds, golden ratio, golden spiral, centre, symmetry, leading lines, diagonal,
negative space, depth, product advertising); syncs Blender's own camera guides; viewport overlay for golden spiral,
leading lines and aspect-ratio letterbox guides (2.39, 1.85, 16:9, 9:16, 4:5, 1:1); framing suggestions.

## Cinematic FX (compositor)
One node group *CCA Cinematic FX* inserted into the existing compositor chain (never clears your nodes):
lens distortion, chromatic aberration, streaks, glow, bloom, halation, contrast, highlights, 8 colour grades
(Neutral, Teal & Orange, Warm Luxe, Cool Tech, Bleach Bypass, Noir, Soft Pastel, Cinematic Contrast),
vignette, film grain (Blender 4.5+). Each effect toggles individually; **Remove** restores the original link.
Only effects the running Blender supports are shown.

## Camera paths
- **Follow a Curve:** Bezier, poly or NURBS curves (the first spline). Up to 240 linear keys with easing;
  the aim stays on the subject.
- **Pose A → B:** position, aim, lens and roll, with the movement easing.
- **Wall Avoidance:** a ray from the aim to the camera on every frame. The camera is keyed in front of
  blockers, with dolly-zoom lens compensation, and is fully removable.

## Production modes
- **Product Production** — 9 commercial styles (Luxury, Tech, Cosmetic, Watch, Automotive, Jewelry,
  Electronics, Industrial, Minimal): camera, coverage, lighting, focus, movement, FX look and output preset.
- **Film**: dialogue coverage (master, two over-the-shoulders, two singles), follow camera, action presets,
  whip-pan transitions.
- **One-Click Cinematic** on the Home section.

## 360° product spin
- 24, 36 or 72 frames at exact angle steps.
- The lights and backdrop can turn with the camera; removing the spin releases them in place.
- Renders numbered PNGs.

## Shots and sequencing
Shot list (name, camera, frame range, movement, notes, render status), add/duplicate/rename/delete/reorder,
preview, sequence shots back to back, timeline markers that switch the active camera (only `CCA ` markers are
managed), camera comparison (cycle / split view).

## Render queue, storyboard, director
- **Render queue:** per-shot camera, frame range and folder. Filters: pending, approved, all, selected.
  Runs in the background in the UI; statuses are updated and settings restored.
- **Storyboard:** previews (Workbench or the scene engine), an HTML page that prints to PDF, and a numbered
  PNG contact sheet.
- **Live director:** a modal operator; keys 1–9 during playback write camera-bound `CUT` markers. Cuts can
  become shots.
- **Music cuts:** WAV beat tracking (onset envelope, autocorrelation tempo, phase search). Cuts every
  1–16 beats round-robin over the cameras; optional sound strip and scene length.

## Output and export
- Resolution presets (HD, QHD, UHD, vertical, square) and platform presets (YouTube, Shorts, Reels, Instagram
  post, TikTok, product commercial, film); frame rate and motion blur. Cameras are re-framed for the new aspect.
- **FBX export** of cameras, cameras + animation, or the full rig; the file is verified on disk.
- Shot metadata JSON export; project save (optionally as a copy).
- Presets: JSON in Blender's user config folder (`cinematic_camera_assistant/presets`), with validation,
  save / load / rename / duplicate / delete / import / export, and confirmation before overwriting.
  11 built-in library presets.
- *Cinematic Studio* workspace with a camera-preview viewport and timeline.

## Commercial toolset
- **Studio templates:** 5 built-in looks + your own (JSON); one click builds cameras, backdrop, podium, lights,
  floor, atmosphere, movement and grade.
- **Exploded view:** delta-location keys, outwards or stacked, assemble–explode–hold–reassemble; removable.
- **Brand kit:** slogan, logo, font, four colours; applies to backdrop and podium.
- **End card:** logo + slogan + brand plate parented in front of the camera, fading in; DOF off only while it
  shows.
- **Reflective floor:** glossy disc with radial fade (EEVEE raytracing/SSR switched on and journaled).
- **Atmosphere:** Principled Volume haze sized to enclose camera and product, a spot light beam, dust
  particles (Newtonian, brownian, no gravity).
- **Delivery:** looping GIF (own LZW encoder) and MP4 from spin images; After Effects `.jsx` cameras;
  Unreal FBX; Draft / Normal / Final quality with a measured time estimate; YouTube thumbnail from the best
  frame.

## Undo, history and reset
- Undo / Redo buttons and a history of the last 12 add-on steps.
- Every add-on operator journals the first original value of any scene setting it changes (camera, world,
  frame range, render size, fps, engine, motion blur, film transparency, output format, colour management,
  Cycles samples and denoising, compositing).
- **Reset Everything** (with a Yes / No confirmation): removes all add-on objects and data blocks (tagged),
  markers named `CCA nn` / `CUT nn`, music strips, the FX node, the shot list and demo scenes. It restores the
  journal, the hide states and converted user cameras. User data is never removed.
- **Reset Settings**: panel options back to default.

## Podium, cards and shadow catcher
- Podium styles: cylinder, box, steps (two tiers) and hexagon; bevelled top; the top sits exactly at the
  product's base; live colour and roughness; the backdrop floor moves under it.
- Bounce card (white, with adjustable bounce) and flag (black), outside the frame, invisible to the camera
  and to shadows, placed opposite the add-on key light.
- Shadow catcher floor for transparent renders.

## E-commerce and batch
- Transparent PNG (RGBA) with soft shadow via Cycles; the backdrop is hidden only during that render.
- Batch shoot of a collection or the selection: same camera shot, podium, lighting, backdrop and optional
  transparency per product; temporary setups are removed afterwards (or kept on request).

## Formats, animatic and edit lists
- 16:9 (1920×1080), 9:16 (1080×1920), 1:1 (1080×1080), 4:5 (1080×1350); the lens (or orthographic scale) is
  adjusted so the subject keeps the same fill. Render settings are restored after each format.
- Animatic MP4 (H.264, AAC when there is sound) with burned-in shot, camera, frame, lens and note.
- EDL (CMX3600), FCP7 XML (xmeml v5), FCPXML 1.9; record timecode from 01:00:00:00; one event per shot.

## Anamorphic, camera from view, live recording
- Anamorphic: 2.39:1 frame (even pixel height), aperture ratio 2 (oval bokeh), round bokeh blades, optional
  horizontal streak flares; everything stored and restored exactly.
- Camera From View: the viewport's view matrix and lens become a rigged Cinematic camera, aimed at the
  subject when it is in front, optionally added as a shot.
- Live recording: 60 Hz sampling during playback, orbit or pan with the mouse, wheel dolly, smoothing of
  0–10 frames, keys on the rig controls; Esc / right-click or reaching the end stops.

## Demo and first steps
- Demo scene: perfume bottle, podium, gradient backdrop with halo, lighting, hero camera and a slow rotation,
  in its own scene. Reset Everything removes it.
- First Steps checklist that follows the project's state.

## Turkish interface
- Blender's translation system (`tr_TR`): panels, section tabs, buttons, properties, enum items, tooltips,
  reports and the confirmation window. English stays the default.

## Interface
Sidebar tab **Cinematic Cam** with 11 sections (Home, Smart Camera, Library, Animation, Lens & Focus, FX,
Lighting, Composition, Shots, Production, Export); context-sensitive buttons; **F7** quick menu in the viewport (shot, camera switching, movement and quick tools: focus, shake, lighting, shots, FX).
