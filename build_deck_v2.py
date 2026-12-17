"""
CS427 VolumeRenderer deck update (2026-12-02).
Extends VolumeRenderer_Checkpoint_Presentation.pptx with:
  - How to run it
  - Complete controls reference (2 slides: camera/quality/TF, iso-surface/clip - new)
  - Honest status slide updated with iso-surface + clipping plane rows
  - New feature slides for iso-surface mode and clipping plane (Phong-slide template)
  - Rewritten "what's next" plan reflecting the prioritized improvement ideas
Writes a new versioned file; does not touch the original.
"""
import copy
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

SRC = "VolumeRenderer_Checkpoint_Presentation.pptx"
OUT = "VolumeRenderer_Checkpoint_Presentation_v2.pptx"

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
    """Rewrite a textbox's first run, keeping its formatting."""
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


def move_slide(prs, old_index, new_index):
    xml_slides = prs.slides._sldIdLst
    slides = list(xml_slides)
    xml_slides.remove(slides[old_index])
    xml_slides.insert(new_index, slides[old_index])


# ---------------------------------------------------------------------------
# 1. Agenda slide (index 1): expand to 10 items
# ---------------------------------------------------------------------------
agenda = prs.slides[1]
# remove old numbered rows (keep header + divider)
for shp in list(agenda.shapes):
    if shp.has_text_frame and shp.text_frame.text not in ("CHECKPOINT AGENDA", "What's In This Presentation"):
        shp._element.getparent().remove(shp._element)
    elif shp.shape_type == 1:
        try:
            prst = shp._element.spPr.find(qn('a:prstGeom')).get('prst')
        except Exception:
            prst = None
        if prst == "line":
            pass  # keep divider
        elif shp.has_text_frame:
            pass
        else:
            shp._element.getparent().remove(shp._element)

agenda_items = [
    "The problem & why Volume Rendering",
    "Related work - 5 surveyed papers (Phase 1)",
    "Architecture & math model",
    "How to run it",
    "Complete controls reference - every key, what it does",
    "Where we actually are today (honest status)",
    "New this checkpoint: Phong shading, iso-surface mode, clipping plane",
    "Real measured results so far",
    "Prioritized plan to Week 13",
]
y = 1554480
pitch = 571500
circ = 411480
for i, item in enumerate(agenda_items, start=1):
    add_ellipse(agenda, 640080, y, circ, circ, TEAL)
    add_textbox(agenda, 640080, y, circ, circ, str(i), font="Calibri", size=16, bold=True,
                color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(agenda, 1371600, y - 45720, 9601200, 457200, item,
                font="Calibri", size=19, bold=False, color="16232B")
    y += pitch

# ---------------------------------------------------------------------------
# 2. New slide: How to Run It  (insert after Architecture = index 4)
# ---------------------------------------------------------------------------
s_run = add_slide()
add_header(s_run, "Running the Program", "How to Run It")

add_rrect(s_run, 548640, 1508760, 5394960, 4572000, WHITE)
add_textbox(s_run, 822960, 1737360, 4846320, 411480, "Preferred: Visual Studio",
            font="Calibri", size=17, bold=True, color=NAVY)
add_textbox(
    s_run, 822960, 2194560, 4846320, 3700000,
    "1.  Open VolumeRenderer.sln in Visual Studio 2022.\n"
    "2.  Set configuration to Debug or Release, platform x64.\n"
    "3.  Press F5 (or Ctrl+F5).\n\n"
    "Visual Studio's default working directory is the project "
    "folder, so vshader.glsl / fshader.glsl are found automatically.",
    font="Calibri", size=13.5, color=DARK_TEXT, line_spacing=1.15)

add_rrect(s_run, 6217920, 1508760, 5394960, 4572000, PANEL_NAVY)
add_textbox(s_run, 6492240, 1737360, 4846320, 411480, "Alternative: run the .exe directly",
            font="Calibri", size=17, bold=True, color=LIGHT_TEAL)
add_textbox(
    s_run, 6492240, 2194560, 4846320, 2000000,
    "x64\\Debug\\VolumeRenderer.exe or x64\\Release\\VolumeRenderer.exe - "
    "both folders already carry freeglut.dll, glew32.dll and copies of "
    "the two .glsl shader files, so double-clicking also works.",
    font="Calibri", size=13.5, color=WHITE, line_spacing=1.15)
add_textbox(
    s_run, 6492240, 4297680, 4846320, 1554480,
    "What you should see: a dark window; after ~6s the automatic "
    "FPS benchmark finishes, then left-drag orbits the phantom, "
    "1-4 changes quality, and the new keys (next slides) take over "
    "from there.",
    font="Calibri", size=12.5, color=LIGHT_TEAL, line_spacing=1.15)

add_textbox(
    s_run, 548640, 6273672, 11064240, 400000,
    "If you see a black window or nothing at all, that is exactly the thing we could not verify "
    "remotely - tell us precisely what you see so it can be diagnosed.",
    font="Calibri", size=11, color=MUTED)

# ---------------------------------------------------------------------------
# 3 & 4. Controls reference slides
# ---------------------------------------------------------------------------

def controls_slide(category, title, rows, note=None):
    s = add_slide()
    add_header(s, category, title)
    y0 = 1508760
    row_h = 585216 if len(rows) <= 7 else 500000
    gap = 45720
    pitch = row_h + gap
    badge_w = 1234440
    for i, (key, desc) in enumerate(rows):
        yy = y0 + i * pitch
        add_rrect(s, 548640, yy, 11064240, row_h, WHITE)
        add_rrect(s, 685800, yy + (row_h - 365760) // 2, badge_w, 365760, TEAL)
        add_textbox(s, 685800, yy + (row_h - 365760) // 2, badge_w, 365760, key,
                    font="Courier New", size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s, 2194560, yy, 9144000, row_h, desc,
                    font="Calibri", size=12.5, color=DARK_TEXT, line_spacing=1.05)
    if note:
        add_textbox(s, 548640, y0 + len(rows) * pitch + 45720, 11064240, 365760, note,
                    font="Calibri", size=10.5, color=MUTED)
    return s


controls_1 = controls_slide(
    "Complete Controls Reference I",
    "Camera, Quality & Transfer Function",
    [
        ("Left-drag", "Orbit the camera around the phantom (changes azimuth/elevation)."),
        ("Wheel / + / -", "Zoom in (+) or out (-); same effect as the mouse wheel."),
        ("1 / 2 / 3 / 4", "Ray-march quality presets: 32 / 64 / 128 / 256 steps per pixel - higher "
                            "numbers look smoother but cost more FPS (see the measured FPS table)."),
        ("[ / ]", "Live transfer-function shift (uTFShift): slides every density breakpoint left/right "
                    "to reveal denser or sparser structure without recompiling. Confirmed by pixel-diff: "
                    "44% of pixels changed between tfShift=-0.15 and +0.15."),
        ("ESC", "Quit the application."),
        ("(startup)", "The first ~6 seconds run an automatic FPS benchmark across all 4 quality presets "
                        "and log the real numbers to fps_benchmark_results.csv - no input needed."),
    ],
    note="All of the above existed before today. The two new control groups (iso-surface mode, "
         "clipping plane) are on the next slide.",
)

controls_2 = controls_slide(
    "Complete Controls Reference II - New This Checkpoint",
    "Iso-Surface Mode & Clipping Plane",
    [
        ("M", "Toggles render mode: DVR (translucent, the default) <-> iso-surface (a single solid, "
               "fully opaque surface at the current threshold). A genuinely different rendering "
               "algorithm, not a recolor - confirmed 43.1% of pixels differ from the DVR baseline."),
        ("; / '", "Lowers / raises the iso-surface threshold (uIsoValue, step 0.03, range [0,1]). "
                   "Only has a visible effect while in iso-surface mode (key M)."),
        ("C", "Toggles the clipping plane on/off. While on, everything on one side of a fixed +X "
               "plane is cut away from the ray march in BOTH render modes, exposing the phantom's "
               "concentric shell structure - confirmed 36.0% of pixels differ from the unclipped render."),
        ("< , / > .", "Slides the clipping plane's offset along its normal (step 0.05, range [-1,1]) "
                        "while it is enabled - lets you sweep the cross-section through the volume."),
    ],
    note="Both toggles are proven non-interactively with --snapshot --snapshot-mode=iso / --snapshot-clip "
         "(see README.md); the live keys themselves still need a human at a real display to confirm, like "
         "orbit and the TF-shift keys before them.",
)

# ---------------------------------------------------------------------------
# 5. Honest status slide: add iso-surface + clipping plane rows
# ---------------------------------------------------------------------------
status = prs.slides[5]  # "Honest Implementation Status" (0-indexed, currently slide 6)
# Collect current rows by reading existing white row rects + pill + two texts, in y-order.
rows_data = []
shapes = list(status.shapes)
row_rects = [s for s in shapes if s.shape_type == 1 and s.width == Emu(11064240) and s.height == Emu(457200)]
row_rects.sort(key=lambda s: s.top)
for rect in row_rects:
    y = rect.top
    pill_rect = next((s for s in shapes if s.shape_type == 1 and s.top == y and s.width == Emu(2011680)), None)
    pill_text = next((s for s in shapes if s.has_text_frame and s.top == y and s.width == Emu(2011680)), None)
    label = next((s for s in shapes if s.has_text_frame and s.top == y and s.left == Emu(685800)), None)
    rows_data.append({
        "label": label.text_frame.text if label else "",
        "status": pill_text.text_frame.text if pill_text else "DONE",
        "ok": (pill_text.text_frame.text if pill_text else "DONE") == "DONE",
    })

caption = find_by_text_prefix(status, '“Done”')
clear_slide(status)
add_header(status, "Where We Actually Are - Week 10", "Honest Implementation Status")

# insert the two new rows right before the single "NOT YET" row (real dataset),
# so the list still reads: everything done, then the one deliberately-deferred item.
new_rows = [
    {"label": "Iso-surface rendering mode - confirmed via snapshot pixel-diff (43.1% differ from DVR)", "ok": True},
    {"label": "Clipping plane - confirmed via snapshot pixel-diff (36.0% differ from unclipped render)", "ok": True},
]
insert_at = next((i for i, r in enumerate(rows_data) if not r["ok"]), len(rows_data))
rows_data = rows_data[:insert_at] + new_rows + rows_data[insert_at:]

n = len(rows_data)
top0 = 1463040
avail_bottom = 6500000  # leave room for the caption line below
pitch = (avail_bottom - top0) // n
row_h = min(457200, pitch - 60000)
pill_w, pill_h = 2011680, 310896

for i, row in enumerate(rows_data):
    yy = top0 + i * pitch
    add_rrect(status, 548640, yy, 11064240, row_h, WHITE)
    pill_color = GREEN if row["ok"] else RED
    pill_label = "DONE" if row["ok"] else "NOT YET"
    pill_y = yy + (row_h - pill_h) // 2
    add_rrect(status, 9464040, pill_y, pill_w, pill_h, pill_color)
    add_textbox(status, 9464040, pill_y, pill_w, pill_h, pill_label,
                font="Calibri", size=10, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(status, 685800, yy, 8732520, row_h, row["label"],
                font="Calibri", size=13, color=DARK_TEXT)

add_textbox(
    status, 548640, avail_bottom + 10000, 11064240, 250000,
    "“Done” = actually built, run, and verified here (compiled + measured/snapshotted). "
    "The one remaining item is deliberately deferred to Phase 3.",
    font="Calibri", size=10.5, color=MUTED)

# ---------------------------------------------------------------------------
# 6. New feature slides: Iso-Surface Mode, Clipping Plane (Phong-slide template)
# ---------------------------------------------------------------------------

def feature_slide(category, title, image_path, panel_title, bullets):
    s = add_slide()
    add_header(s, category, title)
    s.shapes.add_picture(image_path, Emu(548640), Emu(1463040), height=Emu(4480560))
    add_rrect(s, 6492240, 1463040, 5120640, 4480560, PANEL_NAVY)
    add_textbox(s, 6766560, 1645920, 4572000, 365760, panel_title,
                font="Calibri", size=14, bold=True, color=LIGHT_TEAL)
    y = 2148840
    for b in bullets:
        add_textbox(s, 6766560, y, 4572000, 900000, b, font="Calibri", size=11.5, color=WHITE,
                    line_spacing=1.1)
        y += 914400
    return s


feature_slide(
    "New This Checkpoint",
    "Iso-Surface Mode - Confirmed by a Real Rendered Frame",
    "VolumeRenderer/confirmed_render_iso.png",
    "What changed",
    [
        "uRenderMode=1 walks the march looking for the first place density crosses uIsoValue, "
        "linearly refines the crossing point, shades it once with the existing Phong lighting, "
        "and writes it fully opaque - stopping the march there.",
        "A solid, continuously shaded blob with visible bumpy structure (the value-noise term "
        "creating a genuinely non-spherical surface) - not the DVR composite recolored.",
        "271,392 / 630,000 pixels (43.1%) differ from the DVR baseline by more than 15/255, "
        "mean abs diff 21.58 - a real, substantial, non-cosmetic difference.",
        "Toggled live with key M; proven non-interactively with --snapshot --snapshot-mode=iso.",
    ],
)

feature_slide(
    "New This Checkpoint",
    "Clipping Plane - Confirmed by a Real Rendered Frame",
    "VolumeRenderer/confirmed_render_clip.png",
    "What changed",
    [
        "A half-space test dot(p, uClipNormal) <= uClipOffset tightens [tNear, tFar] before the "
        "march, in BOTH render modes - a single fixed +X plane is enough to prove the mechanism.",
        "The phantom is visibly cross-sectioned down the middle, exposing the concentric shell "
        "structure that DVR normally hides under surface opacity.",
        "226,753 / 630,000 pixels (36.0%) differ from the unclipped baseline, mean abs diff 20.00. "
        "Also confirmed composing with iso mode: 165,104 / 630,000 (26.2%) differ from the "
        "unclipped iso render - the clip is not a DVR-only special case.",
        "Toggles with C; slides live with < / >; proven non-interactively with --snapshot --snapshot-clip.",
    ],
)

# ---------------------------------------------------------------------------
# 7. Rewrite "What's Next" plan with the prioritized improvement ideas
# ---------------------------------------------------------------------------
plan = prs.slides[8]  # currently "Remaining Plan to Week 13" (0-indexed 8, before reorder)
clear_slide(plan)
add_header(plan, "Looking Ahead", "Prioritized Plan to Week 13")

plan_items = [
    ("High / Low effort", "Full written report (intro/methods/experiments/results/discussion/conclusion) "
                            "and the final presentation - mandatory for submission, start now so it is not "
                            "rushed in the last week."),
    ("High / Medium effort", "Second acceleration structure for the comparison the Phase 1 papers were "
                               "chosen around: a min-max mip grid (or distance map) alongside the current "
                               "analytic-sphere empty-space skip, so the report can show “none vs. "
                               "min-max grid vs. distance map” as originally planned, not just "
                               "“with vs. without”."),
    ("Medium / Low effort", "SSIM alongside the already-measured PSNR (21.06 dB) - scikit-image is not "
                              "installed here; either install it or implement a small windowed SSIM "
                              "directly, since the report needs more than one quality metric."),
    ("Medium / Medium-High risk", "Swap the procedural phantom for a real, credited, open CT/MRI dataset "
                                    "(e.g. klacansky.com/open-scivis-datasets) - genuinely raises the "
                                    "demo's credibility, but the licence + exact byte layout must be "
                                    "verified before trusting a loader; keep the phantom as a fallback."),
    ("Low / Low effort", "A tiny regression harness around the existing --snapshot / pixel-diff pattern "
                           "(a script that re-runs all the --snapshot-mode/--snapshot-clip/--snapshot-tf "
                           "combinations and flags any output that drifts from last-known-good) - cheap "
                           "insurance against a future change silently breaking a feature."),
    ("Optional / High effort", "Ambient occlusion or shadows as an extra: nice on a report screenshot, but "
                                 "expensive on a GTX 1060 with no hardware ray tracing - only if everything "
                                 "above is done with time to spare."),
]
y0 = 1508760
pitch = 897560
badge = 457200
for i, (tag, text) in enumerate(plan_items, start=1):
    yy = y0 + (i - 1) * pitch
    add_ellipse(plan, 640080, yy, badge, badge, TEAL)
    add_textbox(plan, 640080, yy, badge, badge, str(i), font="Calibri", size=16, bold=True,
                color=WHITE, align=PP_ALIGN.CENTER)
    add_rrect(plan, 1371600, yy - 109728, 10241280, 800000, WHITE)
    add_textbox(plan, 1600200, yy - 50000, 1920240, 800000, tag, font="Calibri", size=13, bold=True,
                color=NAVY, line_spacing=1.0)
    add_textbox(plan, 3611880, yy - 50000, 7863840, 800000, text, font="Calibri", size=12, color=DARK_TEXT,
                line_spacing=1.08)

# ---------------------------------------------------------------------------
# 8. Reorder slides into the final presentation order
# ---------------------------------------------------------------------------
# Current slide order after additions (0-indexed, before reorder):
#  0 Title
#  1 Agenda
#  2 Motivation
#  3 Related work
#  4 Architecture
#  5 Honest Status (updated)
#  6 Phong feature
#  7 Measured results
#  8 Plan (rewritten)
#  9 References
# 10 How to Run It            (new, appended)
# 11 Controls I
# 12 Controls II
# 13 Iso-surface feature (new)
# 14 Clipping plane feature (new)
#
# Desired order:
#  Title, Agenda, Motivation, Related work, Architecture,
#  How to Run It, Controls I, Controls II,
#  Honest Status, Phong feature, Iso-surface feature, Clipping plane feature,
#  Measured results, Plan, References

desired = [0, 1, 2, 3, 4, 10, 11, 12, 5, 6, 13, 14, 7, 8, 9]

xml_slides = prs.slides._sldIdLst
all_ids = list(xml_slides)
for el in all_ids:
    xml_slides.remove(el)
for idx in desired:
    xml_slides.append(all_ids[idx])

prs.save(OUT)
print("wrote", OUT, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
