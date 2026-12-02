# CS427 Course Project - Direct Volume Rendering (Checkpoint, Week 10)

Team: Omar Hesham (247469), Lekaa (246683)
Topic: Volume Rendering (Medical/Scientific) - see `../Idea_Decision.md`

## UPDATE (2026-12-02, later pass): acceleration-structure comparison, SSIM, regression harness

Phase 3 (Week 13) work, done concurrently with (and independently of, per their own
separate scope) a real-dataset swap-in pass. Scope here: a second, dataset-agnostic
empty-space-skip technique for a real technique-vs-technique comparison; SSIM alongside
the existing PSNR; and a small regression/sanity script over the existing `--snapshot`
verification path.

1. **Min-max brick grid - DONE, confirmed, and honestly a worse result than the old
   technique on this dataset.** New key `K` cycles the empty-space-skip technique:
   `none -> sphere -> min-max grid` (also settable at startup/benchmark with
   `--skip-mode=none|sphere|grid`). `buildMinMaxGrid()` in `Main.cpp` splits the loaded
   volume into an 8x8x8 grid of bricks and stores each brick's (min, max) density in a
   tiny `GL_RG8` 3D texture (1 KB); `brickEmpty()` in `fshader.glsl` looks up the current
   brick's max density and, if it maps to a negligible transfer-function alpha, the DVR
   loop jumps a whole brick width instead of one fine ray-march step. Unlike the old
   analytic-sphere bound (`uSkipMode == 1`, dataset-specific: only correct because the
   synthetic phantom happens to be radially zero outside r>1), this is built from
   whatever voxel buffer is actually loaded, so it is NOT tied to the phantom's shape.
   **Measured startup-benchmark FPS** (`fps_benchmark_results.csv`, synthetic phantom,
   64^3 volume, 8^3 bricks):

   | Steps | none | sphere | min-max grid |
   |---|---|---|---|
   | 32  | 101.7 | 148.5 | 98.3 |
   | 64  | 95.7  | 138.1 | 79.4 |
   | 128 | 64.5  | 102.9 | 50.8 |
   | 256 | 38.4  | 69.4  | 31.4 |

   Read honestly: the min-max grid is *slower* than both plain `none` and the old
   `sphere` bound here, not faster. Reasoning why, stated plainly rather than hidden:
   (a) at only 8 bricks per axis the phantom's smoothly-varying shells leave very few
   bricks fully below the visibility threshold -- most bricks are "mixed" and can't be
   skipped at all, so there's little empty space left to actually save; (b) every
   surviving step now pays an extra texture fetch + `transferFunction()` call just to
   *check* brick emptiness, which is pure overhead when the check usually says "not
   empty, march normally." The analytic sphere bound wins here because it is nearly free
   (two dot products, once per pixel, before the loop even starts) and the phantom's
   empty region genuinely is a sphere. This is itself a real, reportable comparative
   result for the project's "none vs technique A vs technique B" angle -- not every
   acceleration structure wins on every dataset/geometry, which is exactly the kind of
   finding the Phase 1 papers' comparison framing was chosen to produce. Correctness
   (not just speed) was checked by pixel-diffing all three modes' default-DVR renders
   against each other: `none` vs `grid` differ by only 1.42% of pixels (mean abs diff
   0.86, i.e. the two renders are visually the same volume, as they should be -- grid
   skipping must never change WHAT is visible, only how fast it's computed); `none` vs
   `sphere` differ by 4.18% (mean 3.25), slightly more because narrowing `[tNear,tFar]`
   also slightly shifts the per-pixel jitter/step positions, not because either is wrong.
   A future pass could retry this with a finer grid (e.g. 16^3 or 32^3 bricks) or on the
   real dataset (where empty regions may be larger/more contiguous), which is a concrete
   follow-up, not a fix needed now.
2. **SSIM - DONE, measured, real number.** Alongside the existing PSNR
   (MSE=509.45, PSNR=21.06 dB, synthetic phantom, 32 vs 256 steps, sphere skip), the
   same pair of snapshots now also reports **SSIM = 0.8038** (via `scikit-image`'s
   `structural_similarity`, `tools/measure_quality.py`, committed so this is
   reproducible rather than a one-off number). Re-ran the MSE/PSNR computation too to
   confirm it reproduces exactly (509.45 / 21.06 dB, bit-for-bit matching the earlier
   pass) before trusting the new SSIM figure next to it. **Not yet re-run against the
   real dataset** (that swap-in is a separate, concurrent pass this session) -- re-run
   `tools/measure_quality.py` once it lands, don't assume these numbers carry over.
3. **Regression/sanity harness - DONE.** `tools/regression_check.py` runs the built
   `.exe` through all four existing `--snapshot` combinations (default DVR, iso,
   clip, iso+clip), pixel-diffs each against its checked-in `confirmed_render_*.png`
   reference (fails if >10% of pixels differ by more than 15/255, or if a render comes
   back blank), and smoke-tests (non-blank only, no golden reference yet) the two new
   `--skip-mode=none|grid` combos. **Ran it after all the changes above: all 6 checks
   pass, 0.00% diff on every combo with a reference** -- i.e. none of this pass's
   shader/C++ changes altered any previously-confirmed render, which is exactly the
   regression this harness exists to catch early next time.
4. **Build verified clean.** Both `Debug|x64` and `Release|x64` rebuilt with 0 errors
   via MSBuild after these changes.
5. **Ambient occlusion/shadows - not attempted this pass**, per its own stated lowest
   priority (no hardware RT on the GTX 1060, most expensive item for the least payoff);
   left for a later pass only if time remains after the real-dataset work and the
   written report.

**Still needs a human:** in addition to the existing orbit/TF-shift/iso/clip items,
press `K` in Visual Studio and visually confirm the march visibly jumps/skips through
empty space differently in each of the three modes (the FPS numbers above are real and
measured, but nobody has watched the live stepping behavior on a real display yet).

## UPDATE (2026-12-02): iso-surface rendering mode + clipping plane - both confirmed

The two remaining Phase 2 (Weeks 8-9) items from `Idea_Decision.md` - "iso-surface mode" and
"clipping planes" - are now implemented, built, and verified by snapshot (same non-interactive
method as every other feature in this README; no live display is available in this environment).

1. **Iso-surface mode - DONE, confirmed.** New uniform `uRenderMode` (0 = the existing DVR
   composite, 1 = iso-surface) and `uIsoValue` (the threshold) in `fshader.glsl`. In iso mode the
   shader marches the same ray/box/sphere span as before, but instead of alpha-compositing every
   sample it walks sample-to-sample looking for the first place density crosses `uIsoValue` from
   below, linearly refines the crossing point between the two samples, shades that single point
   with the existing Blinn-Phong `shadeSample()`, and writes it out fully opaque (`alpha=1`) -
   stopping the march there. If no crossing is found the pixel is discarded (empty), matching how
   a real iso-surface renderer behaves (either you hit the surface or you don't; no partial
   transparency). Toggled live with key `M`; proven non-interactively with
   `--snapshot --snapshot-mode=iso`. `confirmed_render_iso.png` shows a solid, continuously
   Phong-shaded blob with visible bumpy structure (the value-noise term in the density field
   creating a genuinely non-spherical first-crossing surface) - a real, different rendering
   algorithm from the translucent DVR composite, not a recolored version of it: 271,392 of 630,000
   pixels (43.1%) differ from the DVR baseline by more than 15/255, mean abs diff 21.58 (see
   `confirmed_render_baseline.png` vs `confirmed_render_iso.png`).
2. **Clipping plane - DONE, confirmed.** New uniforms `uClipEnabled`, `uClipNormal`, `uClipOffset`
   plus a `clipPlaneIntersect()` helper in `fshader.glsl`: it intersects the ray against the
   half-space `dot(p, uClipNormal) <= uClipOffset` and tightens `[tNear, tFar]` to the kept side
   before marching, in BOTH render modes, so the clip applies uniformly whether compositing or
   hunting for an iso-crossing. A single fixed `+X` plane is enough to prove the mechanism; its
   offset slides live with `</>` and the whole thing toggles with `C`. Proven non-interactively
   with `--snapshot --snapshot-clip`: `confirmed_render_clip.png` visibly shows the phantom
   cross-sectioned down the middle with its concentric shell structure exposed (you can SEE the
   layering that DVR normally hides under surface opacity) - 226,753/630,000 pixels (36.0%) differ
   from the unclipped baseline, mean abs diff 20.00. Also confirmed composing with iso mode
   (`--snapshot-mode=iso --snapshot-clip` -> `confirmed_render_iso_clip.png`, a clipped solid
   iso-surface showing its own interior) - 165,104/630,000 pixels (26.2%) differ from the
   unclipped iso render, proving the clip is not a DVR-only special case.
3. **Build verified clean.** Both `Debug|x64` and `Release|x64` rebuilt with 0 errors via MSBuild
   after these changes (only pre-existing warnings from the course's own unmodified `Angel.h`/
   `mat.h` headers, unrelated to this change).

**Still needs a human** (in addition to the existing orbit/TF-shift items): open the project in
Visual Studio, press F5, and confirm interactively that `M` smoothly toggles between a translucent
and a solid-opaque render, `;`/`'` visibly grow/shrink the iso-surface as the threshold moves, and
`C` + `</>` let you slide a visible cut plane through the volume while orbiting around it - the
snapshot path above proves each static combination renders correctly, not the live keyboard
callbacks themselves (same caveat as orbit and the TF-shift keys already noted below).

## UPDATE (same session, third pass): Phong shading, live TF control, empty-space skip - all confirmed

Picking up exactly where the "not yet done" list on the checkpoint deck left off:

1. **Found and fixed a real bug before any of this could even build**: the
   previous pass's own `VolumeRenderer.vcxproj` edit (the shader-copy
   post-build step) left an illegal `--` inside an XML comment, which is
   forbidden by the XML spec and made MSBuild refuse to load the project
   file at all (`MSB4025`). Fixed (just reworded the comment); confirmed
   the project builds clean again afterward.
2. **Phong/Blinn-Phong shading - DONE, visually confirmed.** `fshader.glsl`
   now computes the density gradient via central differences (6 extra
   `texture()` taps, only where the TF's alpha is non-negligible) and uses
   its negation as a surface normal for ambient+diffuse+specular lighting
   from a fixed camera-relative light. `confirmed_render_phong.png` shows
   real directional shading and a visible specular highlight that the flat
   version never had - a real, confirmed visual difference, not a guess.
3. **Live transfer-function control - DONE, confirmed by diffing two real
   renders.** `[` / `]` shift a new `uTFShift` uniform that offsets every
   TF breakpoint; `--snapshot-tf=F` drives it non-interactively for proof.
   Rendered the same frame at `tfShift=-0.15` vs `+0.15`: 279,494 of 630,000
   pixels (44%) changed by more than a few intensity levels, mean abs diff
   9.36 - a real, substantial, non-cosmetic difference (see `tf_low.png`
   vs the default render). The live `[`/`]` keys themselves still need a
   human at a real display to confirm interactively (same caveat as orbit).
4. **Empty-space skipping - DONE, measured.** The phantom's density is
   analytically zero outside the unit sphere even though the texture fills
   the whole cube, so the shader now also intersects the ray against that
   sphere analytically and marches only the sphere-to-sphere span instead
   of the full cube-to-cube span - a real empty-space skip (distinct from
   the early-alpha-termination that was already there). Re-measured the
   same FPS-vs-steps benchmark after adding both Phong shading AND this
   skip:

   | Steps | Original (no Phong, no skip) | Phong + empty-space skip |
   |---|---|---|
   | 32  | 271.0 | 135.9 |
   | 64  | 193.0 | 131.2 |
   | 128 | 106.0 | 98.9 |
   | 256 | 59.0  | **66.5** |

   Reading this honestly: Phong shading is not free (6 extra texture
   fetches per lit sample), but the empty-space skip recovers most of that
   cost at low quality and *all of it plus a net win* at 256 steps, where
   skipping the empty corner regions matters more than the lighting
   overhead. Both numbers are real measurements from `fps_benchmark_results.csv`,
   not estimates.
5. **PSNR quality-vs-performance - DONE, measured, real number.** Rendered
   the identical frame at 32 vs 256 ray-march steps via
   `--snapshot-steps=N` and computed PSNR in plain NumPy:
   **MSE = 509.45, PSNR = 21.06 dB** (after Phong+skip). SSIM was not
   computed - scikit-image isn't available in this environment and a
   from-scratch windowed SSIM was judged not worth the time this pass;
   PSNR alone is reported, with this gap stated plainly rather than papered
   over.
6. **Real dataset swap-in - still NOT done, by deliberate choice.** Sourcing
   and correctly parsing a real CT/MRI volume's exact byte layout (e.g. from
   klacansky.com/open-scivis-datasets) reliably needs a verified download
   and format-specific loader, which risked destabilizing everything above
   within this pass's time budget. The procedural phantom remains the
   documented, working path; swapping in a real dataset is deferred to
   Phase 3 and flagged honestly on the deck rather than rushed and risking
   a broken loader.

**Still needs a human** (unchanged from the last pass): open the project in
Visual Studio, press F5, and confirm interactively that mouse-drag orbit,
the 1-4 quality keys, AND the new `[`/`]` TF-shift keys behave as expected -
the snapshot path proves individual static frames and uniform updates are
correct, not the live input callbacks themselves.

## Status (honest, as of this checkpoint)

**Compiles and links with 0 errors**, both Debug|x64 and Release|x64, built with
MSBuild from Visual Studio 2022 (v143 toolset). It was also **actually launched**
(not just compiled) from this agent session: the process ran for the full
~6-second startup benchmark without crashing and produced real, clean FPS
numbers that scale inversely with ray-march step count almost exactly as
expected for a per-pixel loop (271 -> 193 -> 106 -> 59 FPS at 32/64/128/256
steps - see `x64/Debug/fps_benchmark_results.csv`). That is strong indirect
evidence the shaders compiled at runtime, the GL context and 3D texture came
up correctly, and the per-fragment ray march is really executing (if the
shader had failed to compile, `InitShader` calls `exit(EXIT_FAILURE)`
immediately and no benchmark data would exist at all; if most rays were
missing the volume box entirely, FPS would stay roughly flat across step
counts instead of dropping with them). **What is still NOT confirmed is
whether the picture it draws actually LOOKS like the intended layered
phantom** - no tool in this session can screenshot a live GLUT window, so a
human still needs to actually look at it once. The ray/box intersection math
and the cube winding order were also checked by hand (see "What was
verified" below).

## UPDATE (same session, later pass): render is now visually confirmed

Added a `--snapshot` CLI flag (see `dumpSnapshotPPM()` in Main.cpp) that
renders exactly one frame, reads it back with glReadPixels, writes it to
`render_snapshot.ppm`, and exits -- this works even from a non-interactive
shell because Windows still creates a real GL-capable window even when
nothing is watching it. The saved, confirmed-good image is
`confirmed_render.png` in this folder: a soft, rounded, skin-toned
translucent shape with visible internal shading -- consistent with what a
3-shell Gaussian-density phantom should look like through this transfer
function.

Two real bugs were found and fixed while getting to that image:
1. **Build bug (fixed in VolumeRenderer.vcxproj):** the .glsl files are
   loaded at runtime from the .exe's own folder, but nothing copied them
   there on build, so edits to the shader kept silently having no effect --
   the running .exe was reading a stale copy left over from an earlier
   build. Added a `CopyShaderFiles` post-build target so this can't
   happen again.
2. **Visual bug (fixed in fshader.glsl):** the first real snapshot showed
   visible "onion ring" banding (the classic ray-marching fixed-step
   artifact). Fixed with a standard per-pixel jitter (`screenHash()`
   offsets each ray's start by a random fraction of one step), turning
   coherent banding into much less visible dithering noise. Also nudged the
   two inner transfer-function opacity stops up (0.05->0.10, 0.18->0.32)
   so the inner shells show a bit more structure.

**Still needs a human:** open the project in Visual Studio, press F5, and
confirm interactively that mouse-drag orbiting and the 1-4 quality keys work
as expected -- the snapshot path only proves one static frame renders
correctly, not the live controls.


### What's implemented (Phase 2 MVP target from `Idea_Decision.md`)
- A synthetic volumetric dataset (concentric density shells + value noise,
  64x64x64 voxels, `GL_R8`) generated procedurally in `Main.cpp` and uploaded
  as one 3D texture.
- A ray-marching fragment shader (`fshader.glsl`) that intersects each
  view ray with the volume's bounding box analytically, marches through it in
  a configurable number of steps, and composites a 5-stop transfer function
  (density -> color + opacity) front-to-back with early ray termination.
- An orbit camera (mouse-drag to orbit, wheel or +/- to zoom) built on the
  course's own perspective-projection / homogeneous-coordinates material
  (Weeks 5-9) via `glm::lookAt` + `glm::perspective`, in the same vertex-
  shader MVP-matrix style as the Lab 6 camera solution.
- A short automatic startup benchmark (steps = 32/64/128/256, ~1.5s each)
  that logs real measured FPS to `fps_benchmark_results.csv` next to the
  `.exe` - this is the Phase 3 "FPS vs step size" experiment from the
  original plan, started early since the numbers cost nothing to collect.

### Why a synthetic dataset, not a real CT/MRI volume
We looked for a small, clearly-licensed, directly-downloadable `.raw`/`.vol`
teaching volume (the classic "CThead" or similar) to use instead. Given this
checkpoint's time budget we did not confirm a working, clearly-licensed
direct download in time, so **we deliberately used a procedurally generated
"phantom" volume instead** - three concentric density shells (loosely
standing in for skin/skull/soft-tissue bands) plus value noise, built in
`buildSyntheticVolume()` in `Main.cpp`. This is a documented placeholder, not
a limitation we're hiding: swapping in a real `.raw` CT/MRI volume later only
requires writing a loader that fills the same `std::vector<unsigned char>`
the synthetic generator fills now, so the rest of the pipeline (3D texture
upload, ray marching, transfer function, camera) does not need to change.
**Sourcing and crediting a real public dataset (with its license noted) is
explicitly carried into the Phase 3 remaining-work list.**

### Deliberately NOT done yet (Phase 2/3 remainder, per the original plan)
(Note: this list is from the first pass. Live TF control, Phong shading,
empty-space skipping, iso-surface mode, the clipping plane, a second
dataset-agnostic acceleration structure, SSIM, and a regression harness are
all DONE now - see the UPDATE sections above. What's genuinely still open:)
- Swapping in a real, credited, open CT/MRI dataset in place of the synthetic
  phantom (a separate, concurrent pass this session; check this file's own
  history/latest commits for its status rather than trusting this line).
- Full written report (intro/methods/experiments/results/discussion/
  conclusion) - this checkpoint is code + deck only.
- Ambient occlusion/shadows (lowest priority; GTX 1060 has no hardware RT).

## What was verified (and how) without a display

Three things that would normally need a human looking at the screen were
instead checked by direct computation, since no screenshot tool is available
in this environment:

1. **Compiles with 0 errors** - actually built via MSBuild, both configs
   (not just "should compile").
2. **Cube face winding is consistent and outward** - verified by computing
   the normal of each of the 6 faces' first triangle with `cross(b-a, c-a)`
   and checking it points away from the cube center; all 6 came back
   consistently CCW-outward (see the project's build log / ask for the
   verification script if you want to re-run it).
3. **Back-face-only culling behaves correctly for a camera both outside and
   inside the box** - reasoned through manually: culling GL_FRONT removes
   the CCW-outward-wound faces, which are "front" when seen from outside
   (so only the far/back faces survive -> correct single exit point per
   ray) and are "back" when seen from inside (so nothing gets culled and
   the box stays visible even if the camera flies inside it, since
   `gRadius` can go below the cube's half-diagonal of `sqrt(3) ~ 1.73`).
   The fragment shader does NOT assume the rasterized position is the ray's
   entry point (it isn't, it's the exit point) - it re-derives the true
   entry point analytically from the camera position via `rayBoxIntersect()`.

None of this replaces actually running it - it only means "the logic should
be correct," not "confirmed correct by seeing it."

## How to run it

**Preferred: open in Visual Studio.**
1. Open `VolumeRenderer.sln` in Visual Studio 2022.
2. Set the configuration to `Debug` or `Release`, platform `x64`.
3. Press F5 (or Ctrl+F5). Visual Studio's default working directory is the
   project folder, so `vshader.glsl`/`fshader.glsl` will be found automatically.

**Alternative: double-click the .exe directly.**
`x64\Debug\VolumeRenderer.exe` or `x64\Release\VolumeRenderer.exe` - both
folders already have `freeglut.dll`, `glew32.dll`, and copies of the two
`.glsl` shader files sitting next to the `.exe`, specifically so a direct
double-click also works (InitShader reads the `.glsl` files relative to the
current working directory, which is the `.exe`'s own folder when launched
this way).

**What you should see:** a dark window; after ~6 seconds (the automatic
benchmark cycling through 4 quality levels, printed to the console) you
should be able to left-click-drag to orbit a glowing, layered, roughly
spherical shape (the synthetic phantom's shells) and press `1`-`4` to change
ray-march quality live, `+`/`-` or the mouse wheel to zoom, `ESC` to quit.
**If you see a black window or nothing at all, that's the thing we could not
verify remotely - please tell me exactly what you see (or send a screenshot)
so it can be diagnosed and fixed**, rather than assuming it's fine.

## File map
- `Main.cpp` - host app: window/GL setup, synthetic volume generation,
  camera, input, the startup FPS benchmark.
- `vshader.glsl` / `fshader.glsl` - the proxy-cube vertex shader and the
  ray-marching/compositing fragment shader (the project's actual novel
  contribution beyond lab content).
- `InitShader.cpp` - unmodified copy of the course's own shader-loading
  utility (from `Trails/Project1`, itself from the Lab 1/2 "Libraries &
  Includes.zip").
- `include/`, `lib/`, `freeglut.dll`, `glew32.dll` - unmodified copies of the
  course-provided freeGLUT/GLEW/GLM/Angel.h libraries (from `Trails/Project1`),
  reused rather than re-downloaded.
- `fps_benchmark_results.csv` - appended to on every run by the startup
  benchmark; real measured numbers, not invented ones (now includes which
  empty-space-skip technique was active for each row).
- `tools/measure_quality.py` - PSNR + SSIM between two `--snapshot` renders
  of the same frame at different step counts; re-run after anything that
  could change render quality (new skip technique, new dataset, retuned TF).
- `tools/regression_check.py` - sanity harness: runs every known
  `--snapshot` combination and pixel-diffs it against the checked-in
  `confirmed_render_*.png` references, so a later change can't silently
  break iso/clip/TF/skip-mode without a visible FAIL.
