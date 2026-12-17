# -*- coding: utf-8 -*-
"""CS427 Phase 1 - Papers Evaluation report (python-docx)."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r'D:\College\CS427\Project\Phase1_Papers_Evaluation\CS427_Phase1_Papers_Evaluation_247469_246683.docx'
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
para('Our project is a volume renderer written in C++ and OpenGL 4.6 (ray marching in a shader, compute shaders and SSBOs for the helper data). '
     'It loads medical or scientific volumes (for example CT head scans), draws them with direct volume rendering, '
     'and lets the user edit the transfer function (TF, the curve that turns a voxel value into colour and opacity) while the image updates live.')
para('Instead of only building a viewer, we compare ways to skip empty space along each ray, because that is where most of the time is saved:')
bullet('**No skipping** (reference).')
bullet('**Min-max block grid**: store the smallest and largest value of every small block and skip the block if the current TF makes it fully transparent.')
bullet('**Distance map** (stretch goal): store how far a ray can safely jump from every block. It is the fastest known idea, but it must be rebuilt every time the TF changes.')
para('We will measure frames per second, the time needed to update the helper data after a TF edit, and image quality against a slow high-quality reference (PSNR and SSIM). '
     'The five papers below were chosen to cover this exact question, plus one paper on each side of it: the newest neural methods (to see what we are deliberately not doing) and a recent TF-design method (to place our live TF editor).')

# ------------------------------------------------------------------ 2
doc.add_heading('2. Papers at a glance', 1)
table([
    ['#', 'Paper', 'Year / source', 'What it does in one line'],
    ['P1', 'Krüger and Westermann, Acceleration Techniques for GPU-based Volume Rendering', '2003, IEEE Visualization (Vis 2003)', 'First GPU ray caster with early ray termination and empty-space skipping, using an 8x8x8 min-max grid.'],
    ['P2', 'Rauter, Zimmermann, Zeilinger, Accelerating Transfer Function Update for Distance Map based Volume Rendering', '2024, IEEE VIS 2024 (arXiv:2407.21552)', 'Keeps the fastest known skipping method (distance maps) but rebuilds it up to 30x faster after a TF change.'],
    ['P3', 'Wang et al., IntuiTF: MLLM-Guided Transfer Function Optimization for Direct Volume Rendering', '2025, arXiv:2506.18407', 'Finds a good TF from a text or reference image, using an evolutionary search judged by a multimodal LLM.'],
    ['P4', 'Tang, Ai, Han, Wang, TexGS-VolVis: Expressive Scene Editing for Volume Visualization via Textured Gaussian Splatting', '2025, arXiv:2507.13586', 'Represents a volume scene with textured 2D Gaussians to restyle it (image or text) and render it in real time.'],
    ['P5', 'Tang and Wang, ECoNGS: Efficient Compressive Neural Gaussian Splats for Volume Visualization', '2026, arXiv:2607.18466', 'Compresses Gaussian-splat volume scenes with small neural networks, joint training and entropy coding.'],
], [1.0, 6.4, 3.6, 6.0], size=9)
para('P1 is old on purpose: it is the baseline that every later skipping method builds on, and P2 describes it directly. P2 to P5 are from 2024 to 2026.', italic=True, size=9.5)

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
                          'Authors report gains up to a factor of 3. Image quality is the same as without acceleration.'],
    ['Strengths', 'Simple, easy to implement and explain. Shows the two ideas (early termination, skipping) that every later paper uses. The lookup-table trick makes it work with any TF. Clear table of timings per technique.'],
    ['Limitations', 'Built around 2003 hardware limits: it needs an extra shader pass only to set the z-value, so the speed-up is smaller than the authors expected. For semi-transparent data, where neither trick applies, the extra pass costs about 30%. '
                    'The lookup texture is updated on the CPU and uploaded whenever the colour table changes. The block grid is fixed to 8x8x8 and skips only one level of the octree.'],
    ['Relevance to us', '**High, it is our baseline.** Our "min-max block grid" mode is this idea on a modern GPU, where a single compute or fragment shader can loop and no extra z-pass is needed. '
                        'We will reproduce its two accelerations (early termination, min-max skipping) and measure them against no skipping. We will not copy its numbers, because they come from a 2003 card.'],
])

paper('P2. Rauter et al. (2024): faster transfer-function updates for distance-map skipping', [
    ['Problem', 'Distance maps give the fastest empty-space skipping (each block stores how far the ray may jump), but the map depends on the TF, so it has to be recomputed whenever the user edits the TF. That update becomes the bottleneck for interactive TF editing and VR.'],
    ['Technique', 'Split the intensity range into n partitions. For each partition, precompute an occupancy map and a distance map once (when the volume is loaded). After a TF change, find the partitions that the TF makes visible and take the element-wise minimum of their distance maps. '
                  'The result is never larger than the exact distance map, so it can never skip too much, but it can skip less, which may cost some rendering speed. Implemented with OpenGL, GLSL compute shaders and C++, blocks of 4x4x4 voxels, 8-bit maps.'],
    ['Setup and results', 'RTX 4090, Core i7-13700KF, 2160x2160 viewport, three public volumes (manix 512x512x460, stag beetle 832x832x494, kingsnake 1024x1024x795) and six TFs. '
                          'Update time after a TF change is up to 30x faster with 16 partitions and up to 10x faster with 256 partitions than recomputing the distance map; for example, on kingsnake it falls from about 9.6 ms to 0.8 ms (TF1, 16 partitions). '
                          'Frame times stay similar to the original distance-map method. Price: one-time set-up of 58 ms to 3.7 s (more partitions means more time) and extra GPU memory of n times volume size divided by 4^3 bytes.'],
    ['Strengths', 'Targets exactly the weak point of the fastest method. Honest discussion of edge cases (a TF that makes everything visible is slower than the original; a bad partition layout can break rendering speed). Uses our own stack (OpenGL and compute shaders), so the method is directly implementable. Public data sets.'],
    ['Limitations', 'Only 5 pages and one GPU (a top-end card), so the numbers will not transfer directly to older cards. Update is still slower than a TF-independent structure (Faludi et al., 2021), which the paper itself says. Extra memory limits the volume size that fits on the GPU. No image-quality or user study, since the image is meant to be identical.'],
    ['Relevance to us', '**Highest.** It is the main paper behind our project question: how much does each skipping structure cost when the TF changes? We will implement the min-max grid first and the plain distance map second. The partitioned update is a stretch goal. '
                        'Its benchmark design (several TFs, frame time, update time, partition count) is the model for our experiments. Because we use a GTX 1060 with 6 GB, we expect lower absolute numbers and a tighter memory limit, so we will report our own measurements.'],
])

paper('P3. Wang et al. (2025): IntuiTF, transfer-function design with a multimodal LLM', [
    ['Problem', 'Designing a good TF by hand is unintuitive: there is a gap between what the user wants to see and the TF parameters. Earlier optimisation methods search a huge space and do not generalise across data sets.'],
    ['Technique', 'A "Trial, Insight, Replanning" loop. An evolution-driven explorer proposes and mutates TFs. A multimodal LLM acts as a human-aligned judge that ranks rendered images by quality and by agreement with the user\'s text description or reference image. An interactive design system is built on top.'],
    ['Setup and results', 'Case studies on head, chest, foot, teeth and others. The judge\'s agreement with human choices is 0.77 (GPT-4o) and 0.70 (Gemini 2.0 Flash) on the head data set, against 0.53 for an information-entropy baseline. Four expert interviews were positive. '
                          'One iteration takes about 90 seconds (population of 50) and about USD 0.23 in API cost; results stabilise after roughly 10 to 15 iterations.'],
    ['Strengths', 'Needs no training data for each volume. Works from a sentence or a picture, which suits non-experts. Results are checked by comparison with human judgement, experiments on each component, and expert interviews.'],
    ['Limitations', 'Depends on paid external API calls, so it is slow (roughly 15 to 20 minutes for 10 to 15 iterations at about 90 s each) and not interactive. Results depend on the judge model. Small expert study (four people). It optimises the look of a TF but does nothing to make rendering itself faster.'],
    ['Relevance to us', '**Medium (context, not implementation).** It shows where TF editing is going and why TF changes must be cheap: any tool that tries many TFs (like this one) makes TF-update time the limiting factor, which is the same cost we measure in P2. '
                        'We will not use an LLM. Our editor will be a manual piecewise-linear curve plus presets, and we will cite this paper as future direction.'],
])

paper('P4. Tang, Ai, Han, Wang (2025): TexGS-VolVis, textured Gaussian splatting for volume scenes', [
    ['Problem', 'Classic DVR gives little control over style. Earlier artistic methods need hand-written rules and one style each; a NeRF-based method (StyleRF-VolVis) exists but is slow.'],
    ['Technique', 'Represent a volume scene with 2D Gaussian primitives that also carry texture and shading attributes (Blinn-Phong relighting). Style edits are driven by an image or a text prompt (using pretrained models such as an instruct-pix2pix diffusion model), and a 2D-lift-3D segmentation allows editing only part of the scene.'],
    ['Setup and results', 'Trained from rendered multi-view images (162 training views in the experiments), on an RTX 4090. A basic model trains in several minutes; image-driven editing takes about ten minutes and text-driven editing one to three. The interface renders at over 30 FPS. '
                          'Compared with image- and text-driven editing baselines, qualitatively and quantitatively.'],
    ['Strengths', 'Real-time rendering after training, relighting and flexible editing. First 2D-Gaussian framework for this task. Includes ablations such as the number of training views and image resolution.'],
    ['Limitations', 'The texture attribute makes models larger than other Gaussian methods. Text editing quality depends on the diffusion model and vague prompts give wrong edits. Segmentation needs repeated rounds in some scenes. Needs a training phase on a large GPU (an RTX 4090 in the paper), and its editing is done by image or text prompts through pretrained models, so it is not a live TF editor.'],
    ['Relevance to us', '**Low to medium (contrast).** It is an image-based alternative to ray casting. Its goal is expressive style, not speed or exact data fidelity, and it is outside the OpenGL compute-shader requirement of the course. '
                        'We use it to justify our choice: for a live TF editor on a GTX 1060, direct ray casting with skipping is the practical path.'],
])

paper('P5. Tang and Wang (2026): ECoNGS, compressed neural Gaussian splats for volume scenes', [
    ['Problem', 'Gaussian-splat representations of volume scenes are fast to render but huge and wasteful because every scene is optimised on its own and stored as explicit primitives.'],
    ['Technique', 'Small neural networks predict the Gaussians from compact anchor points (hybrid implicit and explicit). Geometrically similar scenes are clustered and trained jointly with shared parameters. Anchor attributes are compressed with a neural entropy model, and a tailored initialisation improves speed and accuracy.'],
    ['Setup and results', 'Volumes of 0.5 to 10 GB (argon bubble, combustion, ionization, supernova, beetle, vortex and multivariate sets), 800x800 renders, NVIDIA A40 with 48 GB. Reported against the earlier iVR-GS: up to 2.2 dB higher PSNR, up to 6.1x smaller model and up to 5.9x shorter training time. Metrics: PSNR, LPIPS, FPS, training time and model size.'],
    ['Strengths', 'Strong, many-sided evaluation (quality, size, speed, training time, scalability analysis). Honest scalability table: grouping more scenes together saves time and size, but at a threshold of 0.04 training ran out of memory (more than 24 GB needed). Open code.'],
    ['Limitations', 'A heavy training pipeline and large GPU memory (6 to 23 GB during joint learning in their table). Needs offline training for each data set. A scene is built from several "basic scenes" that are trained in advance, so a completely new TF would most likely need new training (our reading of the setup, the paper does not say it directly). The paper lists dynamic scenes, LLM editing and web or VR deployment as future work. We only found it as an arXiv preprint.'],
    ['Relevance to us', '**Low to medium (evaluation ideas, future work).** We borrow its way of reporting results (PSNR, LPIPS, FPS, size in one table) and its point that speed claims must come with quality and memory numbers. '
                        'Its models could be a future extension, but they cannot run within our GPU and course constraints.'],
])

# ------------------------------------------------------------------ 4
doc.add_heading('4. Comparison of the five papers', 1)
table([
    ['', 'P1 Krüger 2003', 'P2 Rauter 2024', 'P3 IntuiTF 2025', 'P4 TexGS-VolVis 2025', 'P5 ECoNGS 2026'],
    ['Main goal', 'Faster ray casting', 'Faster TF update for the fastest skipping', 'Easier TF design', 'Style editing, real-time view', 'Compact, fast scene representation'],
    ['Core technique', 'Early termination, min-max 8^3 block skipping', 'Partitioned distance maps (min of partitions)', 'Evolutionary search with an MLLM judge', 'Textured 2D Gaussians plus diffusion editing', 'Neural anchor Gaussians, joint training, entropy coding'],
    ['Needs training?', 'No', 'No (pre-compute only)', 'No (API calls)', 'Yes', 'Yes'],
    ['Handles TF change?', 'Yes (CPU lookup update)', 'Yes (main point)', 'It is the TF search', 'Not its goal (edits by image or text)', 'Editable splats, but new TFs likely need training'],
    ['Hardware', 'ATI Radeon 9700', 'RTX 4090', 'External LLM API', 'RTX 4090', 'NVIDIA A40, 48 GB'],
    ['Metrics', 'FPS', 'Update ms, frame ms', 'Agreement with humans, expert interviews', 'PSNR, SSIM, FPS, fitting time', 'PSNR, LPIPS, FPS, time, size'],
    ['Our stack (OpenGL, compute shaders)?', 'Yes (idea)', 'Yes (same stack)', 'No', 'No', 'No'],
    ['Fits GTX 1060 6 GB? (our estimate)', 'Yes', 'Yes, small volumes', 'Not applicable', 'Unlikely', 'No'],
    ['Relevance', 'High (baseline)', 'Highest', 'Medium (context)', 'Low to medium', 'Low to medium'],
], [2.6, 2.9, 3.0, 2.8, 3.0, 2.9], size=8.5, first_col_bold=True)

doc.add_heading('What the comparison tells us', 2)
bullet('**Two families exist.** Ray casting with acceleration structures (P1, P2) keeps exact data and handles a changed TF directly. Gaussian-splat methods (P4, P5) are faster at view time for huge data but need training and fix the TF and lighting into the model.')
bullet('**The TF-change cost is the hidden trade-off.** P1 pays a small CPU update, P2 pays a GPU update that it makes much cheaper, and P4 and P5 depend on offline training. P3 shows why this matters: smart TF tools try many TFs.')
bullet('**Hardware gap.** All the newer papers use cards far stronger than a GTX 1060 (RTX 4090 or A40). We should copy their experiment design, not their absolute numbers.')
bullet('**Evaluation habits to copy.** Several TFs and several volumes (P2), quality metrics next to speed (P4, P5), and an honest list of edge cases where the method loses (P2).')

# ------------------------------------------------------------------ 5
doc.add_heading('5. How this shapes our project', 1)
table([
    ['Decision', 'Based on', 'What we will do'],
    ['Main track is direct ray casting in OpenGL', 'P1, P2 vs P4, P5', 'Ray marching in a shader, compute shaders for the helper data, exact data fidelity.'],
    ['Three skipping modes: none, min-max grid, distance map', 'P1, P2', 'Min-max grid is the safe baseline. Distance map is the second mode. The partitioned update of P2 is a stretch goal.'],
    ['Measure the cost of editing the TF', 'P2, P3', 'Report update time after a TF change next to frame time, for several TFs.'],
    ['Test on several TFs and volumes', 'P2', 'Public volumes (for example CThead from the Stanford archive and others from open data sets), at least 4 to 6 TFs including an "everything visible" edge case.'],
    ['Quality check next to speed', 'P4, P5', 'PSNR and SSIM against a high-quality reference render; explain any difference caused by skipping.'],
    ['Respect our hardware', 'P2, P5', 'Keep volumes within about 512^3 16-bit (roughly 256 MB) and report GPU memory used by each structure.'],
    ['Neural methods only as future work', 'P4, P5', 'Mention in the report; no training pipeline.'],
], [5.2, 2.8, 9.0], size=9.5, first_col_bold=True)

doc.add_heading('Planned contribution', 2)
para('A controlled comparison, on one renderer and one GPU, of three empty-space skipping structures. It reports frame rate, update cost after a TF change, memory and image quality, so a reader can see when each structure is worth its cost. '
     'We do not claim results yet: this phase only evaluates the papers, and all measurements will be our own.')

# ------------------------------------------------------------------ refs
doc.add_heading('References', 1)
refs = [
    'J. Krüger and R. Westermann. Acceleration techniques for GPU-based volume rendering. In IEEE Visualization 2003 (Vis 2003), pp. 287-292, 2003. doi:10.1109/VISUAL.2003.1250384.',
    'M. Rauter, L. Zimmermann and M. Zeilinger. Accelerating transfer function update for distance map based volume rendering. IEEE VIS 2024. doi:10.1109/VIS55277.2024.00042. arXiv:2407.21552.',
    'Y. Wang, B. Pan, K. Wang, H. Liu, J. Mao, Y. Liu, M. Zhu, X. Huang, W. Chen, B. Zhang and W. Chen. IntuiTF: MLLM-guided transfer function optimization for direct volume rendering. arXiv:2506.18407, 2025.',
    'K. Tang, K. Ai, J. Han and C. Wang. TexGS-VolVis: expressive scene editing for volume visualization via textured Gaussian splatting. arXiv:2507.13586, 2025.',
    'K. Tang and C. Wang. ECoNGS: efficient compressive neural Gaussian splats for volume visualization. arXiv:2607.18466, 2026.',
    'Context only (cited inside P2): L. Deakin and M. Knackstedt, Accelerated volume rendering with Chebyshev distance maps, SIGGRAPH Asia 2019 Technical Briefs; B. Faludi et al., Transfer-function-independent acceleration structure for volume rendering in virtual reality, High-Performance Graphics 2021. We have not read these two ourselves; they are mentioned only as P2 describes them.',
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, f'[{i}]  ' + r, size=10)

doc.save(OUT)
print('saved', OUT)
