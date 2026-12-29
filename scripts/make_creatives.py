"""Generate LinkedIn + Instagram creatives for the project.

All visuals are drawn with PIL using real application screenshots where
shown. No fabricated metrics — numbers come from actual solver runs on the
bundled sample datasets.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "screenshots" / "application"
LI = ROOT / "screenshots" / "linkedin"
IG = ROOT / "screenshots" / "instagram"
LI.mkdir(parents=True, exist_ok=True)
IG.mkdir(parents=True, exist_ok=True)

F = "C:/Windows/Fonts/"
FONT = lambda s: ImageFont.truetype(F + "arial.ttf", s)
FONTB = lambda s: ImageFont.truetype(F + "arialbd.ttf", s)

BG = (15, 20, 32)
PANEL = (23, 30, 46)
PANEL2 = (30, 39, 64)
BORDER = (42, 53, 80)
TEXT = (230, 234, 242)
MUTED = (139, 150, 173)
ACCENT = (79, 140, 255)
GREEN = (52, 211, 153)
RED = (248, 113, 113)
AMBER = (251, 191, 36)
PURPLE = (167, 139, 250)

TITLE = "TASK SCHEDULER OPTIMIZATION PLATFORM"
SUB = "DSA · Greedy · OR-Tools CP-SAT · FastAPI · React"


def canvas(w, h, bg=BG):
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    # subtle top accent bar
    d.rectangle([0, 0, w, 6], fill=ACCENT)
    return img, d


def header(d, w, title, sub, title_size=44, sub_size=22, y=54):
    d.text((64, y), title, font=FONTB(title_size), fill=TEXT)
    d.text((64, y + title_size + 14), sub, font=FONT(sub_size), fill=MUTED)


def footer(d, w, h, text=SUB):
    d.text((64, h - 52), text, font=FONT(18), fill=MUTED)
    d.text((w - 330, h - 52), "github.com · portfolio project",
           font=FONT(18), fill=MUTED)


def card(d, box, fill=PANEL, outline=BORDER, radius=12):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=1)


def wrap(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def text_block(d, xy, text, font, fill=TEXT, max_w=1000, leading=1.35):
    x, y = xy
    for line in wrap(d, text, font, max_w):
        d.text((x, y), line, font=font, fill=fill)
        y += font.size * leading
    return y


def bullet(d, xy, text, font, fill=TEXT, max_w=1000, dot=GREEN):
    x, y = xy
    d.ellipse([x, y + font.size * 0.35, x + 9, y + font.size * 0.35 + 9], fill=dot)
    return text_block(d, (x + 22, y), text, font, fill, max_w - 22)


def paste_shot(img, path, box, fit=True):
    """Paste a screenshot resized into box=(x,y,w,h)."""
    im = Image.open(path).convert("RGB")
    x, y, w, h = box
    if fit:
        im.thumbnail((w, h), Image.LANCZOS)
        px = (w - im.width) // 2
        py = (h - im.height) // 2
        img.paste(im, (x + px, y + py))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x, y, x + w, y + h], radius=10,
                            outline=BORDER, width=1)
    else:
        img.paste(im, (x, y))


def chip(d, xy, text, fill=ACCENT, tfill=TEXT, size=20):
    f = FONTB(size)
    tw = d.textlength(text, font=f)
    x, y = xy
    d.rounded_rectangle([x, y, x + tw + 28, y + size + 18], radius=16,
                        fill=fill)
    d.text((x + 14, y + 8), text, font=f, fill=tfill)
    return x + tw + 28


# ================================================================ LINKEDIN
def li_overview():
    img, d = canvas(1200, 627)
    header(d, 1200, "I built a scheduling engine that thinks like an OR analyst.",
           "Constraint-aware task → resource allocation with real DSA underneath",
           46, 24)
    y = 210
    facts = [
        ("GRAPH + KAHN", "dependency DAGs, cycle detection, topo order"),
        ("HEAPQ PRIORITY QUEUE", "priority → deadline → id task selection"),
        ("GREEDY BASELINE", "earliest feasible slot, deterministic output"),
        ("CP-SAT OPTIMIZER", "OR-Tools: lateness / makespan / hybrid objectives"),
    ]
    for i, (t, s) in enumerate(facts):
        x = 64 + (i % 2) * 540
        yy = y + (i // 2) * 120
        card(d, [x, yy, x + 500, yy + 100])
        d.text((x + 20, yy + 14), t, font=FONTB(19), fill=ACCENT)
        d.text((x + 20, yy + 46), s, font=FONT(17), fill=TEXT)
    footer(d, 1200, 627)
    img.save(LI / "01-project-overview.png")


def li_problem():
    img, d = canvas(1200, 627)
    header(d, 1200, "The problem: spreadsheets can't schedule reality",
           "Tasks, skills, shifts, dependencies, deadlines — one system", 44, 24)
    cols = [
        ("Manual scheduling", "Conflicts, uneven load, missed SLAs", RED),
        ("Dependency chains", "Blocked work discovered too late", AMBER),
        ("Resource calendars", "PTO, downtime, capacity caps ignored", PURPLE),
        ("No what-if", "\"What if this task is late?\" = rebuild by hand", ACCENT),
    ]
    for i, (t, s, c) in enumerate(cols):
        x = 64 + (i % 2) * 540
        yy = 200 + (i // 2) * 170
        card(d, [x, yy, x + 500, yy + 145])
        d.rectangle([x, yy, x + 6, yy + 145], fill=c)
        d.text((x + 24, yy + 18), t, font=FONTB(21), fill=c)
        text_block(d, (x + 24, yy + 58), s, FONT(18), TEXT, 440)
    footer(d, 1200, 627)
    img.save(LI / "02-problem-usecases.png")


def li_architecture():
    img, d = canvas(1200, 627)
    header(d, 1200, "Architecture: every layer is independently testable",
           "Validation → Graph → DSA → Engines → Validator → KPIs → API → UI", 40, 22)
    layers = [
        ("INPUT", "JSON / CSV ingestion + pydantic validation", MUTED),
        ("DSA CORE", "adjacency-list DAG · Kahn topo sort · heapq PQ · interval gaps", ACCENT),
        ("ENGINES", "greedy heuristic  ⇄  CP-SAT constraint optimizer", GREEN),
        ("TRUST", "independent schedule validator + KPI engine", AMBER),
        ("STACK", "FastAPI + SQLite · React dashboard (Gantt, KPIs, what-if)", PURPLE),
    ]
    y = 190
    for i, (t, s, c) in enumerate(layers):
        card(d, [64, y, 1136, y + 62], fill=PANEL2)
        d.rectangle([64, y, 64 + 6, y + 62], fill=c)
        d.text((90, y + 10), t, font=FONTB(18), fill=c)
        d.text((250, y + 14), s, font=FONT(17), fill=TEXT)
        if i < len(layers) - 1:
            d.text((600, y + 66), "↓", font=FONTB(20), fill=MUTED)
        y += 76
    footer(d, 1200, 627)
    img.save(LI / "03-dsa-architecture.png")


def li_engine():
    img, d = canvas(1200, 627)
    header(d, 1200, "Greedy vs CP-SAT — measured, not claimed",
           "Same input, same constraints. Real runs on the bundled dataset.", 42, 23)
    card(d, [64, 200, 560, 480], fill=PANEL2)
    d.text((90, 220), "GREEDY (heuristic)", font=FONTB(22), fill=ACCENT)
    bullet(d, (90, 270), "7/9 tasks scheduled · 0 late", FONT(19), TEXT)
    bullet(d, (90, 315), "makespan 900 min · ~0.7 ms", FONT(19), TEXT)
    bullet(d, (90, 360), "deterministic, explainable", FONT(19), TEXT)
    bullet(d, (90, 405), "baseline + warm-start hint", FONT(19), TEXT)
    card(d, [640, 200, 1136, 480], fill=PANEL2)
    d.text((666, 220), "CP-SAT (optimizer)", font=FONTB(22), fill=GREEN)
    bullet(d, (666, 270), "7/9 tasks scheduled · 0 late", FONT(19), TEXT)
    bullet(d, (666, 315), "makespan 780 min · OPTIMAL · ~50 ms", FONT(19), TEXT)
    bullet(d, (666, 360), "min lateness / makespan / hybrid", FONT(19), TEXT)
    bullet(d, (666, 405), "honest statuses: never FEASIBLE as OPTIMAL", FONT(19), TEXT)
    footer(d, 1200, 627)
    img.save(LI / "04-greedy-vs-cpsat.png")


def li_dashboard():
    img, d = canvas(1200, 627)
    header(d, 1200, "An operations dashboard, not a toy UI",
           "Live KPIs · Gantt timeline · resource analytics · what-if diffs", 42, 23)
    paste_shot(img, APP / "05-greedy-result.png", (300, 180, 880, 400))
    footer(d, 1200, 627)
    img.save(LI / "05-dashboard.png")


def li_results():
    img, d = canvas(1200, 627)
    header(d, 1200, "What the platform actually reports",
           "Honest scheduling outcomes — including what could NOT be scheduled", 42, 22)
    paste_shot(img, APP / "11-validation-results.png", (64, 185, 1072, 330))
    text_block(d, (64, 545),
               "Unscheduled tasks carry explicit reasons. Independent "
               "validation re-checks every constraint. No fake on-time claims.",
               FONT(19), MUTED, 1072)
    footer(d, 1200, 627)
    img.save(LI / "06-results.png")


# =============================================================== INSTAGRAM
def ig_slide(title, sub, body_lines, footer_note=""):
    img, d = canvas(1080, 1350)
    d.rectangle([0, 0, 1080, 10], fill=ACCENT)
    d.text((64, 70), TITLE, font=FONTB(26), fill=ACCENT)
    d.text((64, 110), title, font=FONTB(52), fill=TEXT)
    d.text((64, 185), sub, font=FONT(26), fill=MUTED)
    y = 280
    for kind, txt in body_lines:
        if kind == "h":
            y = text_block(d, (64, y), txt, FONTB(34), ACCENT, 950) + 10
        elif kind == "b":
            y = bullet(d, (80, y), txt, FONT(28), TEXT, 920) + 18
        else:
            y = text_block(d, (64, y), txt, FONT(28), TEXT, 950) + 14
    if footer_note:
        d.text((64, 1280), footer_note, font=FONT(20), fill=MUTED)
    else:
        footer(d, 1080, 1350, "")
    return img


def ig_all():
    slides = []

    img = ig_slide(
        "Built a real scheduling engine",
        "not another CRUD todo app",
        [
            ("h", "Tasks → Resources → Time"),
            ("b", "Constraints: skills, shifts, dependencies, deadlines, capacity, PTO windows, horizon"),
            ("b", "Output: valid schedule + KPIs + honest unscheduled reasons"),
            ("b", "Stack: Python · FastAPI · SQLite · React · OR-Tools CP-SAT"),
        ],
        "Full-stack DSA + optimization project")
    slides.append(("01-project-introduction.png", img))

    img = ig_slide(
        "The problem is real",
        "manual scheduling breaks at scale",
        [
            ("h", "Spreadsheets can't answer:"),
            ("b", "\"Who can do this task, when, without conflicts?\""),
            ("b", "\"What breaks if this deadline moves?\""),
            ("b", "\"Which resource is the bottleneck?\""),
            ("p", "Used across: sprint planning · QA benches · field service · manufacturing · exam scheduling"),
        ])
    slides.append(("02-real-world-problem.png", img))

    img = ig_slide(
        "DSA doing actual work",
        "not textbook decoration",
        [
            ("h", "Graph algorithms"),
            ("b", "Adjacency-list dependency DAG · Kahn's topo sort · cycle detection"),
            ("h", "Priority queue"),
            ("b", "heapq ready-set ordered by priority → deadline → task id (deterministic)"),
            ("h", "Intervals"),
            ("b", "sorted booking lists + gap scanning for earliest feasible slot"),
        ])
    slides.append(("03-dsa-algorithms.png", img))

    img, d = canvas(1080, 1350)
    d.rectangle([0, 0, 1080, 10], fill=ACCENT)
    d.text((64, 70), TITLE, font=FONTB(26), fill=ACCENT)
    d.text((64, 110), "Google OR-Tools CP-SAT", font=FONTB(52), fill=TEXT)
    d.text((64, 185), "constraint programming, not guesswork", font=FONT(26), fill=MUTED)
    paste_shot(img, APP / "06-cpsat-result.png", (90, 280, 900, 560))
    text_block(d, (64, 880),
               "Integer start/end vars · optional intervals · no-overlap · "
               "window channeling · dependency implications · daily capacity · "
               "frozen assignments for rolling re-optimization",
               FONT(26), TEXT, 950)
    d.text((64, 1280), "Statuses reported honestly: OPTIMAL / FEASIBLE / INFEASIBLE / UNKNOWN",
           font=FONT(22), fill=AMBER)
    slides.append(("04-cpsat-optimization.png", img))

    img, d = canvas(1080, 1350)
    d.rectangle([0, 0, 1080, 10], fill=ACCENT)
    d.text((64, 70), TITLE, font=FONTB(26), fill=ACCENT)
    d.text((64, 110), "Greedy vs CP-SAT", font=FONTB(52), fill=TEXT)
    d.text((64, 185), "same input · same constraints · measured", font=FONT(26), fill=MUTED)
    paste_shot(img, APP / "07-engine-comparison.png", (90, 280, 900, 420))
    text_block(d, (64, 740),
               "On the sample dataset CP-SAT cut makespan 900 → 780 min "
               "(OPTIMAL). Greedy stays the fast deterministic baseline and "
               "warm-start hint. Heuristic ≠ optimal — both are shown.",
               FONT(26), TEXT, 950)
    slides.append(("05-greedy-vs-cpsat.png", img))

    img, d = canvas(1080, 1350)
    d.rectangle([0, 0, 1080, 10], fill=ACCENT)
    d.text((64, 70), TITLE, font=FONTB(26), fill=ACCENT)
    d.text((64, 110), "Dashboard + Gantt + KPIs", font=FONTB(48), fill=TEXT)
    d.text((64, 185), "every pixel driven by real solver output", font=FONT(26), fill=MUTED)
    paste_shot(img, APP / "03-gantt-chart.png", (140, 280, 800, 300))
    paste_shot(img, APP / "04-resource-analytics.png", (140, 640, 800, 260))
    text_block(d, (64, 960),
               "What-if panel: add tasks, change deadlines/capacity/"
               "availability → re-solve → diff assignments + KPIs.",
               FONT(26), TEXT, 950)
    slides.append(("06-dashboard-gantt.png", img))

    img = ig_slide(
        "What I learned building it",
        "engineering > syntax",
        [
            ("h", "Correctness first"),
            ("b", "Independent validator re-checks every schedule — engines can't lie to themselves"),
            ("h", "Honest optimization"),
            ("b", "FEASIBLE is never reported as OPTIMAL; unscheduled tasks always explain why"),
            ("h", "DSA earns its place"),
            ("b", "graphs for deps, heaps for readiness, intervals for calendars — each with measured complexity"),
        ],
        "github.com · Task Scheduler Optimization Platform")
    slides.append(("07-learnings-stack.png", img))

    for name, im in slides:
        im.save(IG / name)
        print("saved", name)


if __name__ == "__main__":
    li_overview(); li_problem(); li_architecture(); li_engine()
    li_dashboard(); li_results()
    ig_all()
    print("done")
