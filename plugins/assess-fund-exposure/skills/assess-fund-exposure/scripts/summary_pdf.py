"""Write one searchable US Letter page using the PDF standard fonts and Python 3.9+."""
import io
import os
from pathlib import Path
import tempfile
import unicodedata
from urllib.parse import quote, urlsplit


# Adobe standard Helvetica metrics for ASCII, in thousandths of an em.
_WIDTHS = {
    "regular": (
        278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,
        556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,
        1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,
        667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,
        333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,
        556,556,333,500,278,556,500,722,500,500,500,334,260,334,584),
    "bold": (
        278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,
        556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,
        975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,
        667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,
        333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,
        611,611,389,556,333,611,556,778,556,556,500,389,280,389,584),
}
_EXTENDED = {"–":556, "—":1000, "…":1000, "€":556, "‘":278, "’":278, "“":500, "”":500,
             "•":350, "£":556, "¥":556, "©":737, "®":737, "±":584, "×":584, "÷":584}
_REPLACEMENTS = str.maketrans({"−":"-", "‐":"-", "‑":"-", " ":" ", " ":" ", "≈":"approximately ",
                               "≥":">=", "≤":"<=", "→":" to ", "₹":"INR ", "₩":"KRW ", "₽":"RUB ",
                               "₱":"PHP ", "₺":"TRY ", "₫":"VND ", "⁄":"/", "​":""})
_INK = (0.08, 0.16, 0.20)
_MUTED = (0.20, 0.31, 0.34)
_TEAL = (0.03, 0.34, 0.32)
_RULE = (0.72, 0.79, 0.78)


class PageOverflow(ValueError):
    """The complete brief cannot fit at the minimum readable type size."""


def _text(value):
    text = " ".join(unicodedata.normalize("NFKC", str(value)).translate(_REPLACEMENTS).split())
    return text


def _width(text, size, font):
    def advance(char):
        if char in _EXTENDED:
            return _EXTENDED[char]
        base = unicodedata.normalize("NFKD", char)[0]
        index = ord(base) - 32
        return _WIDTHS[font][index] if 0 <= index < 95 else 1050
    return sum(advance(char) for char in text) * size / 1000


def _lines(text, size, font, width, measure):
    current = ""
    for word in text.split():
        joined = (current + " " + word).strip()
        if measure(joined, size, font) <= width:
            current = joined
            continue
        if current:
            yield current
        current = ""
        # Very long security identifiers or unspaced source labels can span lines.
        for char in word:
            if measure(current + char, size, font) > width and current:
                yield current
                current = ""
            current += char
    if current:
        yield current


def _literal(raw):
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _numbers(values):
    return " ".join(f"{n:.3f}" for n in values).encode("ascii")


def _plan(fund, scenario, dates, sections, sources, size, measure, clarifications, weights, claim):
    margin, width, y = 43, 526, 741
    commands = []
    links = []

    def rule(at, color, thickness):
        commands.append(("rule", at, color, thickness))

    def line(text, x, y, font, pts, color):
        commands.append(("text", text, x, y, font, pts, color))

    def paragraph(text, pts, leading, font="regular", color=_INK, url=None, inset=0):
        nonlocal y
        x = margin + inset
        for chunk in _lines(text, pts, font, width - inset, measure):
            line(chunk, x, y, font, pts, color)
            if url:
                links.append(((x, y - 3, x + measure(chunk, pts, font), y + pts), url))
            y -= leading

    rule(773, _TEAL, 3)
    fund_label = "Fund: " + fund
    title_size = size + 9
    scenario_inset = 0
    # Keep short tickers alongside the scenario. A name or long code gets its own line.
    if measure(fund_label, title_size, "bold") <= 170:
        line(fund_label, margin, y, "bold", title_size, _INK)
        scenario_inset = max(149, measure(fund_label, title_size, "bold") + 24)
    else:
        paragraph(fund_label, title_size, title_size + 5, "bold")
    paragraph("SCENARIO: " + scenario, size + 1.5, size + 5.5, "bold", _TEAL, inset=scenario_inset)
    if clarifications:
        y -= 2
        paragraph("Clarifications", size - .5, size + 3, "bold", _MUTED, inset=scenario_inset)
        for clarification in clarifications:
            line("•", margin + scenario_inset, y, "regular", size - .5, _MUTED)
            paragraph(clarification, size - .5, size + 3, inset=scenario_inset + 11)
    if dates:
        y -= 4
        paragraph(dates, 9, 12, color=_MUTED)
    for heading, paragraphs in sections:
        y -= size * .42
        rule(y+4, _RULE, .5)
        y -= size * 1.05
        paragraph(heading, size + .7, size + 4.2, "bold", _TEAL)
        for index, content in enumerate(paragraphs):
            is_claim = heading.casefold() == "assessment" and index == 0 and content == claim
            paragraph(content, size, size * 1.31, "bold" if is_claim else "regular")
            y -= size * .23
    if weights:
        y -= 4
        paragraph("PESTEL weights: " + weights, 9.5, 12, color=_MUTED)
    if sources:
        y -= 3
        rule(y+3, _RULE, .5)
        y -= 10
        line("Sources", margin, y, "bold", 9.5, _TEAL)
        y -= 13
        # One or two lines of short source labels usually suffice.
        x = margin
        for label, url in sources:
            pts = 9
            label_width = measure(label, pts, "regular")
            if label_width > width:
                if x != margin:
                    y -= 12
                paragraph(label, pts, 12, color=_TEAL if url else _MUTED, url=url)
                x = margin
                continue
            if x != margin and x + label_width > margin + width:
                y -= 12
                x = margin
            line(label, x, y, "regular", pts, _TEAL if url else _MUTED)
            if url:
                links.append(((x, y-2, x+label_width, y+pts), url))
            x += label_width + 17
        y -= 12
    return commands, links, y


def _document(commands, links, title):
    stream = [b"1 1 1 rg 0 0 612 792 re f"]
    for op in commands:
        if op[0] == "rule":
            _, y, color, thickness = op
            stream.append(_numbers(color) + b" RG " + _numbers([thickness]) + b" w " +
                          _numbers([43, y]) + b" m " + _numbers([569, y]) + b" l S")
        else:
            _, text, x, y, font, pts, color = op
            resource = b"/F2" if font == "bold" else b"/F1"
            stream.append(b"BT " + _numbers(color) + b" rg " + resource + b" " +
                          _numbers([pts]) + b" Tf 1 0 0 1 " + _numbers([x, y]) + b" Tm " +
                          _literal(text.encode("cp1252")) + b" Tj ET")
    content = b"\n".join(stream) + b"\n"
    annotations = b" ".join(f"{n} 0 R".encode("ascii") for n in range(8, 8+len(links)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font "
        b"<< /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R /Annots [" + annotations + b"] >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"endstream",
        b"<< /Title " + _literal(b"\xfe\xff" + title.encode("utf-16be")) + b" /Creator (PESTEL Fund Exposure) >>",
    ]
    for rect, url in links:
        uri = quote(url, safe=":/?#[]@!$&'()*+,;=%").encode("ascii")
        objects.append(b"<< /Type /Annot /Subtype /Link /Rect [" + _numbers(rect) + b"] "
                       b"/Border [0 0 0] /A << /S /URI /URI " + _literal(uri) + b" >> >>")
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{i} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    end = len(pdf)
    pdf.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R /Info 7 0 R >>\nstartxref\n{end}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)


def _unicode_fonts(text):
    """Find an embeddable system font covering this page when WinAnsi is insufficient."""
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError:
        return None
    # This compact renderer lays out horizontal, left-to-right text.
    if any(unicodedata.bidirectional(c) in ("R", "AL", "AN") or unicodedata.combining(c)
           for c in text):
        return None
    candidates = (("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", None),
                  ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
                  ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "NotoSans-Bold.ttf"),
                  ("C:/Windows/Fonts/arial.ttf", "arialbd.ttf"))
    required = {ord(c) for c in text}
    for i, (candidate, bold_filename) in enumerate(candidates):
        if not Path(candidate).is_file():
            continue
        name = f"PESTELUnicode{i}"
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, candidate))
        if required <= pdfmetrics.getFont(name).face.charToGlyph.keys():
            if bold_filename:
                bold_path = Path(candidate).with_name(bold_filename)
                bold = name + "Bold"
                if bold_path.is_file():
                    if bold not in pdfmetrics.getRegisteredFontNames():
                        pdfmetrics.registerFont(TTFont(bold, str(bold_path)))
                    if required <= pdfmetrics.getFont(bold).face.charToGlyph.keys():
                        return name, bold
            return name, None
    return None


def _embedded_document(commands, links, title, fonts):
    from reportlab.pdfgen.canvas import Canvas
    output = io.BytesIO()
    page = Canvas(output, pagesize=(612, 792))
    page.setTitle(title)
    page.setFillColorRGB(1, 1, 1)
    page.rect(0, 0, 612, 792, stroke=0, fill=1)
    for op in commands:
        if op[0] == "rule":
            _, y, color, thickness = op
            page.setStrokeColorRGB(*color)
            page.setLineWidth(thickness)
            page.line(43, y, 569, y)
        else:
            _, text, x, y, weight, pts, color = op
            page.setFillColorRGB(*color)
            regular, bold = fonts
            if weight == "bold" and bold is None:
                # A thin stroke keeps emphasis visible for scripts with only a regular face.
                page.setStrokeColorRGB(*color)
                page.setLineWidth(pts * .032)
                page.setFont(regular, pts)
                page.drawString(x, y, text, mode=2)
            else:
                page.setFont(bold if weight == "bold" else regular, pts)
                page.drawString(x, y, text)
    for rect, url in links:
        page.linkURL(quote(url, safe=":/?#[]@!$&'()*+,;=%"), rect, thickness=0)
    page.showPage()
    page.save()
    return output.getvalue()


def render_summary(path, fund_name, scenario, as_of, holdings_as_of, sections, sources, *,
                   ticker=None, clarifications=(), horizon=None, weights=None, claim=None):
    """Render reviewed text and optional HTTP source links. Oversize input raises ValueError."""
    fund = _text(ticker or fund_name or "")
    scenario = _text(scenario)
    clarifications = [_text(answer) for answer in clarifications if answer and _text(answer)]
    weights = _text(weights) if weights else ""
    claim = _text(claim) if claim else None
    dates = "   |   ".join(label + _text(value) for label, value in
                          [("Assessment ", as_of), ("Holdings ", holdings_as_of), ("Horizon ", horizon)] if value)
    sections = [(_text(h), [_text(p) for p in paragraphs if p]) for h, paragraphs in sections]
    # Preserve compact treatment for older callers that supplied weights as a section.
    if not weights:
        weights = next((" ".join(p) for h, p in sections if h.casefold() == "pestel weights"), "")
    sections = [(h, p) for h, p in sections if h.casefold() != "pestel weights"]
    if not fund or not scenario or not any(paragraphs for _, paragraphs in sections):
        raise ValueError("Provide the fund, scenario and a reviewed assessment paragraph.")
    validated_sources = []
    for label, url in sources:
        if url and (urlsplit(url).scheme.lower() not in {"http", "https"} or not urlsplit(url).netloc):
            raise ValueError("Use an HTTP(S) source URL, or a named citation with an empty URL.")
        validated_sources.append((_text(label), url))
    strings = [fund, scenario, dates, weights, *clarifications] + [label for label, _ in validated_sources]
    for heading, paragraphs in sections:
        strings.extend([heading, *paragraphs])
    text = " ".join(strings)
    measure, unicode_fonts = _width, None
    try:
        text.encode("cp1252")
    except UnicodeEncodeError as exc:
        unicode_fonts = _unicode_fonts(text)
        if unicode_fonts is None:
            raise ValueError(f"No compatible PDF font for {text[exc.start:exc.end]!r}. "
                             "Use the issuer's recognized Latin-script name or an accurate "
                             "English rendering and retain the security identifier.") from exc
        from reportlab.pdfbase.pdfmetrics import stringWidth

        def measure(value, size, weight):
            regular, bold = unicode_fonts
            return stringWidth(value, (bold or regular) if weight == "bold" else regular, size)
    for size in (12, 11.5, 11, 10.5, 10, 9.5):
        commands, links, bottom = _plan(fund, scenario, dates, sections, validated_sources, size, measure,
                                        clarifications, weights, claim)
        if bottom >= 28:
            break
    else:
        raise PageOverflow("Summary exceeds one readable page. Shorten the fund/scenario display wording, "
                         "optional explanations or source labels; preserve every release qualification.")
    title = fund + " | Fund exposure"
    data = (_embedded_document(commands, links, title, unicode_fonts) if unicode_fonts
            else _document(commands, links, title))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp_name = tmp.name
        try:
            tmp.write(data)
            tmp.close()
            os.replace(tmp_name, path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
    return path
