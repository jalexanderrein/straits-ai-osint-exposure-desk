"""Deterministic portfolio calculation for prompt pack 0.2 and rubric 0.1."""
import re
from fractions import Fraction


DOMAINS = {"POL", "ECO", "SOC", "TEC", "ENV", "LEG"}
DIRECTIONS = ("upside", "downside", "mixed", "undetermined")
ZERO = Fraction(0)
HUNDRED = Fraction(100)
# Ignore only round-off introduced by an upstream JSON producer serializing floats.
MACHINE_NOISE = Fraction(1, 10**10)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fraction(value):
    """Avoid binary floating-point artifacts at the exact 15/40 grade boundaries."""
    if value is None:
        return None
    require(type(value) in (int, float), f"Expected a number, received {value!r}")
    return Fraction(str(value))


def number(value):
    if value is None:
        return None
    return int(value) if value.denominator == 1 else float(value)


def bounds(low, high):
    return {"low": number(low), "high": number(high)}


def grade(value):
    if value < 15:
        return "light"
    if value < 40:
        return "moderate"
    return "heavy"


def keyed(rows, name):
    result = {}
    for row in rows:
        key = row[name]
        require(isinstance(key, str) and key.strip(), f"Missing {name}")
        require(key not in result, f"Duplicate {name}: {key}")
        result[key] = row
    return result


def score_plan(compiler):
    buckets = keyed(compiler["buckets"], "domain")
    effects = keyed(compiler["effects"], "effect_id")
    coefficients = {}
    assigned = {}
    for domain, bucket in buckets.items():
        require(domain in DOMAINS, f"Unknown domain {domain}")
        weight = fraction(bucket["weight_pct"])
        require(weight is not None and weight.denominator == 1 and 0 < weight <= 100,
                f"Invalid active weight for {domain}")
        coefficient = fraction(bucket["coefficient"])
        require(coefficient == weight / 100, f"Invalid coefficient for {domain}")
        coefficients[domain] = coefficient
        for effect in bucket["effect_ids"]:
            require(effect not in assigned, f"Effect {effect} assigned more than once")
            assigned[effect] = domain
    require(sum(coefficients.values()) == 1, "Active coefficients must sum to 1")
    actual = {eid: record["owner_domain"] for eid, record in effects.items()}
    require(assigned == actual, "Effect register and bucket assignments disagree")
    return buckets, assigned, coefficients


def score_holding(row, buckets, owners, coefficients):
    stock = row["holding_id"]
    domains = keyed(row["domain_rows"], "domain")
    calls = keyed(row["effect_calls"], "effect_id")
    require(domains.keys() == buckets.keys(), f"Active-domain coverage disagrees for {stock}")
    require(calls.keys() == owners.keys(), f"Effect coverage disagrees for {stock}")
    strongest = dict.fromkeys(buckets, 0)
    certain = {domain: bucket["evidence_status"] == "assessed" for domain, bucket in buckets.items()}
    for eid, call in calls.items():
        target = call["duplicate_of_or_null"]
        severity = call["severity_or_null"]
        if target is not None:
            require(target in calls and target != eid and calls[target]["duplicate_of_or_null"] is None
                    and calls[target]["severity_or_null"] is not None and severity is None,
                    f"Invalid duplicate target for {stock}/{eid}")
            continue
        if severity is not None:
            require(type(severity) is int and 0 <= severity <= 3, f"Invalid severity for {stock}/{eid}")
        applies = call["applies"]
        require(applies != "no" or severity == 0, f"Inapplicable effect has nonzero or missing severity for {stock}/{eid}")
        require(applies != "unknown" or severity is None, f"Unknown applicability has a severity for {stock}/{eid}")
        domain = owners[eid]
        if severity is None or call["confidence"] == "low":
            certain[domain] = False
        else:
            strongest[domain] = max(strongest[domain], severity)
    low = high = ZERO
    peaks_low, peaks_high = [], []
    for domain, detail in domains.items():
        floor, ceiling = detail["severity_low"], detail["severity_high"]
        require(type(floor) is int and type(ceiling) is int and 0 <= floor <= ceiling <= 3,
                f"Invalid severity bounds for {stock}/{domain}")
        require(floor == strongest[domain], f"Unsupported severity floor for {stock}/{domain}")
        require(not certain[domain] or floor == ceiling, f"Resolved domain has open bounds for {stock}/{domain}")
        peaks_low.append(floor)
        peaks_high.append(ceiling)
        low += coefficients[domain] * floor / 3
        high += coefficients[domain] * ceiling / 3
    if max(peaks_low) >= 2:
        status = "confirmed"
    elif max(peaks_high) < 2:
        status = "below_threshold"
    else:
        status = "unresolved"
    require(row["material_status"] == status, f"Material status disagrees with domain bounds for {stock}")
    direction = row["material_direction"]
    require(direction in DIRECTIONS if status == "confirmed" else direction is None,
            f"Invalid material direction for {stock}")
    resolved = all(certain.values()) and low == high and direction != "undetermined"
    return status, direction, low, high, resolved


def nav_basis(description, inherited=False):
    """An explicitly different denominator overrides the fund's verified basis."""
    label = str(description or "").lower().replace("_", " ").replace("-", " ")
    incompatible = r"\b(unknown|unclear|unverified|unavailable|equities|sleeve|notional|gross|subtotal)\b|(?:not|non)\s+(?:of\s+)?(?:fund\s+)?nav|(?:of|among|within) (?:the )?(?:disclosed|equity|stock|sector)"
    if not label.strip() or re.search(incompatible, label):
        return False
    if re.search(r"\bnav\b|net asset value|net assets", label):
        return True
    return inherited and bool(re.fullmatch(r"(?:as |issuer |source )?(?:reported|published|derived|calculated|inherited|same as fund)(?: weight)?", label.strip()))


def portfolio_constraints(holdings):
    rec = holdings["reconciliation"]
    increments = []
    for note in rec["notes"]:
        if note.strip().startswith("rounding_increment_pct="):
            value = Fraction(note.strip().split("=", 1)[1])
            require(0 <= value <= 100, "Invalid source rounding increment")
            increments.append(value)
    require(len(set(increments)) <= 1, "Conflicting source rounding increments")
    step = increments[0] if increments else ZERO
    complex_types = r"derivative|option|futur|swap|forward|warrant|look.through|fund of funds|\betf\b|\b(?:fwd|cfd)\b"
    complex_rows = [p for p in holdings["other_positions"] if re.search(complex_types, p["type"], re.I)]
    zero_gross = (any(n.strip() == "derivative_gross_exposure_pct_nav=0" for n in rec["notes"])
                  and all(p["source_ids"] and p["weight_pct_nav"] == 0 for p in complex_rows))
    issues = []
    if not nav_basis(rec["weight_basis"]):
        issues.append("The reported weights do not have a verified total fund NAV denominator.")
    if rec["leverage_or_short_flag"] is not False:
        issues.append("A long-only, unlevered portfolio basis could not be verified.")
    if any(p["weight_pct_nav"] is not None and fraction(p["weight_pct_nav"]) < 0
           for p in holdings["holdings"] + holdings["other_positions"]):
        issues.append("The snapshot contains signed positions.")
    if complex_rows and not zero_gross:
        issues.append("Derivative or look-through positions need verified economic exposure. "
                      "A zero carrying value alone does not establish zero notional exposure.")
    return step / 2, issues


def calculate(holdings, compiler, assessment):
    """Accept Agent 1, 5 and 6 payloads and return the PortfolioMetrics JSON object."""
    positions = keyed(holdings["holdings"], "holding_id")
    rows = keyed(assessment["assessments"], "holding_id")
    require(positions.keys() == rows.keys(), "Assessments must cover exactly the disclosed stock IDs")
    buckets, owners, coefficients = score_plan(compiler)
    snapshot = holdings["snapshot_id"]
    disclosed = len(positions)
    total = holdings["known_total_stock_count_or_null"]
    if total is not None:
        require(type(total) is int and total >= disclosed, "Invalid full-fund stock count")
    full = holdings["inventory_status"] == "full"
    if full:
        require(total is None or total == disclosed, "Full inventory contradicts supplied stock count")
        total = disclosed
    basis = "full_inventory" if full else "disclosed_only" if total is None else "known_total_partial_inventory"
    half_step, scope_issues = portfolio_constraints(holdings)
    confirmed = 0
    unresolved = 0 if total is None else total - disclosed
    dir_counts, dir_weights = dict.fromkeys(DIRECTIONS, 0), dict.fromkeys(DIRECTIONS, ZERO)
    missing = []
    direct_exposed = direct_possible = direct_low = direct_high = resolved_stocks = known_stocks = ZERO
    ranked, uncertain_drivers = [], []
    known_confirmed = 0
    for hid in sorted(positions):
        row = rows[hid]
        require(row["snapshot_id"] == snapshot, f"Wrong snapshot for {hid}")
        status, direction, low, high, resolved = score_holding(row, buckets, owners, coefficients)
        weight = fraction(positions[hid]["weight_pct_nav"])
        if status == "confirmed":
            confirmed += 1
            dir_counts[direction] += 1
        elif status == "unresolved":
            unresolved += 1
        if (weight is None or not nav_basis(positions[hid]["weight_basis"], inherited=True)
                or weight < 0):
            missing.append((hid, status, high))
            if high > 0:
                uncertain_drivers.append(hid)
            continue
        known_stocks += weight
        w_lo, w_hi = max(ZERO, weight - half_step), min(HUNDRED, weight + half_step)
        if status == "confirmed":
            known_confirmed += 1
            dir_weights[direction] += weight
            direct_exposed += w_lo
        if status != "below_threshold":
            direct_possible += w_hi
        if resolved:
            resolved_stocks += weight
        direct_low += w_lo * low
        direct_high += w_hi * high
        if w_hi * high > 0:
            ranked.append((hid, w_lo * low, w_hi * high))
            if high != low:
                uncertain_drivers.append(hid)

    notes = list(scope_issues)
    breadth = None
    if total:
        breadth = bounds(HUNDRED * confirmed / total, HUNDRED * (confirmed + unresolved) / total)
    else:
        notes.append("Full-fund stock breadth is unavailable because the total stock count is "
                     + ("unknown." if total is None else "zero."))
    if missing:
        notes.append("Individual total-NAV weights are missing or unverified for "
                     + ", ".join(h for h, _, _ in missing) + ". Direction weights are known subtotals.")
    if unresolved:
        notes.append(f"{unresolved} stock positions have unresolved exposure, including any undisclosed "
                     "positions counted in the known full inventory.")
    if uncertain_drivers and not scope_issues:
        notes.append("Uncertain exposure or weights can change the driver order for "
                     + ", ".join(uncertain_drivers) + ".")
    if not full and total is None:
        notes.append("Counts are among disclosed stocks. Additional undisclosed stocks may exist.")

    rec = holdings["reconciliation"]
    cash_raw, other_raw, residual_raw, stock_total = (fraction(rec[k]) for k in (
        "known_cash_pct", "other_known_nav_pct", "unidentified_nav_pct_or_null", "disclosed_stock_nav_pct"))
    if any(v is not None and v < 0 for v in (cash_raw, other_raw, residual_raw, stock_total)):
        scope_issues.append("Reconciliation categories contain a negative NAV component.")
        notes.append(scope_issues[-1])
    cash, other = cash_raw or ZERO, other_raw or ZERO
    # Aggregates may be sums of rounded rows. If row-vs-aggregate precision is
    # available, one half-increment per component is a conservative error budget.
    n_known = disclosed - len(missing)
    n_other = max(1, len(holdings["other_positions"]))
    allowed_error = (n_known + n_other + 3) * half_step + MACHINE_NOISE
    stock_pool = ZERO
    if missing and stock_total is not None:
        stock_pool = max(ZERO, stock_total - known_stocks)
    unassigned = HUNDRED - known_stocks - stock_pool - cash - other
    if abs(unassigned) <= MACHINE_NOISE:
        unassigned = ZERO
    unbounded = unassigned < -allowed_error
    if stock_total is not None and stock_total < known_stocks - allowed_error:
        unbounded = True
    if not missing and stock_total is not None and stock_total > known_stocks + allowed_error:
        # The stated stock aggregate exceeds the reconstructed stock rows. Its
        # unexplained part stays in the residual if space exists on the NAV basis.
        if stock_total + cash + other > HUNDRED + allowed_error:
            unbounded = True
        notes.append("The stated disclosed-stock subtotal exceeds reconstructed stock weights. "
                     "Any unassigned long assets remain in the upper bound.")
    if residual_raw is not None and residual_raw > unassigned + allowed_error:
        # A residual can be reported including unweighted disclosed stocks.
        if missing and residual_raw <= unassigned + stock_pool + allowed_error:
            stock_pool = ZERO
            unassigned = HUNDRED - known_stocks - cash - other
        else:
            unbounded = True
    if half_step and not scope_issues:
        notes.append(f"Published weights use a documented nearest increment of {number(2*half_step)} "
                     "percentage points. NAV and index bounds allow for source rounding. Coverage "
                     "and directional weight subtotals use the published weights.")

    nav = index = fully = remainder = band = None
    available_missing = None
    if scope_issues:
        ranked = []
        notes.append("Report the supported stock-count findings. Withhold NAV-based figures, "
                     "ranked contributions and a whole-fund grade on this basis.")
    elif unbounded:
        notes.append("Reported components conflict beyond documented precision. The total-NAV "
                     "allocation cannot be reconciled. Withhold the whole-fund grade.")
        if known_stocks <= HUNDRED + MACHINE_NOISE:
            nav, index = bounds(direct_exposed, None), bounds(direct_low, None)
    else:
        # The nonnegative remaining mass on a verified 100% long-only NAV basis
        # has a mathematical upper bound even if no residual was separately printed.
        residual = max(ZERO, unassigned)
        unknown_high = max((h for _, _, h in missing), default=ZERO)
        unknown_stock_possible = any(s != "below_threshold" for _, s, _ in missing)
        structural_residual = (residual_raw is None or residual > allowed_error
                               or (residual_raw or ZERO) > ZERO)
        # A fully disclosed stock book plus verified ordinary cash can have a
        # rounding gap without any extra security. Model that gap via row weights.
        all_classified = (full and not missing and residual_raw == 0 and cash_raw is not None
                          and other_raw is not None and residual <= allowed_error)
        if all_classified:
            residual = ZERO
            structural_residual = False
        if residual or (missing and stock_pool):
            notes.append(f"The remaining long-asset NAV includes {number(stock_pool)}% assigned to "
                         f"disclosed stocks without verified individual weights and {number(residual)}% "
                         "unassigned. Each pool contributes to the portfolio bound only once.")
        if other:
            notes.append(f"Other long assets ({number(other)}% of NAV) contribute only to the upper index.")
        if cash_raw is None or other_raw is None:
            notes.append("Unverified cash or other-asset amounts are included in the residual.")
        possible_undisclosed_stocks = total is None or total > disclosed
        # Apply source-error allowances only to pools able to affect the given
        # metric. In particular, known cash never creates an equity effect.
        pool_slack = (n_known + 1) * half_step if missing and stock_pool else ZERO
        residual_slack = allowed_error - MACHINE_NOISE if structural_residual else ZERO
        max_residual = min(HUNDRED, residual + residual_slack)
        max_stock_pool = min(HUNDRED, stock_pool + pool_slack)
        other_hi = (other + n_other * half_step) if other else ZERO
        index_high = min(HUNDRED, direct_high + max_stock_pool * unknown_high + max_residual + other_hi)
        nav_high = direct_possible + (max_stock_pool if unknown_stock_possible else ZERO)
        if possible_undisclosed_stocks or unknown_stock_possible:
            nav_high += max_residual
        nav_high = min(HUNDRED, nav_high)
        direct_exposed, direct_low = min(direct_exposed, nav_high), min(direct_low, index_high)
        nav, index = bounds(direct_exposed, nav_high), bounds(direct_low, index_high)
        available_missing = min(HUNDRED, max_stock_pool + max_residual)
        fully = min(HUNDRED, resolved_stocks + cash)
        remainder = HUNDRED - fully
        if total != 0:
            band = {"low": grade(direct_low), "high": grade(index_high)}
        if band and band["low"] != band["high"]:
            notes.append("The supported exposure interval spans grade bands. Report the full range.")
    if not scope_issues:
        for hid, _, high in missing:
            if high > 0:
                upper = None if available_missing is None else available_missing * high
                ranked.append((hid, ZERO, upper))
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return {
        "snapshot_id": snapshot, "count_basis": basis, "total_stock_count": total,
        "disclosed_stock_count": disclosed, "confirmed_count": confirmed, "unresolved_count": unresolved,
        "breadth_pct_bounds": breadth, "exposed_nav_pct_bounds": nav, "assessed_nav_pct": number(fully),
        "unresolved_or_excluded_nav_pct": number(remainder), "index_bounds": index, "grade_or_range": band,
        "direction_breakdown": [
            {"direction": d, "count": dir_counts[d],
             "known_weight_pct_nav": None if scope_issues else number(dir_weights[d])}
            for d in DIRECTIONS
        ],
        "ranked_drivers": [
            {"holding_id": hid, "contribution_low_points": number(lo), "contribution_high_points": number(hi)}
            for hid, lo, hi in ranked
        ],
        "qualifications": notes,
    }
