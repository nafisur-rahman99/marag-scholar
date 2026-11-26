"""Minimal IEEE conference-template emulation for python-docx:
US Letter, Times New Roman 10 pt, single-column title block, two-column body
(3.5 in columns, 0.25 in gap), roman-numeral small-caps section heads,
'Abstract—' / 'Index Terms—' blocks, 8 pt captions and references."""
from __future__ import annotations

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
FONT = "Times New Roman"


class IEEEDoc:
    def __init__(self):
        self.d = Document()
        s = self.d.sections[0]
        s.page_width, s.page_height = Inches(8.5), Inches(11)
        s.top_margin, s.bottom_margin = Inches(0.75), Inches(1.0)
        s.left_margin = s.right_margin = Inches(0.625)
        st = self.d.styles["Normal"]
        st.font.name, st.font.size = FONT, Pt(10)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        pf = st.paragraph_format
        pf.space_before, pf.space_after, pf.line_spacing = Pt(0), Pt(0), 1.0
        self.sec_no = 0
        self.sub_no = 0
        self.fig_no = 0
        self.tab_no = 0

    # ---------------------------------------------------------------- helpers
    def _p(self, text="", size=10, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
           before=0, after=0, indent=True, keep_next=False):
        p = self.d.add_paragraph()
        p.alignment = align
        f = p.paragraph_format
        f.space_before, f.space_after = Pt(before), Pt(after)
        f.first_line_indent = Inches(0.14) if indent else None
        f.keep_with_next = keep_next
        if text:
            self.runs(p, text, size=size, bold=bold, italic=italic)
        return p

    def runs(self, p, text, size=10, bold=False, italic=False):
        """Inline markup: **bold**, *italic*, `mono`."""
        import re
        for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
            if not tok:
                continue
            b, i, mono = bold, italic, False
            if tok.startswith("**"):
                tok, b = tok[2:-2], True
            elif tok.startswith("*"):
                tok, i = tok[1:-1], True
            elif tok.startswith("`"):
                tok, mono = tok[1:-1], True
            r = p.add_run(tok)
            r.font.size, r.bold, r.italic = Pt(size if not mono else size - 1), b, i
            r.font.name = "Courier New" if mono else FONT
        return p

    def _two_columns(self):
        sec = self.d.add_section(WD_SECTION.CONTINUOUS)
        cols = sec._sectPr.xpath("./w:cols")
        el = cols[0] if cols else OxmlElement("w:cols")
        el.set(qn("w:num"), "2")
        el.set(qn("w:space"), str(int(0.25 * 1440)))
        if not cols:
            sec._sectPr.append(el)

    # ---------------------------------------------------------------- blocks
    def title_block(self, title, authors: list[tuple[str, list[str]]]):
        self._p(title, size=24, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, after=10)
        for name, lines in authors:
            p = self._p(name, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
            for ln in lines:
                self._p(ln, size=10, italic=ln.startswith("*"), align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        self._p("", after=6)
        self._two_columns()

    def abstract(self, text, keywords):
        p = self._p("", indent=True, after=4)
        self.runs(p, "*Abstract*—", size=9, bold=True)
        self.runs(p, text, size=9, bold=True)
        p = self._p("", indent=True, after=6)
        self.runs(p, "*Index Terms*—", size=9, bold=True)
        self.runs(p, keywords, size=9, bold=True)

    def section(self, title):
        self.sub_no = 0
        num = ROMAN[self.sec_no]
        self.sec_no += 1
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=8, after=4, keep_next=True)
        r = p.add_run(f"{num}. {title}")
        r.font.size, r.font.name, r.font.small_caps = Pt(10), FONT, True

    def subsection(self, title):
        letter = "ABCDEFGHIJ"[self.sub_no]
        self.sub_no += 1
        self._p(f"*{letter}. {title}*", align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, before=4, after=2, keep_next=True)

    def para(self, text):
        return self._p(text)

    def bullets(self, items, size=10):
        for it in items:
            p = self._p("", indent=False)
            p.paragraph_format.left_indent = Inches(0.17)
            p.paragraph_format.first_line_indent = Inches(-0.12)
            self.runs(p, "• " + it, size=size)

    def equation(self, text, number):
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=3, after=3)
        self.runs(p, f"{text}          ({number})", italic=False)

    def figure(self, path, caption, width_in=3.4):
        self.fig_no += 1
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=4, keep_next=True)
        p.add_run().add_picture(str(path), width=Inches(width_in))
        cp = self._p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=False, after=6)
        self.runs(cp, f"Fig. {self.fig_no}. ", size=8)
        self.runs(cp, caption, size=8)
        return self.fig_no

    def table(self, caption, header, rows, col_widths_in, bold_rows=(), size=8):
        self.tab_no += 1
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=6, keep_next=True)
        r = p.add_run(f"TABLE {ROMAN[self.tab_no - 1]}")
        r.font.size, r.font.name = Pt(8), FONT
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, after=3, keep_next=True)
        r = p.add_run(caption.upper())
        r.font.size, r.font.name, r.font.small_caps = Pt(8), FONT, True
        t = self.d.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.style = "Table Grid"
        t.autofit = False
        for ri, row in enumerate([header] + rows):
            for ci, val in enumerate(row):
                cell = t.cell(ri, ci)
                cell.width = Inches(col_widths_in[ci])
                cp = cell.paragraphs[0]
                cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.first_line_indent = None
                run = cp.add_run(str(val))
                run.font.size, run.font.name = Pt(size), FONT
                run.bold = ri == 0 or ri - 1 in bold_rows
                if ri == 0:
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "E7E6E6")
                    cell._tc.get_or_add_tcPr().append(shd)
        self._p("", after=4)
        return self.tab_no

    def references(self, refs):
        p = self._p("", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, before=8, after=4, keep_next=True)
        r = p.add_run("References")
        r.font.size, r.font.name, r.font.small_caps = Pt(10), FONT, True
        for i, ref in enumerate(refs, 1):
            p = self._p("", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=False)
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            self.runs(p, f"[{i}]  {ref}", size=8)

    def save(self, path):
        self.d.save(path)
