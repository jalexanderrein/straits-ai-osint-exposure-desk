#!/usr/bin/env python3
"""straits.ai OSINT Exposure Desk: MCP server for the assess-fund-exposure engine.

A dependency-free Model Context Protocol server (JSON-RPC 2.0 over stdio,
newline-delimited). It exposes the PESTEL fund-exposure engine bundled in
../skills/assess-fund-exposure so any MCP client (Claude Code, Claude Desktop,
Cursor and others) can call it.

The calling model does the research and role calls. This server supplies the
approved role prompts, checks each response against its contract, validates
the ordered run trace, calculates portfolio metrics deterministically and
renders the three-part PDF report.

Run:  python3 mcp/server.py            (stdio MCP server)
      python3 mcp/server.py --self-check  (local smoke test, no client needed)

Copyright (c) 2026 Joseph Alexander Rein. MIT License.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SERVER_NAME = "straits-osint-exposure-desk"
SERVER_VERSION = "0.3.0"
SUPPORTED_PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]

HERE = Path(__file__).resolve().parent


def _locate() -> tuple[Path, Path]:
    """Find the bundled skill and example runs.

    Layouts: installed Python package (skill/ and examples/ beside this file),
    Claude Code plugin (CLAUDE_PLUGIN_ROOT) or a clone of the repository.
    """
    if (HERE / "skill" / "scripts" / "pestel.py").exists():
        return HERE / "skill", HERE / "examples"
    root = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or HERE.parent)
    return root / "skills" / "assess-fund-exposure", root.parent.parent / "examples"


SKILL_DIR, EXAMPLES_DIR = _locate()
PESTEL = SKILL_DIR / "scripts" / "pestel.py"
ROLES = ["0", "1", "2", "3", "4a", "4b", "4c", "4d", "4e", "4f", "5", "6",
         "6F1", "6F2", "6F3", "6F4", "6F", "7A", "7B", "8"]
ROLE_NAMES = {
    "0": "Scenario clarifier", "1": "Holdings identifier", "2": "Historical analogs",
    "3": "PESTEL domain weights", "4a": "Political specialist", "4b": "Economic specialist",
    "4c": "Social specialist", "4d": "Technological specialist", "4e": "Environmental specialist",
    "4f": "Legal specialist", "5": "Effect compiler", "6": "Holding assessor",
    "6F1": "Accounting analyst", "6F2": "Treasury analyst", "6F3": "Trading and markets analyst",
    "6F4": "Finance operations and forecasting analyst", "6F": "Financial Analyst (advisory)",
    "7A": "Scenario brief", "7B": "Report drafter", "8": "Challenger and release reviewer",
}
TIMEOUT_S = 600


# ---------------------------------------------------------------- engine calls

def _python() -> str:
    return sys.executable or "python3"


def _run(args: list[str]) -> dict:
    """Run pestel.py with args from the skill directory; return a result dict."""
    if not PESTEL.exists():
        return {"ok": False, "exit_code": -1, "output": f"Engine not found at {PESTEL}"}
    try:
        proc = subprocess.run([_python(), str(PESTEL), *args], cwd=str(SKILL_DIR),
                              capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return {"ok": False, "exit_code": -1, "output": f"Timed out after {TIMEOUT_S}s"}
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    text = out if not err else (out + ("\n\n" if out else "") + err)
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode, "output": text}


def _materialize(arguments: dict, obj_key: str, path_key: str) -> tuple[str, str | None]:
    """Return a file path for an inline JSON object or a supplied path.

    The second value is a temporary file to delete afterwards, if one was made.
    """
    path = arguments.get(path_key)
    obj = arguments.get(obj_key)
    if path:
        p = Path(os.path.expanduser(str(path)))
        if not p.is_absolute():
            base = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
            p = (base / p).resolve()
        if not p.exists():
            raise ValueError(f"{path_key} does not exist: {p}")
        return str(p), None
    if obj is None:
        raise ValueError(f"Provide either {path_key} (a JSON file) or {obj_key} (an inline JSON object).")
    if isinstance(obj, str):
        obj = json.loads(obj)
    fd, tmp = tempfile.mkstemp(prefix="pestel-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return tmp, tmp


def _with_file(arguments: dict, obj_key: str, path_key: str, build_args) -> dict:
    path, tmp = _materialize(arguments, obj_key, path_key)
    try:
        return _run(build_args(path))
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _examples() -> dict[str, Path]:
    if not EXAMPLES_DIR.exists():
        return {}
    return {p.name.replace(".trace.json", ""): p for p in sorted(EXAMPLES_DIR.glob("*.trace.json"))}


# ---------------------------------------------------------------- tool handlers

def tool_start_assessment(a: dict) -> dict:
    fund = str(a.get("fund", "")).strip()
    scenario = str(a.get("scenario", "")).strip()
    if not fund or not scenario:
        raise ValueError("fund and scenario are required.")
    plan = {
        "run_context": {
            "fund": fund,
            "scenario_text": scenario,
            "horizon": a.get("horizon") or "12 months (Agent 0 default) unless the user sets one",
            "evidence_cutoff": a.get("cutoff"),
            "prompt_version": "0.3",
            "rubric_version": "0.1",
            "trace_format": "JSON list of role responses in execution order, or {\"events\": [...], \"presentation\": {...}}",
        },
        "sequence": [
            {"step": 1, "roles": ["0", "1"], "do": "Clarify the scenario; load dated issuer holdings with weight basis."},
            {"step": 2, "roles": ["2", "3"], "do": "Historical analogs; six integer PESTEL weights summing to 100."},
            {"step": 3, "roles": ["4a", "4b", "4c", "4d", "4e", "4f"], "do": "Run each specialist whose domain weight is positive (POL, ECO, SOC, TEC, ENV, LEG)."},
            {"step": 4, "roles": ["5", "6", "7A"], "do": "Compile effects; assess every disclosed equity with sourced issuer links; scenario brief."},
            {"step": 5, "tool": "calculate_metrics", "do": "Deterministic PortfolioMetrics from the trace through Agent 6."},
            {"step": 6, "roles": ["6F1", "6F2", "6F3", "6F4", "6F"], "do": "Advisory Financial Analyst (at least three subagents); it must not change index, grades or counts."},
            {"step": 7, "roles": ["7B", "8", "7B"], "do": "Draft, independent challenge (one consolidated revision allowed), final release."},
            {"step": 8, "tool": "validate_trace", "do": "validate_trace with final=true."},
            {"step": 9, "tool": "render_report", "do": "Add presentation.report, then render the three-part PDF."},
        ],
        "how_to_run_a_role": "Call get_role_prompt(role), send that exact block with its named input records and dated sources, then check_response on the JSON reply before appending it to the trace.",
        "rules": [
            "Cite dated issuer filings, holdings files or publications; a search result alone cannot support an issuer-specific call.",
            "Keep confirmed, below-threshold and unresolved holdings separate; never invent data.",
            "Withhold a numeric result if the rubric cannot be applied reliably.",
            "Research output only, not investment advice.",
        ],
        "roles": {r: ROLE_NAMES[r] for r in ROLES},
        "full_instructions": str(SKILL_DIR / "SKILL.md"),
    }
    return {"ok": True, "output": json.dumps(plan, indent=2)}


def tool_get_role_prompt(a: dict) -> dict:
    role = str(a.get("role", "")).strip()
    if role not in ROLES:
        raise ValueError(f"Unknown role {role!r}. Valid roles: {', '.join(ROLES)}")
    return _run(["prompt", role])


def tool_check_response(a: dict) -> dict:
    return _with_file(a, "response", "response_path", lambda p: ["check", p])


def tool_validate_trace(a: dict) -> dict:
    final = bool(a.get("final", False))
    return _with_file(a, "trace", "trace_path", lambda p: ["validate", p] + (["--final"] if final else []))


def tool_calculate_metrics(a: dict) -> dict:
    return _with_file(a, "trace", "trace_path", lambda p: ["calculate", p])


def tool_render_report(a: dict) -> dict:
    out = a.get("output_pdf")
    if not out:
        raise ValueError("output_pdf is required, e.g. /path/to/FUND_Scenario_YYYY-MM-DD.pdf")
    out_path = Path(os.path.expanduser(str(out)))
    if not out_path.is_absolute():
        out_path = (Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    extra = ["--summary-only"] if a.get("summary_only") else []
    res = _with_file(a, "trace", "trace_path", lambda p: ["report", p, "--pdf", str(out_path), *extra])
    if res["ok"]:
        res["output"] = (res["output"] + "\n" if res["output"] else "") + f"PDF written to {out_path}"
    return res


def tool_list_examples(a: dict) -> dict:
    rows = []
    for name, path in _examples().items():
        res = _run(["validate", str(path), "--final"])
        summary = {"name": name, "trace_path": str(path), "valid_final": res["ok"]}
        try:
            d = json.loads(res["output"])
            m = d.get("metrics", {})
            summary.update({
                "run_id": d.get("run_id"),
                "assessed_holdings": d.get("assessed_holdings"),
                "release": d.get("release"),
                "index_bounds": m.get("index_bounds"),
                "grade_or_range": m.get("grade_or_range"),
                "confirmed_count": m.get("confirmed_count"),
                "unresolved_count": m.get("unresolved_count"),
                "exposed_nav_pct_bounds": m.get("exposed_nav_pct_bounds"),
            })
        except (ValueError, AttributeError):
            summary["detail"] = res["output"][:500]
        rows.append(summary)
    return {"ok": True, "output": json.dumps(rows, indent=2)}


def tool_get_fixture(a: dict) -> dict:
    kind = a.get("kind", "complete")
    if kind not in ("complete", "missing"):
        raise ValueError("kind must be 'complete' or 'missing'")
    return _run(["fixture", kind])


def tool_self_test(a: dict) -> dict:
    return _run(["self-test"])


TRACE_INPUT = {
    "trace_path": {"type": "string", "description": "Path to a run-trace JSON file (absolute, or relative to the project directory)."},
    "trace": {"type": ["object", "array"], "description": "Inline run trace: a list of role responses, or an object with an events list. Use instead of trace_path."},
}

TOOLS = [
    {
        "name": "start_assessment",
        "title": "Start a fund exposure assessment",
        "description": "Begin assessing how a scenario (war, sanctions, export ban, disaster, regulation) reaches every holding in a fund. Returns the run context, the ordered 20-role PESTEL workflow and the rules. Then run each role with get_role_prompt and check_response.",
        "inputSchema": {"type": "object", "properties": {
            "fund": {"type": "string", "description": "Fund ticker or name, e.g. QQQ or GTEK."},
            "scenario": {"type": "string", "description": "The user's exact scenario text."},
            "horizon": {"type": "string", "description": "Optional horizon, e.g. '12 months' or '5 years'."},
            "cutoff": {"type": "string", "description": "Optional evidence cutoff date (YYYY-MM-DD)."},
        }, "required": ["fund", "scenario"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_start_assessment,
    },
    {
        "name": "get_role_prompt",
        "title": "Get a role prompt",
        "description": "Return the complete approved instruction block for one workflow role (prompt pack v0.3). Roles: " + ", ".join(f"{r} {ROLE_NAMES[r]}" for r in ROLES) + ".",
        "inputSchema": {"type": "object", "properties": {"role": {"type": "string", "enum": ROLES}}, "required": ["role"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_get_role_prompt,
    },
    {
        "name": "check_response",
        "title": "Check one role response",
        "description": "Check a single role response against its exact JSON contract (structure only).",
        "inputSchema": {"type": "object", "properties": {
            "response_path": {"type": "string", "description": "Path to the response JSON file."},
            "response": {"type": "object", "description": "Inline response object. Use instead of response_path."},
        }},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_check_response,
    },
    {
        "name": "validate_trace",
        "title": "Validate a run trace",
        "description": "Audit an ordered run trace: handoffs, contracts, routing, recomputed financial formulas and review state. Set final=true for a completed, reviewed release. Reports the earliest failing stage and rule.",
        "inputSchema": {"type": "object", "properties": {**TRACE_INPUT, "final": {"type": "boolean", "default": False, "description": "Require a challenged and released run."}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_validate_trace,
    },
    {
        "name": "calculate_metrics",
        "title": "Calculate portfolio exposure metrics",
        "description": "Deterministically calculate PortfolioMetrics from a trace through Agent 6: exposure index bounds and grade, breadth, exposed NAV, direction breakdown, ranked drivers and qualifications.",
        "inputSchema": {"type": "object", "properties": TRACE_INPUT},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_calculate_metrics,
    },
    {
        "name": "render_report",
        "title": "Render the three-part PDF report",
        "description": "Render a challenged and released trace as one PDF: Part I one-page Executive Summary, Part II Management Report, Part III Technical Report with workflow, agent findings and linked sources.",
        "inputSchema": {"type": "object", "properties": {
            **TRACE_INPUT,
            "output_pdf": {"type": "string", "description": "Where to write the PDF, e.g. reports/QQQ_Export-Ban_2026-12-05.pdf"},
            "summary_only": {"type": "boolean", "default": False, "description": "Export only the one-page Executive Summary."},
        }, "required": ["output_pdf"]},
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        "handler": tool_render_report,
    },
    {
        "name": "list_examples",
        "title": "List bundled example runs",
        "description": "List the fully reviewed example runs bundled with the Python package or repository (GTEK Taiwan chip loss; QQQ US AI-chip export ban) with their validated headline metrics and trace paths, for trying calculate_metrics, validate_trace and render_report.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_list_examples,
    },
    {
        "name": "get_fixture",
        "title": "Get a synthetic fixture",
        "description": "Emit a labeled synthetic replay trace as JSON ('complete' or 'missing') for testing.",
        "inputSchema": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["complete", "missing"], "default": "complete"}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_get_fixture,
    },
    {
        "name": "self_test",
        "title": "Run the engine self-test",
        "description": "Run the known-answer scenarios and invalid-handoff checks against the real calculator and validator.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "handler": tool_self_test,
    },
]
TOOL_INDEX = {t["name"]: t for t in TOOLS}

PROMPTS = [{
    "name": "assess-fund-exposure",
    "title": "Assess fund exposure to a scenario",
    "description": "Run the full PESTEL fund-exposure workflow and deliver the three-part PDF report.",
    "arguments": [
        {"name": "fund", "description": "Fund ticker or name", "required": True},
        {"name": "scenario", "description": "Scenario text", "required": True},
    ],
}]

RESOURCE_FILES = {
    "skill://assess-fund-exposure/SKILL.md": SKILL_DIR / "SKILL.md",
    "skill://assess-fund-exposure/references/prompt-pack.md": SKILL_DIR / "references" / "prompt-pack.md",
    "skill://assess-fund-exposure/references/three-part-report.md": SKILL_DIR / "references" / "three-part-report.md",
    "skill://assess-fund-exposure/references/financial-formulas.md": SKILL_DIR / "references" / "financial-formulas.md",
    "skill://assess-fund-exposure/references/contracts.json": SKILL_DIR / "references" / "contracts.json",
}


# ---------------------------------------------------------------- JSON-RPC

def _tool_list() -> list[dict]:
    return [{k: v for k, v in t.items() if k != "handler"} for t in TOOLS]


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    is_request = "id" in msg

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result} if is_request else None

    def fail(code, message):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}} if is_request else None

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return ok({
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False},
                             "resources": {"listChanged": False, "subscribe": False}},
            "serverInfo": {"name": SERVER_NAME, "title": "straits.ai OSINT Exposure Desk", "version": SERVER_VERSION},
            "instructions": "Assess how a world event reaches every holding in a fund. Start with start_assessment, "
                            "run each role via get_role_prompt and check_response, then calculate_metrics, "
                            "validate_trace(final=true) and render_report. Try list_examples first for a demo.",
        })
    if method in ("notifications/initialized", "notifications/cancelled", "initialized"):
        return None
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": _tool_list()})
    if method == "tools/call":
        name = params.get("name")
        tool = TOOL_INDEX.get(name)
        if not tool:
            return fail(-32602, f"Unknown tool: {name}")
        try:
            res = tool["handler"](params.get("arguments") or {})
        except Exception as exc:  # report tool errors to the model, not as protocol errors
            return ok({"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True})
        return ok({"content": [{"type": "text", "text": res.get("output") or "(no output)"}],
                   "isError": not res.get("ok", False)})
    if method == "prompts/list":
        return ok({"prompts": PROMPTS})
    if method == "prompts/get":
        if params.get("name") != "assess-fund-exposure":
            return fail(-32602, "Unknown prompt")
        args = params.get("arguments") or {}
        text = (f"Use the assess-fund-exposure workflow to assess fund {args.get('fund', '<fund>')} against this "
                f"scenario: {args.get('scenario', '<scenario>')}. Call start_assessment first, run every role with its "
                "approved prompt and dated sources, validate the final trace, and deliver the three-part PDF report. "
                "Use verifiable citations and no invented data.")
        return ok({"description": PROMPTS[0]["description"],
                   "messages": [{"role": "user", "content": {"type": "text", "text": text}}]})
    if method == "resources/list":
        return ok({"resources": [{"uri": u, "name": p.name, "mimeType": "application/json" if p.suffix == ".json" else "text/markdown"}
                                 for u, p in RESOURCE_FILES.items() if p.exists()]})
    if method == "resources/read":
        uri = params.get("uri")
        p = RESOURCE_FILES.get(uri)
        if not p or not p.exists():
            return fail(-32002, f"Resource not found: {uri}")
        return ok({"contents": [{"uri": uri, "mimeType": "application/json" if p.suffix == ".json" else "text/markdown",
                                 "text": p.read_text(encoding="utf-8")}]})
    if not is_request:
        return None
    return fail(-32601, f"Method not found: {method}")


def serve() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            if isinstance(msg, list):
                replies = [r for r in (handle(m) for m in msg) if r]
                reply = replies or None
            else:
                reply = handle(msg)
        if reply:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


def self_check() -> int:
    """Exercise the protocol and every read-only tool without a client."""
    init = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    names = [t["name"] for t in handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
    print("server:", init["result"]["serverInfo"]["name"], "protocol", init["result"]["protocolVersion"])
    print("tools:", ", ".join(names))
    failures = 0
    checks = [("self_test", {}), ("get_role_prompt", {"role": "6F2"}), ("list_examples", {}),
              ("start_assessment", {"fund": "QQQ", "scenario": "US bans Nvidia and AMD AI-chip exports"})]
    for path in _examples().values():
        checks.append(("calculate_metrics", {"trace_path": str(path)}))
    for name, args in checks:
        r = handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
        status = "FAIL" if r["isError"] else "ok"
        failures += r["isError"]
        print(f"{status:4} {name} {json.dumps(args)[:60]} -> {len(r['content'][0]['text'])} chars")
    return 1 if failures else 0


def main() -> None:
    if "--version" in sys.argv:
        print(f"{SERVER_NAME} {SERVER_VERSION}")
        return
    if "--self-check" in sys.argv:
        sys.exit(self_check())
    serve()


if __name__ == "__main__":
    main()
