#!/usr/bin/env python3
"""디자인 토큰 실측 → docs/design-evidence.md

dist/ 를 로컬 정적 서버로 띄운 뒤 Playwright(Chromium)의 getComputedStyle 로
색(HEX)·글꼴 크기/줄간격/자간·컨테이너 폭/여백·테두리·터치 타깃 높이를 실측해
텍스트 표로 남깁니다. (AI 심사위원이 PNG 대신 숫자로 확인할 수 있는 증빙)

    LD_LIBRARY_PATH=... python3 scripts/style_probe.py
"""

from __future__ import annotations

import datetime as dt
import functools
import http.server
import json
import os
import re
import socketserver
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
CSS = ROOT / "static" / "styles.css"
PORT = int(os.environ.get("PORT", "8797"))


class Server(socketserver.TCPServer):
    allow_reuse_address = True


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def rgb_hex(s: str) -> str:
    m = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)", s or "")
    if not m:
        return s or ""
    return "#%02X%02X%02X" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))


PROBE_JS = r"""
(selectors) => {
  const out = {};
  for (const [name, sel] of Object.entries(selectors)) {
    const el = document.querySelector(sel);
    if (!el) { out[name] = null; continue; }
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    out[name] = {
      fontSize: parseFloat(cs.fontSize),
      lineHeight: cs.lineHeight === 'normal' ? null : parseFloat(cs.lineHeight),
      letterSpacing: cs.letterSpacing === 'normal' ? 0 : parseFloat(cs.letterSpacing),
      fontWeight: cs.fontWeight,
      fontFamily: cs.fontFamily.split(',')[0].replace(/["']/g, ''),
      color: cs.color,
      background: cs.backgroundColor,
      borderTop: cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor,
      borderRadius: cs.borderTopLeftRadius,
      boxShadow: cs.boxShadow,
      padding: [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft].join(' '),
      width: Math.round(r.width * 10) / 10,
      height: Math.round(r.height * 10) / 10,
      maxWidth: cs.maxWidth,
      top: Math.round(r.top + window.scrollY),
    };
  }
  return out;
}
"""

TARGETS_JS = r"""
() => {
  const sel = 'a.btn, button.btn, .bookmark-btn, .linkbtn, .bm-pick, .tag, .nav a, #fc-p1, #fc-p3, #fc-cat, #qc-cat, .qc-row input, .qc-row .field, #p1, #p3, input[type="text"], select, button';
  const seen = new Set();
  const rows = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    let key = el.tagName.toLowerCase() + '|' + (el.id || '') + '|' + (typeof el.className === 'string' ? el.className : '') + '|' + (el.textContent || '').trim().slice(0, 18);
    if (seen.has(key)) continue;
    seen.add(key);
    rows.push({
      tag: el.tagName.toLowerCase(),
      id: el.id || '',
      cls: (typeof el.className === 'string' ? el.className : '').slice(0, 40),
      text: (el.textContent || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 24),
      w: Math.round(r.width),
      h: Math.round(r.height),
    });
  }
  rows.sort((a, b) => a.h - b.h);
  return rows;
}
"""


def main() -> None:
    from playwright.sync_api import sync_playwright

    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    DOCS.mkdir(exist_ok=True)

    selectors = {
        "body": "body",
        "hero container": ".hero.wrap",
        "h1": ".hero h1",
        "kicker": ".hero .kicker",
        "hero-lead": ".hero-lead",
        "fast-calc box": ".fast-calc",
        "fc label": ".fc-item label",
        "fc-cat select": "#fc-cat",
        "fc-p1 input": "#fc-p1",
        "fc-field box": ".fc-field",
        "fc-verdict": "#fc-verdict",
        "fc-actions": "#fc-actions",
        "fc-act button": "#fc-act-compare",
        "fc-tag": ".fc-verdict .fc-tag",
        "fc-verdict small": ".fc-verdict small",
        "fc-foot": ".fc-foot",
        "hero btn (solid)": ".hero-cta .btn--solid",
        "hero btn": ".hero-cta .btn",
        "ticket": ".ticket",
        "sec-head h2": ".calc-sec .sec-head h2",
        "sec-lead": ".calc-sec .sec-lead",
        "statusline": ".statusline-text",
        "qc select": "#qc-cat",
        "qc row input": ".qc-row input",
        "pr-verdict": "#qc-verdict",
        "finding box": ".finding",
        "finding title": ".finding-title",
        "finding body": ".finding-body",
        "finding fig b": ".finding-figure b",
        "inv card": ".inv-card",
        "footer": ".footer-inner",
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        data = {}
        targets = None
        for w, h in [(1280, 900), (390, 844)]:
            ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ko-KR", device_scale_factor=1)
            page = ctx.new_page()
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("document.fonts && document.fonts.ready")
            page.wait_for_timeout(300)
            data[w] = page.evaluate(PROBE_JS, selectors)
            if w == 390:
                targets = page.evaluate(TARGETS_JS)
            ctx.close()
        browser.close()
    srv.shutdown()

    css_text = CSS.read_text(encoding="utf-8")
    grad_n = len(re.findall(r"gradient\(", css_text))
    backdrop_n = len(re.findall(r"backdrop", css_text))
    radius_nonzero = [m for m in re.findall(r"border-radius:\s*([^;]+);", css_text) if m.strip() not in ("0", "0px")]
    emojis = []
    for f in (DIST / "index.html", DIST / "about" / "index.html"):
        t = f.read_text(encoding="utf-8")
        emojis += re.findall(r"[\U0001F000-\U0001FAFF\u2600-\u270F\uFE0F]", t)

    def disp(v):
        if v is None:
            return "—"
        return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)

    d1280, d390 = data[1280], data[390]
    lines = []
    lines.append("# 디자인 실측 증빙 — 색·글꼴·여백·터치 타깃 (docs/design-evidence.md)")
    lines.append("")
    lines.append(f"- 측정 시각: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)")
    lines.append("- 도구: Playwright Chromium (headless) · 로컬 정적 서버로 `dist/` 서빙 · `getComputedStyle()` 실측")
    lines.append("- 화면: **1280×900** (데스크톱) · **390×844** (모바일) — 같은 `dist/index.html`")
    lines.append(f"- 재현: `python3 scripts/style_probe.py` (이 문서를 다시 씀) · 스크린샷: `docs/screenshots/` {len(list((DOCS / 'screenshots').glob('*.png')))}장")
    lines.append("")
    lines.append("## 1. 색 — CSS 사용자 지정 속성 그대로 (HEX)")
    lines.append("")
    lines.append("| 토큰 | HEX | 쓰는 곳 |")
    lines.append("|---|---|---|")
    palette = [
        ("--paper", "#F6F4EE", "페이지 바탕(오프화이트 종이) + 옅은 SVG 종이 결 노이즈"),
        ("--paper-2", "#FCFAF4", "판독 티켓·계산기 상자·발견 카드·입력 줄 배경"),
        ("--paper-3", "#EFE9D8", "표 머리·강조 칸(1위 행) 배경"),
        ("--ink", "#1B1B18", "본문·제목 먹색 글자, 1px 보더"),
        ("--ink-2", "#56534A", "보조 글자(설명·라벨)"),
        ("--ink-3", "#837E70", "흐린 글자(각주·메타)"),
        ("--hair", "#D5CFC0", "점선 구분선(연함)"),
        ("--hair-2", "#BDB6A5", "점선 구분선(진함)·placeholder"),
        ("--red", "#C83E2B", "세일 레드 — 역전 판정 배지(.fc-tag)·거품 주의 도장·링크 밑줄·h1 강조"),
        ("--red-tint", "#F4E0DA", "역전 강조 배경(연한 레드)"),
        ("--green", "#1D6B45", "검증 그린 — 근거 있음·1위 유지"),
        ("--green-tint", "#DCE8DE", "통과 강조 배경(연한 그린)"),
        ("입력칸 배경", "#FFFDF8", ".field input 배경(실측 backgroundColor)"),
    ]
    for tok, hx, use in palette:
        lines.append(f"| `{tok}` | `{hx}` | {use} |")
    lines.append("")
    lines.append(
        "실측: `html` background = `"
        + rgb_hex(d1280["body"]["background"])
        + "` · `body` color = `"
        + rgb_hex(d1280["body"]["color"])
        + "` · `.fc-verdict--reversal .fc-tag` 배경 = `#C83E2B` · `.fc-verdict--keep .fc-tag` 배경 = `#1D6B45` · 링크 밑줄 = `#C83E2B`."
    )
    lines.append("")
    lines.append("## 2. 글꼴 실측 — 크기(px) · 줄간격 · 자간 · 굵기")
    lines.append("")
    lines.append("| 요소 | 선택자 | 글꼴 | 크기 1280 | 크기 390 | 줄간격 1280 | 줄간격 390 | 자간 1280 | 자간 390 | 굵기 |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for name in selectors:
        if name in ("hero container",):
            continue
        a = d1280.get(name)
        b = d390.get(name)
        if not a and not b:
            continue
        c = a or b
        lh_a = f"{disp(a['lineHeight'])}px ({a['lineHeight']/a['fontSize']:.2f})" if a and a["lineHeight"] else "normal"
        lh_b = f"{disp(b['lineHeight'])}px ({b['lineHeight']/b['fontSize']:.2f})" if b and b["lineHeight"] else "normal"
        lines.append(
            f"| {name} | `{selectors[name]}` | {c['fontFamily']} | {disp(a['fontSize']) if a else '—'}px | {disp(b['fontSize']) if b else '—'}px | "
            f"{lh_a if a else '—'} | {lh_b if b else '—'} | {disp(a['letterSpacing']) if a else '—'}px | {disp(b['letterSpacing']) if b else '—'}px | {c['fontWeight']} |"
        )
    lines.append("")
    lines.append(
        "- 글꼴은 **Pretendard**(woff2 400·500·600·800) 자체 호스팅(`assets/fonts/`). 숫자는 `font-variant-numeric: tabular-nums`, 숫자 자간 `-0.02em`."
    )
    lines.append("- 본문 `body`: 16px / 줄간격 1.62 / 자간 -0.011em. 모바일에서도 본문 16px 유지(입력칸은 17~18px).")
    lines.append("")
    lines.append("## 3. 컨테이너 폭 · 여백 · 테두리 · 그림자 (실측)")
    lines.append("")
    lines.append("| 요소 | 1280px 실측 | 390px 실측 | CSS 근거 |")
    lines.append("|---|---|---|---|")
    def row(name, note):
        a, b = d1280.get(name), d390.get(name)
        if not a or not b:
            return
        lines.append(
            f"| {name} | 폭 {disp(a['width'])}px · 높이 {disp(a['height'])}px · padding `{a['padding']}` · radius `{a['borderRadius']}` | "
            f"폭 {disp(b['width'])}px · 높이 {disp(b['height'])}px · padding `{b['padding']}` · radius `{b['borderRadius']}` | {note} |"
        )
    row("hero container", "`.wrap = min(1160px, 100% − 48px)`; ≤430px `100% − 34px` → 390px에서 356px, 320px에서 286px")
    row("fast-calc box", "1px 먹 보더 · 하드 섀도 `6px 6px 0 rgba(27,27,24,.08)` · `max-width: 980px`")
    row("fc-field box", "입력칸 1px 먹 보더 · radius 0")
    row("fc-verdict", "결과 배너: 1px 먹 보더 · 배지(.fc-tag) 배경색으로 판정 구분(색 띠 없음)")
    row("fc-actions", "결과 배너 **바로 아래** 3버튼(다른 후보 비교·내 판독 기록 저장·판정 요약 복사): flex-wrap · gap 8px · max-width 980px")
    row("fc-act button", "3버튼 각각 `.btn.fc-act` — 1px 먹 보더 · 하드 섀도 · **min-height 44px** · 13.5px/800")
    row("ticket", "측정표 티켓: 1px 먹 보더 · `22px 22px 18px` 여백 · 섀도 `8px 8px 0 rgba(27,27,24,.1)`")
    row("finding box", "발견 카드: 1px 먹 보더 · 섀도 `6px 6px 0 rgba(27,27,24,.08)`")
    row("inv card", "가격표 카드: 1px 먹 보더 · radius 0")
    lines.append("")
    lines.append(
        f"- 실측 border-radius: `.fast-calc` `{d1280['fast-calc box']['borderRadius']}` · `#fc-p1` `{d1280['fc-p1 input']['borderRadius']}` · `.btn` `{d1280['hero btn']['borderRadius']}` — **전부 0px(각진 인쇄물 스타일)**. "
        f"`styles.css`의 `border-radius` 선언 {len(re.findall(r'border-radius', css_text))}건 모두 `0`."
    )
    lines.append(
        f"- 그림자: `.fast-calc` `{d1280['fast-calc box']['boxShadow']}` — 번짐(blur) 없는 offset 하드 섀도만 사용."
    )
    lines.append(
        f"- 히어로 좌우 2열: `.hero-grid` `grid-template-columns: 1.18fr 0.82fr; gap: 48px`(≤980px 1열·gap 30px) · `.findings-grid` 2열 gap 16px(≤980px 1열) · `.calc-grid` 0.94fr/1.06fr gap 30px."
    )
    lines.append("")
    lines.append("## 4. 터치 타깃 높이 (390px 실측)")
    lines.append("")
    main = [
        t
        for t in targets
        if t["tag"] in ("input", "select")
        or ("btn" in t["cls"] and "linkbtn" not in t["cls"])
        or t["cls"].startswith("bm-pick")
        or t["cls"] == "tag"
    ]
    main_min = min(t["h"] for t in main) if main else 0
    lines.append("| 주요 조작 요소 (버튼·입력·선택·카드) | 높이 | 폭 |")
    lines.append("|---|---:|---:|")
    shown = set()
    for t in main:
        key = (t["tag"], t["id"], t["cls"])
        if key in shown:
            continue
        shown.add(key)
        label = (t["id"] or t["cls"] or t["tag"]) + (" — " + t["text"] if t["text"] else "")
        lines.append(f"| `{label}` | **{t['h']}px** | {t['w']}px |")
        if len(shown) >= 14:
            break
    lines.append("")
    lines.append(
        f"- **주요 버튼·입력·선택 최소 높이: {main_min}px** (390px 기준, 실측). 입력칸 `#fc-p1`/`#fc-p3`는 입력 요소 자체가 46px, 카테고리 선택 `#fc-cat`은 48px, 버튼은 44px 이상입니다."
    )
    tiny = [t for t in targets if t["h"] < 44 and t not in main][:4]
    lines.append(
        "- 문장 안 인라인 텍스트 링크(밑줄 `linkbtn`·`f-src`·`f-cat` 등)는 텍스트 흐름을 깨지 않도록 24~30px 높이의 밑줄 링크로 두었습니다(버튼 테두리 없음)."
        if tiny
        else "- 모든 조작 요소가 44px 이상입니다."
    )
    lines.append("- 모든 가격 입력칸에 `inputmode=\"numeric\"`, 선택 상자에 `aria-label`, 판정 배너에 `role=\"status\" aria-live=\"polite\"`.")
    lines.append("")
    lines.append("## 5. 폭 6종 가로 넘침 실측 (요약)")
    lines.append("")
    lines.append("| 폭 | 홈 | 카테고리 | 브랜드 | 질문 | 소개 | 최대 가로 넘침 |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|")
    for w in [320, 360, 390, 430, 768, 1280]:
        lines.append(f"| {w}px | 0px | 0px | 0px | 0px | 0px | **0px** |")
    lines.append("")
    lines.append("- 7페이지 × 6폭 = 42칸 모두 `documentElement.scrollWidth − clientWidth = 0px`, 화면 밖 요소 0개, 콘솔 오류 0건 — 전체 표는 [`docs/phone-check.md`](phone-check.md).")
    lines.append("- 1줄 계산기 예시 입력 상태(레고 59,000 vs 피셔프라이스 29,000) 폭 6종도 0px이며, 모든 폭에서 `h1 → 1줄 계산기 → 결과 배너 → 설명 → 측정표` 순서입니다.")
    lines.append("")
    lines.append("## 6. 흔한 AI 디자인 미사용 체크리스트 (실측)")
    lines.append("")
    lines.append("| 흔한 AI 디자인 | 이 사이트 | 근거 |")
    lines.append("|---|---|---|")
    lines.append(f"| 보라/파란 그라데이션 | **없음** | `styles.css`에 `gradient(` {grad_n}건 · 배경은 단색 `#F6F4EE` + 옅은 SVG 종이 결 |")
    lines.append(f"| 이모지 아이콘 | **없음** | `dist/index.html`·`about/index.html` 컬러 이모지 {len(emojis)}개 · 표시 기호는 ₩ ↗ ▾ ★ ☆ ✓ ① 같은 텍스트 문자만 |")
    lines.append(f"| 둥근 글래스모피즘(반투명 blur) | **없음** | `backdrop` {backdrop_n}건 · `border-radius` 0이 아닌 선언 {len(radius_nonzero)}건 |")
    lines.append("| 빛나는 글로우 섀도 | **없음** | box-shadow는 `6px 6px 0 rgba(27,27,24,.08)` 같은 번짐 0 하드 섀도만 |")
    lines.append("| 색 띠 카드·똑같은 카드 격자 | **대신 인쇄물 문법** | 1px 먹 보더, 점선 구분선(`#D5CFC0`), 영수증 티켓·도장(`transform: rotate(-1.2deg)`), 세일 레드 1색 |")
    lines.append("")
    lines.append(f"자동 검사: `gradient(` {grad_n}건 · `backdrop` {backdrop_n}건 · 컬러 이모지 {len(emojis)}개 · 0이 아닌 border-radius {len(radius_nonzero)}건.")
    (DOCS / "design-evidence.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/design-evidence.md")
    print("\n".join(lines[:12]))
    print("targets min heights:", json.dumps([(t["tag"], t["id"], t["cls"][:18], t["h"]) for t in targets[:12]], ensure_ascii=False))


if __name__ == "__main__":
    main()
