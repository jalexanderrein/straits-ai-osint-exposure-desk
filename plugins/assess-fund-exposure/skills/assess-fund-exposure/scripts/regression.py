"""Known-answer and failure-path checks available to the skill's user."""
from copy import deepcopy
from fixtures import make_case, self_test
from workflow import SPECIALISTS, validate_run


def run_checks(contracts):
    known = self_test(contracts)
    baseline = make_case()
    negative = []
    def role(events, code):
        return next(e for e in events if e["role"] == code)
    def reject(name, mutate):
        events = deepcopy(baseline)
        mutate(events)
        try:
            validate_run(events, contracts, final=True)
        except ValueError:
            negative.append(name)
            return
        raise AssertionError(f"Expected rejection: {name}")

    reject("allocation sum differs from 100", lambda events: role(events,"3")["payload"]["domains"][0].update(weight_pct=59))
    def zero_dispatch(events):
        event = deepcopy(role(events,"4b"))
        event.update(role="4e")
        event["payload"]["domain"] = "ENV"
        events.insert(5,event)
    reject("zero-weight specialist called",zero_dispatch)
    reject("active specialist never called", lambda e: e.remove(role(e,"4b")))
    def duplicate(e):
        buckets = role(e,"5")["payload"]["buckets"]
        buckets[1]["effect_ids"].append(buckets[0]["effect_ids"][0])
    reject("financial endpoint counted twice", duplicate)
    reject("evidence published after cutoff", lambda e: role(e,"1")["new_evidence"][0].update(available_on="2099-01-01"))
    reject("holding missing from assessment",lambda e: role(e,"6")["payload"]["assessments"].pop())
    reject("writer changed the index", lambda e: role(e,"7B")["payload"]["exposure_metrics"]["index_bounds"].update(low=2))
    reject("release missing challenger", lambda e: e.remove(role(e,"8")))
    reject("released text changed after pass", lambda e: e[-1]["payload"].update(headline="Unreviewed replacement."))
    reject("cross-run handoff", lambda e: role(e,"5").update(run_id="other-run"))
    reject("undeclared response field",lambda e: role(e,"6")["payload"].update(unapproved=True))

    # Financial analyst team (prompt pack 0.3): advisory, formula-checked, ordered after Agent 6.
    def metric(e, code, mid):
        return next(m for m in role(e, code)["payload"]["metrics"] if m["metric_id"] == mid)
    def early(e):
        sub = role(e, "6F1"); e.remove(sub); e.insert(e.index(role(e, "6")), sub)
    reject("financial analysis before holdings assessment", early)
    reject("financial metric does not recompute", lambda e: metric(e, "6F1", "M-ACC-Z").update(value_or_null=3.1))
    reject("unknown financial formula ID", lambda e: metric(e, "6F2", "M-TRE-CCC").update(formula_id="TRE-99"))
    reject("financial input name differs from library", lambda e: metric(e, "6F2", "M-TRE-CCC")["inputs"][0].update(name="days_inventory"))
    reject("reported metric without evidence", lambda e: metric(e, "6F3", "M-TRD-IMP").update(method="reported", source_ids=[]))
    reject("financial finding without a metric", lambda e: role(e, "6F4")["payload"]["findings"][0].update(metric_ids=[]))
    reject("financial lead omits a subagent", lambda e: role(e, "6F")["payload"]["subagents"].pop())
    def skipped_after_run(e):
        role(e, "6F")["payload"]["subagents"][3].update(status="skipped", reason_or_null="No data.")
    reject("financial lead skips a subagent that ran", skipped_after_run)
    reject("integrated finding cites unknown subagent finding",
           lambda e: role(e, "6F")["payload"]["integrated_findings"][0]["from_finding_ids"].append("FA-NONE"))
    reject("financial analysis changes the index", lambda e: role(e, "6F")["payload"].update(exposure_index_effect="lower"))
    reject("v0.3 report without financial analysis", lambda e: e.remove(role(e, "6F")))
    reject("mixed prompt-pack versions", lambda e: role(e, "6F2").update(prompt_version="0.2"))
    legacy = validate_run(make_case(version="0.2"), contracts, final=True)
    if legacy["release"] != "pass" or legacy["prompt_version"] != "0.2":
        raise AssertionError("v0.2 trace without the financial analyst no longer validates")
    state = validate_run(baseline, contracts, final=True)

    route_checks = []
    original = role(baseline,"4a")
    for domain, specialist in SPECIALISTS.items():
        prefix = deepcopy(baseline[:4])
        for row in role(prefix,"3")["payload"]["domains"]:
            row["weight_pct"] = 100 if row["code"] == domain else 0
            row["mechanism_or_zero_reason"] = "Structural dispatch test"
        call = deepcopy(original)
        call.update(role=specialist,new_evidence=[])
        call["payload"] = {"domain":domain,"findings":[],"cross_domain_questions":[],
                           "no_findings_reason":"A completed test search returned no distinct supported effect."}
        active = validate_run(prefix+[call],contracts)["active_domains"]
        if active != [domain]:
            raise AssertionError(f"Unexpected active domain for {specialist}: {active}")
        route_checks.append(domain)

    # Audit an actual editorial correction with an unchanged evidence base and revised headline.
    from_draft = baseline[:-2]
    stale_draft = deepcopy(from_draft[-1])
    original_headline = stale_draft["payload"]["headline"]
    stale_draft["payload"]["headline"] = "The headline omits the measurement horizon."
    review = deepcopy(role(baseline,"8"))
    finding = {"severity":"material","affected_ids":[baseline[0]["payload"]["scenario_id"]],
               "rule":"The headline must include the assessment horizon.",
               "evidence":{"source_ids":[],"finding_or_calculation":"The draft omits the 12-month scenario horizon."},
               "owner":"7B","correction":"State the 12-month horizon.","headline_impact":"changes"}
    review["requests"] = [{"to":"7B","affected_ids":finding["affected_ids"],"question_or_fix":finding["correction"]}]
    review["payload"].update(verdict="revise",issues=[finding],release_qualifications=[])
    corrected = deepcopy(stale_draft)
    corrected["payload"]["headline"] = original_headline
    corrected_trace = from_draft[:-1]+[stale_draft,review,corrected]+deepcopy(baseline[-2:])
    state = validate_run(corrected_trace,contracts,final=True)
    if state["release"] != "pass" or state["review_cycles"] != 1:
        raise AssertionError("Corrected draft did not pass its second review")
    library_check = check_financial_library()
    return {"synthetic_cases":known,"financial_library":library_check,"individual_specialist_routes":route_checks,
            "correction_cycle":"revised draft passed second review",
            "financial_metrics_recomputed": state["financial_metrics_recomputed"],
            "legacy_v0_2_trace": "valid without the financial analyst","invalid_handoffs_rejected":negative}


def check_financial_library():
    """Keep the formula registry, formula library and literature review in step."""
    import re
    from pathlib import Path
    from fin_formulas import FORMULAS, SOURCES
    refs = Path(__file__).resolve().parent.parent / "references"
    table = (refs / "financial-formulas.md").read_text(encoding="utf-8")
    review = (refs / "financial-analyst-literature.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"^\|\s*((?:ACC|TRE|TRD|FOR)-\d\d)\s*\|", table, re.M))
    if documented != set(FORMULAS):
        raise AssertionError(f"Formula library and registry differ: {sorted(documented ^ set(FORMULAS))}")
    missing = [k for k, (_, url) in SOURCES.items() if url not in review]
    if missing:
        raise AssertionError(f"Literature review lacks source URLs for: {missing}")
    return f"{len(FORMULAS)} formulas and {len(SOURCES)} sources match the reference files"

