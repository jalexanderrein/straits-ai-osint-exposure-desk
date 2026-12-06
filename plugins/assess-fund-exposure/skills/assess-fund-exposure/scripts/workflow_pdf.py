"""Append a released analysis and its evidence register to a one-page PDF."""
import os
import re
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape, quoteattr

from summary_pdf import _text, _unicode_fonts


def _web_url(locator):
    parsed = urlsplit(locator)
    if parsed.scheme.lower() in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password:
        return locator
    return ""


def _evidence_register(groups, ledger):
    """Number cited documents first, then include the rest of the released ledger."""
    documents, number_for, numbers = [], {}, {}
    cited = dict.fromkeys(key for section in groups for _, _, keys in section.blocks for key in keys)
    for key in dict.fromkeys([*cited, *ledger]):
        if key not in ledger:
            raise ValueError(f"Workflow appendix cites missing evidence {key}.")
        source = ledger[key]
        locator = (source.get("locator") or "").strip()
        # A fixed publication can have a filing date in one evidence record
        # and a retrieval date in another. Retain date snapshots for
        # mutable web pages and downloads such as latest-holdings.csv.
        fixed = urlsplit(locator).path.lower().endswith(".pdf")
        identity = (locator or key, None if fixed else source.get("available_on"))
        if identity not in numbers:
            numbers[identity] = len(documents) + 1
            documents.append([])
        index = numbers[identity]
        number_for[key] = index
        documents[index - 1].append((key, source))
    return documents, number_for, len({number_for[key] for key in cited})


def _reference_link(source, ledger):
    locator = _web_url((source.get("locator") or "").strip())
    if not locator:
        return "", False
    origin = urlsplit(locator)
    # The holdings file remains named as evidence. For BlackRock funds the reader
    # opens the verified product page where the holdings download is offered.
    if re.search(r"(?:^|\.)(?:ishares|blackrock)\.com$", origin.hostname or "", re.I) and (
        ".csv" in origin.path.lower() or "csv" in origin.query.lower()
    ):
        product_id = re.search(r"/products/(\d+)(?:/|$)", origin.path)
        matches = []
        for entry in ledger.values():
            candidate = _web_url((entry.get("locator") or "").strip())
            if not candidate:
                continue
            page = urlsplit(candidate)
            if (product_id and re.fullmatch(r"(?:www\.)?blackrock\.com", page.hostname or "", re.I)
                    and re.search(r"/products/" + product_id[1] + r"/[^/]+/?$", page.path)
                    and "." not in page.path.rsplit("/", 1)[-1] and not page.query and not page.fragment):
                return candidate, True
            if (page.netloc == origin.netloc and "/products/" in page.path
                    and not page.query and not page.fragment
                    and origin.path.startswith(page.path.rstrip("/") + "/")):
                matches.append(candidate)
        if matches:
            return max(matches, key=len), True
        return "", True
    return locator, False


def _appendix_bytes(ticker, groups, documents, number_for, cited_count, ledger):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph,
                                    SimpleDocTemplate, Spacer)

    from workflow_map import define_page_reference, draw_workflow_map

    def clean(text):
        return escape(_text(text))

    corpus = [ticker]
    for group in groups:
        corpus.extend([group.title, group.description or ""])
        for heading, paragraphs, _ in group.blocks:
            corpus += [heading, *paragraphs]
    for entries in documents:
        for key, source in entries:
            corpus += [key, source.get("title") or key, source.get("publisher") or "",
                       str(source.get("available_on") or "")]
            if not _web_url(source.get("locator") or ""):
                corpus.append(source.get("locator") or "")
    content_text = " ".join(_text(x) for x in corpus)
    regular, bold = "Helvetica", "Helvetica-Bold"
    try:
        content_text.encode("cp1252")
    except UnicodeEncodeError:
        pair = _unicode_fonts(content_text)
        if pair is None:
            raise ValueError("A font covering all appendix characters is required. Use the host PDF tools with a suitable font.")
        regular, bold_face = pair
        bold = bold_face or regular

    ink, teal, gray, line = "#192D34", "#116557", "#425B60", "#C7D9D4"

    def style(name, font, size, leading, color, **kwargs):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                              textColor=colors.HexColor(color), allowWidows=0, **kwargs)

    section = style("Workflow section", bold, 18.5, 23, ink, spaceAfter=4, keepWithNext=True)
    role_description = style("Role description", regular, 11.4, 15.1, gray,
                             spaceAfter=7, keepWithNext=True)
    heading = style("Workflow finding", bold, 12.1, 16, teal, spaceBefore=9, spaceAfter=3, keepWithNext=True)
    body = style("Workflow body", regular, 10.5, 14.2, ink, spaceAfter=4)
    citations = style("Citations", regular, 8.4, 11.2, teal, spaceAfter=4)
    ref_title = style("Source title", bold, 10.5, 13.6, teal)
    ref_meta = style("Source details", regular, 9.1, 12, gray, leftIndent=3, spaceAfter=4)
    output = BytesIO()
    margin = 43
    class WorkflowDocument(SimpleDocTemplate):
        def afterFlowable(self, item):
            mark = getattr(item, "outline_mark", None)
            if mark:
                key, title = mark
                anchor = "workflow-" + key
                self.canv.bookmarkHorizontalAbsolute(anchor, self.frame._y + item.height + item.getSpaceAfter() + 4)
                if key == "7B" or key.startswith("7B-draft-"):
                    title += " (draft)" if key == "7B" else " (draft " + key.split("-")[-1] + ")"
                elif key == "7B-final":
                    title += " (final release)"
                elif key.startswith("review-"):
                    title += " (review " + key.split("-")[-1] + ")"
                self.canv.addOutlineEntry(title, anchor)
                define_page_reference(self.canv, key, self.page + 1, regular)

    def section_heading(title, key):
        item = Paragraph(clean(title), section)
        item.outline_mark = key, _text(title)
        return item

    doc = WorkflowDocument(output, pagesize=letter, leftMargin=margin, rightMargin=margin,
                           topMargin=55, bottomMargin=43, title=f"{ticker} — PESTEL workflow")
    story = [Spacer(1, 1), PageBreak()]
    cover_notice = "Evidence numbers appear beside the findings they support."

    def page_header(canvas, model):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor(line))
        canvas.line(margin, 753, 612 - margin, 753)
        canvas.setFillColor(colors.HexColor(teal))
        canvas.setFont(bold, 9)
        canvas.drawString(margin, 764, "PESTEL   /   FUND EXPOSURE")
        label = _text(ticker)
        pts = 9
        if canvas.stringWidth(label, regular, pts) > 270:
            label = "Workflow and evidence"
        canvas.setFont(regular, pts)
        canvas.drawRightString(612 - margin, 764, label)
        canvas.line(margin, 34, 612 - margin, 34)
        canvas.setFillColor(colors.HexColor(gray))
        canvas.setFont(regular, 8.4)
        if model.page == 1:
            canvas.drawString(margin, 22, "Analysis workflow and evidence")
        else:
            canvas.setFillColor(colors.HexColor(teal))
            canvas.drawString(margin, 22, "Return to workflow contents")
            canvas.linkRect("Return to workflow contents", "workflow-map",
                            (margin-2, 14, margin+130, 34), relative=0, thickness=0)
            canvas.setFillColor(colors.HexColor(gray))
        canvas.drawRightString(612 - margin, 22, f"Page {model.page + 1}")
        if model.page == 1:
            canvas.bookmarkHorizontalAbsolute("workflow-map", 788)
            canvas.addOutlineEntry("Workflow contents", "workflow-map")
            draw_workflow_map(canvas, groups, bool(documents), regular, bold)
        canvas.restoreState()

    for group_number, group in enumerate(groups):
        if group_number:
            story.extend([CondPageBreak(135), Spacer(1, 12)])
        story.append(section_heading(group.title, group.key))
        if group.description:
            story.append(Paragraph(clean(group.description), role_description))
        for name, paragraphs, keys in group.blocks:
            if name:
                story.append(Paragraph(clean(name), heading))
            story.extend(Paragraph(clean(p), body) for p in paragraphs if p)
            if keys:
                indices = dict.fromkeys(number_for[key] for key in keys)
                references = "  ".join(f'<link href="#evidence-{n}" color="{teal}">[{n}]</link>' for n in indices)
                story.append(Paragraph("Sources  " + references, citations))

    if documents:
        if story:
            story.append(PageBreak())
        story.extend([section_heading("Evidence and sources", "evidence"),
                      Paragraph(f"The run records {len(ledger)} evidence entries across {len(documents)} sources. "
                                + cover_notice + " Select a linked title to open the source.", body),
                      Spacer(1, 4)])
        for n, entries in enumerate(documents, 1):
            if n == cited_count + 1:
                story.append(Paragraph("Additional evidence used in the run", heading))
            _, source = entries[0]
            url, holdings_file = _reference_link(source, ledger)
            titles = list(dict.fromkeys(s.get("title") or key for key, s in entries))
            title_text = clean(" / ".join(titles))
            if url:
                title_text = f'<link href={quoteattr(url)} color="{teal}">{title_text}</link>'
            ref_heading = Paragraph(f'<a name="evidence-{n}"/>[{n}]   {title_text}', ref_title)
            publishers = dict.fromkeys(x["publisher"] for _, x in entries if x.get("publisher"))
            details = list(publishers)
            dates = list(dict.fromkeys(str(s["available_on"]) for _, s in entries if s.get("available_on")))
            if dates:
                details.append(("Available " if len(dates) == 1 else "Evidence dates ") + ", ".join(dates))
            if holdings_file:
                details.append("Holdings file · opens fund website" if url else "Dated holdings file")
            if not url and not holdings_file and source.get("locator"):
                details.append(source["locator"])
            details.append("Evidence " + ", ".join(key for key, _ in entries))
            story.append(KeepTogether([ref_heading, Paragraph(clean("  ·  ".join(details)), ref_meta), Spacer(1, 4)]))
    if story:
        doc.build(story, onFirstPage=page_header, onLaterPages=page_header)
        return output.getvalue()
    return b""


def append_workflow(summary_path, output_path, ticker_or_name, groups, ledger):
    """Combine the summary page, released workflow and complete source register atomically."""
    try:
        from pypdf import PdfReader, PdfWriter
        import reportlab
    except ImportError as exc:
        raise ValueError("Generating a workflow PDF requires ReportLab and pypdf. Use the bundled Python runtime.") from exc
    documents, numbers, cited_count = _evidence_register(groups, ledger)
    initial = PdfReader(BytesIO(Path(summary_path).read_bytes()))
    if len(initial.pages) != 1:
        raise ValueError("The workflow must begin with exactly one summary page.")
    appendix = _appendix_bytes(ticker_or_name, groups, documents, numbers, cited_count, ledger)
    writer = PdfWriter()
    writer.append(initial)
    if appendix:
        writer.append(PdfReader(BytesIO(appendix)))
    writer.add_metadata({"/Title": f"{ticker_or_name} — fund exposure and PESTEL workflow"})
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp_name = tmp.name
            writer.write(tmp)
        os.replace(tmp_name, path)
    finally:
        writer.close()
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return path
