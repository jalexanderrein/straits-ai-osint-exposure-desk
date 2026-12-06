"""Semantic validation for ordered PESTEL prompt-pack results."""
from datetime import date, timedelta
from math import isclose
import re

from contracts import validate_contract
from fin_formulas import AREAS, FORMULAS, check_metric
from portfolio import calculate


SPECIALISTS = dict(zip(("POL", "ECO", "SOC", "TEC", "ENV", "LEG"), ("4a", "4b", "4c", "4d", "4e", "4f")))
PARENTS = {
    "0": (), "1": (), "2": ("0", "1"), "3": ("0",),
    **{role: ("1", "2", "3") for role in SPECIALISTS.values()},
    "5": ("0", "1", "3"), "6": ("1", "5"),
    **{role: ("1", "5", "6") for role in AREAS}, "6F": ("1", "5", "6"), "7A": ("0", "2", "3", "5"),
    "7B": ("1", "5", "6", "7A"), "8": ("7B",),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keyed(rows, key):
    result = {}
    for row in rows:
        value = row[key]
        require(value and value not in result, f"missing or duplicate {key}: {value!r}")
        result[value] = row
    return result


def source_refs(value):
    if isinstance(value, list):
        for item in value:
            yield from source_refs(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key == "source_ids":
                yield from item
            else:
                yield from source_refs(item)


def date_span(value):
    """Calendar dates with publication precision of year, month, or day."""
    if value is None:
        return None
    if re.fullmatch(r"\d{4}", value):
        y = int(value)
        return date(y, 1, 1), date(y, 12, 31)
    if re.fullmatch(r"\d{4}-\d\d", value):
        first = date.fromisoformat(value + "-01")
        following = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
        return first, following - timedelta(days=1)
    day = date.fromisoformat(value.split("T")[0])
    return day, day


def before_cutoff(record, cutoff):
    span = date_span(record["available_on"])
    return span and span[1] <= cutoff


def router_weights(router):
    rows = keyed(router["domains"], "code")
    require(list(rows) == list(SPECIALISTS), "router must supply six unique domain codes in pack order")
    weights = {d: v["weight_pct"] for d, v in rows.items()}
    require(all(type(n) in (int, float) and 0 <= n <= 100 and n == int(n) for n in weights.values())
            and sum(weights.values()) == 100, "router weights must be integer percentages totaling 100")
    return weights


def check_compiler(p, weights, latest):
    active = {d for d, n in weights.items() if n > 0}
    buckets = keyed(p["buckets"], "domain")
    require(set(buckets) == active, "compiler buckets differ from dispatched domains")
    findings = {}
    owned = {}
    effects = keyed(p["effects"], "effect_id")
    for domain, bucket in buckets.items():
        require(bucket["weight_pct"] == weights[domain] and
                isclose(bucket["coefficient"], weights[domain] / 100, rel_tol=0, abs_tol=1e-12),
                f"{domain}: coefficient differs from frozen allocation")
        specialist = latest.get(SPECIALISTS[domain])
        if not specialist:
            require(bucket["evidence_status"] == "incomplete", f"{domain}: missing specialist findings require incomplete")
        for finding in (specialist or {}).get("findings", []):
            fid = finding["finding_id"]
            require(fid not in findings, f"finding ID repeated across specialists: {fid}")
            findings[fid] = domain
        for eid in bucket["effect_ids"]:
            require(eid not in owned, f"effect {eid} has multiple bucket entries")
            owned[eid] = domain
    require(set(owned) == set(effects), "compiler buckets must cover all and only canonical effects")
    for eid, effect in effects.items():
        require(owned[eid] == effect["owner_domain"], f"{eid}: bucket and owner disagree")
        require(bool(effect["original_finding_ids"]) and set(effect["original_finding_ids"]) <= findings.keys(),
                f"{eid}: unresolved original finding")
        require(set(effect["contributing_domains"]) <= active - {effect["owner_domain"]},
                f"{eid}: contributing domain is inactive or duplicates owner")
    for decision in p["merge_log"]:
        require(set(decision["original_finding_ids"]) <= findings.keys() and set(decision["effect_ids"]) <= effects.keys(),
                "merge log references unknown finding or effect")


def check_assessment(row, compiler, ledger, cutoff):
    effects = keyed(compiler["effects"], "effect_id")
    calls = keyed(row["effect_calls"], "effect_id")
    domains = keyed(row["domain_rows"], "domain")
    buckets = keyed(compiler["buckets"], "domain")
    require(set(calls) == set(effects) and set(domains) == set(buckets), "holding lacks exactly one call per effect/domain")
    directions = set()
    for eid, item in calls.items():
        score = item["severity_or_null"]
        duplicate = item["duplicate_of_or_null"]
        if duplicate is not None:
            require(duplicate != eid and duplicate in calls and calls[duplicate]["duplicate_of_or_null"] is None
                    and calls[duplicate]["severity_or_null"] is not None and score is None, f"{eid}: invalid or chained duplicate pointer")
            continue
        if item["applies"] == "no":
            require(score == 0, f"{eid}: documented inapplicability requires zero severity")
        if item["applies"] == "unknown":
            require(score is None, f"{eid}: unknown applicability requires null severity")
        if score in (2, 3) and item["confidence"] != "low":
            require(item["applies"] == "yes" and any(before_cutoff(ledger[sid], cutoff) for sid in item["source_ids"]),
                    f"{eid}: confirmed materiality requires a dated issuer link by the cutoff")
            directions.add(item["signed_direction"])
    for domain, bucket in buckets.items():
        assessed = domains[domain]
        members = [calls[k] for k in bucket["effect_ids"] if calls[k]["duplicate_of_or_null"] is None]
        supported = [c["severity_or_null"] for c in members if c["confidence"] != "low" and c["severity_or_null"] is not None]
        low, high = assessed["severity_low"], assessed["severity_high"]
        require(low == max(supported, default=0) and low <= high, f"{domain}: inconsistent severity bounds")
        complete = bucket["evidence_status"] == "assessed" and len(supported) == len(members)
        if not complete and low == high and low < 3:
            raise ValueError(f"{domain}: incomplete evidence requires an open upper bound")
        if complete and low < high:
            require(bool(row["evidence_gap"]), f"{domain}: an open bound needs an identified gap")
        cited = set(assessed["source_ids"])
        for member in members:
            cited.update(member["source_ids"])
        if high < 3 and (not complete or high == 0 or high != low):
            require(assessed["rationale"].strip() and any(before_cutoff(ledger[sid], cutoff) for sid in cited),
                    f"{domain}: limited or zero ceiling requires dated affirmative support")
    confirmed = any(d["severity_low"] >= 2 for d in domains.values())
    unresolved = any(d["severity_high"] >= 2 for d in domains.values())
    expected = "confirmed" if confirmed else "unresolved" if unresolved else "below_threshold"
    require(row["material_status"] == expected, "holding disposition contradicts severity bounds")
    direction = row["material_direction"]
    if not confirmed:
        require(direction is None, "direction must be null without confirmed exposure")
    else:
        require(direction is not None, "confirmed holding needs a direction")
        if direction != "undetermined":
            both = "mixed" in directions or {"upside", "downside"} <= directions
            require(direction == "mixed" if both else directions == {direction}, "direction conflicts with material effects")


def same_values(x, y):
    if isinstance(x, (float, int)) and isinstance(y, (float, int)):
        return isclose(x, y, rel_tol=1e-10, abs_tol=1e-10)
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same_values(x[k], y[k]) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same_values(a, b) for a, b in zip(x, y))
    return x == y


def check_report(p, holdings, brief, assessments, expected, ledger, effect_ids):
    require(same_values(p["exposure_metrics"], expected), "report metrics differ from deterministic calculator")
    require(p["scenario_brief"] == brief and p["holdings_as_of"] == holdings["holdings_as_of"], "report brief or holdings date changed")
    inventory = keyed(holdings["holdings"], "holding_id")
    appendix = keyed(p["holdings_appendix"], "holding_id")
    require(set(appendix) == set(inventory), "report appendix does not cover the disclosed holdings")
    for hid, h in appendix.items():
        r = assessments[hid]
        require(h["weight_pct_nav"] == inventory[hid]["weight_pct_nav"] and h["material_status"] == r["material_status"]
                and h["material_direction"] == r["material_direction"], f"{hid}: appendix disposition or weight changed")
        require(h["peak_severity"] == {"low": max(d["severity_low"] for d in r["domain_rows"]),
                "high": max(d["severity_high"] for d in r["domain_rows"])}, f"{hid}: appendix severity differs")
        require(set(h["effect_ids"]) <= effect_ids, f"{hid}: unknown report effect")
    drivers = keyed(p["driver_table"], "holding_id")
    require(all(appendix.get(k) == v for k, v in drivers.items()), "driver table differs from appendix")
    order = {d["holding_id"]: idx for idx, d in enumerate(expected["ranked_drivers"])}
    require(all(h in order for h in drivers) and list(drivers) == sorted(drivers, key=order.get), "driver order differs from calculator")
    require(all(set(r["effect_ids"]) <= effect_ids for r in p["change_indicators"]), "unknown change-indicator effect")
    cited = set(source_refs(p))
    records = keyed(p["sources"], "id")
    require(cited <= records.keys() and all(ledger.get(k) == v for k, v in records.items()), "report sources missing or altered")


def restricted_headline(review, metrics):
    """Identify releases whose public text is narrower than the machine audit record."""
    if review["verdict"] != "qualified":
        return None
    notes = review["release_qualifications"]
    prefix = "Approved headline: "
    chosen = [note[len(prefix):].strip() for note in notes if note.startswith(prefix)]
    differs = any(not same_values(review["independent_metrics"][key], value)
                  for key, value in metrics.items() if key != "qualifications")
    suppress = any(re.search(r"\b(withhold|suppress|omit)\b", note, re.I)
                   for note in notes if not note.startswith(prefix))
    if chosen or differs or suppress:
        require(len(chosen) == 1 and chosen[0],
                "qualified release with a suppressed or disputed figure needs one 'Approved headline: ' qualification")
        return chosen[0]
    return None


def check_financial_subagent(role, p, inventory, effects, ledger, cutoff):
    """Agents 6F1 to 6F4: formula IDs exist, calculated values recompute, findings trace to metrics."""
    holdings = set(inventory)
    require(set(p["holdings_covered"]) <= holdings, f"{role}: unknown holding in scope")
    metrics = keyed(p["metrics"], "metric_id")
    qualitative = keyed(p["qualitative"], "assessment_id")
    findings = keyed(p["findings"], "finding_id")
    require(metrics or qualitative or p["no_findings_reason"], f"{role}: empty analysis needs an explanation")
    require(findings or p["no_findings_reason"], f"{role}: empty finding set needs an explanation")
    recomputed = 0
    for m in metrics.values():
        require(m["holding_id_or_null"] is None or m["holding_id_or_null"] in holdings, f"{m['metric_id']}: unknown holding")
        method, value = m["method"], m["value_or_null"]
        if method == "unavailable":
            require(value is None and m["note"].strip(), f"{m['metric_id']}: unavailable metric needs a null value and a note")
        else:
            require(value is not None, f"{m['metric_id']}: {method} metric needs a value")
        if method == "reported":
            require(any(before_cutoff(ledger[s], cutoff) for s in m["source_ids"]), f"{m['metric_id']}: reported value needs dated evidence")
        if method == "estimated":
            require(m["note"].strip() and m["source_ids"], f"{m['metric_id']}: estimate needs a method note and evidence")
        if method == "calculated":
            require(m["inputs"], f"{m['metric_id']}: calculated metric needs its inputs")
        recomputed += check_metric(m)
    for q in qualitative.values():
        require(q["framework_id"] in FORMULAS, f"{q['assessment_id']}: unknown framework {q['framework_id']}")
        require(set(q["holding_ids"]) <= holdings and q["judgment"].strip(), f"{q['assessment_id']}: unknown holding or empty judgment")
    for f in findings.values():
        require(set(f["holding_ids"]) <= holdings and set(f["effect_ids"]) <= effects, f"{f['finding_id']}: unknown holding or effect")
        require(f["metric_ids"] or f["assessment_ids"], f"{f['finding_id']}: finding must rest on a metric or assessment")
        require(set(f["metric_ids"]) <= metrics.keys() and set(f["assessment_ids"]) <= qualitative.keys(),
                f"{f['finding_id']}: unknown metric or assessment")
        require(f["confidence"] == "low" or any(before_cutoff(ledger[s], cutoff) for s in f["source_ids"]),
                f"{f['finding_id']}: medium or high confidence needs dated evidence")
    for w in p["watch_metrics"]:
        require(w["formula_id"] in FORMULAS and set(w["holding_ids"]) <= holdings, "watch metric uses an unknown formula or holding")
    return recomputed


def check_financial_lead(p, latest, attempts, inventory, effects):
    """Agent 6F: every subagent is accounted for and integrated findings trace to subagent findings."""
    listed = [s["role"] for s in p["subagents"]]
    require(listed == list(AREAS), "financial lead must list 6F1, 6F2, 6F3 and 6F4 once, in order")
    sub_findings = {}
    for s in p["subagents"]:
        role = s["role"]
        if s["status"] == "run":
            require(role in latest, f"{role} marked run but has no current result")
            sub_findings.update({f["finding_id"]: f for f in latest[role]["findings"]})
        else:
            require(role not in latest and (s["reason_or_null"] or "").strip(), f"{role} skipped without a reason or after it ran")
    require(sum(s["status"] == "run" for s in p["subagents"]) >= 3, "the financial analyst needs at least three subagents")
    integrated = keyed(p["integrated_findings"], "finding_id")
    for f in integrated.values():
        require(f["from_finding_ids"] and set(f["from_finding_ids"]) <= sub_findings.keys(),
                f"{f['finding_id']}: integrated finding must cite current subagent findings")
        require(set(f["holding_ids"]) <= set(inventory) and set(f["effect_ids"]) <= effects, f"{f['finding_id']}: unknown holding or effect")
    for c in p["conflicts"]:
        require(set(c["finding_ids"]) <= sub_findings.keys() and c["resolution"].strip(), "conflict cites unknown findings or lacks a resolution")
    for w in p["watch_metrics"]:
        require(w["formula_id"] in FORMULAS and set(w["holding_ids"]) <= set(inventory), "watch metric uses an unknown formula or holding")


def validate_run(events, contracts, *, final=False, initial_evidence=None):
    """Replay exact role envelopes. A final trace ends with a reviewed Agent 7B release."""
    latest, attempts, assessments, ledger = {}, set(), {}, {}
    run = cutoff = review = draft = metrics = None
    revisions = 0
    specialist_replies = set()
    clarification_round = False
    released = None
    pending_owners = set()
    challenged_draft = None
    version = None
    recomputed = 0

    def add_source(record):
        sid = record["id"]
        require(bool(sid) and (sid not in ledger or ledger[sid] == record), f"source ID collision: {sid}")
        ledger[sid] = record
        if cutoff:
            span = date_span(record["available_on"])
            require(not span or span[0] <= cutoff, f"source dated after cutoff: {sid}")

    def invalidate(role):
        nonlocal draft, metrics, review
        stale = {role}
        for child, parents in PARENTS.items():
            if stale.intersection(parents) or (child == "5" and stale.intersection(SPECIALISTS.values())):
                stale.add(child)
        if stale.intersection(AREAS):
            stale.update(("6F", "7B", "8"))
        if "6F" in stale:
            stale.update(("7B", "8"))
        for child in stale:
            latest.pop(child, None)
            if child != role:
                attempts.discard(child)
        if "6" in stale:
            assessments.clear()
            metrics = None
        if "7B" in stale:
            draft = None
        if "8" in stale:
            review = None

    for src in initial_evidence or []:
        validate_contract({"$defs": contracts["0"]["$defs"], "$ref": "#/$defs/Evidence"}, src)
        add_source(src)
    for n, envelope in enumerate(events, 1):
        require(isinstance(envelope, dict), f"event {n} must be a JSON object")
        role = envelope.get("role")
        try:
            require(not released, "trace already released; start a fresh trace for a new run")
            require(role in contracts and role in PARENTS, f"unknown role {role!r}")
            validate_contract(contracts[role], envelope)
            key = (envelope["run_id"], envelope["scenario_version"])
            require(all(key) and (run is None or run == key), "mixed or empty run/scenario version")
            run = key
            require(version is None or envelope["prompt_version"] == version, "mixed prompt-pack versions in one trace")
            version = envelope["prompt_version"]
            if role in SPECIALISTS.values():
                require("3" in latest, "specialist called before frozen routing")
                weights = router_weights(latest["3"])
                domain = next(d for d, r in SPECIALISTS.items() if r == role)
                require(weights[domain] > 0, f"zero-weight dispatch: {domain}")
            status, p = envelope["status"], envelope["payload"]
            if status in ("partial", "needs_input"):
                require(envelope["gaps"], f"{status} needs a concrete gap")
            for src in envelope["new_evidence"]:
                add_source(src)
            if status == "needs_input":
                require(envelope["requests"], "needs_input requires a targeted request")
                if role in latest:
                    invalidate(role)
                attempts.add(role)
                continue
            for sid in source_refs(p):
                require(sid in ledger, f"unresolved evidence ID {sid!r}")
            require(all(parent in latest for parent in PARENTS[role]), f"required upstream stage missing before {role}")
            if role in SPECIALISTS.values() and role in latest and not revisions:
                require(clarification_round and role not in specialist_replies, "repeat specialist analysis needs a single compiler clarification round")
                specialist_replies.add(role)
            if role == "3" and role in latest:
                require(latest["3"] == p, "changed frozen routing needs a versioned reroute")
            if role == "0" and "0" in latest:
                require(latest["0"] == p, "changed frozen scenario needs a new scenario version")
            if role in AREAS or role == "6F":
                require(metrics is not None, f"{role} needs a complete holdings assessment first")
            if role not in ("6", "7B", "8") and role in latest:
                invalidate(role)
            if role == "0":
                cutoff = date.fromisoformat(p["as_of"])
                for src in list(ledger.values()):
                    add_source(src)
            if role in ("0", "1") and cutoff:
                snapshot = p if role == "1" else latest.get("1", {})
                for field in ("holdings_available_on", "holdings_as_of"):
                    span = date_span(snapshot.get(field))
                    require(not span or span[0] <= cutoff, f"{field} exceeds information cutoff")
            if role == "1":
                stock = keyed(p["holdings"], "holding_id")
                total = p["known_total_stock_count_or_null"]
                require(total is None or (total == int(total) and total >= len(stock)), "invalid total stock count")
                require(p["inventory_status"] != "full" or total in (None, len(stock)), "full inventory count mismatch")
            elif role == "2":
                analogs = keyed(p["analogs"], "analog_id")
                require(len(analogs) <= 3 and all(any(before_cutoff(ledger[s], cutoff) for s in a["source_ids"])
                        for a in analogs.values()), "historical analogs require dated evidence and at most three results")
            elif role == "3":
                router_weights(p)
            elif role in SPECIALISTS.values():
                findings = keyed(p["findings"], "finding_id")
                require(findings or p["no_findings_reason"], "empty finding set needs an explanation")
                for question in p["cross_domain_questions"]:
                    require(question["to_domain"] != domain and weights[question["to_domain"]] > 0
                            and set(question["finding_ids"]) <= findings.keys(), "invalid downstream specialist question")
            elif role == "5":
                weights = router_weights(latest["3"])
                for d, w in weights.items():
                    require(not w or SPECIALISTS[d] in attempts, f"missing dispatch for active domain {d}")
                check_compiler(p, weights, latest)
                if any(b["evidence_status"] == "incomplete" for b in p["buckets"]):
                    require(status == "partial", "incomplete compiler bucket requires partial status")
                if envelope["requests"]:
                    clarification_round = True
            elif role == "6":
                if draft or review:
                    latest.pop("7B", None)
                    latest.pop("8", None)
                    draft = review = None
                for fa in (*AREAS, "6F"):
                    latest.pop(fa, None)
                    attempts.discard(fa)
                inventory = keyed(latest["1"]["holdings"], "holding_id")
                batch = keyed(p["assessments"], "holding_id")
                for hid, row in batch.items():
                    require(hid in inventory and row["snapshot_id"] == latest["1"]["snapshot_id"], "unknown holding or snapshot")
                    require(hid not in assessments or revisions > 0, f"{hid}: overlapping assessment batches")
                    check_assessment(row, latest["5"], ledger, cutoff)
                assessments.update(batch)
                if assessments.keys() == inventory.keys():
                    metrics = calculate(latest["1"], latest["5"], {"assessments": list(assessments.values())})
            elif role in AREAS:
                require(p["area"] == AREAS[role], f"{role} must report the {AREAS[role]} area")
                recomputed += check_financial_subagent(role, p, keyed(latest["1"]["holdings"], "holding_id"),
                                                       keyed(latest["5"]["effects"], "effect_id").keys(), ledger, cutoff)
            elif role == "6F":
                check_financial_lead(p, latest, attempts, keyed(latest["1"]["holdings"], "holding_id"),
                                     keyed(latest["5"]["effects"], "effect_id").keys())
            elif role == "7A":
                shown = keyed(p["domain_weights_and_reasons"], "domain")
                require({k: v["weight_pct"] for k, v in shown.items()} == router_weights(latest["3"]), "brief changed routing weights")
                ids = keyed(latest["5"]["effects"], "effect_id")
                require(all(x["effect_ids"] and set(x["effect_ids"]) <= ids.keys() for x in p["key_chains"]), "brief references unknown effect")
                if p["analog_note"]:
                    require(p["analog_note"]["analog_id"] in keyed(latest["2"]["analogs"], "analog_id"), "brief references unknown analog")
            elif role == "7B":
                require(metrics is not None, "fund report precedes complete disclosed-holdings assessment")
                require(version == "0.2" or "6F" in latest, "prompt pack 0.3 needs a current Agent 6F result before the report")
                check_report(p, latest["1"], latest["7A"], assessments, metrics, ledger, keyed(latest["5"]["effects"], "effect_id").keys())
                disp = p["review_disposition"]
                if disp["state"] in ("pass", "qualified"):
                    require(review and review["verdict"] == disp["state"] and review["release_qualifications"] == disp["release_qualifications"],
                            "final disposition differs from challenger")
                    if disp["state"] == "pass":
                        require(all(p[k] == draft[k] for k in draft if k != "review_disposition"), "passed report changed after review")
                    else:
                        notes = disp["release_qualifications"]
                        require(all(p[k] == draft[k] for k in draft if k not in {"review_disposition", "limitations", "headline"}),
                                "qualified release changed other reviewed content")
                        require(set(draft["limitations"]) <= set(p["limitations"]) <= set(draft["limitations"] + notes),
                                "qualified release introduced or dropped a reviewed limitation")
                        limited = restricted_headline(review, metrics)
                        if limited:
                            require(p["headline"] == limited, "public headline must match the challenger-approved qualified wording")
                        elif p["headline"] != draft["headline"]:
                            sentences = re.split(r"(?<=[.!?])\s+", draft["headline"])
                            allowed = set(sentences)
                            for note in notes:
                                allowed.update(re.split(r"(?<=[.!?])\s+", note))
                            require(set(re.split(r"(?<=[.!?])\s+", p["headline"])) <= allowed,
                                    "new release wording requires a reviewed draft or a challenger-approved headline")
                        require(all(note.startswith("Approved headline: ") or note in p["limitations"] or note in p["headline"] for note in notes),
                                "review qualifications must be visible in the headline or limitations")
                    released = disp["state"]
                else:
                    require(disp["state"] == "draft", "send a draft to the challenger before final rendering")
                    if "7B" in pending_owners and challenged_draft == p and not envelope["new_evidence"]:
                        require(bool(p["limitations"]), "report correction needs a changed draft or an explicit unresolved limitation")
                    draft, review = p, None
                    latest.pop("8", None)
            elif role == "8":
                require(draft and not review, "challenger needs a fresh draft")
                verdict = p["verdict"]
                if verdict == "revise":
                    require(revisions == 0 and envelope["requests"], "only one consolidated correction cycle is allowed")
                    require(any(i["severity"] == "material" for i in p["issues"]),
                            "request a correction for a specific material issue")
                    challenged_draft = draft
                    for issue in p["issues"]:
                        if issue["severity"] == "material":
                            owner = issue["owner"].strip()
                            require(owner and issue["correction"].strip(), "a material issue needs an owner and correction")
                            match = re.fullmatch(r"(?:agent\s+)?(0|1|2|3|4[a-f]|5|6f[1-4]?|6|7a|7b|8)", owner, re.I)
                            if match:
                                code = match[1].lower()
                                pending_owners.add(code.upper() if code[0] in "67" and len(code) > 1 else code)
                    revisions += 1
                elif verdict == "qualified":
                    require(p["release_qualifications"], "qualified verdict requires release conditions")
                else:
                    require(not pending_owners, f"targeted owners have not responded: {sorted(pending_owners)}")
                    require(not any(i["severity"] == "material" for i in p["issues"]), "open material issue prevents pass")
                if verdict == "pass":
                    for field, value in metrics.items():
                        if field != "qualifications":
                            require(same_values(value, p["independent_metrics"][field]), f"challenger disagrees on {field}")
                review = p
            pending_owners.discard(role)
            latest[role] = p
            attempts.add(role)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"event {n}, role {role}: {exc}") from exc
    if final:
        require(released is not None, "final trace requires a 7B release following Agent 8 pass or qualified")
    return {"run_id": run[0] if run else None, "scenario_version": run[1] if run else None,
            "stages": sorted(latest), "active_domains": [d for d, w in router_weights(latest["3"]).items() if w] if "3" in latest else [],
            "assessed_holdings": len(assessments), "review_cycles": revisions,
            "release": released, "prompt_version": version, "financial_metrics_recomputed": recomputed, "review": review["verdict"] if review else None, "metrics": metrics}
