# -*- coding: utf-8 -*-
"""CS427 Phase 1 - Papers Evaluation report (python-docx)."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r'D:\College\CS427\Project\Phase1_Papers_Evaluation\CS427_Phase1_Papers_Evaluation_247469_246683_v3.docx'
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
        trPr = t.rows[ri]._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); trPr.append(cs)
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
para('CS427 - 3D Visualization  |  MSA University, Faculty of Computer Science  |  Fall 2026', bold=True, size=11, color=BLUE, after=0)
para('Phase 1: Papers Evaluation', bold=True, size=24, color=NAVY, after=2)
para('Project: GPU empty-space skipping for interactive volume ray casting in OpenGL', size=13, color=NAVY, after=8)
table([['Team member', 'Student ID'], ['Omar Hesham', '247469'], ['Lekaa Osama', '246683']], [9, 4], size=10.5)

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
     'The five papers below are all from 2024 to 2026, peer-reviewed, and cover exactly this: the newest skipping method with TF updates, a VR renderer that uses compute-shader ray marching with early ray termination, '
     'a 2025 hierarchical accelerator that also updates in real time, GPU memory limits of 3D-texture rendering, and a lighting method whose precomputation depends on the TF.')

# ------------------------------------------------------------------ 2
doc.add_heading('2. Papers at a glance', 1)
table([
    ['#', 'Paper', 'Year / venue', 'What it does in one line'],
    ['P1', 'M. Rauter, L. Zimmermann, M. Zeilinger. Accelerating Transfer Function Update for Distance Map based Volume Rendering', '2024, IEEE VIS 2024', 'Keeps the fastest known skipping method (distance maps) but rebuilds it up to 30x faster after a TF change.'],
    ['P2', 'B. Faludi, M. Zelechowski et al. Multi-volume rendering using depth buffers for surgical planning in virtual reality', '2025, Int. J. of Computer Assisted Radiology and Surgery 20(11) (Springer)', 'Compute-shader ray marching with early ray termination renders more than 20 CT sub-volumes above 90 frames per second in VR.'],
    ['P3', 'C. Xu et al. Efficient Multi-Material Volume Rendering for Realistic Visualization with Complex Transfer Functions', '2025, MDPI Journal of Imaging 11(6):193', 'Realistic multi-material DVR with a hierarchical (octree) accelerator that updates in real time when the TF changes, compared with macro-cell and residency octree.'],
    ['P4', 'Y. Yuan, J. Yang, Q. Sun, Y. Huang. Precomputed low-frequency lighting in cinematic volume rendering', '2024, PLOS ONE 19(10):e0312339', 'Precomputes an ambient light field from many spherical light sources so that realistic lighting runs at interactive rates on a mid-range GPU.'],
    ['P5', 'W.-M. Yang and R. Sadleir. A Hybrid CPU-GPU Approach for Memory-Efficient Volume Rendering of Medical Image Data', '2026, WSCG 2026, Computer Science Research Notes vol. 3601', 'Packs only the non-empty parts of a volume into 3D textures to save GPU memory (average 30.9%), tested on a phone chip, a laptop chip and a 4 GB discrete GPU.'],
], [1.0, 6.4, 3.6, 6.0], size=9)

# ------------------------------------------------------------------ 3
doc.add_heading('3. Evaluation of each paper', 1)


def paper(title, rows):
    doc.add_heading(title, 2)
    table([[k, v] for k, v in rows], [3.6, 13.4], header=False, size=9.5, first_col_bold=True)


paper('P1. Rauter et al. (2024): faster transfer-function updates for distance-map skipping', [
    ['Problem', 'Distance maps give the fastest empty-space skipping (each block stores how far the ray may jump), but the map depends on the TF, so it has to be recomputed whenever the user edits the TF. That update becomes the bottleneck for interactive TF editing and VR.'],
    ['Technique', 'Split the intensity range into n partitions. For each partition, precompute an occupancy map and a distance map once (when the volume is loaded). After a TF change, find the partitions that the TF makes visible and take the element-wise minimum of their distance maps. '
                  'The result is never larger than the exact distance map, so it can never skip too much, but it can skip less, which may cost some rendering speed. Implemented with OpenGL, GLSL compute shaders and C++, blocks of 4x4x4 voxels, 8-bit maps.'],
    ['Setup and results', 'RTX 4090, Core i7-13700KF, 2160x2160 viewport, three public volumes (manix 512x512x460, stag beetle 832x832x494, kingsnake 1024x1024x795) and six TFs. '
                          'Update time after a TF change is up to 30x faster with 16 partitions and up to 10x faster with 256 partitions than recomputing the distance map; for example, on kingsnake it falls from about 9.6 ms to 0.8 ms (TF1, 16 partitions). '
                          'Frame times stay similar to the original distance-map method. Price: one-time set-up of 58 ms to 3.7 s (more partitions means more time) and extra GPU memory of n times volume size divided by 4^3 bytes.'],
    ['Strengths', 'Targets exactly the weak point of the fastest method. Discusses edge cases openly (a TF that makes everything visible is slower than the original; a bad partition layout can hurt rendering speed). Uses our own stack (OpenGL and compute shaders), so the method is directly implementable. Public data sets.'],
    ['Limitations', 'Only 5 pages and one top-end GPU, so the numbers will not transfer directly to older cards. The update is still slower than a TF-independent structure (Faludi et al., 2021), as the paper notes. Extra memory limits the volume size that fits on the GPU. No image-quality study, since the image is meant to be identical.'],
    ['Relevance to us', '**Highest.** It is the main paper behind our project question: how much does each skipping structure cost when the TF changes? We implement the min-max grid first and the plain distance map second. The partitioned update is a stretch goal. '
                        'Its benchmark design (several TFs, frame time, update time, partition count) is the model for our experiments. Because we use a GTX 1060 with 6 GB, we expect lower absolute numbers and a tighter memory limit, so we will report our own measurements.'],
])

paper('P2. Faludi et al. (2025): multi-volume ray marching with a depth buffer for VR surgical planning', [
    ['Problem', 'Ray-marching DVR is hard to extend to several overlapping or moving volumes at VR frame rates. One-pass shaders that sample every volume at every step branch too much and are limited by VRAM; merging volumes needs resampling and loses quality; Gaussian splatting needs training for each scene.'],
    ['Technique', 'Ray marching in a compute shader (one thread per ray, in the Unity engine) with early ray termination, empty-space skipping and optional foveated rendering. A rough segmentation drawn with a VR controller (an 8-bit mask, up to 255 segments) splits the volume into sub-volumes, each with its own 3D texture. '
                  'The sub-volumes are rendered one after another. Each ray writes the distance at which it stopped into a depth texture, which is copied into the camera depth buffer, so the next volume clamps its rays and occlusion stays correct.'],
    ['Setup and results', 'AMD Ryzen 9 5900X, RTX 4080, 2160x2160 per eye (HP Reverb G2), vertical sync off, frame times measured for 10 s while the scene turns twice. Three anonymised CT sets: scoliosis (512x512x775, 21 volumes), aneurysm (2 volumes), fracture (6 volumes). '
                          'Average frame rate for scoliosis: 736 Hz as one volume, 214 Hz as 21 volumes (a 71% drop); fracture 739 and 551 Hz (25%); aneurysm 229 and 219 Hz (4%). With a real-time light the scoliosis case still runs at 122 Hz. All stay above the 90 Hz budget (11.1 ms per frame).'],
    ['Strengths', 'A fixed performance target (90 Hz) and a defined measurement protocol (fixed rotation, 10 s, sync off). Uses the same ingredients as our project: compute-shader ray marching and early ray termination. A comparison table of five ways to render several volumes (multi-pass with depth buffer, mesh, one-pass, merged volume, Gaussian splatting). Designed with five practising surgeons.'],
    ['Limitations', 'No formal clinical study. Semi-transparent regions are not well supported. Segments taken out of a volume are only hidden by setting their opacity to 0, so empty-space skipping cannot skip them; fixing it means updating the skipping data, which causes a temporary slowdown (the authors say so). '
                    'Tested only on a high-end card inside Unity, not plain OpenGL.'],
    ['Relevance to us', '**High.** It shows the same TF-update problem from another side (skipping data must change when opacity changes) and gives a ready measurement protocol and a frame-time budget we can copy. It also uses early ray termination and a depth-style output, which we can reuse for clipping planes. '
                        'We will not do VR or multi-volume rendering.'],
])

paper('P3. Xu et al. (2025): multi-material realistic DVR with a real-time-updatable accelerator', [
    ['Problem', 'Realistic DVR methods rely on outdated light-transport theory, the many transfer-function techniques are hard to combine in one system, and existing acceleration structures are either inefficient or cannot be updated in real time when the TF changes (the older octree-plus-macro-cell design handles only 1D TFs).'],
    ['Technique', 'Three parts: (1) a multi-material radiative transfer model for volumetric path tracing; (2) a unified TF manager with five TF forms and proxy volumes, kept separate from the renderer; (3) a hierarchical volume grid accelerator. '
                  'The accelerator is an octree stored as a list; each node keeps the maximum extinction (opacity) coefficient. Rays traverse it up and down depending on that value, and skip nodes without visible voxels. '
                  'On a TF change it is updated bottom-up (leaf nodes in parallel on the GPU with CUDA, upper levels partly on the CPU). Leaf level 6 and thresholds of 0.2 and 0.6 are reported as near-optimal.'],
    ['Setup and results', 'CUDA renderer, Intel i7-12700KF, RTX 4070 Ti with 12 GB. A level-7 octree for 512^3 data updates in about 15 ms. Its Table 5 compares four accelerators on two volumes (spathorhynchus 1024x1024x750, stag beetle 832x832x494), in ms. '
                          'Update: macro cell 7.4 and 7.2, residency octree 135.5 and 122.6, level 6 of the paper 11.1 and 10.3. Global-illumination time at 10 samples per pixel: no accelerator 121.7 and 105.6, macro cell 84.5 and 78.7, residency octree 64.8 and 58.2, level 6 of the paper 60.6 and 59.3. '
                          'A user study with 8 clinical experts (one-way ANOVA) rated its images the most realistic; two surgical-planning cases (fracture and coronary stenosis).'],
    ['Strengths', 'The only paper here that measures update time and traversal time side by side for several accelerators, including the simple macro-cell grid we plan to build. In its Table 5 the macro-cell grid updates fastest, the residency octree traverses best but updates about 10 times slower, and the hierarchy proposed in the paper sits between them on both counts. '
                  'Clean separation between TF manager and accelerator. Open access, data sets are public.'],
    ['Limitations', 'Static volumes only (the authors say moving data such as a beating heart needs new loading and updating methods). Written in CUDA, so tied to NVIDIA hardware and not OpenGL. It uses path tracing, not plain ray marching. Small user study (8 experts). Good results depend on careful material and light set-up, which the authors call a matter of experience. '
                    'They leave out SparseLeap because it suits ray marching less than path tracing.'],
    ['Relevance to us', '**High.** It confirms our central measurement (update cost versus traversal cost) on a 2025 system and gives a second reference point: a flat grid is cheap to update, a hierarchy is cheaper to traverse. We will treat the macro-cell mode as our baseline and try the idea of a second, coarser level only if time allows. '
                        'We will not use path tracing or CUDA.'],
])

paper('P4. Yuan et al. (2024): precomputed low-frequency lighting for cinematic volume rendering', [
    ['Problem', 'Cinematic rendering (path tracing with global illumination) gives realistic medical images but is too slow for real-time use. Precomputing light normally freezes geometry and materials, but in volume rendering the visible structures depend on the TF, so the usual precomputation does not apply directly.'],
    ['Technique', 'Simulate a shadowless surgical lamp with many light sources spread on a sphere (72 points in the tests), each lighting the whole volume. Precompute, with unbiased direct lighting, a low-frequency global ambient light field. '
                  'At render time, ray casting along the camera direction combines interpolated ambient light with transmitted light; refraction is left out because it changes the result very little.'],
    ['Setup and results', 'Intel i7-13700, 32 GB RAM, RTX 4060. Volumes of 512x512x256 to 512x512x520 voxels (head, cardiac, chest). Its Table 2 lists precomputation of 1.5 to 2.4 s (1664 ms for the head with a bone TF) and 19 to 32 frames per second. '
                          'Against a photon-mapping cinematic renderer, one test drops from 87 ms to 48 ms (half the lights plus the precomputed ambient field) and to 22 ms with the ambient field alone; a second test from 85 ms to 41 ms and 25 ms. Against another method the paper reports 21 ms versus 85 ms.'],
    ['Strengths', 'Nearly doubles the speed of a physically based renderer with small visible difference. Measured on a mid-range card, so the numbers are closer to our hardware than the RTX 4080 and 4090 papers. Compares several TFs and body regions, and the authors state where quality is lower than the reference.'],
    ['Limitations', 'The ambient field uses a lot of video memory and its quality grows with resolution (the authors name this as future work). The precomputed result is built with a TF chosen beforehand, so a new TF most likely needs a new precomputation of about 2 s (the paper states that the TF is set before the precomputation). '
                    'Less detail than the Monte Carlo reference and weaker direct shadows with fewer lights. Speeds of 19 to 32 frames per second are around the real-time limit, not far above it. The graphics API is not stated.'],
    ['Relevance to us', '**Medium.** Lighting is a Phase 2 extra (gradient Phong shading, maybe ambient occlusion), not the main question. It shows the same pattern we study: a precomputed structure tied to the TF makes rendering fast but makes TF edits expensive. '
                        'It also gives a realistic frame-rate range for 512^3 volumes on a mid-range GPU.'],
])

paper('P5. Yang and Sadleir (2026): memory-efficient 3D-texture volume rendering', [
    ['Problem', 'Volume rendering with 3D textures is limited by GPU memory: large CT or MRI volumes may not fit. Packing only the non-empty parts into textures saves memory, but 3D textures need uniform dimensions, so a direct 3D version of an older greedy packing method can even use more memory.'],
    ['Technique', 'A CPU-GPU pipeline. The CPU applies a density threshold to mark important voxels (seed map), checks sparsity, splits the volume into boxes with a greedy partitioning, and packs them into 2D slices, followed by a post-packing step that reorders the slices into uniform sizes. '
                  'For very sparse data a simpler regular 2D packing is used instead. The GPU renders the remaining boxes, which also skips empty space. Built with WebGL 2.0, JavaScript and GLSL ES 3.0.'],
    ['Setup and results', 'A 30 frames per second target on three devices: Apple M3 Pro (18 GB), A14 Bionic (4 GB) and a discrete Nvidia 1050M (4 GB). Average memory reduction of 30.9% against plain 3D texture mapping, with no visible loss of quality. '
                          'Frame rates (M3 Pro, A14, 1050M): head 128x128x137 120, 60, 60; head 512x512x273 120, 48, 24; head 768x768x273 120, failed, 16; head 1024x1024x273 92, failed, 12. '
                          'Greedy packing alone can increase memory (for the small head volume by 157% at threshold 0.17), and the post-packing step turns that into a saving of 34.4%. For the sparse legs volume the greedy result stays worse than the baseline, which motivates the regular 2D packing.'],
    ['Strengths', 'Attacks the limit that matters on small GPUs. It reports its failures: runs that failed (A14 on large volumes), cases where the first method wastes memory, and the way a discrete GPU slows down when the number of boxes grows (more draw calls). Compares itself with four other families (shear-warp, per-pixel linked lists, bricking, streaming) in one table. Tests on a 4 GB discrete GPU.'],
    ['Limitations', 'Heavy CPU pre-processing (the paper reports processing time in seconds), so it is unlikely to suit live TF editing. The partition depends on a density threshold. The 4 GB phone chip could not run the two largest volumes, and the authors list larger data sets and view-dependent streaming as future work. WebGL in a browser, not OpenGL compute shaders. Frame rates on the discrete GPU fall below 30 for the larger volumes.'],
    ['Relevance to us', '**Medium to high.** Our GTX 1060 has 6 GB, so memory is a real limit; the paper supports our plan to keep volumes near 512^3 16-bit and to report the memory used by each skipping structure. '
                        'Its finding that more boxes means more cost on a discrete GPU warns us against making the block grid too fine. We will not implement packing; we cite it as the way to go for larger data.'],
])

# ------------------------------------------------------------------ 4
doc.add_heading('4. Comparison of the five papers', 1)
table([
    ['', 'P1 Rauter 2024', 'P2 Faludi 2025', 'P3 Xu 2025', 'P4 Yuan 2024', 'P5 Yang 2026'],
    ['Main goal', 'Faster TF update for the fastest skipping', 'Many volumes in VR above 90 Hz', 'Realistic DVR with a TF-updatable accelerator', 'Real-time realistic lighting', 'Fit volumes into small GPU memory'],
    ['Core technique', 'Partitioned distance maps (minimum of partitions)', 'Compute-shader ray marching, early termination, depth buffer between volumes', 'Octree accelerator, max extinction per node, bottom-up update', 'Precomputed ambient light field from spherical lights', 'Greedy box partitioning and 2D packing into 3D textures'],
    ['Handles TF change?', 'Yes (main point)', 'Yes, but skipping data must be updated for opacity changes', 'Yes, about 15 ms for a level-7 octree (512^3)', 'Needs a new precomputation of about 2 s', 'Not designed for it (CPU pre-processing)'],
    ['Hardware', 'RTX 4090', 'RTX 4080', 'RTX 4070 Ti, CUDA', 'RTX 4060', 'M3 Pro, A14, Nvidia 1050M (4 GB)'],
    ['Metrics', 'Update ms, frame ms', 'Frame rate Hz, frame time against 90 Hz', 'Update ms, locate ms, GI ms; user study (8)', 'Precomputation ms, FPS, ms per frame', 'Memory saved, FPS against 30, SSIM'],
    ['Graphics stack', 'OpenGL compute shaders', 'Unity compute shaders', 'CUDA', 'Not stated', 'WebGL 2.0'],
    ['Can we reuse the idea on a GTX 1060 6 GB?', 'Yes, with small volumes', 'Yes, without VR', 'Yes, without path tracing', 'Yes, as an extra', 'Yes, if memory is short'],
    ['Relevance', 'Highest', 'High', 'High', 'Medium', 'Medium to high'],
], [2.6, 2.9, 3.0, 2.9, 2.8, 2.8], size=8.5, first_col_bold=True)

doc.add_heading('What the comparison tells us', 2)
bullet('**The TF-change cost is the hidden trade-off.** P1 pays a GPU update that it makes much cheaper; P2 notes that skipping data has to be refreshed when opacity changes; P4 ties a precomputation to the TF; and P3 shows the trade-off in numbers: a flat macro-cell grid updates in about 7 ms but traverses slower, the hierarchy of P3 updates in about 11 ms and traverses almost as fast as the residency octree, which is the best traverser but needs more than 120 ms to update.')
bullet('**Modest hardware is rarely measured.** Four of the five papers use an RTX 4060 to 4090. Only P5 measures a 4 GB discrete card, and its frame rates drop below 30 on larger volumes. We should copy the experiment designs, not the absolute numbers, and report our own.')
bullet('**Measurement habits to copy.** A fixed camera path with sync off and a frame-time budget (P2, P1), several TFs and volumes (P1, P3, P4), memory reported next to speed (P5, P1), image quality checked against a reference (P5), and a list of failures and edge cases (P1, P5).')
bullet('**Two different goals.** P3 and P4 chase realistic lighting; P1, P2 and P5 chase speed and memory. Our project stays on the second group and keeps lighting as an optional Phase 2 extra.')

# ------------------------------------------------------------------ 5
doc.add_heading('5. How this shapes our project', 1)
table([
    ['Decision', 'Based on', 'What we will do'],
    ['Main track is direct ray casting in OpenGL', 'P1, P2', 'Ray marching in a shader, compute shaders for the helper data, early ray termination, exact data fidelity, no path tracing.'],
    ['Three skipping modes: none, min-max grid, distance map', 'P1, P3', 'Min-max grid is the safe baseline. Distance map is the second mode. The partitioned update of P1 and a coarser second grid level (idea from P3) are stretch goals.'],
    ['Measure the cost of editing the TF', 'P1, P2, P3', 'Report update time after a TF change next to frame time, for several TFs, including an "everything visible" edge case.'],
    ['Measurement protocol', 'P2, P1', 'Fixed camera path (two turns), vertical sync off, frame times over about 10 s, results per TF and per volume, 30 frames per second as the real-time line.'],
    ['Respect our hardware', 'P5, P1', 'Keep volumes within about 512^3 16-bit (roughly 256 MB), report GPU memory used by each structure, and avoid very fine blocks that add per-block cost.'],
    ['Quality check next to speed', 'P5', 'PSNR and SSIM against a high-quality reference render (very small step size, no skipping); explain any difference caused by skipping.'],
    ['Lighting only as an extra', 'P4', 'Gradient Phong shading first. Precomputed ambient light is mentioned as future work.'],
], [5.2, 2.8, 9.0], size=9.5, first_col_bold=True)

doc.add_heading('Planned contribution', 2)
para('A controlled comparison, on one renderer and one GPU, of three empty-space skipping structures. It reports frame rate, update cost after a TF change, memory and image quality, so a reader can see when each structure is worth its cost. '
     'The results will come from our own measurements in the next phases.')

# ------------------------------------------------------------------ refs
doc.add_heading('List of articles read', 1)
refs = [
    'M. Rauter, L. Zimmermann and M. Zeilinger. Accelerating transfer function update for distance map based volume rendering. In 2024 IEEE Visualization and Visual Analytics (VIS), 2024. doi:10.1109/VIS55277.2024.00042.',
    'B. Faludi, M. Zelechowski, M. Licci, N. Zentai, A. Saemann, D. Studer, G. Rauter, R. Guzman, C. Hasler, G. Jost and P. C. Cattin. Multi-volume rendering using depth buffers for surgical planning in virtual reality. International Journal of Computer Assisted Radiology and Surgery, 20(11):2251-2258, 2025. doi:10.1007/s11548-025-03432-y.',
    'C. Xu, X. Xu, J. Zhang, Y. Cao and L. Zhao. Efficient multi-material volume rendering for realistic visualization with complex transfer functions. Journal of Imaging, 11(6):193, 2025 (MDPI). doi:10.3390/jimaging11060193.',
    'Y. Yuan, J. Yang, Q. Sun and Y. Huang. Precomputed low-frequency lighting in cinematic volume rendering. PLOS ONE, 19(10):e0312339, 2024. doi:10.1371/journal.pone.0312339.',
    'W.-M. Yang and R. Sadleir. A hybrid CPU-GPU approach for memory-efficient volume rendering of medical image data. WSCG 2026, Computer Science Research Notes, vol. 3601, 2026. doi:10.24132/CSRN.2026-D53.',
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, f'[{i}]  ' + r, size=10)

doc.save(OUT)
print('saved', OUT)
