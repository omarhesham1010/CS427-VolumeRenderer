# -*- coding: utf-8 -*-
"""CS427 Final Report - Direct Volume Rendering, Week 13 (python-docx).
Real numbers in this report are pulled directly from VolumeRenderer/README.md
and VolumeRenderer/fps_benchmark_results.csv / tools/measure_quality.py's
output and tools/regression_check.py's output -- nothing here is invented."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r'D:\College\CS427\Project\Final_Report\CS427_Final_Report_247469_246683.docx'
NAVY, BLUE, GREY = RGBColor(0x0B, 0x1B, 0x3A), RGBColor(0x2F, 0x6B, 0xFF), RGBColor(0x55, 0x55, 0x55)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin = sec.bottom_margin = Cm(1.9)

st = doc.styles['Normal']
st.font.name = 'Calibri'; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Calibri')
st.paragraph_format.space_after = Pt(4)
for name, size in (('Heading 1', 16), ('Heading 2', 13), ('Heading 3', 11.5)):
    h = doc.styles[name]
    h.font.name = 'Calibri'; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = NAVY
    h.element.rPr.rFonts.set(qn('w:eastAsia'), 'Calibri')
    h.paragraph_format.space_before = Pt(12 if name != 'Heading 3' else 8)
    h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hex_fill)
    tcPr.append(sh)


def add_runs(p, text, bold=False, italic=False, size=None, color=None):
    """**bold** markers inside text"""
    parts = text.split('**')
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = bold or (i % 2 == 1)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color


def para(text='', bold=False, italic=False, size=None, color=None, align=None, after=None):
    p = doc.add_paragraph()
    add_runs(p, text, bold, italic, size, color)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def bullet(text, level=0):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Cm(0.63 + level * 0.6)
    add_runs(p, text)
    return p


def table(rows, widths, header=True, size=9.5, first_col_bold=False):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for ri, row in enumerate(rows):
        trPr = t.rows[ri]._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); trPr.append(cs)
        for ci, val in enumerate(row):
            c = t.cell(ri, ci)
            c.width = Cm(widths[ci])
            c.text = ''
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            is_head = header and ri == 0
            add_runs(p, val, bold=is_head or (first_col_bold and ci == 0), size=size,
                     color=RGBColor(255, 255, 255) if is_head else None)
            if is_head:
                shade(c, '0B1B3A')
            elif first_col_bold and ci == 0:
                shade(c, 'EAF0FB')
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


# ================================================================== cover
para('CS427 - 3D Visualization  |  MSA University, Faculty of Computer Science  |  Fall 2026',
     bold=True, size=11, color=BLUE, after=0)
para('Final Project Report', bold=True, size=24, color=NAVY, after=2)
para('GPU Empty-Space Skipping for Interactive Direct Volume Rendering in OpenGL',
     size=13, color=NAVY, after=8)
table([['Team member', 'Student ID'], ['Omar Hesham', '247469'], ['Lekaa Osama', '246683']],
      [9, 4], size=10.5)
para('Code, README, test samples and this report correspond to the VolumeRenderer/ folder '
     'submitted alongside; see README.md there for exact build/run instructions and every '
     'verification log referenced below.', size=9.5, italic=True, color=GREY)

# ================================================================== 1 Introduction
doc.add_heading('1. Introduction', 1)
para('Direct volume rendering (DVR) draws a 3D scalar field - here, an MRI head scan - directly '
     'as a semi-transparent cloud, without first extracting a polygonal surface. The classic '
     'implementation technique, GPU ray marching, samples a 3D texture at many points along each '
     'view ray and composites colour and opacity front-to-back. The central practical problem is '
     'that most of a scene is visually empty (air, background), yet a naive ray marcher spends the '
     'same per-sample cost there as it does inside the actual anatomy. This project implements a '
     'full ray-marching DVR pipeline in C++ and OpenGL and uses it to run a controlled comparison '
     'of three ways to handle that empty space: marching every sample regardless (the baseline), '
     'an analytic bounding-volume shortcut, and a GPU-computed min-max brick grid - answering, '
     'with real measurements on real medical data, which technique is actually worth its cost and '
     'on which kind of dataset.')
para('The topic was chosen from the course\u2019s own project list (Volume Rendering, medical/'
     'scientific visualization) specifically because it exercises the semester\u2019s required '
     'OpenGL skills directly: 3D textures, a hand-written ray-marching fragment shader, a real '
     'perspective orbit camera built on the Week 5-9 projection/camera material, and - as of the '
     'final pass described in Section 3.5 - compute shaders, a shader storage buffer object '
     '(SSBO), and instanced rendering, all three used on the project\u2019s own acceleration '
     'structure rather than as a disconnected demo.')
para('Five recent (2024-2026), peer-reviewed papers on volume-rendering acceleration structures '
     'and their trade-offs were surveyed in Phase 1 (full evaluation, comparison table and per-'
     'paper strengths/limitations in `Phase1_Papers_Evaluation/'
     'CS427_Phase1_Papers_Evaluation_247469_246683_v3.pdf`); Section 2 summarizes the five and how '
     'they shaped this project\u2019s design choices.')

# ================================================================== 2 Related work
doc.add_heading('2. Related Work', 1)
para('All five papers were read in full and verified against the Crossref DOI registry (see '
     '`Phase1_Papers_Evaluation/Sources_Verification.md`). The full per-paper evaluation '
     '(problem, technique, setup, strengths, limitations, relevance) is in the Phase 1 document; '
     'this section gives the condensed comparison that drove this project\u2019s design.')
table([
    ['#', 'Paper (short)', 'Core idea', 'Relevance to this project'],
    ['P1', 'Rauter et al., IEEE VIS 2024', 'Partitioned distance maps: precompute per-partition '
     'occupancy once, recombine in ms after a TF change instead of rebuilding from scratch.',
     'Highest - the direct model for "skip structure vs. TF-update cost"; motivated keeping an '
     'honest none/sphere/grid comparison rather than one fixed "best" technique.'],
    ['P2', 'Faludi et al., IJCARS 2025', 'Compute-shader ray marching with early ray termination '
     'and a depth buffer to composite several volumes in VR at 90+ Hz.',
     'High - confirms compute-shader ray marching and early termination (already used here) as '
     'the right baseline technique; its fixed measurement protocol (camera path, frame budget) is '
     'the model for this project\u2019s own FPS-vs-steps experiment.'],
    ['P3', 'Xu et al., MDPI J. Imaging 2025', 'Hierarchical octree accelerator, GPU-updated '
     'bottom-up; Table 5 shows a flat macro-cell grid updates fastest but traverses worst, a '
     'hierarchy sits in between.',
     'High - directly predicts this project\u2019s own Section 5.2 finding that a flat min-max '
     'grid is not always a net win; justifies treating the grid as one candidate, not an assumed '
     'default.'],
    ['P4', 'Yuan et al., PLOS ONE 2024', 'Precomputed low-frequency ambient lighting for near-'
     'real-time cinematic rendering, tied to a fixed transfer function.',
     'Medium - lighting (Phong shading here) is a secondary feature, not the main question; '
     'confirms a realistic FPS range for a 512\u00b3-scale volume on a mid-range GPU.'],
    ['P5', 'Yang & Sadleir, WSCG 2026', 'CPU-GPU box-packing to fit only non-empty volume regions '
     'into limited GPU memory (tested down to a 4 GB discrete GPU).',
     'Medium-high - this project\u2019s GTX 1060 (6 GB) is itself a modest card; motivated keeping '
     'the real dataset small (6.8 MB raw) and reporting memory used by the skip structure (grid: '
     '1 KB on the synthetic phantom, ~448 KB on the real 256x256x109 dataset).'],
], [0.8, 3.6, 7.2, 7.4], size=9)
para('**What carried through into the implementation:** (1) ray marching in a fragment/compute '
     'shader with early ray termination, not path tracing or CPU rendering; (2) measuring more '
     'than one empty-space-skip technique side by side instead of assuming the most sophisticated '
     'one always wins - which this project\u2019s own Section 5.2 results bear out; (3) reporting '
     'image quality (PSNR/SSIM) next to speed, not speed alone; (4) keeping the test volume small '
     'enough for a 6 GB consumer GPU.')

# ================================================================== 3 Methods
doc.add_heading('3. Methods', 1)

doc.add_heading('3.1 Pipeline overview', 2)
para('The host application (`Main.cpp`) opens a window with freeGLUT, loads one scalar volume '
     'into a `GL_R8` 3D texture, and draws a single proxy unit cube `[-1,1]^3`. Every rasterized '
     'cube fragment is the ray\u2019s analytic entry point into the volume (`rayBoxIntersect()` in '
     '`fshader.glsl`); the shader then marches forward in `uSteps` fixed steps, sampling density, '
     'applying a 5-stop transfer function (density \u2192 RGBA), and compositing front-to-back '
     'with early termination once accumulated alpha saturates. An orbit camera (mouse-drag + '
     'wheel, built on `glm::lookAt`/`glm::perspective`, the course\u2019s own Week 5-9 projection '
     'material) lets the volume be viewed from any angle.')

doc.add_heading('3.2 Datasets', 2)
para('**Real dataset (default):** the MNI ICBM152 2009c T1-weighted MRI head/brain template, '
     '256x256x109 voxels, 8-bit, headerless raw (`dataset/head256x256x109`, 6.8 MB; sourced from '
     'three.js\u2019s own bundled teaching volume, re-licensed from McGill/MNI - full license and '
     'source URL in `dataset/Readme.txt`). The byte layout (X fastest, Y, Z slowest) was confirmed '
     'by evidence, not assumed: per-slice above-background voxel counts rise from ~0 at slice 0 to '
     'a peak around slice 44-70 and fall back after slice 100+, exactly the brightness profile of '
     'a head scanned through its widest cross-section. Its real intensities only span [0,159] of '
     'the 8-bit range, so `loadRealVolume()` linearly rescales the measured [min,max] to [0,255], '
     'preserving every voxel\u2019s relative ordering exactly.')
para('**Synthetic phantom (fallback, `--synthetic`):** three concentric Gaussian density shells '
     '(skin/skull/core stand-ins) plus value noise, 64\u00b3 voxels, generated procedurally - kept '
     'as a fully working, documented fallback and used for several of the earlier controlled '
     'experiments below.')

doc.add_heading('3.3 Rendering features (Phase 2)', 2)
bullet('**Phong/Blinn-Phong shading:** the density gradient is estimated via six central-'
       'difference texture taps and used as a surface normal for ambient+diffuse+specular '
       'lighting from a fixed camera-relative light.')
bullet('**Live transfer-function control:** `[`/`]` shift every TF breakpoint at runtime '
       '(`uTFShift`), a keyboard-driven TF-editor MVP given the course\u2019s no-GUI-toolkit '
       'constraint.')
bullet('**Iso-surface mode:** toggled with `M`; marches for the first density crossing of '
       '`uIsoValue`, linearly refines the crossing point, and shades that single point opaquely '
       'instead of compositing - a genuinely different rendering algorithm from DVR, not a '
       'recoloured copy (see Section 4.3).')
bullet('**Clipping plane:** one arbitrary half-space (`C` to toggle, `<`/`>` to slide) narrows '
       '`[tNear, tFar]` before marching, in both render modes, to let a demo cut into the volume '
       'and expose internal structure.')

doc.add_heading('3.4 Empty-space-skip techniques compared (Phase 3)', 2)
para('Key `K` cycles between three techniques, all measured against each other in Section 5:')
table([
    ['Mode', 'Technique', 'Correctness', 'Cost'],
    ['none', 'No skip at all; the full cube-to-cube span is marched.', 'Always correct.',
     'Baseline cost: `uSteps` samples on every ray regardless of content.'],
    ['sphere', 'Analytic ray/sphere intersection narrows `[tNear,tFar]` to the sphere-to-sphere '
     'span, since the synthetic phantom is radially zero outside r>1.', '**Dataset-specific** - '
     'geometrically WRONG once the volume is not a sphere (confirmed on the real head scan, kept '
     'selectable specifically to demonstrate that failure).', 'Nearly free: two dot products per '
     'pixel, before the march even starts.'],
    ['grid (min-max)', 'The volume is split into bricks (4 voxels/axis); each brick\u2019s (min, '
     'max) density is precomputed and the per-sample march jumps a whole brick at once if the '
     'brick\u2019s max maps to negligible transfer-function alpha.', '**Dataset-agnostic** - '
     'built from whatever volume is actually loaded, so it stays correct across datasets (unlike '
     'the sphere bound).', 'One extra buffer read + transfer-function evaluation per surviving '
     'step, to check brick emptiness.'],
], [2.6, 7.0, 4.8, 4.8], size=9)

doc.add_heading('3.5 Compute shader + SSBO + instanced rendering (final pass)', 2)
para('The course explicitly requires demonstrated use of compute shaders, SSBOs and instanced '
     'rendering (`Course_Notes/Course_Summary.md`). The min-max grid above is this project\u2019s '
     'natural place for all three, applied to a structure the project already needed rather than '
     'bolted on as a separate, disconnected demo:')
bullet('**Compute shader + SSBO:** `minmax.comp` (GLSL 430, `local_size 4x4x4`) replaces the '
       'former CPU triple-nested-loop grid builder. One invocation per brick reads its own small '
       'voxel block from the existing volume texture via `texelFetch` and writes a packed '
       '`(max<<8 | min)` `uint` directly into `gSkipSSBO`, a `layout(std430, binding=0) buffer` '
       'read by both the ray-marching fragment shader (`brickEmpty()`) and the instanced overlay '
       'below - one GPU-resident buffer, no CPU round-trip, no texture-filtering semantics '
       'involved.')
bullet('**Instanced rendering:** a debug overlay (key `B`, or `--snapshot-bricks` for non-'
       'interactive proof) draws one wireframe box per brick with a single '
       '`glDrawArraysInstanced(GL_LINES, 0, 24, totalBricks)` call; each of the 114,688 instances '
       '(on the real dataset\u2019s 64x64x28 grid) reads its own brick\u2019s occupancy straight '
       'out of the SAME SSBO via `gl_InstanceID`, needing no per-instance vertex buffer at all.')
bullet('**A real driver gap found and worked around:** the course-provided GLEW build (confirmed '
       'identical in the newly released Lab 8&9/Lab 10 zips) predates OpenGL 4.3 and exposes no '
       'compute-shader or SSBO symbols at all. Rather than replace that course-provided library, '
       'the two missing GL 4.3 entry points (`glDispatchCompute`, `glMemoryBarrier`) are loaded '
       'manually via `wglGetProcAddress` - the same mechanism GLEW itself uses internally.')
para('This conversion is verified bit-for-bit equivalent to the old CPU path it replaced; see '
     'Section 5.4.')

doc.add_heading('3.6 Verification method', 2)
para('No live display is available in the agent session that produced most of this project\u2019s '
     'passes, so a `--snapshot` CLI flag renders exactly one frame, reads it back with '
     '`glReadPixels`, and exits - this still exercises the real GL context, real shader '
     'compilation, and the real per-fragment ray march (`InitShader` calls `exit(EXIT_FAILURE)` '
     'immediately on a shader compile error, so a working snapshot is strong evidence the shader '
     'pipeline is genuinely running). `tools/regression_check.py` pixel-diffs every known '
     '`--snapshot` combination against a checked-in golden reference (`confirmed_render_*.png`); '
     '`tools/measure_quality.py` computes PSNR/SSIM between two snapshots of the same frame at '
     'different step counts. Interactive-only behaviour (live mouse orbit, live key callbacks) is '
     'explicitly flagged throughout README.md as still needing a human at a real display.')

doc.add_page_break()
# ================================================================== 4 Experiments
doc.add_heading('4. Experiments', 1)
para('Four experiments were run, each repeated on both the synthetic phantom and the real MRI '
     'dataset where applicable, using the exact same renderer build (no separate "demo" vs '
     '"measurement" code paths):')
bullet('**E1 - FPS vs. ray-march step count**, for every empty-space-skip mode (`none`/`sphere`/'
       '`grid`), via the automatic startup benchmark (4 quality presets, ~1.5 s each) logged to '
       '`fps_benchmark_results.csv`.')
bullet('**E2 - Image quality vs. step count**, via `tools/measure_quality.py`: MSE, PSNR and SSIM '
       'between a 32-step and a 256-step snapshot of the identical frame.')
bullet('**E3 - Correctness regression**, via `tools/regression_check.py`: every `--snapshot` '
       'combination (DVR/iso, clip/no-clip, all three skip modes) pixel-diffed against a checked-'
       'in golden reference.')
bullet('**E4 - Compute-shader/SSBO equivalence**: the min-max grid\u2019s GPU rewrite (Section '
       '3.5) re-run through E3\u2019s full regression suite and a direct none-vs-grid pixel diff, '
       'to confirm the GPU version reproduces the exact same image as the CPU version it '
       'replaced.')

# ================================================================== 5 Results
doc.add_heading('5. Results', 1)

doc.add_heading('5.1 FPS vs. step count (synthetic phantom, 64\u00b3 voxels, 8\u00b3 bricks)', 2)
table([
    ['Steps', 'none', 'sphere', 'min-max grid'],
    ['32', '101.7', '148.5', '98.3'],
    ['64', '95.7', '138.1', '79.4'],
    ['128', '64.5', '102.9', '50.8'],
    ['256', '38.4', '69.4', '31.4'],
], [3, 3.5, 3.5, 4], size=10)
para('On the synthetic phantom the min-max grid is **slower** than plain `none`, let alone the '
     'sphere bound: at only 8 bricks/axis the phantom\u2019s smoothly-varying shells leave very '
     'few bricks fully empty, so there is little to skip, while every surviving step still pays '
     'an extra buffer read to check. The sphere bound wins here only because this one dataset '
     'genuinely is radially zero outside r>1 - a dataset-specific shortcut, not a general result.')

doc.add_heading('5.2 FPS vs. step count (real dataset, 256x256x109 voxels, 64x64x28 bricks)', 2)
table([
    ['Steps', 'none', 'sphere (WRONG on this data)', 'min-max grid'],
    ['32', '98.4', '153.9', '113.0'],
    ['64', '86.4', '122.4', '104.5'],
    ['128', '60.9', '92.8', '73.3'],
    ['256', '37.1', '62.0', '46.9'],
], [3, 4.5, 3, 3.5], size=10)
para('On the real head scan the result **reverses**: the min-max grid is a genuine ~15-25% '
     'speedup over `none` at every quality level, because a real head scan has substantially more '
     'contiguous empty background than the phantom. The sphere bound is fastest of all but is '
     '**geometrically wrong** once the dataset is not a sphere - clipping away real anatomy near '
     'the box corners - and is kept selectable specifically to demonstrate that failure, not used '
     'as a default. Read together, Sections 5.1-5.2 are the project\u2019s central, reproducible '
     'finding: **no single empty-space-skip technique wins on every dataset**, directly echoing '
     'the P1/P3 trade-off identified in the literature survey (Section 2).')

doc.add_heading('5.3 Image quality (PSNR/SSIM, 32-step vs. 256-step render of the same frame)', 2)
table([
    ['Dataset', 'MSE', 'PSNR (dB)', 'SSIM'],
    ['Synthetic phantom', '509.45', '21.06', '0.8038'],
    ['Real MRI dataset', '177.55', '25.64', '0.8812'],
], [5.2, 3, 3.5, 3], size=10)
para('Both metrics agree: the real MRI dataset\u2019s low-quality (32-step) render is closer to '
     'its own high-quality reference than the synthetic phantom\u2019s is - plausible, since the '
     'real volume\u2019s density field is smoother (no added procedural value-noise term) and so '
     'less sensitive to ray-march step count.')

doc.add_heading('5.4 Correctness regression and compute-shader/SSBO equivalence', 2)
para('`tools/regression_check.py`\u2019s full suite (9 checks: 5 golden-reference pixel-diffs at '
     '0.00% tolerance-exceeding pixels, plus 4 non-blank smoke checks) **passes in full** against '
     'the current build, including after the Section 3.5 GPU rewrite - i.e. moving the min-max '
     'grid\u2019s construction from a CPU loop to a compute shader writing an SSBO reproduces '
     '**pixel-identical** output to the old CPU path on every golden reference. A direct '
     '`none`-vs-`grid` pixel diff on the real dataset lands at ~1.1% of pixels differing, the '
     'same small order of magnitude as the pre-rewrite CPU version\u2019s documented ~1.4% (not '
     'an exact match, due to unrelated per-pixel jitter/step-boundary noise, but confirming the '
     'SSBO values themselves are correct). The instanced brick overlay (`--snapshot-bricks`) was '
     'additionally confirmed by eye: occupied (amber) bricks cluster in a clean head-shaped '
     'silhouette on the real dataset, exactly matching a correct min-max classification.')

doc.add_heading('5.5 Build and runtime verification', 2)
para('Both `Debug|x64` and `Release|x64` configurations build with 0 errors via MSBuild. The '
     '`.exe` was actually launched (not merely compiled) and produced real startup-benchmark FPS '
     'numbers that scale inversely with step count almost exactly as expected for a per-pixel '
     'loop - indirect but strong evidence the shaders compiled and ran at runtime, the GL context '
     'and 3D texture (and, for the final pass, the compute dispatch and SSBO) came up correctly.')

doc.add_page_break()
# ================================================================== 6 Discussion
doc.add_heading('6. Discussion', 1)
para('**No technique is universally best.** Sections 5.1-5.2 show the min-max grid loses to '
     '`none` on the synthetic phantom but beats it by 15-25% on the real dataset - the opposite '
     'of what a single "always use the fanciest accelerator" rule of thumb would predict, and '
     'exactly the kind of dataset-dependent result the Phase 1 papers\u2019 comparison framing '
     '(Section 2) was chosen to surface. A reader who only saw one dataset\u2019s numbers would '
     'draw the wrong general conclusion.')
para('**A known, honestly disclosed limitation.** The min-max grid produces a faint contour-'
     'banding artifact on the real dataset\u2019s skin shell, caused by the skip decision being a '
     'hard per-brick jump rather than a continuous accumulation - tightening the skip threshold '
     '(from the DVR loop\u2019s own 0.01 visibility cutoff to a stricter 1e-4) substantially '
     'reduced but did not fully eliminate it. `none` (full per-sample marching) is therefore the '
     'render-quality default on the real dataset; `grid` remains fully available, correctly '
     'measured, for the performance comparison. A complete fix - accumulating a skipped span\u2019s '
     'own small alpha contribution instead of a hard jump, or a proper 3D-DDA/per-axis brick '
     'traversal instead of the current single conservative brick-size step - is scoped as future '
     'work, not attempted this pass.')
para('**Why compute shaders + SSBOs landed on the skip grid specifically.** The course requires '
     'demonstrated use of all three (compute shaders, SSBOs, instanced rendering); the skip grid '
     'was the one existing feature that is naturally GPU-parallel (one independent brick per '
     'invocation) and naturally SSBO-shaped (a flat, indexable buffer, not a filtered/sampled '
     'texture) - converting ITS construction, and instancing ITS own debug visualization, '
     'demonstrates the three required skills on code the project already needed, rather than as '
     'an unrelated add-on with no other purpose.')
para('**Hardware and software constraints.** The target GPU (GTX 1060, 6 GB) has no hardware ray '
     'tracing, which is why ambient occlusion/soft shadows were explicitly deprioritized rather '
     'than attempted with an expensive software fallback (see Section 2\u2019s note on keeping '
     'within a modest card\u2019s budget, informed by P5). The course\u2019s own bundled GLEW '
     'predates GL 4.3 entirely, which could easily have blocked the compute-shader requirement '
     'outright; it was worked around (Section 3.5) rather than accepted as a blocker, without '
     'modifying the course-provided library itself.')

# ================================================================== 7 Conclusion
doc.add_heading('7. Conclusion', 1)
para('This project implements a complete GPU ray-marching direct volume renderer in OpenGL - 3D '
     'texture upload, an orbit camera, a 5-stop transfer function with live editing, Phong '
     'shading, iso-surface mode, a clipping plane, and three empty-space-skip techniques compared '
     'head-to-head on both a procedural phantom and a real, licensed MRI dataset - and extends it, '
     'in the final pass, with a compute-shader-and-SSBO-built acceleration structure and an '
     'instanced debug-rendering overlay, directly closing the course\u2019s explicit "OpenGL '
     'mastery" requirement. Every number reported here (FPS, PSNR/SSIM, regression pass/fail '
     'percentages) is a real measurement from the project\u2019s own `--snapshot`/benchmark '
     'tooling, not an estimate, and every open limitation (the grid\u2019s residual banding, the '
     'still-unwritten ambient-occlusion extra) is stated plainly in README.md rather than hidden. '
     'The central result - that the better-engineered acceleration structure is not automatically '
     'the faster one, and that this depends measurably on the dataset - is exactly the kind of '
     'finding the project\u2019s literature-survey-driven comparison design (Section 2) set out to '
     'produce.')

# ================================================================== figures
doc.add_page_break()
doc.add_heading('Appendix A: Figures', 1)
para('Every image below is a real `--snapshot` render from the submitted build (not a mockup), '
     'saved under VolumeRenderer/ and checked in as the regression harness’s golden '
     'references where noted.', size=9.5, italic=True, color=GREY)


def figure(path, caption, width_cm=13.5):
    doc.add_picture(path, width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_runs(cap, caption, italic=True, size=9.5, color=GREY)
    cap.paragraph_format.space_after = Pt(10)


figure('figures/confirmed_render_real_none.png',
       'Figure 1. Real MRI dataset, default DVR render, no empty-space skip ("none") - the '
       'render-quality default (see Section 6). confirmed_render_real_none.png, a regression '
       'golden reference.')
figure('figures/confirmed_render_real_grid.png',
       'Figure 2. Same dataset and viewpoint with the GPU compute-shader/SSBO min-max grid skip '
       'enabled. Faster (Section 5.2) but shows the documented residual banding artifact on the '
       'skin shell (Section 6) - included here, not hidden.')
figure('figures/brick_overlay.png',
       'Figure 3. Instanced-rendering debug overlay (key B / --snapshot-bricks): one '
       'glDrawArraysInstanced call draws all 114,688 min-max-grid bricks, each reading its own '
       'occupancy from the same SSBO minmax.comp fills. Amber = occupied, cyan = empty - the '
       'amber region correctly traces the head’s silhouette.')
figure('figures/confirmed_render_iso.png',
       'Figure 4. Iso-surface render mode (key M) on the synthetic phantom: a single opaque '
       'Phong-shaded crossing surface, a genuinely different algorithm from the DVR composite '
       'above, not a recoloured copy (Section 3.3).')
figure('figures/confirmed_render_clip.png',
       'Figure 5. Clipping plane (key C, synthetic phantom): the volume cross-sectioned to '
       'expose its internal concentric shell structure, normally hidden under surface opacity.')

# ================================================================== refs
doc.add_heading('References', 1)
refs = [
    'M. Rauter, L. Zimmermann and M. Zeilinger. Accelerating transfer function update for '
    'distance map based volume rendering. In 2024 IEEE Visualization and Visual Analytics (VIS), '
    '2024. doi:10.1109/VIS55277.2024.00042.',
    'B. Faludi, M. Zelechowski, M. Licci, N. Zentai, A. Saemann, D. Studer, G. Rauter, R. '
    'Guzman, C. Hasler, G. Jost and P. C. Cattin. Multi-volume rendering using depth buffers for '
    'surgical planning in virtual reality. International Journal of Computer Assisted Radiology '
    'and Surgery, 20(11):2251-2258, 2025. doi:10.1007/s11548-025-03432-y.',
    'C. Xu, X. Xu, J. Zhang, Y. Cao and L. Zhao. Efficient multi-material volume rendering for '
    'realistic visualization with complex transfer functions. Journal of Imaging, 11(6):193, 2025 '
    '(MDPI). doi:10.3390/jimaging11060193.',
    'Y. Yuan, J. Yang, Q. Sun and Y. Huang. Precomputed low-frequency lighting in cinematic '
    'volume rendering. PLOS ONE, 19(10):e0312339, 2024. doi:10.1371/journal.pone.0312339.',
    'W.-M. Yang and R. Sadleir. A hybrid CPU-GPU approach for memory-efficient volume rendering '
    'of medical image data. WSCG 2026, Computer Science Research Notes, vol. 3601, 2026. '
    'doi:10.24132/CSRN.2026-D53.',
    'MNI ICBM152 2009c nonlinear symmetric T1-weighted template, 256x256x109 voxel raw volume '
    'as redistributed for teaching by the three.js project (mrdoob/three.js, '
    'examples/textures/3d/head256x256x109.zip); see dataset/Readme.txt for the full license.',
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, f'[{i}]  ' + r, size=10)

doc.save(OUT)
print('saved', OUT)
