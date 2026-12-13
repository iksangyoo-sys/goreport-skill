# -*- coding: utf-8 -*-
"""goreport 문안(report_spec.md) → 공공기관 개조식 보고서 DOCX.

사용법
    python spec_to_docx.py report_spec.md -o 보고서.docx
    python spec_to_docx.py report_spec.md -o 보고서.docx --plain      # 제목 상자 색 없이(흑백)
    python spec_to_docx.py report_spec.md -o 보고서.docx --force      # 점검 오류가 있어도 만듦(검토용)
    python spec_to_docx.py report_spec.md -o 보고서.docx --font-set gov|office

양식(기본 gov): A4 세로, 여백 위 15·아래 15·좌우 20mm, 제목 상자(유형별 색) + 날짜·부서 줄,
대목차 HY헤드라인M 16pt, □ 맑은 고딕 15pt, ○·- 휴먼명조 15pt, * ※ 휴먼명조 13pt, 표 13pt,
쪽 번호 '- 1 -'. 한글(HWP)에서 이 DOCX를 열어 .hwp/.hwpx로 저장하면 된다.
글꼴이 없는 PC에서는 --font-set office(맑은 고딕·바탕)를 쓴다.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from goreport_spec import load, Item, Table, Para, CANON, KEEP_SYMBOLS  # noqa: E402
import spec_lint  # noqa: E402

try:
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, Mm, RGBColor, Cm
except ImportError:
    sys.exit('python-docx가 필요합니다: pip install python-docx')

FONT_SETS = {
    'gov': {'title': 'HY헤드라인M', 'head': 'HY헤드라인M', 'l1': '맑은 고딕', 'body': '휴먼명조',
            'note': '휴먼명조', 'meta': '맑은 고딕', 'table': '휴먼명조'},
    'office': {'title': '맑은 고딕', 'head': '맑은 고딕', 'l1': '맑은 고딕', 'body': '바탕',
               'note': '바탕', 'meta': '맑은 고딕', 'table': '맑은 고딕'},
}
SIZES = {'title': 20, 'head': 16, 1: 15, 2: 15, 3: 15, 4: 14, 8: 13, 9: 13, 'para': 15, 'meta': 12, 'table': 13}
# 왼쪽 들여쓰기(mm)와 내어쓰기: 기호 다음 글자에 둘째 줄을 맞춘다
INDENT = {1: (0, 5.8), 2: (3.5, 5.8), 3: (7.0, 4.2), 4: (10.0, 4.0), 8: (3.5, 5.0), 9: (6.0, 3.6)}
TITLE_FILL = {  # 청와대 비서실 보고서 표준서식의 유형별 제목 상자 색
    '정책': 'D9EEEA', '상황': 'DCEBF7', '회의': 'FFF5CC', '행사': 'FCE4CF', '기본': 'D9EEEA'}
TYPE_GROUP = {'기획': '정책', '검토': '정책', '조정': '정책', '참고': '정책', '계획': '정책', '갈등조정': '정책',
              '성과분석': '정책', '업무보고': '정책', '결과': '정책', '점검': '정책', '출장': '정책',
              '상황': '상황', '정보': '상황', '회의자료': '회의', '회의결과': '회의', '행사': '행사'}
ROMAN = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Ⅵ', 'Ⅶ', 'Ⅷ', 'Ⅸ', 'Ⅹ']


def set_run_font(run, name, size, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.insert(0, rfonts)
    for k in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rfonts.set(qn(k), name)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def add_rich(par, text, font, size, bold=False):
    """**굵게** 표시를 반영해 글을 넣는다."""
    parts = re.split(r'(\*\*[^*]+\*\*)', text)
    for p in parts:
        if not p:
            continue
        if p.startswith('**') and p.endswith('**'):
            r = par.add_run(p[2:-2])
            set_run_font(r, font, size, bold=True)
        else:
            r = par.add_run(p)
            set_run_font(r, font, size, bold=bold)


def para_format(par, before=0, after=0, line=1.15, align=None, left_mm=0, hanging_mm=0, keep_next=False):
    pf = par.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line
    if align is not None:
        par.alignment = align
    if left_mm or hanging_mm:
        pf.left_indent = Mm(left_mm + hanging_mm)
        pf.first_line_indent = Mm(-hanging_mm)
    pf.keep_with_next = keep_next
    # 한글 줄바꿈: 단어 단위로 끊기(Word의 '한글 단어 잘림 허용' 끄기)
    ppr = par._element.get_or_add_pPr()
    wb = OxmlElement('w:wordWrap')
    wb.set(qn('w:val'), '1')
    ppr.append(wb)
    for tag in ('w:autoSpaceDE', 'w:autoSpaceDN'):   # 숫자·영문과 한글 사이 자동 간격 끄기
        e = OxmlElement(tag)
        e.set(qn('w:val'), '0')
        ppr.append(e)


def cell_shade(cell, hex_fill):
    tcpr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_fill)
    tcpr.append(shd)


def cell_borders(cell, top=None, bottom=None, left=None, right=None):
    """각 변: (val, sz_eighth_pt, color) 또는 None(선 없음)."""
    tcpr = cell._element.get_or_add_tcPr()
    b = OxmlElement('w:tcBorders')
    for side, spec in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        e = OxmlElement(f'w:{side}')
        if spec is None:
            e.set(qn('w:val'), 'nil')
        else:
            e.set(qn('w:val'), spec[0])
            e.set(qn('w:sz'), str(spec[1]))
            e.set(qn('w:space'), '0')
            e.set(qn('w:color'), spec[2])
        b.append(e)
    tcpr.append(b)


def cell_margins(table, left_pt=3, right_pt=3, top_pt=1, bottom_pt=1):
    tblpr = table._element.tblPr
    m = OxmlElement('w:tblCellMar')
    for side, v in (('top', top_pt), ('left', left_pt), ('bottom', bottom_pt), ('right', right_pt)):
        e = OxmlElement(f'w:{side}')
        e.set(qn('w:w'), str(int(v * 20)))
        e.set(qn('w:type'), 'dxa')
        m.append(e)
    tblpr.append(m)


def add_page_number(section, font):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('- ')
    set_run_font(r, font, 11)
    r = p.add_run()
    set_run_font(r, font, 11)
    for tag, txt in (('begin', None), (None, 'PAGE'), ('end', None)):
        if tag:
            fc = OxmlElement('w:fldChar')
            fc.set(qn('w:fldCharType'), tag)
            r._element.append(fc)
        else:
            it = OxmlElement('w:instrText')
            it.set(qn('xml:space'), 'preserve')
            it.text = txt
            r._element.append(it)
    r = p.add_run(' -')
    set_run_font(r, font, 11)


def is_number(s):
    return bool(re.fullmatch(r'[\s△▲▼+\-−]?[\d,]+(\.\d+)?\s*(%|%p|배|개|명|건|원|천원|백만원|억원|조원|회|점|시간|일|개소|곳|대)?', s.strip()))


class Renderer:
    def __init__(self, spec, fonts, plain_box=False):
        self.spec = spec
        self.f = fonts
        self.plain_box = plain_box
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.top_margin, sec.bottom_margin = Mm(15), Mm(15)
        sec.left_margin, sec.right_margin = Mm(20), Mm(20)
        sec.header_distance, sec.footer_distance = Mm(10), Mm(10)
        add_page_number(sec, fonts['meta'])
        st = self.doc.styles['Normal']
        st.font.name = fonts['body']
        st.font.size = Pt(15)
        st.element.rPr.rFonts.set(qn('w:eastAsia'), fonts['body'])
        self.first_par_used = False

    def new_par(self):
        if not self.first_par_used and self.doc.paragraphs and not self.doc.paragraphs[0].text:
            self.first_par_used = True
            return self.doc.paragraphs[0]
        return self.doc.add_paragraph()

    # ── 머리: 제목 상자 + 날짜·부서 ─────────────────────────
    def head(self):
        m = self.spec.meta
        if self.spec.type == '보도자료':
            return self.press_head()
        grp = TYPE_GROUP.get(self.spec.type, '기본')
        fill = None if self.plain_box else TITLE_FILL.get(grp, TITLE_FILL['기본'])
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.cell(0, 0)
        line = ('single', 8, '000000')
        cell_borders(c, top=line, bottom=line, left=line, right=line)
        if fill:
            cell_shade(c, fill)
        p = c.paragraphs[0]
        para_format(p, before=6, after=6, line=1.0, align=WD_ALIGN_PARAGRAPH.CENTER)
        add_rich(p, self.spec.title or '(제목)', self.f['title'], SIZES['title'], bold=False)
        if m.get('subtitle'):
            p2 = c.add_paragraph()
            para_format(p2, before=0, after=4, line=1.0, align=WD_ALIGN_PARAGRAPH.CENTER)
            add_rich(p2, m['subtitle'], self.f['meta'], 13)
        # 날짜·부서 줄(오른쪽 정렬)
        bits = [x for x in (m.get('date'), m.get('dept')) if x]
        if bits:
            p = self.doc.add_paragraph()
            para_format(p, before=4, after=6, line=1.0, align=WD_ALIGN_PARAGRAPH.RIGHT)
            add_rich(p, '< ' + ', '.join(bits) + ' >', self.f['meta'], SIZES['meta'])
        else:
            self.doc.add_paragraph()
        if m.get('summary'):
            self.summary_box(m['summary'])

    def press_head(self):
        """보도자료 머리: 보도 시점·부서 줄 → 굵은 큰 제목 → 부제(- 줄) → 가로줄."""
        m = self.spec.meta
        bits = [x for x in (m.get('date'), m.get('dept'), m.get('author')) if x]
        p = self.new_par()
        para_format(p, before=0, after=4, line=1.0, align=WD_ALIGN_PARAGRAPH.LEFT)
        r = p.add_run('보도자료')
        set_run_font(r, self.f['head'], 13)
        self._box_run(r)
        if bits:
            r = p.add_run('   ' + ' | '.join(bits))
            set_run_font(r, self.f['meta'], SIZES['meta'])
        p = self.doc.add_paragraph()
        para_format(p, before=10, after=6, line=1.1, align=WD_ALIGN_PARAGRAPH.CENTER)
        add_rich(p, self.spec.title or '(제목)', self.f['title'], 22, bold=True)
        for ln in [x.strip() for x in (m.get('subtitle') or '').replace(' / ', '\n').splitlines() if x.strip()]:
            p = self.doc.add_paragraph()
            para_format(p, before=0, after=2, line=1.15, left_mm=10, hanging_mm=3.5)
            add_rich(p, ln if ln.startswith('-') else '- ' + ln, self.f['l1'], 14)
        p = self.doc.add_paragraph()
        para_format(p, before=2, after=8, line=0.8)
        ppr = p._p.get_or_add_pPr()
        bdr = OxmlElement('w:pBdr')
        b = OxmlElement('w:bottom')
        for k, v in (('w:val', 'single'), ('w:sz', '12'), ('w:space', '1'), ('w:color', '000000')):
            b.set(qn(k), v)
        bdr.append(b)
        ppr.append(bdr)

    def summary_box(self, text):
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.cell(0, 0)
        dbl = ('double', 6, '000000')
        cell_borders(c, top=dbl, bottom=dbl, left=None, right=None)
        if not self.plain_box:
            cell_shade(c, 'EAF4E4')
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        for k, ln in enumerate(lines):
            p = c.paragraphs[0] if k == 0 else c.add_paragraph()
            sym = ln[0] if ln[0] in '◇◆○□-' else '◇'
            body = ln[1:].strip() if ln[0] in '◇◆○□-' else ln
            para_format(p, before=3, after=3, line=1.15, left_mm=1, hanging_mm=5.5)
            add_rich(p, f'{sym} {body}', self.f['body'], 14)
        sp = self.doc.add_paragraph()
        para_format(sp, before=0, after=2, line=0.8)

    # ── 본문 ────────────────────────────────────────────────
    def section_heading(self, idx, sec):
        num = (self.spec.meta.get('numbering') or '숫자').strip()
        title = sec.title
        if sec.is_attachment:
            self.page_break()
            p = self.new_par()
            para_format(p, before=0, after=8, line=1.0, keep_next=True)
            m = re.match(r'^(붙임|참고|별첨|첨부)\s*(\d*)\.?\s*(.*)$', title)
            label = (m.group(1) + (' ' + m.group(2) if m.group(2) else '')) if m else '붙임'
            rest = m.group(3) if m else title
            r = p.add_run(f'{label}')
            set_run_font(r, self.f['head'], 13)
            self._box_run(r)
            r = p.add_run('  ' + rest)
            set_run_font(r, self.f['head'], SIZES['head'])
            return
        if re.match(r'^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]|\d+)[\.\s]', title) or num == '없음':
            label = title
        elif num == '로마':
            label = f'{ROMAN[idx]}. {title}'
        else:
            label = f'{idx + 1}. {title}'
        p = self.new_par()
        para_format(p, before=14 if idx else 6, after=4, line=1.0, keep_next=True)
        add_rich(p, label, self.f['head'], SIZES['head'])

    def _box_run(self, run):
        rpr = run._element.get_or_add_rPr()
        bdr = OxmlElement('w:bdr')
        bdr.set(qn('w:val'), 'single')
        bdr.set(qn('w:sz'), '6')
        bdr.set(qn('w:space'), '1')
        bdr.set(qn('w:color'), '000000')
        rpr.append(bdr)

    def item(self, it, prev_level):
        sym = it.symbol if it.symbol in KEEP_SYMBOLS else CANON.get(it.level, it.symbol)
        font = self.f['l1'] if it.level == 1 else (self.f['note'] if it.level in (8, 9) else self.f['body'])
        size = SIZES.get(it.level, 15)
        left, hang = INDENT.get(it.level, (0, 5))
        before = 9 if it.level == 1 else (3 if it.level == 2 else 1)
        if it.level in (8, 9):
            before = 0
        p = self.new_par()
        para_format(p, before=before, after=0, line=1.2, left_mm=left, hanging_mm=hang, keep_next=(it.level == 1))
        add_rich(p, f'{sym} {it.text}', font, size)

    def para(self, b):
        p = self.new_par()
        para_format(p, before=4, after=2, line=1.4, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        pf = p.paragraph_format
        pf.first_line_indent = Mm(4)
        add_rich(p, b.text, self.f['body'], SIZES['para'])

    def table(self, tb, prev_level):
        rows = [r for r in tb.rows if any(c.strip() for c in r)]
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        rows = [r + [''] * (ncol - len(r)) for r in rows]
        left = INDENT.get(prev_level, (3.5, 0))[0] + 2 if prev_level else 0
        if tb.title:
            p = self.new_par()
            para_format(p, before=4, after=1, line=1.0, left_mm=left, keep_next=True)
            add_rich(p, f'< {tb.title} >' if not tb.title.startswith(('<', '【', '〈')) else tb.title,
                     self.f['table'], SIZES['table'], bold=False)
        t = self.doc.add_table(rows=len(rows), cols=ncol)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell_margins(t, 3, 3, 1, 1)
        outer, inner = ('single', 8, '000000'), ('single', 4, '000000')
        # 열 단위 정렬: 숫자 열은 오른쪽, 짧은 낱말 열은 가운데, 글 열은 왼쪽
        col_align = []
        for ci in range(ncol):
            body = [r[ci] for r in rows[1:] if r[ci].strip()]
            if body and all(is_number(v) for v in body):
                col_align.append(WD_ALIGN_PARAGRAPH.RIGHT)
            elif body and all(len(v) <= 8 for v in body):
                col_align.append(WD_ALIGN_PARAGRAPH.CENTER)
            else:
                col_align.append(WD_ALIGN_PARAGRAPH.LEFT)
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                c = t.cell(ri, ci)
                cell_borders(c,
                             top=outer if ri == 0 else inner,
                             bottom=outer if ri == len(rows) - 1 else inner,
                             left=None if ci == 0 else inner,
                             right=None if ci == ncol - 1 else inner)
                p = c.paragraphs[0]
                if ri == 0:
                    cell_shade(c, 'E0E0E0')
                    al = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    al = col_align[ci]
                para_format(p, before=1, after=1, line=1.05, align=al)
                add_rich(p, val, self.f['table'], SIZES['table'], bold=(ri == 0))
        sp = self.doc.add_paragraph()
        para_format(sp, before=0, after=0, line=0.6)

    def page_break(self):
        p = self.doc.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)
        para_format(p, before=0, after=0, line=0.5)

    def blocks(self, blocks):
        prev = 0
        for b in blocks:
            if b == 'PAGEBREAK':
                self.page_break()
            elif isinstance(b, Item):
                self.item(b, prev)
                prev = b.level if b.level < 8 else prev
            elif isinstance(b, Table):
                self.table(b, prev)
            elif isinstance(b, Para):
                self.para(b)

    def render(self, out):
        self.head()
        self.blocks(self.spec.pre)
        n = 0
        for sec in self.spec.sections:
            self.section_heading(n, sec)
            if not sec.is_attachment:
                n += 1
            self.blocks(sec.blocks)
        if self.spec.meta.get('author'):
            p = self.doc.add_paragraph()
            para_format(p, before=10, after=0, line=1.0, align=WD_ALIGN_PARAGRAPH.RIGHT)
            add_rich(p, self.spec.meta['author'], self.f['meta'], 11)
        self.doc.core_properties.title = self.spec.title
        self.doc.save(out)


def main():
    ap = argparse.ArgumentParser(description='goreport 문안 → 공공기관 보고서 DOCX')
    ap.add_argument('spec')
    ap.add_argument('-o', '--out', help='출력 .docx (기본: 문안 이름.docx)')
    ap.add_argument('--plain', action='store_true', help='제목 상자·요약 상자 색 없이')
    ap.add_argument('--font-set', default='gov', choices=sorted(FONT_SETS))
    ap.add_argument('--force', action='store_true', help='점검 오류가 있어도 만든다(검토용 초안)')
    a = ap.parse_args()
    findings = spec_lint.lint_file(a.spec)
    spec_lint.report(findings)
    if any(f[0] == spec_lint.ERROR for f in findings) and not a.force:
        print('렌더링 중단: 점검 오류를 고친 뒤 다시 실행하세요(--force는 검토용 초안에만).')
        sys.exit(2)
    out = a.out or os.path.splitext(a.spec)[0] + '.docx'
    Renderer(load(a.spec), FONT_SETS[a.font_set], a.plain).render(out)
    print(f'저장: {out}')


if __name__ == '__main__':
    main()
