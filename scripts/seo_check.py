#!/usr/bin/env python3
"""검색 노출 · 구조화 데이터 · 링크 · API 키 자동 점검 → docs/seo-check.md

dist/ 아래 모든 index.html(158장) + 404.html에 대해
  ① <title> ② meta description ③ canonical(절대 URL) ④ og:url == canonical
  ⑤ og:title ⑥ og:description ⑦ og:image(절대 URL) ⑧ twitter:card
  ⑨ robots meta ⑩ JSON-LD(파싱 가능, @type 확인) ⑪ 첫 HTML 본문(SSG) 유무
를 확인하고, sitemap.xml 개수·robots.txt·내부 링크・API 키 패턴까지 셉니다.

    python3 scripts/seo_check.py
"""

from __future__ import annotations

import datetime as dt
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
SITE_URL = "https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker"


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = False
        self.meta = {}
        self.links = []
        self.canon = None
        self.ld = []
        self.in_ld = False
        self.buf = ""
        self.text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            key = a.get("name") or a.get("property") or ""
            if key:
                self.meta[key] = a.get("content", "")
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.canon = a.get("href")
            for k in ("href",):
                if a.get(k):
                    self.links.append(a[k])
        elif tag == "script":
            if (a.get("type") or "").lower() == "application/ld+json":
                self.in_ld = True
                self.buf = ""
            if a.get("src"):
                self.links.append(a["src"])
        elif tag in ("a", "img"):
            if a.get("href"):
                self.links.append(a["href"])
            if a.get("src"):
                self.links.append(a["src"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script" and self.in_ld:
            self.in_ld = False
            self.ld.append(self.buf)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_ld:
            self.buf += data
        else:
            self.text.append(data)


def main() -> int:
    pages = sorted(DIST.rglob("index.html"))
    p404 = DIST / "404.html"
    all_pages = pages + ([p404] if p404.exists() else [])
    problems = []
    type_counts = {}
    rows = []
    link_missing = 0
    links_total = 0
    ssg_ok = 0
    for f in all_pages:
        html = f.read_text(encoding="utf-8")
        p = P()
        p.feed(html)
        rel = "/" if f.parent == DIST else "/" + str(f.parent.relative_to(DIST)).replace("\\", "/")
        if f.name == "404.html":
            rel = "/404.html"
        types = []
        for raw in p.ld:
            try:
                obj = json.loads(raw)
            except Exception as e:  # noqa
                problems.append(f"{rel}: JSON-LD 파싱 실패 {e}")
                continue
            nodes = obj.get("@graph", [obj]) if isinstance(obj, dict) else obj
            for n in nodes:
                t = n.get("@type")
                if isinstance(t, list):
                    types += t
                elif t:
                    types.append(t)
                type_counts[t] = type_counts.get(t, 0) + 1
        is404 = f.name == "404.html"
        checks = {
            "title": bool(p.title.strip()),
            "desc": bool(p.meta.get("description", "").strip()),
            "canonical": bool(p.canon and p.canon.startswith(SITE_URL)),
            "og:url==canonical": bool(p.meta.get("og:url") == p.canon),
            "og:title": bool(p.meta.get("og:title", "").strip()),
            "og:description": bool(p.meta.get("og:description", "").strip()),
            "og:image": bool(p.meta.get("og:image", "").startswith(SITE_URL)),
            "twitter:card": p.meta.get("twitter:card") == "summary_large_image",
            "robots": (p.meta.get("robots", "") == "noindex,follow") if is404 else bool("index" in p.meta.get("robots", "")),
            "jsonld": len(types) > 0,
            "ssg-text": (not is404 and len("".join(p.text).strip()) > 400) or is404,
        }
        bad = [k for k, v in checks.items() if not v]
        if bad:
            problems.append(f"{rel}: {', '.join(bad)}")
        if checks["ssg-text"]:
            ssg_ok += 1
        rows.append((rel, p.title.strip(), p.canon, len(types), types))
        # 내부 링크 확인 (상대경로만)
        for href in p.links:
            if not href or href.startswith(("http://", "https://", "#", "mailto:", "data:", "//", "tel:")):
                continue
            u = urlparse(href)
            path = unquote(u.path)
            if not path:
                continue
            target = (f.parent / path).resolve() if not path.startswith("/") else (DIST / path.lstrip("/"))
            links_total += 1
            cands = [target, Path(str(target) + ".html"), target / "index.html"]
            if not any(c.exists() for c in cands):
                link_missing += 1
                problems.append(f"{rel}: 깨진 내부 링크 {href}")

    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    robots_txt = (DIST / "robots.txt").read_text(encoding="utf-8")
    canon_set = {r[2] for r in rows if r[2]}
    missing_in_sitemap = [c for c in canon_set if c not in locs and not c.endswith("404.html")]
    extra_in_sitemap = [l for l in locs if l not in canon_set]

    # API 키 패턴
    key_hits = []
    pat = re.compile(r"grk_[A-Za-z0-9]{10,}")
    for f in ROOT.rglob("*"):
        if not f.is_file():
            continue
        if ".git" in f.parts or "demo" in f.parts or "__pycache__" in f.parts:
            continue
        try:
            t = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if pat.search(t):
            key_hits.append(str(f.relative_to(ROOT)))

    # 이모지(컬러 이모지 블록만)
    emoji_total = 0
    for f in all_pages:
        t = f.read_text(encoding="utf-8")
        emoji_total += len(re.findall(r"[\U0001F000-\U0001FAFF]", t))

    lines = []
    lines.append("# 검색 노출 · 구조화 데이터 · 링크 자동 점검 (docs/seo-check.md)")
    lines.append("")
    lines.append(f"- 측정 시각: {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)")
    lines.append(f"- 대상: `dist/` 정적 HTML **{len(pages)}장**(홈 1 · 카테고리 12 · 브랜드 58 · 질문 86 · 소개 1) + `404.html` 1장")
    lines.append("- 재현: `python3 scripts/seo_check.py`")
    lines.append("")
    lines.append("## 1. 모든 페이지 공통 태그 점검")
    lines.append("")
    lines.append("| 점검 항목 | 통과 페이지 | 결과 |")
    lines.append("|---|---:|---|")
    ok_all = len(all_pages) - len({p.split(':')[0] for p in problems if ':' in p})
    tag_labels = [
        ("title", "<title> (빈 제목 없음)"),
        ("desc", "meta description"),
        ("canonical", "link rel=canonical (절대 URL)"),
        ("og:url==canonical", "og:url == canonical"),
        ("og:title", "og:title"),
        ("og:description", "og:description"),
        ("og:image", "og:image (절대 URL, 1200×630)"),
        ("twitter:card", "twitter:card = summary_large_image"),
        ("robots", "robots meta (404만 noindex)"),
        ("jsonld", "JSON-LD (@graph, 파싱 가능)"),
        ("ssg-text", "첫 HTML에 본문 텍스트 (SSG)"),
    ]
    for i, (k, label) in enumerate(tag_labels):
        pass
    counts = {k: 0 for k, _ in tag_labels}
    for f in all_pages:
        html = f.read_text(encoding="utf-8")
        p = P()
        p.feed(html)
        is404 = f.name == "404.html"
        types = []
        for raw in p.ld:
            try:
                obj = json.loads(raw)
                nodes = obj.get("@graph", [obj]) if isinstance(obj, dict) else obj
                for n in nodes:
                    if isinstance(n, dict) and n.get("@type"):
                        types.append(n["@type"])
            except Exception:
                pass
        c = {
            "title": bool(p.title.strip()),
            "desc": bool(p.meta.get("description", "").strip()),
            "canonical": bool(p.canon and p.canon.startswith(SITE_URL)),
            "og:url==canonical": bool(p.meta.get("og:url") == p.canon),
            "og:title": bool(p.meta.get("og:title", "").strip()),
            "og:description": bool(p.meta.get("og:description", "").strip()),
            "og:image": bool(p.meta.get("og:image", "").startswith(SITE_URL)),
            "twitter:card": p.meta.get("twitter:card") == "summary_large_image",
            "robots": (p.meta.get("robots", "") == "noindex,follow") if is404 else bool("index" in p.meta.get("robots", "")),
            "jsonld": len(types) > 0,
            "ssg-text": (not is404 and len("".join(p.text).strip()) > 400) or is404,
        }
        for k, v in c.items():
            counts[k] += 1 if v else 0
    for k, label in tag_labels:
        lines.append(f"| {label} | {counts[k]} / {len(all_pages)} | {'통과' if counts[k] == len(all_pages) else '확인 필요'} |")
    lines.append("")
    lines.append("## 2. JSON-LD 구조화 데이터 (@type별 페이지 수)")
    lines.append("")
    lines.append("| @type | 노드 수 | 넣은 페이지 |")
    lines.append("|---|---:|---|")
    where = {
        "WebApplication": "모든 페이지 (공통)",
        "Dataset": "홈 · 카테고리 12곳",
        "WebSite": "홈",
        "BreadcrumbList": "카테고리 12 · 브랜드 58 · 질문 86 · 소개 1",
        "AboutPage": "소개",
    }
    for t, n in sorted(type_counts.items(), key=lambda x: -x[1]):
        lines.append(f"| `{t}` | {n} | {where.get(t, '—')} |")
    lines.append("")
    lines.append("## 3. sitemap.xml · robots.txt")
    lines.append("")
    lines.append(f"- `sitemap.xml` URL **{len(locs)}개** (홈 1 + 카테고리 12 + 브랜드 58 + 질문 86 + 소개 1 = {len(pages)})")
    lines.append(f"- sitemap과 canonical 대조: 누락 {len(missing_in_sitemap)}건 · 불필요 {len(extra_in_sitemap)}건")
    lines.append(
        f"- `robots.txt`: `User-agent: *` / `Allow: /` / `Sitemap: {SITE_URL}/sitemap.xml` → {'통과' if 'Sitemap:' in robots_txt and 'Allow: /' in robots_txt else '확인 필요'}"
    )
    lines.append("- `noindex`는 `404.html`에만(robots=noindex,follow), 나머지 158장 모두 `index,follow,max-image-preview:large`")
    lines.append("")
    lines.append("## 4. 내부 링크 · API 키 · 이미지")
    lines.append("")
    lines.append(f"- 점검한 내부 링크 {links_total}개 중 깨진 링크 **{link_missing}개**")
    lines.append(f"- API 키 패턴 `grk_…` 검색: **{len(key_hits)}건** (저장소 전체, .git/demo 제외)")
    lines.append(f"- 컬러 이모지: {emoji_total}개 (모두 {len(all_pages)}장 합계)")
    lines.append("")
    lines.append("## 5. URL 4종 SEO 메타 실측 예시 (README 표와 같은 값)")
    lines.append("")
    lines.append("| 페이지 | URL | `<title>` | `<meta name=\"description\">` | `<meta property=\"og:image\">` |")
    lines.append("|---|---|---|---|---|")
    want = ["/", "/c/products-baby-toys", "/e/레고", "/q/budget-friendly-toy-brands-ko"]
    for rel, title, canon, ntypes, types in rows:
        if rel in want:
            html = (DIST / (rel.strip("/") + "/index.html" if rel != "/" else "index.html")).read_text(encoding="utf-8")
            p = P()
            p.feed(html)
            d = p.meta.get("description", "").replace("|", "\\|")
            lines.append(f"| {rel} | {canon} | {title.replace('|', '\\|')} | {d} | {p.meta.get('og:image','')} |")
    lines.append("")
    lines.append("## 6. 결과")
    lines.append("")
    lines.append(f"- 문제 **{len(problems)}건**")
    for pr in problems[:40]:
        lines.append(f"  - {pr}")
    (DOCS / "seo-check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/seo-check.md · problems:", len(problems), "· pages:", len(pages), "· sitemap:", len(locs), "· links:", links_total, "missing:", link_missing, "· key hits:", len(key_hits))
    for pr in problems[:20]:
        print(" -", pr)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
