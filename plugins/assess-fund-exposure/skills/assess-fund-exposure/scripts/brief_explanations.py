"""Select reviewed signals and put familiar disclosure language into plain English."""
import re


def _watch_description(observation, why):
    # Convert common research shorthand without changing the direction or
    # degree of certainty of the reviewed signal.
    observation = observation.replace("discretionary spending indicators", "spending on optional purchases")
    why = (why.replace("Extended disruption could exhaust inventory", "A longer disruption could use up supplies")
              .replace("These could distinguish an actual decline in domestic demand from concern about the scenario.",
                       "A sustained decline would be evidence that households or advertisers are already spending less.")
              .replace("could keep customer output running", "could allow customers to keep producing"))
    observation = re.sub(
        r"^Duration of production interruptions and verified shipments at (.+?)\.$",
        r"Track how long production stops at \1 and when shipments resume.", observation)
    if observation.startswith("Mainland platform sales, "):
        observation = "Track mainland platform sales, " + observation[len("Mainland platform sales, "):]
    ending = "" if observation.endswith((".", "!", "?", "…")) else "."
    return observation + ending + " " + why


def watch_items(report, highlighted=()):
    """Return up to two different observations, each paired with its significance."""
    candidates = []
    seen = set()
    for item in report["change_indicators"]:
        observation = item["observation"].strip()
        why = item["why_it_matters"].strip()
        if observation and why and observation.casefold() not in seen:
            seen.add(observation.casefold())
            candidates.append((set(item["effect_ids"]), observation, why))

    remaining = {eid for row in highlighted for eid in row["effect_ids"]}
    covered = set()
    results = []
    while candidates and len(results) < 2:
        # Prefer a highlighted mechanism still missing from the page, then a fresh
        # mechanism. On equal evidence keep the writer's original priority.
        chosen = max(candidates, key=lambda row: (bool(remaining & row[0]), bool(row[0] - covered)))
        effects, observation, why = chosen
        candidates.remove(chosen)
        covered.update(effects)
        remaining.difference_update(effects)
        results.append(_watch_description(observation, why))
    return results


def plain_limits(notes, report):
    """Preserve release conditions and simplify recognized legacy wording only."""
    notes = notes or report["limitations"]
    if any(n.startswith("Approved headline: ") for n in report["review_disposition"]["release_qualifications"]):
        return list(dict.fromkeys(notes))
    count = r"([\d,]+)"
    weight = r"(\d+(?:\.\d+)?%)"
    patterns = [
        (rf"The {count} identified stocks establish a minimum\. The remaining {count} securities are unresolved, "
         r"so the evidence does not give a central estimate of how many stocks would be affected\.",
         r"We found evidence of exposure for at least \1 stocks. Some of the other \2 could also be affected. We don’t yet know how many."),
        (rf"The {weight} figure uses (.+?) published position market values\. It measures the size of the identified positions\. "
         r"A whole-fund NAV exposure grade and a forecast of investment loss are unavailable\.",
         r"The identified stocks made up \1 of the portfolio on \2. This is their size in the fund. "
         r"We can’t predict how much the fund would lose or reliably grade exposure across all its net assets."),
        (rf"The {weight} (.+?) geographic concentration overlaps with the {weight} issuer-confirmed group\. "
         r"The geographic figure is a screening measure\.",
         r"Stocks classified in \2 make up \1 of the portfolio. That includes some of the same stocks as the confirmed \3, "
         r"so adding the percentages would count them twice."),
    ]
    result = []
    for note in dict.fromkeys(notes):
        for pattern, replacement in patterns:
            match = re.fullmatch(pattern, note)
            if match:
                note = match.expand(replacement)
                break
        result.append(note)
    return result
