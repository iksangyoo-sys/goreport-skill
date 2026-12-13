# -*- coding: utf-8 -*-
"""goreport 문안(report_spec.md) 파서.

문안 문법(자세한 설명: workflows/02-spec-format.md)
---
유형: 기획
제목: 공공자전거 이용 활성화 방안
일자: 2026. 12. 13.(일)
부서: ○○과
요약: 제목 밑 개요 상자에 들어갈 1~3줄 (선택)
---
# 검토 배경          ← 대목차 (번호는 렌더러가 붙임)
□ (왜 중요) ...      ← 1단계
○ ...                ← 2단계
- ...                ← 3단계
· ...                ← 4단계
* ...                ← 주석(출처·각주)
※ ...                ← 참고
[표] 표 제목 (단위: %) ← 다음 줄부터 | 표 | 를 이 표의 제목으로 씀
| 구분 | '24 | '25 |
[쪽나눔]
# 붙임 1. 세부 일정    ← '붙임'·'참고'로 시작하는 대목차는 새 쪽에서 시작
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict

SYMBOLS = {
    '□': 1, '■': 1,
    '○': 2, 'ㅇ': 2, 'o': 2, '◦': 2,
    '-': 3, '―': 3, '–': 3,
    '·': 4, '‧': 4, '∙': 4, '•': 4,
    '*': 9, '※': 8,
}
# 성과분석 등에서 쓰는 특수 기호: 단계만 정하고 기호는 그대로 둔다
for _ch in '◇◆➊➋➌➍➎➏➐➑➒➓⇒➡':
    SYMBOLS[_ch] = 2
for _ch in '①②③④⑤⑥⑦⑧⑨⑩':
    SYMBOLS[_ch] = 3
KEEP_SYMBOLS = set('◇◆➊➋➌➍➎➏➐➑➒➓⇒➡①②③④⑤⑥⑦⑧⑨⑩')
# 렌더링에 쓰는 표준 기호
CANON = {1: '□', 2: '○', 3: '-', 4: '·', 8: '※', 9: '*'}

META_KEYS = {
    '유형': 'type', 'type': 'type',
    '제목': 'title', 'title': 'title',
    '부제': 'subtitle', 'subtitle': 'subtitle',
    '일자': 'date', 'date': 'date',
    '부서': 'dept', 'dept': 'dept',
    '작성자': 'author', 'author': 'author',
    '요약': 'summary', 'summary': 'summary',
    '번호': 'numbering', 'numbering': 'numbering',
    '보고대상': 'audience', 'audience': 'audience',
}

TYPES = ['기획', '검토', '조정', '참고', '계획', '결과', '점검', '출장', '상황', '정보',
         '회의자료', '회의결과', '행사', '보도자료', '성과분석', '업무보고', '1매', '반쪽', '메모',
         '의회답변', '갈등조정']


@dataclass
class Item:
    level: int            # 1 □, 2 ○, 3 -, 4 ·, 8 ※, 9 *
    text: str             # 기호 뒤 본문 (마크다운 ** 포함 가능)
    line: int             # 문안 줄 번호(1부터)
    symbol: str = ''      # 원래 쓴 기호


@dataclass
class Table:
    title: str
    rows: List[List[str]]
    line: int


@dataclass
class Para:               # 기호 없는 서술 문단(보도자료·말씀자료 등)
    text: str
    line: int


@dataclass
class Section:
    title: str
    line: int
    blocks: list = field(default_factory=list)   # Item | Table | Para | 'PAGEBREAK'

    @property
    def is_attachment(self) -> bool:
        # '참고 사항'은 본문 목차, '참고 1', '참고:'는 붙임
        return bool(re.match(r'^\s*(붙임|별첨|첨부)(?![가-힣])|^\s*참고\s*(\d|[.:]|$)', self.title))

    def items(self, level=None):
        return [b for b in self.blocks if isinstance(b, Item) and (level is None or b.level == level)]


@dataclass
class Spec:
    meta: Dict[str, str]
    sections: List[Section]
    pre: List = field(default_factory=list)       # 첫 대목차 앞의 블록(1매·메모 등)
    path: str = ''

    @property
    def type(self) -> str:
        return (self.meta.get('type') or '기획').strip()

    @property
    def title(self) -> str:
        return (self.meta.get('title') or '').strip()

    def all_items(self):
        out = [b for b in self.pre if isinstance(b, Item)]
        for s in self.sections:
            out += s.items()
        return out


def _split_symbol(s: str):
    """줄 앞 기호를 떼어 (level, symbol, text) 반환. 기호가 없으면 None."""
    t = s.lstrip()
    if not t:
        return None
    ch = t[0]
    # 'o ' 'ㅇ ' 처럼 글자 기호는 뒤에 공백이 있어야 기호로 본다
    if ch in ('o', 'ㅇ'):
        if len(t) > 1 and t[1] == ' ':
            return SYMBOLS[ch], ch, t[2:].strip()
        return None
    if ch in SYMBOLS:
        if ch in '○□◇◆' and len(t) > 1 and t[1] == ch:
            return None            # '○○시는'처럼 가림 글자로 시작하는 서술 문장
        if ch in '-–―' and len(t) > 1 and t[1] not in ' \t':
            return None            # '-1' 같은 숫자 음수는 기호 아님
        if ch == '*' and t.startswith('**'):
            return None            # 굵게 표시로 시작하는 서술 문단
        rest = t[1:]
        # '**' 다음의 * 등 연속 기호는 주석 단계로 그대로
        while rest[:1] == '*' and ch == '*':
            rest = rest[1:]
        return SYMBOLS[ch], ch, rest.strip()
    return None


def _parse_table_row(s: str):
    s = s.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def parse(text: str, path: str = '') -> Spec:
    lines = text.splitlines()
    meta: Dict[str, str] = {}
    i = 0
    # 머리말(front matter)
    if lines and lines[0].strip() == '---':
        i = 1
        last_key = None
        while i < len(lines) and lines[i].strip() != '---':
            raw = lines[i]
            m = re.match(r'^\s*([^:#]+?)\s*:\s*(.*)$', raw)
            if m and m.group(1).strip() in META_KEYS:
                last_key = META_KEYS[m.group(1).strip()]
                val = m.group(2).strip()
                if val == '|':
                    val = ''
                meta[last_key] = val
            elif last_key and raw.startswith((' ', '\t')):
                meta[last_key] = (meta[last_key] + '\n' + raw.strip()).strip()
            i += 1
        i += 1
    for k in list(meta):
        meta[k] = re.sub(r'\s+#.*$', '', meta[k]) if k != 'summary' else meta[k]

    sections: List[Section] = []
    pre: list = []
    cur_blocks = pre
    pending_table_title: Optional[str] = None
    table: Optional[Table] = None

    def close_table():
        nonlocal table
        if table is not None:
            cur_blocks.append(table)
            table = None

    for n in range(i, len(lines)):
        raw = lines[n]
        s = raw.rstrip()
        ln = n + 1
        if not s.strip():
            close_table()
            continue
        if s.strip().startswith('<!--'):
            continue
        if s.strip() in ('[쪽나눔]', '\\pagebreak', '[pagebreak]'):
            close_table()
            cur_blocks.append('PAGEBREAK')
            continue
        if s.lstrip().startswith('|'):
            row = _parse_table_row(s)
            if all(re.fullmatch(r':?-{2,}:?', c) for c in row if c):
                continue
            if table is None:
                table = Table(title=pending_table_title or '', rows=[], line=ln)
                pending_table_title = None
            table.rows.append(row)
            continue
        close_table()
        m = re.match(r'^\s*\[표\]\s*(.*)$', s)
        if m:
            pending_table_title = m.group(1).strip()
            continue
        m = re.match(r'^#{1,3}\s+(.*)$', s)
        if m:
            sec = Section(title=m.group(1).strip(), line=ln)
            sections.append(sec)
            cur_blocks = sec.blocks
            continue
        sp = _split_symbol(s)
        if sp:
            level, sym, body = sp
            cur_blocks.append(Item(level=level, text=body, line=ln, symbol=sym))
        else:
            cur_blocks.append(Para(text=s.strip(), line=ln))
    close_table()
    return Spec(meta=meta, sections=sections, pre=pre, path=path)


def load(path: str) -> Spec:
    with open(path, encoding='utf-8') as f:
        return parse(f.read(), path)


def plain(text: str) -> str:
    """** 굵게 표시를 뺀 글."""
    return text.replace('**', '')


def visual_len(text: str) -> float:
    """한 줄 폭 계산용 길이: 한글·전각 1, 영문·숫자·공백 0.5."""
    n = 0.0
    for ch in plain(text):
        if ord(ch) < 0x1100 or ch in ' .,:;()[]\'"-~/%':
            n += 0.5
        else:
            n += 1.0
    return n


# A4 세로, 좌우 여백 20mm, 본문 15pt 기준 한 줄에 들어가는 대략 글자 수(한글 기준)
CHARS_PER_LINE = {1: 35.0, 2: 34.0, 3: 33.0, 4: 32.0, 8: 38.0, 9: 38.0}
