# goreport-skill

공공기관(정부 부처·지자체·교육청·공공기관) 보고서를 **공무원 보고서 작성법으로 문안부터 확정**하고, 확정 문안을 **개조식 A4 보고서(DOCX)**로 바로 만드는 스킬입니다. 기업 PPT 장표 보고서용 [koreport-skill](https://github.com/iksangyoo-sys/koreport-skill)의 공공기관판입니다.

- **쓰는 순서:** 제목 → 4개의 생각 덩어리(Why1 검토배경 · Why2 실태분석 · How 개선방안 · What 추진계획) → 스토리(원인 ↔ 방안 1:1) → 문장 → 표기.
- **문안 한 파일:** `report_spec.md`에 □ ○ - · * ※ 기호로 적으면, `spec_lint.py`가 제목·덩어리·원인↔방안·0.2줄 꼬리·중복·표기를 점검하고 `spec_to_docx.py`가 A4 보고서로 렌더링합니다(AI 없이 PC에서 돌려도 됩니다).
- **한글(HWP):** 만든 DOCX를 한글에서 열어 .hwp/.hwpx로 저장합니다.
- **유형 12가지:** 기획·검토·조정·정책참고·갈등조정, 계획, 결과·점검·출장, 상황·정보, 회의자료·회의결과, 행사·말씀자료, 보도자료, 성과분석, 1매·반쪽·메모·업무보고·의회답변, 역량평가.
- **교정:** 코칭 의견 100여 건에서 정리한 교정 사례집으로 제목 → 덩어리 → 스토리 → 문장 순서로 첨삭하고 대비표(원문 | 수정문)를 만듭니다.

## 설치

```bash
npx skills add iksangyoo-sys/goreport-skill
```

Claude 앱(claude.ai)에서는 `python scripts/build_upload_zip.py`로 만든 `claude-ai-upload/goreport-skill_claude-app.zip`을 [설정 → 기능 → 스킬]에 올립니다.

## 빠른 사용

"공공자전거 이용 활성화 방안 보고서 써 줘(자료 첨부)", "이 보고서 첨삭해 줘", "개조식 공문서 양식으로 바꿔 줘"처럼 요청하면 됩니다. 직접 돌릴 때:

```bash
pip install python-docx
python scripts/spec_lint.py templates/examples/policy_example.md
python scripts/spec_to_docx.py templates/examples/policy_example.md -o 공공자전거.docx
python scripts/spec_to_docx.py report_spec.md -o 보고서.docx --font-set office   # 한컴 글꼴이 없는 PC
```

점검에서 '오류'가 나오면 렌더러는 문서를 만들지 않습니다(종료 코드 2). 고친 뒤 다시 돌리세요.

## 구성

| 경로 | 내용 |
|---|---|
| `SKILL.md` | 전체 흐름, 유형 판별표, 전달 전 필수 관문 |
| `workflows/01~04` | 문안 확정, 문안 문법, DOCX 출력·HWP 변환, 교정 흐름 |
| `goreport/references/01~10` | 작성 원칙 10편(독자·제목·4덩어리·스토리·문장·양식·공공언어·숫자·요약·교정법) |
| `goreport/skills/<유형>/GUIDE.md` | 유형별 전용 지침 10개 + 교정 사례집 |
| `templates/*_spec_template.md` | 유형별 빈 문안 9종 |
| `templates/examples/` | 완성 예시 |
| `scripts/goreport_spec.py` | 문안 파서 |
| `scripts/spec_lint.py` | 문안 점검기 |
| `scripts/spec_to_docx.py` | 문안 → A4 개조식 보고서 DOCX |
| `scripts/build_upload_zip.py` | Claude 앱 업로드 zip |

## 양식 요약

A4 세로, 여백 위·아래 15mm·좌우 20mm. 제목 상자(HY헤드라인M 20pt, 유형별 색) + `< 날짜, 부서 >`. 대목차 16pt, □ 맑은 고딕 15pt, ○·- 휴먼명조 15pt, * ※ 13pt, 표 13pt. 날짜 `2026. 12. 13.(일)`, 시각 `14:00`.

## 자료와 출처

이 스킬의 원칙은 아래 자료를 분석해 **새로 정리한 것**입니다. 원문이나 실제 기관 보고서는 싣지 않았고, 예시는 모두 가상의 기관·수치로 다시 썼습니다.

- 청와대 비서실 「보고서 작성 매뉴얼」(2005) — 보고서 유형·형식·체크리스트
- 공무원 보고서 작성 공통교재(기획실무, 2009) — 문서 유형별 구성 요소
- 행정안전부 「행정업무운영 편람」, 국립국어원 공공언어 자료 — 표기·순화어
- 정부 부처 성과보고서(공개 자료) — 성과분석 보고서 구조
- 공공기관 실무자 보고서 코칭·교정 의견(비공개, 일반화해 사례집으로 재구성)
- 저자의 「AI가 못 쓰는 보고서 쓰기」, 보고서 리터러시 강의 자료

## 공개 저장소 규칙

기관 내부 보고서 원문, 실명(기관·개인), 카페·교재 원문은 올리지 않습니다. 개인 자료는 `private/`(git 제외)에 두세요.
