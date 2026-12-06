"""Format frozen and reviewed facts for the one-page fund summary."""
from decimal import Decimal
import re

from portfolio import nav_basis


_SYMBOL = r"[A-Z0-9]{1,12}(?:[./-][A-Z0-9]{1,8})*"
_EXPLICIT_TICKER = re.compile(
    r"\b(?i:ticker(?:\s+symbol)?|NYSE(?:\s+Arca)?|NASDAQ|LSE|ASX|HKEX|TSX|"
    r"XETRA|BATS|CBOE|XNAS|XNYS|XLON|ARCX)\s*[:=]\s*(" + _SYMBOL + r")\b"
)
_NUMBER = r"[-+]?\d+(?:\.\d+)?"
_VENDOR_WEIGHT = re.compile(r"vendor-valued reported fund portfolio weight\s+(" + _NUMBER + r")\s*%", re.I)
_MARKET_WEIGHT = re.compile(r"portfolio_market_value_weight_pct\s*=\s*(" + _NUMBER + r")", re.I)
_ASSESSMENT_NUMBERS = re.compile(
    r"Of its ([\d,]+) stock holdings, ([\d,]+) \(([\d.]+%)\) have documented material "
    r"business exposure and together represent ([\d.]+%) of published portfolio market value\."
)


def _ticker(fund, supplied):
    share_class = fund.get("fund_share_class") or ""
    fund_id = (fund.get("fund_id") or "").strip()
    explicit = _EXPLICIT_TICKER.search(share_class) or _EXPLICIT_TICKER.search(fund_id)
    labeled = explicit.group(1) if explicit else None
    # A legacy run can use the ticker itself, or a ticker paired with a CUSIP or ISIN.
    if not labeled:
        match = re.fullmatch(r"([A-Z]{1,5}(?:[.-][A-Z]{1,2})?)(?::(?:[A-Z0-9]{9}|[A-Z0-9]{12}))?", fund_id)
        if match and match.group(1) not in {"ETF", "FUND", "CUSIP", "ISIN"}:
            labeled = match.group(1)
    if supplied is not None:
        if not isinstance(supplied, str) or not re.fullmatch(_SYMBOL, supplied.strip().upper()):
            raise ValueError("presentation.fund_ticker must be a ticker symbol.")
        ticker = supplied.strip().upper()
        if labeled and ticker != labeled:
            raise ValueError("The presentation ticker conflicts with the identified fund share class.")
        return ticker
    return labeled


def header_details(fund, scenario, presentation=None):
    """Use Q&A recorded by the host; original stipulations and analyst assumptions are distinct."""
    if presentation is None:
        presentation = {}
    if not isinstance(presentation, dict):
        raise ValueError("The trace presentation must be an object.")
    clarifications = presentation.get("clarifications", [])
    if not isinstance(clarifications, list):
        raise ValueError("presentation.clarifications must be a list of answered user questions.")
    lines = []
    for item in clarifications:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                 for k in ("question", "answer")):
            raise ValueError("Each clarification needs both the question asked and the user's answer.")
        lines.append(item["question"].strip() + " — " + item["answer"].strip())
    text = (scenario.get("original_text") or scenario["conditional_statement"]).strip()
    horizon = (scenario.get("horizon") or "").strip()
    # Put the onset convention in the dateline without repeating its explanation.
    horizon = re.sub(r", using the .+? information cutoff as the starting reference because the user supplied no effective date\.$",
                     "", horizon, flags=re.I)
    return _ticker(fund, presentation.get("fund_ticker")), text, horizon, lines


def assessment_parts(headline, *, restricted=False):
    """Separate the claim at a sentence boundary and preserve everything in a limited release."""
    # A sentence may end after a closing parenthesis, decimal or % sign. Requiring
    # sentence punctuation, whitespace and an uppercase successor protects decimals.
    boundary = None
    for candidate in re.finditer(r"(?<=[.!?])\s+(?=[A-Z0-9])", headline):
        prefix = headline[:candidate.start()]
        if re.search(r"(?:\b[A-Za-z]\.|\b(?:Inc|Corp|Co|Ltd|Mr|Dr|No|vs)\.)$", prefix):
            continue
        boundary = candidate
        break
    if not boundary:
        return headline, ""
    claim, details = headline[:boundary.start()], headline[boundary.end():]
    if not restricted:
        match = _ASSESSMENT_NUMBERS.fullmatch(details)
        if match:
            total, confirmed, count_pct, value_pct = match.groups()
            details = (f"Of its {total} stock holdings, {confirmed} ({count_pct}) have documented exposure. "
                       f"Together, they make up {value_pct} of the portfolio’s market value.")
    return claim, details


def holding_weight_label(holding, fund):
    """Use the position's sourced weight. Preserve precision and its total-fund denominator."""
    if not holding or not holding.get("source_ids"):
        return "Portfolio weight unavailable"
    basis = holding.get("weight_basis") or ""
    fund_basis = fund.get("reconciliation", {}).get("weight_basis") or ""
    sections = [part.strip() for part in basis.split(";")]
    market_basis = (re.search(r"\bmarket[ -]+values?\b", fund_basis, re.I)
                    and not re.search(r"\b(?:sleeve|subtotal|subportfolio)\b", fund_basis, re.I))
    market_weights = []
    for part in sections:
        match = _MARKET_WEIGHT.fullmatch(part) or (_VENDOR_WEIGHT.fullmatch(part) if market_basis else None)
        if match:
            market_weights.append(match.group(1))
    if market_weights:
        if len({Decimal(w) for w in market_weights}) > 1:
            raise ValueError(f"Conflicting published portfolio weights for {holding.get('holding_id')}.")
        return f"{market_weights[0]}% of portfolio market value"
    value = holding.get("weight_pct_nav")
    ambiguous = (r"\b(?:distinct from|differs? from|different from|not established|not verified|unconfirmed|"
                 r"(?:of|within) (?:the )?(?:fund |portfolio )?market[ -]+value)\b")
    inherited_nav = nav_basis(fund_basis) and not re.search(ambiguous, fund_basis, re.I)
    if (type(value) in (int, float) and Decimal(str(value)).is_finite()
            and nav_basis(basis, inherited=inherited_nav) and not re.search(ambiguous, basis, re.I)):
        display = format(Decimal(str(value)), 'f')
        if "." in display:
            display = display.rstrip('0').rstrip('.')
        return f"{display}% of fund NAV"
    return "Portfolio weight unavailable"
