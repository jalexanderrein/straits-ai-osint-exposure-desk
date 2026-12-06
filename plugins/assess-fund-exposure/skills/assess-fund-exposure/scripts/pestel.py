#!/usr/bin/env python3
"""PESTEL scenario runner utilities. Codex performs the research and role calls."""
import argparse
import json
import os
import re
import sys
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True

from contracts import REFERENCE, load_contracts, validate_contract
from workflow import restricted_headline, validate_run


def read_json(filename):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON field {key}")
            result[key] = value
        return result
    with Path(filename).open(encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=unique,
                         parse_constant=lambda n: reject(f"Invalid JSON number {n}"))


def reject(message):
    raise ValueError(message)


def split_trace(trace):
    if isinstance(trace, list):
        return trace, []
    if isinstance(trace, dict) and isinstance(trace.get("events"), list):
        evidence = trace.get("initial_evidence", [])
        if not isinstance(evidence, list):
            raise ValueError("initial_evidence must be a list of Evidence objects")
        return trace["events"], evidence
    raise ValueError("Use a JSON array of role responses or an object with events and initial_evidence")


def prompt(role):
    source = (REFERENCE / "prompt-pack.md").read_text(encoding="utf-8")
    match = re.search(r"^### Agent " + re.escape(role) + r"\. [^\n]*\n\n```text\n(.*?)\n```", source, re.M | re.S)
    if match is None:
        raise ValueError(f"No prompt for role {role}")
    return match.group(1)


def markdown(report):
    def safe(value):
        return str(value).replace("|", "\\|").replace("\n", " ")
    def table(rows):
        lines = ["| Security | Fund NAV | Assessment | Direction | Peak severity (0–3) | Driver and evidence |",
                 "|---|---:|---|---|---|---|"]
        for h in rows:
            weight = h["weight_pct_nav"]
            severity = h["peak_severity"]
            bounds = str(severity["low"]) if severity["low"] == severity["high"] else f'{severity["low"]}–{severity["high"]}'
            reason = " ".join(v for v in [h["principal_mechanism"], h["qualification"], ", ".join(h["source_ids"])] if v)
            lines.append("| " + " | ".join(map(safe, [h["security_name"], "Unknown" if weight is None else f"{weight:g}%",
                        h["material_status"].replace("_", " "), h["material_direction"] or "—", bounds, reason])) + " |")
        return "\n".join(lines)
    brief = report["scenario_brief"]
    metrics = report["exposure_metrics"]
    def span(b, unit):
        if b is None:
            return "Unavailable"
        low, high = b["low"], b["high"]
        if high is None:
            return f"At least {low:.1f}{unit}"
        if low == high:
            return f"{low:.1f}{unit}"
        return f"{low:.1f}–{high:.1f}{unit}"
    grade = metrics["grade_or_range"]
    grade_label = "Unavailable" if not grade else grade["low"] if grade["low"] == grade["high"] else grade["low"]+" to "+grade["high"]
    lines = ["# Fund scenario exposure", report["headline"], "## Portfolio result",
             "| Measure | Result |\n|---|---:|\n" +
             "\n".join("| "+k+" | "+v+" |" for k,v in [
                ("Exposure grade",grade_label),("Confirmed material stock holdings", str(metrics["confirmed_count"])),
                ("Full stock inventory", "Unknown" if metrics["total_stock_count"] is None else str(metrics["total_stock_count"])),
                ("Disclosed stock count",str(metrics["disclosed_stock_count"])),("Unresolved stock count",str(metrics["unresolved_count"])),
                ("Stock-count exposure",span(metrics["breadth_pct_bounds"],"%")),("Exposed fund NAV",span(metrics["exposed_nav_pct_bounds"],"%")),
                ("Exposure index",span(metrics["index_bounds"]," points"))]),
             "## Scenario and horizon",brief["scenario_summary"]]
    if report["holdings_as_of"]:
        lines.append("Holdings as of "+ report["holdings_as_of"]+".")
    lines.append("\n".join("- "+x["text"]+" ("+x["kind"].replace("_"," ")+")" for x in brief["assumptions"]))
    lines += ["## PESTEL allocation", "\n".join("- **"+d["domain"]+" "+str(d["weight_pct"])+"%** — "+d["reason"] for d in brief["domain_weights_and_reasons"])]
    lines += [c["explanation"]+" "+", ".join(c["source_ids"]) for c in brief["key_chains"]]
    if brief["analog_note"]:
        analog = brief["analog_note"]
        lines += [analog["mechanism"]+" "+analog["important_difference"]+" "+", ".join(analog["source_ids"])]
    lines += ["## Holding-level drivers",table(report["driver_table"]),report["direction_summary"]]
    limits = list(dict.fromkeys(report["review_disposition"]["release_qualifications"]+report["limitations"]+metrics["qualifications"]+brief["uncertainty"]))
    if limits:
        lines += ["## Qualifications","\n".join("- "+v for v in limits)]
    if report["change_indicators"]:
        lines += ["## What could change the assessment","\n".join("- "+v["observation"]+" "+v["why_it_matters"] for v in report["change_indicators"])]
    lines += ["## Holdings appendix",table(report["holdings_appendix"])]
    if report["sources"]:
        lines += ["## Sources","\n".join("- **"+v["id"]+"** — "+". ".join(str(x) for x in
            [v["publisher"],v["title"],v["available_on"],v["passage_locator"],v["locator"]] if x) for v in report["sources"])]
    return "\n\n".join(x for x in lines if x)


def is_fund_page(record):
    url = urlsplit(record["locator"])
    if url.scheme not in ("http", "https") or not url.hostname:
        return False
    descriptor = record["title"].lower()
    location = (url.path + "?" + url.query).lower()
    if any(x in location for x in (".csv", ".pdf", ".xlsx", ".xls", ".json", "filetype=", "download")):
        return False
    return (bool(re.search(r"\b(overview|product page|fund page|fund website|fund profile)\b", descriptor))
            or ("/products/" in url.path.lower() and "holdings" not in descriptor))


def selected_research(events, report, presentation):
    # The wrapper selects sources for display; only documents actually cited by
    # an analyst and present in the reviewed source list are eligible.
    selected = (presentation or {}).get("scenario_source_ids", [])
    if not isinstance(selected, list) or not all(isinstance(s, str) for s in selected):
        raise ValueError("presentation.scenario_source_ids must be a list of evidence IDs.")
    used = set()
    for event in events:
        payload = event.get("payload") or {}
        if event["role"] in ("4a", "4b", "4c", "4d", "4e", "4f"):
            for finding in payload.get("findings", []):
                used.update(finding["source_ids"])
        elif event["role"] == "2":
            for analogue in payload.get("analogs", []):
                used.update(analogue["source_ids"])
    used.update(s for chain in report["scenario_brief"]["key_chains"] for s in chain["source_ids"])
    eligible = used.intersection(s["id"] for s in report["sources"])
    if not set(selected) <= eligible:
        raise ValueError("Scenario research on the PDF must be cited in the analysis and released source ledger.")
    return list(dict.fromkeys(selected))


def write_workflow_report(events, initial, destination, presentation, executive_only, revision=None):
    from three_part_report import write_three_part_report
    write_three_part_report(events, initial, destination, presentation, revision, executive_only)


def select_pdf_runtime():
    if all(find_spec(name) is not None for name in ("reportlab", "pypdf")):
        return
    # Work hosts may launch scripts with the system interpreter. Prefer the
    # host-provided interpreter when the report dependencies are installed there.
    bundled = os.environ.get("CODEX_PRIMARY_RUNTIME_PYTHON")
    candidate = Path(bundled) if bundled else Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
    if candidate.is_file() and candidate.resolve() != Path(sys.executable).resolve():
        os.execv(str(candidate), [str(candidate), str(Path(__file__).resolve()), *sys.argv[1:]])
    raise ValueError("Use a Python interpreter with ReportLab and pypdf to generate the complete workflow PDF.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    cmd = subs.add_parser("prompt", help="Read one complete approved role prompt")
    cmd.add_argument("role")
    cmd = subs.add_parser("check", help="Check a single role response against its exact contract")
    cmd.add_argument("response")
    for name, desc in [("validate","Audit an ordered run trace"),("calculate","Calculate a portfolio from a trace through Agent 6"),
                       ("report","Render a challenged and released fund report as a three-part PDF")]:
        cmd = subs.add_parser(name, help=desc)
        cmd.add_argument("trace")
        if name == "validate":
            cmd.add_argument("--final", action="store_true", help="Require reviewed release")
        if name == "report":
            cmd.add_argument("--pdf", metavar="OUTPUT.pdf", help="Save the three-part report (Executive Summary, Management Report, Technical Report) as one PDF")
            cmd.add_argument("--summary-only", action="store_true", help="With --pdf, export only Part I, the one-page Executive Summary")
    cmd = subs.add_parser("fixture", help="Emit a labeled synthetic replay as JSON")
    cmd.add_argument("variant", choices=["complete","missing"])
    subs.add_parser("self-test", help="Run known-answer and invalid-handoff checks")
    args = parser.parse_args()
    if getattr(args, "summary_only", False) and not args.pdf:
        parser.error("--summary-only requires --pdf OUTPUT.pdf")
    if args.command == "prompt":
        print(prompt(args.role))
        return
    schemas = load_contracts()
    if args.command == "self-test":
        from regression import run_checks
        result = run_checks(schemas)
    elif args.command == "fixture":
        from fixtures import make_case
        result = make_case(args.variant == "missing")
    elif args.command == "check":
        env = read_json(args.response)
        if not isinstance(env,dict) or env.get("role") not in schemas:
            raise ValueError("A known role is required")
        validate_contract(schemas[env["role"]],env)
        result = {"role":env["role"],"structure":"valid"}
    else:
        trace = read_json(args.trace)
        events,initial = split_trace(trace)
        state = validate_run(events, schemas, final=args.command == "report" or getattr(args, "final", False), initial_evidence=initial)
        if args.command == "report":
            report = events[-1]["payload"]
            review = next(e["payload"] for e in reversed(events) if e["role"] == "8")
            approved = restricted_headline(review, state["metrics"])
            if args.pdf:
                destination = Path(args.pdf)
                if destination.suffix.lower() != ".pdf" or destination.resolve() == Path(args.trace).resolve():
                    raise ValueError("Choose a separate .pdf output file.")
                select_pdf_runtime()
                write_workflow_report(events, initial, destination,
                                      trace.get("presentation") if isinstance(trace, dict) else None, args.summary_only,
                                      trace.get("research_revision") if isinstance(trace, dict) else None)
                print(destination)
                return
            if approved:
                notes = [note for note in review["release_qualifications"] if not note.startswith("Approved headline: ")]
                print("# Qualified fund exposure assessment\n\n" + approved)
                if notes:
                    print("\n## Review qualifications\n\n" + "\n".join("- "+note for note in notes))
            else:
                print(markdown(report))
            return
        if args.command == "calculate" and state["metrics"] is None:
            raise ValueError("Metrics require an assessment for every disclosed security and active domain")
        result = state["metrics"] if args.command == "calculate" else state
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, AssertionError) as exc:
        print(f"PESTEL: {exc}", file=sys.stderr)
        sys.exit(1)
