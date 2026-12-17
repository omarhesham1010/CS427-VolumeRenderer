# -*- coding: utf-8 -*-
"""CS427 Phase 1 - Papers Evaluation report (python-docx)."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r'D:\College\CS427\Project\Phase1_Papers_Evaluation\CS427_Phase1_Papers_Evaluation_247469_246683_v2.docx'
NAVY, BLUE = RGBColor(0x0B, 0x1B, 0x3A), RGBColor(0x2F, 0x6B, 0xFF)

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


def para(text='', bold=False, italic=False, size=None, color=None, align=None, after=None):
    p = doc.add_paragraph()
    add_runs(p, text, bold, italic, size, color)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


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
        for ci, val in enumerate(row):
            c = t.cell(ri, ci)
            c.width = Cm(widths[ci])
            c.text = ''
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            is_head = header and ri == 0
            add_runs(p, val, bold=is_head or (first_col_bold and ci == 0), size=size, color=RGBColor(255, 255, 255) if is_head else None)
            if is_head:
                shade(c, '0B1B3A')
            elif first_col_bold and ci == 0:
                shade(c, 'EAF0FB')
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t



# ------------------------------------------------------------------ cover block
para('CS427 - 3D Visualization', bold=True, size=12, color=BLUE, after=0)
para('Phase 1: Papers Evaluation', bold=True, size=24, color=NAVY, after=2)
para('Project: GPU empty-space skipping for interactive volume ray casting in OpenGL', size=13, color=NAVY, after=8)
table([['Team member', 'Student ID'], ['Omar Hesham', '247469'], ['Lekaa Osama', '246683']], [9, 4], size=10.5)
para('Submitted by one member on behalf of the team, as the announcement asks.', italic=True, size=9.5, after=6)

# ------------------------------------------------------------------ 1
doc.add_heading('1. Our proposed project in short', 1)
para('Our project is a volume renderer written in C++ and OpenGL (ray marching in a shader, compute shaders and SSBOs for the helper data). '
     'It loads medical or scientific volumes (for example CT head scans), draws them with direct volume rendering (DVR), '
     'and lets the user edit the transfer function (TF, the curve that turns a voxel value into colour and opacity) while the image updates live.')
para('Most of the rendering time is spent on rays that cross empty or transparent space, so the project compares ways to skip it:')
bullet('**No skipping** (reference).')
bullet('**Min-max block grid** (macro cells): store the smallest and largest value of every small block and skip the block if the current TF makes it fully transparent.')
bullet('**Distance map** (stretch goal): store how far a ray can safely jump from every block. It is the fastest known idea, but it has to be rebuilt every time the TF changes.')
para('We will measure frames per second, the time needed to update the helper data after a TF edit, GPU memory, and image quality against a slow high-quality reference (PSNR and SSIM). '
     'The five papers below were chosen to cover exactly this: the classic GPU skipping method, the newest skipping method with TF updates, a 2025 hierarchical accelerator that also updates in real time, '
     'a medical visualization system that shows how TFs and acceleration are used in practice, and a paper on rendering noise and image-quality metrics.')

# ------------------------------------------------------------------ 2
doc.add_heading('2. Papers at a glance', 1)
table([
    ['#', 'Paper', 'Year / venue', 'What it does in one line'],
    ['P1', 'J. Krüger and R. Westermann. Acceleration Techniques for GPU-based Volume Rendering', '2003, IEEE Visualization (Vis 2003)', 'First GPU ray caster with early ray termination and empty-space skipping, using an 8x8x8 min-max grid.'],
    ['P2', 'M. Rauter, L. Zimmermann, M. Zeilinger. Accelerating Transfer Function Update for Distance Map based Volume Rendering', '2024, IEEE VIS 2024', 'Keeps the fastest known skipping method (distance maps) but rebuilds it up to 30x faster after a TF change.'],
    ['P3', 'C. Xu et al. Efficient Multi-Material Volume Rendering for Realistic Visualization with Complex Transfer Functions', '2025, MDPI Journal of Imaging 11(6):193', 'Realistic multi-material DVR with a hierarchical (octree) accelerator that updates in real time when the TF changes, compared with macro-cell and residency octree.'],
    ['P4', 'J. Zhang et al. SegR3D: A Multi-Target 3D Visualization System for Realistic Volume Rendering of Meningiomas', '2025, MDPI Journal of Imaging 11(7):216', 'Medical system: segmentation of brain tumours plus realistic volume rendering with an "importance" transfer function; macro cells with 3D-DDA for speed.'],
    ['P5', 'X. Xu et al. Real-Time Volume-Rendering Image Denoising Based on Spatiotemporal Weighted Kernel Prediction', '2025, MDPI Journal of Imaging 11(4):126', 'Lightweight neural denoiser for noisy volume path tracing; evaluated with PSNR, SSIM and temporal PSNR against a 4096-sample reference.'],
], [1.0, 6.4, 3.6, 6.0], size=9)
para('P1 is old on purpose: it is the baseline every later skipping method builds on, and P2 and P3 describe it directly. P2 to P5 are from 2024 and 2025. '
     'All five were opened and read in full text; the numbers quoted below come from the papers.', italic=True, size=9.5)

# ------------------------------------------------------------------ 3
doc.add_heading('3. Evaluation of each paper', 1)


def paper(title, rows):
    doc.add_heading(title, 2)
    table([[k, v] for k, v in rows], [3.6, 13.4], header=False, size=9.5, first_col_bold=True)


paper('P1. Krüger and Westermann (2003): acceleration techniques for GPU volume rendering', [
    ['Problem', 'Slice-based 3D-texture volume rendering wastes work: many fragments are computed that never reach the final image (hidden behind opaque parts, or in empty space).'],
    ['Technique', 'Volume ray casting on programmable graphics hardware (Pixel Shader 2.0). The ray is walked in several passes. The hardware early z-test is used to stop a ray once enough opacity has built up (early ray termination) and to jump over empty space. '
                  'Empty space is found with a coarse copy of the volume: blocks of 8x8x8 voxels, each storing its minimum and maximum value, plus a small lookup texture that says whether a (min, max) pair is visible under the current colour table.'],
    ['Setup and results', 'ATI Radeon 9700, four data sets (head, aneurysm, foot, engine). Frames per second for the head: slicing 7.1, plain ray casting 4.8, with early termination 14.4, with early termination and empty-space skipping 23.4. '
                          'The authors report gains up to a factor of 3, with the same image quality as without acceleration.'],
    ['Strengths', 'Simple and easy to explain. Shows the two ideas (early termination, skipping) that every later paper uses. The lookup-table trick makes it work with any TF. Clear table of timings per technique.'],
    ['Limitations', 'Built around 2003 hardware limits: it needs an extra shader pass only to set the z-value, so the speed-up is smaller than the authors expected. For semi-transparent data, where neither trick applies, the extra pass costs about 30%. '
                    'The lookup texture is updated on the CPU and uploaded whenever the colour table changes. The block grid is fixed to 8x8x8 and covers only one level of an octree.'],
    ['Relevance to us', '**High, it is our baseline.** Our "min-max block grid" mode is this idea on a modern GPU, where one shader can loop and no extra z-pass is needed. '
                        'We will reproduce its two accelerations (early termination, min-max skipping) and measure them against no skipping. We will not copy its numbers, because they come from a 2003 card.'],
])

paper('P2. Rauter et al. (2024): faster transfer-function updates for distance-map skipping', [
    ['Problem', 'Distance maps give the fastest empty-space skipping (each block stores how far the ray may jump), but the map depends on the TF, so it has to be recomputed whenever the user edits the TF. That update becomes the bottleneck for interactive TF editing and VR.'],
    ['Technique', 'Split the intensity range into n partitions. For each partition, precompute an occupancy map and a distance map once (when the volume is loaded). After a TF change, find the partitions that the TF makes visible and take the element-wise minimum of their distance maps. '
                  'The result is never larger than the exact distance map, so it can never skip too much, but it can skip less, which may cost some rendering speed. Implemented with OpenGL, GLSL compute shaders and C++, blocks of 4x4x4 voxels, 8-bit maps.'],
    ['Setup and results', 'RTX 4090, Core i7-13700KF, 2160x2160 viewport, three public volumes (manix 512x512x460, stag beetle 832x832x494, kingsnake 1024x1024x795) and six TFs. '
                          'Update time after a TF change is up to 30x faster with 16 partitions and up to 10x faster with 256 partitions than recomputing the distance map; for example, on kingsnake it falls from about 9.6 ms to 0.8 ms (TF1, 16 partitions). '
                          'Frame times stay similar to the original distance-map method. Price: one-time set-up of 58 ms to 3.7 s (more partitions means more time) and extra GPU memory of n times volume size divided by 4^3 bytes.'],
    ['Strengths', 'Targets exactly the weak point of the fastest method. Honest discussion of edge cases (a TF that makes everything visible is slower than the original; a bad partition layout can hurt rendering speed). Uses our own stack (OpenGL and compute shaders), so the method is directly implementable. Public data sets.'],
    ['Limitations', 'Only 5 pages and one top-end GPU, so the numbers will not transfer directly to older cards. The update is still slower than a TF-independent structure (Faludi et al., 2021), which the paper itself says. Extra memory limits the volume size that fits on the GPU. No image-quality study, since the image is meant to be identical.'],
    ['Relevance to us', '**Highest.** It is the main paper behind our project question: how much does each skipping structure cost when the TF changes? We implement the min-max grid first and the plain distance map second. The partitioned update is a stretch goal. '
                        'Its benchmark design (several TFs, frame time, update time, partition count) is the model for our experiments. Because we use a GTX 1060 with 6 GB, we expect lower absolute numbers and a tighter memory limit, so we will report our own measurements.'],
])

paper('P3. Xu et al. (2025): multi-material realistic DVR with a real-time-updatable accelerator', [
    ['Problem', 'Realistic DVR methods rely on outdated light-transport theory, the many transfer-function techniques are hard to combine in one system, and existing acceleration structures are either inefficient or cannot be updated in real time when the TF changes (the older octree-plus-macro-cell design handles only 1D TFs).'],
    ['Technique', 'Three parts: (1) a multi-material radiative transfer model for volumetric path tracing; (2) a unified TF manager with five TF forms and proxy volumes, kept separate from the renderer; (3) a hierarchical volume grid accelerator. '
                  'The accelerator is an octree stored as a list; each node keeps the maximum extinction (opacity) coefficient. Rays traverse it up and down depending on that value, and skip nodes without visible voxels. '
                  'On a TF change it is updated bottom-up (leaf nodes in parallel on the GPU with CUDA, upper levels partly on the CPU). Leaf level 6 and thresholds of 0.2 and 0.6 are reported as near-optimal.'],
    ['Setup and results', 'CUDA renderer, Intel i7-12700KF, RTX 4070 Ti with 12 GB. A level-7 octree for 512^3 data updates in about 15 ms. Table 5 compares four accelerators on two volumes (spathorhynchus 1024x1024x750, stag beetle 832x832x494), in ms. '
                          'Update: macro cell 7.4 and 7.2, residency octree 135.5 and 122.6, theirs (level 6) 11.1 and 10.3. Global-illumination time at 10 samples per pixel: no accelerator 121.7 and 105.6, macro cell 84.5 and 78.7, residency octree 64.8 and 58.2, theirs (level 6) 60.6 and 59.3. '
                          'A user study with 8 clinical experts (one-way ANOVA) rated its images the most realistic; two surgical-planning cases (fracture and coronary stenosis).'],
    ['Strengths', 'The only paper here that measures update time and traversal time side by side for several accelerators, including the simple macro-cell grid we plan to build. Table 5 reads clearly: the macro-cell grid updates fastest, the residency octree traverses best but updates about 10 times slower, and the hierarchy proposed in the paper sits between them on both counts. '
                  'Clean separation between TF manager and accelerator. Open access, data sets are public.'],
    ['Limitations', 'Static volumes only (the authors say moving data such as a beating heart needs new loading and updating methods). Written in CUDA, so tied to NVIDIA hardware and not OpenGL. Path tracing, not plain ray marching. Small user study (8 experts). Good results depend on careful material and light set-up, which the authors call a matter of experience. '
                    'They leave out SparseLeap because it suits ray marching less than path tracing.'],
    ['Relevance to us', '**High.** It confirms our central measurement (update cost versus traversal cost) on a 2025 system and gives a second reference point: a flat grid is cheap to update, a hierarchy is cheaper to traverse. We will treat the macro-cell mode as our baseline and try the idea of a second, coarser level only if time allows. '
                        'We will not use path tracing or CUDA.'],
])

paper('P4. Zhang et al. (2025): SegR3D, segmentation plus realistic volume rendering of meningiomas', [
    ['Problem', 'In ordinary medical DVR, tumour and healthy tissue have overlapping intensity ranges, so a normal 1D TF cannot separate them and doctors cannot easily see lesion position and shape.'],
    ['Technique', 'A semi-supervised 3D segmentation network (UCPPA, a V-Net with pyramid consistency and probability-aware random cropping) creates lesion masks. The image and the mask are both fed to the renderer, and an "importance transfer function" (the second TF dimension) scales opacity, smoothness and albedo of unimportant regions. '
                  'Rendering is Monte Carlo volume path tracing; speed comes from macro cells with 3D-DDA traversal.'],
    ['Setup and results', 'BraTS 2023 meningioma data (1000 MRI cases split 666 / 134 / 200 for training / validation / testing). With 40% labelled data the meningioma Dice score is 79.5% against 80.0% for the fully supervised network; with 20% it is 72.9%. '
                          'C++ and CUDA renderer on an RTX 4070 Ti. A survey with 15 physicians (8 radiologists, 7 surgeons) compared it with mesh, realistic rendering and ray casting: mean ratings 4.40 to 4.53 out of 5.'],
    ['Strengths', 'A full, believable use case for DVR: medical data, public data set, two TF dimensions, comparison against three other visualisation styles, and a study with 15 doctors. Clear description of how a second TF dimension changes the image.'],
    ['Limitations', 'Trained and tested on one data set only. It cannot show the relation between tumours, blood vessels and nerves, which surgeons need. Interaction quality in real time is listed as future work. Most of the paper is about segmentation, and the acceleration is a standard macro-cell grid, and we found no timing study for it.'],
    ['Relevance to us', '**Medium.** It is a realistic example of what users want from a TF editor (emphasise one structure, suppress the rest), and it uses the same macro-cell baseline we plan. '
                        'Segmentation and path tracing are out of scope, but its survey-style evaluation is a useful template if we add a small usability check.'],
])

paper('P5. Xu et al. (2025): real-time denoising for volume path tracing', [
    ['Problem', 'Volume path tracing needs many samples per pixel; real-time use allows only 1 to 4, so the image is noisy. Lightweight denoisers have trouble with temporal stability and give blurry results.'],
    ['Technique', 'A dual-input convolutional network predicts filter kernels. Radiance and geometry features (G-buffer) are encoded separately; history frames are brought in by reprojection; the learned kernels filter both the current and the previous frame (spatiotemporal fusion). '
                  'Compared with four methods (FDAE, WRLS, SVGF, WSKP).'],
    ['Setup and results', 'Own data set: 8 volumes, 65 sequences of 320 frames, 1024x1024, inputs at 1, 2 and 4 samples per pixel and a 4096-sample reference. Metrics: PSNR, SSIM and temporal PSNR. Ablations: the dual encoder with spatiotemporal fusion gains 4.5 dB PSNR and 0.11 SSIM over a single-encoder spatial model; '
                          'temporal fusion adds 2.14 dB PSNR and 0.02 SSIM. With 2 or more samples per pixel the SSIM stays above 0.90 on several data sets. Training took about 8 hours.'],
    ['Strengths', 'Rigorous evaluation design: a high-sample reference image, three metrics (single-frame and temporal), ablations, four competing methods, tests at different noise levels. States clearly that real-time use means more than 30 fps.'],
    ['Limitations', 'The lightweight network misses fine medical detail (the authors name coronary arteries). Needs training (about 8 hours) and is specific to path-traced volume images. It does nothing about traversal speed.'],
    ['Relevance to us', '**Low to medium.** We do not path-trace, so we will not denoise. We borrow its evaluation method: compare against a high-quality reference render and report PSNR and SSIM (and, if we animate the camera, a temporal measure), and treat 30 fps as the real-time target.'],
])

# ------------------------------------------------------------------ 4
doc.add_heading('4. Comparison of the five papers', 1)
table([
    ['', 'P1 Krüger 2003', 'P2 Rauter 2024', 'P3 Xu 2025 (multi-material)', 'P4 Zhang 2025 (SegR3D)', 'P5 Xu 2025 (denoising)'],
    ['Main goal', 'Faster ray casting', 'Faster TF update for the fastest skipping', 'Realistic DVR with a TF-updatable accelerator', 'Medical visualisation of tumours', 'Remove noise in real-time path tracing'],
    ['Core technique', 'Early termination, min-max 8^3 block skipping', 'Partitioned distance maps (min of partitions)', 'Octree accelerator, max extinction per node, bottom-up update', 'Segmentation plus importance TF; macro cells and 3D-DDA', 'Dual-input CNN kernel prediction with temporal fusion'],
    ['Needs training?', 'No', 'No (pre-compute only)', 'No', 'Yes (segmentation)', 'Yes (about 8 h)'],
    ['Handles TF change?', 'Yes (CPU table update)', 'Yes (main point)', 'Yes, about 15 ms for a level-7 octree (512^3)', 'Importance TF, not studied for speed', 'Not applicable'],
    ['Hardware', 'ATI Radeon 9700', 'RTX 4090', 'RTX 4070 Ti, CUDA', 'RTX 4070 Ti, CUDA', 'Consumer GPU, PyTorch and CUDA'],
    ['Metrics', 'FPS', 'Update ms, frame ms', 'Update ms, locate ms, GI ms; user study (8)', 'Dice, HD95; survey (15)', 'PSNR, SSIM, tPSNR'],
    ['OpenGL compute shaders?', 'Idea only (DirectX 9)', 'Yes (same stack)', 'No (CUDA)', 'No (CUDA)', 'No'],
    ['Fits GTX 1060 6 GB? (our estimate)', 'Yes', 'Yes, small volumes', 'Idea yes, path tracer no', 'No', 'No'],
    ['Relevance', 'High (baseline)', 'Highest', 'High', 'Medium', 'Low to medium'],
], [2.6, 2.7, 2.9, 3.1, 2.9, 2.8], size=8.5, first_col_bold=True)

doc.add_heading('What the comparison tells us', 2)
bullet('**The TF-change cost is the hidden trade-off.** P1 pays a small CPU table update, P2 pays a GPU update that it makes much cheaper, and P3 shows the same trade-off in numbers: a flat macro-cell grid updates in about 7 ms but traverses slower, the hierarchy of P3 updates in about 11 ms and traverses almost as fast as the residency octree, which is the best traverser but needs more than 120 ms to update.')
bullet('**Nobody measures it on modest hardware.** All newer papers use an RTX 4070 Ti or 4090. We should copy their experiment design, not their absolute numbers.')
bullet('**Evaluation habits to copy.** Several TFs and several volumes (P2, P3), a high-quality reference image with PSNR and SSIM (P5), a short expert survey (P3, P4), and an honest list of edge cases where the method loses (P2).')
bullet('**Realism and speed are separate goals.** P3, P4 and P5 chase image realism with path tracing in CUDA; P1 and P2 chase speed with plain ray casting. Our project stays on the second path and keeps the first as future work.')

# ------------------------------------------------------------------ 5
doc.add_heading('5. How this shapes our project', 1)
table([
    ['Decision', 'Based on', 'What we will do'],
    ['Main track is direct ray casting in OpenGL', 'P1, P2 against P3 to P5', 'Ray marching in a shader, compute shaders for the helper data, exact data fidelity, no path tracing.'],
    ['Three skipping modes: none, min-max grid, distance map', 'P1, P2, P3', 'Min-max grid is the safe baseline. Distance map is the second mode. The partitioned update of P2 and a coarser second grid level (idea from P3) are stretch goals.'],
    ['Measure the cost of editing the TF', 'P2, P3', 'Report update time after a TF change next to frame time, for several TFs, including an "everything visible" edge case.'],
    ['Test on several TFs and volumes', 'P2, P3', 'Public volumes (for example CThead from the Stanford archive and others from open data sets), at least 4 to 6 TFs.'],
    ['Quality check next to speed', 'P5', 'PSNR and SSIM against a high-quality reference render (very small step size, no skipping); explain any difference caused by skipping.'],
    ['Respect our hardware', 'P2, P3', 'Keep volumes within about 512^3 16-bit (roughly 256 MB) and report GPU memory used by each structure.'],
    ['Small usability check (optional)', 'P3, P4', 'A short rating by a few classmates of the TF editor, if time allows; not a main result.'],
], [5.2, 2.8, 9.0], size=9.5, first_col_bold=True)

doc.add_heading('Planned contribution', 2)
para('A controlled comparison, on one renderer and one GPU, of three empty-space skipping structures. It reports frame rate, update cost after a TF change, memory and image quality, so a reader can see when each structure is worth its cost. '
     'We do not claim results yet: this phase only evaluates the papers, and all measurements will be our own.')

# ------------------------------------------------------------------ refs
doc.add_heading('List of articles read', 1)
refs = [
    'J. Krüger and R. Westermann. Acceleration techniques for GPU-based volume rendering. In IEEE Visualization 2003 (Vis 2003), pp. 287-292, 2003. doi:10.1109/VISUAL.2003.1250384.',
    'M. Rauter, L. Zimmermann and M. Zeilinger. Accelerating transfer function update for distance map based volume rendering. In 2024 IEEE Visualization and Visual Analytics (VIS), 2024. doi:10.1109/VIS55277.2024.00042.',
    'C. Xu, X. Xu, J. Zhang, Y. Cao et al. Efficient multi-material volume rendering for realistic visualization with complex transfer functions. Journal of Imaging, 11(6):193, 2025 (MDPI). doi:10.3390/jimaging11060193.',
    'J. Zhang, C. Xu, X. Xu, Y. Zhao et al. SegR3D: a multi-target 3D visualization system for realistic volume rendering of meningiomas. Journal of Imaging, 11(7):216, 2025 (MDPI). doi:10.3390/jimaging11070216.',
    'X. Xu, C. Xu, L. Zhao et al. Real-time volume-rendering image denoising based on spatiotemporal weighted kernel prediction. Journal of Imaging, 11(4):126, 2025 (MDPI). doi:10.3390/jimaging11040126.',
    'Cited inside P2 and P3 and not read by us: L. Deakin and M. Knackstedt, Accelerated volume rendering with Chebyshev distance maps, SIGGRAPH Asia 2019 Technical Briefs; B. Faludi et al., Transfer-function-independent acceleration structure for volume rendering in virtual reality, High-Performance Graphics 2021. They are mentioned only as P2 and P3 describe them.',
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, (f'[{i}]  ' if i <= 5 else 'Note:  ') + r, size=10)

doc.save(OUT)
print('saved', OUT)
