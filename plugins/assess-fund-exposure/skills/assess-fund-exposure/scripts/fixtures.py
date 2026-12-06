"""Deterministic, fictional replay of the two approved prompt-pack acceptance cases."""
from copy import deepcopy
from math import isclose

from portfolio import calculate


DATE = "2026-01-01"
HORIZON = "12 months starting 2026-01-01"
SNAPSHOT = "fixture-equity-snapshot"
SCENARIO = (
    "For the next 12 months a public buyer reserves its hardware contract for domestic "
    "vendors, and electricity prices rise in both supplier markets."
)
GAP = "Three issuers' contract eligibility and unhedged electricity exposure are undocumented."
BASIS = "Percent of total synthetic fund net assets"
ROUTING = [
    ("POL", 60, "Public procurement eligibility changes which vendors can win the contract."),
    ("ECO", 40, "The independent electricity-price shock changes manufacturing costs."),
    ("SOC", 0, "No separate change in buyer or workforce behavior is stipulated."),
    ("TEC", 0, "No technology capability or substitution shock is stipulated."),
    ("ENV", 0, "The scenario specifies prices without an independent physical hazard."),
    ("LEG", 0, "Eligibility is stipulated and no additional compliance burden is specified."),
]


def source(key, title, text):
    return {
        "id": key, "title": title, "publisher": "Fictional classroom case",
        "locator": "fixture://procurement/" + key,
        "available_on": DATE, "passage_locator": "Case record, paragraph 1",
        "supports": [text],
    }


def envelope(role, payload, evidence=None, gaps=None):
    return {
        "run_id": "procurement-replay", "scenario_version": "s1",
        "prompt_version": "0.2", "rubric_version": "0.1", "role": role,
        "status": "partial" if gaps else "ready", "payload": payload,
        "new_evidence": list(evidence or []), "gaps": list(gaps or []), "requests": [],
    }


def portfolio_records(uncertain):
    holdings, assessments, evidence = [], [], []
    weights = [12, 10, 8, 9, 8, 7, 6, 4] + [3] * 12
    for index, weight in enumerate(weights, 1):
        holding_id = f"H{index:02}"
        evidence_id = f"SRC-{holding_id}"
        issuer = f"Fictional issuer {index:02}"
        if uncertain and index <= 3:
            severities, directions = (None, None), ("undetermined", "undetermined")
            rationales = ("The disclosures give no procurement activity or eligibility details.",
                          "The disclosures give no facility power costs or hedge information.")
            status, direction = "unresolved", None
        elif index <= 3:
            severities, directions = (3, 2), ("upside", "downside")
            rationales = ("This eligible domestic supplier relies on this buyer for its main product and has spare capacity. The case stipulates a large addressable contract increase.",
                          "Its energy-intensive plants buy unhedged power at spot prices. The case documents a material increase in operating costs.")
            status, direction = "confirmed", "mixed"
        elif index <= 7:
            severities, directions = (2, 2), ("downside", "downside")
            rationales = ("This non-domestic supplier loses eligibility for a contract covering a material business segment.",
                          "Purchased electricity is a material unhedged operating cost in its supplier market.")
            status, direction = "confirmed", "downside"
        else:
            severities, directions = (0, 0), ("undetermined", "undetermined")
            rationales = ("Its sole business is unrelated to the buyer or hardware suppliers.",
                          "The case documents no operations or electricity purchases in either supplier market.")
            status, direction = "below_threshold", None
        evidence.append(source(evidence_id, issuer + " exposure profile", " ".join(rationales)))
        holdings.append({"holding_id": holding_id, "issuer": issuer, "security": issuer + " common",
                         "share_class": "common", "weight_pct_nav": weight, "weight_basis": BASIS,
                         "source_ids": ["SRC-HOLDINGS"]})
        calls, rows = [], []
        for domain, effect, severity, signed, why in zip(("POL", "ECO"), ("E-ELIG", "E-POWER"),
                                                         severities, directions, rationales):
            calls.append({"effect_id": effect, "applies": "unknown" if severity is None else ("yes" if severity else "no"),
                          "signed_direction": signed, "severity_or_null": severity,
                          "confidence": "low" if severity is None else "high", "rationale": why,
                          "source_ids": [evidence_id], "duplicate_of_or_null": None})
            rows.append({"domain": domain, "severity_low": severity if severity is not None else 0,
                         "severity_high": severity if severity is not None else 3,
                         "rationale": why, "source_ids": [evidence_id]})
        assessments.append({"holding_id": holding_id, "snapshot_id": SNAPSHOT,
                            "effect_calls": calls, "domain_rows": rows, "material_status": status,
                            "material_direction": direction, "key_driver": rationales[0],
                            "evidence_gap": GAP if status == "unresolved" else None})
    holdings_payload = {
        "fund_id": "FIXTURE-20", "fund_name": "Fictional Hardware Case Fund", "fund_issuer": "Classroom case",
        "fund_share_class": "A", "base_currency": "USD", "holdings_as_of": DATE, "holdings_available_on": DATE,
        "snapshot_id": SNAPSHOT, "source_ids": ["SRC-HOLDINGS"], "inventory_status": "full",
        "known_total_stock_count_or_null": len(holdings), "holdings": holdings, "other_positions": [],
        "reconciliation": {"weight_basis": BASIS, "disclosed_stock_nav_pct": 100,
                           "known_cash_pct": 0, "other_known_nav_pct": 0,
                           "unidentified_nav_pct_or_null": 0, "leverage_or_short_flag": False,
                           "notes": ["Twenty unique synthetic common stocks. No other positions."]},
        "unresolved_items": [],
    }
    return holdings_payload, {"assessments": assessments}, evidence


def mechanism_records():
    elig = {"finding_id": "F-POL-ELIG", "trigger": "Domestic preference",
            "transmission": "Eligible suppliers gain access while foreign vendors lose access.",
            "endpoint": "Public-buyer hardware sales", "applicable_if": "Issuer participates in the buyer's hardware market.",
            "holding_evidence_to_seek": ["Eligibility, customer mix and capacity"],
            "direction_for_issuer_type": [{"issuer_type": "Eligible domestic vendors", "direction": "upside"},
                                          {"issuer_type": "Ineligible foreign vendors", "direction": "downside"}],
            "horizon": HORIZON, "offsets_or_counterevidence": ["Already guaranteed contracts or binding capacity"],
            "support": "grounded", "source_ids": ["SRC-BUYER"], "related_domains": ["ECO"]}
    power = {"finding_id": "F-ECO-POWER", "trigger": "Electricity-price increase",
             "transmission": "Unhedged power purchases become more expensive.",
             "endpoint": "Electricity expense", "applicable_if": "Issuer buys unhedged power in the supplier markets.",
             "holding_evidence_to_seek": ["Plant location, input cost share and supply contract"],
             "direction_for_issuer_type": [{"issuer_type": "Unhedged power consumers", "direction": "downside"}],
             "horizon": HORIZON, "offsets_or_counterevidence": ["Fixed-price energy contract"],
             "support": "grounded", "source_ids": ["SRC-TARIFF"], "related_domains": []}
    duplicate = dict(elig, finding_id="F-ECO-SALES", related_domains=["POL"])
    findings = [[elig], [power, duplicate]]
    specialists = [{"domain": code, "findings": entries, "cross_domain_questions": [], "no_findings_reason": None}
                   for code, entries in zip(("POL", "ECO"), findings)]
    buckets, canonical = [], []
    for (code, weight, _), f, eid in zip(ROUTING[:2], (elig, power), ("E-ELIG", "E-POWER")):
        refs = [f["finding_id"]] + (["F-ECO-SALES"] if code == "POL" else [])
        buckets.append({"domain": code, "weight_pct": weight, "coefficient": weight / 100,
                        "effect_ids": [eid], "evidence_status": "assessed"})
        canonical.append({"effect_id": eid, "owner_domain": code,
                          "contributing_domains": ["ECO"] if code == "POL" else [],
                          "original_finding_ids": refs, "chain": [f[k] for k in ("trigger", "transmission", "endpoint")],
                          "endpoint": f["endpoint"], "applies_if": f["applicable_if"],
                          "direction_by_issuer_type": f["direction_for_issuer_type"],
                          "evidence_needed": f["holding_evidence_to_seek"], "offsets": f["offsets_or_counterevidence"],
                          "horizon": HORIZON, "support": f["support"], "source_ids": f["source_ids"]})
    compiler = {"buckets": buckets, "effects": canonical, "unresolved_disagreements": [],
                "merge_log": [{"original_finding_ids": ["F-POL-ELIG", "F-ECO-SALES"], "effect_ids": ["E-ELIG"],
                               "decision": "merge", "rationale": "Both describe the same lost or gained hardware sales from procurement eligibility."}]}
    return specialists, compiler


def financial_records():
    """Fictional Agent 6F1-6F4 and 6F results; every calculated value recomputes from its inputs."""
    src = {k: source(f"SRC-FA-{k}", t, x) for k, t, x in (
        ("ACC", "Synthetic H04 annual accounts", "H04 working capital, retained earnings, EBIT, equity value and sales for fiscal 2025."),
        ("TRE", "Synthetic H04 treasury note", "H04 holds 120 of cash, 80 of undrawn committed lines and expects 25 of stressed monthly outflow."),
        ("TRD", "Synthetic H05 trading record", "H05 daily returns and dollar volume for the 240 trading days before the cutoff."),
        ("FOR", "Synthetic H05 plant disclosure", "30% of H05 output comes from power-intensive plants that may curtail 20% of output; half can be shifted."))}

    def metric(mid, fid, hid, inputs, value, unit, sid, note, method="calculated"):
        return {"metric_id": mid, "formula_id": fid, "holding_id_or_null": hid, "period_or_null": "FY2025",
                "inputs": [{"name": k, "value": v} for k, v in inputs.items()], "value_or_null": value, "unit": unit,
                "method": method, "source_ids": [sid] if sid else [], "note": note}

    def sub(area, scope, holdings, metrics, qualitative, findings, watch):
        return {"area": area, "scope": scope, "holdings_covered": holdings, "metrics": metrics, "qualitative": qualitative,
                "findings": findings, "watch_metrics": watch, "no_findings_reason": None}

    def finding(fid, hid, statement, mids, sid, aids=()):
        return {"finding_id": fid, "holding_ids": [hid], "effect_ids": ["E-POWER"], "statement": statement, "direction": "downside",
                "confidence": "medium", "metric_ids": list(mids), "assessment_ids": list(aids), "source_ids": [sid]}

    acc = sub("accounting", "Largest confirmed power-cost holding H04.", ["H04"],
              [metric("M-ACC-Z", "ACC-02", "H04", {"X1": 0.15, "X2": 0.30, "X3": 0.08, "X4": 1.2, "X5": 0.9}, 2.484, "score",
                      "SRC-FA-ACC", "Grey zone (1.81 to 2.99) of the original public-manufacturer model."),
               metric("M-ACC-M", "ACC-01", "H04", {}, None, "score", None,
                      "Prior-year receivables and SG&A are not disclosed, so the M-score indices cannot be formed.", "unavailable")],
              [{"assessment_id": "Q-ACC-1", "framework_id": "ACC-08", "holding_ids": ["H04"],
                "judgment": "Profitability is positive but thin relative to assets, so a cost shock reaches equity quickly.",
                "signal": "weakens", "confidence": "medium", "source_ids": ["SRC-FA-ACC"]}],
              [finding("FA-ACC-1", "H04", "H04's grey-zone Z-score leaves little cushion if power costs rise.", ["M-ACC-Z"], "SRC-FA-ACC", ["Q-ACC-1"])],
              [{"formula_id": "ACC-02", "holding_ids": ["H04"], "trigger": "Z-score below 1.81",
                "interpretation": "The power-cost shock would push H04 into the distress zone of the original model."}])
    tre = sub("treasury", "Liquidity of H04 under a 12-month power-cost shock.", ["H04"],
              [metric("M-TRE-CCC", "TRE-01", "H04", {"DIO": 60, "DSO": 45, "DPO": 30}, 75, "days", "SRC-FA-TRE",
                      "Days measures from fiscal 2025 accounts."),
               metric("M-TRE-RUN", "TRE-06", "H04", {"cash_and_marketable_securities": 120, "undrawn_committed_lines": 80,
                                                    "monthly_net_cash_outflow": 25}, 8, "months", "SRC-FA-TRE",
                      "Skill-defined runway; lines assumed available because covenants are not yet tested.")],
              [], [finding("FA-TRE-1", "H04", "H04's eight-month runway is shorter than the 12-month horizon.", ["M-TRE-RUN"], "SRC-FA-TRE")],
              [{"formula_id": "TRE-06", "holding_ids": ["H04"], "trigger": "Runway below 6 months",
                "interpretation": "H04 would need new financing before the scenario ends."}])
    trd = sub("trading", "Market liquidity of H05, the second-largest downside holding.", ["H05"],
              [metric("M-TRD-ILLIQ", "TRD-01", "H05", {"sum_abs_return_over_dollar_volume": 12.0, "days": 240}, 0.05,
                      "absolute return per million dollars", "SRC-FA-TRD", "Daily data, 240 days before the cutoff."),
               metric("M-TRD-IMP", "TRD-07", "H05", {"impact_coefficient": 0.1, "dollar_traded": 2, "dollar_volume": 50}, 0.004,
                      "fractional price impact", "SRC-FA-TRD", "Illustrative coefficient for a 4% participation sale.")],
              [], [finding("FA-TRD-1", "H05", "Selling H05 in a redemption wave would cost about 0.4% in price impact.", ["M-TRD-IMP"], "SRC-FA-TRD")],
              [{"formula_id": "TRD-01", "holding_ids": ["H05"], "trigger": "ILLIQ doubles from 0.05",
                "interpretation": "Exit costs for H05 would rise as the shock spreads."}])
    fore = sub("forecasting", "Scenario revenue path for H05.", ["H05"],
               [metric("M-FOR-HC", "FOR-06", "H05", {"base_revenue": 1000, "dependent_share": 0.3, "supply_shortfall": 0.2,
                                                    "substitution_rate": 0.5}, 970, "revenue units", "SRC-FA-FOR",
                       "Skill-defined bridge formula; inputs from the plant disclosure.")],
               [], [finding("FA-FOR-1", "H05", "Curtailment cuts H05's scenario revenue by about 3%.", ["M-FOR-HC"], "SRC-FA-FOR")], [])
    lead = {"summary": "Balance-sheet and liquidity checks reinforce the downside power-cost exposure for H04 and H05 without changing the exposure figures.",
            "subagents": [{"role": r, "status": "run", "reason_or_null": None} for r in ("6F1", "6F2", "6F3", "6F4")],
            "integrated_findings": [
                {"finding_id": "FA-1", "statement": "H04 combines a grey-zone Z-score with an eight-month liquidity runway, so a sustained power-cost shock could force new financing.",
                 "from_finding_ids": ["FA-ACC-1", "FA-TRE-1"], "holding_ids": ["H04"], "effect_ids": ["E-POWER"], "direction": "downside",
                 "confidence": "medium", "source_ids": ["SRC-FA-ACC", "SRC-FA-TRE"]},
                {"finding_id": "FA-2", "statement": "H05 loses about 3% of scenario revenue and would cost about 0.4% to sell quickly.",
                 "from_finding_ids": ["FA-FOR-1", "FA-TRD-1"], "holding_ids": ["H05"], "effect_ids": ["E-POWER"], "direction": "downside",
                 "confidence": "medium", "source_ids": ["SRC-FA-FOR", "SRC-FA-TRD"]}],
            "conflicts": [], "watch_metrics": acc["watch_metrics"] + tre["watch_metrics"],
            "limitations": ["The M-score for H04 could not be formed from the disclosed accounts."], "exposure_index_effect": "none"}
    return [envelope("6F1", acc, [src["ACC"]]), envelope("6F2", tre, [src["TRE"]]), envelope("6F3", trd, [src["TRD"]]),
            envelope("6F4", fore, [src["FOR"]]), envelope("6F", lead)], [src[k] for k in ("ACC", "TRE", "TRD", "FOR")]


def make_case(uncertain=False, version="0.3"):
    """Construct a replay using fictional records. No model calls or retrieval are made."""
    holdings, assessed, company_sources = portfolio_records(uncertain)
    specialists, compiler = mechanism_records()
    inventory_source = source("SRC-HOLDINGS", "Synthetic holdings register", "The 20 fixture securities constitute 100% of fund NAV.")
    policy_source = source("SRC-BUYER", "Synthetic buyer specification", "Only eligible domestic vendors may receive this hardware contract.")
    power_source = source("SRC-TARIFF", "Synthetic power pricing terms", "Unhedged buyers in both markets face higher power prices.")
    routing = {"domains": [{"code": d, "weight_pct": w, "mechanism_or_zero_reason": r} for d, w, r in ROUTING],
               "boundary_call": "POL covers procurement decisions. LEG requires a separate obligation.",
               "sensitive_assumptions": ["No incremental legal compliance expense."]}
    scenario = {"scenario_id": "procurement", "original_text": SCENARIO, "conditional_statement": SCENARIO,
                "trigger": "Domestic procurement preference and an electricity-price increase", "implementation_status": "Assumed effective",
                "actors": ["Public buyer", "Domestic suppliers", "Non-domestic suppliers"], "geography": ["Both fictional supplier markets"],
                "magnitude_or_description": "Domestic-only contract and a qualitative power-price increase", "effective_date": DATE,
                "horizon": HORIZON, "as_of": DATE, "user_stipulations": [SCENARIO], "analyst_assumptions": [], "open_uncertainties": []}
    brief = {"scenario_summary": SCENARIO, "assumptions": [{"kind": "user_stipulation", "text": SCENARIO}],
             "domain_weights_and_reasons": [{"domain": d, "weight_pct": w, "reason": r} for d, w, r in ROUTING],
             "key_chains": [{"effect_ids": [e["effect_id"]], "explanation": " → ".join(e["chain"]), "source_ids": e["source_ids"]}
                            for e in compiler["effects"]],
             "analog_note": None, "uncertainty": ["Issuer outcomes depend on procurement exposure and electricity contracts."]}
    events = [envelope("0", scenario), envelope("1", holdings, [inventory_source]),
              envelope("2", {"analogs": [], "transferable_lessons": [], "limits": ["The synthetic case packet contains no historical analog."]}),
              envelope("3", routing), envelope("4a", specialists[0], [policy_source]), envelope("4b", specialists[1], [power_source]),
              envelope("5", compiler), envelope("6", assessed, company_sources, [GAP] if uncertain else []),
              envelope("7A", brief)]
    metrics = calculate(holdings, compiler, assessed)
    fa_sources = []
    if version == "0.3":
        fa_events, fa_sources = financial_records()
        events.extend(fa_events)
    appendix = []
    for h, a in zip(holdings["holdings"], assessed["assessments"]):
        rows = a["domain_rows"]
        appendix.append({"holding_id": h["holding_id"], "security_name": h["security"], "weight_pct_nav": h["weight_pct_nav"],
                         "material_status": a["material_status"], "material_direction": a["material_direction"],
                         "peak_severity": {"low": max(r["severity_low"] for r in rows), "high": max(r["severity_high"] for r in rows)},
                         "principal_mechanism": a["key_driver"],
                         "effect_ids": [c["effect_id"] for c in a["effect_calls"] if c["applies"] != "no"],
                         "source_ids": ["SRC-" + h["holding_id"]], "qualification": a["evidence_gap"]})
    by_id = {r["holding_id"]: r for r in appendix}
    ranked = [by_id[r["holding_id"]] for r in metrics["ranked_drivers"] if r["contribution_low_points"] > 0]
    limitations = [GAP] if uncertain else []
    headline = ("Over 12 months, the synthetic fund's exposure ranges from moderate to heavy (20–50 index points). "
                "Four of 20 stocks are confirmed, with 3 unresolved, giving 20–35% by count and 30–60% by NAV." if uncertain else
                "Over 12 months the synthetic fund is heavily exposed (46 index points). Seven of 20 stocks (35%) hold "
                "60% of net assets and have material exposure to procurement or power costs.")
    direction = ("Four downside holdings account for 30% of NAV. Three holdings have unresolved exposure." if uncertain else
                 "Four downside holdings account for 30% of NAV and three mixed holdings account for another 30%.")
    report = {"headline": headline, "holdings_as_of": DATE, "scenario_brief": brief, "exposure_metrics": metrics,
              "driver_table": ranked[:5], "direction_summary": direction, "limitations": limitations,
              "change_indicators": [{"observation": "The buyer discloses competing award allocations.", "why_it_matters": "Eligible issuers could win more or less volume.",
                                     "effect_ids": ["E-ELIG"]}] + ([
                  {"observation": "H04's liquidity runway falls below six months (Agent 6F, FA-1).",
                   "why_it_matters": "H04 would need new financing before the scenario ends.", "effect_ids": ["E-POWER"]}]
                  if version == "0.3" else []),
              "holdings_appendix": appendix, "sources": [inventory_source, policy_source, power_source, *company_sources, *fa_sources[:2]],
              "review_disposition": {"state": "draft", "release_qualifications": []}}
    events.append(envelope("7B", report, gaps=limitations))
    verdict = "qualified" if uncertain else "pass"
    review = {"verdict": verdict, "independent_metrics": deepcopy(metrics), "issues": [], "release_qualifications": limitations}
    if uncertain:
        review["issues"] = [{"severity": "material", "affected_ids": ["H01", "H02", "H03"],
                             "rule": "Retain unresolved evidence in the headline bounds.",
                             "evidence": {"source_ids": ["SRC-H01", "SRC-H02", "SRC-H03"],
                                          "finding_or_calculation": "Three missing assessments cover 30% of NAV. Their potential adds 0–30 index points."},
                             "owner": "6", "correction": "Retain the 20–50 point interval on release.",
                             "headline_impact": "possible"}]
    events.append(envelope("8", review, gaps=limitations))
    final = dict(report, review_disposition={"state": verdict, "release_qualifications": limitations})
    events.append(envelope("7B", final, gaps=limitations))
    for event in events:
        event["prompt_version"] = version
    return events


def self_test(contracts=None):
    """Replay two static traces and compare results to the pack's independent numeric oracle."""
    summaries = {}
    for uncertain in (False, True):
        events = make_case(uncertain)
        if contracts is not None:
            from workflow import validate_run
            validate_run(events, contracts, final=True)
        metrics = events[-1]["payload"]["exposure_metrics"]
        expected = {
            "confirmed_count": 4 if uncertain else 7, "unresolved_count": 3 if uncertain else 0,
            "total_stock_count": 20, "disclosed_stock_count": 20,
            "assessed_nav_pct": 70 if uncertain else 100, "unresolved_or_excluded_nav_pct": 30 if uncertain else 0,
        }
        bounds = {"breadth_pct_bounds": (20, 35) if uncertain else (35, 35),
                  "exposed_nav_pct_bounds": (30, 60) if uncertain else (60, 60),
                  "index_bounds": (20, 50) if uncertain else (46, 46)}
        grade = {"low": "moderate" if uncertain else "heavy", "high": "heavy"}
        for key, target in expected.items():
            if metrics[key] is None or not isclose(metrics[key], target, abs_tol=1e-8):
                raise AssertionError(f"{key} expected {target}, got {metrics[key]}")
        for key, (low, high) in bounds.items():
            if not all(isclose(metrics[key][k], n, abs_tol=1e-8) for k, n in (("low", low), ("high", high))):
                raise AssertionError(f"{key} expected {[low, high]}, got {metrics[key]}")
        if metrics["grade_or_range"] != grade:
            raise AssertionError(f"Expected grade {grade}, got {metrics['grade_or_range']}")
        directions = {r["direction"]: (r["count"], r["known_weight_pct_nav"]) for r in metrics["direction_breakdown"]}
        direction_oracle = {"upside": (0, 0), "downside": (4, 30), "mixed": (0, 0) if uncertain else (3, 30), "undetermined": (0, 0)}
        if directions != direction_oracle:
            raise AssertionError(f"Direction breakdown differs: {directions}")
        if [e["role"] for e in events if e["role"].startswith("4")] != ["4a", "4b"]:
            raise AssertionError("Expected only the POL and ECO specialists")
        summaries["missing_evidence" if uncertain else "complete"] = {
            "confirmed_count": metrics["confirmed_count"], "total_stock_count": 20,
            "breadth_pct_bounds": metrics["breadth_pct_bounds"], "exposed_nav_pct_bounds": metrics["exposed_nav_pct_bounds"],
            "index_bounds": metrics["index_bounds"], "grade_or_range": grade,
            "verdict": events[-1]["payload"]["review_disposition"]["state"],
        }
    return summaries
