# -*- coding: utf-8 -*-
"""Visual language and reusable ReportLab components for the experiment report."""
from __future__ import annotations

import html
import re
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    XPreformatted,
)

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
EVIDENCE = HERE / "evidence"

PAGE_W, PAGE_H = A4
MARGIN_X = 54
MARGIN_TOP = 68
MARGIN_BOTTOM = 52
CONTENT_W = PAGE_W - 2 * MARGIN_X

# Palette: restrained navy / teal with a warm amber accent.
NAVY = colors.HexColor("#132B45")
NAVY_SOFT = colors.HexColor("#24425F")
TEAL = colors.HexColor("#0E7490")
TEAL_DARK = colors.HexColor("#155E75")
TEAL_BRIGHT = colors.HexColor("#22A6B3")
AMBER = colors.HexColor("#D97706")
AMBER_DARK = colors.HexColor("#92400E")
GREEN = colors.HexColor("#15803D")
INK = colors.HexColor("#1F2937")
MUTED = colors.HexColor("#5B6B7C")
FAINT = colors.HexColor("#8A99A8")
LINE = colors.HexColor("#D7E0E9")
PANEL = colors.HexColor("#F3F7FA")
PANEL_TEAL = colors.HexColor("#EEF8FA")
PANEL_AMBER = colors.HexColor("#FFF8EA")
PANEL_GREEN = colors.HexColor("#F0FAF4")
WHITE = colors.white

FONT_DIR = Path(r"C:\Windows\Fonts")
_FONTS = {
    "Body": ("simsun.ttc", 0),
    "Sans": ("msyh.ttc", 0),
    "SansBold": ("msyhbd.ttc", 0),
    "SansLight": ("msyhl.ttc", 0),
    "Mono": ("consola.ttf", 0),
    "MonoBold": ("consolab.ttf", 0),
}


def register_fonts() -> None:
    for name, (filename, idx) in _FONTS.items():
        try:
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / filename), subfontIndex=idx))
        except Exception:
            # Idempotent when the module is reloaded in the same interpreter.
            pass
    registerFontFamily("Body", normal="Body", bold="SansBold", italic="Body", boldItalic="SansBold")
    registerFontFamily("Sans", normal="Sans", bold="SansBold", italic="Sans", boldItalic="SansBold")
    registerFontFamily("SansBold", normal="SansBold", bold="SansBold", italic="SansBold", boldItalic="SansBold")
    registerFontFamily("Mono", normal="Mono", bold="MonoBold", italic="Mono", boldItalic="MonoBold")


register_fonts()

STYLES: dict[str, ParagraphStyle] = {}


def _style(name: str, **kw) -> ParagraphStyle:
    st = ParagraphStyle(name, **kw)
    STYLES[name] = st
    return st


_style(
    "Body", fontName="Body", fontSize=10.5, leading=17.6, textColor=INK,
    wordWrap="CJK", firstLineIndent=21, spaceAfter=5.2, alignment=TA_JUSTIFY,
)
_style(
    "BodyNoIndent", parent=STYLES["Body"], firstLineIndent=0,
)
_style(
    "Lead", fontName="Sans", fontSize=10.9, leading=19.0, textColor=NAVY_SOFT,
    wordWrap="CJK", firstLineIndent=0, spaceAfter=9, alignment=TA_JUSTIFY,
)
_style(
    "Bullet", parent=STYLES["Body"], firstLineIndent=0, leftIndent=16,
    bulletIndent=2, bulletFontName="Sans", bulletFontSize=9, spaceAfter=3.4,
    alignment=TA_LEFT,
)
_style(
    "H1", fontName="SansBold", fontSize=22.5, leading=30, textColor=NAVY,
    wordWrap="CJK", spaceBefore=4, spaceAfter=1, keepWithNext=1,
)
_style(
    "H2", fontName="SansBold", fontSize=14.2, leading=21, textColor=NAVY,
    wordWrap="CJK", spaceBefore=13, spaceAfter=4.5, keepWithNext=1,
)
_style(
    "H3", fontName="SansBold", fontSize=11.2, leading=17, textColor=TEAL_DARK,
    wordWrap="CJK", spaceBefore=9, spaceAfter=2.5, keepWithNext=1,
)
_style(
    "Caption", fontName="Sans", fontSize=8.4, leading=12.2, textColor=MUTED,
    alignment=TA_CENTER, wordWrap="CJK", spaceBefore=3, spaceAfter=9,
)
_style(
    "TableCaption", fontName="Sans", fontSize=8.8, leading=12.5, textColor=NAVY_SOFT,
    wordWrap="CJK", spaceBefore=5, spaceAfter=4, keepWithNext=1,
)
_style(
    "Small", fontName="Sans", fontSize=8.0, leading=12.0, textColor=MUTED,
    wordWrap="CJK", spaceAfter=4,
)
_style(
    "Label", fontName="SansBold", fontSize=8.2, leading=11, textColor=TEAL,
    wordWrap="CJK", spaceAfter=1, keepWithNext=1,
)
_style(
    "Code", fontName="Mono", fontSize=8.0, leading=11.6, textColor=colors.HexColor("#18324A"),
    wordWrap="CJK", spaceAfter=0,
)
_style(
    "CodeCJK", parent=STYLES["Code"], fontName="Body", fontSize=8.25, leading=12.0,
)
_style(
    "CalloutBody", fontName="Sans", fontSize=9.25, leading=15.2, textColor=INK,
    wordWrap="CJK", firstLineIndent=0, spaceAfter=0, alignment=TA_JUSTIFY,
)
_style(
    "TOCHeading", fontName="SansBold", fontSize=23, leading=31, textColor=NAVY,
    spaceAfter=5,
)
_style(
    "TOCLead", fontName="Sans", fontSize=9.2, leading=15, textColor=MUTED,
    wordWrap="CJK", spaceAfter=11,
)
_style(
    "TOC0", fontName="SansBold", fontSize=10.1, leading=16.4, textColor=NAVY,
    leftIndent=0, firstLineIndent=0, spaceBefore=5.2, spaceAfter=0,
)
_style(
    "TOC1", fontName="Sans", fontSize=9.0, leading=14.0, textColor=colors.HexColor("#374B60"),
    leftIndent=18, firstLineIndent=0, spaceBefore=0, spaceAfter=0,
)

CJK_RE = re.compile(r"[\u3400-\u9fff]")


def rt(text: str, code_size: float = 8.9) -> str:
    """Escape text, then apply a tiny markdown subset: **bold** and `code`."""
    s = html.escape(str(text), quote=False)
    s = s.replace("\n", "<br/>")
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s, flags=re.S)
    def _code_font(match: re.Match) -> str:
        content = match.group(1)
        # Consolas has no CJK glyphs. Inline paths such as docs/AI使用日志.md
        # must use a CJK-capable font or ReportLab draws tofu boxes.
        family = "Mono" if content.isascii() else "Sans"
        return f'<font name="{family}" size="{code_size}" color="#0B4F6C">{content}</font>'

    s = re.sub(r"`(.+?)`", _code_font, s, flags=re.S)
    return s


def P(text: str, style: str = "Body") -> Paragraph:
    return Paragraph(rt(text), STYLES[style])


def body(text: str) -> Paragraph:
    return P(text, "Body")


def lead(text: str) -> Paragraph:
    return P(text, "Lead")


def small(text: str) -> Paragraph:
    return P(text, "Small")


def bullet(text: str) -> Paragraph:
    return Paragraph(rt(text), STYLES["Bullet"], bulletText="•")


def h1(num: str, title: str) -> list:
    return [
        Spacer(1, 3),
        Paragraph(f'<font color="#0E7490">{num}</font>&nbsp;&nbsp;{title}', STYLES["H1"]),
        HRFlowable(width="100%", thickness=0.9, color=LINE, spaceBefore=4, spaceAfter=11),
    ]


def h2(text: str) -> Paragraph:
    return Paragraph(rt(text), STYLES["H2"])


def h3(text: str) -> Paragraph:
    return Paragraph(rt(text), STYLES["H3"])


def spacer(h: float = 4) -> Spacer:
    return Spacer(1, h)


def rule(color=LINE, thickness: float = 0.6, before: float = 0, after: float = 0) -> HRFlowable:
    return HRFlowable(width="100%", thickness=thickness, color=color, spaceBefore=before, spaceAfter=after)


def callout(title: str, text: str, kind: str = "info") -> KeepTogether:
    palette = {
        "info": (TEAL, PANEL_TEAL),
        "warn": (AMBER, PANEL_AMBER),
        "insight": (NAVY, PANEL),
        "success": (GREEN, PANEL_GREEN),
    }
    accent, bg = palette.get(kind, palette["info"])
    title_style = ParagraphStyle(
        f"CalloutTitle_{kind}", fontName="SansBold", fontSize=9.4, leading=14,
        textColor=accent, wordWrap="CJK", spaceAfter=3,
    )
    inner = [
        Paragraph(rt(title), title_style),
        Paragraph(rt(text, code_size=8.5), STYLES["CalloutBody"]),
    ]
    t = Table([[inner]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.45, colors.HexColor("#D5E3E8")),
        ("LINEBEFORE", (0, 0), (0, -1), 2.8, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return KeepTogether([Spacer(1, 3), t, Spacer(1, 8)])


def code_block(code: str, title: str | None = None) -> KeepTogether:
    code = code.strip("\n").replace("\t", "    ")
    escaped = html.escape(code, quote=False)
    items = []
    if title:
        label_style = ParagraphStyle(
            "CodeTitle", fontName="SansBold", fontSize=8.2, leading=11,
            textColor=MUTED, spaceAfter=4,
        )
        items.append(Paragraph(rt(title), label_style))
    code_style = STYLES["CodeCJK"] if not code.isascii() else STYLES["Code"]
    items.append(XPreformatted(escaped, code_style))
    t = Table([[items]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F6F8FB")),
        ("BOX", (0, 0), (-1, -1), 0.45, colors.HexColor("#DCE4EC")),
        ("LINEBEFORE", (0, 0), (0, -1), 2.4, TEAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return KeepTogether([Spacer(1, 2), t, Spacer(1, 8)])


def table_caption(text: str) -> Paragraph:
    return Paragraph(rt(text), STYLES["TableCaption"])


def data_table(
    headers: list[str],
    rows: list[list],
    widths: list[float],
    fs: float = 8.5,
    *,
    caption: str | None = None,
    align: list[str] | None = None,
    bold_first: bool = False,
    header_bg=NAVY,
    zebra: bool = True,
    first_col_color=NAVY,
    padding: float = 4.8,
    repeat: bool = True,
) -> list:
    """Return [caption?, table, spacer]. Strings accept **bold** and `code`."""
    assert len(headers) == len(widths), (headers, widths)
    total = sum(widths)
    if total > CONTENT_W + 0.8:
        raise ValueError(f"table too wide: {total:.1f} > {CONTENT_W:.1f}")
    cell_style = ParagraphStyle(
        f"Cell_{fs}", fontName="Sans", fontSize=fs, leading=fs * 1.48,
        textColor=INK, wordWrap="CJK", firstLineIndent=0, spaceAfter=0,
    )
    cell_bold = ParagraphStyle(
        f"CellBold_{fs}", parent=cell_style, fontName="SansBold", textColor=first_col_color,
    )
    head_style = ParagraphStyle(
        f"Head_{fs}", fontName="SansBold", fontSize=fs, leading=fs * 1.35,
        textColor=WHITE, wordWrap="CJK", firstLineIndent=0, spaceAfter=0,
    )
    align_map = {"LEFT": TA_LEFT, "CENTER": TA_CENTER, "RIGHT": TA_RIGHT}
    col_align = align or ["LEFT"] * len(headers)
    data = [[Paragraph(rt(h, code_size=fs - 0.4), head_style) for h in headers]]
    for r in rows:
        out = []
        for j, v in enumerate(r):
            if isinstance(v, (Paragraph, Table, Image)):
                out.append(v)
            else:
                st = cell_bold if (j == 0 and bold_first) else cell_style
                # Clone alignment per cell without mutating shared style.
                st2 = ParagraphStyle(f"Cell_{fs}_{j}_{col_align[j]}", parent=st,
                                     alignment=align_map.get(col_align[j], TA_LEFT))
                out.append(Paragraph(rt(v, code_size=fs - 0.5), st2))
        data.append(out)
    t = Table(data, colWidths=widths, repeatRows=1 if repeat else 0, hAlign="LEFT")
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding + 0.3),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, header_bg),
        ("LINEBELOW", (0, 1), (-1, -1), 0.32, LINE),
    ]
    if zebra:
        for i in range(1, len(data)):
            if i % 2 == 0:
                cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F4F7FA")))
    t.setStyle(TableStyle(cmds))
    out = []
    if caption:
        out.append(table_caption(caption))
    out.extend([t, Spacer(1, 10)])
    return out


def figure(filename: str, caption: str, width: float = CONTENT_W, max_height: float = 610) -> KeepTogether:
    path = ASSETS / filename
    with PILImage.open(path) as im:
        iw, ih = im.size
    w = min(width, CONTENT_W)
    h = w * ih / iw
    if h > max_height:
        h = max_height
        w = h * iw / ih
    img = Image(str(path), width=w, height=h)
    img.hAlign = "CENTER"
    cap = Paragraph(rt(caption), STYLES["Caption"])
    return KeepTogether([Spacer(1, 5), img, cap])


def chapter_page_break():
    from reportlab.platypus import PageBreak
    return PageBreak()


def mm_(v: float) -> float:
    return v * mm
