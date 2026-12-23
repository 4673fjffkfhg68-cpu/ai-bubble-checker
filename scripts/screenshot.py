#!/usr/bin/env python3
"""로컬 검증용 스크린샷 (개발 도구 · 선택 사항)

dist/ 를 정적 서버로 띄운 뒤 Playwright(Chromium)로 데스크톱(1280×800)과
모바일(390×844, DPR 2) 화면을 찍고, 콘솔 오류·실패 요청을 확인합니다.

    python3 -m http.server 8765 --directory dist &
    python3 scripts/screenshot.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "screenshots"
BASE = "http://127.0.0.1:8765"


def main() -> None:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    report = {"console_errors": [], "failed_requests": [], "shots": []}

    def attach(page, label):
        page.on(
            "console",
            lambda msg: report["console_errors"].append(f"[{label}] {msg.type}: {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on(
            "requestfailed",
            lambda req: report["failed_requests"].append(f"[{label}] {req.url} :: {req.failure}"),
        )
        page.on(
            "response",
            lambda res: report["failed_requests"].append(f"[{label}] {res.status} {res.url}")
            if res.status >= 400
            else None,
        )

    def jump(page, selector):
        page.evaluate(
            "(sel)=>{const el=document.querySelector(sel); window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - 8, behavior:'instant'});}",
            selector,
        )
        page.wait_for_timeout(250)

    def shot(page, name, full=False, clip=None):
        path = OUT / name
        kwargs = {"path": str(path), "full_page": full}
        if clip:
            kwargs["clip"] = clip
        page.screenshot(**kwargs)
        report["shots"].append(str(path.relative_to(OUT.parent)))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ── 데스크톱 1280×800 ──
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        attach(page, "desktop")

        page.goto(BASE + "/", wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        shot(page, "desktop-home.png")
        shot(page, "desktop-home-full.png", full=True)

        page.goto(BASE + "/c/products-baby-toys/index.html", wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        shot(page, "desktop-category-toys.png")
        shot(page, "desktop-category-toys-full.png", full=True)

        # 가격 입력 상태 (1위 59,000원 / 3위 피셔프라이스 29,000원 → 가성비 역전 기대)
        page.fill("#p1", "59000")
        page.fill("#p3", "29000")
        page.dispatch_event("#p3", "input")
        page.wait_for_timeout(200)
        jump(page, "#price")
        page.screenshot(path=str(OUT / "desktop-category-toys-price.png"))
        report["shots"].append("screenshots/desktop-category-toys-price.png")
        price_text = page.locator("#price-result, .price-result").inner_text()
        report["price_result_text"] = price_text[:1200]

        page.goto(BASE + "/c/places-study-cafes/index.html", wait_until="networkidle")
        page.wait_for_timeout(200)
        shot(page, "desktop-category-study.png")

        page.goto(BASE + "/e/" + "레고" + "/index.html", wait_until="networkidle")
        page.wait_for_timeout(200)
        shot(page, "desktop-entity-leg0.png", full=True)

        page.goto(BASE + "/q/toy-brands-trusted-parents-ko/index.html", wait_until="networkidle")
        page.wait_for_timeout(200)
        shot(page, "desktop-question.png", full=True)

        page.goto(BASE + "/about/index.html", wait_until="networkidle")
        page.wait_for_timeout(200)
        shot(page, "desktop-about.png", full=True)

        # 모바일 크기에서 가로 넘침 확인
        report["desktop_overflow"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        ctx.close()

        # ── 모바일 390×844 ──
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            locale="ko-KR",
            user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36",
        )
        page = ctx.new_page()
        attach(page, "mobile")

        page.goto(BASE + "/", wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        shot(page, "mobile-home.png")
        shot(page, "mobile-home-full.png", full=True)
        report["mobile_home_overflow"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")

        page.goto(BASE + "/c/products-baby-toys/index.html", wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        shot(page, "mobile-category-toys.png")
        shot(page, "mobile-category-toys-full.png", full=True)
        report["mobile_cat_overflow"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")

        page.fill("#p1", "59000")
        page.fill("#p3", "29000")
        page.dispatch_event("#p3", "input")
        page.wait_for_timeout(200)
        jump(page, "#price")
        shot(page, "mobile-category-toys-price.png")
        report["mobile_price_overflow"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")

        jump(page, "#table")
        shot(page, "mobile-category-toys-table.png")

        jump(page, "#checks")
        shot(page, "mobile-category-toys-checks.png")

        ctx.close()
        browser.close()

    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k != "shots" else len(v)) for k, v in report.items() if k != "price_result_text"}, ensure_ascii=False))
    print("shots:", len(report["shots"]))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("screenshot failed:", repr(exc), file=sys.stderr)
        raise
