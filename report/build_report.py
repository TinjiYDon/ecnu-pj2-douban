# -*- coding: utf-8 -*-
"""Build the final PDF experiment report with ReportLab."""
from __future__ import annotations

import shutil
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
)
from reportlab.platypus.tableofcontents import TableOfContents

import sections_a
import sections_b
import sections_c
from theme import (
    AMBER,
    CONTENT_W,
    FAINT,
    INK,
    LINE,
    MARGIN_BOTTOM,
    MARGIN_TOP,
    MARGIN_X,
    MUTED,
    NAVY,
    NAVY_SOFT,
    PAGE_H,
    PAGE_W,
    PANEL,
    STYLES,
    TEAL,
    TEAL_DARK,
    WHITE,
    rt,
)

HERE = Path(__file__).resolve().parent
PARENT = HERE.parents[1]
REPO_URL = "https://github.com/TinjiYDon/ecnu-pj2-douban"
FINAL_NAME = "2026_autumn_ECNU_PJ2_10245501470_唐竟涵.pdf"


def draw_cover(c, doc):
    """Draw the entire cover directly on the canvas (first text = repository URL)."""
    c.saveState()
    c.setFillColor(WHITE)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    band_bottom = PAGE_H - 340
    c.setFillColor(NAVY)
    c.rect(0, band_bottom, PAGE_W, 340, fill=1, stroke=0)
    # restrained geometry on the right
    c.setStrokeColor(colors.HexColor("#2A506D"))
    c.setLineWidth(1.1)
    c.circle(PAGE_W - 18, PAGE_H - 82, 122, fill=0, stroke=1)
    c.circle(PAGE_W - 18, PAGE_H - 82, 84, fill=0, stroke=1)
    c.circle(PAGE_W - 18, PAGE_H - 82, 46, fill=0, stroke=1)
    # accent rule at band bottom
    c.setFillColor(AMBER)
    c.rect(0, band_bottom - 3.2, PAGE_W, 3.2, fill=1, stroke=0)

    # ---- first text object on the page: the repository URL ----
    c.setFont("Mono", 11.4)
    c.setFillColor(colors.HexColor("#D7ECF5"))
    url_x, url_y = MARGIN_X, PAGE_H - 45
    c.drawString(url_x, url_y, REPO_URL)
    url_w = pdfmetrics.stringWidth(REPO_URL, "Mono", 11.4)
    c.linkURL(REPO_URL, (url_x, url_y - 3, url_x + url_w, url_y + 12), relative=0, thickness=0)
    c.setFont("Sans", 8.2)
    c.setFillColor(colors.HexColor("#74C6D6"))
    c.drawString(url_x, url_y - 16, "GitHub 仓库")

    c.setFillColor(TEAL_DARK)
    # course line
    c.setFillColor(colors.HexColor("#9CC9DD"))
    c.setFont("Sans", 11.0)
    c.drawString(MARGIN_X, PAGE_H - 117, "当代数据管理系统  ·  第二次大作业")

    # title and subtitle
    c.setFillColor(WHITE)
    c.setFont("SansBold", 53)
    c.drawString(MARGIN_X - 3, PAGE_H - 203, "新豆瓣")
    c.setFillColor(colors.HexColor("#DCEAF3"))
    c.setFont("Sans", 19.2)
    c.drawString(MARGIN_X, PAGE_H - 246, "基于 PostgreSQL 的影音评分与兴趣社区")

    # pill
    pill_x, pill_y, pill_w, pill_h = MARGIN_X, PAGE_H - 305, 94, 25
    c.setFillColor(AMBER)
    c.roundRect(pill_x, pill_y, pill_w, pill_h, 12.5, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("SansBold", 11)
    c.drawCentredString(pill_x + pill_w / 2, pill_y + 8, "实 验 报 告")
    c.setFillColor(colors.HexColor("#9DBBD0"))
    c.setFont("Sans", 9.0)
    c.drawString(pill_x + pill_w + 15, pill_y + 8.5, "PostgreSQL 16.14  ·  FastAPI  ·  Python 3.12")

    # ---- lead statement ----
    c.setFillColor(NAVY)
    c.setFont("Sans", 15.2)
    c.drawString(MARGIN_X, 452, "从豆瓣公开数据出发，把评分、短评、片单与关注")
    c.drawString(MARGIN_X, 424, "装进一个可验证的关系模型。")
    c.setStrokeColor(TEAL)
    c.setLineWidth(2.2)
    c.line(MARGIN_X, 472, MARGIN_X + 44, 472)

    # ---- four number cards ----
    cards = [
        ("127", "部公开作品", TEAL),
        ("13", "张数据表", NAVY),
        ("28", "个 API 接口", TEAL),
        ("46", "项自动测试", NAVY),
    ]
    gap = 9.0
    card_w = (CONTENT_W - gap * 3) / 4
    card_y, card_h = 304, 74
    for i, (value, label, accent) in enumerate(cards):
        x = MARGIN_X + i * (card_w + gap)
        c.setFillColor(PANEL)
        c.roundRect(x, card_y, card_w, card_h, 7, fill=1, stroke=0)
        c.setFillColor(accent)
        c.roundRect(x, card_y + card_h - 3.5, card_w, 3.5, 1.5, fill=1, stroke=0)
        c.setFont("SansBold", 23.5)
        c.drawString(x + 12, card_y + 32, value)
        c.setFont("Sans", 8.8)
        c.setFillColor(MUTED)
        c.drawString(x + 12, card_y + 16, label)

    # ---- metadata ----
    def meta(x, y, label, value):
        c.setFont("Sans", 8.2)
        c.setFillColor(MUTED)
        c.drawString(x, y, label)
        c.setFont("Sans", 10.2)
        c.setFillColor(NAVY_SOFT)
        c.drawString(x + 43, y, value)

    meta(MARGIN_X, 248, "学　生", "唐竟涵")
    meta(MARGIN_X, 220, "学　号", "10245501470")
    meta(310, 248, "学　院", "华东师范大学 数据科学与工程学院")
    meta(310, 220, "课　程", "当代数据管理系统")

    # ---- footer ----
    c.setStrokeColor(LINE)
    c.setLineWidth(0.55)
    c.line(MARGIN_X, 112, PAGE_W - MARGIN_X, 112)
    c.setFillColor(FAINT)
    c.setFont("Sans", 8.1)
    c.drawString(MARGIN_X, 88, "2026_autumn_ECNU_PJ2_10245501470_唐竟涵")
    c.drawRightString(PAGE_W - MARGIN_X, 88, "2026 年 12 月")
    c.restoreState()


def draw_body(c, doc):
    c.saveState()
    # header
    c.setFont("Sans", 7.7)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, PAGE_H - 40, "新豆瓣 · 第二次大作业实验报告")
    c.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 40, "唐竟涵 · 10245501470")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(MARGIN_X, PAGE_H - 49, PAGE_W - MARGIN_X, PAGE_H - 49)
    # small accent mark
    c.setFillColor(TEAL)
    c.rect(MARGIN_X, PAGE_H - 41.5, 16, 1.8, fill=1, stroke=0)

    # footer
    c.setFont("Sans", 7.5)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, 29, "当代数据管理系统 · 2026 年秋季")
    c.drawRightString(PAGE_W - MARGIN_X, 29, f"第 {doc.page} 页")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.4)
    c.line(MARGIN_X, 43, PAGE_W - MARGIN_X, 43)
    c.restoreState()


class ReportDoc(BaseDocTemplate):
    def __init__(self, filename: str, **kw):
        super().__init__(filename, pagesize=A4, **kw)
        self._toc_seq = 0

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Paragraph):
            return
        style = flowable.style.name
        if style not in ("H1", "H2"):
            return
        level = 0 if style == "H1" else 1
        text = flowable.getPlainText()
        self.notify("TOCEntry", (level, text, self.page))
        self._toc_seq += 1
        key = f"sec-{self._toc_seq}"
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=False)


def build(out_pdf: Path) -> Path:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc = ReportDoc(
        str(out_pdf),
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title="新豆瓣——基于 PostgreSQL 的影音评分与兴趣社区：第二次大作业实验报告",
        author="唐竟涵（10245501470）",
        subject="当代数据管理系统 第二次大作业 实验报告",
        keywords="PostgreSQL, FastAPI, 新豆瓣, 数据库设计, 实验报告",
        creator="ReportLab / douban_project/report/build_report.py",
    )
    cover_frame = Frame(0, 0, PAGE_W, PAGE_H, leftPadding=0, rightPadding=0,
                        topPadding=0, bottomPadding=0, id="cover")
    body_frame = Frame(
        MARGIN_X, MARGIN_BOTTOM, CONTENT_W,
        PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body",
    )
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=draw_cover),
        PageTemplate(id="body", frames=[body_frame], onPage=draw_body),
    ])

    toc = TableOfContents()
    toc.levelStyles = [STYLES["TOC0"], STYLES["TOC1"]]
    toc.dotsMinLevel = 0
    toc.formatter = lambda page: str(page)

    story: list = [
        NextPageTemplate("body"),
        PageBreak(),
        Spacer(1, 8),
        Paragraph("目　录", STYLES["TOCHeading"]),
        Spacer(1, 2),
        Paragraph(
            rt("章节编号对应正文；右侧数字为 PDF 的物理页码。图表、表格与代码片段均可在阅读器中搜索。"),
            STYLES["TOCLead"],
        ),
        toc,
        PageBreak(),
    ]

    parts = [
        sections_a.chapter_1(),
        sections_a.chapter_2(),
        sections_a.chapter_3(),
        sections_b.chapter_4(),
        sections_b.chapter_5(),
        sections_c.chapter_6(),
        sections_c.chapter_7(),
        sections_c.chapter_8(),
        sections_c.chapter_9(),
        sections_c.appendix(),
    ]
    for i, part in enumerate(parts):
        story.extend(part)
        if i < len(parts) - 1:
            story.append(PageBreak())
    doc.multiBuild(story)
    return out_pdf


if __name__ == "__main__":
    out = HERE / FINAL_NAME
    build(out)
    print("built:", out, out.stat().st_size, "bytes")
    # deliverable sits beside the project folder
    deliver = PARENT / FINAL_NAME
    shutil.copy2(out, deliver)
    print("copied:", deliver, deliver.stat().st_size, "bytes")
