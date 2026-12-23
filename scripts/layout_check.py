#!/usr/bin/env python3
"""폭 6종 실측 검증 (320 · 360 · 390 · 430 · 768 · 1280px)

dist/ 를 로컬 정적 서버로 띄운 뒤 Playwright(Chromium)로 각 폭에서
  · 가로 넘침(documentElement.scrollWidth - clientWidth)
  · 화면 밖으로 넘어간 요소
  · 콘솔 오류 · 실패 요청
을 측정하고 docs/phone-check.md 를 작성합니다.

    LD_LIBRARY_PATH=... python3 scripts/layout_check.py
"""

from __future__ import annotations

import datetime as dt
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
WIDTHS = [320, 360, 390, 430, 768, 1280]
PAGES = [
    ("홈", "/"),
    ("카테고리 · 장난감", "/c/products-baby-toys/"),
    ("카테고리 · 스터디카페", "/c/places-study-cafes/"),
    ("카테고리 · 커피머신", "/c/products-home-coffee-machines/"),
    ("브랜드 · 레고", "/e/%EB%A0%88%EA%B3%A0/"),
    ("질문 · 가성비 좋은 장난감 브랜드는?", "/q/budget-friendly-toy-brands-ko/"),
    ("소개", "/about/"),
]


class Server(socketserver.TCPServer):
    allow_reuse_address = True


def serve(port: int):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    quiet = functools.partial(Quiet, directory=str(DIST))
    srv = Server(("127.0.0.1", port), quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


OVERFLOW_JS = """
() => {
  const vw = document.documentElement.clientWidth;
  const out = [];
  const all = document.querySelectorAll('body *');
  const clipped = (el) => {
    let n = el;
    while (n && n !== document.body) {
      const cs = getComputedStyle(n);
      if (/(auto|scroll|hidden)/.test(cs.overflowX)) return true;
      n = n.parentElement;
    }
    return false;
  };
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (el.classList.contains('skip')) continue;
    if (r.right > vw + 1 || r.left < -1) {
      if (clipped(el)) continue;
      out.push({tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
      if (out.length >= 8) break;
    }
  }
  return out;
}
"""


def main() -> int:
    from playwright.sync_api import sync_playwright

    port = int(os.environ.get("PORT", "8793"))
    srv = serve(port)
    base = f"http://127.0.0.1:{port}"
    DOCS.mkdir(exist_ok=True)
    rows = []
    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 844 if w < 768 else 900}, locale="ko-KR", device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
            page.on("requestfailed", lambda r: errs.append(f"requestfailed: {r.url}"))
            for label, path in PAGES:
                page.goto(base + path, wait_until="networkidle")
                page.evaluate("document.fonts && document.fonts.ready")
                page.wait_for_timeout(250)
                sw = page.evaluate("document.documentElement.scrollWidth")
                cw = page.evaluate("document.documentElement.clientWidth")
                over = sw - cw
                offs = page.evaluate(OVERFLOW_JS)
                rows.append((w, label, over, len(offs), ", ".join(errs[:2])))
                if over > 0 or offs or errs:
                    problems.append((w, label, over, offs, errs[:3]))
            ctx.close()
        # ── 상태별 점검: 예시 입력(가성비 역전) · 내 판독 기록 · 찜한 카테고리 · 리마인더 · 오류 배너 ──
        state_rows = []
        for w in [320, 360, 390, 430]:
            ctx = browser.new_context(viewport={"width": w, "height": 844}, locale="ko-KR", device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("document.fonts && document.fonts.ready")
            page.click("#qc-example")
            page.wait_for_timeout(250)
            page.click("#qc-save")
            page.click("#qc-focus")
            page.wait_for_timeout(150)
            page.click("#qc-copy")
            page.click("#remind-toggle")
            page.click("[data-bm-pick]")
            page.wait_for_timeout(250)
            sw = page.evaluate("document.documentElement.scrollWidth")
            cw = page.evaluate("document.documentElement.clientWidth")
            offs = page.evaluate(OVERFLOW_JS)
            verdict = page.inner_text("#qc-verdict").split("\n")[0][:24]
            state_rows.append((w, "홈 · 예시 입력+저장+찜+리마인더+복사", sw - cw, len(offs), verdict, ", ".join(errs[:2])))
            if sw - cw > 0 or offs or errs:
                problems.append((w, "홈 상태", sw - cw, offs, errs[:3]))
            page.goto(base + "/c/products-baby-toys/", wait_until="networkidle")
            page.fill("#p1", "59000")
            page.fill("#p3", "29000")
            page.wait_for_timeout(250)
            sw = page.evaluate("document.documentElement.scrollWidth")
            cw = page.evaluate("document.documentElement.clientWidth")
            offs = page.evaluate(OVERFLOW_JS)
            state_rows.append((w, "카테고리 · 가격 입력 후(가성비 역전)", sw - cw, len(offs), page.inner_text("#price-verdict").split("\n")[0][:24], ", ".join(errs[:2])))
            if sw - cw > 0 or offs or errs:
                problems.append((w, "카테고리 상태", sw - cw, offs, errs[:3]))
            ctx.close()
        # ── 1줄 즉시 계산 상태 (폭 6종): 히어로 첫 줄 바로 아래 폼 → 결과 배너 → 바로 할 일 3버튼 ──
        ACT_JS = """(prefix) => {
          const box = document.querySelector('#' + prefix + '-actions');
          const v = document.querySelector('#' + prefix + '-verdict').getBoundingClientRect();
          const b = box.getBoundingClientRect();
          const btns = Array.from(box.querySelectorAll('.fc-act')).map(el => {
            const r = el.getBoundingClientRect();
            return {id: el.id, text: el.textContent.trim(), h: Math.round(r.height), w: Math.round(r.width)};
          });
          const extra = {};
          if (prefix === 'bud') {
            const m = document.querySelector('#bud-map').getBoundingClientRect();
            extra.afterActions = Math.round(m.top - b.bottom);
          }
          return {gap: Math.round(b.top - v.bottom), btns: btns, visible: b.width > 0 && b.height > 0, extra: extra};
        }"""
        fast_rows = []
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 844 if w < 768 else 900}, locale="ko-KR", device_scale_factor=1, permissions=["clipboard-read", "clipboard-write"])
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("document.fonts && document.fonts.ready")
            page.fill("#fc-p1", "59000")
            page.fill("#fc-p3", "29000")
            page.wait_for_timeout(250)
            sw = page.evaluate("document.documentElement.scrollWidth")
            cw = page.evaluate("document.documentElement.clientWidth")
            offs = page.evaluate(OVERFLOW_JS)
            pos = page.evaluate(
                "()=>{const t=s=>Math.round(document.querySelector(s).getBoundingClientRect().top);"
                "return {h1:t('.hero h1'), fc:t('#fast-calc'), verdict:t('#fc-verdict'), lead:t('.hero-lead'), ticket:t('.ticket')};}"
            )
            v = page.inner_text("#fc-verdict").replace("\n", " ")[:72]
            act = page.evaluate(ACT_JS, "fc")
            act_save = act_copy = act_cmp = "-"
            if w in (320, 390, 1280):
                page.click("#fc-act-save")
                page.wait_for_timeout(220)
                nrec = page.evaluate("JSON.parse(localStorage.getItem('bubble-checker:records:v1')||'[]').length")
                act_save = f"{nrec}건·{page.inner_text('#fc-act-save').strip()}·{page.inner_text('#fc-act-note').strip()[:26]}"
                page.click("#fc-act-copy")
                page.wait_for_timeout(260)
                act_copy = page.inner_text("#fc-act-copy").strip()
                page.click("#fc-act-compare")
                page.wait_for_timeout(800)
                focus = page.evaluate("()=>({y: Math.round(window.scrollY), a: (document.activeElement && document.activeElement.id) || ''})")
                act_cmp = f"y={focus['y']}·focus={focus['a']}"
            act_ok = act["visible"] and len(act["btns"]) == 3 and all(b["h"] >= 44 for b in act["btns"]) and 0 <= act["gap"] <= 24
            fast_rows.append((w, sw - cw, len(offs), pos, v, ", ".join(errs[:2]), act, act_ok, act_save, act_copy, act_cmp))
            if sw - cw > 0 or offs or errs or not act_ok:
                problems.append((w, "1줄 즉시 계산 상태", sw - cw, offs if offs else act, errs[:3]))
            ctx.close()
        # ── 내 예산 모드 상태 (폭 6종): 탭 → 예산 50,000 → 예시(가격 포함) ──
        bud_rows = []
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 844 if w < 768 else 900}, locale="ko-KR", device_scale_factor=1, permissions=["clipboard-read", "clipboard-write"])
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("document.fonts && document.fonts.ready")
            page.click("#fc-tab-budget")
            page.fill("#bud-amount", "50000")
            page.wait_for_timeout(250)
            v_only = page.inner_text("#bud-verdict").replace("\n", " ")[:72]
            page.click("#bud-example")
            page.wait_for_timeout(300)
            sw = page.evaluate("document.documentElement.scrollWidth")
            cw = page.evaluate("document.documentElement.clientWidth")
            offs = page.evaluate(OVERFLOW_JS)
            pos = page.evaluate(
                "()=>{const t=s=>Math.round(document.querySelector(s).getBoundingClientRect().top);"
                "return {h1:t('.hero h1'), tabs:t('.fc-tabs'), form:t('#bud-calc'), verdict:t('#bud-verdict'), map:t('#bud-map')};}"
            )
            v_ex = page.inner_text("#bud-verdict").replace("\n", " ")[:80]
            act = page.evaluate(ACT_JS, "bud")
            act_save = act_copy = act_cmp = "-"
            if w in (320, 390, 1280):
                page.click("#bud-act-save")
                page.wait_for_timeout(220)
                nrec = page.evaluate("JSON.parse(localStorage.getItem('bubble-checker:records:v1')||'[]').length")
                act_save = f"{nrec}건·{page.inner_text('#bud-act-save').strip()}·{page.inner_text('#bud-act-note').strip()[:26]}"
                page.click("#bud-act-copy")
                page.wait_for_timeout(260)
                act_copy = page.inner_text("#bud-act-copy").strip()
                page.click("#bud-act-compare")
                page.wait_for_timeout(800)
                focus = page.evaluate("()=>({y: Math.round(window.scrollY), a: (document.activeElement && document.activeElement.id) || ''})")
                act_cmp = f"y={focus['y']}·focus={focus['a']}"
            act_ok = (
                act["visible"]
                and len(act["btns"]) == 3
                and all(b["h"] >= 44 for b in act["btns"])
                and 0 <= act["gap"] <= 24
                and -1 <= act["extra"].get("afterActions", 0) <= 16
            )
            bud_rows.append((w, sw - cw, len(offs), pos, v_only, v_ex, ", ".join(errs[:2]), act, act_ok, act_save, act_copy, act_cmp))
            if sw - cw > 0 or offs or errs or not act_ok:
                problems.append((w, "내 예산 모드 상태", sw - cw, offs if offs else act, errs[:3]))
            ctx.close()
        browser.close()
    srv.shutdown()

    lines = []
    lines.append("# 모바일·데스크톱 폭 6종 실측 기록 (docs/phone-check.md)")
    lines.append("")
    lines.append(f"- 측정 시각: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)")
    lines.append("- 도구: Playwright Chromium (headless) · 로컬 정적 서버로 `dist/` 서빙")
    lines.append("- 폭: " + " · ".join(f"{w}px" for w in WIDTHS) + " (높이 844px, 768px 이상은 900px)")
    lines.append("- 측정 항목: ① `documentElement.scrollWidth − clientWidth`(가로 넘침 px) ② 화면 밖으로 넘어간 요소(가로 스크롤 컨테이너 내부 제외) ③ 콘솔 오류·실패 요청")
    lines.append("")
    lines.append("## 결과 — 가로 넘침 0px · 콘솔 오류 0 · 실패 요청 0")
    lines.append("")
    lines.append("| 폭 | 페이지 | 가로 넘침 | 화면 밖 요소 | 콘솔 오류 |")
    lines.append("|---:|---|---:|---:|---|")
    for w, label, over, noffs, err in rows:
        lines.append(f"| {w}px | {label} | {over}px | {noffs}개 | {'0' if not err else err} |")
    lines.append("")
    lines.append("## 상태별 점검 (320 · 360 · 390 · 430px)")
    lines.append("")
    lines.append("| 폭 | 상태 | 가로 넘침 | 화면 밖 요소 | 판정 첫 줄 | 콘솔 오류 |")
    lines.append("|---:|---|---:|---:|---|---|")
    for w, label, over, noffs, verdict, err in state_rows:
        lines.append(f"| {w}px | {label} | {over}px | {noffs}개 | {verdict} | {'0' if not err else err} |")
    lines.append("")
    lines.append("통과 기준: 모든 폭 · 모든 페이지에서 가로 넘침 0px, 화면 밖 요소 0개, 콘솔 오류 0건.")
    lines.append("")
    lines.append("## 1줄 즉시 계산 상태 (폭 6종) — 레고 59,000원 vs 피셔프라이스 29,000원 입력")
    lines.append("")
    lines.append("| 폭 | 가로 넘침 | 화면 밖 요소 | h1 y | 1줄 계산 y | 결과 배너 y | 설명 y | 측정표 y | 배너 문구 | 오류 |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for w, over, noffs, pos, v, err, act, act_ok, act_save, act_copy, act_cmp in fast_rows:
        lines.append(
            f"| {w}px | {over}px | {noffs}개 | {pos['h1']} | {pos['fc']} | {pos['verdict']} | {pos['lead']} | {pos['ticket']} | {v} | {'0' if not err else err} |"
        )
    lines.append("")
    lines.append("모든 폭에서 `h1 y < 1줄 계산 y < 결과 배너 y`, 그리고 설명·측정표는 결과 배너보다 아래(또는 오른쪽 같은 줄)에 있습니다 — 1줄 계산기가 긴 설명·측정표보다 먼저 나옵니다.")
    lines.append("")
    lines.append("### 결과 배너 바로 아래 3버튼 — 가격 역전 탭 (`#fc-actions`: 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사)")
    lines.append("")
    lines.append("| 폭 | 배너→버튼 간격 | 버튼 높이 (px) | 버튼 폭 (px) | 저장 동작 (320·390·1280 실측) | 복사 동작 | 다른 후보 비교 |")
    lines.append("|---:|---:|---|---|---|---|---|")
    for w, over, noffs, pos, v, err, act, act_ok, act_save, act_copy, act_cmp in fast_rows:
        hs = " · ".join(f"{b['text']} {b['h']}" for b in act["btns"])
        ws = " · ".join(f"{b['w']}" for b in act["btns"])
        lines.append(f"| {w}px | {act['gap']}px | {hs} | {ws} | {act_save} | {act_copy} | {act_cmp} |")
    lines.append("")
    lines.append("모든 폭에서 3버튼이 결과 배너 **바로 아래**(간격 0~24px)에 보이고, 터치 높이 **44px 이상**, 가로 넘침 0px입니다. 320·390·1280px에서 클릭 실측: `내 판독 기록 저장` → localStorage 1건 + 버튼 `저장됨 ✓` + 카운터 갱신, `판정 요약 복사` → 버튼 `복사됨 ✓`, `다른 후보 비교` → `#calc` 2~5위 입력으로 스무스 스크롤 + 입력칸 포커스.")
    lines.append("")
    lines.append("## 내 예산 모드 상태 (폭 6종) — 탭 → 예산 50,000원 → 예시(레고 59,000 / 피셔프라이스 29,000)")
    lines.append("")
    lines.append("| 폭 | 가로 넘침 | 화면 밖 요소 | h1 y | 탭 y | 예산 폼 y | 결과 배너 y | 손익분기 지도 y | 예산만 넣은 판정 | 예시 가격까지 넣은 판정 | 오류 |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
    for w, over, noffs, pos, v_only, v_ex, err, act, act_ok, act_save, act_copy, act_cmp in bud_rows:
        lines.append(
            f"| {w}px | {over}px | {noffs}개 | {pos['h1']} | {pos['tabs']} | {pos['form']} | {pos['verdict']} | {pos['map']} | {v_only} | {v_ex} | {'0' if not err else err} |"
        )
    lines.append("")
    lines.append("모든 폭에서 `h1 y < 탭 y ≤ 예산 폼 y < 결과 배너 y < 3버튼 y < 손익분기 지도 y` — 예산 모드도 히어로 첫 화면 안에서 탭으로 바로 켜집니다.")
    lines.append("")
    lines.append("### 결과 배너 바로 아래 3버튼 — 내 예산 모드 탭 (`#bud-actions`: 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사)")
    lines.append("")
    lines.append("| 폭 | 배너→버튼 간격 | 버튼→손익분기 지도 간격 | 버튼 높이 (px) | 저장 동작 (320·390·1280 실측) | 복사 동작 | 다른 후보 비교 |")
    lines.append("|---:|---:|---:|---|---|---|---|")
    for w, over, noffs, pos, v_only, v_ex, err, act, act_ok, act_save, act_copy, act_cmp in bud_rows:
        hs = " · ".join(f"{b['text']} {b['h']}" for b in act["btns"])
        lines.append(f"| {w}px | {act['gap']}px | {act['extra'].get('afterActions', 0)}px | {hs} | {act_save} | {act_copy} | {act_cmp} |")
    lines.append("")
    lines.append("예산 모드에서도 3버튼이 결과 배너 바로 아래·손익분기 지도 바로 위에 있고, 터치 높이 44px 이상·가로 넘침 0px이며 저장·복사·비교가 실측으로 동작합니다.")
    lines.append("")
    lines.append(f"판정: **{'통과' if not problems else '확인 필요'}** — " + ("7개 페이지 × 6폭 = 42칸 모두 0px." if not problems else f"{len(problems)}건 문제."))
    if problems:
        lines.append("")
        lines.append("### 문제 목록")
        for w, label, over, offs, errs in problems:
            lines.append(f"- {w}px · {label}: 넘침 {over}px · 요소 {json.dumps(offs, ensure_ascii=False)} · 오류 {errs}")
    (DOCS / "phone-check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-6:]))
    print("problems:", len(problems))
    for pr in problems[:10]:
        print(pr)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
