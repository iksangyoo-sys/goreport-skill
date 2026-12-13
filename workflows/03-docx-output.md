# B단계 — DOCX 렌더링과 한글(HWP) 변환

```bash
pip install python-docx
python scripts/spec_to_docx.py report_spec.md -o 보고서.docx                  # 기본 글꼴: HY헤드라인M·맑은 고딕·휴먼명조
python scripts/spec_to_docx.py report_spec.md -o 보고서.docx --font-set office # 한컴 글꼴이 없을 때: 맑은 고딕·바탕
python scripts/spec_to_docx.py report_spec.md -o 보고서.docx --plain          # 제목 상자 색 없이(흑백 출력)
python scripts/spec_to_docx.py report_spec.md -o 보고서.docx --force          # 점검 오류가 있어도 만들기(초안 확인용)
```

## 양식
| 요소 | 값 |
|---|---|
| 용지·여백 | A4 세로, 위·아래 15mm, 좌우 20mm |
| 제목 | 상자 안 HY헤드라인M 20pt. 상자 색: 정책 연한 옥색, 상황 하늘색, 회의 연노랑, 행사 주황 |
| 머리 정보 | `< 2026. 12. 13.(일), ○○과 >` 오른쪽 |
| 대목차 | HY헤드라인M 16pt, 숫자(1.) 또는 로마(Ⅰ.) |
| □ | 맑은 고딕 15pt |
| ○ - | 휴먼명조 15pt (· 14pt) |
| * ※ | 13pt |
| 표 | 13pt, 머리 행 회색, 바깥선 굵게 |
| 쪽 번호 | 아래 가운데 `- 1 -` |
| 보도자료 | 제목 상자 없이 '보도자료' 라벨 + 굵은 22pt 제목 + 부제 + 가로줄 |

## 한글(HWP)로
1. 만든 DOCX를 한글에서 연다.
2. [파일 → 다른 이름으로 저장 → 한글 문서(*.hwp) 또는 *.hwpx].
3. 기관 고유 양식(.hwp)이 있으면 문안(report_spec.md)을 그 양식에 붙여 넣는 편이 빠르다. 기호와 단계가 이미 정리돼 있다.

## 확인
가능하면 PDF로 바꿔 본다(`soffice --headless --convert-to pdf 보고서.docx`). 0.2줄 꼬리, 쪽 끝에 홀로 걸린 □, 표 넘침을 본다. 0.2줄 꼬리는 자간을 줄이지 말고 문장을 고친다.
