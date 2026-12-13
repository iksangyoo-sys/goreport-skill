# -*- coding: utf-8 -*-
"""goreport 문안 점검기.

사용법
    python spec_lint.py report_spec.md            # 점검 결과 출력
    python spec_lint.py report_spec.md --strict   # 경고도 실패로 처리

종료 코드: 0 = 통과(경고만 있음), 2 = 오류(렌더링 중단 사유) 있음, 1 = --strict에서 경고 있음.

규칙의 근거는 goreport/references/ 각 편과 goreport/skills/correction-casebook/GUIDE.md에 있다.
점검기는 대표 유형만 잡는다. 통과했다고 교정이 끝난 것이 아니다.
"""
import argparse
import difflib
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from goreport_spec import load, plain, visual_len, Item, Table, Para, CHARS_PER_LINE  # noqa: E402

ERROR, WARN, INFO = '오류', '경고', '참고'

# ── 제목 ─────────────────────────────────────────────────────
TITLE_FILLERS = ['효율적인', '효율적', '성공적인', '성공적', '획기적인', '획기적', '체계적인',
                 '맞춤형', '세부', '국내', '전국', '명품', '선진', '행복한', '깨끗한', '안전하고',
                 '편리한', '신뢰할 수 있는', '함께하는', '더 나은']
# 목적어-서술어 궁합이 어긋나는 대표 조합(예: '흡연율 감소' → 비율은 상승·하락)
TITLE_BAD_PAIRS = [
    (r'(율|률)\s*(감소|증가|증대|축소)', '비율(○○율·○○률)은 상승·하락·높이기·낮추기로 쓴다. 수(건수·인원)는 증가·감소'),
    (r'지원\s*(개선|내실화)', "'지원'을 개선할 수 없다. '지원정책·지원사업·지원체계 개선'처럼 목적어를 분명히"),
    (r'관리\s*(활성화|강화|개선)\s*방안', "'관리'는 활성화·개선의 대상이 아니다. '관리체계 개선', '관리 체계화'처럼"),
    (r'운영\s*강화', "'운영'은 강화보다 '활성화·내실화·효율화'와 어울린다"),
    (r'예방\s*내실화', "'예방'을 내실화할 수 없다. '예방교육 내실화', '예방체계 강화'처럼"),
    (r'(증대|확대|향상)\s*개선', "'증대(확대)'를 개선할 수 없다. '유치 전략 개선' 또는 '유치 확대 방안'"),
    (r'안전보건\s*개선', "'안전보건'이라는 목적 자체는 개선 대상이 아니다. '안전보건 관리체계 개선'처럼"),
    (r'약화\s*대책', "'약화 대책'은 무엇을 하겠다는지 알 수 없다. '○○ 개선 대책'처럼 바라는 방향을 쓴다"),
]
TITLE_DOUBLE = r'(활성화|개선|강화|육성|지원)\s*(방안)?\s*및\s*.*(개선|활성화|강화)\s*방안'

# ── 목차(대목차·□ 소목차) ─────────────────────────────────────
VAGUE_HEADINGS = {'주요내용', '주요 내용', '개요', '현황', '기타', '내용', '세부내용', '세부 내용'}
BG_WORDS = re.compile(r'배경|필요성|목적|개요|취지')
ANALYSIS_WORDS = re.compile(r'실태|현황|문제|진단|분석|성과|평가|점검|쟁점|여건')
CAUSE_WORDS = re.compile(r'원인|요인|이유|배경 분석')
ACTION_WORDS = re.compile(r'방안|대책|대안|전략|과제|대응|계획\(안\)|추진방향|조정안|개선안')
PLAN_WORDS = re.compile(r'추진\s*계획|추진\s*일정|향후\s*(계획|일정|조치)|세부\s*추진|조치\s*계획|행정\s*사항|이행\s*계획')
URGENCY_CUES = re.compile(r'시급|지금|최근|올해|금년|내년|\'\d\d|’\d\d|‘\d\d|\d{4}\.|시행|개정|앞두|임박|급증|급감|잇따|연속|지적|요구|민원|국정감사|의회|언론|지시')
IMPORTANCE_CUES = re.compile(r'중요|핵심|기반|토대|효과|역할|의의|필수|직결|좌우')

# ── 문장 ─────────────────────────────────────────────────────
PURIFY = [  # 공공언어 바로 쓰기 · 행정업무운영 편람 맞춤법
    ('익일', '다음 날'), ('금번', '이번'), ('당해', '해당'), ('구좌', '계좌'), ('게첨', '게시'),
    ('불출', '내줌'), ('사료됨', '생각함'), ('사료된다', '생각한다'), ('워크샵', '워크숍'),
    ('리더쉽', '리더십'), ('플랜카드', '현수막'), ('플래카드', '현수막'), ('몇일', '며칠'),
    ('제작년', '재작년'), ('액션 플랜', '실행 계획'), ('어젠다', '의제'), ('아젠다', '의제'),
    ('거버넌스', '협치(민관 협력)'), ('리스크', '위험'), ('스타트업', '초기 기업'),
    ('매뉴얼', '지침·설명서'), ('가이드라인', '지침'), ('인프라', '기반 시설'),
    ('TF팀', 'TF(팀 중복)'), ('T/F팀', 'T/F(팀 중복)'),
]
SPACING = [  # 의존명사 띄어쓰기
    (r'(계약|승인|완료|종료|개최|시행|접수|검토|협의|확정|선정|이후)후(?=[\s,.)]|$)', '‘후’는 띄어 쓴다(예: 승인 후)'),
    (r'(계약|신청|접수|발생|점검|출장|방문|행사)시(?=[\s,.)]|$)', '‘시(때)’는 띄어 쓴다(예: 계약 시)'),
    (r'(기한|기간|범위|예산|관내|시간)내(?=[\s,.)]|$)', '‘내’는 띄어 쓴다(예: 기한 내)'),
    (r'제\s+(\d+)\s*조', '‘제1조’처럼 붙여 쓴다'),
]
FILLER_PHRASES = [
    (r'할 목적으로', "'~하기 위해'로 줄인다"),
    (r'(을|를) 통한 .*(을|를) 통한', "'~을 통한'이 겹친다. 하나는 '~로'로 바꾼다"),
    (r'이러한 이유로', "앞 문장과 '~므로'로 이어 꼬리를 줄인다"),
    (r'것으로 분류된다|으로 분류됨', "'분류된다'는 대개 군더더기다"),
    (r'노력하고자 함|최선을 다하고자 함|만전을 기하고자 함', '각오·다짐 대신 할 일을 쓴다'),
]
DRAFT_MEMO = re.compile(r'(\?\?|TBD|확인\s*필요|추후\s*작성|작성\s*예정|내용\s*정리\s*필요|XXX)')
ELLIPSIS = re.compile(r'…|\.\.\.|···')
DATE_LONG = re.compile(r'\b(19|20)\d{2}년\s*\d{1,2}월\s*\d{1,2}일')
DATE_NOSPACE = re.compile(r'(?<![\d.])(19|20)\d{2}\.\d{1,2}\.\d{1,2}\.?')
TIME_KOR = re.compile(r'(오전|오후)\s*\d{1,2}시(\s*\d{1,2}분)?')
TIME_HM = re.compile(r'(?<!\d)\d{1,2}시\s*\d{1,2}분')
ENDING_COMMA = re.compile(r'(고|며|여|하고|이고|면서),\s*$')
NOUN_END = re.compile(r'(함|임|음|됨|있음|없음|필요|추진|마련|강화|확대|개선|예정|계획|중)\s*$')
STOPWORDS = {'및', '등', '위한', '대한', '통한', '따른', '관련', '있음', '필요', '추진', '그리고', '또한', '현재',
             '이번', '우리', '경우', '같은', '등의', '중인', '하는', '있는', '없는', '되는', '위해', '대해'}


def _norm(s):
    return re.sub(r'[\s\W_]+', '', plain(s))


class Linter:
    def __init__(self, spec):
        self.spec = spec
        self.findings = []

    def add(self, sev, line, rule, msg):
        self.findings.append((sev, line, rule, msg))

    # ── 제목 ────────────────────────────────────────────────
    def check_title(self):
        t = self.spec.title
        if not t:
            self.add(ERROR, 1, '제목', '머리말에 「제목:」이 없다. 제목은 1줄짜리 보고서다.')
            return
        if visual_len(t) > 26:
            self.add(WARN, 1, '제목-길이', f'제목이 깁니다({len(t)}자). 「무엇을 + 어떻게 하겠다」만 남기고 수식어·부제를 지운다.')
        for w in TITLE_FILLERS:
            if w in t:
                self.add(WARN, 1, '제목-수식어', f"제목의 '{w}'가 새 정보를 주는지 확인한다. 정보가 없으면 지운다(군더더기 없애기).")
        if re.search(r'(을|를)\s*위한', t) or re.search(r'[-–—]\s*.+\s*[-–—]', t) or '｢' in t and '위한' in t:
            self.add(WARN, 1, '제목-부제', "'~을 위한' 부제는 대개 본문과 겹치는 수식어다. 목적은 검토배경에 쓴다.")
        for pat, msg in TITLE_BAD_PAIRS:
            if re.search(pat, t):
                sev = ERROR if pat.startswith('(율') else WARN
                self.add(sev, 1, '제목-서술어', msg)
        if re.search(TITLE_DOUBLE, t):
            self.add(WARN, 1, '제목-이중', '제목에 방안이 두 개다. 활성화 방안 안에 제도 개선이 들어가는지 보고 하나로 묶는다.')
        if re.search(r'(검토\s*보고|결과\s*보고\s*보고|보고서)$', t):
            self.add(INFO, 1, '제목-사족', "'검토 보고', '보고서' 같은 꼬리는 대개 사족이다.")
        for tok in t.split():
            if len(tok) >= 11 and re.fullmatch(r'[가-힣]+', tok):
                self.add(WARN, 1, '제목-띄어쓰기', f"'{tok}' 띄어쓰기를 확인한다(예: 발명교육센터 운영 방식 개선방안).")
        dept = self.spec.meta.get('dept', '')
        m = re.match(r'^([가-힣]+(시|군|구|도|청|부|처|원|단))\s', t)
        if m and self.spec.type not in ('보도자료',):
            self.add(INFO, 1, '제목-기관명', f"내부 보고서 제목의 '{m.group(1)}'는 대개 필요 없다(자기 기관 보고서이므로).")
        typ = self.spec.type
        if typ in ('계획',) and re.search(r'개선\s*방안|활성화\s*방안', t):
            self.add(INFO, 1, '제목-유형', "유형은 '계획'인데 제목은 '방안'이다. 이미 있는 사업을 고치면 '기획(개선방안)'으로 쓴다.")
        if typ in ('기획', '검토') and re.search(r'운영\s*계획$', t):
            self.add(INFO, 1, '제목-유형', "'~운영 계획'은 도입이 확정된 뒤 실무 계획에 쓴다. 도입 여부를 정하는 보고서면 '~도입 방안(검토)'.")

    # ── 구조(4개의 생각 덩어리) ──────────────────────────────
    def check_structure(self):
        sp = self.spec
        typ = sp.type
        secs = [s for s in sp.sections if not s.is_attachment]
        titles = [s.title for s in secs]
        overview_ok = self.spec.type in ('결과', '점검', '출장', '상황', '정보', '회의자료', '회의결과', '행사', '계획', '조정', '참고')
        for k, s in enumerate(secs):
            if not s.blocks:
                self.add(ERROR, s.line, '목차-빈칸', f"'{s.title}' 아래 내용이 없다.")
            bare = re.sub(r'^[\dⅠ-Ⅹ\.\s]+', '', s.title).strip()
            if bare in VAGUE_HEADINGS and not (bare == '개요' and k == 0 and overview_ok):
                self.add(WARN, s.line, '목차-명실상부', f"'{s.title}'는 무엇의 {s.title}인지 알 수 없다. '1분기 처리실적 및 분석'처럼 구체적으로 쓴다.")
            if re.search(r'배경\s*및\s*필요성|추진배경\s*및\s*필요성|정책배경\s*및\s*필요성', s.title):
                self.add(WARN, s.line, '목차-중복', "'배경'과 '필요성'은 구별되지 않는다. '검토배경' 하나로 쓴다.")
            if re.search(r'해결\s*및\s*대응\s*방안', s.title):
                self.add(WARN, s.line, '목차-중복', "'해결방안'과 '대응방안'은 같은 말이다. '개선방안' 하나로 쓴다.")
            if re.search(r'장애\s*요인\s*및\s*극복', s.title) or any(re.search(r'장애\s*요인', plain(b.text)) for b in s.items(1)):
                self.add(INFO, s.line, '목차-장애요인', "'장애요인 및 극복방안'은 내용상 예산확보·소통 전략이면 그 이름으로 추진계획에 넣는다.")
        if typ in ('기획', '검토', '갈등조정', '조정'):
            if not any(BG_WORDS.search(t) for t in titles) and not sp.meta.get('summary'):
                self.add(WARN, secs[0].line if secs else 1, '덩어리-Why1', '검토배경(Why1: 왜 이 주제를 지금 검토하나)이 없다.')
            if not any(ANALYSIS_WORDS.search(t) for t in titles):
                self.add(WARN, 1, '덩어리-Why2', '실태분석(Why2: 현황 → 문제 → 원인)이 없다. 보고서의 핵심 덩어리다.')
            if not any(ACTION_WORDS.search(t) for t in titles):
                self.add(WARN, 1, '덩어리-How', '개선방안(How)이 없다.')
            if not any(PLAN_WORDS.search(t) for t in titles) and len(secs) >= 3:
                self.add(WARN, 1, '덩어리-What', '추진계획(What: 추진체계·예산·소통·일정)이 없다.')
            for s in secs:
                if re.search(r'추진\s*배경', s.title):
                    self.add(INFO, s.line, '목차-검토배경', "아직 결정 전인 내부 검토 보고서면 '추진배경'이 아니라 '검토배경'이다(확정된 일을 추진할 때만 추진배경).")
            self._check_why1(secs)
            self._check_cause_action(secs)
        if typ in ('결과', '점검', '출장'):
            if not any(re.search(r'성과|평가|분석|결과|총평|의견|시사점', t) for t in titles):
                self.add(WARN, 1, '결과-평가', '결과보고에는 실적 나열만이 아니라 평가(성과와 한계, 원인)가 있어야 한다.')
            if not any(re.search(r'향후|조치|후속|계획|건의', t) for t in titles):
                self.add(INFO, 1, '결과-후속', '결과보고 끝에는 후속 조치·향후 계획·건의를 쓴다.')
        if typ == '성과분석':
            need = {'지표 개요': r'지표\s*개요|성과지표', '측정결과': r'측정\s*결과|달성', '성과분석': r'성과\s*분석|분석', '향후 추진계획': r'향후|추진계획|환류|개선'}
            joined = ' '.join(titles + [plain(b.text) for s in secs for b in s.items(1)])
            for k, pat in need.items():
                if not re.search(pat, joined):
                    self.add(WARN, 1, '성과분석-구성', f"성과분석 보고서 표준 구성 '{k}'가 보이지 않는다.")
        if sp.meta.get('summary') and secs:
            first = ' '.join(plain(b.text) for b in secs[0].blocks if isinstance(b, (Item, Para)))
            r = difflib.SequenceMatcher(None, _norm(sp.meta['summary']), _norm(first)).ratio()
            if r > 0.55:
                self.add(ERROR, 1, '중복-요약상자', f'제목 밑 요약 상자와 첫 목차 내용이 거의 같다(유사도 {r:.0%}). 둘 중 하나를 지운다.')

    def _check_why1(self, secs):
        bg = [s for s in secs if BG_WORDS.search(s.title)]
        if not bg:
            return
        s = bg[0]
        text = ' '.join(plain(b.text) for b in s.blocks if isinstance(b, (Item, Para)))
        if not URGENCY_CUES.search(text):
            self.add(WARN, s.line, 'Why1-시급성', '검토배경에 시급성(왜 지금: 시행 일정·지적·추세 급변 등)이 보이지 않는다. "시급함"이라고만 주장하지 말고 ~하므로 시급하다고 쓴다.')
        if not IMPORTANCE_CUES.search(text) and len(s.items(1)) + len(s.items(2)) < 2:
            self.add(INFO, s.line, 'Why1-중요성', '검토배경에 중요성(이 주제가 왜 중요한가)과 시급성(왜 지금인가)을 나눠 쓴다.')

    def _check_cause_action(self, secs):
        cause_items, cause_line = [], None
        for s in secs:
            if CAUSE_WORDS.search(s.title):
                cause_items = s.items(1) or s.items(2)
                cause_line = s.line
                break
            # 실태분석 안의 □ 원인
            for idx, b in enumerate(s.blocks):
                if isinstance(b, Item) and b.level == 1 and CAUSE_WORDS.search(plain(b.text)):
                    cause_line = b.line
                    sub = []
                    for c in s.blocks[idx + 1:]:
                        if isinstance(c, Item) and c.level == 1:
                            break
                        if isinstance(c, Item) and c.level == 2:
                            sub.append(c)
                    cause_items = sub
                    break
            if cause_items:
                break
        if not cause_line:
            if any(ANALYSIS_WORDS.search(s.title) for s in secs):
                self.add(WARN, 1, 'Why2-원인', '실태분석에 문제의 원인이 없다. 개선방안은 문제가 아니라 문제의 원인을 해결한다.')
            return
        act = None
        for s in secs:
            if ACTION_WORDS.search(s.title) and not PLAN_WORDS.search(s.title):
                act = s
                break
        if not act:
            return
        acts = act.items(1)
        if cause_items and acts and len(cause_items) != len(acts):
            self.add(WARN, act.line, '원인↔방안',
                     f'원인 {len(cause_items)}개와 방안 □ {len(acts)}개가 짝이 맞지 않는다. 원인 하나에 방안 하나가 대응하도록 같은 기준(예: 수요·공급·인식)으로 묶는다.')

    # ── 문장 ────────────────────────────────────────────────
    def check_sentences(self):
        seen = {}
        for it in self.spec.all_items():
            t = plain(it.text)
            if not t:
                self.add(ERROR, it.line, '빈 줄', '기호만 있고 내용이 없다.')
                continue
            key = _norm(t)
            if len(key) > 8 and key in seen:
                self.add(ERROR, it.line, '중복-문장', f'{seen[key]}행과 같은 문장이다. 하나를 지운다.')
            seen.setdefault(key, it.line)
            if ELLIPSIS.search(t):
                self.add(ERROR, it.line, '말줄임', "말줄임(…)으로 자른 문구는 쓰지 않는다. 문장을 끝까지 쓰거나 지운다.")
            if DRAFT_MEMO.search(t):
                self.add(ERROR, it.line, '작성메모', '작성 메모(확인 필요, ?? 등)가 남아 있다.')
            cpl = CHARS_PER_LINE.get(it.level, 30.0)
            vl = visual_len(t) + 1.5
            nlines = int(vl // cpl) + (1 if vl % cpl else 0)
            tail = vl - (nlines - 1) * cpl
            if nlines >= 2 and 1.0 <= tail <= cpl * 0.15:
                self.add(WARN, it.line, '0.2줄 꼬리', f'마지막 줄에 {tail:.0f}자만 넘어간다. 군더더기를 지워 {nlines-1}줄로 줄이거나 내용을 보강해 {nlines}줄을 채운다(자간 줄이기 금지).')
            if it.level in (1, 2, 3) and nlines >= 4:
                self.add(WARN, it.line, '문장-길이', f'한 항목이 {nlines}줄이다. 두세 문장으로 나누거나 하위 항목으로 푼다.')
            body = re.sub(r'^\s*[\(\[［【][^)\]］】]{1,12}[\)\]］】]\s*', '', t)   # 앞머리 (키워드) 태그는 제외
            words = [w for w in re.findall(r'[가-힣A-Za-z]{2,}', body) if w not in STOPWORDS]
            dup = [w for w, c in Counter(words).items() if c >= 2 and len(w) >= 2]
            if dup:
                self.add(WARN, it.line, '중복-단어', f"한 문장에 '{', '.join(dup[:3])}'가 되풀이된다. 하나만 남긴다.")
            for bad, good in PURIFY:
                if bad in t:
                    self.add(INFO, it.line, '공공언어', f"'{bad}' → '{good}'")
            for pat, msg in SPACING:
                if re.search(pat, t):
                    self.add(INFO, it.line, '띄어쓰기', msg)
            for pat, msg in FILLER_PHRASES:
                if re.search(pat, t):
                    self.add(INFO, it.line, '군더더기', msg)
            if DATE_LONG.search(t):
                self.add(INFO, it.line, '날짜표기', "날짜는 '2026. 12. 13.'처럼 연·월·일 글자 대신 마침표를 찍는다.")
            if DATE_NOSPACE.search(t):
                self.add(INFO, it.line, '날짜표기', "날짜의 연·월·일 사이는 한 칸 띄운다(2026. 12. 13.).")
            if TIME_KOR.search(t) or TIME_HM.search(t):
                self.add(INFO, it.line, '시간표기', "시간은 24시각제와 쌍점으로 쓴다(오후 3시 20분 → 15:20).")
            if it.level in (1, 2) and ENDING_COMMA.search(t):
                self.add(WARN, it.line, '매듭', "같은 단계의 다음 항목과 차원이 다르면 '~하고,'로 잇지 말고 매듭을 짓는다.")
            if re.search(r'\s등\s', t) and re.search(r'^[^,·]*\s등\s', t) and not re.search(r'[,·]', t.split(' 등 ')[0]):
                pass   # '등' 단독 열거는 문맥상 판단이 어려워 생략
        self._check_noun_chain()
        self._check_sibling_endings()

    def _check_noun_chain(self):
        particle = re.compile(r'(은|는|이|가|을|를|에|의|로|와|과|도|만|고|며|서|해|하여|하고|이며|으로|에서|에게|부터|까지|처럼|보다|하는|되는|있는|없는|된|한|할|인|적|함|임|음|됨|→|:)$')
        for it in self.spec.all_items():
            toks = re.findall(r'[^\s,()·]+', plain(it.text))
            run = best = 0
            for tok in toks:
                if re.fullmatch(r'[가-힣]{2,}', tok) and not particle.search(tok):
                    run += 1
                    best = max(best, run)
                else:
                    run = 0
            if best >= 6:
                self.add(INFO, it.line, '조사생략', f'조사 없이 낱말 {best}개가 이어진다. 조사를 넣어 읽히는 문장으로 쓴다(예: 권역별로 야간·휴일 전담 병원을 지정).')

    def _check_sibling_endings(self):
        for s in self.spec.sections:
            groups = {}
            for b in s.blocks:
                if isinstance(b, Item) and b.level in (1, 2):
                    groups.setdefault(b.level, []).append(b)
            for lv, items in groups.items():
                if len(items) < 3:
                    continue
                kinds = Counter('명사형' if NOUN_END.search(plain(i.text)) else ('서술형' if re.search(r'다\.?\s*$', plain(i.text)) else '기타') for i in items)
                if kinds.get('명사형') and kinds.get('서술형'):
                    self.add(INFO, s.line, '끝맺음', f"'{s.title}'의 같은 단계 항목에 '~함/~임(명사형)'과 '~다(서술형)' 끝맺음이 섞였다. 한 가지로 통일한다.")

    def check_tables(self):
        for s in self.spec.sections:
            for b in s.blocks:
                if isinstance(b, Table):
                    widths = {len(r) for r in b.rows}
                    if len(widths) > 1:
                        self.add(WARN, b.line, '표-칸수', f'표의 줄마다 칸 수가 다르다({sorted(widths)}).')
                    if len(b.rows) < 2:
                        self.add(WARN, b.line, '표-내용', '머리 행만 있는 표다.')
                    if b.title and re.search(r'현황$|표$', b.title) and len(b.title) < 5:
                        self.add(INFO, b.line, '표-제목', '표 제목이 머리 행과 겹치면 지운다. 단위·기준 시점처럼 표에 없는 정보만 쓴다.')

    def run(self):
        self.check_title()
        self.check_structure()
        self.check_sentences()
        self.check_tables()
        order = {ERROR: 0, WARN: 1, INFO: 2}
        self.findings.sort(key=lambda f: (order[f[0]], f[1]))
        return self.findings


def lint_file(path):
    return Linter(load(path)).run()


def report(findings, out=sys.stdout):
    if not findings:
        print('점검 통과: 지적 사항 없음', file=out)
        return
    c = Counter(f[0] for f in findings)
    print(f'점검 결과: 오류 {c.get(ERROR,0)} · 경고 {c.get(WARN,0)} · 참고 {c.get(INFO,0)}', file=out)
    for sev, line, rule, msg in findings:
        print(f'  [{sev}] {line}행 {rule}: {msg}', file=out)
    if c.get(ERROR):
        print('★ 오류가 있으면 렌더러가 문서를 만들지 않는다. 문안을 고친 뒤 다시 점검한다.', file=out)


def main():
    ap = argparse.ArgumentParser(description='goreport 문안 점검기')
    ap.add_argument('spec')
    ap.add_argument('--strict', action='store_true', help='경고도 실패로 처리')
    a = ap.parse_args()
    f = lint_file(a.spec)
    report(f)
    if any(x[0] == ERROR for x in f):
        sys.exit(2)
    if a.strict and any(x[0] == WARN for x in f):
        sys.exit(1)


if __name__ == '__main__':
    main()
