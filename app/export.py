"""Tailored resumes: the light text format, Word and PDF export, and a check for numbers the original never had.

Format (what the AI writes and the user edits):
    # Full Name
    contact line(s)
    ## Section
    ### Job title, Employer | 2022 – present
    - bullet
    plain lines are paragraphs
"""
import io
import os
import re
import unicodedata

FONTS = os.path.join(os.path.dirname(__file__), 'static', 'fonts', 'ttf')


def parse(text):
    """Text -> [(kind, value, extra)] with kinds name, contact, h2, h3, bullet, p."""
    out, seen_h2 = [], False
    for raw in (text or '').replace('\r\n', '\n').split('\n'):
        line = raw.strip().replace('**', '')
        if not line:
            if out and out[-1][0] == 'p':   # blank line after a paragraph: keep the gap (letters)
                out.append(('space', '', ''))
            continue
        if line.startswith('### '):
            title, _, dates = line[4:].rpartition(' | ') if ' | ' in line else (line[4:], '', '')
            out.append(('h3', title.strip(), dates.strip()))
        elif line.startswith('## ') or (line.startswith('# ') and any(k == 'name' for k, *_ in out)):
            seen_h2 = True
            out.append(('h2', line.lstrip('#').strip(), ''))
        elif line.startswith('# '):
            out.append(('name', line[2:].strip(), ''))
        elif re.match(r'^[-•*]\s+', line):
            out.append(('bullet', re.sub(r'^[-•*]\s+', '', line), ''))
        elif not seen_h2 and out and out[-1][0] in ('name', 'contact'):
            out.append(('contact', line, ''))
        else:
            out.append(('p', line, ''))
    return out


def unknown_numbers(tailored, original):
    """Numbers in the tailored resume that the original resume does not contain (worth a second look)."""
    find = lambda t: set(re.findall(r'\d+(?:[.,]\d+)?', t or ''))
    return sorted(find(tailored) - find(original), key=lambda n: (len(n), n))


def filename(name, job, ext, kind='resume'):
    base = f"{name or kind} {kind.replace('-', ' ')} {job['company'] or job['title']}"
    base = unicodedata.normalize('NFKD', base).encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Za-z0-9]+', '-', base).strip('-')[:80] + '.' + ext


def to_docx(text) -> bytes:
    from docx import Document
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(18)
    sec.top_margin = sec.bottom_margin = Mm(16)
    width = sec.page_width - sec.left_margin - sec.right_margin
    normal = doc.styles['Normal']
    normal.font.name, normal.font.size = 'Calibri', Pt(10.5)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), 'Calibri')
    normal.paragraph_format.space_after = Pt(3)
    grey, ink = RGBColor(0x55, 0x55, 0x5F), RGBColor(0x0F, 0x0F, 0x12)

    def para(space_before=0, space_after=3, style=None):
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(space_before), Pt(space_after)
        return p

    for kind, value, extra in parse(text):
        if kind == 'name':
            r = para(0, 2).add_run(value)
            r.bold, r.font.size, r.font.color.rgb = True, Pt(20), ink
        elif kind == 'contact':
            r = para(0, 2).add_run(value)
            r.font.size, r.font.color.rgb = Pt(9.5), grey
        elif kind == 'h2':
            p = para(12, 4)
            r = p.add_run(value)
            r.bold, r.font.size, r.font.color.rgb = True, Pt(11.5), ink
            border = OxmlElement('w:pBdr')
            bottom = OxmlElement('w:bottom')
            for k, v in (('w:val', 'single'), ('w:sz', '4'), ('w:space', '2'), ('w:color', 'C8C8CF')):
                bottom.set(qn(k), v)
            border.append(bottom)
            p._p.get_or_add_pPr().append(border)
        elif kind == 'h3':
            p = para(7, 2)
            p.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT)
            r = p.add_run(value)
            r.bold = True
            if extra:
                d = p.add_run('\t' + extra)
                d.font.size, d.font.color.rgb = Pt(9.5), grey
        elif kind == 'bullet':
            para(0, 1.5, 'List Bullet').add_run(value)
        elif kind == 'space':
            doc.paragraphs[-1].paragraph_format.space_after = Pt(9)
        else:
            para(0, 4).add_run(value)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def to_pdf(text, letter=False) -> bytes:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    pdf = FPDF(format='A4', unit='mm')
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.set_title('Resume')
    for style, f in (('', 'Geist-Regular.ttf'), ('B', 'Geist-SemiBold.ttf'), ('I', 'Geist-Italic.ttf')):
        pdf.add_font('Geist', style, os.path.join(FONTS, f))
    pdf.add_page()
    W, L = pdf.epw, pdf.l_margin
    nxt = dict(new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    ink, body, grey = (15, 15, 18), (45, 45, 52), (100, 100, 110)
    lh = 5.1
    for kind, value, extra in parse(text):
        if kind == 'name':
            pdf.set_font('Geist', 'B', 20)
            pdf.set_text_color(*ink)
            pdf.multi_cell(W, 9, value, **nxt)
            pdf.ln(0.5)
        elif kind == 'contact':
            pdf.set_font('Geist', '', 9)
            pdf.set_text_color(*grey)
            pdf.multi_cell(W, 4.6, value, **nxt)
        elif kind == 'h2':
            pdf.ln(4.5)
            pdf.set_font('Geist', 'B', 10.5)
            pdf.set_text_color(*ink)
            pdf.multi_cell(W, 5.6, value, **nxt)
            y = pdf.get_y() + 0.6
            pdf.set_draw_color(205, 205, 212)
            pdf.set_line_width(0.25)
            pdf.line(L, y, L + W, y)
            pdf.ln(2.6)
        elif kind == 'h3':
            pdf.ln(1.6)
            pdf.set_font('Geist', '', 9)
            dw = pdf.get_string_width(extra) + 1 if extra else 0
            y0 = pdf.get_y()
            pdf.set_font('Geist', 'B', 10)
            pdf.set_text_color(*ink)
            pdf.multi_cell(W - dw - 4 if dw else W, lh, value, **nxt)
            y1 = pdf.get_y()
            if extra:
                pdf.set_xy(L + W - dw, y0)
                pdf.set_font('Geist', '', 9)
                pdf.set_text_color(*grey)
                pdf.cell(dw, lh, extra, align='R')
                pdf.set_y(max(y1, y0 + lh))
            pdf.ln(0.4)
        elif kind == 'bullet':
            pdf.set_font('Geist', '', 9.8)
            pdf.set_text_color(*body)
            pdf.set_x(L + 1)
            pdf.cell(4, lh, '•')
            pdf.multi_cell(W - 5, lh, value, **nxt)
            pdf.ln(0.3)
        elif kind == 'space':
            pdf.ln(2.6)
        else:
            pdf.set_font('Geist', '', 9.8 if not letter else 10.5)
            pdf.set_text_color(*body)
            pdf.multi_cell(W, lh if not letter else 5.8, value, **nxt)
            pdf.ln(1)
    return bytes(pdf.output())


def letter_text(name, letter):
    """A cover letter in the same format: the name as a heading, then the letter."""
    return (f'# {name}\n\n' if name else '') + (letter or '')
