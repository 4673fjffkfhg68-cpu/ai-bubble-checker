#!/usr/bin/env python3
"""docs/screenshots/ 증빙 스크린샷 생성 (README에 삽입하는 공개 자료)

dist/ 를 로컬 정적 서버로 띄운 뒤 Playwright(Chromium)로
데스크톱 1280×900 · 모바일 390×844(DPR 2) 화면을 실제로 조작해 찍습니다.

    LD_LIBRARY_PATH=... python3 scripts/make_shots.py
"""

from __future__ import annotations

import functools
import http.server
import os
import socketserver
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
OUT = ROOT / "docs" / "screenshots"
PORT = int(os.environ.get("PORT", "8795"))


class Server(socketserver.TCPServer):
    allow_reuse_address = True


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def scroll_to(page, selector, offset=-8):
    page.evaluate(
        "([sel, off])=>{const el=document.querySelector(sel); if(!el) return; window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY + off, behavior:'instant'});}",
        [selector, offset],
    )
    page.wait_for_timeout(300)


def main() -> None:
    from playwright.sync_api import sync_playwright

    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    OUT.mkdir(parents=True, exist_ok=True)
    made = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ── 데스크톱 1280×900 ──
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("document.fonts && document.fonts.ready")
        page.wait_for_timeout(400)

        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "desktop-1280-home-hero.png"))
        made.append("desktop-1280-home-hero.png")

        # 1줄 즉시 계산 — 예시 입력 → 결과 배너
        page.click("#fc-example")
        page.wait_for_timeout(300)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "desktop-1280-home-fastcalc.png"))
        made.append("desktop-1280-home-fastcalc.png")

        # 결과 배너 바로 아래 3버튼 — 저장·복사 피드백(‘저장됨 ✓’ · ‘복사됨 ✓’)
        page.click("#fc-act-save")
        page.click("#fc-act-copy")
        page.wait_for_timeout(350)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "desktop-1280-home-actions.png"))
        made.append("desktop-1280-home-actions.png")
        page.evaluate("localStorage.removeItem('bubble-checker:records:v1'); localStorage.removeItem('bubble-checker:quick:v1')")
        page.reload(wait_until="networkidle")
        page.evaluate("document.fonts && document.fonts.ready")
        page.wait_for_timeout(300)

        # 조건 대역전 발견 3선 (홈 최상단)
        scroll_to(page, "#cross", offset=-20)
        page.screenshot(path=str(OUT / "desktop-1280-home-cross.png"))
        made.append("desktop-1280-home-cross.png")

        # 내 예산 모드 — 예산 50,000원 + 예시 가격(1위 59,000 / 3위 29,000)
        page.click("#fc-tab-budget")
        page.click("#bud-example")
        page.wait_for_timeout(300)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "desktop-1280-home-budget.png"))
        made.append("desktop-1280-home-budget.png")
        page.click("#fc-tab-price")
        page.wait_for_timeout(150)

        # 30초 계산기 — 예시 입력(레고 59,000 vs 피셔프라이스 29,000) 상태
        page.click("#qc-example")
        page.wait_for_timeout(300)
        scroll_to(page, "#calc", offset=-70)
        page.screenshot(path=str(OUT / "desktop-1280-home-calculator.png"))
        made.append("desktop-1280-home-calculator.png")

        # 내 판독 기록 저장 후
        page.click("#qc-save")
        page.click("#remind-toggle")
        page.wait_for_timeout(200)
        scroll_to(page, "#my", offset=-90)
        page.screenshot(path=str(OUT / "desktop-1280-home-records.png"))
        made.append("desktop-1280-home-records.png")

        # 이번 주 발견
        scroll_to(page, "#findings", offset=-20)
        page.screenshot(path=str(OUT / "desktop-1280-home-findings.png"))
        made.append("desktop-1280-home-findings.png")

        # 이번 주 발견 05 — 1위를 그대로 믿으면 잃는 돈
        scroll_to(page, "#finding-05", offset=-20)
        page.screenshot(path=str(OUT / "desktop-1280-home-loss-table.png"))
        made.append("desktop-1280-home-loss-table.png")

        # 카테고리별 1위가 밀리는 가격표
        scroll_to(page, "#inversion", offset=-20)
        page.screenshot(path=str(OUT / "desktop-1280-home-inversion-table.png"))
        made.append("desktop-1280-home-inversion-table.png")

        # 카테고리 페이지 — 가격 입력 후 가성비 역전
        page.goto(base + "/c/products-baby-toys/", wait_until="networkidle")
        page.evaluate("document.fonts && document.fonts.ready")
        page.fill("#p1", "59000")
        page.fill("#p3", "29000")
        page.wait_for_timeout(300)
        scroll_to(page, "#price", offset=-70)
        page.screenshot(path=str(OUT / "desktop-1280-category-toys-reversal.png"))
        made.append("desktop-1280-category-toys-reversal.png")
        ctx.close()

        # ── 모바일 390×844 (DPR 2) ──
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("document.fonts && document.fonts.ready")
        page.wait_for_timeout(400)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "mobile-390-home.png"))
        made.append("mobile-390-home.png")

        # 1줄 즉시 계산 — 예시 입력 → 결과 배너
        page.click("#fc-example")
        page.wait_for_timeout(300)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "mobile-390-fastcalc.png"))
        made.append("mobile-390-fastcalc.png")

        # 결과 배너 바로 아래 3버튼 — 저장·복사 피드백 (배너와 버튼이 같이 보이게 스크롤)
        page.click("#fc-act-save")
        page.click("#fc-act-copy")
        page.wait_for_timeout(350)
        page.evaluate(
            "()=>{const el=document.querySelector('#fc-verdict'); window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - 110, behavior:'instant'});}"
        )
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT / "mobile-390-actions.png"))
        made.append("mobile-390-actions.png")
        page.evaluate("localStorage.removeItem('bubble-checker:records:v1'); localStorage.removeItem('bubble-checker:quick:v1')")
        page.reload(wait_until="networkidle")
        page.evaluate("document.fonts && document.fonts.ready")
        page.wait_for_timeout(300)

        # 조건 대역전 발견 3선 (홈 최상단)
        scroll_to(page, "#cross", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-cross.png"))
        made.append("mobile-390-cross.png")

        # 내 예산 모드 — 예산 50,000원 + 예시 가격
        page.click("#fc-tab-budget")
        page.click("#bud-example")
        page.wait_for_timeout(300)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "mobile-390-budget.png"))
        made.append("mobile-390-budget.png")
        page.click("#fc-tab-price")
        page.wait_for_timeout(150)

        # 30초 계산기 — 빈 상태
        scroll_to(page, "#calc", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-calculator.png"))
        made.append("mobile-390-calculator.png")

        # 예시 입력 → 가성비 역전 판정 (결과 상자 보이게)
        page.click("#qc-example")
        page.wait_for_timeout(300)
        page.evaluate(
            "()=>{const el=document.querySelector('#qc-verdict'); window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - 150, behavior:'instant'});}"
        )
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT / "mobile-390-reversal.png"))
        made.append("mobile-390-reversal.png")

        # 판정 아래 3버튼 + 저장 → 내 판독 기록
        page.click("#qc-save")
        page.click("#remind-toggle")
        page.click("[data-bm-pick]")
        page.wait_for_timeout(250)
        scroll_to(page, "#my", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-records.png"))
        made.append("mobile-390-records.png")

        # 이번 주 발견
        scroll_to(page, "#findings", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-findings.png"))
        made.append("mobile-390-findings.png")

        # 이번 주 발견 05 — 잃는 돈 표
        scroll_to(page, "#finding-05", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-loss-table.png"))
        made.append("mobile-390-loss-table.png")

        # 카테고리별 1위가 밀리는 가격표
        scroll_to(page, "#inversion", offset=-10)
        page.screenshot(path=str(OUT / "mobile-390-inversion-table.png"))
        made.append("mobile-390-inversion-table.png")

        # 오류 배너 상태 (요청 실패 → 다시 시도 버튼)
        page.route("**/data/genrank_snapshot.json", lambda route: route.abort())
        page.goto(base + "/", wait_until="domcontentloaded")
        page.wait_for_timeout(900)
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "mobile-390-error-banner.png"))
        made.append("mobile-390-error-banner.png")
        ctx.close()
        browser.close()
    srv.shutdown()
    print("shots:", len(made))
    for m in made:
        pth = OUT / m
        print(f"  {m}  {pth.stat().st_size/1024:.0f} KB")


if __name__ == "__main__":
    main()
