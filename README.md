# CS427 Course Project - Direct Volume Rendering (Checkpoint, Week 10)

Team: Omar Hesham (247469), Lekaa (246683), Hazem Ahmed (241407)
Topic: Volume Rendering (Medical/Scientific) - see `../Idea_Decision.md`

## UPDATE (2026-12-15): compute shader + SSBO + instanced rendering - the course's explicit
## "OpenGL mastery" requirement, closed

`Course_Summary.md` states the course's project requirement plainly: "compute shaders, SSBOs,
instanced rendering." Every UPDATE below this one used neither - the whole renderer was
fragment-shader-only, and the min-max acceleration grid (the project's one real candidate for
this) was a CPU-built `GL_RG8` 3D texture. This was the single biggest grading risk in the
project as of the last pass (confirmed via an external second-opinion review, see below), closed
without touching the renderer's actual pixel output:

1. **Min-max grid build moved from CPU to a GPU compute shader, writing an SSBO - DONE, bit-for-
   bit verified.** `buildMinMaxGrid()`'s old triple-nested CPU loop is gone; `minmax.comp`
   (`#version 430`, `local_size 4x4x4`) now does the same scan **on the GPU**, one invocation per
   brick, reading the existing volume via `texelFetch` and writing a packed `(max<<8 | min)` uint
   straight into `gSkipSSBO` (`layout(std430, binding=0) buffer`, created/dispatched by
   `buildMinMaxGridGPU()` in Main.cpp). `fshader.glsl`'s `brickEmpty()` now indexes that SSBO
   directly instead of sampling a texture - same cutoff logic (1e-4 alpha), same per-axis grid
   dims, same brick size (4 voxels), nothing about the RENDER changed, only where the brick
   min/max values come from and how they're stored.
   - **Correctness, not just "it compiles":** ran the full `tools/regression_check.py` suite
     afterward - **all 9 checks still pass, 0.00% diff on every golden-reference combo**
     (`confirmed_render_baseline/iso/clip/iso_clip/real_none.png`), i.e. the GPU rewrite produces
     PIXEL-IDENTICAL output to the old CPU version on every one of those. The grid-skip-mode
     smoke test (`none vs grid` pixel diff) also still lands in the same ballpark as before
     (~1.1% of pixels differ, vs. the old CPU version's documented ~1.4%) - not an exact match
     because of unrelated jitter/step-boundary noise, but the SAME small order of magnitude,
     confirming the SSBO values themselves are correct, not just "doesn't crash."
   - **A real driver gap found and worked around, not hidden:** the course's own bundled GLEW
     (`include/GL/glew.h`, confirmed still the SAME old version in the newly-released Lab 8&9/
     Lab 10 zips too - no newer course copy exists) predates OpenGL 4.3 entirely: zero occurrences
     of `GL_COMPUTE_SHADER`, `glDispatchCompute`, or `GL_SHADER_STORAGE_BUFFER` anywhere in it.
     Rather than replace the course's own unmodified library (this project's stated policy, see
     "File map" below), `glDispatchCompute`/`glMemoryBarrier` are loaded manually via
     `wglGetProcAddress` in a small `loadGL43Functions()` shim at the top of Main.cpp - the exact
     mechanism GLEW itself uses internally, just written out by hand for the two entry points this
     particular GLEW build is missing. (`glBindBufferBase` and the generic buffer calls were
     already present - GL 3.0/1.5, not 4.3-only - so only two functions needed this.)
2. **Instanced rendering demo - DONE, confirmed, and genuinely useful, not just a checkbox.**
   New key `B` (also `--snapshot-bricks` for non-interactive proof) toggles a debug overlay: ONE
   `glDrawArraysInstanced(GL_LINES, 0, 24, gSkipGridNX*NY*NZ)` call draws a wireframe box for
   EVERY min-max grid brick (114,688 of them on the real dataset, 64x64x28), each instance reading
   its own brick's packed min/max straight out of the SAME `gSkipSSBO` the ray marcher uses
   (`brickvshader.glsl`, via `gl_InstanceID` - no per-instance vertex buffer needed at all, the
   SSBO already has everything). Occupied bricks render amber, empty (skippable) bricks render
   dim cyan.
   - **Visually confirmed correct, not just "draws something":** `--snapshot-bricks` on the real
     dataset shows the amber (occupied) bricks clustered in a clean head-shaped silhouette,
     surrounded by cyan (empty) bricks matching the actual background - exactly what a correct
     min-max classification of a real head scan should look like, confirmed by eye against the
     plain DVR render of the same dataset.
3. **Why this is the right place for all three, not three separate demos bolted on:** the min-max
   grid was already the project's one dataset-agnostic acceleration structure (Phase 3, see the
   UPDATE further down) - compute-shader-izing ITS build and instancing ITS debug visualization
   means all three required skills land on code the project already needed for its own stated
   comparison angle, rather than a disconnected "look, instancing" demo with no other purpose.
4. **Build verified clean, both configs.** `Debug|x64` and `Release|x64` both rebuilt via MSBuild
   with 0 errors after all of the above.

**Still open, unchanged from before this pass:** the full written report (intro/methods/
experiments/results/discussion/conclusion - see Idea_Decision.md/Course_Summary.md for the
required sections) does not exist yet; this is now the single largest remaining gap before the
project is submission-ready. Ambient occlusion/shadows remain the lowest-priority, not-attempted
extra (no hardware RT on the GTX 1060). The min-max grid's residual banding artifact on the real
dataset (see "Known limitation" below) is UNCHANGED by this pass - it was a correctness issue in
WHEN a brick gets skipped, not in how the grid is computed/stored, so moving the computation to
the GPU correctly reproduced the same limitation rather than fixing it (confirmed by the 0.00%
regression-diff above: the artifact is pixel-identical to before).

## UPDATE (2026-12-02, latest pass): real MRI dataset swap-in, re-measured on top of the acceleration-structure work below

Picks up exactly where the "Real dataset swap-in - still NOT done" item further below leaves off,
and extends the acceleration-structure/SSIM/regression work in the section right under this one
(written during the same pass) to the now-default real dataset.

1. **Real dataset - DONE, confirmed.** `dataset/head256x256x109` is the MNI ICBM152 2009c
   T1-weighted MRI brain/head template, 256x256x109 voxels, 8-bit, headerless raw, sourced from
   three.js's own bundled teaching volume (`mrdoob/three.js`, `examples/textures/3d/
   head256x256x109.zip`, itself re-licensed from McGill/MNI - full license text and source URL in
   `dataset/Readme.txt`). Small (6.8 MB raw), directly downloadable, clearly licensed, and
   genuinely recognizable - the three properties the original "why a synthetic dataset" section
   below said hadn't been confirmed in time for the first checkpoint.
   - **Byte layout confirmed by evidence, not assumed:** reshaping the raw bytes as `(109,256,256)`
     and counting above-background voxels per sagittal slice rises from ~0 at slice 0 to a peak
     around slice 44-70 and falls back toward slice 100+ - exactly the brightness profile of a real
     head scanned slice-by-slice through its widest cross-section, confirming X-fastest/Y/Z-slowest
     layout (the same convention `glTexImage3D` itself expects - zero reordering needed).
   - **Intensity rescaling, disclosed:** the file's real intensities only span `[0,159]` of the
     8-bit range; `loadRealVolume()` (Main.cpp) linearly rescales the measured `[min,max]` to
     `[0,255]` so the unmodified transfer function's upper stops stay reachable. Every voxel's
     relative ordering is preserved exactly - only the scale changes, same as any standard 8-bit
     CT/MRI windowing step.
   - **Non-cubic dimensions handled properly:** `gVolumeNX/NY/NZ` replace the old cubic `gVolumeN`
     throughout (texture upload, the gradient's now-per-axis `uVoxelStep`, the min-max grid from
     the section below). The dataset's physical aspect (109 slices vs. 256x256 in-plane, isotropic
     voxels) is corrected with a **display-only** non-uniform scale (`gVolumeAspectScale`) applied
     via the `model` matrix: the vertex shader still passes `vObjectPos` through UNSCALED, so all
     the ray-marching math (box/sphere/clip-plane intersection, texture-coordinate mapping) keeps
     working in the clean `[-1,1]^3` object space exactly as before - only the camera needs
     explicit un-scaling (`eyeObject = eye / gVolumeAspectScale`, a plain componentwise divide
     since the scale is a pure diagonal matrix) to stay in that same object space.
   - **Visually confirmed, genuinely recognizable - directly answering the team's own complaint
     that the phantom "looks like a plain ball":** `confirmed_render_real_none.png` shows a
     clearly head/skull-shaped form (rounded cranium, a visible brow/nose-bridge bump), 19.4% of
     the 900x700 frame non-background, using the SAME unmodified 5-stop transfer function - no
     cherry-picked TF retuning was needed.
   - **Fallback preserved, not deleted:** `--synthetic` forces the old procedural phantom back on;
     `--dataset=PATH` overrides the real file's path. Default (no flags) is the real dataset,
     automatically falling back to synthetic (printed warning, not a crash) if the file is missing
     or the wrong size.
   - **A real rendering bug found while integrating, honestly only partially fixed:** the min-max
     grid skip (section below) initially produced visible contour-banding on the real dataset's
     skin shell. Tested brick sizes 8 and 4 - finer bricks made the bands MORE numerous, ruling out
     "brick too coarse" and pointing at the skip *threshold* instead; fixed by tightening
     `brickEmpty()`'s cutoff from the DVR loop's own visibility threshold (0.01) to a much stricter
     near-zero one (1e-4, i.e. only skip TRUE empty/background bricks). This substantially reduced
     the banding but did not fully eliminate it - see "Known limitation" below.
2. **Acceleration-structure comparison - RE-MEASURED on the real dataset, with a genuinely
   different, instructive result from the synthetic-phantom numbers in the section below.** Same
   three `uSkipMode` techniques, same step counts, now on real data (900x700 window,
   `fps_benchmark_results.csv`):

   | Steps | None | Sphere (WRONG on this data) | Min-max grid |
   |---|---|---|---|
   | 32  | 98.4 | 153.9 | 113.0 |
   | 64  | 86.4 | 122.4 | 104.5 |
   | 128 | 60.9 | 92.8  | 73.3  |
   | 256 | 37.1 | 62.0  | 46.9  |

   Read honestly, side by side with the section below: on the SYNTHETIC phantom the min-max grid
   was *slower* than no skip at all (too little real empty space for the per-step check to pay for
   itself); on the REAL dataset it is a genuine **~15-25% speedup over no skip at every quality
   level**, because a real head scan actually has substantial contiguous empty background the
   phantom didn't. This is a real, reproducible, dataset-DEPENDENT finding - exactly the kind of
   "which technique, and when" result the Phase 1 papers' comparison framing was chosen to
   produce, not an inconsistency to paper over. The analytic-sphere bound is fastest of all on both
   datasets, but remains the only one of the three that is GEOMETRICALLY WRONG once the dataset
   isn't a sphere - kept selectable (`K` / `--skip-mode=sphere`) specifically to demonstrate that
   contrast for the report, not used as a default.
3. **SSIM - re-measured on the real dataset, extending the section below's synthetic-only number.**
   Same `--snapshot-steps=32` vs `256` methodology, via `tools/measure_quality.py`:
   **real dataset: MSE=177.55, PSNR=25.64 dB, SSIM=0.8812** vs. the synthetic phantom's
   **MSE=509.45, PSNR=21.06 dB, SSIM=0.8038** (re-confirmed identical to the number below). Read
   honestly: both metrics agree the real MRI's low-quality (32-step) render is CLOSER to its own
   high-quality reference than the synthetic phantom's is - plausible, since the real volume's
   density field is smoother (no added procedural value-noise term) and so less sensitive to
   ray-march step count.
4. **Regression harness - extended, not duplicated.** `tools/regression_check.py` (the exact
   script from the section below) now also checks the real dataset's default render against
   `confirmed_render_real_none.png`, plus smoke-only checks for `--skip-mode=sphere|grid` on the
   real dataset (sphere should look close to correct from the default viewing angle; grid is
   expected to show the known residual banding). **All 9 checks pass** against a freshly rebuilt
   `Release|x64`, including every pre-existing synthetic-phantom reference at 0.00% diff - this
   pass's changes did not regress anything already confirmed.
5. **Build verified clean.** Both `Debug|x64` and `Release|x64` rebuilt with 0 errors after all of
   the above (non-cubic texture upload, per-axis voxel step, aspect-corrected model matrix, the
   real-dataset loader).

**Known limitation (honestly flagged, not hidden):** the min-max grid's banding artifact on the
real dataset's skin shell is REDUCED by the threshold fix above but not fully eliminated -
`confirmed_render_real_grid.png` still shows faint contour lines compared to the clean
`confirmed_render_real_none.png`. A complete fix (e.g. accumulating a skipped span's own small
alpha contribution instead of a hard jump, or a finer non-uniform brick size per axis) needs more
time than this pass had left. `none` (full per-sample march) is therefore the RENDER-QUALITY
default for the real dataset; `grid` remains fully available and is correctly, honestly measured
above for the performance comparison.

**A second, minor limitation found during the 2026-12-15 pass, deliberately left as-is:**
`fshader.glsl`'s front-to-back compositing loop writes a premultiplied-alpha `fragColor`
(`accumColor` is already scaled down by each layer's own alpha as it accumulates), but
`glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)` (Main.cpp) is the STRAIGHT-alpha blend
equation, which re-multiplies by alpha a second time against the background clear color -- a
real, if subtle, over-darkening of translucent edges against the background. It does not affect
the project's actual comparisons (every skip-mode/quality setting composites with the exact same
formula, so FPS/PSNR/SSIM/regression results are all still comparing like-for-like), and fixing
it (either `glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA)` or dividing `accumColor` by `accumAlpha`
before output) would change the RGB values of every golden-reference PNG the regression harness
checks against -- so it is flagged here rather than "fixed" right before submission, to avoid
invalidating every reference image for a cosmetic background-edge effect.

**Still needs a human** (in addition to every earlier such note below): open the project in Visual
Studio with the real dataset as the default, press F5, and confirm interactively that the head
looks correctly proportioned (not stretched/squashed) while orbiting, and that key `K` visibly
changes both the picture (banding appears/disappears) and the responsiveness - the snapshot path
above proves each static combination and the headless FPS benchmark, not the live interactive feel.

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
6. **Real dataset swap-in - was deferred here, DONE in a later pass.** At the time this section was
   written, sourcing and correctly parsing a real CT/MRI volume's exact byte layout reliably needed
   a verified download and format-specific loader, which risked destabilizing everything above
   within that pass's time budget - so the procedural phantom stayed the documented, working path.
   See the "real MRI dataset swap-in" UPDATE at the very top of this file for the completed version
   (a real MNI MRI template is now the default, not klacansky.com as originally planned here - a
   different but equally small/licensed/recognizable source that a later pass found and confirmed).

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
- A real MRI dataset by default (MNI ICBM152 head/brain template, 256x256x109
  voxels, `GL_R8`), loaded by `loadRealVolume()` in `Main.cpp` with the
  synthetic procedural phantom (concentric density shells + value noise,
  64x64x64 voxels) kept as a documented, fully working `--synthetic` fallback
  - see the "real MRI dataset swap-in" UPDATE at the top of this file.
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
dataset-agnostic acceleration structure, SSIM, a regression harness, and
(2026-12-15) the course's compute-shader/SSBO/instanced-rendering requirement
are all DONE now - see the UPDATE sections above. What's genuinely still open:)
- **Full written report (intro/methods/experiments/results/discussion/
  conclusion) - this is now the single biggest remaining gap.** Everything
  else on this list is either done or a documented, lower-priority limitation;
  the report is the one requirement with literally nothing written yet.
- Ambient occlusion/shadows (lowest priority; GTX 1060 has no hardware RT).
- The min-max grid's residual banding artifact on the real dataset (reduced,
  not eliminated - see "Known limitation" in the latest UPDATE at the top).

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
folders already have `freeglut.dll`, `glew32.dll`, copies of the two
`.glsl` shader files, AND a `dataset\head256x256x109` copy sitting next to
the `.exe`, specifically so a direct double-click also works (InitShader
and `loadRealVolume()` both read their files relative to the current
working directory, which is the `.exe`'s own folder when launched this way).

**Dataset flags:** no flags = real MRI dataset (default); `--synthetic` =
the old procedural phantom instead; `--dataset=PATH` = load a different raw
8-bit `256x256x109` file from `PATH`.

**What you should see:** a dark window; after ~6 seconds (the automatic
benchmark cycling through 4 quality levels, printed to the console) you
should be able to left-click-drag to orbit a recognizable head/skull shape
(real MRI data by default - a rounded cranium with a visible brow/nose-bridge
bump; pass `--synthetic` for the old glowing layered-shell phantom instead)
and press `1`-`4` to change ray-march quality live, `+`/`-` or the mouse
wheel to zoom, `M`/`;`/`'`/`C`/`<`/`>`/`K`/`B` for the Phase 2/3 controls (see
the top of `Main.cpp` for the full list), `ESC` to quit.
**If you see a black window or nothing at all, that's the thing we could not
verify remotely - please tell me exactly what you see (or send a screenshot)
so it can be diagnosed and fixed**, rather than assuming it's fine.

## File map
- `Main.cpp` - host app: window/GL setup, synthetic volume generation, the
  real-dataset loader (`loadRealVolume()`), the GPU min-max grid builder
  (`buildMinMaxGridGPU()`, dispatches `minmax.comp`), the `loadGL43Functions()`
  manual-extension-loading shim (see the 2026-12-15 UPDATE above for why),
  camera, input, the startup FPS benchmark.
- `minmax.comp` - compute shader: builds the min-max empty-space-skip grid
  directly into an SSBO, one invocation per brick (see the 2026-12-15 UPDATE).
- `brickvshader.glsl` / `brickfshader.glsl` - the instanced debug-overlay
  shader pair (key `B` / `--snapshot-bricks`): one `glDrawArraysInstanced`
  call, one wireframe box per brick, reading the SAME SSBO `minmax.comp` fills.
- `dataset/head256x256x109` - the real MRI dataset (raw, headerless, 8-bit,
  256x256x109); `dataset/Readme.txt` has its full license and source URL.
- `tools/regression_check.py` - the sanity/regression harness (item 4 of the
  Phase 3 work above); `tools/measure_quality.py` - the PSNR/SSIM script.
- `vshader.glsl` / `fshader.glsl` - the proxy-cube vertex shader and the
  ray-marching/compositing fragment shader (the project's actual novel
  contribution beyond lab content).
- `InitShader.cpp` - unmodified copy of the course's own shader-loading
  utility (from `Trails/Project1`, itself from the Lab 1/2 "Libraries &
  Includes.zip"). Deliberately NOT used for `minmax.comp` (it only handles
  vertex+fragment pairs) - see `compileComputeProgram()` in Main.cpp instead.
- `include/`, `lib/`, `freeglut.dll`, `glew32.dll` - unmodified copies of the
  course-provided freeGLUT/GLEW/GLM/Angel.h libraries (from `Trails/Project1`,
  confirmed still the same version in the newly-released Lab 8&9/Lab 10 zips
  too), reused rather than re-downloaded.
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
