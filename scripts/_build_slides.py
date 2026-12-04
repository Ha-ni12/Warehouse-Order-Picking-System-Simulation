"""Generate the SENG 331 Project 5 presentation deck (PowerPoint).

Run with the SYSTEM python that has python-pptx:
    python scripts/_build_slides.py

Produces: presentation/Warehouse_Order_Picking_Presentation.pptx
Every number is taken from results/summary.md (30 replications); images come
from the committed plots. Speaker notes are added to each slide.
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "presentation"
OUT_DIR.mkdir(exist_ok=True)
OUT = OUT_DIR / "Warehouse_Order_Picking_Presentation.pptx"

# Palette (matches the project's stage colours)
INK = RGBColor(0x0B, 0x0B, 0x0B)
INK2 = RGBColor(0x52, 0x51, 0x4E)
PICK = RGBColor(0x1B, 0xAF, 0x7A)
PACK = RGBColor(0x62, 0x50, 0xD6)
QC = RGBColor(0xEB, 0x68, 0x34)
ACCENT = RGBColor(0x2A, 0x78, 0xD6)
LIGHT = RGBColor(0xFC, 0xFC, 0xFB)
GRAY = RGBColor(0xE4, 0xE3, 0xDF)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = prs.slide_width, prs.slide_height


def _blank():
    return prs.slides.add_slide(BLANK)


def _bg(slide, color=LIGHT):
    from pptx.enum.shapes import MSO_SHAPE
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    bg.line.fill.background()
    bg.shadow.inherit = False
    # send to back
    slide.shapes._spTree.remove(bg._element)
    slide.shapes._spTree.insert(2, bg._element)
    return bg


def _text(slide, text, left, top, width, height, size=18, bold=False, color=INK,
          align=PP_ALIGN.LEFT, font="Segoe UI", anchor=MSO_ANCHOR.TOP, italic=False):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = font
    return tb


def _bullets(slide, items, left, top, width, height, size=17, color=INK, space=6):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    for i, (txt, lvl) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space)
        p.level = lvl
        r = p.add_run()
        r.text = ("• " if lvl == 0 else "– ") + txt
        r.font.size = Pt(size - 2 * lvl)
        r.font.color.rgb = color
        r.font.name = "Segoe UI"
        r.font.bold = (lvl == 0 and txt.endswith(":"))
    return tb


def _bar(slide, left, top, width, height, color, radius=False):
    from pptx.enum.shapes import MSO_SHAPE
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                 left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _pic(slide, path, left, top, width=None, height=None):
    if not Path(path).exists():
        return None
    return slide.shapes.add_picture(str(path), left, top, width=width, height=height)


def _notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def _header(slide, kicker, title, color=ACCENT):
    _bar(slide, 0, 0, Inches(0.16), SH, color)
    _text(slide, kicker.upper(), Inches(0.55), Inches(0.35), Inches(12), Inches(0.4),
          size=13, bold=True, color=color)
    _text(slide, title, Inches(0.55), Inches(0.7), Inches(12.2), Inches(0.9),
          size=30, bold=True, color=INK)


def _footer(slide, n):
    _text(slide, f"SENG 331 — Project 5: Warehouse Order Picking System",
          Inches(0.55), Inches(7.05), Inches(9), Inches(0.35), size=10, color=INK2)
    _text(slide, str(n), Inches(12.3), Inches(7.05), Inches(0.6), Inches(0.35),
          size=10, color=INK2, align=PP_ALIGN.RIGHT)


# ============================================================
# SLIDE 1 — Title
# ============================================================
s = _blank(); _bg(s, INK)
_bar(s, 0, Inches(2.55), SW, Inches(0.06), PICK)
_text(s, "SENG 331 — Modeling and Simulation", Inches(0.8), Inches(1.4), Inches(12),
      Inches(0.6), size=20, bold=True, color=RGBColor(0xC9, 0xC8, 0xC4))
_text(s, "Warehouse Order Picking System", Inches(0.8), Inches(2.75), Inches(12),
      Inches(1.0), size=46, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
_text(s, "A discrete-event simulation in Python + SimPy", Inches(0.8), Inches(3.9),
      Inches(12), Inches(0.6), size=24, color=RGBColor(0xC9, 0xC8, 0xC4))
_text(s, "Project 5  ·  SENG 331 — Fall 2026", Inches(0.8), Inches(4.75),
      Inches(12), Inches(0.5), size=18, color=PICK)
_text(s, "Danya Özdil  (240201900)   ·   Hani Saleh Ali Saad Al Shalal  (210204906)   ·   Sam Karimpour  (230201911)",
      Inches(0.8), Inches(5.35), Inches(12.2), Inches(0.6), size=16,
      color=RGBColor(0xC9, 0xC8, 0xC4))
_notes(s, "Greet the class. One sentence: we simulate a warehouse with three stages "
          "(picking, packing, QC) and study how adding pickers and changing demand affect "
          "cycle time and where the bottleneck is. Keep it to 20 seconds — get to the content. "
          "Group: Danya Özdil, Hani Saleh Ali Saad Al Shalal, Sam Karimpour.")

# ============================================================
# SLIDE 2 — The problem
# ============================================================
s = _blank(); _bg(s)
_header(s, "The system", "What we are simulating")
_items = [
    ("Every order follows one fixed route, in order:", 0),
    ("Picking:  4 workers", 1),
    ("Packing:  2 workers", 1),
    ("Quality control (QC):  1 inspector", 1),
    ("Each stage has one FIFO queue of identical workers.", 0),
    ("Demand is random; service times are random.", 0),
    ("Goal: measure performance and find the bottleneck.", 0),
]
_bullets(s, _items, Inches(0.7), Inches(1.9), Inches(6.6), Inches(4.5), size=18)

# Route diagram on the right
x = Inches(7.6)
for i, (lab, col) in enumerate([("PICK", PICK), ("PACK", PACK), ("QC", QC)]):
    _bar(s, x, Inches(2.4 + i * 1.25), Inches(4.9), Inches(0.9), col, radius=True)
    _text(s, lab, x, Inches(2.4 + i * 1.25), Inches(4.9), Inches(0.9), size=22,
          bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), align=PP_ALIGN.CENTER,
          anchor=MSO_ANCHOR.MIDDLE)
_text(s, "arrival", x - Inches(0.05), Inches(1.95), Inches(4.9), Inches(0.4),
      size=14, color=INK2, align=PP_ALIGN.CENTER)
_text(s, "departure", x - Inches(0.05), Inches(6.05), Inches(4.9), Inches(0.4),
      size=14, color=INK2, align=PP_ALIGN.CENTER)
_footer(s, 2)
_notes(s, "This is the whole model. Three single-queue stations in series, FIFO, identical "
          "workers. Orders arrive randomly and must pass picking -> packing -> QC. Say it's a "
          "tandem queueing network with finite shift. Emphasise it's exactly the Project 5 brief.")

# ============================================================
# SLIDE 3 — Input parameters
# ============================================================
s = _blank(); _bg(s)
_header(s, "Inputs (from the brief)", "Distributions and parameters", PACK)
_items = [
    ("Arrivals:  exponential, mean = 2 min  (30 orders/hour)", 0),
    ("Picking:  Normal(8, 2) minutes", 0),
    ("Packing:  Uniform(3, 5) minutes", 0),
    ("QC:  constant 2 minutes", 0),
    ("Shift:  arrivals accepted for 480 min, then drain (overtime reported)", 0),
    ("Replications:  30 independent runs per scenario", 0),
]
_bullets(s, _items, Inches(0.7), Inches(1.95), Inches(12), Inches(3.5), size=18)
_bar(s, Inches(0.7), Inches(5.4), Inches(11.9), Inches(1.1), GRAY, radius=True)
_text(s, "Factors we vary:   Pickers ∈ {3, 4, 5}   ×   mean interarrival ∈ {2, 1.5} min   →   6 scenarios",
      Inches(0.95), Inches(5.4), Inches(11.5), Inches(1.1), size=17, bold=True, color=INK,
      anchor=MSO_ANCHOR.MIDDLE)
_footer(s, 3)
_notes(s, "Read the four distributions. Stress: these are the brief's numbers, not ours. The only "
          "extra assumptions are the 480-min shift and 30 replications (we explain why 30 later). "
          "The two factors create a 3 x 2 = 6-scenario factorial experiment.")

# ============================================================
# SLIDE 4 — Event graph (image)
# ============================================================
s = _blank(); _bg(s)
_header(s, "Requirement 1", "Event graph", PICK)
_pic(s, "event_graph.png", Inches(1.4), Inches(1.85), width=Inches(10.5))
_notes(s, "Point at the event graph. Nodes = events (arrive, start, end, depart). Edge labels = "
          "the delay (Exp, Normal, Uniform, constant) and the condition (a worker is free / a "
          "queue is non-empty). Q = orders waiting, B = busy workers. External arrivals stop at "
          "480 min. This is the model we implemented.")

# ============================================================
# SLIDE 5 — SimPy implementation
# ============================================================
s = _blank(); _bg(s)
_header(s, "Requirement 2", "SimPy implementation", PICK)
_items = [
    ("simpy.Environment  — the simulation clock", 0),
    ("simpy.Resource(capacity=n)  — each station's pool of workers", 0),
    ("env.process()  — one process per order, plus the arrival process", 0),
    ("env.timeout(service_time)  — advance time by the service duration", 0),
    ("with resource.request() as req:  yield req  — FIFO wait for a worker", 0),
    ("Event log  →  every state change (arrive/start/end/depart)", 0),
    ("The single source of truth: analysis and 3D viewer both read the log.", 0),
]
_bullets(s, _items, Inches(0.7), Inches(2.0), Inches(12), Inches(4.3), size=18)
_footer(s, 5)
_notes(s, "Don't read every line. Say: each order is a SimPy process that walks the three "
          "stations; at each station it requests a worker (Resource), waits FIFO, serves for its "
          "random service time, releases the worker. Every event is logged. 191 automated tests "
          "check the model (hand-calculated case, invariants, reproducibility).")

# ============================================================
# SLIDE 6 — The six metrics / outputs
# ============================================================
s = _blank(); _bg(s)
_header(s, "Requirement: outputs", "The six required performance metrics", PACK)
_items = [
    ("Average delay in each queue (picking, packing, QC)", 0),
    ("Average time in the system  (cycle time)", 0),
    ("Time-average number in each queue", 0),
    ("Time-average number of orders in the system", 0),
    ("Server utilization at each stage", 0),
    ("B(t) and Q(t) plots: busy servers and queue length over time", 0),
]
_bullets(s, _items, Inches(0.7), Inches(2.0), Inches(12), Inches(4.3), size=19)
_footer(s, 6)
_notes(s, "These are the six things the brief demands. All six are computed from the event log. "
          "B(t) = number of busy servers over time; Q(t) = number of orders waiting over time. "
          "Mention we also report a direct time-average in-system count, not just a derived one.")

# ============================================================
# SLIDE 7 — B(t) and Q(t) example (images)
# ============================================================
s = _blank(); _bg(s)
_header(s, "Requirement: plots", "B(t) utilization and Q(t) queue, per station", PACK)
_pic(s, "results/plots/timeseries/B_t_picking.png", Inches(0.4), Inches(1.75), width=Inches(6.2))
_pic(s, "results/plots/timeseries/Q_t_picking.png", Inches(6.75), Inches(1.75), width=Inches(6.2))
_text(s, "Picking station, baseline run (4 pickers, seed 331001). B(t) shows the 4 pickers "
         "saturating; Q(t) shows the picking queue building during the shift.",
      Inches(0.55), Inches(5.55), Inches(12), Inches(1), size=14, color=INK2)
_footer(s, 7)
_notes(s, "Left: B(t) for picking — busy workers over time, capacity line at 4. Right: Q(t) — "
          "orders waiting over time. Both are one replication; the conclusions use 30. The same "
          "two plots exist for packing and QC in results/plots/timeseries/.")

# ============================================================
# SLIDE 8 — Experiment design + statistics
# ============================================================
s = _blank(); _bg(s)
_header(s, "Statistical design", "Replications, confidence intervals, and β", ACCENT)
_items = [
    ("6 scenarios × 30 independent replications = 180 runs", 0),
    ("Common random numbers: same seed in every scenario → paired comparisons", 0),
    ("95% Student-t confidence interval for the average delay in every queue", 0),
    ("Required replications for an error margin β:", 1),
    ("n* = ⌈ ( t · s / β )² ⌉  iterated to a fixed point   (Law & Kelton)", 2),
    ("β set to 10% of the mean, per metric", 2),
    ("Paired differences (3→4, 4→5, 3→5 pickers) with their own narrow CIs", 0),
]
_bullets(s, _items, Inches(0.7), Inches(1.95), Inches(12), Inches(4.5), size=17)
_footer(s, 8)
_notes(s, "This is the statistics the brief asks for. 30 reps is the pilot. We compute the CI from "
          "the 30 replication values (never pool individual orders — they're correlated). We then "
          "compute n*, the count needed to reach a target half-width β, using the standard "
          "iterative t-formula. Common random numbers make the 3/4/5-picker comparison paired, so "
          "differences are far more precise than the individual intervals suggest.")

# ============================================================
# SLIDE 9 — Capacity check / why there are queues
# ============================================================
s = _blank(); _bg(s)
_header(s, "Interpretation", "Capacity check — why queues form even at baseline", ACCENT)
_items = [
    ("Capacity = workers × 60 / mean service time", 0),
    ("Picking: 4 × 60/8 = 30/h     Packing: 2 × 60/4 = 30/h     QC: 1 × 60/2 = 30/h", 0),
    ("Baseline demand = 30/h → offered load ρ = 1 at all three stages", 0),
    ("At ρ = 1 queues still build because arrivals and service are random", 0),
    ("At 40/h every stage is overloaded (ρ = 1.33) unless it gets more staff", 0),
    ("So results describe ONE 8-hour shift starting empty — not steady state.", 0),
]
_bullets(s, _items, Inches(0.7), Inches(1.95), Inches(12), Inches(4.4), size=17)
_footer(s, 9)
_notes(s, "Key insight to pre-empt the obvious question 'why is the 4-picker baseline queueing if "
          "capacity = demand?'. Because ρ=1 with randomness means queues grow. This is also why "
          "we must state results are for one finite shift, not long-run averages — honest and "
          "correct.")

# ============================================================
# SLIDE 10 — Results table (cycle time)
# ============================================================
s = _blank(); _bg(s)
_header(s, "Results (30 replications)", "Cycle time and waiting by scenario", ACCENT)
rows = [
    ["Scenario", "Cycle time", "Wait pick", "Wait pack", "Wait QC"],
    ["3 pickers, 30/h", "91.44 ± 7.51", "76.66", "0.41", "0.40"],
    ["4 pickers, 30/h (base)", "31.79 ± 3.37", "13.25", "3.25", "1.32"],
    ["5 pickers, 30/h", "29.76 ± 3.22", "2.27", "11.62", "1.90"],
    ["3 pickers, 40/h", "194.30 ± 9.21", "179.51", "0.41", "0.39"],
    ["4 pickers, 40/h", "98.45 ± 6.34", "76.91", "5.40", "2.15"],
    ["5 pickers, 40/h", "95.28 ± 6.16", "21.29", "56.93", "3.08"],
]
tb = s.shapes.add_table(len(rows), len(rows[0]), Inches(0.7), Inches(1.95),
                        Inches(11.9), Inches(3.6)).table
widths = [Inches(3.5), Inches(2.1), Inches(2.1), Inches(2.1), Inches(2.1)]
for j, w in enumerate(widths):
    tb.columns[j].width = w
for i, row in enumerate(rows):
    for j, val in enumerate(row):
        cell = tb.cell(i, j)
        cell.text = val
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
        for run in p.runs:
            run.font.size = Pt(15 if i else 15)
            run.font.bold = (i == 0)
            run.font.name = "Segoe UI"
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else INK
        if i == 0:
            cell.fill.solid(); cell.fill.fore_color.rgb = ACCENT
        elif i % 2 == 0:
            cell.fill.solid(); cell.fill.fore_color.rgb = GRAY
_text(s, "Times in minutes; ± is the 95% half-width on the mean cycle time. Highlight: 4th picker "
         "cuts cycle time ~60 min at 30/h; the 5th picker barely helps (the wait moves to packing).",
      Inches(0.7), Inches(5.8), Inches(11.9), Inches(0.9), size=13, color=INK2)
_footer(s, 10)
_notes(s, "Walk one row: baseline 4 pickers 31.8 min cycle. 3 pickers 91.4 (starved picking). "
          "5 pickers 29.8 — almost no gain despite a huge drop in picking wait, because packing "
          "wait rose. At 40/h everything is far worse because ρ>1. This table is the heart of the "
          "story.")

# ============================================================
# SLIDE 11 — The bottleneck story (key finding)
# ============================================================
s = _blank(); _bg(s)
_header(s, "Key finding", "Adding a picker moves the bottleneck", QC)
_items = [
    ("3 → 4 pickers (30/h): picking was the bottleneck.  Cycle time −59.7 min  [−64.6, −54.7]", 0),
    ("4 → 5 pickers (30/h):", 0),
    ("picking wait −11.0 min   but   packing wait +8.4 min", 1),
    ("cycle time only −2.0 min  [−2.5, −1.6] — statistically real but small", 1),
    ("4 → 5 pickers (40/h):  picking wait −55.6, packing wait +51.5, cycle time −3.2", 0),
    ("Conclusion: a shorter picking queue ≠ a shorter cycle time. The line moves to packing.", 0),
]
_bullets(s, _items, Inches(0.7), Inches(1.95), Inches(12), Inches(4.4), size=17)
_footer(s, 11)
_notes(s, "This is the takeaway. Adding pickers helps only while picking is the constraint. Past "
          "that, the 5th picker just relocates the queue to packing. QC is never the bottleneck — "
          "it has the same 30/h capacity and constant service, so its queue stays short. The "
          "paired CIs prove the small 4->5 gain is real, even though the individual 95% intervals "
          "overlap.")

# ============================================================
# SLIDE 12 — 3D animation (bonus)
# ============================================================
s = _blank(); _bg(s, INK)
_text(s, "BONUS  ·  +10%", Inches(0.8), Inches(0.6), Inches(12), Inches(0.5),
      size=16, bold=True, color=PICK)
_text(s, "3D animation of the simulation", Inches(0.8), Inches(1.0), Inches(12), Inches(0.8),
      size=34, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
_pic(s, "docs/media/viewer-baseline.png", Inches(0.8), Inches(2.0), width=Inches(8.4))
_text(s, "• React + Three.js viewer replays the real Python event log\n"
         "• No random numbers in the animation — it is the logged events, drawn\n"
         "• Play / step / inspect any order; switch scenarios live\n"
         "• Works offline (production build)",
      Inches(9.4), Inches(2.2), Inches(3.5), Inches(3.5), size=14,
      color=RGBColor(0xC9, 0xC8, 0xC4))
_notes(s, "Switch to the live demo here if you have the viewer running. The point: the animation "
          "does not simulate anything; it replays the exact event log the simulation produced, so "
          "the picture can never disagree with the numbers. Press Space to play, click a box to "
          "inspect an order.")

# ============================================================
# SLIDE 13 — Limitations & conclusions
# ============================================================
s = _blank(); _bg(s)
_header(s, "Wrap-up", "Limitations and conclusions", PICK)
_text(s, "Limitations", Inches(0.7), Inches(1.85), Inches(6), Inches(0.5),
      size=18, bold=True, color=INK)
_bullets(s, [
    ("One 8-hour shift, starts empty, no warm-up", 0),
    ("Scenarios at ρ ≥ 1 have no steady state (finite-shift results)", 0),
    ("No travel time, batching, breaks, or failures", 0),
    ("Normal(8,2) truncated at zero (negligible: 0 rejected draws)", 0),
], Inches(0.7), Inches(2.4), Inches(6), Inches(3.5), size=14)

_text(s, "Conclusions", Inches(6.9), Inches(1.85), Inches(6), Inches(0.5),
      size=18, bold=True, color=INK)
_bullets(s, [
    ("4th picker is the high-value hire; 5th mostly moves the queue", 0),
    ("Packing becomes the next constraint", 0),
    ("QC is never the bottleneck despite one worker", 0),
    ("Model is validated: 191 tests, Little's Law holds", 0),
], Inches(6.9), Inches(2.4), Inches(6), Inches(3.5), size=14)
_footer(s, 13)
_notes(s, "Be honest about limitations — graders reward it. Then close with the four conclusions. "
          "Offer to take questions.")

# ============================================================
# SLIDE 14 — Likely Q&A (for you, the presenter)
# ============================================================
s = _blank(); _bg(s, INK)
_text(s, "Prepare for these questions", Inches(0.8), Inches(0.55), Inches(12), Inches(0.7),
      size=30, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
qa = [
    ("Why queue at baseline if capacity = demand?", "ρ = 1 with randomness → queues grow; picking is the most variable stage."),
    ("Is 480 min from the brief?", "No — our assumption (one shift). Configurable: --window 600."),
    ("Why 30 replications?", "Pilot; orders within a run are correlated so we use replication-level means."),
    ("Overlapping CIs but significant difference?", "Paired by seed (common random numbers): the difference CI is narrow, [−2.5, −1.6]."),
    ("Why is QC never the bottleneck?", "Same 30/h capacity as packing and constant 2-min service → short queue."),
]
top = Inches(1.6)
for i, (q, a) in enumerate(qa):
    y = top + Inches(i * 1.05)
    _text(s, "Q:  " + q, Inches(0.8), y, Inches(12), Inches(0.4), size=16, bold=True, color=PICK)
    _text(s, "A:  " + a, Inches(1.1), y + Inches(0.38), Inches(11.8), Inches(0.5), size=13,
          color=RGBColor(0xC9, 0xC8, 0xC4))
_notes(s, "This slide is for YOU, not to show. Memorise the five answers. These are exactly the "
          "questions a grader asks. If you can answer all five fluently, the Q&A goes well.")

prs.save(OUT)
print(f"wrote {OUT} ({len(prs.slides.__iter__.__self__._sldIdLst)} slides)")
