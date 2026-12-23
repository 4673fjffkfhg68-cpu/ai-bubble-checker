# 디자인 실측 증빙 — 색·글꼴·여백·터치 타깃 (docs/design-evidence.md)

- 측정 시각: 2026-12-23 13:42 (KST)
- 도구: Playwright Chromium (headless) · 로컬 정적 서버로 `dist/` 서빙 · `getComputedStyle()` 실측
- 화면: **1280×900** (데스크톱) · **390×844** (모바일) — 같은 `dist/index.html`
- 재현: `python3 scripts/style_probe.py` (이 문서를 다시 씀) · 스크린샷: `docs/screenshots/` 21장

## 1. 색 — CSS 사용자 지정 속성 그대로 (HEX)

| 토큰 | HEX | 쓰는 곳 |
|---|---|---|
| `--paper` | `#F6F4EE` | 페이지 바탕(오프화이트 종이) + 옅은 SVG 종이 결 노이즈 |
| `--paper-2` | `#FCFAF4` | 판독 티켓·계산기 상자·발견 카드·입력 줄 배경 |
| `--paper-3` | `#EFE9D8` | 표 머리·강조 칸(1위 행) 배경 |
| `--ink` | `#1B1B18` | 본문·제목 먹색 글자, 1px 보더 |
| `--ink-2` | `#56534A` | 보조 글자(설명·라벨) |
| `--ink-3` | `#837E70` | 흐린 글자(각주·메타) |
| `--hair` | `#D5CFC0` | 점선 구분선(연함) |
| `--hair-2` | `#BDB6A5` | 점선 구분선(진함)·placeholder |
| `--red` | `#C83E2B` | 세일 레드 — 역전 판정 배지(.fc-tag)·거품 주의 도장·링크 밑줄·h1 강조 |
| `--red-tint` | `#F4E0DA` | 역전 강조 배경(연한 레드) |
| `--green` | `#1D6B45` | 검증 그린 — 근거 있음·1위 유지 |
| `--green-tint` | `#DCE8DE` | 통과 강조 배경(연한 그린) |
| `입력칸 배경` | `#FFFDF8` | .field input 배경(실측 backgroundColor) |

실측: `html` background = `#F6F4EE` · `body` color = `#1B1B18` · `.fc-verdict--reversal .fc-tag` 배경 = `#C83E2B` · `.fc-verdict--keep .fc-tag` 배경 = `#1D6B45` · 링크 밑줄 = `#C83E2B`.

## 2. 글꼴 실측 — 크기(px) · 줄간격 · 자간 · 굵기

| 요소 | 선택자 | 글꼴 | 크기 1280 | 크기 390 | 줄간격 1280 | 줄간격 390 | 자간 1280 | 자간 390 | 굵기 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| body | `body` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| h1 | `.hero h1` | Pretendard | 66.4px | 36.7px | 69.1px (1.04) | 38.1px (1.04) | -3px | -1.6px | 800 |
| kicker | `.hero .kicker` | Pretendard | 12px | 12px | 19.4px (1.62) | 19.4px (1.62) | 1.7px | 1.7px | 600 |
| hero-lead | `.hero-lead` | Pretendard | 17.3px | 16px | 29px (1.68) | 26.9px (1.68) | -0.2px | -0.2px | 400 |
| fast-calc box | `.fast-calc` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| fc label | `.fc-item label` | Pretendard | 12px | 12px | 19.4px (1.62) | 19.4px (1.62) | 1px | 0.5px | 600 |
| fc-cat select | `#fc-cat` | Pretendard | 15px | 14px | 24.3px (1.62) | 22.7px (1.62) | -0.3px | -0.3px | 800 |
| fc-p1 input | `#fc-p1` | Pretendard | 20px | 17px | normal | normal | -0.4px | -0.3px | 800 |
| fc-field box | `.fc-field` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| fc-verdict | `#fc-verdict` | Pretendard | 18.9px | 15.5px | 26.8px (1.42) | 22px (1.42) | -0.6px | -0.5px | 800 |
| fc-actions | `#fc-actions` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| fc-act button | `#fc-act-compare` | Pretendard | 14px | 14px | 22.7px (1.62) | 22.7px (1.62) | -0.3px | -0.3px | 600 |
| fc-tag | `.fc-verdict .fc-tag` | Pretendard | 11.5px | 11.5px | 16.3px (1.42) | 16.3px (1.42) | 0.7px | 0.7px | 600 |
| fc-verdict small | `.fc-verdict small` | Pretendard | 13px | 13px | 20.1px (1.55) | 20.1px (1.55) | 0px | 0px | 500 |
| fc-foot | `.fc-foot` | Pretendard | 12px | 12px | 19.2px (1.60) | 19.2px (1.60) | -0.2px | -0.2px | 400 |
| hero btn (solid) | `.hero-cta .btn--solid` | Pretendard | 14px | 14px | 22.7px (1.62) | 22.7px (1.62) | -0.2px | -0.2px | 600 |
| hero btn | `.hero-cta .btn` | Pretendard | 14px | 14px | 22.7px (1.62) | 22.7px (1.62) | -0.2px | -0.2px | 600 |
| ticket | `.ticket` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| sec-head h2 | `.calc-sec .sec-head h2` | Pretendard | 41.6px | 26.4px | 48.3px (1.16) | 30.6px (1.16) | -1.7px | -1.1px | 800 |
| sec-lead | `.calc-sec .sec-lead` | Pretendard | 15.5px | 15.5px | 26px (1.68) | 26px (1.68) | -0.2px | -0.2px | 400 |
| statusline | `.statusline-text` | Pretendard | 11.5px | 10.5px | 18.6px (1.62) | 17px (1.62) | 0.1px | 0.1px | 400 |
| qc select | `#qc-cat` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.3px | -0.3px | 800 |
| qc row input | `.qc-row input` | Pretendard | 18px | 18px | normal | normal | -0.4px | -0.4px | 800 |
| pr-verdict | `#qc-verdict` | Pretendard | 22.7px | 18.4px | 30px (1.32) | 24.3px (1.32) | -0.8px | -0.6px | 800 |
| finding box | `.finding` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| finding title | `.finding-title` | Pretendard | 19.5px | 16.8px | 26.5px (1.36) | 22.8px (1.36) | -0.6px | -0.5px | 800 |
| finding body | `.finding-body` | Pretendard | 13.5px | 13.5px | 22.3px (1.65) | 22.3px (1.65) | -0.2px | -0.2px | 400 |
| finding fig b | `.finding-figure b` | Pretendard | 49.6px | 35.2px | 49.6px (1.00) | 35.2px (1.00) | -2.5px | -1.8px | 800 |
| inv card | `.inv-card` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |
| footer | `.footer-inner` | Pretendard | 16px | 16px | 25.9px (1.62) | 25.9px (1.62) | -0.2px | -0.2px | 400 |

- 글꼴은 **Pretendard**(woff2 400·500·600·800) 자체 호스팅(`assets/fonts/`). 숫자는 `font-variant-numeric: tabular-nums`, 숫자 자간 `-0.02em`.
- 본문 `body`: 16px / 줄간격 1.62 / 자간 -0.011em. 모바일에서도 본문 16px 유지(입력칸은 17~18px).

## 3. 컨테이너 폭 · 여백 · 테두리 · 그림자 (실측)

| 요소 | 1280px 실측 | 390px 실측 | CSS 근거 |
|---|---|---|---|
| hero container | 폭 1160px · 높이 1135px · padding `52px 0px 44px 0px` · radius `0px` | 폭 356px · 높이 1588.2px · padding `30px 0px 30px 0px` · radius `0px` | `.wrap = min(1160px, 100% − 48px)`; ≤430px `100% − 34px` → 390px에서 356px, 320px에서 286px |
| fast-calc box | 폭 980px · 높이 103.4px · padding `14px 16px 16px 16px` · radius `0px` | 폭 356px · 높이 182.9px · padding `12px 12px 14px 12px` · radius `0px` | 1px 먹 보더 · 하드 섀도 `6px 6px 0 rgba(27,27,24,.08)` · `max-width: 980px` |
| fc-field box | 폭 224.8px · 높이 46px · padding `0px 9px 0px 0px` · radius `0px` | 폭 161px · 높이 48px · padding `0px 9px 0px 0px` · radius `0px` | 입력칸 1px 먹 보더 · radius 0 |
| fc-verdict | 폭 980px · 높이 76.9px · padding `12px 14px 12px 14px` · radius `0px` | 폭 356px · 높이 110.3px · padding `10px 12px 10px 12px` · radius `0px` | 결과 배너: 1px 먹 보더 · 배지(.fc-tag) 배경색으로 판정 구분(색 띠 없음) |
| fc-actions | 폭 980px · 높이 44.7px · padding `0px 0px 0px 0px` · radius `0px` | 폭 356px · 높이 72.1px · padding `0px 0px 0px 0px` · radius `0px` | 결과 배너 **바로 아래** 3버튼(다른 후보 비교·내 판독 기록 저장·판정 요약 복사): flex-wrap · gap 8px · max-width 980px |
| fc-act button | 폭 109.8px · 높이 44.7px · padding `10px 16px 10px 16px` · radius `0px` | 폭 108.5px · 높이 44.7px · padding `10px 10px 10px 10px` · radius `0px` | 3버튼 각각 `.btn.fc-act` — 1px 먹 보더 · 하드 섀도 · **min-height 44px** · 13.5px/800 |
| ticket | 폭 455.9px · 높이 419.4px · padding `22px 22px 18px 22px` · radius `0px` | 폭 356px · 높이 425.9px · padding `16px 14px 14px 14px` · radius `0px` | 측정표 티켓: 1px 먹 보더 · `22px 22px 18px` 여백 · 섀도 `8px 8px 0 rgba(27,27,24,.1)` |
| finding box | 폭 561px · 높이 964.4px · padding `14px 0px 0px 0px` · radius `0px` | 폭 356px · 높이 1220px · padding `12px 0px 0px 0px` · radius `0px` | 발견 카드: 1px 먹 보더 · 섀도 `6px 6px 0 rgba(27,27,24,.08)` |
| inv card | 폭 279.5px · 높이 349.4px · padding `14px 14px 12px 14px` · radius `0px` | 폭 356px · 높이 321.5px · padding `14px 14px 12px 14px` · radius `0px` | 가격표 카드: 1px 먹 보더 · radius 0 |

- 실측 border-radius: `.fast-calc` `0px` · `#fc-p1` `0px` · `.btn` `0px` — **전부 0px(각진 인쇄물 스타일)**. `styles.css`의 `border-radius` 선언 3건 모두 `0`.
- 그림자: `.fast-calc` `rgba(27, 27, 24, 0.08) 6px 6px 0px 0px` — 번짐(blur) 없는 offset 하드 섀도만 사용.
- 히어로 좌우 2열: `.hero-grid` `grid-template-columns: 1.18fr 0.82fr; gap: 48px`(≤980px 1열·gap 30px) · `.findings-grid` 2열 gap 16px(≤980px 1열) · `.calc-grid` 0.94fr/1.06fr gap 30px.

## 4. 터치 타깃 높이 (390px 실측)

| 주요 조작 요소 (버튼·입력·선택·카드) | 높이 | 폭 |
|---|---:|---:|
| `qc-p1 — 1위 레고 제품 가격` | **44px** | 96px |
| `qc-p2 — 2위 스마트베어 튤립 사운드북 제품 가격` | **44px** | 96px |
| `qc-p3 — 3위 피셔프라이스 제품 가격` | **44px** | 96px |
| `qc-p4 — 4위 플랜토이즈 (PlanToys) 제품 가` | **44px** | 96px |
| `qc-p5 — 5위 하페 제품 가격` | **44px** | 96px |
| `qc-example — 예시로 채우기 (레고 59,000 vs 피셔` | **44px** | 318px |
| `bm-pick — ☆ 장난감` | **44px** | 63px |
| `remind-toggle — 다음 측정 주에 다시 볼게요` | **44px** | 159px |
| `ics-btn — 캘린더에 추가 (.ics)` | **44px** | 130px |
| `btn btn--small — 이 카테고리에서 계산 →` | **44px** | 144px |
| `tag — 01장난감1위 레고` | **44px** | 131px |
| `p1 — 1위 레고 제품 가격` | **44px** | 96px |
| `p2 — 2위 스마트베어 튤립 사운드북 제품 가격` | **44px** | 96px |
| `p3 — 3위 피셔프라이스 제품 가격` | **44px** | 96px |

- **주요 버튼·입력·선택 최소 높이: 44px** (390px 기준, 실측). 입력칸 `#fc-p1`/`#fc-p3`는 입력 요소 자체가 46px, 카테고리 선택 `#fc-cat`은 48px, 버튼은 44px 이상입니다.
- 문장 안 인라인 텍스트 링크(밑줄 `linkbtn`·`f-src`·`f-cat` 등)는 텍스트 흐름을 깨지 않도록 24~30px 높이의 밑줄 링크로 두었습니다(버튼 테두리 없음).
- 모든 가격 입력칸에 `inputmode="numeric"`, 선택 상자에 `aria-label`, 판정 배너에 `role="status" aria-live="polite"`.

## 5. 폭 6종 가로 넘침 실측 (요약)

| 폭 | 홈 | 카테고리 | 브랜드 | 질문 | 소개 | 최대 가로 넘침 |
|---:|---:|---:|---:|---:|---:|---:|
| 320px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 360px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 390px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 430px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 768px | 0px | 0px | 0px | 0px | 0px | **0px** |
| 1280px | 0px | 0px | 0px | 0px | 0px | **0px** |

- 7페이지 × 6폭 = 42칸 모두 `documentElement.scrollWidth − clientWidth = 0px`, 화면 밖 요소 0개, 콘솔 오류 0건 — 전체 표는 [`docs/phone-check.md`](phone-check.md).
- 1줄 계산기 예시 입력 상태(레고 59,000 vs 피셔프라이스 29,000) 폭 6종도 0px이며, 모든 폭에서 `h1 → 1줄 계산기 → 결과 배너 → 설명 → 측정표` 순서입니다.

## 6. 흔한 AI 디자인 미사용 체크리스트 (실측)

| 흔한 AI 디자인 | 이 사이트 | 근거 |
|---|---|---|
| 보라/파란 그라데이션 | **없음** | `styles.css`에 `gradient(` 0건 · 배경은 단색 `#F6F4EE` + 옅은 SVG 종이 결 |
| 이모지 아이콘 | **없음** | `dist/index.html`·`about/index.html` 컬러 이모지 0개 · 표시 기호는 ₩ ↗ ▾ ★ ☆ ✓ ① 같은 텍스트 문자만 |
| 둥근 글래스모피즘(반투명 blur) | **없음** | `backdrop` 0건 · `border-radius` 0이 아닌 선언 0건 |
| 빛나는 글로우 섀도 | **없음** | box-shadow는 `6px 6px 0 rgba(27,27,24,.08)` 같은 번짐 0 하드 섀도만 |
| 색 띠 카드·똑같은 카드 격자 | **대신 인쇄물 문법** | 1px 먹 보더, 점선 구분선(`#D5CFC0`), 영수증 티켓·도장(`transform: rotate(-1.2deg)`), 세일 레드 1색 |

자동 검사: `gradient(` 0건 · `backdrop` 0건 · 컬러 이모지 0개 · 0이 아닌 border-radius 0건.
