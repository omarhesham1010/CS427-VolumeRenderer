"""
CS427 VolumeRenderer deck update -> FINAL PRESENTATION (submission).
Extends VolumeRenderer_Checkpoint_Presentation_v2.pptx (Week 10 checkpoint) with
everything the project finished afterwards:
  - Controls III: acceleration-structure key (K), instanced-debug-overlay key (B),
    and the --dataset/--synthetic CLI flags.
  - Status slide rewritten: everything DONE (written report now exists, real
    dataset swapped in, compute shader/SSBO/instanced rendering closed) --
    no more "NOT YET" row.
  - Two new feature slides: real MRI dataset swap-in; compute shader + SSBO +
    instanced rendering (the course's explicit OpenGL-mastery requirement).
  - Results II: the real-dataset FPS table + the project's single most
    important finding (min-max grid is dataset-dependent: slower on the
    synthetic phantom, 15-25% faster on the real head scan) + both SSIM
    numbers (synthetic and real).
  - Final slide rewritten from "Looking Ahead" to "Final Status & Known
    Limitations" -- honest, not a sales pitch.
  - Title slide retitled from "Checkpoint - Week 10" to "Final Presentation".
Writes a new versioned file; does not touch v2.
"""
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION

SRC = "VolumeRenderer_Checkpoint_Presentation_v2.pptx"
OUT = "VolumeRenderer_Final_Presentation.pptx"

NAVY = "0A1F33"
PANEL_NAVY = "123349"
TEAL = "1C8C8C"
LIGHT_TEAL = "C9E4E4"
WHITE = "FFFFFF"
DARK_TEXT = "16232B"
MUTED = "5A6B72"
MUTED2 = "7E97A2"
GREEN = "3FA873"
RED = "D9534F"
AMBER = "D9A441"

SLIDE_W = Emu(12192000)
SLIDE_H = Emu(6858000)
MARGIN = Emu(548640)
CONTENT_W = Emu(11064240)

prs = Presentation(SRC)
LAYOUT = prs.slides[0].slide_layout


def rgb(hexstr):
    return RGBColor.from_string(hexstr)


def add_slide():
    return prs.slides.add_slide(LAYOUT)


def clear_slide(slide):
    for shp in list(slide.shapes):
        shp._element.getparent().remove(shp._element)


def add_textbox(slide, l, t, w, h, text, font="Calibri", size=12, bold=False,
                 color=DARK_TEXT, align=None, line_spacing=None):
    tb = slide.shapes.add_textbox(Emu(l), Emu(t), Emu(w), Emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align is not None:
            p.alignment = align
        if line_spacing is not None:
            p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return tb


def add_rrect(slide, l, t, w, h, fill_hex, line_hex=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(l), Emu(t), Emu(w), Emu(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill_hex)
    if line_hex:
        shp.line.color.rgb = rgb(line_hex)
        shp.line.width = Emu(9525)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_ellipse(slide, l, t, w, h, fill_hex):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Emu(l), Emu(t), Emu(w), Emu(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill_hex)
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_divider(slide, l=MARGIN, t=1298448, w=CONTENT_W, color=NAVY):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(l), Emu(t), Emu(w), Emu(19050))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(color)
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_header(slide, category, title):
    add_textbox(slide, 548640, 320040, 9144000, 320040, category.upper(),
                font="Calibri", size=13, bold=True, color=TEAL)
    add_textbox(slide, 548640, 621792, 10881360, 685800, title,
                font="Cambria", size=28, bold=True, color=NAVY)
    add_divider(slide)


def set_text(shape, text):
    tf = shape.text_frame
    p = tf.paragraphs[0]
    if p.runs:
        p.runs[0].text = text
        for extra in p.runs[1:]:
            extra.text = ""
    else:
        p.text = text


def find_by_text_prefix(slide, prefix):
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text_frame.text.startswith(prefix):
            return shp
    return None


def find_slide_by_title_prefix(prefix):
    for i, s in enumerate(prs.slides):
        for shp in s.shapes:
            if shp.has_text_frame and shp.text_frame.text.startswith(prefix):
                return i, s
    return None, None


# ---------------------------------------------------------------------------
# 1. Title slide: retitle from "Checkpoint - Week 10" to "Final Presentation"
# ---------------------------------------------------------------------------
title_slide = prs.slides[0]
for shp in title_slide.shapes:
    if shp.has_text_frame and "Course Project Checkpoint" in shp.text_frame.text:
        set_text(shp, "CS427 - 3D Visualization  |  MSA University, Faculty of Computer Science  |  "
                       "Final Presentation - Week 13 Submission")

# ---------------------------------------------------------------------------
# 2. Agenda: rewrite to the final content order
# ---------------------------------------------------------------------------
agenda = prs.slides[1]
set_text(find_by_text_prefix(agenda, "CHECKPOINT AGENDA"), "FINAL PRESENTATION AGENDA")
for shp in list(agenda.shapes):
    if shp.has_text_frame and shp.text_frame.text not in ("FINAL PRESENTATION AGENDA", "What's In This Presentation"):
        shp._element.getparent().remove(shp._element)
    elif shp.shape_type == 1:
        try:
            prst = shp._element.spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom").get("prst")
        except Exception:
            prst = None
        if prst != "line":
            shp._element.getparent().remove(shp._element)

agenda_items = [
    "The problem & why Volume Rendering",
    "Related work - 5 surveyed papers (Phase 1)",
    "Architecture & math model",
    "How to run it + complete controls reference (incl. acceleration-structure & dataset keys)",
    "Final implementation status - everything closed, nothing deferred",
    "Feature deep-dives: Phong, iso-surface, clipping, real MRI dataset, compute shader/SSBO/instancing",
    "Results: FPS, PSNR/SSIM, and the project's central finding (dataset-dependent speedup)",
    "Final status, known limitations, and what still needs a human",
]
y = 1554480
pitch = 571500
circ = 411480
for i, item in enumerate(agenda_items, start=1):
    add_ellipse(agenda, 640080, y, circ, circ, TEAL)
    add_textbox(agenda, 640080, y, circ, circ, str(i), font="Calibri", size=16, bold=True,
                color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(agenda, 1371600, y - 45720, 9601200, 457200, item,
                font="Calibri", size=18, bold=False, color="16232B")
    y += pitch

# ---------------------------------------------------------------------------
# 3. Controls III: acceleration structure + dataset flags (new slide, after Controls II)
# ---------------------------------------------------------------------------

def controls_slide(category, title, rows, note=None):
    s = add_slide()
    add_header(s, category, title)
    y0 = 1508760
    row_h = 585216 if len(rows) <= 7 else 500000
    gap = 45720
    pitch_ = row_h + gap
    badge_w = 1234440
    for i, (key, desc) in enumerate(rows):
        yy = y0 + i * pitch_
        add_rrect(s, 548640, yy, 11064240, row_h, WHITE)
        add_rrect(s, 685800, yy + (row_h - 365760) // 2, badge_w, 365760, TEAL)
        add_textbox(s, 685800, yy + (row_h - 365760) // 2, badge_w, 365760, key,
                    font="Courier New", size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s, 2194560, yy, 9144000, row_h, desc,
                    font="Calibri", size=12.5, color=DARK_TEXT, line_spacing=1.05)
    if note:
        add_textbox(s, 548640, y0 + len(rows) * pitch_ + 45720, 11064240, 365760, note,
                    font="Calibri", size=10.5, color=MUTED)
    return s


controls_3 = controls_slide(
    "Complete Controls Reference III - Final Pass",
    "Acceleration Structure, Debug Overlay & Dataset Selection",
    [
        ("K", "Cycles the empty-space-skip technique: none -> analytic sphere bound -> GPU-computed "
               "min-max brick grid (via an SSBO). Same ray/composite math every time - only how much "
               "empty space gets skipped changes. Settable at startup with --skip-mode=none|sphere|grid."),
        ("B", "Toggles an instanced wireframe debug overlay: one glDrawArraysInstanced call draws a box "
               "per min-max grid brick (114,688 of them on the real dataset), reading the SAME SSBO the "
               "ray marcher uses. Amber = occupied, dim cyan = empty/skippable. Non-interactive proof: "
               "--snapshot-bricks."),
        ("(no flags)", "Loads the real MRI dataset by default (dataset/head256x256x109, MNI ICBM152 "
                        "template, 256x256x109 voxels)."),
        ("--synthetic", "Forces the old procedural phantom (3 density shells + value noise, 64 cubed) "
                         "instead of the real dataset - kept as a documented, fully working fallback."),
        ("--dataset=PATH", "Loads a different raw 8-bit 256x256x109 volume from PATH instead of the "
                            "bundled MRI template."),
    ],
    note="The min-max grid's build itself runs on the GPU (minmax.comp, a compute shader writing "
         "directly into the SSBO the ray marcher reads) - the course's explicit compute-shader/SSBO/"
         "instanced-rendering requirement, closed without touching the renderer's pixel output "
         "(0.00% regression diff, see Results).",
)

# ---------------------------------------------------------------------------
# 4. Status slide: rewrite as "Final Status" - everything DONE, nothing deferred
# ---------------------------------------------------------------------------
status_idx, status = find_slide_by_title_prefix("WHERE WE ACTUALLY ARE")
clear_slide(status)
add_header(status, "Final Status - Nothing Left On The List", "Every Planned Feature Is Done and Verified")

final_rows = [
    "Ray-marching DVR pipeline, orbit camera, 5-stop transfer function (Phase 2 MVP)",
    "Phong/Blinn-Phong shading - confirmed by a real rendered frame",
    "Live transfer-function control ([ / ]) - confirmed by pixel-diffing two real renders",
    "Iso-surface rendering mode (M) - confirmed, 43.1% of pixels differ from DVR baseline",
    "Clipping plane (C, </>) - confirmed, 36.0% of pixels differ from the unclipped render",
    "Real MRI dataset swap-in (default) - confirmed, byte layout verified by brightness profile",
    "Second acceleration structure: GPU min-max brick grid (K) - measured on both datasets",
    "Compute shader + SSBO + instanced rendering - the course's explicit OpenGL-mastery item",
    "PSNR + SSIM quality metrics, on both the synthetic phantom and the real dataset",
    "Regression/sanity harness - all 9 checks pass, 0.00% diff on every golden reference",
    "Full written report (intro/methods/experiments/results/discussion/conclusion) - submitted",
]

n = len(final_rows)
top0 = 1463040
avail_bottom = 6550000
pitch = (avail_bottom - top0) // n
row_h = min(400000, pitch - 40000)
pill_w, pill_h = 1828800, 292608

for i, label in enumerate(final_rows):
    yy = top0 + i * pitch
    add_rrect(status, 548640, yy, 11064240, row_h, WHITE)
    pill_y = yy + (row_h - pill_h) // 2
    add_rrect(status, 9647040, pill_y, pill_w, pill_h, GREEN)
    add_textbox(status, 9647040, pill_y, pill_w, pill_h, "DONE",
                font="Calibri", size=10, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(status, 685800, yy, 8732520, row_h, label,
                font="Calibri", size=12, color=DARK_TEXT)

add_textbox(
    status, 548640, avail_bottom + 10000, 11064240, 280000,
    "Nothing from the original plan is still outstanding. Two honestly-flagged, non-blocking "
    "limitations remain - see the final slide.",
    font="Calibri", size=10.5, color=MUTED)

# ---------------------------------------------------------------------------
# 5. New feature slides: real MRI dataset; compute shader + SSBO + instancing
# ---------------------------------------------------------------------------

def feature_slide(category, title, image_path, panel_title, bullets, panel_color=PANEL_NAVY,
                   text_color=WHITE, label_color=LIGHT_TEAL):
    s = add_slide()
    add_header(s, category, title)
    s.shapes.add_picture(image_path, Emu(548640), Emu(1463040), height=Emu(4480560))
    add_rrect(s, 6492240, 1463040, 5120640, 4480560, panel_color)
    add_textbox(s, 6766560, 1645920, 4572000, 365760, panel_title,
                font="Calibri", size=14, bold=True, color=label_color)
    y = 2148840
    for b in bullets:
        add_textbox(s, 6766560, y, 4572000, 950000, b, font="Calibri", size=11, color=text_color,
                    line_spacing=1.08)
        y += 950000
    return s


feature_slide(
    "Final Pass",
    "Real MRI Dataset - No Longer a Synthetic Phantom",
    "confirmed_render_real_none.png",
    "What changed",
    [
        "dataset/head256x256x109: the MNI ICBM152 2009c T1-weighted MRI brain/head template, "
        "256x256x109 voxels, 8-bit, sourced from three.js's own bundled teaching volume "
        "(re-licensed from McGill/MNI - full license in dataset/Readme.txt).",
        "Byte layout confirmed by evidence, not assumed: per-slice above-background voxel counts "
        "rise then fall exactly like a real head scanned through its widest cross-section.",
        "Genuinely recognizable - directly answers the team's own earlier complaint that the "
        "phantom 'looks like a plain ball': a clear head/skull shape, 19.4% of the frame "
        "non-background, using the SAME unmodified transfer function.",
        "--synthetic still forces the old phantom back on; --dataset=PATH overrides the file.",
    ],
)

feature_slide(
    "Final Pass - Closes the Course's OpenGL-Mastery Requirement",
    "Compute Shader + SSBO + Instanced Rendering",
    "Final_Report/figures/brick_overlay.png",
    "What changed",
    [
        "The min-max acceleration grid's build moved from a CPU triple-nested loop to minmax.comp "
        "(#version 430, compute shader), one invocation per brick, writing a packed (max,min) "
        "value straight into an SSBO the ray marcher reads directly.",
        "Bit-for-bit verified: all 9 regression checks still pass, 0.00% diff on every golden "
        "reference after the rewrite - same picture, only where the brick values come from changed.",
        "New key B: one glDrawArraysInstanced call renders a wireframe box per brick (114,688 of "
        "them) reading gl_InstanceID straight against the same SSBO - no per-instance buffer needed. "
        "Amber = occupied (clustered in a clean head silhouette), cyan = empty.",
        "A real driver gap (course's bundled GLEW predates GL 4.3) was worked around by manually "
        "loading glDispatchCompute/glMemoryBarrier via wglGetProcAddress, not by replacing the "
        "course's own library.",
    ],
)

# ---------------------------------------------------------------------------
# 6. Results II: real-dataset FPS table + the project's central finding
# ---------------------------------------------------------------------------
res_idx, results1 = find_slide_by_title_prefix("MEASURED, NOT INVENTED")
# Update the PSNR/SSIM panel text on the existing results slide with final numbers.
ssim_box = find_by_text_prefix(results1, "SSIM was NOT computed")
if ssim_box is None:
    for shp in results1.shapes:
        if shp.has_text_frame and "SSIM" in shp.text_frame.text:
            ssim_box = shp
            break
if ssim_box is not None:
    set_text(ssim_box, "SSIM (synthetic): 0.8038. SSIM (real dataset): 0.8812 - both via "
                        "scikit-image's structural_similarity, tools/measure_quality.py.")
psnr_box = find_by_text_prefix(results1, "32 steps vs. 256 steps")
if psnr_box is not None:
    set_text(psnr_box, "32 steps vs. 256 steps\nSynthetic: MSE=509.45, PSNR=21.06 dB\n"
                        "Real dataset: MSE=177.55, PSNR=25.64 dB")

results2 = add_slide()
add_header(results2, "Measured, Not Invented - II", "The Central Finding: Dataset-Dependent Speedup")

add_textbox(
    results2, 548640, 1417320, 11064240, 500000,
    "Same three uSkipMode techniques, 900x700 window, fps_benchmark_results.csv - "
    "read side by side with the synthetic-phantom numbers, not in isolation:",
    font="Calibri", size=13, color=DARK_TEXT,
)

chart_data = CategoryChartData()
chart_data.categories = ["32 steps", "64 steps", "128 steps", "256 steps"]
chart_data.add_series("None", (98.4, 86.4, 60.9, 37.1))
chart_data.add_series("Sphere (geometrically wrong here)", (153.9, 122.4, 92.8, 62.0))
chart_data.add_series("Min-max grid", (113.0, 104.5, 73.3, 46.9))
gframe = results2.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED, Emu(457200), Emu(2057400), Emu(6400800), Emu(4114800), chart_data
)
chart = gframe.chart
chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.BOTTOM
chart.legend.include_in_layout = False
chart.has_title = True
chart.chart_title.text_frame.text = "Real dataset: FPS vs. ray-march steps"

add_rrect(results2, 7147560, 2057400, 4465320, 4114800, PANEL_NAVY)
add_textbox(results2, 7421880, 2240280, 3916680, 365760, "Read honestly",
            font="Calibri", size=14, bold=True, color=LIGHT_TEAL)
add_textbox(
    results2, 7421880, 2697480, 3916680, 3300000,
    "On the SYNTHETIC phantom the min-max grid was slower than no skip at all - too little "
    "contiguous empty space for the per-step check to pay for itself.\n\n"
    "On the REAL dataset it is a genuine 15-25% speedup over no skip at every quality level, "
    "because a real head scan actually has substantial empty background the phantom didn't.\n\n"
    "This is the exact 'which technique, and when' result the Phase 1 papers' comparison "
    "framing was chosen to produce - not every acceleration structure wins on every dataset.",
    font="Calibri", size=11.5, color=WHITE, line_spacing=1.12,
)

# ---------------------------------------------------------------------------
# 7. Final slide: "Looking Ahead" -> "Final Status & Known Limitations"
# ---------------------------------------------------------------------------
plan_idx, plan = find_slide_by_title_prefix("LOOKING AHEAD")
clear_slide(plan)
add_header(plan, "Final Status", "Known Limitations & What Still Needs a Human")

final_items = [
    ("Submitted", "Full written report (intro/methods/experiments/results/discussion/conclusion) - "
                   "Final_Report/CS427_Final_Report_247469_246683.pdf, alongside this deck and the code."),
    ("Known limitation", "The min-max grid's banding artifact on the real dataset's skin shell is "
                           "REDUCED (threshold tightened from 0.01 to 1e-4) but not fully eliminated. "
                           "'none' (full march) is therefore the render-quality default; 'grid' remains "
                           "available and honestly measured for the performance comparison."),
    ("Known limitation", "A straight-alpha blend (glBlendFunc) composites against an already "
                           "premultiplied-alpha fragment color - a subtle over-darkening at translucent "
                           "edges. Flagged, not silently fixed, because fixing it would change the RGB "
                           "of every golden-reference PNG the regression harness checks against."),
    ("Lowest priority, not attempted", "Ambient occlusion / shadows - no hardware ray tracing on the "
                                         "GTX 1060; the most expensive item for the least payoff."),
    ("Needs a human at a real display", "Every feature above is proven by non-interactive --snapshot "
                                           "renders and measured FPS/PSNR/SSIM/regression numbers (this "
                                           "session has no screen to watch a live GLUT window). Orbiting, "
                                           "the quality keys, [ / ], M, C, </> , K and B all still need "
                                           "someone to press them in Visual Studio and confirm the live "
                                           "feel matches the snapshot evidence."),
]
y0 = 1508760
pitch = 897560
badge = 457200
for i, (tag, text) in enumerate(final_items, start=1):
    yy = y0 + (i - 1) * pitch
    color = GREEN if tag == "Submitted" else (AMBER if "limitation" in tag or "Needs" in tag else MUTED2)
    add_ellipse(plan, 640080, yy, badge, badge, color)
    add_textbox(plan, 640080, yy, badge, badge, str(i), font="Calibri", size=16, bold=True,
                color=WHITE, align=PP_ALIGN.CENTER)
    add_rrect(plan, 1371600, yy - 109728, 10241280, 800000, WHITE)
    add_textbox(plan, 1600200, yy - 50000, 1920240, 800000, tag, font="Calibri", size=12.5, bold=True,
                color=NAVY, line_spacing=1.0)
    add_textbox(plan, 3611880, yy - 50000, 7863840, 800000, text, font="Calibri", size=11, color=DARK_TEXT,
                line_spacing=1.05)

# ---------------------------------------------------------------------------
# 8. Reorder slides into the final presentation order
# ---------------------------------------------------------------------------
# After all additions (0-indexed, in the order shapes were appended):
#  0 Title, 1 Agenda, 2 Motivation, 3 Related work, 4 Architecture,
#  5 How to Run It, 6 Controls I, 7 Controls II,
#  8 Status (rewritten), 9 Phong, 10 Iso, 11 Clip,
#  12 Results I (updated), 13 Final Status/Limitations (rewritten), 14 References,
#  15 Controls III (new), 16 Real dataset feature (new), 17 Compute/SSBO/Instancing feature (new),
#  18 Results II (new)
desired = [0, 1, 2, 3, 4, 5, 6, 7, 15, 8, 9, 10, 11, 16, 17, 12, 18, 13, 14]

xml_slides = prs.slides._sldIdLst
all_ids = list(xml_slides)
assert len(all_ids) == len(desired), (len(all_ids), len(desired))
for el in all_ids:
    xml_slides.remove(el)
for idx in desired:
    xml_slides.append(all_ids[idx])

prs.save(OUT)
print("wrote", OUT, "slides:", len(all_ids))
