"""Project specification as PDF. Reads approved and open requirements; never simulator tables."""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.engine.catalog import GROUPS
from app.models import ChangeProposal, ClientMessage, GraphNode, Project, ProjectVersion, Risk, now
from app.services import graph
from app.services.views import requirement_list

_FONTS = Path(__file__).parent.parent / "fonts"
pdfmetrics.registerFont(TTFont("Body", _FONTS / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Body-Bold", _FONTS / "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body", boldItalic="Body-Bold")

INK, MUTED, RULE, MARK = (colors.HexColor(c) for c in ("#15181E", "#5B6270", "#D9DDE3", "#FFF3A3"))
STATUS = {"confirmed": "#14704A", "pending": "#2F5FD0", "unclear": "#A8500B", "missing": "#4A5568",
          "contradiction": "#B4232C", "suggested": "#7A8190", "obsolete": "#7A8190"}
_WIDTH = A4[0] - 40 * mm - 12  # the page frame pads 6pt on each side


def _style(name: str, size: float, lead: float, bold: bool = False, color=INK, **kw) -> ParagraphStyle:
    return ParagraphStyle(name, fontName="Body-Bold" if bold else "Body", fontSize=size, leading=lead, textColor=color, splitLongWords=1, **kw)


S = {
    "title": _style("title", 22, 28, True), "h1": _style("h1", 13.5, 18, True, spaceBefore=16, spaceAfter=6),
    "h2": _style("h2", 10, 14, True), "body": _style("body", 9, 13.5), "small": _style("small", 7.8, 11.5, color=MUTED),
    "right": _style("right", 7.8, 11.5, color=MUTED, alignment=TA_RIGHT),
}


def _p(text: str, style: str = "body") -> Paragraph:
    """All project text passes through here, escaped, so it cannot inject PDF markup."""
    return Paragraph(escape(text).replace("\n", "<br/>"), S[style])


def _quote(text: str) -> Table:
    t = Table([[_p(f"“{text}”")]], colWidths=[_WIDTH - 6 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), MARK), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _table(rows: list[list], widths: list[float]) -> Table:
    t = Table([[c if isinstance(c, Paragraph) else _p(c, "small" if i == 0 else "body") for c in row] for i, row in enumerate(rows)],
              colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                           ("LEFTPADDING", (0, 0), (0, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def _status(text: str) -> Paragraph:
    return Paragraph(f'<font color="{STATUS.get(text, "#15181E")}">{escape(text.capitalize())}</font>', S["body"])


def build_pdf(db: Session, project: Project, open_items: bool, risks: bool, changes: bool) -> bytes:
    reqs = requirement_list(db, project.id)
    approved = [r for r in reqs if r.approval_status == "approved"]
    waiting = [r for r in reqs if r.approval_status == "pending"]
    message = db.scalar(select(ClientMessage).where(ClientMessage.project_id == project.id, ClientMessage.kind == "original"))
    version = db.scalar(select(func.max(ProjectVersion.number)).where(ProjectVersion.project_id == project.id))
    today = now().strftime("%d %B %Y").lstrip("0")

    out: list = [_p(project.name, "title"), _p("Project specification", "small"), Spacer(1, 6)]
    if project.is_sample:
        out += [_p("SAMPLE PROJECT. The client and their answers are examples, not a real engagement.", "h2"), Spacer(1, 4)]
    out += [_p(f"Client: {project.client_name or 'Not named'}"), _p(f"Version {version}, exported {today}"),
            _p(f"{len(approved)} approved requirements, {len(waiting)} still open"), Spacer(1, 8), HRFlowable(width="100%", color=RULE)]

    out += [_p("Original client message", "h1"), _quote(message.body) if message and len(message.body) < 1500 else _p(message.body if message else "")]

    out.append(_p("Approved requirements", "h1"))
    if not approved:
        out.append(_p("No requirement has been approved yet, so there is no agreed scope to build from."))
    for r in approved:
        block = [_p(f"{r.ref}  {r.title}", "h2"), _p(r.description)]
        for q in r.sources:
            label = "Client message" if q.kind == "message" else "Client answer" + (" (sample data)" if q.is_sample else "")
            label += ", replaced by a later decision" if q.superseded else ""
            block += [Spacer(1, 2), _p(label, "small"), _p(f"“{q.quote}”", "small") if q.superseded else _quote(q.quote)]
        if r.risk:
            block += [Spacer(1, 2), _p(f"Note: {r.risk}", "small")]
        # A very long quotation must be able to break across pages.
        out += ([KeepTogether(block)] if sum(len(q.quote) for q in r.sources) < 1200 else block) + [Spacer(1, 9)]

    if open_items and waiting:
        out += [_p("Open items: not agreed", "h1"), _p("These are not part of the agreed scope. Each needs a decision from the client.", "small"), Spacer(1, 4)]
        out.append(_table([["Ref", "Item", "Status", "Question for the client"],
                           *[[r.ref, r.title, _status("pending" if r.category == "confirmed" else r.category), r.question] for r in waiting]],
                          [18 * mm, 44 * mm, 26 * mm, _WIDTH - 88 * mm]))

    nodes, deps = graph.load(db, project.id)
    if nodes:
        label = {n.id: n.label for n in nodes}
        needs: dict = {}
        for d in deps:
            needs.setdefault(d.source_id, []).append(label[d.target_id])

        def rank(n: GraphNode):
            return (GROUPS.index(n.group) if n.group in GROUPS else 99, n.y)

        out += [_p("Components and dependencies", "h1"), _p("Suggested components are ideas to discuss, not agreed work.", "small"), Spacer(1, 4)]
        out.append(_table([["Area", "Component", "Status", "Depends on"],
                           *[[n.group, n.label + (" (needs review)" if n.needs_review else ""), _status(n.status), ", ".join(needs.get(n.id, [])) or "Nothing"]
                             for n in sorted(nodes, key=rank)]],
                          [26 * mm, 48 * mm, 28 * mm, _WIDTH - 102 * mm]))

    if risks:
        rows = db.scalars(select(Risk).where(Risk.project_id == project.id, Risk.status.in_(("open", "tracking")), Risk.cleared.is_(False))).all()
        rows = sorted(rows, key=lambda r: ["critical", "high", "medium", "low"].index(r.severity))
        if rows:
            out += [_p("Unresolved risks", "h1"), _table(
                [["Severity", "Risk", "Why it matters"], *[[r.severity.capitalize(), r.title, r.why] for r in rows]],
                [22 * mm, 58 * mm, _WIDTH - 80 * mm])]

    if changes:
        rows = db.scalars(select(ChangeProposal).where(ChangeProposal.project_id == project.id, ChangeProposal.status == "applied").order_by(ChangeProposal.decided_at)).all()
        if rows:
            out += [_p("Approved changes", "h1"), _table(
                [["Date", "Before", "After"], *[[c.decided_at.strftime("%d %b %Y"), c.old_text, c.new_text] for c in rows]],
                [26 * mm, (_WIDTH - 26 * mm) / 2, (_WIDTH - 26 * mm) / 2])]

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Body", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(20 * mm, 11 * mm, "Prepared with BriefReady" + ("  ·  Sample data" if project.is_sample else ""))
        canvas.drawRightString(A4[0] - 20 * mm, 11 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buffer = BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
                      title=f"{project.name}: project specification", author="BriefReady").build(out, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
