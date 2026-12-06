"""Draw the linked workflow contents on a single US Letter page."""
from math import atan2, cos, pi, sin

from reportlab.lib.colors import HexColor

from agent_sections import ROLE_NAMES


INK = HexColor("#192D34")
TEAL = HexColor("#116557")
MUTED = HexColor("#425B60")
TRACK = HexColor("#88A4A2")
ACTIVE = HexColor("#EAF4F1")
INACTIVE = HexColor("#F3F5F5")
BORDER = HexColor("#C2D2CF")
BACKGROUND = HexColor("#FFFFFF")


def _page_reference(canvas, key, x, y):
    # The section may start several pages later. Its page-number form is
    # defined when the corresponding section heading is actually placed.
    canvas.saveState()
    canvas.translate(x - 28, y - 2)
    canvas.doForm("workflow-pg-" + key)
    canvas.restoreState()


def define_page_reference(canvas, key, number, font):
    canvas.beginForm("workflow-pg-" + key, 0, 0, 28, 12)
    canvas.setFillColor(MUTED)
    canvas.setFont(font, 8)
    canvas.drawRightString(28, 2, f"p. {number}")
    canvas.endForm()


def _path(canvas, points, arrow=True, dashed=False):
    canvas.saveState()
    canvas.setStrokeColor(TRACK)
    canvas.setFillColor(TRACK)
    canvas.setLineWidth(1)
    if dashed:
        canvas.setDash(3, 2.2)
    p = canvas.beginPath()
    p.moveTo(*points[0])
    for xy in points[1:]:
        p.lineTo(*xy)
    canvas.drawPath(p, stroke=1, fill=0)
    if arrow:
        x, y = points[-1]
        x0, y0 = points[-2]
        angle = atan2(y - y0, x - x0)
        tip = canvas.beginPath()
        tip.moveTo(x, y)
        for side in (-1, 1):
            a = angle + pi + side * .52
            tip.lineTo(x + 4.5*cos(a), y + 4.5*sin(a))
        tip.close()
        canvas.drawPath(tip, stroke=0, fill=1)
    canvas.restoreState()


FA_CARDS = (("6F1", "Accounting"), ("6F2", "Treasury"), ("6F3", "Trading and markets"), ("6F4", "Forecasting"))


def _financial_rows(canvas, by_key, card, caption, group_label):
    """Layout used when the run includes the financial analyst team (prompt pack 0.3)."""
    h = 36
    _path(canvas, [(171, 302), (171, 290)])
    card("calculator", 55, 290, 231, h, label="Calculation", name="Portfolio metrics")
    _path(canvas, [(286, 272), (329, 272)])
    card("6F", 329, 290, 228, h, label="Agent 6F · Lead")
    xs, w, step = 47, 122.75, 132.75
    centers = [xs + i*step + w/2 for i in range(4)]
    _path(canvas, [(441, 254), (441, 247)], arrow=False)
    _path(canvas, [(centers[0], 247), (centers[-1], 247)], arrow=False)
    run = []
    for i, (key, name) in enumerate(FA_CARDS):
        skipped = by_key[key].status == "skipped"
        _path(canvas, [(centers[i], 247), (centers[i], 240)], arrow=not skipped, dashed=skipped)
        card(key, xs + i*step, 240, w, h, name=name + (" (skipped)" if skipped else ""), specialist=False)
        if not skipped:
            run.append(centers[i])
            _path(canvas, [(centers[i], 204), (centers[i], 197)], arrow=False)
    if run:
        _path(canvas, [(min(run), 197), (max(run + [441]), 197)], arrow=False)
        _path(canvas, [(441, 197), (441, 190)])
    caption(55, 178, "Financial analysis is advisory. It informs", 8.3)
    caption(55, 167, "limitations and watch signals, not the index.", 8.3)
    # 7A's brief reaches the report writer along the right margin.
    _path(canvas, [(557, 321.5), (572, 321.5), (572, 172), (557, 172)])
    card("7B", 329, 190, 228, h, label="Agent 7B · Draft")
    _path(canvas, [(423, 154), (423, 134)])
    _path(canvas, [(493, 134), (493, 154)], dashed=True)
    caption(499, 141, "If revision is needed", 7.6)
    card("8", 329, 134, 228, h)
    _path(canvas, [(329, 116), (286, 116)])
    card("7B-final", 55, 134, 231, h, label="Agent 7B · Release", name=ROLE_NAMES["7B"])


def draw_workflow_map(canvas, sections, has_evidence, regular, bold):
    by_key = {s.key:s for s in sections}
    canvas.saveState()

    def caption(x, y, text, size=9):
        canvas.setFillColor(MUTED)
        canvas.setFont(regular, size)
        canvas.drawString(x, y, text)

    def group_label(x, y, text):
        canvas.setFillColor(TEAL)
        canvas.setFont(bold, 10.1)
        canvas.drawString(x, y, text)

    def card(key, x, top, w, h=39, *, label=None, name=None, specialist=False):
        section = by_key[key]
        skipped = section.status == "skipped"
        canvas.saveState()
        canvas.setStrokeColor(BORDER if skipped else TRACK)
        canvas.setFillColor(INACTIVE if skipped else ACTIVE if specialist else BACKGROUND)
        if skipped:
            canvas.setDash(2.2, 2.2)
        canvas.roundRect(x, top-h, w, h, 5, stroke=1, fill=1)
        name = name or ROLE_NAMES[key]
        canvas.setFillColor(MUTED if skipped else TEAL)
        canvas.setFont(bold, 8.2)
        canvas.drawString(x+7, top-12.5, label or "Agent " + key)
        _page_reference(canvas, key, x+w-7, top-12.5)
        pts = 9.8 if specialist else 11.4
        while canvas.stringWidth(name, bold, pts) > w - 14 and pts > 8:
            pts -= .25
        canvas.setFillColor(INK)
        canvas.setFont(bold, pts)
        canvas.drawString(x+7, top-27, name)
        if specialist:
            canvas.setFillColor(MUTED if skipped else TEAL)
            canvas.setFont(regular, 8.3)
            canvas.drawString(x+7, top-41, "Skipped" if skipped else "Active")
        link_label = section.title
        if key in ("7B", "7B-final"):
            link_label += " (" + ("draft" if key == "7B" else "final release") + ")"
        if skipped:
            link_label += " (skipped)"
        canvas.linkRect(link_label, "workflow-" + key, (x, top-h, x+w, top),
                        relative=0, thickness=0)
        canvas.restoreState()

    canvas.setFillColor(INK)
    canvas.setFont(bold, 23)
    canvas.drawString(43, 720, "Workflow contents")
    caption(43, 701, "Select an agent to read its findings or see why it was skipped.", 10.2)
    group_label(55, 671, "Fund")
    group_label(329, 671, "Scenario")

    # Each input has its own entry point. Both inform the historical review.
    _path(canvas, [(171, 622), (171, 594)])
    _path(canvas, [(441, 622), (441, 609), (237, 609), (237, 594)])
    _path(canvas, [(441, 622), (441, 594)])
    card("1", 55, 661, 231)
    card("0", 329, 661, 228)
    _path(canvas, [(55, 574), (34, 574), (34, 321.5), (55, 321.5)])
    card("2", 55, 594, 231)
    card("3", 329, 594, 228)

    # The six specialist branches match the six boxes in the user's workflow.
    # Dashed drops lead to each skipped route's explanation; only active
    # branches pass findings on to the compiler.
    group_label(48, 524, "PESTEL specialists")
    caption(195, 524, "A positive scenario weight activates the specialist.", 8.8)
    keys = ["4a", "4b", "4c", "4d", "4e", "4f"]
    sx, sw, step = 47, 81, 87.5
    centers = [sx + i*step + sw/2 for i in range(6)]
    _path(canvas, [(171, 555), (171, 510)], arrow=False)
    _path(canvas, [(441, 555), (441, 510)], arrow=False)
    _path(canvas, [(centers[0], 510), (centers[-1], 510)], arrow=False)
    active = []
    for i, key in enumerate(keys):
        x = centers[i]
        skipped = by_key[key].status == "skipped"
        _path(canvas, [(x, 510), (x, 495)], arrow=not skipped, dashed=skipped)
        if not skipped:
            active.append(x)
            _path(canvas, [(x, 445), (x, 429)], arrow=False)
    if active:
        _path(canvas, [(min(224, *active), 429), (max(224, *active), 429)], arrow=False)
        _path(canvas, [(224, 429), (224, 412)])
    follow_up = by_key["5"].follow_up
    if follow_up:
        targets = [centers[i] + 17 for i, key in enumerate(keys) if key in follow_up]
        _path(canvas, [(330, 392.5), (565, 392.5), (565, 437), (min(targets), 437)], arrow=False, dashed=True)
        for target in targets:
            _path(canvas, [(target, 437), (target, 445)], dashed=True)
        caption(372, 399, "Clarification requested", 8.8)
    else:
        caption(348, 396, "The compiler can ask a specialist", 8.8)
        caption(348, 384, "to clarify overlapping findings.", 8.8)
    for i, key in enumerate(keys):
        domain = ROLE_NAMES[key].split()[0]
        card(key, sx + i*step, 495, sw, 50, specialist=True, name=domain)

    card("5", 95, 412, 235)
    _path(canvas, [(224, 373), (224, 357), (171, 357), (171, 341)])
    _path(canvas, [(224, 357), (441, 357), (441, 341)])
    card("6", 55, 341, 231)
    card("7A", 329, 341, 228)
    if "6F" in by_key:
        _financial_rows(canvas, by_key, card, caption, group_label)
        rule, label_y, jump_y = 88, 70, 53
    else:
        _path(canvas, [(171, 302), (171, 273)])
        _path(canvas, [(441, 302), (441, 273)])
        _path(canvas, [(286, 253.5), (329, 253.5)])
        card("calculator", 55, 273, 231, label="Calculation", name="Portfolio metrics")
        card("7B", 329, 273, 228, label="Agent 7B · Draft")
        _path(canvas, [(423, 234), (423, 193)])
        _path(canvas, [(493, 193), (493, 234)], dashed=True)
        caption(499, 217, "If revision", 8.3)
        caption(499, 207, "is needed", 8.3)
        _path(canvas, [(329, 173.5), (286, 173.5)])
        card("8", 329, 193, 228)
        card("7B-final", 55, 193, 231, label="Agent 7B · Release", name=ROLE_NAMES["7B"])

        rule, label_y, jump_y = 125, 106, 82

    jumps = []
    if "research" in by_key:
        jumps.append(("research", "Scenario research"))
    if has_evidence:
        jumps.append(("evidence", "Evidence and sources"))
    if jumps:
        canvas.setStrokeColor(BORDER)
        canvas.line(43, rule, 569, rule)
        group_label(45, label_y, "Supporting material")
        for i, (key, label) in enumerate(jumps):
            x = 55 + i*274
            canvas.setFillColor(TEAL)
            canvas.setFont(bold, 10.8)
            canvas.drawString(x, jump_y, label)
            _page_reference(canvas, key, x+213, jump_y)
            canvas.linkRect(label, "workflow-" + key, (x-4, jump_y-9, x+224, jump_y+16), relative=0, thickness=0)
    canvas.restoreState()
