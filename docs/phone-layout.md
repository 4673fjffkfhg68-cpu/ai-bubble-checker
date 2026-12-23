# 휴대폰 화면 배치·디자인 토큰 실측 기록 (docs/phone-layout.md)

이 문서는 **가격 역전 계산기**(참가 번호 0506 · 구 제목 「장바구니 AI 거품 판독기」)의 화면 배치와 디자인 토큰을 폭 6종에서 어떻게 정하고 확인했는지 남긴 공개 기록입니다.
숫자는 모두 `scripts/style_probe.py`가 `getComputedStyle()`로 잰 실측값([`docs/design-evidence.md`](design-evidence.md))이고, 폭 6종 넘침 실측은 [`docs/phone-check.md`](phone-check.md), 태그·구조화 데이터 점검은 [`docs/seo-check.md`](seo-check.md)에 있습니다. 실제 화면은 `docs/screenshots/` 17장입니다.

## 1. 디자인 토큰 (이 서비스를 위해 정한 값 — 모두 실측)

### 1-1. 색 (HEX)

| 토큰 | HEX | 쓰는 곳 |
|---|---|---|
| 바탕 `--paper` | `#F6F4EE` | 오프화이트 종이 + 옅은 SVG 노이즈(종이 결). `html` background 실측 `#F6F4EE` |
| 패널 `--paper-2` | `#FCFAF4` | 판독 티켓·1줄 계산기 상자·발견 카드·계산기 상자 |
| 강조면 `--paper-3` | `#EFE9D8` | 표 머리·1위 행 |
| 먹색 `--ink` | `#1B1B18` | 본문·제목, 1px 보더 |
| 보조 `--ink-2` | `#56534A` | 라벨·설명 |
| 흐린 글자 `--ink-3` | `#837E70` | 각주·메타 |
| 점선 `--hair` / `--hair-2` | `#D5CFC0` / `#BDB6A5` | 점선 구분선 · placeholder |
| 세일 레드 `--red` | `#C83E2B` | 역전 판정·거품 주의 도장·링크 밑줄·h1 강조(`.fc-verdict--reversal` 좌측 띠) |
| 레드 틴트 `--red-tint` | `#F4E0DA` | 역전 강조 배경 |
| 검증 그린 `--green` | `#1D6B45` | 근거 있음·1위 유지(`.fc-verdict--keep` 좌측 띠) |
| 그린 틴트 `--green-tint` | `#DCE8DE` | 통과 강조 배경 |
| 입력칸 배경 | `#FFFDF8` | `.field` input 배경 실측 |

### 1-2. 글꼴 (px · 줄간격 · 자간)

| 요소 | 글꼴 | 1280px | 390px | 줄간격 | 자간 | 굵기 |
|---|---|---:|---:|---|---|---:|
| `body` 본문 | Pretendard | 16px | 16px | 1.62 (25.9px) | −0.011em (−0.2px) | 400 |
| `h1` 히어로 | Pretendard | 66.4px | 36.7px | 1.04 | −0.045em (−3px / −1.6px) | 800 |
| `.kicker` | Pretendard | 12px | 12px | 1.62 | 0.14em (1.7px) | 600 |
| `.hero-lead` 설명 | Pretendard | 17.3px | 16px | 1.68 | −0.011em | 400 |
| `#fc-p1` 1줄 계산 입력 | Pretendard | 20px | 17px | normal | −0.02em | 800 |
| `#fc-cat` 카테고리 선택 | Pretendard | 15px | 14px | 1.62 | −0.02em | 800 |
| `#fc-verdict` 결과 배너 | Pretendard | 18.9px | 15.5px | 1.42 | −0.03em | 800 |
| `.fc-tag` 배너 태그 | Pretendard | 11.5px | 11.5px | 1.42 | 0.06em | 600 |
| `.sec-head h2` 섹션 제목 | Pretendard | 41.6px | 26.4px | 1.16 | −0.04em | 800 |
| `.finding-title` 발견 제목 | Pretendard | 19.5px | 16.8px | 1.36 | −0.03em | 800 |
| `.finding-body` 발견 본문 | Pretendard | 13.5px | 13.5px | 1.65 | −0.011em | 400 |
| `.finding-figure b` 발견 숫자 | Pretendard | 49.6px | 35.2px | 1.00 | −0.05em | 800 |
| `.btn` 버튼 | Pretendard | 14px | 14px | 1.62 | −0.011em | 600 |

글꼴은 **Pretendard**(woff2 400·500·600·800) 자체 호스팅(`assets/fonts/`)이고, 숫자는 `font-variant-numeric: tabular-nums`입니다.

### 1-3. 폭 · 여백 · 테두리 · 그림자

| 요소 | 1280px | 390px | CSS 근거 |
|---|---|---|---|
| `.wrap` 컨테이너 | **1160px** | **356px** | `width: min(1160px, calc(100% − 48px))`; ≤430px `calc(100% − 34px)` → 320px에서 286px |
| `.fast-calc` 1줄 계산 상자 | 폭 980px · 높이 103px · padding `14px 16px 16px` | 폭 356px · 높이 183px · padding `12px 12px 14px` | 1px `#1B1B18` 보더 · 섀도 `6px 6px 0 rgba(27,27,24,.08)` · radius `0px` |
| `.fc-field` 입력칸 | 높이 46px (input 자체 44px) | 높이 48px (input 자체 46px) | 1px 먹 보더 · radius `0px` |
| `.fc-verdict` 결과 배너 | 폭 980px · padding `12px 14px` | 폭 356px · padding `10px 12px` | 1px 먹 보더 · 배지(`.fc-tag`) 배경색으로 판정 구분(한쪽 색 띠 없음) |
| `.ticket` 측정표 | 폭 456px · padding `22px 22px 18px` | 폭 356px · padding `16px 14px 14px` | 1px 먹 보더 · 섀도 `8px 8px 0 rgba(27,27,24,.1)` |
| `.finding` 발견 칼럼 | 상단 2px 먹 선 · padding `14px 0 0` (상자·섀도 없음) | 동일 | 인쇄물 칼럼 문법 · `.findings-grid` 2열 gap 30px 38px |
| `.inv-card` 가격표 카드 | 폭 280px · padding `14px 14px 12px` | 폭 356px · padding `14px 14px 12px` | 1px 먹 보더 · radius `0px` |

- `styles.css`의 `border-radius` 선언은 3건 모두 `0` — 전부 각진 인쇄물 스타일입니다.
- 히어로 좌우 2열: `.hero-grid` `1.18fr 0.82fr; gap: 48px` (≤980px 1열 · gap 30px) · `.findings-grid` 2열 gap 16px (≤980px 1열) · `.calc-grid` `0.94fr 1.06fr; gap: 30px`.

### 1-4. 최소 터치 타깃 (390px 실측)

- **주요 버튼·입력·선택 최소 높이 44px** — 입력칸 `#fc-p1`·`#fc-p3` 46px, 카테고리 선택 `#fc-cat` 48px, `.btn`·`.btn--small` 44px, `.qc-row input` 44px, `.tag` 44px, `.bm-pick` 44px.
- 문장 안 인라인 텍스트 링크(`linkbtn`·`f-src`·`f-cat` 등)는 밑줄 링크로 24~30px 높이며 버튼 테두리를 두지 않습니다.
- 모든 가격 입력칸 `inputmode="numeric"`, 선택 상자 `aria-label`, 판정 배너 `role="status" aria-live="polite"`.

### 1-5. 흔한 AI 디자인 미사용 체크리스트 (실측)

| 흔한 AI 디자인 | 이 사이트 | 근거 |
|---|---|---|
| 보라/파란 그라데이션 | **없음** | `styles.css`에 `gradient(` **0건** · 배경은 단색 `#F6F4EE` + 옅은 SVG 종이 결 |
| 이모지 아이콘 | **없음** | 159개 HTML의 컬러 이모지 **0개** · 표시 기호는 ₩ ↗ ▾ ★ ☆ ✓ ① 같은 텍스트 문자만 |
| 둥근 글래스모피즘(반투명 blur) | **없음** | `backdrop` **0건** · `border-radius` 0이 아닌 선언 **0건** |
| 빛나는 글로우 섀도 | **없음** | `box-shadow`는 `6px 6px 0 rgba(27,27,24,.08)` 같은 번짐 0 하드 섀도만 |
| 색 띠 카드·똑같은 카드 격자 | **대신 인쇄물 문법** | 1px 먹 보더, 점선 구분선 `#D5CFC0`, 영수증 티켓·도장(`rotate(-1.2deg)`), 세일 레드 1색 |

## 2. 브레이크포인트와 바뀌는 것

| 폭 | 레이아웃 |
|---:|---|
| **1280px** | `.wrap` 1160px. 히어로: h1 → **1줄 즉시 계산**(3칸 입력 + 결과 배너, 폭 980px) → 그 아래 2열(설명 · 측정표 티켓). **30초 가격 역전 계산기** 2열(입력 폼 · 역전 판정 상자). 이번 주 발견 카드 2열(05번 잃는 돈 표는 전체 폭 2열 목록). 가격표 카드 자동 채움(`minmax(258px, 1fr)` → 4열). 내 기록 패널 3열. 순위표 5열. |
| **980px 이하** | 히어로 2열 → 1열, 1줄 계산기 2열(카테고리 한 줄 + 가격 2칸), 계산기 2열 → 1열, 내 기록 3열 → 1열, 이번 주 발견 2열 → 1열, 05번 목록 1열. |
| **768px 이하** | 순위표가 5열 표 → **카드형 그리드 행**(`순위 · 브랜드 · 점수` / `지난주 · 가성비 질문`). 카테고리 레일 가로 스와이프(`scroll-snap`). 티커 3·4번째 항목 숨김. |
| **760px 이하** | 마스트헤드 2줄. 입력칸 46px·글자 18px, 선택 48px, 버튼·칩 44px로 키워 손가락으로 누르기 쉽게. |
| **430px 이하** | `.wrap = 100% − 34px`(356px → 320px에서 286px). `.rail-list` 좌우 여백을 −17px/17px로 다시 계산해 **음수 마진이 만드는 7px 가로 넘침 제거**. 가격표 카드 1열, `f-num` 전체 폭, 입력칸 17px, 히어로 h1 36.7px→32px, 1줄 계산기 라벨 줄바꿈 허용. |

## 3. 첫 화면의 정보 순서 (390px 기준, 위에서 아래로)

1. **티커**(출처: GenRank.com · 측정 주 2026-52 주 · week_start 2026-12-20) → **상태 줄** `마지막 수집: 2026-12-23 · 측정 주: 2026-52 주 · 방법론 v7.2` + 스냅샷 연결 상태 → 오류·지연 배너 자리
2. **마스트헤드** — 브랜드 `₩ 가격 역전 계산기 / AI 추천 1위가 밀리는 가격표`, 메뉴(30초 계산기 · 이번 주 발견 · 밀리는 가격표 · 카테고리 차례), 측정 주 도장
3. **히어로 첫 줄** — h1 `AI 추천 1위가 밀리는 가격표, 내 가격으로 30초` + 순간 문장 `내일 아이 생일 선물을 결제하기 전날 밤, 레고 59,000원 vs 피셔프라이스 29,000원을 붙여 보는 계산기`
4. **1줄 즉시 가격 역전 계산기** (긴 설명·측정표·카테고리 목록보다 **먼저**): 탭 ① 가격 역전 계산 / ② 내 예산 모드 → 카테고리 선택(48px) + 1위 가격 + 후보 가격(3위) → **결과 배너 바로 아래** (`#fc-verdict`: `가성비 역전` / `1위 유지` / `1위 단독 입력` — 손익분기·점수당 가격·잃는 돈) → **결과 배너 바로 아래 3버튼** `다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사`(45px, 간격 10px; 예산 모드 `#bud-verdict` 아래도 동일 `#bud-actions`) → `예시 채우기` 링크 → `다음 측정 주 2026-53 주(2026-12-27)에 다시 확인 — 내 판독 기록·찜·캘린더(.ics)` 링크
5. **설명 + 이번 주 측정표 티켓** (1줄 계산기 아래로 이동) → 버튼 3개(44px)
6. **30초 가격 역전 계산기** (2~5위 5개 가격 전체 비교): 카테고리 선택 → 1~5위 가격 입력 → `예시로 채우기` → 역전 판정 상자(손익분기 · 점수당 가격 · 이어서 할 일 3버튼)
7. **내 판독 기록 · 찜한 카테고리 · 다음 측정 주(2026-53 주, 2026-12-27)** — localStorage · `.ics` 버튼
8. **이번 주 발견** — 스냅샷에서 자동 계산한 카드 5장(05번 `AI 추천 1위를 그대로 믿으면 잃는 돈` 표는 전체 폭, 카테고리 12곳 × 1위/3위 점수·손익분기 %·잃는 돈(원) + 수치마다 GenRank.com 원본 링크)
9. **카테고리별 1위가 밀리는 가격표** — 12개 카테고리 카드
10. **카테고리 차례(레일)** → 12개 목록 → 기본 카테고리(장난감) 판독표

실측 y좌표(390px): `h1 374 → 1줄 계산 580 → 결과 배너 775 → 3버튼 10px 아래 → 설명 1109 → 측정표 1399`. 1280px: `h1 230 → 1줄 계산 474 → 결과 배너 590 → 설명·측정표 814`. ([`docs/phone-check.md`](phone-check.md) 「1줄 즉시 계산 상태」·「결과 배너 바로 아래 3버튼」 표)

카테고리 페이지(`/c/{key}/`)는 히어로 → **이번 주 발견(이 카테고리)** → 레일 → 한 줄 판정 → 3가지 체크 → 가격 대조 → 3~5위 대안 → 순위표 → 계산 방법 → 원본 연결 순서입니다.

## 4. 실측 요약 (390px · 320px)

| 항목 | 390px | 320px |
|---|---:|---:|
| `.wrap` 폭 | 356px | 286px |
| h1 | 36.7px | 32px |
| 섹션 h2 | 26.4px | 26.4px |
| 본문 | 16px | 16px |
| 1줄 계산 입력칸 | 46px | 46px |
| 카테고리 선택(select) | 48px | 48px |
| 주요 버튼 | 44px | 44px |
| 결과 배너 아래 3버튼 (`.fc-act`) | 45px | 45px |
| 가격 입력칸(`.qc-row`) | 44px | 44px |
| 가로 넘침(7페이지 × 6폭 = 42칸) | 0px | 0px |

## 5. 접근성·조작 배려

- 본문으로 건너뛰기 링크(`본문으로 건너뛰기`) — 평소엔 화면 밖, 포커스 시 나타남.
- 모든 가격 입력칸에 `inputmode="numeric"` · `aria-label`(예: `3위 피셔프라이스 제품 가격`), 선택 상자에 `aria-label="카테고리 선택"`.
- 판정 배너·기록·리마인더 문구는 `aria-live="polite"`/`role="status"`로 바뀐 내용을 읽어 줌. 찜 버튼은 `aria-pressed`로 켜짐/꺼짐 표시.
- 버튼·링크는 1px 먹 보더와 밑줄(세일 레드)로 구분하고, 색만으로 뜻을 전하지 않음(도장·`통과`/`확인` 칩 문구 동반).
- `prefers-reduced-motion: reduce`에서 부드러운 스크롤·전환을 끔.
- 키보드: 가격 입력칸에서 Enter → 포커스 빠짐(값 정리), 모든 조작은 `button`으로 키보드 도달 가능.

## 6. 오류·지연·빈 결과 화면

| 상태 | 화면 |
|---|---|
| 확인 중 | 상태 줄 `스냅샷 확인 중…` (배너 없음) |
| 3초 초과 | 상단 배너 `응답 늦음 — 응답이 늦습니다 — GenRank 스냅샷 확인이 3초 안에 끝나지 않았습니다…` + `다시 시도` 버튼 |
| 요청 실패 | 상단 배너 `요청 실패 — 데이터를 불러오지 못했습니다 — 네트워크 오류로…` + `다시 시도` 버튼 |
| 빈 결과 | 상단 배너 `빈 결과 — 스냅샷에 표시할 카테고리가 없습니다…` + `다시 시도` 버튼 |
| 가격 미입력 | 1줄 배너 `가격 입력 — 1위 가격을 넣으면 바로 계산됩니다…` · 판정 상자 `1위 가격을 넣으면 바로 계산됩니다` |
| 카테고리 순위 없음 | `빈 결과 — 이 카테고리에는 순위 데이터가 없습니다` |
| 복사 실패 | `복사가 막혔습니다. 화면에서 직접 선택해 복사해 주세요.` |

## 7. 재현 방법

```bash
cd projects/ai-bubble-checker
python3 scripts/build.py            # dist/ 재생성
python3 scripts/seo_check.py        # 태그·JSON-LD·sitemap·링크·키 점검 → docs/seo-check.md
# 이 환경의 Playwright Chromium은 시스템 라이브러리가 없어 LD_LIBRARY_PATH가 필요합니다
export LD_LIBRARY_PATH=/workspace/scratch/pw_libs/usr/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib/x86_64-linux-gnu:/workspace/scratch/pw_libs/lib
python3 scripts/layout_check.py     # 폭 6종 × 7페이지 + 1줄 계산 상태 → docs/phone-check.md
python3 scripts/style_probe.py      # 색·글꼴·여백·터치 타깃 실측 → docs/design-evidence.md
python3 scripts/make_shots.py       # docs/screenshots/*.png 23장
```

## 8. 공개 스크린샷 (`docs/screenshots/`, 23장 · 주요 추가분)

| 파일 | 내용 |
|---|---|
| `desktop-1280-home-hero.png` | 데스크톱 첫 화면 — h1 바로 아래 1줄 즉시 계산기 + 측정표보다 먼저 |
| `desktop-1280-home-fastcalc.png` | **1줄 즉시 계산 결과** — 레고 59,000 vs 피셔프라이스 29,000 → `가성비 역전` 배너 |
| `desktop-1280-home-actions.png` | **결과 배너 바로 아래 3버튼** — `저장됨 ✓` · `복사됨 ✓` · `내 판독 기록 1건` |
| `desktop-1280-home-cross.png` | **조건 대역전 발견 3선** (질문 조건 · 1순위 생존율 3.8% · 포함률↔순위 역전) |
| `desktop-1280-home-budget.png` | **내 예산 모드** — 배너 바로 아래 3버튼 + 손익분기 지도 |
| `desktop-1280-home-calculator.png` | **30초 가격 역전 계산기** — 2~5위 전체 비교 |
| `desktop-1280-home-records.png` | **내 판독 기록** 저장 + 다음 측정 주 리마인더 |
| `desktop-1280-home-findings.png` | **이번 주 발견** 카드 |
| `desktop-1280-home-loss-table.png` | **이번 주 발견 05 — 1위를 그대로 믿으면 잃는 돈(원)** 표 |
| `desktop-1280-home-inversion-table.png` | **카테고리별 1위가 밀리는 가격표** 12장 |
| `desktop-1280-category-toys-reversal.png` | 카테고리 페이지 가격 대조(가성비 역전) |
| `mobile-390-home.png` | 모바일 390×844 홈 첫 화면(1줄 계산기 첫 화면 안) |
| `mobile-390-fastcalc.png` | 모바일 **1줄 즉시 계산 결과** 배너 |
| `mobile-390-actions.png` | 모바일 **결과 배너 바로 아래 3버튼** — `저장됨 ✓` · `복사됨 ✓` |
| `mobile-390-cross.png` | 모바일 조건 대역전 발견 3선 |
| `mobile-390-budget.png` | 모바일 내 예산 모드 |
| `mobile-390-calculator.png` | 모바일 30초 계산기(입력 전) |
| `mobile-390-reversal.png` | 모바일 **가성비 역전 결과** — 손익분기 3위 43,161원 이하 · 점수당 330원 vs 491원 |
| `mobile-390-records.png` | 모바일 내 판독 기록 · 찜한 카테고리 · 다음 측정 주(.ics) |
| `mobile-390-findings.png` | 모바일 이번 주 발견 |
| `mobile-390-loss-table.png` | 모바일 **잃는 돈(원)** 표 |
| `mobile-390-inversion-table.png` | 모바일 카테고리별 1위가 밀리는 가격표 |
| `mobile-390-error-banner.png` | 모바일 요청 실패 배너 + 다시 시도 버튼 |
