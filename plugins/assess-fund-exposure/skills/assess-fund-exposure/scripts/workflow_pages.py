"""Build readable workflow sections from a validated, reviewed PESTEL run."""
from collections import Counter, defaultdict

from agent_sections import Section, agent_section
from brief_content import assessment_parts, holding_weight_label
from brief_explanations import plain_limits
from fin_formulas import AREAS, FORMULAS
from workflow import SPECIALISTS, restricted_headline


_DOMAINS = {
    "POL": "Political", "ECO": "Economic", "SOC": "Social",
    "TEC": "Technological", "ENV": "Environmental", "LEG": "Legal",
}


def _block(heading, paragraphs, sources=()):
    return heading, list(dict.fromkeys(p for p in paragraphs if p)), list(dict.fromkeys(sources))


def _tidy(value):
    return value.replace("_", " ")


def _span(bounds, unit):
    if bounds is None:
        return "unavailable"
    low, high = bounds["low"], bounds["high"]
    def label(n):
        return f"{n:,.2f}".rstrip("0").rstrip(".") + unit
    if high is None:
        return "at least " + label(low)
    if low == high:
        return label(low)
    return label(low) + " to " + label(high)


def _scenario(scenario):
    blocks = [_block("Scenario assessed", [scenario["conditional_statement"]])]
    if scenario["analyst_assumptions"]:
        blocks.append(_block("Assumptions carried into the analysis", scenario["analyst_assumptions"]))
    if scenario["open_uncertainties"]:
        blocks.append(_block("Open questions", scenario["open_uncertainties"]))
    return blocks


def _fund(fund):
    n = len(fund["holdings"])
    date = fund["holdings_as_of"] or "an unspecified date"
    basis = fund["reconciliation"]["weight_basis"]
    return [_block("Holdings used in this assessment", [
        f'{fund["fund_name"]}. The {_tidy(fund["inventory_status"])} inventory contained {n:,} '
        f'stock securities as of {date}.', "The holdings source specifies this valuation basis. " + basis.rstrip(".") + ".",
        *fund["unresolved_items"]], fund["source_ids"])]


def _precedents(analogues):
    if not analogues["analogs"]:
        return [_block("Historical comparisons", ["No historical comparison was recorded.", *analogues["limits"]])]
    blocks = []
    for index, analog in enumerate(analogues["analogs"], 1):
        blocks.append(_block(f'Comparison {index} · {analog["event"]}', [
            analog["dates"], analog["observed_change_or_null"], analog["mechanism"],
            *analog["similarities"], *analog["important_differences"]], analog["source_ids"]))
    lessons = []
    for lesson in analogues["transferable_lessons"]:
        # Some traces use an internal ID to refer back to a comparison.
        for index, analog in enumerate(analogues["analogs"], 1):
            lesson = lesson.replace(analog["analog_id"], f"Historical comparison {index}")
        lessons.append(lesson)
    if lessons or analogues["limits"]:
        blocks.append(_block("Lessons for this scenario", [*lessons, *analogues["limits"]],
                             [s for a in analogues["analogs"] for s in a["source_ids"]]))
    return blocks


def _routing(router):
    blocks = [_block("Activation and relative importance", [
        "A positive weight activates the specialist. The percentages express the relative importance "
        "of each channel under the scenario. They are separate from the share of the fund invested in any stock."])]
    for row in router["domains"]:
        weight, code = row["weight_pct"], row["code"]
        dispatch = "Agent " + SPECIALISTS[code] + " activated" if weight else "skipped"
        blocks.append(_block(f'{_DOMAINS[code]} · {weight:g}% · {dispatch}', [row["mechanism_or_zero_reason"]]))
    blocks.append(_block("Why these weights could change", [router["boundary_call"], *router["sensitive_assumptions"]]))
    return blocks


def _specialists(router, history):
    sections = []
    for row in router["domains"]:
        domain = row["code"]
        code = SPECIALISTS[domain]
        if not row["weight_pct"]:
            reason = _block("Skipped in this scenario", [
                f'The router assigned {_DOMAINS[domain].lower()} a weight of 0%.',
                row["mechanism_or_zero_reason"]])
            sections.append(agent_section(code, [reason], status="skipped"))
            continue
        blocks = []
        attempts = history[code]
        latest = attempts[-1] if attempts else {}
        payload = latest.get("payload")
        if not payload:
            blocks.append(_block("Result unavailable", ["No usable specialist result was recorded.", *latest.get("gaps", [])]))
            sections.append(agent_section(code, blocks, status="active"))
            continue
        if not payload["findings"]:
            blocks.append(_block("Specialist conclusion", [payload["no_findings_reason"], *latest["gaps"]]))
        for idx, finding in enumerate(payload["findings"], 1):
            findings = [finding["transmission"], finding["endpoint"], finding["applicable_if"]]
            directions = finding["direction_for_issuer_type"]
            if directions:
                findings.extend(r["direction"].capitalize() + " exposure · " + r["issuer_type"].rstrip(".") + "."
                                for r in directions)
            if finding["offsets_or_counterevidence"]:
                findings.extend(finding["offsets_or_counterevidence"])
            blocks.append(_block(f"Finding {idx}", findings, finding["source_ids"]))
        for question in payload["cross_domain_questions"]:
            blocks.append(_block("Question for the " + _DOMAINS[question["to_domain"]].lower() + " specialist",
                                 [question["question"]]))
        if latest["gaps"] and payload["findings"]:
            blocks.append(_block("Remaining gaps", latest["gaps"]))
        sections.append(agent_section(code, blocks, status="active"))
    return sections


def _compilation(events, history):
    final = history["5"][-1]["payload"]
    blocks = []
    for idx, attempt in enumerate(events):
        if attempt["role"] != "5":
            continue
        for request in attempt["requests"]:
            code = request["to"]
            blocks.append(_block(f"Clarification requested from Agent {code}", [request["question_or_fix"]]))
            if code not in SPECIALISTS.values():
                continue
            previous = next((e["payload"] for e in reversed(events[:idx]) if e["role"] == code and e["payload"]), None)
            next_handoff = next((i for i in range(idx + 1, len(events)) if events[i]["role"] == "5"), len(events))
            response = next((e["payload"] for e in events[idx + 1:next_handoff] if e["role"] == code and e["payload"]), None)
            if previous is None or response is None:
                continue
            prior = {f["finding_id"]: f for f in previous["findings"]}
            after = {f["finding_id"]: f for f in response["findings"]}
            changes = ["The specialist added a finding on " + f["endpoint"].rstrip(".") + "."
                       for key, f in after.items() if key not in prior]
            changes += ["The specialist revised its finding on " + f["endpoint"].rstrip(".") + "."
                        for key, f in after.items() if key in prior and f != prior[key]]
            changes += ["The specialist removed its earlier finding on " + f["endpoint"].rstrip(".") + "."
                        for key, f in prior.items() if key not in after]
            if changes:
                blocks.append(_block("Response from Agent " + code, changes,
                                     [sid for key, f in after.items() if prior.get(key) != f for sid in f["source_ids"]]))
    effects = final["effects"]
    summary = [f"The compiler retained {len(effects)} distinct effects. Each effect has one domain owner. "
               "The holding-level analyst uses the largest supported severity within a domain and applies each domain weight once."]
    for item in final["merge_log"]:
        if item["decision"] not in ("assign_owner",):
            summary.append(item["rationale"])
    summary += [f'{_DOMAINS[b["domain"]]} · {_tidy(b["evidence_status"])}' for b in final["buckets"]
                if b["evidence_status"] != "assessed"]
    for dispute in final["unresolved_disagreements"]:
        summary.extend([*dispute["competing_interpretations"], dispute["possible_score_impact"]])
    blocks.append(_block("Combining overlapping findings", summary))
    for bucket in final["buckets"]:
        owned = [e for e in effects if e["owner_domain"] == bucket["domain"]]
        if owned:
            blocks.append(_block(_DOMAINS[bucket["domain"]] + " · Effects retained",
                                 [e["endpoint"] for e in owned], [s for e in owned for s in e["source_ids"]]))
    return blocks


def _holdings(history, fund, report):
    rows = report["holdings_appendix"]
    counts = Counter(row["material_status"] for row in rows)
    blocks = [_block("Applying the findings to stocks", [
        f'Across {len(rows):,} disclosed stocks, {counts["confirmed"]:,} met the material-exposure threshold, '
        f'{counts["below_threshold"]:,} fell below it and {counts["unresolved"]:,} remained unresolved. '
        "A confirmed holding needs a documented link to a meaningful business change and at least medium confidence."])]
    inventory = {r["holding_id"]: r for r in fund["holdings"]}
    inventory_ids = set(fund["source_ids"])
    confirmed_rows = [row for row in rows if row["material_status"] == "confirmed"]
    if 0 < len(confirmed_rows) <= 30:
        # Share a complete, compact list whenever it is usable in a narrative report.
        # Split by reported weight basis and direction so the percentage labels cannot
        # accidentally mix portfolio market value with accounting net assets.
        groups = defaultdict(list)
        for row in confirmed_rows:
            weight = holding_weight_label(inventory[row["holding_id"]], fund)
            pct, separator, basis = weight.partition("% of ")
            metric = basis if separator else "published position weight unavailable"
            label = pct + "%" if separator else "weight unavailable"
            groups[(row["material_direction"], metric)].append((row, label))
        by_id = {h["holding_id"]: h for attempt in history["6"] if attempt["payload"]
                 for h in attempt["payload"]["assessments"]}
        for (direction, metric), group in groups.items():
            for offset in range(0, len(group), 7):
                chunk = group[offset:offset + 7]
                title = f"Confirmed holdings · {direction} · {metric}"
                if len(group) > len(chunk):
                    title += f" · {offset + 1}–{offset + len(chunk)} of {len(group)}"
                labels, refs = [], []
                for row, weight in chunk:
                    labels.append(row["security_name"] + " (" + weight + ")")
                    holding_id = row["holding_id"]
                    refs.extend(inventory[holding_id]["source_ids"])
                    for call in by_id[holding_id]["effect_calls"]:
                        if ((call["severity_or_null"] or 0) >= 2 and call["confidence"] in ("medium", "high")
                                and not call["duplicate_of_or_null"]):
                            refs.extend(call["source_ids"])
                blocks.append(_block(title, ["   •   ".join(labels)], refs))
    represented = set()
    examples = []
    confirmeds = report["driver_table"] + rows
    for row in confirmeds:
        signature = (row["material_direction"], tuple(sorted(row["effect_ids"])))
        if (row["material_status"] == "confirmed" and row["principal_mechanism"] and signature not in represented):
            examples.append(row)
            represented.add(signature)
            if len(examples) == 3:
                break
    for status in ("unresolved", "below_threshold"):
        match = next((r for r in rows if r["material_status"] == status
                      and (r["principal_mechanism"] or r["qualification"])
                      and set(r["source_ids"]) - inventory_ids), None)
        if match:
            examples.append(match)
    for row in examples:
        subtitle = row["material_direction"] or _tidy(row["material_status"])
        weight = holding_weight_label(inventory[row["holding_id"]], fund)
        blocks.append(_block(row["security_name"] + " · " + subtitle + " · " + weight,
                             [row["principal_mechanism"] or row["qualification"]], row["source_ids"]))
    return blocks


def _synthesis(brief):
    blocks = [_block("Scenario assessment", [brief["scenario_summary"]])]
    if brief["key_chains"]:
        blocks.append(_block("How the scenario reaches issuers",
                             [c["explanation"] for c in brief["key_chains"]],
                             [s for c in brief["key_chains"] for s in c["source_ids"]]))
    return blocks


def _calculation(report):
    m = report["exposure_metrics"]
    nav = _span(m["exposed_nav_pct_bounds"], "%")
    breadth = _span(m["breadth_pct_bounds"], "%")
    index = _span(m["index_bounds"], " points")
    g = m["grade_or_range"]
    grade = "unavailable" if g is None else g["low"] if g["low"] == g["high"] else g["low"] + " to " + g["high"]
    denom = "all stocks" if m["count_basis"] != "disclosed_only" else "the full fund, whose stock count is unknown"
    return [_block("Breadth, value and severity", [
        f'The stock-count exposure estimate for {denom} is {breadth}. The lower bound counts documented holdings. '
        'When a range is available, its upper bound includes stocks still compatible with material exposure.',
        f"The exposed share of total fund net assets is {nav}. The exposure index is {index}. The formal grade is {grade}.",
        "The index uses absolute severity and is measured in points. Holding directions are reported separately.",
        report["direction_summary"]])]


def _num(value):
    if value is None:
        return "unavailable"
    return f"{value:,.4f}".rstrip("0").rstrip(".") if abs(value) < 1000 else f"{value:,.0f}"


def _financial_subagent(p, names):
    def who(hid):
        return names.get(hid, hid) if hid else "fund level"
    blocks = [_block("Scope", [p["scope"], p["no_findings_reason"]])]
    if p["metrics"]:
        rows = []
        for m in p["metrics"]:
            inputs = ", ".join(f'{i["name"]} = {_num(i["value"])}' for i in m["inputs"])
            rows.append(f'{m["formula_id"]} {FORMULAS[m["formula_id"]][1]} · {who(m["holding_id_or_null"])}'
                        f'{" · " + m["period_or_null"] if m["period_or_null"] else ""}: {_num(m["value_or_null"])} {m["unit"]} '
                        f'({m["method"]}{"; " + inputs if inputs else ""}). {m["note"]}')
        blocks.append(_block("Formula results", rows, [s for m in p["metrics"] for s in m["source_ids"]]))
    if p["qualitative"]:
        blocks.append(_block("Qualitative assessments", [
            f'{q["framework_id"]} {FORMULAS[q["framework_id"]][1]} · {", ".join(who(h) for h in q["holding_ids"])}: '
            f'{q["judgment"]} Signal: {q["signal"]}; confidence: {q["confidence"]}.' for q in p["qualitative"]],
            [s for q in p["qualitative"] for s in q["source_ids"]]))
    if p["findings"]:
        blocks.append(_block("Findings", [f'{f["finding_id"]}: {f["statement"]} Direction: {f["direction"]}; confidence: {f["confidence"]}.'
                                          for f in p["findings"]], [s for f in p["findings"] for s in f["source_ids"]]))
    if p["watch_metrics"]:
        blocks.append(_block("Watch metrics", [f'{w["formula_id"]}: {w["trigger"]}. {w["interpretation"]}' for w in p["watch_metrics"]]))
    return blocks


def _financial_lead(p):
    run = [s["role"] for s in p["subagents"] if s["status"] == "run"]
    skipped = [f'Agent {s["role"]} was skipped: {s["reason_or_null"]}' for s in p["subagents"] if s["status"] == "skipped"]
    blocks = [_block("What the financial analysis adds", [
        p["summary"], f'Subagents run: {", ".join("Agent " + r for r in run)}.', *skipped,
        "This analysis is advisory. It did not change the exposure index, grade or counts."])]
    if p["integrated_findings"]:
        blocks.append(_block("Integrated findings", [
            f'{f["finding_id"]}: {f["statement"]} Direction: {f["direction"]}; confidence: {f["confidence"]}. '
            f'Based on {", ".join(f["from_finding_ids"])}.' for f in p["integrated_findings"]],
            [s for f in p["integrated_findings"] for s in f["source_ids"]]))
    if p["conflicts"]:
        blocks.append(_block("Conflicts between subagents", [f'{c["description"]} Resolution: {c["resolution"]}' for c in p["conflicts"]]))
    if p["watch_metrics"]:
        blocks.append(_block("Watch metrics", [f'{w["formula_id"]}: {w["trigger"]}. {w["interpretation"]}' for w in p["watch_metrics"]]))
    if p["limitations"]:
        blocks.append(_block("Limitations", p["limitations"]))
    return blocks


def _financial(history, fund):
    if not any(e["payload"] for e in history.get("6F", [])):
        return []
    names = {h["holding_id"]: h["security"] for h in fund["holdings"]}
    lead = next(e["payload"] for e in reversed(history["6F"]) if e["payload"])
    status = {s["role"]: s for s in lead["subagents"]}
    sections = []
    for role in AREAS:
        current = next((e["payload"] for e in reversed(history.get(role, [])) if e["payload"]), None)
        if status[role]["status"] == "skipped" or current is None:
            sections.append(agent_section(role, [_block("Not run", [status[role]["reason_or_null"] or "No result was recorded."])],
                                          status="skipped"))
        else:
            sections.append(agent_section(role, _financial_subagent(current, names)))
    return [agent_section("6F", _financial_lead(lead)), *sections]


def _review(events, report):
    sections = []
    drafts = reviews = 0
    for event in events:
        p = event["payload"]
        if not p:
            continue
        if event["role"] == "7B" and p["review_disposition"]["state"] == "draft":
            heading = "Initial report submitted for review" if not drafts else "Revised draft submitted for review"
            drafts += 1
            key = "7B" if drafts == 1 else f"7B-draft-{drafts}"
            sections.append(agent_section("7B", [_block(heading, list(assessment_parts(p["headline"])))], key=key))
        elif event["role"] == "8":
            reviews += 1
            m = p["independent_metrics"]
            outcome = {"pass": "approved", "revise": "sent back for revision",
                       "qualified": "approved with qualifications"}[p["verdict"]]
            detail = [f'The reviewer recorded {m["confirmed_count"]:,} confirmed holdings and '
                      f'{m["unresolved_count"]:,} unresolved. The report was {outcome}.']
            for issue in p["issues"]:
                detail += [issue["rule"], issue["evidence"]["finding_or_calculation"], issue["correction"]]
            sources = [s for issue in p["issues"] for s in issue["evidence"]["source_ids"]]
            blocks = [_block("Independent review" if reviews == 1 else f"Independent review {reviews}", detail, sources)]
            if m["qualifications"]:
                blocks.append(_block("What the reviewer checked and what remains uncertain", m["qualifications"]))
            sections.append(agent_section("8", blocks, key="8" if reviews == 1 else f"review-{reviews}"))
    qualifications = report["review_disposition"]["release_qualifications"]
    blocks = [_block("Final release", [
        *assessment_parts(report["headline"]), *plain_limits(qualifications, report)])]
    sections.append(agent_section("7B", blocks, key="7B-final"))
    return sections


def workflow_pages(events, initial_evidence=()):
    """Build each navigable section from the decisions in a reviewed run."""
    history = defaultdict(list)
    for event in events:
        history[event["role"]].append(event)
    report = events[-1]["payload"]
    review = history["8"][-1]["payload"]
    approved = restricted_headline(review, report["exposure_metrics"])
    if approved:
        notes = [n for n in review["release_qualifications"] if not n.startswith("Approved headline: ")]
        return [Section("7B-final", "Final release", "", [_block("Authorized conclusion", [approved, *notes])])]
    def last(code):
        return next(e["payload"] for e in reversed(history[code]) if e["payload"])
    fund, router = last("1"), last("3")
    active_roles = {SPECIALISTS[d["code"]] for d in router["domains"] if d["weight_pct"]}
    follow_up = tuple(dict.fromkeys(request["to"] for event in history["5"] for request in event["requests"]
                                    if request["to"] in active_roles))
    return [
        agent_section("0", _scenario(last("0"))),
        agent_section("1", _fund(fund)),
        agent_section("2", _precedents(last("2"))),
        agent_section("3", _routing(router)),
        *_specialists(router, history),
        agent_section("5", _compilation(events, history), follow_up=follow_up),
        agent_section("6", _holdings(history, fund, report)),
        agent_section("7A", _synthesis(last("7A"))),
        Section("calculator", "Portfolio calculation", "", _calculation(report)),
        *_financial(history, fund),
        *_review(events, report),
    ]
