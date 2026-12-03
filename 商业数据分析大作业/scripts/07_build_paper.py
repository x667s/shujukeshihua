# -*- coding: utf-8 -*-
"""07_build_paper.py — 严格按课程模板排版。

- 保留模板第一页（校徽、封面字段、评分表、学院名称）原样；
- 正文字体：小五/五号宋体（10.5 pt）、1.5 倍行距、首行缩进 2 字符；
- 一级标题：三号黑体居中；二级标题：小四黑体左对齐；
- 全文正文不使用彩色字体；表格仅用浅灰底纹，不改变字色；
- 图题在下、表题在上；每两张模板图后配一段文字过渡。
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from paper_content import blocks

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)
TEMPLATE = DOCS / "template" / "5、《商业数据分析》 - 期末大作业模板.docx"

BLACK = RGBColor(0, 0, 0)
GRAY_FILL = "F2F2F2"
BORDER = "BFBFBF"


def set_run_font(run, size=10.5, bold=False, east="宋体", ascii_font="Times New Roman", color=BLACK):
    run.font.name = ascii_font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), east)


def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_cell_margins(cell, top=20, bottom=20, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for tag, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tcMar.append(el)
    tcPr.append(tcMar)


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), BORDER)
        borders.append(el)
    tblPr.append(borders)


def set_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def set_col_widths(table, widths_cm, max_width=14.4):
    total = sum(widths_cm)
    if total > max_width:
        widths_cm = [w * max_width / total for w in widths_cm]
    table.autofit = False
    tblPr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    for idx, w in enumerate(widths_cm):
        table.columns[idx].width = Cm(w)
        for row in table.rows:
            row.cells[idx].width = Cm(w)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    return widths_cm


def add_bottom_border(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "000000")
    pBdr.append(bottom)
    pPr.append(pBdr)


def add_page_field(paragraph):
    run = paragraph.add_run()
    for tag, attrs, text in [
        ("w:fldChar", {"w:fldCharType": "begin"}, None),
        ("w:instrText", {"xml:space": "preserve"}, " PAGE "),
        ("w:fldChar", {"w:fldCharType": "separate"}, None),
        ("w:t", {}, "1"),
        ("w:fldChar", {"w:fldCharType": "end"}, None),
    ]:
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        if text is not None:
            el.text = text
        run._r.append(el)


def add_rich_text(paragraph, text, size=10.5, bold=False):
    parts = re.split(r"(\*\*.*?\*\*|`.*?`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = paragraph.add_run(part[2:-2])
            set_run_font(r, size=size, bold=True)
        elif part.startswith("`") and part.endswith("`"):
            r = paragraph.add_run(part[1:-1])
            set_run_font(r, size=size, bold=False, ascii_font="Consolas")
        else:
            r = paragraph.add_run(part)
            set_run_font(r, size=size, bold=bold)


class Paper:
    def __init__(self, title: str):
        self.doc = Document(str(TEMPLATE))
        self.title = title
        self.h1_count = 0
        self._keep_cover()
        self._fill_cover()
        self._setup_body_section()
        self._setup_styles()

    # ---------- 保留模板第一页 ----------
    def _keep_cover(self):
        body = self.doc.element.body
        children = list(body.iterchildren())
        first_break = None
        for i, ch in enumerate(children):
            if ch.tag == qn("w:p") and ch.find(qn("w:pPr")) is not None:
                if ch.find(qn("w:pPr")).find(qn("w:sectPr")) is not None:
                    first_break = i
                    break
        if first_break is None:
            raise RuntimeError("模板中未找到第一页分节符")
        for ch in children[first_break + 1:]:
            if ch.tag != qn("w:sectPr"):
                body.remove(ch)

    def _fill_cover(self):
        # 模板封面第 3—8 段：题目、学院、专业班级、学号、姓名、完成日期
        values = {
            3: self.title,
            4: "数据科学学院",
            5: "商业数据分析",
            8: "2026 年 10 月",
        }
        for idx, value in values.items():
            if idx >= len(self.doc.paragraphs):
                continue
            p = self.doc.paragraphs[idx]
            underlined = [r for r in p.runs if r.underline]
            if not underlined:
                continue
            target = underlined[0]
            target.text = value
            for r in underlined[1:]:
                r.text = ""
            # 中文用楷体，英文/数字用 Times New Roman
            rPr = target._element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.append(rFonts)
            rFonts.set(qn("w:ascii"), "Times New Roman")
            rFonts.set(qn("w:hAnsi"), "Times New Roman")
            rFonts.set(qn("w:eastAsia"), "楷体_GB2312")
            target.font.size = Pt(14)

    # ---------- 正文节 ----------
    def _setup_body_section(self):
        sec = self.doc.sections[1]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.left_margin = Cm(3.17)
        sec.right_margin = Cm(3.17)
        sec.top_margin = Cm(2.54)
        sec.bottom_margin = Cm(2.54)
        sec.header_distance = Cm(1.5)
        sec.footer_distance = Cm(1.5)
        sec.different_first_page_header_footer = True

        sectPr = sec._sectPr
        pgNumType = OxmlElement("w:pgNumType")
        pgNumType.set(qn("w:start"), "1")
        sectPr.append(pgNumType)

        header = sec.header
        header.is_linked_to_previous = False
        p = header.paragraphs[0]
        p.clear()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("商业数据分析")
        set_run_font(r, size=9, east="宋体")
        add_bottom_border(p)

        footer = sec.footer
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0]
        p.clear()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_page_field(p)

        # 首页（标题页）不显示页眉页脚，并去掉模板遗留的页眉横线
        sec.first_page_header.is_linked_to_previous = False
        sec.first_page_footer.is_linked_to_previous = False
        for part in (sec.first_page_header, sec.first_page_footer):
            for pp in part.paragraphs:
                pp.style = self.doc.styles["Normal"]
                pp.clear()

    def _setup_styles(self):
        normal = self.doc.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(10.5)
        normal.font.color.rgb = BLACK
        normal.paragraph_format.line_spacing = 1.5
        normal.paragraph_format.space_before = Pt(0)
        normal.paragraph_format.space_after = Pt(0)
        normal.paragraph_format.first_line_indent = Cm(0.74)
        normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

        for name, size, before, after, align in [
            ("Heading 1", 12, 12, 6, WD_ALIGN_PARAGRAPH.CENTER),
            ("Heading 2", 12, 6, 3, WD_ALIGN_PARAGRAPH.LEFT),
            ("Heading 3", 10.5, 3, 0, WD_ALIGN_PARAGRAPH.LEFT),
        ]:
            st = self.doc.styles[name]
            st.font.name = "Times New Roman"
            st.font.size = Pt(size)
            st.font.bold = False
            st.font.color.rgb = BLACK
            st.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
            # 模板的标题样式带多级列表编号；正文采用手动编号，避免出现“1 1 引言”
            pPr = st.element.find(qn("w:pPr"))
            if pPr is not None:
                numPr = pPr.find(qn("w:numPr"))
                if numPr is not None:
                    pPr.remove(numPr)
            st.paragraph_format.space_before = Pt(before)
            st.paragraph_format.space_after = Pt(after)
            st.paragraph_format.line_spacing = 1.5
            st.paragraph_format.keep_with_next = True
            st.paragraph_format.first_line_indent = Cm(0)
            st.paragraph_format.alignment = align

    # ---------- 标题页 ----------
    def title_page(self, abstract: str, keywords: str):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(12)
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(self.title)
        set_run_font(r, size=16, bold=False, east="黑体")

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("作者：________________")
        set_run_font(r, size=10.5)

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("（嘉兴大学 数据科学学院）")
        set_run_font(r, size=10.5)

        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0.85)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_before = Pt(18)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run("摘要：")
        set_run_font(r, size=14, east="黑体")
        r = p.add_run(abstract)
        set_run_font(r, size=12)

        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0.85)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_before = Pt(6)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run("关键词：")
        set_run_font(r, size=14, east="黑体")
        r = p.add_run(keywords)
        set_run_font(r, size=12)

        self.doc.add_page_break()

    # ---------- 正文 ----------
    def h1(self, text: str):
        p = self.doc.add_paragraph(style="Heading 1")
        r = p.add_run(text)
        set_run_font(r, size=12, east="黑体")

    def h2(self, text: str):
        p = self.doc.add_paragraph(style="Heading 2")
        r = p.add_run(text)
        set_run_font(r, size=12, east="黑体")

    def h3(self, text: str):
        p = self.doc.add_paragraph(style="Heading 3")
        r = p.add_run(text)
        set_run_font(r, size=10.5, east="黑体")

    def body(self, text: str):
        p = self.doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.first_line_indent = Cm(0.74)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.widow_control = True
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_rich_text(p, text, size=10.5)
        return p

    def formula(self, formula: str, number: str):
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.tab_stops.add_tab_stop(Cm(14.4), WD_TAB_ALIGNMENT.RIGHT)
        r = p.add_run(formula)
        set_run_font(r, size=10.5, ascii_font="Cambria Math")
        r = p.add_run("\t" + number)
        set_run_font(r, size=10.5)

    def table(self, caption: str, headers, rows, widths, source="", font_size=None):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(caption)
        set_run_font(r, size=10.5, bold=True)

        table = self.doc.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        set_table_borders(table)
        scaled = set_col_widths(table, widths)
        fs = font_size if font_size else (8.0 if len(headers) >= 7 else 8.5)
        hdr = table.rows[0]
        set_repeat_header(hdr)
        set_cant_split(hdr)
        for i, h in enumerate(headers):
            cell = hdr.cells[i]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell)
            set_cell_shading(cell, GRAY_FILL)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(h))
            set_run_font(r, size=fs, bold=True)

        keep = len(rows) <= 10
        for ridx, row in enumerate(rows):
            new_row = table.add_row()
            set_cant_split(new_row)
            for i, val in enumerate(row):
                cell = new_row.cells[i]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                set_cell_margins(cell)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 and len(str(val)) < 16 else WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                if keep and ridx < len(rows) - 1:
                    p.paragraph_format.keep_with_next = True
                r = p.add_run(str(val))
                set_run_font(r, size=fs)
        for row in table.rows:
            for idx, w in enumerate(scaled):
                row.cells[idx].width = Cm(w)

        if source:
            p = self.doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(4)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(source)
            set_run_font(r, size=9)

    def fig(self, filename: str, caption: str, width_cm: float, source=""):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(FIG / filename), width=Cm(min(width_cm, 14.2)))
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(caption)
        set_run_font(r, size=10.5, bold=True)
        if source:
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(source)
            set_run_font(r, size=9)

    def figgrid(self, items):
        table = self.doc.add_table(rows=0, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        set_col_widths(table, [7.1, 7.1])
        for i in range(0, len(items), 2):
            row = table.add_row()
            set_cant_split(row)
            for j in range(2):
                cell = row.cells[j]
                cell.width = Cm(7.1)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                if i + j >= len(items):
                    continue
                filename, caption = items[i + j]
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(1)
                p.add_run().add_picture(str(FIG / filename), width=Cm(6.9))
                p2 = cell.add_paragraph()
                p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p2.paragraph_format.first_line_indent = Cm(0)
                p2.paragraph_format.space_after = Pt(3)
                r = p2.add_run(caption)
                set_run_font(r, size=9)
        tblPr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "nil")
            borders.append(el)
        tblPr.append(borders)

    def code(self, caption: str, code: str):
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(caption)
        set_run_font(r, size=9, bold=True)

        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        set_col_widths(table, [14.2])
        cell = table.cell(0, 0)
        set_cell_shading(cell, "F7F7F7")
        set_cell_margins(cell, 60, 60, 100, 100)
        tblPr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), BORDER)
            borders.append(el)
        tblPr.append(borders)
        first = True
        for line in code.splitlines():
            p = cell.paragraphs[0] if first else cell.add_paragraph()
            first = False
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(line if line else " ")
            set_run_font(r, size=8, ascii_font="Consolas")

    def ref(self, text: str):
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.first_line_indent = Cm(-0.74)
        p.paragraph_format.line_spacing = 1.25
        p.paragraph_format.space_after = Pt(2)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(text)
        set_run_font(r, size=9)

    def quote(self, text: str):
        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        set_col_widths(table, [14.2])
        cell = table.cell(0, 0)
        set_cell_shading(cell, "F7F7F7")
        set_cell_margins(cell, 80, 80, 120, 120)
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.3
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r = p.add_run(text)
        set_run_font(r, size=9)
        tblPr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), BORDER)
            borders.append(el)
        tblPr.append(borders)

    def build(self, block_list):
        for idx, b in enumerate(block_list):
            kind = b[0]
            if kind == "h1":
                self.h1(b[1])
            elif kind == "h2":
                self.h2(b[1])
            elif kind == "h3":
                self.h3(b[1])
            elif kind == "p":
                self.body(b[1])
            elif kind == "formula":
                self.formula(b[1], b[2])
            elif kind == "fig":
                self.fig(b[1], b[2], b[3], b[4] if len(b) > 4 else "")
            elif kind == "figgrid":
                self.figgrid(b[1])
            elif kind == "table":
                self.table(b[1], b[2], b[3], b[4], b[5] if len(b) > 5 else "", b[6] if len(b) > 6 else None)
            elif kind == "code":
                self.code(b[1], b[2])
            elif kind == "ref":
                self.ref(b[1])
            elif kind == "quote":
                self.quote(b[1])
            elif kind == "pagebreak":
                self.doc.add_page_break()
            else:
                raise ValueError(kind)


def count_chinese(doc):
    texts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                texts.append(c.text)
    all_text = "\n".join(texts)
    return len(re.findall(r"[\u4e00-\u9fff]", all_text)), len(all_text)


def main():
    clean = json.loads((TABLES / "metrics_clean.json").read_text(encoding="utf-8"))
    models = json.loads((TABLES / "metrics_models.json").read_text(encoding="utf-8"))

    title = "Olist电商高价值一次客分层、留存与GMV预测"
    abstract = (
        "本文以Olist巴西电商公开数据集为对象，遵循Kaggle官方API白名单获取与CC BY-NC-SA 4.0许可，"
        "完成九表对齐、用户键治理与金额防膨胀校验。以customer_unique_id聚合93,358名有效用户，"
        "构建RFM八分类、14个同期群留存、K-Means稳健性检验与带黑五事件变量的SARIMAX预测。"
        "结果显示：复购率仅3.00%，首购后第1个月平均留存0.47%；高价值一次客以47.36%的用户贡献75.33%的营收，"
        "Champions与Loyal合计仅1.66%的用户、3.16%的营收；延迟订单低分率52.85%，为准时订单的5.8倍。"
        "ARIMA(1,1,0)滚动回测MAPE为8.70%，优于3月均值基线的9.22%，并给出2018年11月黑五情景GMV 1.346M R$"
        "（95%CI 1.024M—1.668M）。据此提出首购后30天二次转化、高价值沉默客召回、延迟治理与Q4弹性预算四条建议。"
    )
    keywords = "商业数据分析；RFM模型；同期群分析；SARIMAX；Python可视化"

    paper = Paper(title)
    paper.title_page(abstract, keywords)
    paper.build(blocks(clean, models))

    paper.doc.core_properties.title = title
    paper.doc.core_properties.author = "《商业数据分析》期末大作业"
    paper.doc.core_properties.subject = "Olist 电商高价值一次客分层、留存与GMV预测分析"
    paper.doc.core_properties.keywords = keywords

    out = DOCS / "Olist电商高价值一次客分层、留存与GMV预测.docx"
    paper.doc.save(out)
    zh, total = count_chinese(paper.doc)
    stats = {"chinese_chars": zh, "total_chars": total, "path": str(out)}
    (TABLES / "paper_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
