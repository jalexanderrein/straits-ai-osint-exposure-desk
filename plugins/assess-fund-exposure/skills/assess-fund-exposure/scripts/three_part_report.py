"""Render a released run as a three-part report.

Part I Executive Summary (one page, leaders), Part II Management Report (plain language, no
prompts or formulas), Part III Technical Report (tools, prompts, formulas, validation, full
agent outputs and the evidence register). Every figure comes from the validated trace. Author
prose in trace.presentation.report replaces the drafted defaults; see references/three-part-report.md.
"""
import hashlib
import os
import platform
import re
import tempfile
from collections import Counter
from datetime import date
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import quoteattr

from agent_sections import ROLE_NAMES, Section
from fin_formulas import AREAS, FORMULAS, SOURCES, check_metric
from brief_content import assessment_parts, header_details
from brief_explanations import plain_limits
from portfolio import portfolio_constraints
from summary_pdf import _text
from workflow import SPECIALISTS, restricted_headline
from workflow_pages import workflow_pages
from workflow_pdf import _evidence_register, _reference_link

SKILL_DIR = Path(__file__).resolve().parent.parent
LENS = {"POL": "Political", "ECO": "Economic", "SOC": "Social", "TEC": "Technological",
        "ENV": "Environmental", "LEG": "Legal"}
INK, TEAL, GRAY, LINE, PALE = "#192D34", "#116557", "#425B60", "#C7D9D4", "#EAF4F1"
PARTS = {"I": "Part I: Executive Summary", "II": "Part II: Management Report", "III": "Part III: Technical Report"}
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


# ------------------------------------------------------------------ formatting helpers
def day(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)
    return f"{d.day} {d.strftime('%B')} {d.year}"


def num(x, d=1):
    return "not available" if x is None else f"{x:,.{d}f}"


def pct(x, d=1):
    return "not available" if x is None else f"{x:,.{d}f}%"


def span(b, fn):
    if not b:
        return "not available"
    lo, hi = b.get("low"), b.get("high")
    if hi is None or lo == hi:
        return fn(lo) + ("" if hi is not None else " (minimum; upper bound withheld)")
    return f"{fn(lo)} to {fn(hi)}"


def grade_text(g):
    if not g:
        return "withheld"
    return g["low"] if g["low"] == g["high"] else f'{g["low"]} to {g["high"]}'


def sha16(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()[:16]


def _strings(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return value
    raise ValueError("presentation.report text fields must be strings or lists of strings.")


def _rows(value, keys, name):
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
        raise ValueError(f"presentation.report {name} must be a list of objects.")
    out = []
    for r in value:
        unknown = set(r) - set(keys)
        if unknown:
            raise ValueError(f"presentation.report {name} has unknown fields {sorted(unknown)}; use {list(keys)}.")
        out.append({k: r.get(k, "") if not isinstance(r.get(k), list) else r[k] for k in keys})
    return out


# ------------------------------------------------------------------ run facts
class Run:
    def __init__(self, events, initial, presentation, revision):
        self.events, self.initial = events, initial
        self.presentation = presentation or {}
        rp = self.presentation.get("report") or {}
        if not isinstance(rp, dict):
            raise ValueError("presentation.report must be an object.")
        allowed = {"title", "prepared_by", "prepared_for", "executive_summary", "management", "technical"}
        if set(rp) - allowed:
            raise ValueError(f"Unknown presentation.report fields {sorted(set(rp) - allowed)}.")
        self.rp = rp
        self.es = rp.get("executive_summary") or {}
        self.mg = rp.get("management") or {}
        self.tc = rp.get("technical") or {}
        self.revision = revision
        self.history = {}
        for e in events:
            self.history.setdefault(e["role"], []).append(e)
        last = lambda code: next((e["payload"] for e in reversed(self.history.get(code, [])) if e["payload"]), None)
        self.scenario, self.fund, self.analogs = last("0"), last("1"), last("2")
        self.router, self.compiler, self.brief = last("3"), last("5"), last("7A")
        self.report = events[-1]["payload"]
        self.reviews = [e["payload"] for e in self.history.get("8", []) if e["payload"]]
        self.review = self.reviews[-1]
        self.metrics = self.report["exposure_metrics"]
        self.approved = restricted_headline(self.review, self.metrics)
        self.notes = [n for n in self.review["release_qualifications"] if not n.startswith("Approved headline: ")]
        self.ticker, _, self.horizon, self.clar = header_details(self.fund, self.scenario, self.presentation)
        self.name = self.fund["fund_name"] or self.fund["fund_id"]
        self.label = self.ticker or self.name
        self.ledger = {r["id"]: r for r in initial}
        for e in events:
            self.ledger.update((r["id"], r) for r in e["new_evidence"])
        self.rows = {}
        for e in self.history.get("6", []):
            for row in (e["payload"] or {}).get("assessments", []):
                self.rows[row["holding_id"]] = row
        self.inv = {h["holding_id"]: h for h in self.fund["holdings"]}
        self.fa = last("6F")
        self.fa_subs = {r: last(r) for r in AREAS if last(r)} if self.fa else {}
        self.appendix = {r["holding_id"]: r for r in self.report["holdings_appendix"]}
        self.active = [d for d in self.router["domains"] if d["weight_pct"]]
        self.inactive = [d for d in self.router["domains"] if not d["weight_pct"]]
        self.groups = workflow_pages(events, initial)
        if not self.approved:
            from pestel import selected_research
            featured = selected_research(events, self.report, self.presentation)
            studies = [(self.ledger[s]["title"], self.ledger[s]["supports"], [s]) for s in featured]
            if isinstance(revision, dict) and revision.get("description"):
                studies.insert(0, ("What was revisited in this edition", [revision["description"]], []))
            if studies:
                i = next(i for i, g in enumerate(self.groups) if g.key == "5")
                self.groups.insert(i, Section("research", "What the scenario research establishes", "", studies))
        self.documents, self.number_for, self.cited_count = _evidence_register(self.groups, self.ledger)

    def weights(self):
        return ", ".join(f'{LENS[d["code"]].lower()} {d["weight_pct"]}%' for d in
                         sorted(self.active, key=lambda d: -d["weight_pct"]))

    def direction(self):
        return {d["direction"]: d for d in self.metrics["direction_breakdown"]}

    def driver_names(self, n=4):
        names = []
        for d in self.metrics["ranked_drivers"]:
            row = self.appendix.get(d["holding_id"])
            if row and row["material_status"] == "confirmed":
                names.append(_short(row["security_name"]))
            if len(names) == n:
                break
        return names


def _short(name):
    suffix = r"[\s,]+(?:LTD|LIMITED|INC|CORP(?:ORATION)?|PLC|SA|AG|NV|SE|HOLDINGS?|CO|COMPANY|GROUP)\.?$"
    name = name.strip()
    while re.search(suffix, name, flags=re.I) and len(name.split()) > 1:
        name = re.sub(suffix, "", name, flags=re.I)
    if name.isupper():
        name = " ".join(w if len(w) <= 3 else w.capitalize() for w in name.split())
    return name


def _sentence(text):
    text = re.sub(r"\s*\((?:hypothetical|assumed)\)\s*$", "", text.strip().rstrip("."), flags=re.I)
    return text


# ------------------------------------------------------------------ drafted content (author text overrides)
def executive(run):
    m, es = run.metrics, run.es
    n_stocks = len(run.fund["holdings"])
    objective = es.get("objective") or (
        f"{run.scenario['conditional_statement'].rstrip()} This report answers that question for "
        f"{run.name}{f' ({run.ticker})' if run.ticker else ''}, which held {n_stocks} stocks on "
        f"{day(run.fund['holdings_as_of'])}, and shows which holdings drive the exposure and what evidence would change it.")
    analog_names = [a["event"] for a in (run.analogs or {}).get("analogs", [])][:3]
    methodology = es.get("methodology") or (
        "Evidence-based analysis run as a fixed sequence of specialist roles, with an independent reviewer checking "
        f"the evidence and every figure before release. Inputs were the fund's holdings for {day(run.fund['holdings_as_of'])} "
        "and dated company evidence for each stock"
        + (f", together with lessons from {_join(analog_names)}" if analog_names else "") + ". "
        f"Each stock was rated on the active lenses ({run.weights()}), and the ratings were combined into an exposure "
        "index from 0 (no effect) to 100 (every holding at the most severe level).")
    constraints = _strings(es.get("constraints")) or _default_constraints(run)
    if run.approved:
        claim, detail = assessment_parts(run.approved, restricted=True)
        lead = es.get("lead_finding") or claim
        supporting = _strings(es.get("supporting_findings")) or [x for x in [detail, *run.notes] if x][:3]
    else:
        claim, _ = assessment_parts(run.report["headline"])
        lead = es.get("lead_finding") or claim
        supporting = _strings(es.get("supporting_findings")) or _default_supporting(run)
    decision = es.get("decision") or (
        "Treat the full range, not a single point, as the result, and use the watch signals in Part II before relying "
        "on the fund where this scenario is a material risk.")
    return {"objective": objective, "methodology": methodology, "constraints": constraints[:5],
            "lead": lead, "supporting": supporting[:3], "decision": decision}


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _default_constraints(run):
    out = [f"Only information available by {day(run.scenario['as_of'])} was used."]
    out += [a["text"] for a in run.brief["assumptions"] if a["kind"] == "analyst_assumption"][:2]
    out += run.report["limitations"][:2]
    return out[:5]


def _default_supporting(run):
    m = run.metrics
    out = []
    total = m["total_stock_count"] or m["disclosed_stock_count"]
    b, nav = m["breadth_pct_bounds"], m["exposed_nav_pct_bounds"]
    s = (f'{m["confirmed_count"]} of {total} stocks ({pct(b["low"], 0)}) are confirmed to be materially affected'
         if b else f'{m["confirmed_count"]} stocks are confirmed to be materially affected')
    if nav:
        s += f', holding {pct(nav["low"])} of the fund\'s net assets'
    s += "."
    if m["unresolved_count"]:
        s += f' The other {m["unresolved_count"]} are unresolved'
        if b and nav and b.get("high") is not None and nav.get("high") is not None:
            s += f', so up to {pct(b["high"], 0)} of stocks and {pct(nav["high"])} of net assets could be affected'
        s += "."
    out.append(s)
    dirs = run.direction()
    parts = []
    for k, label in (("downside", "would lose"), ("mixed", "face both losses and gains"),
                     ("upside", "could gain"), ("undetermined", "have no settled direction")):
        if dirs[k]["count"]:
            w = dirs[k]["known_weight_pct_nav"]
            parts.append(f'{dirs[k]["count"]} {label}' + (f" ({pct(w)} of net assets)" if w is not None else ""))
    if parts:
        out.append(f'Of the confirmed stocks, {_join(parts)}.')
    names = run.driver_names()
    if names:
        out.append(f"The largest contributors to the index are {_join(names)}.")
    return out


def ca_rows(run):
    rows = _rows(run.mg.get("constraints"), ("id", "item", "reason", "effect"), "management.constraints")
    if rows:
        return rows, True
    out, a, c = [], 0, 0
    out.append({"id": "C1", "item": f"Information cutoff of {day(run.scenario['as_of'])}",
                "reason": "Evidence must predate the assessment", "effect": ""})
    rec = run.fund["reconciliation"]
    out.append({"id": "C2", "item": f"Holdings as published for {day(run.fund['holdings_as_of'])}",
                "reason": rec["weight_basis"], "effect": ""})
    c = 2
    for lim in run.report["limitations"]:
        c += 1
        out.append({"id": f"C{c}", "item": lim, "reason": "Stated in the released report (Agent 7B)", "effect": ""})
    for item in run.brief["assumptions"]:
        a += 1
        out.append({"id": f"A{a}", "item": item["text"],
                    "reason": "User stipulation" if item["kind"] == "user_stipulation" else "Analyst assumption (Agent 0)",
                    "effect": ""})
    return out, False


STEP_DEFS = [
    ("S1", "Define the scenario", ["0"], "O1"),
    ("S2", "Identify the fund and its holdings", ["1"], "O2"),
    ("S3", "Study comparable past events", ["2"], "O3"),
    ("S4", "Weight the lenses", ["3"], "O4"),
    ("S5", "Research each active lens", ["4a", "4b", "4c", "4d", "4e", "4f"], "O5"),
    ("S6", "Combine findings into one list of effects", ["5"], "O6"),
    ("S7", "Rate every holding", ["6"], "O7"),
    ("S8", "Calculate fund-level exposure", [], "O8, O9, O10"),
    ("S8A", "Financial analysis (advisory)", ["6F1", "6F2", "6F3", "6F4", "6F"], "O8A"),
    ("S9", "Write the scenario brief and draft report", ["7A", "7B"], "O11"),
    ("S10", "Independent challenge", ["8"], "O12"),
    ("S11", "Release and publish", [], "O13, O14"),
]


def steps(run):
    m = run.metrics
    n_eff = len(run.compiler["effects"])
    spec = [SPECIALISTS[d["code"]] for d in run.active]
    verdicts = [r["verdict"] for r in run.reviews]
    auto = {
        "S1": (f'Turned the request into a precise conditional question with a horizon of {run.horizon or "the default 12 months"}, '
               f'{len(run.scenario["user_stipulations"])} user stipulations and {len(run.scenario["analyst_assumptions"])} analyst assumptions.',
               "Every later role must test the same, unambiguous scenario."),
        "S2": (f'Confirmed {run.name} and its {len(run.fund["holdings"])} stocks as of {day(run.fund["holdings_as_of"])}, '
               "and how the published weights relate to the fund's net assets.",
               "Exposure is measured against a dated, verified portfolio."),
        "S3": (f'Compared {len((run.analogs or {}).get("analogs", []))} past events and recorded which lessons transfer and which do not.',
               "History shows which mechanisms actually reached companies, and how quickly."),
        "S4": (f"Weighted the six lenses: {run.weights()}; "
               + (f'{_join(LENS[d["code"]].lower() for d in run.inactive)} weighted 0%.' if run.inactive else "all lenses active."),
               "Concentrates research on the channels that matter for this scenario."),
        "S5": (f"Ran {len(spec)} specialist roles, one per active lens, each citing dated evidence for every finding.",
               "Each lens needs its own evidence before companies are rated."),
        "S6": (f"Merged overlapping specialist findings into {n_eff} distinct effects, each owned by one lens.",
               "Prevents the same effect from being counted twice."),
        "S7": (f'Rated all {len(run.rows)} stocks against each effect from dated company evidence, keeping unknowns explicit.',
               "Exposure is a property of individual companies, not of the sector as a whole."),
        "S8": ("Ran the deterministic calculator on the ratings and weights to produce the breadth, value and index figures "
               "(index scale: 0 for no effect to 100 for every holding at the most severe level) and the ranking of "
               "contributors." if not run.approved else
               "Ran the deterministic calculator (index scale: 0 for no effect to 100 for every holding at the most severe "
               "level); the reviewer restricted which figures may be released.",
               "Turns company ratings into fund-level figures with no judgment added."),
        "S8A": (f'The financial analyst ran {len(run.fa_subs)} of 4 subagents (accounting, treasury, trading, forecasting), '
                f'computed {sum(len(p["metrics"]) for p in run.fa_subs.values())} cited formula results and integrated '
                f'{len((run.fa or {}).get("integrated_findings", []))} findings. The exposure figures were not changed.',
                "Tests whether balance sheets, liquidity and market conditions amplify or cushion the rated exposures."),
        "S9": ("Wrote the scenario brief, then a draft fund report from the calculator output.",
               "Explains how the scenario reaches the holdings and states the result."),
        "S10": (f'An independent reviewer rebuilt the figures and checked the main evidence; verdicts in order: {", ".join(verdicts)}.',
                "A result is released only after a separate check."),
        "S11": ("Recorded the final report with the reviewer's disposition, validated the full run and produced this report.",
                "Only reviewed, validated material reaches readers."),
    }
    override = {r["id"]: r for r in (_rows(run.mg.get("steps"), ("id", "name", "what", "why", "produced"), "management.steps") or [])}
    out = []
    for sid, name, roles, produced in STEP_DEFS:
        if roles and not any(r in run.history for r in roles):
            continue
        what, why = auto[sid]
        o = override.pop(sid, {})
        out.append({"id": sid, "name": o.get("name") or name, "what": o.get("what") or what,
                    "why": o.get("why") or why, "produced": o.get("produced") or produced, "roles": roles})
    out += [dict(r, roles=[]) for r in override.values()]
    return out


def outputs(run):
    rows = [("O1", "Frozen scenario: question, horizon, stipulations and assumptions", "S1", "III.9, Agent 0"),
            ("O2", "Verified holdings snapshot and weight basis", "S2", "III.9, Agent 1"),
            ("O3", "Comparable past events and transferable lessons", "S3", "III.9, Agent 2"),
            ("O4", "Lens weights and reasons", "S4", "Table below; III.9, Agent 3"),
            ("O5", "Specialist findings with sources", "S5", "III.9, Agents 4a to 4f"),
            ("O6", "Combined list of effects", "S6", "Table below; III.9, Agent 5"),
            ("O7", "Rating of every holding", "S7", "III.9, holding-by-holding table"),
            ("O8", "Fund exposure figures", "S8", "Table below; III.9, calculation"),
            ("O9", "Largest contributors", "S8", "Table below"),
            ("O10", "Direction of effects", "S8", "Table below"),
            ("O8A", "Financial analysis: formula results, findings and watch metrics (advisory)", "S8A", "Table below; III.9, Agents 6F to 6F4"),
            ("O11", "Scenario brief and draft report", "S9", "III.9, Agents 7A and 7B"),
            ("O12", "Independent review", "S10", "III.9, Agent 8; III.8"),
            ("O13", "Final released report", "S11", "III.9, final release"),
            ("O14", "This three-part report", "S11", "This document")]
    if run.approved or not run.fa:
        rows = [r for r in rows if r[0] != "O8A"]
    if run.approved:
        rows = [r for r in rows if r[0] not in ("O8", "O9", "O10")]
    return rows


def failed_paths(run):
    given = _strings(run.mg.get("failed_paths"))
    if given:
        return given
    out = []
    for r in run.reviews:
        if r["verdict"] == "revise":
            out.append("The independent reviewer sent a draft back for revision: "
                       + "; ".join(i["rule"] for i in r["issues"]) + ".")
    for d in run.compiler.get("unresolved_disagreements", []):
        out.append(f"Unresolved disagreement between specialists: {d if isinstance(d, str) else d.get('description', d)}")
    for e in run.events:
        p = e["payload"] or {}
        if e["role"] in SPECIALISTS.values() and p.get("no_findings_reason"):
            out.append(f'{LENS[p["domain"]]} lens returned no findings: {p["no_findings_reason"]}')
    return out or ["No failed approaches or rejected drafts were recorded in the run."]


# ------------------------------------------------------------------ PDF
def write_three_part_report(events, initial, destination, presentation=None, revision=None, executive_only=False):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, NextPageTemplate,
                                    PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
    from report_fonts import Fonts
    from workflow_map import define_page_reference, draw_workflow_map

    run = Run(events, initial, presentation, revision)
    ex = executive(run)
    m = run.metrics
    corpus = repr(run.rp) + repr([e["payload"] for e in events]) + repr(run.ledger) + repr(ex)
    F = Fonts(corpus)
    REG, BOLD, MONO = F.regular, F.bold, F.mono

    def st(name, size, leading, color=INK, font=REG, **kw):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading, textColor=colors.HexColor(color),
                              allowWidows=0, allowOrphans=0, **kw)
    S = {"part": st("part", 21, 25, INK, BOLD, spaceAfter=4, keepWithNext=True),
         "partsub": st("partsub", 10.5, 14, GRAY, spaceAfter=10),
         "title1": st("title1", 15, 18.5, INK, BOLD, spaceAfter=2),
         "byline": st("byline", 9.6, 12.5, GRAY, spaceAfter=7),
         "h1": st("h1", 13.2, 16.5, TEAL, BOLD, spaceBefore=10, spaceAfter=4, keepWithNext=True),
         "h1s": st("h1s", 11.6, 14.2, TEAL, BOLD, spaceBefore=7, spaceAfter=2, keepWithNext=True),
         "h2": st("h2", 11, 14, INK, BOLD, spaceBefore=7, spaceAfter=2, keepWithNext=True),
         "body": st("body", 10.4, 14, INK, spaceAfter=5),
         "es": st("es", 11, 14.1, INK, spaceAfter=3.5),
         "esb": st("esb", 11, 14.1, INK, spaceAfter=1.5, leftIndent=12, bulletIndent=1),
         "bul": st("bul", 10.4, 14, INK, spaceAfter=3, leftIndent=13, bulletIndent=2),
         "small": st("small", 8.8, 11.4, GRAY, spaceAfter=4),
         "cell": st("cell", 8.6, 10.8, INK), "cellb": st("cellb", 8.6, 10.8, INK, BOLD),
         "cells": st("cells", 7.6, 9.4, INK), "cellsb": st("cellsb", 7.6, 9.4, INK, BOLD),
         "wsec": st("wsec", 16, 20, INK, BOLD, spaceAfter=3, keepWithNext=True),
         "wdesc": st("wdesc", 10.4, 14, GRAY, spaceAfter=6, keepWithNext=True),
         "wh": st("wh", 11.2, 14.6, TEAL, BOLD, spaceBefore=8, spaceAfter=2, keepWithNext=True),
         "wbody": st("wbody", 10, 13.4, INK, spaceAfter=4),
         "wcite": st("wcite", 8.2, 10.8, TEAL, spaceAfter=4),
         "rtitle": st("rtitle", 9.8, 12.6, TEAL, BOLD),
         "rmeta": st("rmeta", 8.6, 11.2, GRAY, leftIndent=3, spaceAfter=3)}

    part_text = {"I": [], "II": []}
    current = ["I"]

    def T(text):
        """Author or run text: escape, keep [label](https://...) links, route non-Latin glyphs."""
        text = _text(text)
        if current[0] in part_text:
            part_text[current[0]].append(_LINK.sub(r"\1", text))
        out, last = [], 0
        for mt in _LINK.finditer(text):
            out.append(F.markup(text[last:mt.start()]))
            out.append(f'<link href={quoteattr(mt.group(2))} color="{TEAL}">{F.markup(mt.group(1))}</link>')
            last = mt.end()
        out.append(F.markup(text[last:]))
        return "".join(out)

    def cite(keys):
        idx = dict.fromkeys(run.number_for[k] for k in keys if k in run.number_for)
        return " ".join(f'<link href="#evidence-{n}" color="{TEAL}">[{n}]</link>' for n in idx)

    def P(text, style="body", raw=False):
        return Paragraph(text if raw else T(text), S[style])

    def B(items, style="bul"):
        return [Paragraph(T(t), S[style], bulletText="\u2022") for t in items if t]

    def table(rows, widths, small=True):
        cs, cb = ("cells", "cellsb") if small else ("cell", "cellb")
        data = [[c if isinstance(c, Flowable) else Paragraph(T(str(c)), S[cb if i == 0 else cs]) for c in r]
                for i, r in enumerate(rows)]
        t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(LINE)),
                               ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
                               ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALE)),
                               ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor(TEAL))]))
        return t

    class Mark(Flowable):
        def __init__(self, part):
            super().__init__()
            self.part = part
            self.width = self.height = 0

        def draw(self):
            self.canv._report_part = self.part
            PART_PAGE[self.part] = self.canv.getPageNumber()

    keys = {g.key for g in run.groups} | {"evidence"}

    class Doc(BaseDocTemplate):
        def afterFlowable(self, item):
            mark = getattr(item, "outline_mark", None)
            if mark:
                key, title, level = mark
                self.canv.bookmarkHorizontalAbsolute("workflow-" + key, self.frame._y + item.height + 6)
                self.canv.addOutlineEntry(title, "workflow-" + key, level=level)
                if key in keys:
                    define_page_reference(self.canv, key, self.page, REG)

    def heading(text, style="h1", key=None, level=1):
        p = P(text, style)
        p.outline_mark = (key or "sec-" + re.sub(r"\W", "", text)[:30], _text(text), level)
        return p

    title = run.rp.get("title") or f'{run.label} exposure to {_sentence(run.scenario["trigger"])}'
    as_of = day(run.scenario["as_of"])
    banner = _text(title).upper()
    PART_PAGE, MAP_PAGE = {}, [0]

    def frame_page(canvas, doc, margin, map_page=False):
        canvas.saveState()
        part = getattr(canvas, "_report_part", "I")
        mg = 43 if map_page else margin
        canvas.setStrokeColor(colors.HexColor(LINE))
        canvas.line(mg, 753, 612 - mg, 753)
        label = PARTS[part] + (" \u00b7 III.9 Full outputs" if map_page else "")
        canvas.setFont(REG, 8.6)
        room = 612 - 2 * mg - stringWidth(label, REG, 8.6) - 16
        text = banner if all(F.covers(ord(c)) for c in banner) else run.label
        if stringWidth(text, BOLD, 8.6) > room:
            while stringWidth(text + "\u2026", BOLD, 8.6) > room and len(text) > 4:
                text = text[:-1]
            text = text.rstrip() + "\u2026"
        canvas.setFillColor(colors.HexColor(TEAL))
        canvas.setFont(BOLD, 8.6)
        canvas.drawString(mg, 763, text)
        canvas.setFont(REG, 8.6)
        canvas.drawRightString(612 - mg, 763, label)
        canvas.line(mg, 40, 612 - mg, 40)
        canvas.setFont(REG, 8.2)
        if part == "III" and not map_page and MAP_PAGE[0] and doc.page > MAP_PAGE[0]:
            canvas.setFillColor(colors.HexColor(TEAL))
            canvas.drawString(mg, 27, "Return to workflow contents")
            canvas.linkRect("", "workflow-map", (mg - 2, 20, mg + 125, 37), relative=0, thickness=0)
        else:
            canvas.setFillColor(colors.HexColor(GRAY))
            canvas.drawString(mg, 27, f"Prepared {as_of} \u00b7 Holdings as of {day(run.fund['holdings_as_of'])}")
        canvas.setFillColor(colors.HexColor(GRAY))
        canvas.drawRightString(612 - mg, 27, f"Page {doc.page}")
        if map_page:
            canvas.bookmarkHorizontalAbsolute("workflow-map", 788)
            canvas.addOutlineEntry("III.9 Full outputs: workflow contents", "workflow-map", level=1)
            draw_workflow_map(canvas, run.groups, True, REG, BOLD)
        canvas.restoreState()

    def on_map(canvas, doc):
        MAP_PAGE[0] = doc.page
        frame_page(canvas, doc, 54, map_page=True)

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=destination.parent, suffix=".pdf")
    os.close(fd)
    doc = Doc(tmp_name, pagesize=letter, title=_text(title), author=run.rp.get("prepared_by") or "assess-fund-exposure",
              subject="Three-part fund exposure report")
    frame = lambda x, w, fid: Frame(x, 54, w, 690, id=fid, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate("wide", [frame(72, 468, "f1")], onPageEnd=lambda c, d: frame_page(c, d, 72)),
                          PageTemplate("tech", [frame(54, 504, "f3")], onPageEnd=lambda c, d: frame_page(c, d, 54)),
                          PageTemplate("map", [Frame(54, 54, 504, 690, id="fm")], onPageEnd=on_map)])
    story = []
    A = story.append

    # ============================================================ PART I
    A(Mark("I"))
    A(heading(PARTS["I"], "part", key="part1", level=0))
    A(P(title, "title1"))
    by = ("Prepared" + (f' by {run.rp["prepared_by"]}' if run.rp.get("prepared_by") else "")
          + (f' for {run.rp["prepared_for"]}' if run.rp.get("prepared_for") else "")
          + (" \u00b7 " if run.rp.get("prepared_by") or run.rp.get("prepared_for") else " ") + as_of)
    A(P(by, "byline"))
    A(P("Objective", "h1s"))
    A(P(ex["objective"], "es"))
    A(P("Methodology", "h1s"))
    A(P(ex["methodology"], "es"))
    A(P("Constraints and assumptions", "h1s"))
    story.extend(B(ex["constraints"], "esb"))
    A(P("Results", "h1s"))
    A(P("<b>" + T(ex["lead"]) + "</b>", "es", raw=True))
    story.extend(B(ex["supporting"], "esb"))
    A(Spacer(1, 3))
    A(P(ex["decision"], "es"))

    if not executive_only:
        # ======================================================== PART II
        A(NextPageTemplate("wide"))
        A(PageBreak())
        current[0] = "II"
        A(Mark("II"))
        A(heading(PARTS["II"], "part", key="part2", level=0))
        A(P("The full account in plain language: what was done at each step, why, and what it produced. Steps (S), "
            "outputs (O), constraints (C) and assumptions (A) carry the same IDs in Part III, so every figure in Part I "
            "can be traced to the procedure behind it.", "partsub"))
        A(heading("II.1 Background and problem"))
        for para in _strings(run.mg.get("background")) or [run.brief["scenario_summary"]]:
            A(P(para))
        if not run.mg.get("background"):
            for chain in run.brief["key_chains"][:3]:
                A(Paragraph(T(chain["explanation"]) + " " + cite(chain["source_ids"]), S["body"]))
        if run.clar:
            A(P("The user clarified the request before the analysis began:"))
            story.extend(B(run.clar))
        A(heading("II.2 Objective and scope"))
        A(Paragraph("<b>Objective:</b> " + T(run.mg.get("objective") or ex["objective"]), S["body"]))
        ins = _strings(run.mg.get("in_scope")) or [
            f'All {len(run.fund["holdings"])} stocks in the holdings dated {day(run.fund["holdings_as_of"])}',
            f'{_join(LENS[d["code"]].lower() for d in run.active).capitalize()} effects over {run.horizon or "the horizon"}']
        outs = _strings(run.mg.get("out_of_scope")) or [
            "Price targets, return forecasts or trading advice",
            *[f'{LENS[d["code"]]} lens (weighted 0%): {d["mechanism_or_zero_reason"]}' for d in run.inactive]]
        n = max(len(ins), len(outs))
        A(table([["In scope", "Out of scope"]] + [[ins[i] if i < len(ins) else "", outs[i] if i < len(outs) else ""]
                                                  for i in range(n)], [234, 234], small=False))
        A(Spacer(1, 4))
        A(Paragraph("<b>Success criteria:</b> " + T(run.mg.get("success_criteria") or
              "every stock is assessed against dated evidence; the independent reviewer reproduces the calculator's "
              "figures; and the reviewer releases the report with a pass or a qualified pass."), S["body"]))
        A(heading("II.3 Constraints and assumptions"))
        ca, with_effect = ca_rows(run)
        A(P("Each item has an ID that Part III reuses. C marks a constraint; A marks an assumption."))
        if with_effect:
            A(table([["ID", "Constraint or assumption", "Why it applies or was made", "Effect if it were different"]]
                    + [[r["id"], r["item"], r["reason"], r["effect"]] for r in ca], [28, 150, 145, 145]))
        else:
            A(table([["ID", "Constraint or assumption", "Origin in the run"]]
                    + [[r["id"], r["item"], r["reason"]] for r in ca], [28, 300, 140]))
        sensitive = run.router.get("sensitive_assumptions") or []
        if sensitive:
            A(P("Assumptions the lens weights are most sensitive to:", "h2"))
            story.extend(B(sensitive))
        A(heading("II.4 Data"))
        fund_src = [run.ledger[s] for s in run.fund["source_ids"] if s in run.ledger]
        default_data = [
            f'Fund holdings: {_join(s["title"] for s in fund_src) or "issuer holdings file"} '
            f'(holdings dated {day(run.fund["holdings_as_of"])}, available {day(run.fund["holdings_available_on"])}). '
            f'Weights: {run.fund["reconciliation"]["weight_basis"]}.',
            f"Evidence: {len(run.ledger)} dated evidence entries from {len(run.documents)} sources, "
            "including company filings, scenario research and historical records (III.11)."]
        if run.analogs and run.analogs.get("analogs"):
            default_data.append("Past events compared: " + "; ".join(f'{a["event"]} ({a["dates"]})' for a in run.analogs["analogs"]) + ".")
        story.extend(B(_strings(run.mg.get("data")) or default_data))
        quality = run.fund["unresolved_items"] + [n for n in run.fund["reconciliation"]["notes"] if "=" not in n.split(" ")[0]]
        if quality:
            A(P("Known data issues:", "h2"))
            story.extend(B(quality))
        A(heading("II.5 Steps"))
        STEPS = steps(run)
        for s in STEPS:
            A(KeepTogether([P(f'{s["id"]}: {s["name"]}', "h2"),
                            Paragraph("<b>What:</b> " + T(s["what"]), S["body"]),
                            Paragraph("<b>Why:</b> " + T(s["why"]), S["body"]),
                            Paragraph("<b>Produced:</b> " + T(s["produced"]), S["body"])]))
        A(P("What did not work", "h2"))
        story.extend(B(failed_paths(run)))
        A(heading("II.6 Outputs"))
        A(table([["ID", "What it shows", "Step", "Where"]] + [list(r) for r in outputs(run)], [32, 236, 40, 160]))
        A(P("O4 Lens weights", "h2"))
        A(table([["Lens", "Weight", "Reason"]] + [[LENS[d["code"]], f'{d["weight_pct"]}%', d["mechanism_or_zero_reason"]]
                                                for d in run.router["domains"]], [80, 44, 344]))
        A(P("O6 Combined effects", "h2"))
        A(table([["Effect", "Lens", "What happens", "Applies to"]] +
                [[e["effect_id"], LENS[e["owner_domain"]], " \u2192 ".join(e["chain"]), e["applies_if"]]
                 for e in run.compiler["effects"]], [86, 66, 190, 126]))
        if not run.approved:
            total = m["total_stock_count"] or m["disclosed_stock_count"]
            A(P("O8 Fund exposure figures", "h2"))
            A(table([["Measure", "Result"],
                     ["Exposure index (0 to 100)", f'{span(m["index_bounds"], num)} points'],
                     ["Grade", grade_text(m["grade_or_range"])],
                     ["Stocks confirmed", f'{m["confirmed_count"]} of {total}'],
                     ["Stocks unresolved", str(m["unresolved_count"])],
                     ["Share of stocks affected", span(m["breadth_pct_bounds"], lambda x: pct(x, 0))],
                     ["Share of net assets affected", span(m["exposed_nav_pct_bounds"], pct)]], [234, 234], small=False))
            A(P("The lower figure counts only holdings with documented material exposure; the upper figure adds holdings "
                "still compatible with it. The index measures the size of exposure, not a price forecast.", "small"))
            A(P("O9 Largest contributors", "h2"))
            rows = [["#", "Holding", "Weight", "Direction", "Index points", "Main mechanism"]]
            for i, d in enumerate([d for d in m["ranked_drivers"] if run.appendix.get(d["holding_id"], {}).get("material_status") == "confirmed"][:8], 1):
                r = run.appendix[d["holding_id"]]
                rows.append([str(i), _short(r["security_name"]), pct(run.inv[d["holding_id"]]["weight_pct_nav"], 2),
                             r["material_direction"], span({"low": d["contribution_low_points"], "high": d["contribution_high_points"]},
                                                           lambda x: num(x, 2)), r["principal_mechanism"]])
            A(table(rows, [16, 92, 42, 50, 62, 206]))
            A(P("O10 Direction of effects (confirmed stocks)", "h2"))
            A(table([["Direction", "Stocks", "Share of net assets"]] +
                    [[d["direction"], str(d["count"]), pct(d["known_weight_pct_nav"])] for d in m["direction_breakdown"]],
                    [156, 156, 156], small=False))
            if run.fa:
                A(P("O8A Financial analysis (advisory)", "h2"))
                A(table([["ID", "Finding", "Holdings", "Direction", "Confidence"]] +
                        [[f["finding_id"], f["statement"], _join(_short(run.inv[h]["security"]) for h in f["holding_ids"]),
                          f["direction"], f["confidence"]] for f in run.fa["integrated_findings"]], [34, 250, 94, 50, 40]))
                A(P("These findings come from published accounting, treasury, trading and forecasting formulas (III.5). "
                    "They do not change the exposure index, grade or counts.", "small"))
        A(heading("II.7 Findings"))
        if run.approved:
            A(P(run.approved))
            story.extend(B(run.notes))
        else:
            for para in _strings(run.mg.get("findings")) or [run.report["headline"], run.report["direction_summary"]]:
                A(P(para))
            if not run.mg.get("findings"):
                story.extend(B(ex["supporting"]))
                if run.fa:
                    A(P("Financial analysis (advisory): " + run.fa["summary"]))
        A(heading("II.8 Limitations and confidence"))
        story.extend(B(_strings(run.mg.get("limitations")) or plain_limits(run.notes, run.report)))
        conf = run.mg.get("confidence") or (
            f'The independent reviewer\'s final verdict was "{run.review["verdict"]}". Figures are evidence bounds: the '
            "lower bound is documented, and the width of the range shows how much evidence is still missing.")
        A(P(conf))
        A(heading("II.9 Recommendations"))
        recs = _strings(run.mg.get("recommendations")) or (
            [f'Watch: {c["observation"].rstrip(".")}. {c["why_it_matters"]}' for c in run.report["change_indicators"]]
            + ([f'Watch ({w["formula_id"]} {FORMULAS[w["formula_id"]][1]}): {w["trigger"].rstrip(".")}. {w["interpretation"]}'
                for w in run.fa["watch_metrics"]] if run.fa and not run.approved else [])
            + ["Rerun the assessment when the fund publishes new holdings or when a watch signal changes."])
        story.extend(B(recs))

        # ======================================================== PART III
        A(NextPageTemplate("tech"))
        A(PageBreak())
        current[0] = "III"
        A(Mark("III"))
        A(heading(PARTS["III"], "part", key="part3", level=0))
        A(P("Enough detail for an analyst to audit or reproduce the work. Step, output, constraint and assumption IDs "
            "match Part II.", "partsub"))
        A(heading("III.1 Tools and versions"))
        import reportlab
        try:
            import pypdf
            pv = pypdf.__version__
        except ImportError:
            pv = "not installed"
        env = run.events[0]
        tools = [["Tool", "Version", "Settings or mode", "Steps"],
                 ["assess-fund-exposure skill", f'prompt pack {env["prompt_version"]}, rubric {env["rubric_version"]}',
                  f'run {env["run_id"]}, scenario version {env["scenario_version"]}', "S1 to S11"],
                 ["Python", platform.python_version(), "scripts/pestel.py", "S8, S11"],
                 *([["Financial formula library", f"{len(FORMULAS)} formulas", "scripts/fin_formulas.py; references/financial-formulas.md", "S8A"]]
                   if run.fa else []),
                 ["ReportLab / pypdf", f"{reportlab.Version} / {pv}", "PDF rendering", "S11"]]
        tools += [[r["tool"], r["version"], r["settings"], r["steps"]] for r in
                  (_rows(run.tc.get("tools"), ("tool", "version", "settings", "steps"), "technical.tools") or [])]
        A(table(tools, [130, 110, 170, 94]))
        prints = "; ".join(f"{p} {sha16((SKILL_DIR / p).read_bytes())}" for p in
                           ("references/prompt-pack.md", "references/contracts.json", "scripts/portfolio.py",
                            "scripts/workflow.py", "scripts/pestel.py", "scripts/fin_formulas.py") if (SKILL_DIR / p).is_file())
        A(P("Skill file fingerprints (first 16 hex characters of SHA-256): " + prints + ".", "small"))
        A(heading("III.2 Data"))
        data = [["Source", "Obtained", "Locator", "Variables and units"]]
        for s in fund_src:
            data.append([s["title"], str(s.get("available_on") or ""), s["locator"],
                         "Fund identity and facts" if _is_page(s) else
                         "Holdings: security, share class, weight (% of total fund net assets)"])
        data += [[r["source"], r["obtained"], r["locator"], r["variables"]] for r in
                 (_rows(run.tc.get("data_sources"), ("source", "obtained", "locator", "variables"), "technical.data_sources") or [])]
        A(table(data, [130, 66, 168, 140]))
        A(P("Cleaning and transformation", "h2"))
        cleaning = _strings(run.tc.get("cleaning")) or (run.fund["reconciliation"]["notes"]
                    + [f'Other position: {p["type"]} ({pct(p["weight_pct_nav"], 2)})' for p in run.fund["other_positions"]])
        story.extend(B(cleaning))
        A(heading("III.3 Detailed procedure"))
        A(P("Each role response is a JSON envelope appended to the trace. Commands run from the skill directory."))
        counts = Counter(e["role"] for e in events)
        proc = {r["step"]: _strings(r["actions"]) for r in
                (_rows(run.tc.get("procedure"), ("step", "actions"), "technical.procedure") or [])}
        for s in STEPS:
            lines = [f"Ran role {r} ({ROLE_NAMES[r]}) with <font name='{MONO}'>pestel.py prompt {r}</font>; "
                     f"{counts[r]} response{'s' if counts[r] > 1 else ''} recorded." for r in s["roles"] if r in counts]
            if s["id"] == "S8A":
                lines.append(f"<font name='{MONO}'>pestel.py validate</font> recomputes every calculated financial metric "
                             f"with <font name='{MONO}'>scripts/fin_formulas.py</font> and rejects unknown formula IDs.")
            if s["id"] == "S8":
                lines.append(f"<font name='{MONO}'>python3 scripts/pestel.py calculate TRACE.json</font> (deterministic).")
            if s["id"] == "S11":
                lines.append(f"<font name='{MONO}'>python3 scripts/pestel.py validate TRACE.json --final</font>, then "
                             f"<font name='{MONO}'>pestel.py report TRACE.json --pdf OUTPUT.pdf</font>.")
            extra = proc.pop(s["id"], [])
            if lines or extra:
                A(KeepTogether([P(f'{s["id"]}: {s["name"]}', "h2"),
                                *[Paragraph(x, S["bul"], bulletText="\u2022") for x in lines], *B(extra)]))
        for sid, extra in proc.items():
            A(KeepTogether([P(sid, "h2"), *B(extra)]))
        A(heading("III.4 Prompt log"))
        from pestel import prompt as role_prompt
        model = run.tc.get("model") or "not recorded"
        log = [["ID", "Step", "Model", "Prompt", "Context given", "Output", "Notes"]]
        given = _rows(run.tc.get("prompts"), ("id", "step", "model", "prompt", "context", "output", "notes"), "technical.prompts") or []
        log += [[r["id"], r["step"], r["model"], r["prompt"], r["context"], r["output"], r["notes"]] for r in given]
        if not given:
            log.append(["U1", "S1", model, f'User scenario as recorded by Agent 0: "{run.scenario["original_text"]}"',
                        "None", "O1", "Record the user's exact requests in presentation.report.technical.prompts"])
        base = len(log)
        pack_version = re.search(r"Agent prompt pack · v(\d+\.\d+)", (SKILL_DIR / "references/prompt-pack.md").read_text(encoding="utf-8"))
        pack_version = pack_version[1] if pack_version else env["prompt_version"]
        stale = env["prompt_version"] != pack_version
        for s in STEPS:
            for r in s["roles"]:
                if r in counts:
                    log.append([f"P{len(log) - base + 1}", s["id"], model,
                                f"Role {r} prompt, prompt pack {env['prompt_version']} (SHA-256 {sha16(role_prompt(r))})",
                                "Frozen upstream records and evidence", s["produced"],
                                "; ".join(x for x in ("Separate session" if r in ("8",) and run.tc.get("independent_review") else "",
                                                      f"Recorded under pack {env['prompt_version']}; hash is of current pack {pack_version}" if stale else "") if x)])
        A(table(log, [26, 30, 50, 182, 80, 44, 92]))
        A(P(f"Role prompts are printed word for word by <font name='{MONO}'>python3 scripts/pestel.py prompt ROLE</font>.",
            "small", raw=True))
        A(heading("III.5 Formulas and calculations"))
        coeff = {b["domain"]: b["coefficient"] for b in run.compiler["buckets"]}
        half = portfolio_constraints(run.fund)[0]
        hw = f" \u2212 {float(half):g}" if half else ""
        story.extend(B([
            "Severity per effect: 0 no meaningful link; 1 limited; 2 material; 3 major; unknown when evidence is missing.",
            "Lens bounds for holding i and lens d: low = highest severity supported at medium or high confidence (0 if none); "
            "high = low when every effect is resolved, otherwise 3 or a cited lower ceiling.",
            "Status: confirmed if any lens low \u2265 2; below threshold if every lens high < 2; otherwise unresolved.",
            "Holding fraction: q(i) = \u03a3_d c_d \u00d7 s(i,d) / 3, with c = "
            + ", ".join(f"{LENS[k].lower()} {v:g}" for k, v in coeff.items()) + ".",
            f"Index: low = \u03a3_i (w_i{hw}) \u00d7 q_low(i); high = \u03a3_i (w_i{' + ' + format(float(half), 'g') if half else ''}) "
            "\u00d7 q_high(i) plus any residual unknown net assets; w_i is the weight in percentage points"
            + (f", adjusted by half the {float(2 * half):g} rounding increment." if half else "."),
            "Breadth: 100 \u00d7 confirmed / total to 100 \u00d7 (confirmed + unresolved) / total.",
            "Grade on the unrounded index: light < 15; moderate 15 to < 40; heavy \u2265 40."]))
        example = None if run.approved else _worked_example(run, coeff, half)
        if example:
            A(P("Worked example (largest contributor): " + example))
        if run.fa and not run.approved:
            used = sorted({m["formula_id"] for p in run.fa_subs.values() for m in p["metrics"]}
                          | {q["framework_id"] for p in run.fa_subs.values() for q in p["qualitative"]}
                          | {w["formula_id"] for w in run.fa["watch_metrics"]})
            A(P("Financial analyst formulas used (advisory)", "h2"))
            rows = [["ID", "Name", "Inputs", "Source"]]
            for fid in used:
                _, name, names, fn, refs = FORMULAS[fid]
                rows.append([fid, name, ", ".join(names) if names else "estimated outside the trace or qualitative",
                             "; ".join(SOURCES[k][0] + " " + SOURCES[k][1] for k in refs)])
            A(table(rows, [40, 120, 128, 216]))
            A(P("Full formulas, interpretation and limits: references/financial-formulas.md. TRE-06 and FOR-06 are "
                "skill-defined bridges, not published models.", "small"))
        A(heading("III.6 Simulation details"))
        A(P(run.tc.get("simulation") or "Not applicable: no simulation or random sampling was used. All figures are deterministic."))
        A(heading("III.7 Statistical analysis"))
        A(P(run.tc.get("statistics") or "Not applicable: no statistical tests were run. Ranges are evidence bounds, not confidence intervals."))
        A(heading("III.8 Validation and sensitivity"))
        same = run.review["independent_metrics"] == m
        vals = [f"<font name='{MONO}'>pestel.py validate --final</font> passed when this report was rendered; the "
                "renderer refuses an unreleased or invalid trace.",
                "The released figures " + ("match" if same else "differ from") + " the reviewer's independent recomputation."
                + ("" if same else " The release is restricted to the reviewer's approved headline."),
                "Reviewer verdicts in order: " + ", ".join(r["verdict"] for r in run.reviews) + "."]
        if run.fa:
            calc = [m for p in run.fa_subs.values() for m in p["metrics"]]
            n = sum(check_metric(m) for m in calc)
            vals.append(f"Financial analysis: {n} of {len(calc)} formula results were recomputed from their recorded inputs and "
                        "matched; the rest are reported, estimated or unavailable, with evidence or a stated reason.")
        story.extend(Paragraph(T(v) if "<font" not in v else v, S["bul"], bulletText="\u2022") for v in vals)
        story.extend(B(_strings(run.tc.get("validation"))))
        issues = [i for r in run.reviews for i in r["issues"]]
        if issues:
            A(table([["Severity", "Rule", "Finding", "Correction"]] +
                    [[i["severity"], i["rule"], i["evidence"]["finding_or_calculation"], i.get("correction", "")] for i in issues],
                    [44, 110, 210, 140]))
        sens = _rows(run.tc.get("sensitivity"), ("case", "assumption", "index", "grade", "confirmed"), "technical.sensitivity")
        A(P("Sensitivity", "h2"))
        if sens:
            A(table([["Case", "Assumption", "Index (points)", "Grade", "Confirmed"]] +
                    [[r["case"], r["assumption"], r["index"], r["grade"], str(r["confirmed"])] for r in sens],
                    [196, 54, 96, 94, 64]))
        else:
            A(P("No sensitivity cases were supplied. The ranges in O8 already carry the evidence uncertainty; the "
                "router flagged these assumptions as the most sensitive: " + "; ".join(sensitive or ["none recorded"]) + "."))
        # ---- III.9 full outputs
        if not run.approved:
            A(NextPageTemplate("map"))
            A(PageBreak())
            A(Spacer(1, 1))
            A(NextPageTemplate("tech"))
            A(PageBreak())
        A(heading("III.9 Full outputs"))
        A(P("Each section below is the complete released output of one role, in workflow order (O1 to O13). Bracketed "
            "numbers link to the evidence register in III.11."))
        for gi, g in enumerate(run.groups):
            if gi:
                A(CondPageBreak(135))
                A(Spacer(1, 8))
            h = P(g.title, "wsec")
            t = _text(g.title) + {"7B": " (draft)", "7B-final": " (final release)"}.get(g.key, " (draft)" if g.key.startswith("7B-draft-") else "")
            h.outline_mark = (g.key, t, 2)
            A(h)
            if g.description:
                A(P(g.description, "wdesc"))
            for name, paragraphs, ks in g.blocks:
                if name:
                    A(P(name, "wh"))
                for para in paragraphs:
                    if para:
                        A(P(para, "wbody"))
                if ks:
                    A(Paragraph("Sources  " + cite(ks), S["wcite"]))
        if not run.approved:
            A(CondPageBreak(200))
            A(Spacer(1, 8))
            h = P("Holding-by-holding results (O7)", "wsec")
            h.outline_mark = ("holdings", "Holding-by-holding results (O7)", 2)
            A(h)
            A(P("Every stock, ordered by lower index contribution. Peak is the highest lens rating (0 to 3) as lower and "
                "upper bounds. Direction applies only to confirmed holdings.", "wdesc"))
            order = [d["holding_id"] for d in m["ranked_drivers"]]
            order += [h for h in run.appendix if h not in order]
            contrib = {d["holding_id"]: d for d in m["ranked_drivers"]}
            rows = [["#", "Holding", "Wt %", "Status", "Direction", "Peak", "Points", "Main mechanism or open question"]]
            for i, hid in enumerate(order, 1):
                r = run.appendix[hid]
                d = contrib.get(hid)
                pts = span({"low": d["contribution_low_points"], "high": d["contribution_high_points"]}, lambda x: num(x, 2)) if d else "\u2013"
                rows.append([str(i), r["security_name"], num(r["weight_pct_nav"], 2), r["material_status"].replace("_", " "),
                             r["material_direction"] or "\u2013", f'{r["peak_severity"]["low"]}\u2013{r["peak_severity"]["high"]}',
                             pts, r["principal_mechanism"] if r["material_status"] == "confirmed" else (r["qualification"] or "")])
            A(table(rows, [16, 92, 32, 48, 44, 26, 52, 194]))
        A(CondPageBreak(160))
        A(heading("III.10 Reproducibility limits"))
        story.extend(B(_strings(run.tc.get("reproducibility")) or [
            "AI wording will differ between runs, and ratings for borderline holdings may differ. The deterministic "
            "calculator reproduces every figure exactly from the same trace.",
            "Web pages and holdings files change; use the dated passages in the evidence register and the saved trace.",
            "Model versions may be retired; the skill files are identified by the fingerprints in III.1."]))
        A(CondPageBreak(160))
        A(heading("III.11 References and files", key="evidence"))
        files = _rows(run.tc.get("files"), ("file", "description"), "technical.files")
        if files:
            A(P("Files", "h2"))
            A(table([["File", "Description"]] + [[r["file"], r["description"]] for r in files], [220, 284]))
            A(Spacer(1, 6))
        A(P("Evidence and sources", "h2"))
        A(P(f"The run records {len(run.ledger)} evidence entries across {len(run.documents)} sources. Select a title to open the source."))
        for n, entries in enumerate(run.documents, 1):
            if n == run.cited_count + 1:
                A(P("Additional evidence used in the run", "wh"))
            src = entries[0][1]
            url, hfile = _reference_link(src, run.ledger)
            tt = T(" / ".join(dict.fromkeys(s.get("title") or k for k, s in entries)))
            if url:
                tt = f'<link href={quoteattr(url)} color="{TEAL}">{tt}</link>'
            pubs = list(dict.fromkeys(x["publisher"] for _, x in entries if x.get("publisher")))
            dates = list(dict.fromkeys(str(s["available_on"]) for _, s in entries if s.get("available_on")))
            det = pubs + ([("Available " if len(dates) == 1 else "Evidence dates ") + ", ".join(dates)] if dates else [])
            if hfile:
                det.append("Holdings file")
            if not url and not hfile and src.get("locator"):
                det.append(src["locator"])
            det.append("Evidence " + ", ".join(k for k, _ in entries))
            A(KeepTogether([Paragraph(f'<a name="evidence-{n}"/>[{n}]   {tt}', S["rtitle"]),
                            P("  \u00b7  ".join(det), "rmeta")]))
    try:
        doc.build(story)
        if not executive_only and PART_PAGE.get("II") != 2:
            raise ValueError("The Executive Summary must fit on one page. Shorten presentation.report.executive_summary "
                             "(fewer words, not a smaller font).")
        if executive_only and doc.page != 1:
            raise ValueError("The Executive Summary must fit on one page. Shorten presentation.report.executive_summary.")
        if not executive_only:
            found = {x.replace(",", "") for x in _NUM.findall(" ".join(part_text["II"]))}
            missing = [x for x in dict.fromkeys(_NUM.findall(" ".join(part_text["I"]))) if x.replace(",", "") not in found]
            if missing:
                raise ValueError("Every number in the Executive Summary must also appear in the Management Report; missing: "
                                 + ", ".join(missing))
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, destination)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return destination


def _is_page(record):
    from pestel import is_fund_page
    return is_fund_page(record)


def _worked_example(run, coeff, half):
    top = next((d for d in run.metrics["ranked_drivers"] if d["contribution_low_points"]), None)
    if not top or top["holding_id"] not in run.rows:
        return None
    row = run.rows[top["holding_id"]]
    lows = {r["domain"]: r["severity_low"] for r in row["domain_rows"]}
    w = Fraction(str(run.inv[top["holding_id"]]["weight_pct_nav"]))
    q = sum(Fraction(str(coeff[d])) * lows[d] for d in coeff) / 3
    value = (w - half) * q
    if abs(float(value) - top["contribution_low_points"]) > 1e-9:
        return None
    terms = " + ".join(f"{coeff[d]:g}\u00d7{lows[d]}" for d in coeff)
    wtxt = f"({float(w):g} \u2212 {float(half):g})" if half else f"{float(w):g}"
    return (f'{_short(run.appendix[top["holding_id"]]["security_name"])}: {wtxt} \u00d7 ({terms}) / 3 = '
            f'{float(value):.3f} index points, matching the calculator.')
