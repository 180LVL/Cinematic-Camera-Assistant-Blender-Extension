# Testing

## Result

**Every check passed on every tested version** — Windows 10, factory settings, 15 December 2026:

| Blender | Automated suite | Panels drawn (English / Turkish) | Live director + render queue** | Reset popup, camera from view, live recording, demo*** | Interactive features* |
|---|---|---|---|---|---|
| 5.1.2 | 377/377 | no errors / no errors | 10/10 | 17/17 | OK |
| 4.5.17 LTS | 377/377 | no errors / no errors | 10/10 | 17/17 | OK |
| 4.2.23 LTS | 377/377 | no errors / no errors | 10/10 | 17/17 | OK |
| 4.0.2 | 377/377 | no errors / no errors | 10/10 | 17/17 | OK |

\*\*\* In a real window with simulated input:
- Reset Everything and Reset Settings open their Yes/No window, and opening it changes nothing.
- Camera From View creates a rigged camera exactly at the view and adds a shot.
- Record Camera Live records 78 frames of mouse movement and stops on Esc.
- Yes resets everything and keeps user objects.
- The demo scene opens and a reset from it returns to your scene.

The confirmation window and all panels were also checked on screen in Turkish.

\*\* In a real window with simulated key presses (`--enable-event-simulate`):
- The Live Director starts playback, keys 2 / numpad 3 / 1 cut, 9 is ignored, and Esc stops playback.
- The render queue renders 4 shots in the background, marks them and restores the scene.
- The storyboard is written.

\* In a real window: viewport overlay drawing in camera view, A/B and split-view camera comparison,
Cinematic Studio workspace creation, movement/shake/path/lighting/FX/shot operators, undo after add-on
operations. The 4.x builds were the official portable zips from download.blender.org (SHA-256 verified).
Detailed results are written to `tests/last_results.json` on every run.

The automated suite was also run with Blender set to Turkish (interface and new data names), with the same result on
all four versions. Undo and redo of single steps, whole templates and Reset Everything were checked with real
key presses on all four versions.

Additional checks done by hand:
- Both zips from `build.py` installed into clean profiles on 5.1.2, 4.5.17 and 4.2.23, and the add-on zip on 4.0.2 (classic add-on install and
  `blender --command extension install-file`), enabled, and generated a camera successfully.
- `blender --command extension validate` passes for the extension zip.
- In a real (non-background) Blender window, all 11 sidebar sections and every panel were drawn, and the
  F7 quick menu was opened, with no Python errors.

## What the suite covers (39 groups)

| Group | Checks |
|---|---|
| Pro lighting and angles | Professional Product is the default; calibrated energy formulas for area, sun and point lights; 6 lights built; the key light exposes the subject near 0.9; Pro Angle Set gives 10 distinct angles, binds no markers, switches the backdrop to round, keeps the product in frame and uses 50–110 mm lenses |
| Commercial studio | exploded view moves the parts apart, back together at the end, exact removal, refuses a one-piece product; brand colours reach backdrop and podium; end card plate, logo and slogan inside the frame past the near clip, fade-in, DOF off only during the card and restored; missing logo is an error; reflective floor at floor height with live gloss; haze, beam and dust; haze encloses camera and product; dust count; removal; all-off refused |
| Camera effects | dolly zoom in/out keeps the subject size within 6 % while the lens changes; speed ramp keeps start/end and slows the middle, exact restore, refused on a still camera; zoom, spin and fade transitions at every cut and exact removal |
| Delivery | own GIF encoder decoded back to the frames by a reference decoder; spin loop writes GIF and MP4; After Effects script with camera keys and the correct zoom; Unreal FBX; Draft/Final quality settings; measured time estimate; 1280×720 thumbnail with its title objects removed afterwards |
| Templates and reset | 5 built-in templates; a template builds backdrop, podium, lights, floor, atmosphere and 10 cameras; settings applied; save, list, re-apply, no overwrite, delete; Reset Everything removes every studio object, restores exploded parts and quality settings, leaves no particle settings or ramp backups, keeps user objects |
| Real products | imported models rotated by 90° face the camera; cameras stay inside the round studio during the whole move in all five templates at 2 cm and 1 m; flat products get a higher angle; dust scales with the product; softboxes are not mirrored in the floor; the background light clears the floor; no animation data is left behind by exploded view, shake or deleted cameras |
| The user's own camera | lens, sensor, focus, anamorphic and guide changes are undone by Reset Everything; object names with colons; duplicated and converted cameras: copies go, the original stays; add-on animation is removed, the user's is kept |
| Colour grades | every grade and the contrast effect rendered at three light levels: dark studio tones are neither cut to black nor turned into solid colour, mid grey stays |
| Reset Everything | history and journal recorded; *No* changes nothing; *Yes* removes every add-on object and data block, markers, shots and FX node; resolution, fps and frame range restored; converted user camera returned with its action and lens; user objects, light and marker kept; a second reset is harmless; Reset Settings |
| Podium and cards | 4 podium styles with the top exactly at the product's base; backdrop under the podium; live colour; cards outside the frame and invisible to camera/shadows; removal |
| Transparent and batch | RGBA PNG with transparent background and solid product; settings and backdrop restored; shadow catcher; 3-product batch renders 3 images and cleans up |
| Formats, animatic, edit | 4 aspect ratios rendered; lens and resolution restored; 9:16 keeps the product in frame; MP4 written; EDL/XML/FCPXML written, one EDL event per shot, XML well-formed; timecodes |
| Anamorphic, view camera, demo | 2.39:1 and oval bokeh, exact removal; camera from a view matrix; demo scene built in its own scene without touching yours; reset removes it |
| Reframe on custom cameras | converted user camera and camera from the view reframe without error, keep their angle and lens and frame the product; Live Preview |
| Turkish interface | button, Yes/No, confirmation text, operator and panel labels in Turkish; English again afterwards |
| Studio backdrop | each style: rays through the camera frame all hit the backdrop (also 1 cm and 40 m subjects); the floor sits under the subject; no intersection; smooth coves; live colour; never analysed as the subject; remove keeps user objects |
| Render queue & storyboard | pending-only filter, one folder per shot, statuses, scene settings restored, HTML (escaped notes) and contact sheet |
| Director & music | camera order, same-frame cut replacement, cuts → shots, user/shot markers kept, BPM of generated 120 and 90 BPM click tracks within ±1.5, cut spacing, music strip and range |
| Paths, poses, wall avoidance, spin | curve start/end exact and subject in frame, A → B start/end/lens, wall avoidance pushes in front of a wall and keeps framing, exact lens-animation restore, 15° per frame spin with studio, 24 PNGs, release in place |
| Registration | register / unregister cycles leave nothing behind |
| All shots, small product | every one of the 36 shots frames a 4 cm product inside the frame |
| Large, rotated, off-origin, non-uniform scale | framing and front detection on awkward transforms |
| Multiple selected / collection targets | combined bounds, children, helper exclusion |
| Portrait and 4K output | framing re-solved for other aspect ratios |
| Coverage | 4/8/12/16 cameras, re-running does not duplicate |
| Movements | all 27 movements create keys; orbit angles, cycles, easing, loop, reverse |
| Animation modes | Replace / Extend / New Action; user camera conversion keeps its action |
| Shake | applied, seeded, removed with exact restore |
| Animated subject | the rig follows a moving subject |
| Focus, lens, body | DoF presets, lens with keep-framing, sensor bodies |
| Lighting | rigs per subject, replacement, hide/restore other lights |
| Compositor | user nodes preserved; insert / remove / reset |
| Composition | all rules, guide sync |
| Shots and markers | shot list operations, sequencing, markers |
| Exports and presets | FBX files on disk, metadata, preset save/overwrite protection/rename/import/export/delete |
| Production modes | 4 commercial styles, focus sanity, dialogue coverage, action preset |
| One-click and empty target | one-click flow, empty as target |
| Non-destructive | user objects, lights, collections and nodes untouched |
| UI and paths | every icon name exists in the running Blender; export folder of an unsaved file; compositor mix node |

## Robustness suite

`tests/fuzz_tests.py` looks for crashes and leftovers rather than exact results:

- every operator that can run without a window or a person, in 23 unusual scenes (empty scene, nothing selected,
  edit mode, mesh without vertices, flat plane, hidden, locked, negative scale, 1 mm, 500 m, far from the origin ...);
- every operator twice on a finished studio;
- every choice of the main drop-downs;
- random sequences of 14 steps (1,800 for this release, over twelve seeds), each followed by Reset Everything; objects, materials, animation, camera and
  light data, markers and render settings must be exactly as before.

A clean refusal ("select an object first") is fine; a Python error is a failure.

## Render review

Seven product types (clear glass bottle, chrome ring, watch, phone, flat tablet, chair, headphones) were rendered in
Cycles in all five templates, and three of them from all ten angles, and checked by eye.

## How to run

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --factory-startup --python tests\run_tests.py
```

To keep test presets out of your real config, set a temporary config folder first:

```powershell
$env:BLENDER_USER_CONFIG = "$env:TEMP\cca_test_config"
```

Expected messages in the log: "Elevation raised … above the ground" for low shots of small objects, error
reports from deliberate negative tests, and depth-of-field warnings for macro shots of tiny objects (real optics).

## Known limitations

- Blender 4.1, 4.3, 4.4 and 5.0 were not run; 4.0, 4.2, 4.5 and 5.1 were. macOS and Linux were not run.
- Beat detection reads uncompressed WAV only; it suits music
  with a clear pulse, and the offset field fixes the phase when needed.
- Wall avoidance checks the line from the aim point to the camera; it does not plan a new path around walls.
- Panel layout was reviewed from screenshots at the default sidebar width in 5.1; undo was checked for data
  consistency, but scripted runs cannot reproduce interactive undo steps exactly.
- Sidebar colours follow the Blender theme; add-ons cannot set custom accent colours in the panel.
- Camera bodies are sensor-size presets only (no colour science, codecs or lens metadata).
- Film grain needs Blender 4.5 or newer (shader nodes in the compositor); on older versions it is hidden. Bloom falls back to the glare
  node where a dedicated bloom mode is unavailable.
- At close range (macro, small products) depth of field is physically very shallow; the add-on warns instead of
  faking sharpness.
- There is no licensing or online backend; distribution is by the zip files.
- A single-file version is not provided; the add-on is a package.
