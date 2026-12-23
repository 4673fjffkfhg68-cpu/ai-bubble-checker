#!/usr/bin/env python3
"""장바구니 AI 거품 판독기 — 정적 사이트 생성기 (SSG)

data/genrank_snapshot.json (GenRank.com API v2 실측 스냅샷)만 읽어서
dist/ 아래에 정적 HTML·sitemap·robots·OG 이미지를 만듭니다.

    python3 scripts/build.py
    SITE_URL=https://my-domain.example python3 scripts/build.py   # 배포 주소 지정
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
ASSETS = ROOT / "assets"
STATIC = ROOT / "static"
SNAPSHOT_PATH = ROOT / "data" / "genrank_snapshot.json"

SITE_URL = os.environ.get("SITE_URL", "https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker").rstrip("/")
# 2026-12-23 재제출: 「신뢰도 체크기」와 겹치지 않게 「가격 역전 계산기」로 전면 재포지셔닝
SITE_NAME = "가격 역전 계산기"
SITE_SUB = "AI 추천 1위가 밀리는 가격표"
SITE_FULL = "AI 추천 1위가 밀리는 가격표 · 장바구니 가격 역전 계산기"
SITE_LEGACY = "장바구니 AI 거품 판독기"
GENRANK = "https://www.genrank.com"
GENRANK_KO = "https://www.genrank.com/ko-kr"

# 데이터 화면에서 쓰는 가격 단위 (카테고리별)
VQ_PATTERNS = [r"가성비", r"저렴", r"싸", r"이하", r"예산", r"비용", r"무료", r"합리"]
RESET = "\x1b[0m"


# ───────────────────────── 기본 포맷 도우미 ─────────────────────────


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def fmt_score(x) -> str:
    try:
        return f"{float(x):,.2f}"
    except (TypeError, ValueError):
        return "—"


def fmt_int(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "—"


def pct(x, digits: int = 1) -> str:
    """0~1 비율을 퍼센트 문자열로 (숫자만, % 없이)."""
    try:
        v = float(x) * 100
    except (TypeError, ValueError):
        return "—"
    if abs(v - round(v)) < 0.05:
        return f"{round(v):d}"
    return f"{v:.{digits}f}"


def ratio_pct(score: float, base: float) -> str:
    if not base:
        return "—"
    return f"{round(score / base * 100):d}"


def pct_pts(x) -> str:
    """이미 퍼센트(%p)로 계산된 값을 소수 첫째 자리까지."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if abs(v - round(v)) < 0.05:
        return f"{round(v):d}"
    return f"{v:.1f}"


def prev_txt(prev) -> str:
    return "신규" if prev is None else f"{prev}위"


def fmt_path(path) -> str:
    return "→".join(str(p) if p is not None else "–" for p in path) if path else "—"


def delta_html(row) -> str:
    d = row.get("delta")
    if d is None:
        return '<span class="delta delta--flat">신규</span>'
    if d > 0:
        return f'<span class="delta delta--up">▲{d}</span>'
    if d < 0:
        return f'<span class="delta delta--down">▼{abs(d)}</span>'
    return '<span class="delta delta--flat">–</span>'


def prev_cell(row) -> str:
    p = row.get("previous_rank")
    if p is None:
        return '신규 진입'
    return f'{p}위 {delta_html(row)}'


def rel_prefix(depth: int) -> str:
    return "../" * depth


def href_home(depth: int) -> str:
    return rel_prefix(depth) + "index.html"


def href_category(key: str, depth: int) -> str:
    return rel_prefix(depth) + f"c/{key}/index.html"


def href_entity(slug: str, depth: int) -> str:
    return rel_prefix(depth) + f"e/{slug}/index.html"


def href_question(slug: str, depth: int) -> str:
    return rel_prefix(depth) + f"q/{slug}/index.html"


def href_about(depth: int) -> str:
    return rel_prefix(depth) + "about/index.html"


def href_asset(path: str, depth: int) -> str:
    return rel_prefix(depth) + "assets/" + path


def canon_category(key: str) -> str:
    return f"{SITE_URL}/c/{key}/"


def canon_entity(slug: str) -> str:
    return f"{SITE_URL}/e/{quote(slug, safe='')}/"


def canon_question(slug: str) -> str:
    return f"{SITE_URL}/q/{quote(slug, safe='')}/"


def build_date_kst(fetched_at: str) -> str:
    try:
        t = dt.datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
        t = t.astimezone(dt.timezone(dt.timedelta(hours=9)))
        return t.strftime("%Y.%m.%d")
    except Exception:
        return ""


def build_date_kst_iso(fetched_at: str) -> str:
    try:
        t = dt.datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
        t = t.astimezone(dt.timezone(dt.timedelta(hours=9)))
        return t.strftime("%Y-%m-%d")
    except Exception:
        return ""


def next_week_info(snapshot: dict) -> tuple[str, str]:
    """다음 측정 주 라벨과 시작일 (week_start + 7일). 예: ('2026-53 주', '2026-12-27')."""
    ws = snapshot.get("week_start") or ""
    try:
        nxt = dt.date.fromisoformat(ws) + dt.timedelta(days=7)
    except Exception:
        return "", ""
    label = snapshot.get("week_label") or ""
    m = re.match(r"(\d{4})-(\d+)\s*주", label)
    nxt_label = f"{m.group(1)}-{int(m.group(2)) + 1} 주" if m else nxt.isoformat()
    return nxt_label, nxt.isoformat()


def status_line_html(snapshot: dict, with_check: bool = False) -> str:
    """모든 페이지 상단·하단 공통 상태 줄: 마지막 수집 · 측정 주 · 방법론."""
    d = build_date_kst_iso(snapshot.get("fetched_at"))
    week = snapshot.get("week_label") or ""
    ver = snapshot.get("methodology_version") or ""
    check = (
        '<span class="data-check" id="data-check" aria-live="polite">데이터 확인 중…</span>' if with_check else ""
    )
    return (
        f'<span class="statusline-text">마지막 수집: <b>{esc(d)}</b> · 측정 주: <b>{esc(week)}</b> · 방법론 <b>v{esc(ver)}</b></span>'
        f"{check}"
    )


def page_meta(snapshot: dict, depth: int) -> str:
    """app.js가 읽는 페이지 메타(스냅샷 경로·다음 측정 주·사이트 주소)."""
    nxt_label, nxt_start = next_week_info(snapshot)
    meta = {
        "snapshotUrl": rel_prefix(depth) + "data/genrank_snapshot.json",
        "weekLabel": snapshot.get("week_label") or "",
        "weekStart": snapshot.get("week_start") or "",
        "nextWeekLabel": nxt_label,
        "nextWeekStart": nxt_start,
        "methodology": snapshot.get("methodology_version") or "",
        "fetchedDate": build_date_kst_iso(snapshot.get("fetched_at")),
        "siteUrl": SITE_URL + "/",
        "prefix": rel_prefix(depth),
    }
    raw = json.dumps(meta, ensure_ascii=False).replace("</", "<\\/")
    return f'<script id="page-meta" type="application/json">{raw}</script>'


# ───────────────────────── 데이터 해석 ─────────────────────────


def pick_value_question(questions):
    for pat in VQ_PATTERNS:
        for q in questions:
            if re.search(pat, q.get("text", "")):
                return q
    return None


def history_path(cat, entity_id):
    for s in cat.get("history", {}).get("series", []):
        if s.get("id") == entity_id:
            return [pt.get("rank") for pt in s.get("points", [])]
    return []


def q_stat(ov, slug):
    if not ov:
        return None
    for q in ov.get("questions", []):
        if q.get("slug") == slug:
            return q
    return None


def vq_better_text(st_vq, vq1) -> bool:
    """3~5위 후보가 '가성비' 질문에서 1위보다 앞선다고 말할 수 있는지."""
    if not st_vq:
        return False
    if not vq1:
        return True
    m, m1 = st_vq.get("mean_rank"), vq1.get("mean_rank")
    i, i1 = st_vq.get("inclusion_rate_4w") or 0, vq1.get("inclusion_rate_4w") or 0
    if m is not None and m1 is not None and (m1 - m) >= 0.5:
        return True
    if i - i1 >= 0.15 and m is not None and m1 is not None and m <= m1:
        return True
    return False


def pick_vq_best(stats):
    cands = [st for st in stats[1:] if st["vq"] and (st["vq"].get("inclusion_rate_4w") or 0) >= 0.10]
    if not cands:
        return None
    return min(
        cands,
        key=lambda st: (
            st["vq"].get("mean_rank") if st["vq"].get("mean_rank") is not None else 99.0,
            -(st["vq"].get("inclusion_rate_4w") or 0),
        ),
    )


def evaluate(cat: dict, snapshot: dict) -> dict:
    """카테고리 하나의 판독 결과(체크 3개·판정·대안 문구)를 계산한다. 모든 수는 스냅샷(API 응답)에서 나온다."""
    top = cat["rankings"][:5]
    ov_by_id = {e["id"]: e for e in cat.get("entities", [])}
    q_total = cat.get("active_questions") or len(cat.get("questions", []))
    value_q = pick_value_question(cat.get("questions", []))

    stats = []
    for row in top:
        ov = ov_by_id.get(row["id"])
        st = {
            "row": row,
            "ov": ov,
            "qsupport": None,
            "inclusion": None,
            "mentions": None,
            "vq": None,
            "cat_q_stats": [],
            "path": history_path(cat, row["id"]),
        }
        if ov:
            cat_rank = ov.get("category_rank") or {}
            summary = ov.get("score_summary") or {}
            st["qsupport"] = cat_rank.get("questions")
            st["inclusion"] = summary.get("inclusion_rate_4w")
            st["mentions"] = summary.get("mentions_4w")
            qs = ov.get("questions") or []
            if value_q:
                st["vq"] = q_stat(ov, value_q["slug"])
            cat_slugs = {q["slug"] for q in cat.get("questions", [])}
            st["cat_q_stats"] = [q for q in qs if q.get("slug") in cat_slugs]
        stats.append(st)

    r1 = top[0]
    s1 = float(r1["score"])
    s2 = float(top[1]["score"]) if len(top) > 1 else 0.0
    gap_pct = ((s1 - s2) / s1 * 100) if s1 else 0.0
    lead_ratio = (s1 / s2) if s2 else 0.0

    st1 = stats[0]
    qsupport = st1["qsupport"]
    cov_ok = qsupport is not None and qsupport >= max(1, math.ceil(q_total / 2)) if q_total else False
    gap_ok = gap_pct >= 15.0
    c1_ok = bool(gap_ok and cov_ok)

    vq1 = st1["vq"]
    vq_best = pick_vq_best(stats) if value_q else None
    weak_q = None
    if value_q:
        if st1["ov"] is None:
            c2_ok = False
            c2_state = "no_data"
        elif vq1 is None:
            c2_ok = False
            c2_state = "no_record"
        else:
            incl1 = vq1.get("inclusion_rate_4w") or 0.0
            mean1 = vq1.get("mean_rank")
            better = bool(vq_best and vq_better_text(vq_best["vq"], vq1))
            c2_ok = bool(incl1 >= 0.5 and mean1 is not None and mean1 <= 2.5 and not better)
            c2_state = "has_record"
    else:
        c2_state = "weak_fallback"
        if st1["cat_q_stats"]:
            weak_q = min(
                st1["cat_q_stats"],
                key=lambda q: (q.get("inclusion_rate_4w") or 0, -(q.get("mean_rank") or 0)),
            )
            incl1 = weak_q.get("inclusion_rate_4w") or 0.0
            mean1 = weak_q.get("mean_rank")
            c2_ok = bool(incl1 >= 0.5 and mean1 is not None and mean1 <= 2.5)
        else:
            c2_ok = False

    prev = r1.get("previous_rank")
    path = st1["path"]
    weeks_at_1 = sum(1 for p in path if p == 1)
    c3_ok = bool(prev == 1 and weeks_at_1 >= 3)

    checks = []
    # ── 체크 1 ──
    if c1_ok:
        c1_detail_extra = ""
    else:
        bits = []
        if not gap_ok:
            bits.append(f"2위와의 점수 차가 15% 미만({pct_pts(gap_pct)}%)이라 1위가 굳건하다고 보기 어렵습니다.")
        if not cov_ok:
            if qsupport is None:
                bits.append("GenRank.com 브랜드 개요에서 점수를 받은 질문 수를 읽지 못했습니다.")
            else:
                bits.append(
                    f"카테고리 활성 질문 {q_total}개 중 {qsupport}개에서만 점수를 받아 근거의 폭이 절반에 못 미칩니다."
                )
        c1_detail_extra = " ".join(bits)
    checks.append(
        {
            "no": "01",
            "ok": c1_ok,
            "title": "1위 점수, 몇 개 질문에서 나왔나",
            "data": f'질문 {esc(qsupport if qsupport is not None else "—")}/{q_total}개에서 점수 · 2위와의 차이 <em>{pct_pts(gap_pct)}%</em>',
            "detail": (
                f"GenRank.com 점수 <b>{fmt_score(s1)}</b>점(2위 {esc(top[1]['name'])} {fmt_score(s2)}점)으로, "
                f"이 카테고리의 활성 질문 {q_total}개 가운데 {esc(qsupport if qsupport is not None else '—')}개에서 점수를 받았습니다. "
                f"점수는 AI {len(snapshot.get('ai_surfaces') or []) or 6}곳이 같은 질문에 답할 때 브랜드가 나온 빈도와 순서를 가중 합산한 값입니다."
                + (f" <b>{esc(c1_detail_extra)}</b>" if c1_detail_extra else "")
            ),
        }
    )

    # ── 체크 2 ──
    if c2_state == "has_record":
        incl1 = vq1.get("inclusion_rate_4w") or 0.0
        mean1 = vq1.get("mean_rank")
        title2 = f"‘{value_q['text']}’ 질문에서 몇 위였나"
        data2 = f'포함률 <em>{pct(incl1)}%</em> · 평균 <em>{fmt_mean(mean1)}위</em>'
        detail2 = (
            f"‘{esc(value_q['text'])}’ 질문에서 {esc(r1['name'])}의 4주 답변 포함률은 <b>{pct(incl1)}%</b>이고, "
            f"언급된 답변에서의 평균 순위는 <b>{fmt_mean(mean1)}위</b>입니다."
        )
        if vq_best:
            b = vq_best
            detail2 += (
                f" 이 질문에서 가장 앞선 후보는 {esc(b['row']['name'])}(포함률 {pct(b['vq'].get('inclusion_rate_4w'))}% · "
                f"평균 {fmt_mean(b['vq'].get('mean_rank'))}위)입니다."
            )
        else:
            detail2 += " 상위 5개 브랜드 중 이 질문에 기록이 있는 후보는 1위뿐입니다."
        if not c2_ok:
            reasons = []
            if incl1 < 0.5:
                reasons.append(f"포함률이 50%에 못 미칩니다({pct(incl1)}%)")
            if mean1 is not None and mean1 > 2.5:
                reasons.append(f"평균 순위가 2.5위 밖입니다({fmt_mean(mean1)}위)")
            if vq_best and vq_better_text(vq_best["vq"], vq1):
                reasons.append(f"{esc(vq_best['row']['name'])} 쪽이 이 질문에서 더 앞섭니다")
            if reasons:
                detail2 += " <b>" + " · ".join(reasons) + ".</b>"
    elif c2_state == "no_data":
        title2 = "질문별 성적"
        data2 = "브랜드 개요 <em>없음</em>"
        detail2 = "이 브랜드의 GenRank.com 개요를 읽지 못해 ‘가성비’ 질문 성적을 표시하지 못했습니다. 원본 페이지에서 직접 확인해 주세요."
    elif c2_state == "no_record":
        title2 = f"‘{value_q['text']}’ 질문에서 몇 위였나"
        data2 = "‘가성비’ 질문 <em>기록 없음</em> · 상위 10개 질문 밖"
        detail2 = (
            f"‘{esc(value_q['text'])}’ 질문은 이 카테고리의 활성 질문이지만, GenRank.com 브랜드 개요의 4주 포함률 상위 10개 질문에 "
            f"{esc(r1['name'])}의 기록은 없습니다."
        )
        if vq_best:
            b = vq_best
            detail2 += (
                f" 같은 질문에서 가장 앞선 후보는 {esc(b['row']['name'])}(포함률 {pct(b['vq'].get('inclusion_rate_4w'))}% · "
                f"평균 {fmt_mean(b['vq'].get('mean_rank'))}위)입니다."
            )
        detail2 += " <b>1위인데 ‘가성비’ 질문의 상위 기록에는 이름이 없습니다.</b>"
    else:  # weak_fallback
        if weak_q:
            incl1 = weak_q.get("inclusion_rate_4w") or 0.0
            mean1 = weak_q.get("mean_rank")
            title2 = "가장 약한 질문에서 몇 위였나"
            data2 = f'포함률 <em>{pct(incl1)}%</em> · 평균 <em>{fmt_mean(mean1)}위</em>'
            detail2 = (
                f"이 카테고리에는 ‘가성비’ 질문이 없습니다. 대신 {esc(r1['name'])}의 점수가 잡힌 카테고리 질문 중 가장 약한 "
                f"‘{esc(weak_q['text'])}’에서 포함률은 <b>{pct(incl1)}%</b>, 평균 순위는 <b>{fmt_mean(mean1)}위</b>였습니다."
            )
            if not c2_ok:
                detail2 += " <b>1위가 모든 질문에서 고르게 앞서지는 않습니다.</b>"
            vq_for_challengers = weak_q
        else:
            title2 = "가장 약한 질문에서 몇 위였나"
            data2 = "질문별 기록을 읽지 못했습니다"
            detail2 = "이 카테고리의 질문별 성적을 브랜드 개요에서 읽지 못했습니다."
            vq_for_challengers = None
    checks.append({"no": "02", "ok": c2_ok, "title": title2, "data": data2, "detail": detail2})

    # ── 체크 3 ──
    path_str = fmt_path(path)
    prev_label = "신규" if prev is None else f"{prev}위"
    data3 = (
        f'지난주 <em>{prev_label}</em> → 이번 주 <em>1위</em> · 최근 4주 {esc(path_str)}위'
    )
    if prev == 1:
        detail3 = (
            f"지난주에도 1위였습니다. 최근 4주 순위는 {esc(path_str)}위이고, 그중 <b>{weeks_at_1}주</b>를 1위로 지켰습니다."
        )
        if not c3_ok:
            detail3 += f" <b>4주 중 1위는 {weeks_at_1}주뿐이라 아직 자리가 굳었다고 보기 어렵습니다.</b>"
    elif prev is None:
        detail3 = (
            f"이번 주 신규 진입했습니다. 최근 4주 순위는 {esc(path_str)}위입니다. "
            "첫 진입인 만큼 다음 주에도 1위인지 확인이 필요합니다."
        )
    else:
        detail3 = (
            f"지난주에는 {prev}위였고 이번 주 1위로 올라왔습니다. 최근 4주 순위는 {esc(path_str)}위, "
            f"1위를 지킨 주는 {weeks_at_1}주입니다. <b>한 주 만에 1위가 바뀐 만큼 이번 주 순위가 더 오래 갈지는 다시 확인해야 합니다.</b>"
        )
    checks.append({"no": "03", "ok": c3_ok, "title": "1위 자리, 지난주에도 1위였나", "data": data3, "detail": detail3})

    warns = sum(1 for c in checks if not c["ok"])
    if warns == 0:
        stamp_label, stamp_tone, stamp_sub = "근거 있음", "ok", "체크 3개 모두 통과"
        verdict_short = f"AI 1위 {r1['name']}, 지금은 근거가 촘촘합니다."
        verdict_sub = "세 가지 체크를 모두 통과했습니다. 그래도 가격은 가격 대조에서 한 번 더 따져 보세요."
    elif warns == 1:
        failed = next(c for c in checks if not c["ok"])
        stamp_label, stamp_tone, stamp_sub = "한 가지 확인", "warn", "체크 3개 중 1개 걸림"
        verdict_short = f"AI 1위 {r1['name']}, 한 가지는 확인이 필요합니다."
        verdict_sub = f"걸린 체크: {failed['title']}. 아래 체크와 가격 대조를 보고 결정하세요."
    else:
        stamp_label, stamp_tone, stamp_sub = "거품 주의", "warn", f"체크 3개 중 {warns}개 걸림"
        verdict_short = f"AI 1위 {r1['name']}, 근거에 {warns}군데 빈틈이 있습니다."
        verdict_sub = "가격을 넣기 전에 아래 3가지 체크와 3~5위 대안을 먼저 보세요."

    # ── 한 줄 요약 (히어로 리드) ──
    name1 = r1["name"]
    total_ranked = cat.get("total_ranked")
    summary = (
        f"{name1}의 GenRank.com 점수는 {fmt_score(s1)}점으로 {fmt_int(total_ranked)}개 브랜드 중 1위입니다. "
        f"2위 {top[1]['name']}({fmt_score(s2)}점) 대비 차이는 {pct_pts(gap_pct)}%입니다. "
    )
    if c2_state == "has_record":
        summary += (
            f"‘{value_q['text']}’ 질문에서 {name1}의 4주 포함률은 {pct(vq1.get('inclusion_rate_4w'))}%·평균 {fmt_mean(vq1.get('mean_rank'))}위이고, "
        )
        if vq_best:
            summary += (
                f"이 질문에서 가장 앞선 후보는 {vq_best['row']['name']}({pct(vq_best['vq'].get('inclusion_rate_4w'))}%·"
                f"{fmt_mean(vq_best['vq'].get('mean_rank'))}위)입니다. "
            )
        else:
            summary += "상위 5개 중 가장 앞섭니다. "
    elif c2_state == "no_data":
        summary += "‘가성비’ 질문 성적은 GenRank.com 개요를 읽지 못해 생략했습니다. "
    elif c2_state == "no_record":
        summary += f"‘{value_q['text']}’ 질문의 상위 10개 기록에는 {name1}의 이름이 없고, "
        if vq_best:
            summary += (
                f"이 질문에서 가장 앞선 후보는 {vq_best['row']['name']}({pct(vq_best['vq'].get('inclusion_rate_4w'))}%·"
                f"{fmt_mean(vq_best['vq'].get('mean_rank'))}위)입니다. "
            )
        else:
            summary += "상위 5개 중 이 질문에 기록이 있는 후보도 없습니다. "
    elif weak_q:
        summary += (
            f"‘가성비’ 질문은 없고, 가장 약한 ‘{weak_q['text']}’ 질문에서 포함률 {pct(weak_q.get('inclusion_rate_4w'))}%·"
            f"평균 {fmt_mean(weak_q.get('mean_rank'))}위였습니다. "
        )
    if prev == 1:
        summary += f"지난주에도 1위를 지켰고 최근 4주 순위는 {path_str}위입니다."
    elif prev is None:
        summary += f"이번 주 신규 진입했고 최근 4주 순위는 {path_str}위입니다."
    else:
        summary += f"지난주 {prev}위에서 이번 주 1위로 올라왔고 최근 4주 순위는 {path_str}위입니다."

    # ── 대안 3~5위 문구 ──
    vq_col_slug = value_q["slug"] if value_q else (weak_q["slug"] if weak_q else None)
    vq_col_text = value_q["text"] if value_q else (weak_q["text"] if weak_q else None)
    alts = []
    for st in stats[2:5]:
        row = st["row"]
        sj = float(row["score"])
        ratio = sj / s1 * 100 if s1 else 0
        bullets = []
        # 손익분기
        bullets.append(
            (
                "breakeven",
                f'<span class="hi">1위 가격의 {round(ratio)}% 이하</span>라면 점수 1점당 가격이 1위보다 낮습니다.'
                f'<span class="alt-breakeven" data-alt-breakeven="{row["rank"]}"></span>',
            )
        )
        # 가성비 질문
        if vq_col_slug:
            st_q = st["vq"] if value_q else q_stat(st["ov"], vq_col_slug)
            if st_q:
                label = "‘가성비’ 질문" if value_q else "가장 약한 질문"
                better = vq_better_text(st_q, vq1) if value_q else None
                line = (
                    f'{label}: 포함률 <span class="hi">{pct(st_q.get("inclusion_rate_4w"))}%</span> · '
                    f'평균 <span class="hi">{fmt_mean(st_q.get("mean_rank"))}위</span>'
                )
                if value_q and vq1:
                    line += (
                        f' / 1위 {esc(name1)}: {pct(vq1.get("inclusion_rate_4w"))}% · {fmt_mean(vq1.get("mean_rank"))}위'
                    )
                    if better:
                        line += ' → <span class="win">이 질문에서 1위보다 앞섭니다</span>.'
                    else:
                        line += ' → 1위보다 뒤입니다.'
                elif value_q and not vq1:
                    line += " (1위는 상위 10개 질문 밖)."
                bullets.append(("vq", line))
            elif value_q:
                bullets.append(
                    (
                        "vq",
                        f'‘가성비’ 질문 상위 10개 기록에는 없습니다. (1위 {esc(name1)}도 '
                        + ("기록 없음)" if not vq1 else f'{pct(vq1.get("inclusion_rate_4w"))}% · {fmt_mean(vq1.get("mean_rank"))}위)'),
                    )
                )
        # 4주 흐름
        p_str = fmt_path(st["path"])
        dp = row.get("delta")
        if dp and dp > 0:
            trend = f'최근 4주 <span class="hi">{p_str}위</span> · 지난주 {prev_txt(row.get("previous_rank"))}에서 이번 주 {row["rank"]}위로 <span class="win">▲{dp} 상승</span>.'
        else:
            trend = f'최근 4주 <span class="hi">{p_str}위</span> · 지난주 {prev_txt(row.get("previous_rank"))} → 이번 주 {row["rank"]}위.'
        bullets.append(("trend", trend))
        alts.append(
            {
                "rank": row["rank"],
                "name": row["name"],
                "score": fmt_score(sj),
                "ratio": round(ratio),
                "url": row.get("url"),
                "bullets": bullets,
            }
        )

    return {
        "top": top,
        "stats": stats,
        "s1": s1,
        "s2": s2,
        "gap_pct": gap_pct,
        "lead_ratio": lead_ratio,
        "value_q": value_q,
        "weak_q": weak_q,
        "vq1": vq1,
        "vq_best": vq_best,
        "vq_col_slug": vq_col_slug,
        "vq_col_text": vq_col_text,
        "checks": checks,
        "warns": warns,
        "stamp": {"label": stamp_label, "tone": stamp_tone, "sub": stamp_sub},
        "verdict_short": verdict_short,
        "verdict_sub": verdict_sub,
        "summary": summary,
        "alts": alts,
        "path": path,
        "weeks_at_1": weeks_at_1,
        "prev": prev,
        "qsupport": qsupport,
        "q_total": q_total,
        "metric_name": "가성비 질문" if value_q else ("약한 질문" if weak_q else "질문"),
    }


def fmt_mean(x) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if abs(v - round(v)) < 0.05:
        return f"{round(v)}"
    return f"{v:.2f}"


# ───────────────────────── HTML 조각 ─────────────────────────


def _webapp_ld() -> dict:
    """모든 페이지에 공통으로 넣는 WebApplication 구조화 데이터 (JSON-LD)."""
    return {
        "@type": "WebApplication",
        "name": SITE_FULL,
        "url": SITE_URL + "/",
        "description": (
            "GenRank.com AI 추천 순위 1~5위 점수에 장바구니 가격을 붙여 손익분기 가격과 가성비 역전을 계산하는 무료 정적 웹 계산기."
        ),
        "applicationCategory": "ShoppingApplication",
        "operatingSystem": "Any (static HTML, web browser)",
        "inLanguage": "ko-KR",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        "isBasedOn": {
            "@type": "Dataset",
            "name": f"GenRank.com AI 추천 순위 ({snapshot_week_label})",
            "url": GENRANK_KO,
            "creator": {"@type": "Organization", "name": "GenRank.com", "url": GENRANK},
        },
    }


def _dataset_ld(name: str, url: str, desc: str) -> dict:
    """이 페이지가 보여 주는 GenRank.com 순위 데이터를 Dataset으로 설명."""
    return {
        "@type": "Dataset",
        "name": name,
        "url": url,
        "description": desc,
        "isAccessibleForFree": True,
        "inLanguage": "ko-KR",
        "creator": {"@type": "Organization", "name": "GenRank.com", "url": GENRANK},
        "isBasedOn": GENRANK_KO,
        "temporalCoverage": snapshot_week_start,
    }


def _jsonld(nodes: list) -> str:
    graph = {"@context": "https://schema.org", "@graph": nodes}
    return (
        '<script type="application/ld+json">'
        + json.dumps(graph, ensure_ascii=False).replace("</", "<\\/")
        + "</script>"
    )


def html_head(*, title, desc, canonical, og_title, og_desc, og_image, depth, page_kind, extra_meta="", robots="index,follow,max-image-preview:large") -> str:
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(og_title)}">
<meta property="og:description" content="{esc(og_desc)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(og_title)}">
<meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(og_title)}">
<meta name="twitter:description" content="{esc(og_desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<meta name="robots" content="{esc(robots)}">
<link rel="icon" type="image/svg+xml" href="{href_asset('favicon.svg', depth)}">
<link rel="stylesheet" href="{href_asset('styles.css', depth)}">
{extra_meta}
</head>"""


def masthead(snapshot: dict, depth: int, current: str = "") -> str:
    surfaces = snapshot.get("ai_surfaces") or []
    cats_total = snapshot.get("total_categories_in_index")
    week = snapshot.get("week_label") or ""
    week_start = snapshot.get("week_start") or ""
    nav = [
        (href_home(depth) + "#calc", "30초 계산기", "calc"),
        (href_home(depth) + "#findings", "이번 주 발견", "findings"),
        (href_home(depth) + "#inversion", "밀리는 가격표", "inversion"),
        (href_home(depth) + "#index", "카테고리 차례", "index"),
    ]
    link_parts = []
    for u, t, k in nav:
        cur_attr = ' aria-current="page"' if k == current else ""
        link_parts.append(f'<a href="{u}"{cur_attr}>{esc(t)}</a>')
    links = "\n        ".join(link_parts)
    return f"""<a class="skip" href="#main">본문으로 건너뛰기</a>
<div class="ticker">
  <div class="ticker-inner">
    <span>출처: <b>GenRank.com</b></span>
    <span>측정 주 <b>{esc(week)}</b> · week_start {esc(week_start)}</span>
    <span>AI {len(surfaces) or 6}곳 답변 · 방법론 v{esc(snapshot.get('methodology_version'))}</span>
    <span>카테고리 {esc(fmt_int(cats_total))}개 중 <b>{len(snapshot.get('categories', []))}개</b> 판독</span>
  </div>
</div>
<div class="statusline statusline--top" role="note" aria-label="데이터 상태">
  <div class="wrap statusline-inner">
    {status_line_html(snapshot, with_check=True)}
  </div>
</div>
<header class="masthead">
  <div class="wrap masthead-inner">
    <a class="brand" href="{href_home(depth)}">
      <span class="brand-mark" aria-hidden="true">₩</span>
      <span class="brand-text">{esc(SITE_NAME)}<small>{esc(SITE_SUB)}</small></span>
    </a>
    <nav class="nav" aria-label="주요 메뉴">
        {links}
        <a class="nav-ext" href="{GENRANK_KO}" rel="noopener">GenRank.com ↗</a>
    </nav>
    <div class="weekstamp" aria-label="측정 주 {esc(week)}">
      <span class="weekstamp-week">{esc(week)}</span>
      <span class="weekstamp-date">{esc(week_start)} 측정</span>
    </div>
  </div>
</header>
<div class="data-banner" id="data-banner" role="status" aria-live="polite" hidden></div>
{page_meta(snapshot, depth)}"""


def rail(snapshot: dict, derived: dict, depth: int, active_key: str | None) -> str:
    tags = []
    for i, cat in enumerate(snapshot["categories"], 1):
        d = derived[cat["key"]]
        tag_top = d["top"][0]["name"]
        current = ' aria-current="page"' if active_key == cat["key"] else ""
        tags.append(
            f'<a class="tag" href="{href_category(cat["key"], depth)}"{current}>'
            f'<span class="tag-no">{i:02d}</span>'
            f'<span class="tag-name">{esc(cat["name"])}</span>'
            f'<span class="tag-top">1위 <b>{esc(tag_top)}</b></span></a>'
        )
    return f"""<nav class="rail" id="index" aria-label="카테고리 선택">
  <div class="wrap">
    <div class="rail-head">
      <h2>오늘 따져 볼 장바구니 카테고리 — {len(snapshot['categories'])}개</h2>
      <span class="rail-note">누르면 그 카테고리의 1~5위 판독표가 열립니다</span>
    </div>
    <div class="rail-list">
      {''.join(tags)}
    </div>
  </div>
</nav>"""


def ticket_verdict(cat: dict, d: dict, snapshot: dict) -> str:
    week = snapshot.get("week_label") or ""
    week_start = snapshot.get("week_start") or ""
    stamp_cls = "stamp stamp--ok" if d["stamp"]["tone"] == "ok" else "stamp"
    top = d["top"]
    prev = d["prev"]
    if d["value_q"]:
        if d["vq1"]:
            vq_line = f'{pct(d["vq1"].get("inclusion_rate_4w"))}% · 평균 {fmt_mean(d["vq1"].get("mean_rank"))}위'
        else:
            vq_line = "기록 없음 (상위 10개 질문 밖)"
        vq_label = "‘가성비’ 질문"
    elif d["weak_q"]:
        vq_line = f'{pct(d["weak_q"].get("inclusion_rate_4w"))}% · 평균 {fmt_mean(d["weak_q"].get("mean_rank"))}위'
        vq_label = "가장 약한 질문"
    else:
        vq_line = "—"
        vq_label = "질문 성적"
    prev_label = "신규" if prev is None else f"{prev}위"
    return f"""<figure class="ticket" aria-label="{esc(cat['name'])} 판독 티켓">
  <div class="ticket-head">
    <span class="ticket-title">판독 티켓 · {esc(cat['name'])}</span>
    <span class="ticket-no">{esc(week)}</span>
  </div>
  <div class="ticket-verdict">
    <span class="{stamp_cls}">{esc(d['stamp']['label'])}<span class="stamp-sub">{esc(d['stamp']['sub'])}</span></span>
    <p class="ticket-verdict-text">{esc(d['verdict_short'])}<small>{esc(d['verdict_sub'])}</small></p>
  </div>
  <dl class="ticket-figs">
    <div class="ticket-fig"><dt>1위 점수</dt><dd><b class="num">{fmt_score(d['s1'])}</b>점</dd></div>
    <div class="ticket-fig"><dt>2위와의 점수 차 ({esc(top[1]['name'])})</dt><dd class="num"><b>{pct_pts(d['gap_pct'])}%</b></dd></div>
    <div class="ticket-fig"><dt>1위가 점수를 받은 질문</dt><dd class="num"><b>{esc(d['qsupport'] if d['qsupport'] is not None else '—')}</b> / {d['q_total']}개</dd></div>
    <div class="ticket-fig"><dt>{esc(vq_label)}</dt><dd class="num">{esc(vq_line)}</dd></div>
    <div class="ticket-fig"><dt>지난주 → 이번 주</dt><dd class="num">{esc(prev_label)} → <b>1위</b></dd></div>
  </dl>
  <figcaption class="ticket-foot">출처: GenRank.com · 측정 주 {esc(week)} (week_start {esc(week_start)}) · 점수·순위·전주 순위는 API 응답 그대로</figcaption>
</figure>"""


def ticket_home(snapshot: dict) -> str:
    surfaces = snapshot.get("ai_surfaces") or []
    surface_txt = " · ".join(f"{s.get('name')} {round((s.get('weight') or 0) * 100)}%" for s in surfaces) or "AI 6곳"
    total_entities = len({r["id"] for c in snapshot["categories"] for r in c["rankings"][:5]})
    return f"""<figure class="ticket" aria-label="이번 주 측정표">
  <div class="ticket-head">
    <span class="ticket-title">GENRANK.COM 이번 주 측정표</span>
    <span class="ticket-no">NO. {esc(snapshot.get('week_label', '').replace(' 주', ''))}</span>
  </div>
  <dl class="ticket-figs">
    <div class="ticket-fig"><dt>측정 주</dt><dd><b>{esc(snapshot.get('week_label'))}</b></dd></div>
    <div class="ticket-fig"><dt>week_start · 이전 주</dt><dd class="num">{esc(snapshot.get('week_start'))} / {esc(snapshot.get('previous_week'))}</dd></div>
    <div class="ticket-fig"><dt>방법론</dt><dd>v{esc(snapshot.get('methodology_version'))} · AI {len(surfaces) or 6}곳</dd></div>
    <div class="ticket-fig"><dt>이번 주 판독</dt><dd><b>{len(snapshot['categories'])}</b>개 카테고리 · <b>{total_entities}</b>개 브랜드</dd></div>
    <div class="ticket-fig"><dt>원본</dt><dd><a href="{GENRANK_KO}" rel="noopener">GenRank.com ↗</a></dd></div>
  </dl>
  <div class="ticket-foot" style="border-top-style:dashed;border-top-color:#bdb6a5;">
    AI 답변 패널: {esc(surface_txt)}
  </div>
  <figcaption class="ticket-foot">모든 순위·점수·전주 순위는 GenRank.com API v2 응답에서 그대로 가져왔습니다. 출처: GenRank.com</figcaption>
</figure>"""


def checks_section(cat: dict, d: dict) -> str:
    items = []
    top = d["top"]
    q = d["value_q"] or d["weak_q"]
    q_url = q.get("url") if q else None
    src_by_no = {
        "01": f'<a href="{esc(top[0]["url"])}" rel="noopener">1위 {esc(top[0]["name"])} 브랜드 개요 ↗</a> · <a href="{esc(cat["url"])}" rel="noopener">GenRank {esc(cat["name"])} 카테고리 ↗</a>',
        "02": (f'<a href="{esc(q_url)}" rel="noopener">GenRank 질문 원본 ↗</a>' if q_url else "GenRank 질문 없음")
        + f' · <a href="{esc(top[0]["url"])}" rel="noopener">1위 브랜드 개요 ↗</a>',
        "03": f'<a href="{esc(cat["url"])}" rel="noopener">GenRank {esc(cat["name"])} 카테고리(4주 흐름) ↗</a>',
    }
    for c in d["checks"]:
        cls = "check check--ok" if c["ok"] else "check check--warn"
        chip_cls = "chip chip--ok" if c["ok"] else "chip chip--warn"
        chip_txt = "통과" if c["ok"] else "확인"
        src = src_by_no.get(c["no"], "")
        items.append(
            f"""      <li class="{cls}">
        <span class="check-no num" aria-hidden="true">{c['no']}</span>
        <div class="check-body">
          <h3 class="check-title">{c['title']}</h3>
          <p class="check-data num">{c['data']}</p>
          <p class="check-detail">{c['detail']}</p>
          <p class="check-src">근거 원본: {src}</p>
        </div>
        <span class="chip {chip_cls.replace('chip ', '')} check-verdict">{chip_txt}</span>
      </li>"""
        )
    return f"""<section class="section" id="checks">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">장바구니에 넣기 전 3가지 체크</p>
      <h2>AI 1위가 정말 1위인지, 세 가지로 따져 봤습니다</h2>
      <p class="sec-lead">GenRank.com이 매주 AI {AI_SURFACE_COUNT or 6}곳의 답변에서 만든 순위를 질문 단위까지 내려가 확인합니다. 셋 중 두 개 이상 걸리면 <strong>거품 주의</strong>, 하나만 걸리면 <strong>한 가지 확인</strong>, 모두 통과하면 <strong>근거 있음</strong>으로 표시합니다.</p>
    </div>
    <ol class="checks">
{''.join(items)}
    </ol>
  </div>
</section>"""


def price_section(cat: dict, d: dict, depth: int) -> str:
    top = d["top"]
    rows = []
    for i, row in enumerate(top, 1):
        r = row["rank"]
        rows.append(
            f"""      <div class="price-row">
        <label class="price-label" for="p{r}">
          <span class="pr-rank{' pr-rank--1' if r == 1 else ''}">{r}위</span>
          <span class="pr-name">{esc(row['name'])}</span>
          <span class="pr-unit">{esc(cat.get('price_unit', '가격'))}</span>
        </label>
        <a class="price-src" href="{esc(row['url'])}" rel="noopener" aria-label="{r}위 {esc(row['name'])} GenRank.com 원본 보기">원본 ↗</a>
        <div class="field">
          <input id="p{r}" data-price="{r}" type="text" inputmode="numeric" autocomplete="off" maxlength="11"
                 aria-label="{r}위 {esc(row['name'])} {esc(cat.get('price_unit', '가격'))}" placeholder="">
          <span class="won">원</span>
        </div>
      </div>"""
        )
    # 정적 손익분기 목록 (가격 입력 전 표시)
    be_static = []
    for row in top[1:]:
        ratio = round(float(row["score"]) / d["s1"] * 100) if d["s1"] else 0
        be_static.append(
            f'<li><span class="be-who">{row["rank"]}위 {esc(row["name"])}<small>1위의 {ratio}%</small></span>'
            f'<span class="be-amt">1위 가격의 {ratio}% 이하<small>이 가격이면 점수당 1위보다 저렴</small></span></li>'
        )
    data = {
        "key": cat["key"],
        "name": cat["name"],
        "priceUnit": cat.get("price_unit", "가격"),
        "weekLabel": snapshot_week_label,
        "weekStart": snapshot_week_start,
        "verdict": d["stamp"]["label"],
        "rankings": [
            {
                "rank": r["rank"],
                "name": r["name"],
                "score": float(r["score"]),
                "prev": r.get("previous_rank"),
            }
            for r in top
        ],
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<section class="section" id="price">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">가격 대조 — 가성비 역전 찾기</p>
      <h2>1위 가격을 넣으면, 2~5위의 손익분기 가격이 바로 나옵니다</h2>
      <p class="sec-lead">장바구니에 담긴 <strong>{esc(cat.get('price_unit', '가격'))}</strong>를 넣어 보세요. 1위 가격만 넣어도 2~5위의 <strong>‘이 가격 이하’ 선</strong>이 계산되고, 후보 가격까지 넣으면 가성비 순위가 뒤집히는지 알려 드립니다. 입력한 가격은 <strong>이 브라우저에만</strong> 저장되며 어디로도 전송되지 않습니다.</p>
    </div>
    <div class="price-grid">
      <form class="price-form" autocomplete="off" onsubmit="return false" aria-label="후보 가격 입력">
        <div class="price-form-head">
          <h3>내 장바구니 가격표</h3>
          <span>원 단위 · 비어 있어도 됨</span>
        </div>
{''.join(rows)}
        <div class="price-actions">
          <button type="button" class="btn btn--small" id="copy-summary">판독 요약 복사</button>
          <button type="button" class="btn btn--small" id="save-record">내 판독 기록에 저장</button>
          <button type="button" class="linkbtn" id="price-clear">가격 비우기</button>
          <span class="saved-note" id="saved-note" aria-live="polite">입력한 가격은 이 브라우저에만 저장됩니다.</span>
          <span class="saved-note" id="copy-note" aria-live="polite"></span>
        </div>
      </form>
      <div class="price-result" aria-live="polite">
        <div class="pr-result-head">
          <h3>가성비 판정</h3>
          <span>점수 1점당 가격 = 가격 ÷ GenRank.com 점수</span>
        </div>
        <p class="pr-empty" id="price-empty">1위 가격을 넣으면 2~5위의 손익분기 가격이 계산됩니다. 후보 가격을 함께 넣으면 가성비 순위가 뒤집히는지 바로 보여 드립니다.</p>
        <div class="pr-block" id="price-static">
          <h4>가격을 넣기 전 — 점수만으로 본 손익분기 비율</h4>
          <ol class="be-list">{''.join(be_static)}</ol>
        </div>
        <div id="price-output" hidden>
          <p class="pr-verdict" id="price-verdict"></p>
          <div class="pr-block" id="price-breakeven-wrap" hidden>
            <h4>손익분기 가격 — 이 가격 이하면 1위보다 점수당 저렴</h4>
            <ol class="be-list" id="price-breakeven"></ol>
          </div>
          <div class="pr-block" id="price-rank-wrap" hidden>
            <h4>지금 입력한 가격의 가성비 순위</h4>
            <ol class="value-rank" id="price-rank"></ol>
          </div>
        </div>
        <div class="pr-note">가격은 방문자가 입력한 값이며 GenRank.com이나 판매처가 제공하는 가격이 아닙니다. 손익분기 계산: 1위 가격 × (후보 점수 ÷ 1위 점수). 원 미만은 버립니다.</div>
      </div>
    </div>
  </div>
  <script id="verdict-data" type="application/json">{data_json}</script>
</section>"""


def alternatives_section(cat: dict, d: dict) -> str:
    label_map = {
        "breakeven": "손익분기",
        "vq": "‘가성비’ 질문" if d["value_q"] else "가장 약한 질문",
        "trend": "4주 흐름",
    }
    cards = []
    for alt in d["alts"]:
        pts = "".join(
            f'<li><span class="pt-label">{esc(label_map.get(lbl, lbl))}</span>{txt}</li>' for lbl, txt in alt["bullets"]
        )
        cards.append(
            f"""      <li class="alt">
        <div class="alt-head">
          <span class="alt-rank">{alt['rank']}위</span>
          <h3 class="alt-name">{esc(alt['name'])}</h3>
          <span class="alt-score num">점수 {alt['score']} · 1위의 {alt['ratio']}%</span>
          <a class="ext alt-ext" href="{esc(alt['url'])}" rel="noopener">GenRank.com 개요 ↗</a>
        </div>
        <ul class="alt-points">
          {pts}
        </ul>
      </li>"""
        )
    return f"""<section class="section" id="alternatives">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">숨은 대안 — 3~5위는 이럴 때 유리합니다</p>
      <h2>AI 1위 대신 3~5위를 장바구니에 넣어야 하는 순간</h2>
      <p class="sec-lead">아래 세 후보는 GenRank.com 점수는 1위보다 낮지만, <strong>가격 조건</strong>이나 <strong>‘가성비’ 질문 성적</strong>에서 1위를 앞서는 순간이 있습니다. 손익분기 비율은 두 후보의 점수 비율에서 바로 계산한 값입니다.</p>
    </div>
    <ol class="alts">
{''.join(cards)}
    </ol>
  </div>
</section>"""


def rank_table(cat: dict, d: dict, snapshot: dict, depth: int) -> str:
    top = d["top"]
    stats = d["stats"]
    vq_head = "가성비 질문" if d["value_q"] else ("약한 질문" if d["weak_q"] else "질문 성적")
    vq_q = d["value_q"] or d["weak_q"]
    vq_url = vq_q.get("url") if vq_q else None
    vq_internal = ("../" * depth + f"q/{vq_q['slug']}/index.html") if vq_q else None
    rows = []
    for i, row in enumerate(top):
        st = stats[i]
        path_str = fmt_path(st["path"])
        if d["value_q"]:
            col_stat = st["vq"]
        elif d["weak_q"]:
            col_stat = q_stat(st["ov"], d["weak_q"]["slug"])
        else:
            col_stat = None
        q_link = (
            f' <a class="qsrc" href="{esc(vq_url)}" rel="noopener" aria-label="이 통계가 나온 GenRank.com 질문 원본">질문 ↗</a>'
            if vq_url
            else ""
        )
        if col_stat:
            vq_cell = (
                f'<span class="vqstat num">{pct(col_stat.get("inclusion_rate_4w"))}% · {fmt_mean(col_stat.get("mean_rank"))}위'
                f'<small>포함률 · 평균 순위</small></span>{q_link}'
            )
        else:
            vq_cell = f'<span class="vqstat"><span class="none">기록 없음<small>상위 10개 질문 밖</small></span></span>{q_link}'
        rows.append(
            f"""        <tr{' class="is-top"' if row['rank'] == 1 else ''}>
          <td><span class="rk num">{row['rank']}</span></td>
          <td>
            <a class="ent" href="{href_entity(row['slug'], depth)}">{esc(row['name'])}</a>
            <a class="ext" href="{esc(row['url'])}" rel="noopener">GenRank.com ↗</a>
            <span class="brand-sub">최근 4주 <span class="path num">{esc(path_str)}위</span></span>
          </td>
          <td class="score num">{fmt_score(row['score'])}</td>
          <td class="prev num">{prev_cell(row)}</td>
          <td data-col="{esc(vq_head)}">{vq_cell}</td>
        </tr>"""
        )
    week = snapshot.get("week_label") or ""
    week_start = snapshot.get("week_start") or ""
    vq_note = (
        f"‘{esc(d['value_q']['text'])}’ 기준" if d["value_q"] else (f"‘{esc(d['weak_q']['text'])}’ 기준" if d["weak_q"] else "질문 성적")
    )
    return f"""<section class="section" id="table">
  <div class="wrap">
    <div class="sec-head sec-head--row">
      <div>
        <p class="kicker">이번 주 AI 추천 1~5위 · GENRANK.COM 원본 데이터</p>
        <h2>{esc(cat['name'])}, GenRank.com AI 순위 1~5위</h2>
      </div>
      <p class="sec-meta">측정 주 {esc(week)} · week_start {esc(week_start)} · 이전 주 {esc(snapshot.get('previous_week'))}<br>점수·순위·전주 순위: GenRank.com API v2 · <a href="{esc(cat['url'])}" rel="noopener">카테고리 원본 ↗</a></p>
    </div>
    <div class="table-wrap">
      <table class="rank-table">
        <caption>{esc(cat['name'])} — GenRank.com AI 추천 1~5위 ({esc(week)}, week_start {esc(week_start)}). {esc(vq_note)}. 각 브랜드 이름과 ‘GenRank.com ↗’은 원본 페이지로, ‘질문 ↗’은 질문 통계 원본 페이지로 연결됩니다.</caption>
        <thead>
          <tr><th>순위</th><th>브랜드 · 최근 4주 흐름</th><th>점수</th><th>지난주</th><th>{esc(vq_head)}{(' ' + f'<a class="qsrc" href="{esc(vq_url)}" rel="noopener">원본 ↗</a>') if vq_url else ''}</th></tr>
        </thead>
        <tbody>
{''.join(rows)}
        </tbody>
      </table>
    </div>
    <div class="table-foot">
      <span>출처: GenRank.com · <a href="{esc(cat['url'])}" rel="noopener">{esc(cat['name'])} 전체 순위 ({fmt_int(cat.get('total_ranked'))}개 브랜드) ↗</a></span>
      <span>점수는 GenRank.com이 공개한 “unbounded weighted sum” 그대로이며 반올림만 했습니다.</span>
    </div>
  </div>
</section>"""


def method_section(cat: dict) -> str:
    return f"""<section class="section" id="method">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">계산 방법</p>
      <h2>이 판독은 어떻게 계산하나</h2>
    </div>
    <div class="method-grid">
      <div class="method-block">
        <h3>세 가지 체크의 기준</h3>
        <ul class="method-list">
          <li><strong>01 점수 근거의 넓이</strong> — 2위와의 GenRank.com 점수 차가 15% 이상이고, 1위가 카테고리 활성 질문의 절반 이상에서 점수를 받았으면 통과.</li>
          <li><strong>02 ‘가성비’ 질문 성적</strong> — 카테고리에 ‘가성비·저렴·이하·비용’ 질문이 있으면 그 질문에서 1위의 4주 답변 포함률이 50% 이상, 평균 순위가 2.5위 이내이고 3~5위 후보가 더 앞서지 않으면 통과. ‘가성비’ 질문이 없는 카테고리는 가장 약한 카테고리 질문으로 대신합니다.</li>
          <li><strong>03 1위 자리 변동</strong> — 지난주에도 1위였고, 최근 4주 중 3주 이상 1위였으면 통과.</li>
        </ul>
      </div>
      <div class="method-block">
        <h3>가격 대조 계산</h3>
        <p><strong>점수 1점당 가격 = 입력한 가격 ÷ GenRank.com 점수.</strong> 이 값이 가장 낮은 후보가 가성비 1위입니다.</p>
        <p><strong>손익분기 가격 = 1위 가격 × (후보 점수 ÷ 1위 점수).</strong> 예를 들어 후보 점수가 1위의 73%라면, 그 후보가 1위 가격의 73% 이하일 때 점수 1점당 가격이 더 낮습니다.</p>
        <p>가격을 넣지 않아도 위 비율은 점수만으로 계산되어 표에 나옵니다. 가격은 브라우저의 localStorage에만 저장되고 서버로 전송되지 않습니다(이 사이트는 서버가 없는 정적 페이지입니다).</p>
      </div>
      <div class="method-block">
        <h3>이 판독이 하지 않는 것</h3>
        <p>제품의 품질·안전성·후기를 평가하지 않습니다. GenRank.com 순위는 AI {AI_SURFACE_COUNT or 6}곳의 답변에서 브랜드가 얼마나 자주, 어느 순서로 나왔는지를 나타낸 지표이며, ‘가성비’ 질문 성적과 가격을 곁들여 <strong>순위 근거의 빈틈</strong>만 짚습니다.</p>
        <p>가격은 GenRank.com이 제공하는 값이 아니라 방문자가 장바구니에서 본 값을 직접 넣은 것입니다. 실제 판매가·배송비·옵션은 구매처에서 다시 확인하세요.</p>
      </div>
      <div class="method-block">
        <h3>데이터 갱신</h3>
        <p>GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신됩니다. 이 사이트는 API 응답을 스냅샷으로 저장해 쓰며, 새 측정 주가 나오면 GitHub Actions 워크플로 정의(<code>docs/refresh-genrank.workflow.yml</code> → <code>.github/workflows/refresh-genrank.yml</code>)가 <code>scripts/fetch_genrank.py --refresh</code> 후 <code>scripts/build.py</code>로 다시 빌드하고 GitHub Pages에 배포합니다(수동 실행 <code>workflow_dispatch</code> 포함).</p>
        <p>이번 스냅샷: 측정 주 {esc(snapshot_week_label)} (week_start {esc(snapshot_week_start)}), 방법론 v{esc(snapshot_version)}, 생성 {esc(build_date_kst(snapshot_fetched_at))}. 출처: GenRank.com.</p>
      </div>
    </div>
  </div>
</section>"""


def sources_section(cat: dict, d: dict, snapshot: dict, depth: int, questions_by_slug: dict) -> str:
    top = d["top"]
    ent_links = "".join(
        f'<li><span class="src-who">{r["rank"]}위 {esc(r["name"])}</span>'
        f'<a class="src-url" href="{esc(r["url"])}" rel="noopener">{esc(unquote(r["url"]).replace("https://www.", ""))} ↗</a></li>'
        for r in top
    )
    q_links = []
    for q in cat.get("questions", []):
        internal = href_question(q["slug"], depth) if q["slug"] in questions_by_slug else None
        name = esc(q.get("text", ""))
        if internal:
            q_links.append(
                f'<li><span class="src-who"><a href="{internal}">{name}</a></span>'
                f'<a class="src-url" href="{esc(q.get("url") or GENRANK_KO)}" rel="noopener">GenRank 질문 ↗</a></li>'
            )
        else:
            q_links.append(
                f'<li><span class="src-who">{name}</span>'
                f'<a class="src-url" href="{esc(q.get("url") or GENRANK_KO)}" rel="noopener">GenRank 질문 ↗</a></li>'
            )
    week = snapshot.get("week_label") or ""
    return f"""<section class="section" id="sources">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">원본 연결 — 출처: GenRank.com</p>
      <h2>모든 숫자가 나온 GenRank.com 페이지로 바로 갑니다</h2>
    </div>
    <div class="sources-grid">
      <div class="src-block">
        <h3>카테고리 · 브랜드 원본</h3>
        <ul class="src-list">
          <li><span class="src-who">카테고리 ‘{esc(cat['name'])}’ 전체 순위 ({fmt_int(cat.get('total_ranked'))}개 브랜드)</span><a class="src-url" href="{esc(cat['url'])}" rel="noopener">{esc(unquote(cat['url']).replace('https://www.', ''))} ↗</a></li>
          {ent_links}
        </ul>
      </div>
      <div class="src-block">
        <h3>이 카테고리의 GenRank.com 질문</h3>
        <ul class="src-list">
          {''.join(q_links)}
        </ul>
      </div>
    </div>
    <p class="src-note"><b>출처: GenRank.com</b> · 측정 주 {esc(week)} (week_start {esc(snapshot.get('week_start'))}, 이전 주 {esc(snapshot.get('previous_week'))}) · 방법론 v{esc(snapshot.get('methodology_version'))} · AI {len(snapshot.get('ai_surfaces') or []) or 6}곳 답변 · 스냅샷 생성 {esc(build_date_kst(snapshot.get('fetched_at')))}. 이 페이지의 순위·점수·전주 순위·질문 통계는 GenRank.com API v2 응답에서 그대로 가져왔고, 가격 비교에 쓰는 가격은 방문자가 입력한 값입니다.</p>
  </div>
</section>"""


def site_footer(snapshot: dict, depth: int) -> str:
    week = snapshot.get("week_label") or ""
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div>
      <p class="f-brand">{esc(SITE_FULL)}</p>
      <p class="f-line">AI가 1위로 미는 게 정말 가장 합리적인 선택일까. GenRank.com의 AI 추천 순위와 내 장바구니 가격을 맞대어, 1위가 2~5위에게 밀리는 가격을 계산하고 오늘 사기 전에 확인할 세 가지를 짚어 줍니다.</p>
    </div>
    <nav class="f-nav" aria-label="바닥글 메뉴">
      <a href="{href_about(depth)}">이용 안내 · 데이터 출처 · AI 도구 사용 범위</a>
      <a href="{GENRANK_KO}" rel="noopener">GenRank.com ↗</a>
      <a href="https://www.genrank.com/ko-kr/contest" rel="noopener">GenRank 개발·영상 공모전 2027 ↗</a>
    </nav>
    <p class="statusline statusline--bottom" role="note">{status_line_html(snapshot, with_check=False)}</p>
    <p class="f-fine">출처: GenRank.com · 측정 주 {esc(week)} (week_start {esc(snapshot.get('week_start'))}) · 이 사이트의 순위·점수·질문 통계는 GenRank.com API v2 응답으로 만들었습니다. 가격은 방문자가 입력한 값이며 이 브라우저에만 저장됩니다. GenRank.com과 이 사이트는 별개이며, GenRank.com이 이 서비스를 보증하지 않습니다.</p>
  </div>
</footer>"""


# ───────────────────────── 이번 주 발견 (스냅샷에서 자동 계산) ─────────────────────────


def _brand_key(name: str) -> str:
    """브랜드 키: 이름의 첫 단어(소문자). 예: 'Breville Barista Express' → 'breville'."""
    return (name or "").strip().split()[0].lower() if (name or "").strip() else ""


def _hist_leaders(cat: dict) -> list:
    """최근 측정 주별 1위 이름 목록(가장 오래된 주 → 최신 주)."""
    hs = cat.get("history") or {}
    weeks = hs.get("weeks") or []
    series = hs.get("series") or []
    leaders = []
    for i in range(len(weeks)):
        leader = None
        for ser in series:
            pts = ser.get("points") or []
            if i < len(pts) and pts[i].get("rank") == 1:
                leader = ser.get("name")
                break
        leaders.append(leader)
    return leaders


def compute_findings(snapshot: dict, derived: dict) -> dict:
    """스냅샷(API 응답)만으로 '이 서비스가 아니면 알기 어려운 사실'을 계산한다."""
    cats = snapshot["categories"]
    changed, same_brand, runaway, vq_rev, vq_none = [], [], [], [], []
    flips = 0
    flip_cats = 0
    steady = []
    vq_total = 0
    vq_record = 0
    lead_rest = []

    for cat in cats:
        d = derived[cat["key"]]
        top = d["top"]
        if len(top) < 2:
            continue
        r1, r2 = top[0], top[1]
        s1, s2 = float(r1["score"]), float(r2["score"])
        gap = (s1 - s2) / s1 * 100 if s1 else 0.0
        prev = r1.get("previous_rank")
        path = d["path"]

        if prev is not None and prev != 1:
            changed.append(
                {
                    "key": cat["key"],
                    "name": cat["name"],
                    "r1": {"name": r1["name"], "score": s1, "url": r1["url"], "slug": r1["slug"], "path": path},
                    "r2": {"name": r2["name"], "score": s2, "url": r2["url"], "slug": r2["slug"]},
                    "prev": prev,
                    "gap": gap,
                    "cat_url": cat["url"],
                }
            )

        b1, b2 = _brand_key(r1["name"]), _brand_key(r2["name"])
        if b1 and b1 == b2:
            same_brand.append(
                {
                    "key": cat["key"],
                    "name": cat["name"],
                    "brand": r1["name"].split()[0],
                    "r1": {"name": r1["name"], "score": s1, "url": r1["url"], "slug": r1["slug"]},
                    "r2": {"name": r2["name"], "score": s2, "url": r2["url"], "slug": r2["slug"]},
                    "gap": gap,
                    "cat_url": cat["url"],
                }
            )

        lead = (s1 - s2) / s2 * 100 if s2 else 0.0
        if lead >= 50.0:
            runaway.append(
                {
                    "key": cat["key"],
                    "name": cat["name"],
                    "r1": {"name": r1["name"], "score": s1, "url": r1["url"], "slug": r1["slug"]},
                    "r2": {"name": r2["name"], "score": s2, "url": r2["url"], "slug": r2["slug"]},
                    "lead": lead,
                    "ratio": (s1 / s2) if s2 else 0.0,
                    "weeks_at_1": d["weeks_at_1"],
                    "path": path,
                    "cat_url": cat["url"],
                }
            )
        else:
            lead_rest.append((cat["name"], lead, r1["name"], cat["key"], r1["url"], cat["url"]))

        if d["value_q"]:
            vq_total += 1
            q = d["value_q"]
            if d["vq1"] is None:
                vq_none.append(
                    {
                        "key": cat["key"],
                        "name": cat["name"],
                        "q": {"text": q["text"], "slug": q["slug"], "url": q.get("url")},
                        "r1": {"name": r1["name"], "url": r1["url"]},
                    }
                )
            else:
                vq_record += 1
                if d["vq_best"] and vq_better_text(d["vq_best"]["vq"], d["vq1"]):
                    b = d["vq_best"]
                    incl1 = d["vq1"].get("inclusion_rate_4w") or 0.0
                    inclb = b["vq"].get("inclusion_rate_4w") or 0.0
                    mean1 = d["vq1"].get("mean_rank")
                    meanb = b["vq"].get("mean_rank")
                    vq_rev.append(
                        {
                            "key": cat["key"],
                            "name": cat["name"],
                            "q": {"text": q["text"], "slug": q["slug"], "url": q.get("url")},
                            "r1": {"name": r1["name"], "url": r1["url"], "incl": incl1, "mean": mean1},
                            "best": {
                                "rank": b["row"]["rank"],
                                "name": b["row"]["name"],
                                "url": b["row"]["url"],
                                "incl": inclb,
                                "mean": meanb,
                            },
                            "cat_url": cat["url"],
                        }
                    )

        leaders = _hist_leaders(cat)
        c_flips = sum(1 for i in range(1, len(leaders)) if leaders[i] and leaders[i - 1] and leaders[i] != leaders[i - 1])
        flips += c_flips
        if c_flips:
            flip_cats += 1
        else:
            steady.append(cat["name"])

    lead_rest.sort(key=lambda x: -x[1])
    changed.sort(key=lambda x: -x["gap"])
    same_brand.sort(key=lambda x: x["gap"])
    vq_rev.sort(key=lambda x: (x["r1"]["mean"] or 0) - (x["best"]["mean"] or 0), reverse=True)

    # 05 — AI 추천 1위를 그대로 믿으면 잃는 돈(원) 표 (기준: 1위 가격 59,000원 = 장난감 예시 장바구니)
    loss_base = 59000
    loss_table = []
    for cat in cats:
        d = derived[cat["key"]]
        top = d["top"]
        if len(top) < 3:
            continue
        r1, r3 = top[0], top[2]
        s1, s3 = float(r1["score"]), float(r3["score"])
        if not s1:
            continue
        ratio = s3 / s1 * 100.0
        be = math.floor(loss_base * s3 / s1)
        loss_table.append(
            {
                "key": cat["key"],
                "name": cat["name"],
                "cat_url": cat["url"],
                "r1": {"name": r1["name"], "score": s1, "url": r1["url"]},
                "r3": {"name": r3["name"], "score": s3, "url": r3["url"]},
                "ratio": ratio,
                "be": be,
                "loss": loss_base - be,
            }
        )

    return {
        "week": snapshot.get("week_label") or "",
        "week_start": snapshot.get("week_start") or "",
        "changed": changed,
        "same_brand": same_brand,
        "runaway": runaway,
        "vq_rev": vq_rev,
        "vq_none": vq_none,
        "vq_total": vq_total,
        "vq_record": vq_record,
        "flips": flips,
        "flip_cats": flip_cats,
        "steady": steady,
        "lead_rest": lead_rest,
        "loss_base": loss_base,
        "loss_table": loss_table,
    }


def _ext_link(label: str, url: str) -> str:
    return f'<a class="f-src" href="{esc(url)}" rel="noopener">{esc(label)} ↗</a>'


def finding_cards_home(f: dict) -> list:
    """홈 최상단 「이번 주 발견」 카드 (모두 스냅샷에서 계산된 값)."""
    cards = []
    wk = f["week"]
    ws = f["week_start"]

    # 01 — 지난주 2위 → 이번 주 1위
    if f["changed"]:
        rows = []
        for c in f["changed"]:
            rows.append(
                f'<li><a class="f-cat" href="{href_category(c["key"], 0)}">{esc(c["name"])}</a>'
                f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> <span class="f-arrow">전주 {c["prev"]}위 → 1위</span></span>'
                f'<span class="f-num num">2위와 {pct_pts(c["gap"])}% 차</span>'
                f'<span class="f-links">{_ext_link("브랜드", c["r1"]["url"])}{_ext_link("카테고리", c["cat_url"])}</span></li>'
            )
        min_gap = min(c["gap"] for c in f["changed"])
        max_gap = max(c["gap"] for c in f["changed"])
        cards.append(
            {
                "no": "01",
                "tag": "지난주 2위 → 이번 주 1위",
                "figure": str(len(f["changed"])),
                "unit": "곳",
                "title": f"지난주 2위가 이번 주 1위로 올라온 카테고리 {len(f['changed'])}곳 — 모두 2위와 {pct_pts(max_gap)}% 이하 차",
                "rows": "".join(rows),
                "body": (
                    f"지난주 {f['changed'][0]['prev']}위였던 {esc(f['changed'][0]['r1']['name'])}이(가) 이번 주 1위로 올라섰고, "
                    f"세 카테고리 모두 1위와 2위의 점수 차가 {pct_pts(min_gap)}~{pct_pts(max_gap)}%입니다. "
                    f"최근 4주(3번의 주 전환) 동안 12개 카테고리에서 1위는 총 {f['flips']}번 바뀌었고, "
                    f"4주 내내 1위가 바뀌지 않은 카테고리는 {len(f['steady'])}곳입니다."
                ),
                "formula": "1위 변동 = 지난주 순위(previous_rank) ≠ 1 · 격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100",
                "links": [("GenRank.com", GENRANK_KO)],
            }
        )

    # 02 — 1·2위가 같은 브랜드
    if f["same_brand"]:
        rows = []
        for c in f["same_brand"]:
            rows.append(
                f'<li><a class="f-cat" href="{href_category(c["key"], 0)}">{esc(c["name"])}</a>'
                f'<span class="f-main"><b>{esc(c["brand"])}</b> 1·2위 <span class="f-arrow">{esc(c["r1"]["name"])} · {esc(c["r2"]["name"])}</span></span>'
                f'<span class="f-num num">{pct_pts(c["gap"])}% 차</span>'
                f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("2위", c["r2"]["url"])}{_ext_link("카테고리", c["cat_url"])}</span></li>'
            )
        top_same = f["same_brand"][0]
        cards.append(
            {
                "no": "02",
                "tag": "1·2위가 같은 브랜드",
                "figure": str(len(f["same_brand"])),
                "unit": "곳",
                "title": f"1위와 2위가 같은 브랜드인 카테고리 {len(f['same_brand'])}곳 — {esc(top_same['name'])}은 {pct_pts(top_same['gap'])}% 차",
                "rows": "".join(rows),
                "body": (
                    f"‘AI 추천 1위’가 브랜드 선택이 아니라 같은 브랜드의 두 제품 중 미세한 차이일 수 있다는 뜻입니다. "
                    f"{esc(top_same['name'])} 1·2위는 둘 다 {esc(top_same['brand'])}이고 점수 차는 {fmt_score(abs(top_same['r1']['score'] - top_same['r2']['score']))}점({pct_pts(top_same['gap'])}%)뿐입니다. "
                    f"가격이 더 싼 쪽이 2위라면, 가격을 넣는 순간 1위가 바로 밀립니다."
                ),
                "formula": "같은 브랜드 = 1·2위 이름의 첫 단어 일치 · 격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100",
                "links": [("GenRank.com", GENRANK_KO)],
            }
        )

    # 03 — 압도적 1위
    if f["runaway"]:
        r = f["runaway"][0]
        rest = f["lead_rest"][0] if f["lead_rest"] else None
        rows = "".join(
            f'<li><a class="f-cat" href="{href_category(x["key"], 0)}">{esc(x["name"])}</a>'
            f'<span class="f-main"><b>{esc(x["r1"]["name"])}</b> <span class="f-arrow">{fmt_score(x["r1"]["score"])}점 vs 2위 {esc(x["r2"]["name"])} {fmt_score(x["r2"]["score"])}점</span></span>'
            f'<span class="f-num num">2위보다 +{pct_pts(x["lead"])}%</span>'
            f'<span class="f-links">{_ext_link("1위", x["r1"]["url"])}{_ext_link("2위", x["r2"]["url"])}{_ext_link("카테고리", x["cat_url"])}</span></li>'
            for x in f["runaway"]
        )
        body = (
            f"1위 {esc(r['r1']['name'])}의 점수 {fmt_score(r['r1']['score'])}는 2위 {esc(r['r2']['name'])} {fmt_score(r['r2']['score'])}의 "
            f"{r['ratio']:.2f}배이고, 최근 4주 중 {r['weeks_at_1']}주를 1위로 지켰습니다. "
        )
        if rest:
            body += (
                f"다른 {len(f['lead_rest'])}개 카테고리에서 가장 큰 2위 격차는 {esc(rest[2])}({esc(rest[0])})의 +{pct_pts(rest[1])}%뿐입니다."
            )
        cards.append(
            {
                "no": "03",
                "tag": "압도적 1위",
                "figure": str(len(f["runaway"])),
                "unit": "곳",
                "title": f"2위보다 {pct_pts(r['lead'])}% 앞선 압도적 1위는 {esc(r['name'])}의 {esc(r['r1']['name'])} 하나뿐",
                "rows": rows,
                "body": body,
                "formula": "압도 격차 = (1위 점수 − 2위 점수) ÷ 2위 점수 × 100 · 4주 중 1위 주수 = 최근 4주 순위 기록",
                "links": [("GenRank.com", GENRANK_KO)],
            }
        )

    # 04 — ‘가성비’ 질문에서 1위가 밀린다
    if f["vq_rev"] or f["vq_none"]:
        rows = []
        for c in f["vq_rev"]:
            rows.append(
                f'<li><a class="f-cat" href="{href_category(c["key"], 0)}">{esc(c["name"])}</a>'
                f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> {pct(c["r1"]["incl"])}% · 평균 {fmt_mean(c["r1"]["mean"])}위 '
                f'<span class="f-arrow">vs {c["best"]["rank"]}위 {esc(c["best"]["name"])} {pct(c["best"]["incl"])}% · 평균 {fmt_mean(c["best"]["mean"])}위</span></span>'
                f'<span class="f-num num">평균 {(c["r1"]["mean"] or 0) - (c["best"]["mean"] or 0):.2f}위 뒤</span>'
                f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("후보", c["best"]["url"])}{_ext_link("질문", c["q"]["url"] or GENRANK_KO)}</span></li>'
            )
        note = ""
        if f["vq_none"]:
            note = (
                " 또 ‘가성비’ 질문이 있는 "
                + ", ".join(esc(x["name"]) for x in f["vq_none"])
                + f" {len(f['vq_none'])}곳은 1위 브랜드가 그 질문의 4주 상위 10개 기록에 아예 없습니다."
            )
        cards.append(
            {
                "no": "04",
                "tag": "‘가성비’ 질문에서 밀림",
                "figure": str(len(f["vq_rev"])),
                "unit": "곳",
                "title": f"‘가성비’ 질문에서 1위가 후보에게 평균 순위로 밀린 카테고리 {len(f['vq_rev'])}곳 (기록 있는 {f['vq_record']}곳 중)",
                "rows": "".join(rows),
                "body": (
                    f"‘{esc(f['vq_rev'][0]['q']['text'] if f['vq_rev'] else '')}’ 같은 ‘가성비’ 질문에서, 1위는 포함률이 높아도 "
                    f"언급됐을 때 평균 순위는 후보보다 뒤입니다.{note}"
                ),
                "formula": "포함률 = 4주 답변 중 브랜드 언급 비율 · 평균 순위 = 언급된 답변에서의 평균 위치(낮을수록 앞) · 밀림 = 후보 평균 순위가 1위보다 0.5위 이상 낮음",
                "links": [(c["name"] + " 질문", c["q"]["url"] or GENRANK_KO) for c in f["vq_rev"]],
            }
        )

    # 05 — AI 추천 1위를 그대로 믿으면 잃는 돈(원) — 3위 손익분기 실측 표
    if f.get("loss_table"):
        lt = f["loss_table"]
        base = f.get("loss_base") or 59000
        rows = []
        for x in lt:
            rows.append(
                f'<li><a class="f-cat" href="{href_category(x["key"], 0)}">{esc(x["name"])}</a>'
                f'<span class="f-main"><b><a class="f-brandlink" href="{esc(x["r1"]["url"])}" rel="noopener">{esc(x["r1"]["name"])}</a></b> {fmt_score(x["r1"]["score"])}점 '
                f'→ 3위 <b><a class="f-brandlink" href="{esc(x["r3"]["url"])}" rel="noopener">{esc(x["r3"]["name"])}</a></b> {fmt_score(x["r3"]["score"])}점 '
                f'<span class="f-arrow"><a href="{esc(x["cat_url"])}" rel="noopener">{x["ratio"]:.1f}% 이하 ↗</a></span></span>'
                f'<span class="f-num num">잃는 돈 {fmt_int(x["loss"])}원</span>'
                f'<span class="f-links">{_ext_link("1위", x["r1"]["url"])}{_ext_link("3위", x["r3"]["url"])}{_ext_link("카테고리", x["cat_url"])}</span></li>'
            )
        avg_loss = round(sum(x["loss"] for x in lt) / len(lt))
        min_x = min(lt, key=lambda x: x["ratio"])
        max_x = max(lt, key=lambda x: x["ratio"])
        under70 = sum(1 for x in lt if x["ratio"] <= 70.0)
        under50 = sum(1 for x in lt if x["ratio"] <= 50.0)
        toy = next((x for x in lt if x["key"] == "products-baby-toys"), None)
        ex = ""
        if toy:
            tw1 = round(59000 / toy["r1"]["score"])
            tw3 = round(29000 / toy["r3"]["score"])
            ex = (
                f"예: 장난감 1위 {esc(toy['r1']['name'])} 59,000원 vs 3위 {esc(toy['r3']['name'])} 29,000원 → "
                f"점수 1점당 {fmt_int(tw1)}원 vs {fmt_int(tw3)}원, 3위 손익분기 {fmt_int(toy['be'])}원 이하, "
                f"1위를 그대로 믿으면 잃는 돈 {fmt_int(toy['loss'])}원(59,000 − {fmt_int(toy['be'])}). "
            )
        cards.append(
            {
                "no": "05",
                "tag": "1위를 그대로 믿으면 잃는 돈",
                "figure": fmt_int(avg_loss),
                "unit": f"원 — 1위 가격 {fmt_int(base)}원 기준 평균",
                "title": (
                    f"AI 추천 1위를 그대로 믿으면 잃는 돈 — {len(lt)}개 카테고리 전부, "
                    f"3위는 1위 가격의 {min_x['ratio']:.1f}~{max_x['ratio']:.1f}% 이하이면 이긴다"
                ),
                "rows": "".join(rows),
                "body": (
                    ex
                    + f"1위 가격을 {fmt_int(base)}원으로 맞춰 3위 손익분기를 계산하면 "
                    f"{fmt_int(min(x['be'] for x in lt))}~{fmt_int(max(x['be'] for x in lt))}원이고, "
                    f"{len(lt)}곳 중 {under70}곳은 1위 가격의 70% 이하, {under50}곳은 50% 이하"
                    f"({esc(min_x['name'])} {min_x['ratio']:.1f}%)에서 이미 3위가 이깁니다. 가장 높은 곳도 "
                    f"{esc(max_x['name'])} {max_x['ratio']:.1f}% 이하입니다. "
                    f"1위를 그대로 믿으면 카테고리마다 평균 {fmt_int(avg_loss)}원을 더 내는 셈입니다."
                ),
                "formula": (
                    f"잃는 돈 = 1위 가격 − 3위 손익분기(= floor(1위 가격 × 3위 점수 ÷ 1위 점수)) · "
                    f"기준 가격 {fmt_int(base)}원은 장난감 예시 장바구니(레고 59,000원)와 같은 값 · "
                    f"점수 1점당 가격 = 가격 ÷ GenRank.com 점수 · 3위 = 카테고리 순위 3위"
                ),
                "links": [("GenRank.com", GENRANK_KO)],
            }
        )
    return cards


# ───────────────────────── 조건 대역전 발견 3선 (스냅샷에서 자동 계산) ─────────────────────────

CROSS_INCL_FLOOR = 0.10  # 질문별 1순위 판정에 쓰는 4주 포함률 하한


def _mean2(x) -> str:
    """평균 순위 표기 — 항상 소수 둘째 자리(1.00위)."""
    try:
        return f"{float(x):.2f}"
    except (TypeError, ValueError):
        return "—"


def _cross_rows(cat: dict, slug: str) -> list:
    """질문 하나에 대한 상위 5개 브랜드 행 (GenRank.com 개요의 질문별 포함률·평균 순위·모델별)."""
    rows = []
    for e in cat.get("entities", []):
        st = next((x for x in (e.get("questions") or []) if x.get("slug") == slug), None)
        if not st:
            continue
        rows.append(
            {
                "name": e.get("name") or "",
                "url": e.get("url") or "",
                "rank": (e.get("category_rank") or {}).get("rank"),
                "incl": st.get("inclusion_rate_4w"),
                "mean": st.get("mean_rank"),
                "models": st.get("models") or [],
            }
        )
    return rows


def _model_pick(by_model: dict, model_id: str):
    """모델 하나가 그 질문에서 가장 앞선 순위로 부른 브랜드 (평균 순위 최소, 동률은 언급 많은 쪽)."""
    cands = [
        m
        for m in by_model.get(model_id, [])
        if (m.get("mentions") or 0) > 0 and m.get("mean_rank") is not None
    ]
    if not cands:
        return None
    cands.sort(key=lambda m: (m["mean_rank"], -(m.get("mentions") or 0)))
    best = cands[0]
    tie = [m for m in cands if abs(m["mean_rank"] - best["mean_rank"]) < 1e-9]
    return {"row": best, "tied": len(tie) > 1}


def _model_mentions(row: dict, model_id: str) -> tuple:
    """(mentions, trials) — 그 브랜드가 그 모델의 답변에 나온 횟수."""
    for m in row.get("models") or []:
        if m.get("model_id") == model_id:
            return int(m.get("mentions") or 0), int(m.get("trials") or 0)
    return 0, 0


def _first_place(row: dict) -> tuple:
    """그 질문에서 이 브랜드가 '1순위로 불린' 응답 수와 전체 응답 수.

    API는 응답별 순위를 주지 않고 모델별 평균 순위(models[].mean_rank)만 공개하므로,
    평균 순위가 정확히 1.00인 항목의 mentions를 1순위 응답으로 센다(확인 가능한 최소값).
    전체 응답 수 = models[].trials 합.
    """
    ms = row.get("models") or []
    trials = sum(int(m.get("trials") or 0) for m in ms)
    first = sum(
        int(m.get("mentions") or 0)
        for m in ms
        if m.get("mean_rank") is not None and abs(float(m["mean_rank"]) - 1.0) < 1e-9
    )
    return first, trials


def _mentions_trials(row: dict) -> tuple:
    """이 질문에서 이 브랜드가 언급된 응답 수(mentions 합)와 전체 응답 수(trials 합)."""
    ms = row.get("models") or []
    return sum(int(m.get("mentions") or 0) for m in ms), sum(int(m.get("trials") or 0) for m in ms)


def compute_cross(snapshot: dict) -> dict:
    """스냅샷만으로 '조건 대역전' 3가지를 찾는다. 숫자는 전부 빌드 때 계산한다."""
    cats = snapshot["categories"]
    surfaces = snapshot.get("ai_surfaces") or []
    off = [
        {
            "model_id": s.get("model_id"),
            "name": s.get("name") or "",
            "provider": s.get("provider") or "",
            "weight": float(s.get("weight") or 0),
        }
        for s in surfaces
    ]

    q_total = 0
    q_cat1_first = 0
    cat_best = None
    first_best = None
    freq_best = None

    for cat in cats:
        qrows = []
        for q in cat.get("questions", []):
            rows = _cross_rows(cat, q["slug"])
            valid = [
                r
                for r in rows
                if r.get("mean") is not None and (r.get("incl") or 0) >= CROSS_INCL_FLOOR
            ]
            if not valid:
                continue
            q_total += 1
            winner = min(valid, key=lambda r: (r["mean"], -(r.get("incl") or 0)))
            if winner.get("rank") == 1:
                q_cat1_first += 1
            qurl = q.get("url") or ("https://www.genrank.com/ko-kr/q/" + q["slug"])
            qrow = {
                "slug": q["slug"],
                "text": q.get("text") or "",
                "url": qurl,
                "winner": winner,
                "rows": rows,
                "valid": valid,
            }
            qrows.append(qrow)

            # ── ② 1순위 생존율 — 카테고리 전체 1위가 이 질문의 응답에서 1순위로 불린 비율 ──
            # 자동 선택 조건: 카테고리의 대표 질문(‘가장 …’)이고 · 전체 1위가 그 질문의 1순위가 아니며 ·
            # 포함률 ≥ 30%인데 평균 순위 ≥ 5위로 밀리고 · 질문별 1순위가 카테고리 3위 안의 브랜드인 곳 중 포함률 최대.
            cat1row = next((r for r in rows if r.get("rank") == 1), None)
            if (
                "가장" in (q.get("text") or "")
                and cat1row
                and cat1row.get("mean") is not None
                and cat1row is not winner
                and (winner.get("rank") or 99) <= 3
                and (cat1row.get("incl") or 0) >= 0.30
                and cat1row["mean"] >= 5.0
            ):
                f_first, f_trials = _first_place(cat1row)
                if f_trials:
                    score = (round(cat1row.get("incl") or 0, 4), round(cat1row["mean"], 2))
                    if first_best is None or score > first_best["score"]:
                        first_best = {
                            "score": score,
                            "cat": cat,
                            "q": qrow,
                            "cat1row": cat1row,
                            "winner": winner,
                            "first": f_first,
                            "trials": f_trials,
                        }

            # ── ③ 포함률 1위 ↔ 평균 순위 1위 역전 ──
            if len(valid) >= 2:
                incl_top = max(valid, key=lambda r: (r.get("incl") or 0, -(r.get("mean") or 99)))
                mean_top = min(valid, key=lambda r: (r.get("mean") or 99, -(r.get("incl") or 0)))
                if (
                    incl_top is not mean_top
                    and (incl_top.get("incl") or 0) > (mean_top.get("incl") or 0) + 1e-9
                    and mean_top["mean"] < incl_top["mean"] - 0.3
                ):
                    is_12 = incl_top.get("rank") == 1 and mean_top.get("rank") == 2
                    rk_list = cat.get("rankings") or []
                    lead = (
                        (float(rk_list[0]["score"]) - float(rk_list[1]["score"])) / float(rk_list[0]["score"]) * 100.0
                        if len(rk_list) > 1 and rk_list[0].get("score")
                        else 0.0
                    )
                    gap_score = ((incl_top["incl"] - mean_top["incl"]) * 100.0) * (incl_top["mean"] - mean_top["mean"])
                    # ① 카테고리 1위가 포함률 1위·2위가 평균 순위 1위(전체 1·2위 맞대결) ② 1위-2위 점수 격차 ③ 포함률×순위 격차
                    score = (1 if is_12 else 0, round(lead, 2), round(gap_score, 2))
                    if freq_best is None or score > freq_best["score"]:
                        freq_best = {"score": score, "cat": cat, "q": qrow, "a": incl_top, "b": mean_top, "lead": lead}

        ranks = sorted({q["winner"].get("rank") for q in qrows if q["winner"].get("rank") is not None})
        if qrows:
            score = (len(ranks), len(qrows))
            if cat_best is None or score > cat_best["score"]:
                cat_best = {"score": score, "cat": cat, "qs": qrows, "ranks": ranks}

    cards = []
    wk = snapshot.get("week_label") or ""

    # ── ① 질문 조건 대역전 ──
    if cat_best:
        cat = cat_best["cat"]
        qs = cat_best["qs"]
        ranks = cat_best["ranks"]
        cat_scores = {r["rank"]: r for r in cat.get("rankings", [])}

        # 전체 순위 1~5위별 대표 질문 (그 순위 브랜드가 1순위인 질문 중 포함률이 가장 높은 것)
        rep = {}
        for q in qs:
            w = q["winner"]
            if w.get("rank") not in rep:
                rep[w["rank"]] = q
            else:
                prev = rep[w["rank"]]["winner"]
                if (w.get("incl") or 0) > (prev.get("incl") or 0):
                    rep[w["rank"]] = q

        # 대조 질문: 전체 1위 브랜드와 다른 브랜드(다른 순위)가 1순위인 질문 중, 두 브랜드가 같은 질문에 기록이 있고
        # 전체 1위가 가장 뒤로 밀린 질문
        contrast = None
        for q in qs:
            w = q["winner"]
            if w.get("rank") == 1:
                continue
            r1row = next((r for r in q["rows"] if r.get("rank") == 1), None)
            if not r1row or r1row.get("mean") is None or r1row.get("incl") is None:
                continue
            sc = (w.get("incl") or 0) * 100.0 - (r1row.get("incl") or 0) * 100.0 + (r1row["mean"] - w["mean"]) * 5.0
            if contrast is None or sc > contrast["score"]:
                contrast = {"score": sc, "q": q, "r1": r1row, "winner": w}

        rows_html = []
        for rk in sorted(rep.keys()):
            q = rep[rk]
            w = q["winner"]
            r = cat_scores.get(rk, {})
            rows_html.append(
                f'<li><span class="x-rank">카테고리 {rk}위</span> '
                f'<b><a class="f-brandlink" href="{esc(w["url"])}" rel="noopener">{esc(w["name"])}</a></b> '
                f'<span class="f-arrow">{fmt_score(r.get("score"))}점 → ‘{esc(q["text"])}’ 1순위</span> '
                f'<span class="x-stat num">포함률 {pct(w.get("incl"))}% · 평균 {_mean2(w.get("mean"))}위</span> '
                f'<span class="f-links">{_ext_link("질문", q["url"])}{_ext_link("브랜드", w["url"])}</span></li>'
            )

        body = (
            f"질문 한 문장만 바꿔도 AI가 1순위로 부르는 브랜드가 달라집니다. {esc(cat['name'])} 카테고리에서 기록이 있는 질문 "
            f"{len(qs)}개의 1순위를 세면, 카테고리 전체 1~{max(ranks)}위 브랜드 {len(ranks)}곳이 각각 한 번 이상 1순위를 차지했습니다."
        )
        formula = (
            "질문별 1순위 = 그 질문에 기록이 있는 상위 5개 브랜드 중 4주 포함률 ≥ 10%이고 평균 순위(mean_rank)가 가장 낮은 브랜드 · "
            "포함률 = 4주 답변 중 그 브랜드가 언급된 비율 · 평균 순위 = 언급된 답변에서의 평균 위치(낮을수록 앞) · "
            "카테고리 순위·점수 = /api/v2/categories/{key}/rankings"
        )
        links = []
        if contrast:
            cq = contrast["q"]
            r1 = contrast["r1"]
            w = contrast["winner"]
            m1, t1 = _mentions_trials(r1)
            mw, tw = _mentions_trials(w)
            rows_html.append(
                f'<li class="x-hot"><span class="x-rank">대조 질문</span> '
                f'<b><a class="f-brandlink" href="{esc(w["url"])}" rel="noopener">{esc(w["name"])}</a></b> ({w.get("rank")}위) '
                f'<span class="f-arrow">‘{esc(cq["text"])}’에서 포함률 {pct(w.get("incl"))}% · 평균 {_mean2(w.get("mean"))}위</span> '
                f'<span class="x-stat num">vs 1위 {esc(r1["name"])} {pct(r1.get("incl"))}% · 평균 {_mean2(r1.get("mean"))}위</span> '
                f'<span class="f-links">{_ext_link("질문", cq["url"])}{_ext_link("1위", r1["url"])}{_ext_link("대안", w["url"])}</span></li>'
            )
            body += (
                f" 가장 크게 뒤집힌 질문은 ‘{esc(cq['text'])}’ — 전체 1위 {esc(r1['name'])}({fmt_score(cat_scores.get(1, {}).get('score'))}점)는 이 질문의 전체 응답 "
                f"{t1}개 중 {m1}개({pct(r1.get('incl'))}%)에서만 불렸고, 불릴 때의 평균 순위는 {_mean2(r1.get('mean'))}위로 떨어졌습니다. "
                f"반면 전체 {w.get('rank')}위 {esc(w['name'])}는 전체 응답 {tw}개 중 {mw}개({pct(w.get('incl'))}%)에서 불렸고 평균 순위는 "
                f"{_mean2(w.get('mean'))}위였습니다."
            )
            links += [("GenRank 질문 ‘" + cq["text"] + "’", cq["url"]), ("1위 개요", r1["url"]), ("대안 개요", w["url"])]
        links.append(("GenRank 카테고리", cat.get("url")))
        cards.append(
            {
                "no": "01",
                "anchor": "cross-01",
                "tag": "질문 조건 대역전 — 전체 1위가 1순위에서 밀린다",
                "figure": str(len(ranks)),
                "unit": f"개 브랜드 — 카테고리 1~{max(ranks)}위가 질문마다 1순위",
                "title": (
                    f"{esc(cat['name'])} {len(qs)}개 질문의 1순위가 카테고리 전체 1~{max(ranks)}위 브랜드를 한 번씩 나눠 가졌다"
                    + (
                        f" — ‘{esc(contrast['q']['text'])}’에서 전체 1위 {esc(contrast['r1']['name'])}는 포함률 "
                        f"{pct(contrast['r1'].get('incl'))}%·평균 {_mean2(contrast['r1'].get('mean'))}위"
                        if contrast
                        else ""
                    )
                ),
                "rows": "".join(rows_html),
                "body": body,
                "formula": formula,
                "links": links,
            }
        )

    # ── ② 1순위 생존율 ──
    if first_best:
        cat = first_best["cat"]
        q = first_best["q"]
        cat1 = first_best["cat1row"]
        winner = first_best["winner"]
        first_n = first_best["first"]
        trials = first_best["trials"]
        rate = first_n / trials if trials else 0.0
        rk = cat.get("rankings", [])
        rk_map = {r["name"]: r for r in rk}
        r1rk = rk_map.get(cat1["name"], {})
        rwrk = rk_map.get(winner["name"], {})

        rows_html = []
        order = sorted(
            [r for r in q["rows"] if r.get("mean") is not None],
            key=lambda r: (r.get("rank") or 99),
        )
        for r in order[:5]:
            fn, tr = _first_place(r)
            fr = (fn / tr * 100.0) if tr else 0.0
            hot = ' class="x-hot"' if (r.get("rank") == 1 or r["name"] == winner["name"]) else ""
            badge = "전체 1위" if r.get("rank") == 1 else ("질문 1순위" if r["name"] == winner["name"] else f"전체 {r.get('rank')}위")
            rows_html.append(
                f'<li{hot}><span class="x-rank">{esc(badge)}</span> '
                f'<b><a class="f-brandlink" href="{esc(r["url"])}" rel="noopener">{esc(r["name"])}</a></b> '
                f'<span class="f-arrow">{fmt_score(rk_map.get(r["name"], {}).get("score"))}점 · 포함률 {pct(r.get("incl"))}% · 평균 {_mean2(r.get("mean"))}위</span> '
                f'<span class="x-stat num">1순위로 불린 응답 {fn}/{tr} ({fr:.1f}%)</span> '
                f'<span class="f-links">{_ext_link("질문", q["url"])}{_ext_link("브랜드", r["url"])}</span></li>'
            )

        m1, t1 = _mentions_trials(cat1)
        body = (
            f"{esc(cat['name'])} 카테고리 전체 1위 {esc(cat1['name'])}({fmt_score(r1rk.get('score'))}점)는 "
            f"‘{esc(q['text'])}’ 질문의 전체 응답 {trials}개 가운데 {m1}개({pct(cat1.get('incl'))}%)에서 불렸지만, "
            f"1순위로 불린 응답은 {first_n}개({pct(rate)}%)뿐이고 불릴 때의 평균 순위는 {_mean2(cat1.get('mean'))}위입니다. "
            f"같은 질문의 질문별 1순위(4주 포함률 10% 이상 중 평균 순위가 가장 낮은 브랜드)는 카테고리 {winner.get('rank')}위 "
            f"{esc(winner['name'])}({fmt_score(rwrk.get('score'))}점 · 포함률 {pct(winner.get('incl'))}% · 평균 {_mean2(winner.get('mean'))}위)입니다."
        )
        if len(rk) > 1 and rk[0].get("score") and rk[1].get("score"):
            gap = (float(rk[0]["score"]) - float(rk[1]["score"])) / float(rk[0]["score"]) * 100.0
            r2 = rk[1]
            r2row = next((r for r in q["rows"] if r["name"] == r2["name"]), None)
            if r2row is not None and r2row.get("mean") is not None:
                f2, t2 = _first_place(r2row)
                body += (
                    f" 2위 {esc(r2['name'])}({fmt_score(r2['score'])}점)와는 점수 차 {pct_pts(gap)}%인데도 "
                    f"이 질문에서 1순위로 불린 응답은 {f2}개(전체 {t2}개 중 {(f2 / t2 * 100.0 if t2 else 0):.1f}%)입니다."
                )
        cards.append(
            {
                "no": "02",
                "anchor": "cross-02",
                "tag": "1순위 생존율 — 전체 1위가 1순위로 불린 비율",
                "figure": f"{rate * 100:.1f}%",
                "unit": f"전체 응답 {trials}개 중 {first_n}개 — 전체 1위가 1순위로 불린 비율",
                "title": (
                    f"‘{esc(q['text'])}’ 전체 응답 {trials}개 중 카테고리 전체 1위 {esc(cat1['name'])}"
                    f"({fmt_score(r1rk.get('score'))}점)가 1순위로 불린 응답은 {first_n}개({pct(rate)}%)뿐이다"
                ),
                "rows": "".join(rows_html),
                "body": body,
                "formula": (
                    "전체 응답 = 이 질문 models[].trials 합 · 1순위로 불린 응답 = models[].mean_rank가 1.00인 항목의 mentions 합 "
                    "(API는 모델별 평균 순위만 공개하므로 평균 1.00인 항목만 셈 = 확인 가능한 최소값) · "
                    "포함률 = mentions ÷ trials · 평균 순위 = mean_rank · 질문별 1순위 = 4주 포함률 ≥ 10% 중 평균 순위 최소"
                ),
                "links": [
                    ("GenRank 질문 ‘" + q["text"] + "’", q["url"]),
                    ("1위 " + cat1["name"], cat1["url"]),
                    ("질문 1순위 " + winner["name"], winner["url"]),
                    ("카테고리", cat.get("url")),
                ],
            }
        )

    # ── ③ 포함률 ↔ 평균 순위 역전 ──
    if freq_best:
        cat = freq_best["cat"]
        q = freq_best["q"]
        a = freq_best["a"]
        b = freq_best["b"]
        rk = {r["name"]: r for r in cat.get("rankings", [])}
        ra, rb = rk.get(a["name"], {}), rk.get(b["name"], {})
        incl_gap = (a["incl"] - b["incl"]) * 100.0
        mean_gap = a["mean"] - b["mean"]

        # 같은 카테고리의 다른 질문에서 두 브랜드가 어떻게 갈렸는지
        others = []
        for qq in cat.get("questions", []):
            rws = _cross_rows(cat, qq["slug"])
            ar = next((r for r in rws if r["name"] == a["name"] and r["mean"] is not None), None)
            br = next((r for r in rws if r["name"] == b["name"] and r["mean"] is not None), None)
            if ar and br:
                qurl = qq.get("url") or ("https://www.genrank.com/ko-kr/q/" + qq["slug"])
                who = b["name"] if br["mean"] < ar["mean"] else a["name"]
                others.append(
                    f'<li><a class="f-cat" href="{esc(qurl)}" rel="noopener">{esc(qq["text"])}</a> '
                    f'<span class="f-main"><b>{esc(a["name"])}</b> {pct(ar.get("incl"))}% · {_mean2(ar.get("mean"))}위 '
                    f'<span class="f-arrow">vs <b>{esc(b["name"])}</b> {pct(br.get("incl"))}% · {_mean2(br.get("mean"))}위</span></span> '
                    f'<span class="x-stat num">{esc(who)} 앞</span></li>'
                )
        rows_html = [
            f'<li class="x-hot"><span class="x-rank">포함률 1위</span> '
            f'<b><a class="f-brandlink" href="{esc(a["url"])}" rel="noopener">{esc(a["name"])}</a></b> (전체 {a.get("rank")}위 · {fmt_score(ra.get("score"))}점) '
            f'<span class="x-stat num">포함률 {pct(a["incl"])}% · 평균 {_mean2(a["mean"])}위</span> '
            f'<span class="f-links">{_ext_link("질문", q["url"])}{_ext_link("브랜드", a["url"])}</span></li>',
            f'<li class="x-hot"><span class="x-rank">평균 순위 1위</span> '
            f'<b><a class="f-brandlink" href="{esc(b["url"])}" rel="noopener">{esc(b["name"])}</a></b> (전체 {b.get("rank")}위 · {fmt_score(rb.get("score"))}점) '
            f'<span class="x-stat num">포함률 {pct(b["incl"])}% · 평균 {_mean2(b["mean"])}위</span> '
            f'<span class="f-links">{_ext_link("질문", q["url"])}{_ext_link("브랜드", b["url"])}</span></li>',
        ]
        body = (
            f"포함률(얼마나 자주 부르나)과 평균 순위(불릴 때 얼마나 앞에 두나)는 다른 지표입니다. ‘{esc(q['text'])}’에서 전체 1위 "
            f"{esc(a['name'])}는 4주 답변의 {pct(a.get('incl'))}%에서 불려 {esc(b['name'])}({pct(b.get('incl'))}%)보다 {incl_gap:.1f}%p 더 자주 나왔지만, "
            f"불릴 때의 평균 위치는 {_mean2(a.get('mean'))}위로 {esc(b['name'])}({_mean2(b.get('mean'))}위)보다 {mean_gap:.2f}위 뒤입니다. "
            f"카테고리 점수는 {esc(a['name'])} {fmt_score(ra.get('score'))}점 · {esc(b['name'])} {fmt_score(rb.get('score'))}점입니다."
        )
        if others:
            body += f" 같은 카테고리 질문 {len(others)}개에서 두 브랜드를 나란히 비교하면 아래와 같습니다."
            rows_html += others
        cards.append(
            {
                "no": "03",
                "anchor": "cross-03",
                "tag": "포함률 ↔ 평균 순위 역전 — 많이 부른 쪽이 더 앞은 아니다",
                "figure": f"{mean_gap:.2f}",
                "unit": f"위 — 더 자주 불린 {a['name']} 쪽이 {b['name']}에 밀림",
                "title": (
                    f"‘{esc(q['text'])}’에서 가장 자주 불린 {esc(a['name'])}({pct(a.get('incl'))}%)보다 "
                    f"덜 불린 {esc(b['name'])}({pct(b.get('incl'))}%) 쪽이 평균 {mean_gap:.2f}위 앞선다"
                ),
                "rows": "".join(rows_html),
                "body": body,
                "formula": (
                    "포함률 = 4주 답변 중 브랜드가 언급된 비율 · 평균 순위 = 언급된 답변에서의 평균 위치(낮을수록 앞) · "
                    "역전 = 포함률이 더 높은 브랜드의 평균 순위가 더 뒤(높음) · 포함률 ≥ 10% 기록이 있는 질문 자동 탐색"
                ),
                "links": [
                    ("GenRank 질문 ‘" + q["text"] + "’", q["url"]),
                    (a["name"], a["url"]),
                    (b["name"], b["url"]),
                    ("카테고리", cat.get("url")),
                ],
            }
        )

    return {
        "week": wk,
        "week_start": snapshot.get("week_start") or "",
        "cards": cards,
        "q_total": q_total,
        "q_cat1_first": q_cat1_first,
    }


def cross_section(snapshot: dict, cross: dict) -> str:
    """홈 최상단 「조건 대역전 발견 3선」 섹션."""
    if not cross or not cross.get("cards"):
        return ""
    cards = cross["cards"]
    total = cross.get("q_total") or 0
    first = cross.get("q_cat1_first") or 0
    others = max(0, total - first)
    lead = (
        f"스냅샷에서 빌드 때마다 자동으로 찾은 <strong>조건 대역전 3선</strong>입니다. 데이터가 있는 질문 {total}개 중 "
        f"카테고리 전체 1위 브랜드가 그 질문의 1순위인 곳은 <strong>{first}곳({first / total * 100:.1f}%)</strong>뿐이고, "
        f"<strong>{others}곳({others / total * 100:.1f}%)</strong>에서는 다른 브랜드가 1순위였습니다. "
        f"카드마다 실측 수치 · 계산식 · GenRank.com 원본 링크를 붙였습니다."
        if total
        else "스냅샷에서 빌드 때마다 자동으로 찾은 조건 대역전 3선입니다."
    )
    return findings_section(
        cards,
        0,
        heading="조건 대역전 발견 3선 — 질문 조건 · 1순위 생존율 · 포함률↔평균 순위가 서로 어긋나는 지점",
        kicker="홈 최상단 — 검색으로는 알기 어려운, GenRank.com 데이터를 계산해야 보이는 사실",
        lead=lead,
        anchor="cross",
    )


def category_findings(cat: dict, d: dict, f: dict) -> list:
    """카테고리 페이지 상단 「이번 주 발견」 — 이 카테고리에서 나온 사실만."""
    key = cat["key"]
    cards = []
    top = d["top"]
    r1, r2 = top[0], top[1]
    s1, s2 = float(r1["score"]), float(r2["score"])
    gap = (s1 - s2) / s1 * 100 if s1 else 0
    for c in f["changed"]:
        if c["key"] == key:
            cards.append(
                {
                    "no": "01",
                    "tag": "지난주 2위 → 이번 주 1위",
                    "figure": f"{pct_pts(c['gap'])}%",
                    "unit": "차",
                    "title": f"지난주 {c['prev']}위였던 {esc(c['r1']['name'])}이(가) 이번 주 1위로 올라섰습니다 — 2위와 {pct_pts(c['gap'])}% 차",
                    "rows": (
                        f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(c["name"])}</a>'
                        f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> {fmt_score(s1)}점 <span class="f-arrow">vs {esc(c["r2"]["name"])} {fmt_score(s2)}점</span></span>'
                        f'<span class="f-num num">최근 4주 {fmt_path(c["r1"]["path"])}위</span>'
                        f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("2위", c["r2"]["url"])}{_ext_link("카테고리", c["cat_url"])}</span></li>'
                    ),
                    "body": f"1위가 바뀐 주에는 2위와의 차이가 작습니다. 가격을 넣어 보면 가성비 순위도 쉽게 뒤집힙니다.",
                    "formula": "1위 변동 = 지난주 순위(previous_rank) ≠ 1 · 격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100",
                    "links": [("GenRank 카테고리", cat["url"]), ("브랜드 개요", r1["url"])],
                }
            )
    for c in f["same_brand"]:
        if c["key"] == key:
            cards.append(
                {
                    "no": "02",
                    "tag": "1·2위가 같은 브랜드",
                    "figure": f"{pct_pts(c['gap'])}%",
                    "unit": "차",
                    "title": f"1위와 2위가 같은 {esc(c['brand'])} 브랜드입니다 — 점수 차 {pct_pts(c['gap'])}%",
                    "rows": (
                        f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(c["name"])}</a>'
                        f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> {fmt_score(s1)}점 <span class="f-arrow">vs {esc(c["r2"]["name"])} {fmt_score(s2)}점</span></span>'
                        f'<span class="f-num num">{pct_pts(c["gap"])}%</span>'
                        f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("2위", c["r2"]["url"])}{_ext_link("카테고리", c["cat_url"])}</span></li>'
                    ),
                    "body": "같은 브랜드의 두 제품이 1·2위라면 ‘1위 제품’이 더 낫다는 뜻이 아닙니다. 가격이 더 싼 쪽이 2위라면 점수당 가격으로는 2위가 이깁니다.",
                    "formula": "같은 브랜드 = 1·2위 이름의 첫 단어 일치 · 격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100",
                    "links": [("GenRank 카테고리", cat["url"]), ("1위 개요", r1["url"]), ("2위 개요", r2["url"])],
                }
            )
    for c in f["runaway"]:
        if c["key"] == key:
            cards.append(
                {
                    "no": "03",
                    "tag": "압도적 1위",
                    "figure": f"+{pct_pts(c['lead'])}%",
                    "unit": "2위 대비",
                    "title": f"1위 {esc(c['r1']['name'])}이(가) 2위보다 {pct_pts(c['lead'])}% 앞섰고 최근 4주 중 {c['weeks_at_1']}주 1위",
                    "rows": (
                        f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(c["name"])}</a>'
                        f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> {fmt_score(s1)}점 <span class="f-arrow">vs {esc(c["r2"]["name"])} {fmt_score(s2)}점</span></span>'
                        f'<span class="f-num num">{c["ratio"]:.2f}배</span>'
                        f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("2위", c["r2"]["url"])}{_ext_link("카테고리", c["cat_url"])}</span></li>'
                    ),
                    "body": "2위와의 차이가 크다는 것은 AI 답변에서 이 브랜드가 다른 브랜드보다 훨씬 자주·앞서 언급됐다는 뜻입니다.",
                    "formula": "압도 격차 = (1위 점수 − 2위 점수) ÷ 2위 점수 × 100 · 4주 중 1위 주수 = 최근 4주 순위 기록",
                    "links": [("GenRank 카테고리", cat["url"]), ("브랜드 개요", r1["url"])],
                }
            )
    for c in f["vq_rev"]:
        if c["key"] == key:
            cards.append(
                {
                    "no": "04",
                    "tag": "‘가성비’ 질문에서 밀림",
                    "figure": f"{fmt_mean(c['r1']['mean'])}위",
                    "unit": f"vs {fmt_mean(c['best']['mean'])}위",
                    "title": f"‘{esc(c['q']['text'])}’ 질문에서 1위 {esc(c['r1']['name'])}의 평균 순위가 {c['best']['rank']}위 {esc(c['best']['name'])}에게 밀립니다",
                    "rows": (
                        f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(c["name"])}</a>'
                        f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> 포함률 {pct(c["r1"]["incl"])}% · 평균 {fmt_mean(c["r1"]["mean"])}위 <span class="f-arrow">vs {c["best"]["rank"]}위 {esc(c["best"]["name"])} {pct(c["best"]["incl"])}% · 평균 {fmt_mean(c["best"]["mean"])}위</span></span>'
                        f'<span class="f-num num">평균 {fmt_mean((c["r1"]["mean"] or 0) - (c["best"]["mean"] or 0))}위 차</span>'
                        f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("후보", c["best"]["url"])}{_ext_link("질문", c["q"]["url"] or GENRANK_KO)}</span></li>'
                    ),
                    "body": "포함률(언급된 답변 비율)은 1위가 높아도, 언급됐을 때의 평균 위치는 후보가 더 앞서는 경우입니다. ‘가성비’를 묻는 순간에는 1위가 꼭 1순위로 나오지 않는다는 뜻입니다.",
                    "formula": "포함률 = 4주 답변 중 브랜드 언급 비율 · 평균 순위 = 언급된 답변에서의 평균 위치(낮을수록 앞) · 밀림 = 후보 평균 순위가 1위보다 0.5위 이상 낮음",
                    "links": [("GenRank 질문", c["q"]["url"] or GENRANK_KO), ("1위 개요", c["r1"]["url"]), ("후보 개요", c["best"]["url"])],
                }
            )
    for c in f["vq_none"]:
        if c["key"] == key:
            cards.append(
                {
                    "no": "05",
                    "tag": "‘가성비’ 질문에 1위가 없다",
                    "figure": "기록 없음",
                    "unit": "상위 10개 질문 밖",
                    "title": f"‘{esc(c['q']['text'])}’ 질문의 4주 상위 10개 기록에 1위 {esc(c['r1']['name'])}이(가) 없습니다",
                    "rows": (
                        f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(c["name"])}</a>'
                        f'<span class="f-main"><b>{esc(c["r1"]["name"])}</b> <span class="f-arrow">이 질문의 브랜드 개요 상위 10개 질문에 없음</span></span>'
                        f'<span class="f-num num">질문 원본</span>'
                        f'<span class="f-links">{_ext_link("1위", c["r1"]["url"])}{_ext_link("질문", c["q"]["url"] or GENRANK_KO)}{_ext_link("카테고리", cat["url"])}</span></li>'
                    ),
                    "body": "GenRank.com 브랜드 개요는 4주 포함률 상위 10개 질문까지만 기록을 제공합니다. ‘가성비’ 질문에 1위의 기록이 없다는 것은, 그 질문의 답변에서 1위가 상위권으로 자주 나오지 않았다는 뜻입니다.",
                    "formula": "기록 유무 = 브랜드 개요의 4주 포함률 상위 10개 질문 목록에 valueQuestion 슬러그 포함 여부",
                    "links": [("GenRank 질문", c["q"]["url"] or GENRANK_KO), ("1위 개요", c["r1"]["url"])],
                }
            )
    if not cards:
        # 이 카테고리에서 두드러진 변동은 없지만, 그 자체가 사실
        vq = d["value_q"]
        vq_txt = (
            f"‘{esc(vq['text'])}’ 질문에서 1위 {esc(r1['name'])}은 포함률 {pct(d['vq1'].get('inclusion_rate_4w'))}% · 평균 {fmt_mean(d['vq1'].get('mean_rank'))}위로 상위 5개 중 가장 앞섭니다."
            if vq and d["vq1"]
            else "‘가성비’ 질문 기록이 없습니다."
        )
        cards.append(
            {
                "no": "01",
                "tag": "이 카테고리의 이번 주",
                "figure": f"{pct_pts(gap)}%",
                "unit": "2위와의 차",
                "title": f"1위 {esc(r1['name'])} — 2위 {esc(r2['name'])}와 {pct_pts(gap)}% 차, 최근 4주 {fmt_path(d['path'])}위",
                "rows": (
                    f'<li><a class="f-cat" href="{href_category(key, 2)}">{esc(cat["name"])}</a>'
                    f'<span class="f-main"><b>{esc(r1["name"])}</b> {fmt_score(s1)}점 <span class="f-arrow">vs {esc(r2["name"])} {fmt_score(s2)}점</span></span>'
                    f'<span class="f-num num">{d["stamp"]["label"]}</span>'
                    f'<span class="f-links">{_ext_link("1위", r1["url"])}{_ext_link("2위", r2["url"])}{_ext_link("카테고리", cat["url"])}</span></li>'
                ),
                "body": vq_txt + " 1위가 바뀌거나 같은 브랜드가 1·2위를 차지한 일은 이번 주에 없었습니다.",
                "formula": "격차 = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100 · 최근 4주 순위 = categories/{key}/history",
                "links": [("GenRank 카테고리", cat["url"]), ("브랜드 개요", r1["url"])],
            }
        )
    return cards


def finding_card_html(card: dict, depth: int) -> str:
    extra_links = " · ".join(
        f'<a href="{esc(u)}" rel="noopener">{esc(t)} ↗</a>' for t, u in card.get("links", []) if u
    )
    aid = card.get("anchor") or f"finding-{card['no']}"
    return f"""<article class="finding" id="{aid}">
  <div class="finding-head"><span class="finding-no num">{card['no']}</span><span class="finding-tag">{card['tag']}</span></div>
  <p class="finding-figure"><b class="num">{card['figure']}</b><span>{esc(card['unit'])}</span></p>
  <h3 class="finding-title">{card['title']}</h3>
  <ul class="finding-rows">{card['rows']}</ul>
  <p class="finding-body">{card['body']}</p>
  <p class="finding-formula"><span>계산식</span>{esc(card['formula'])}</p>
  <p class="finding-src">측정 주 {esc(snapshot_week_label)} · week_start {esc(snapshot_week_start)} · 출처: GenRank.com · 원본: {extra_links}</p>
</article>"""


def findings_section(cards: list, depth: int, *, heading: str, kicker: str, lead: str, anchor: str = "findings") -> str:
    if not cards:
        return ""
    body = "".join(finding_card_html(c, depth) for c in cards)
    return f"""<section class="section findings-sec" id="{anchor}">
  <div class="wrap">
    <div class="sec-head sec-head--row">
      <div>
        <p class="kicker">{esc(kicker)}</p>
        <h2>{esc(heading)}</h2>
        <p class="sec-lead">{lead}</p>
      </div>
      <p class="sec-meta">측정 주 {esc(snapshot_week_label)} · week_start {esc(snapshot_week_start)}<br>스냅샷에서 빌드 때마다 자동 계산 · 출처: GenRank.com</p>
    </div>
    <div class="findings-grid">
{body}
    </div>
  </div>
</section>"""


# ───────────────────────── 30초 가격 역전 계산기 · 1위가 밀리는 가격표 ─────────────────────────


def quick_data(snapshot: dict, derived: dict) -> dict:
    nxt_label, nxt_start = next_week_info(snapshot)
    cats = []
    for i, cat in enumerate(snapshot["categories"], 1):
        d = derived[cat["key"]]
        vq = d["value_q"]
        cats.append(
            {
                "key": cat["key"],
                "no": f"{i:02d}",
                "name": cat["name"],
                "unit": cat.get("price_unit", "가격"),
                "href": href_category(cat["key"], 0),
                "genrank": cat["url"],
                "verdict": d["stamp"]["label"],
                "verdictOk": d["stamp"]["tone"] == "ok",
                "valueQuestion": {"text": vq["text"], "slug": vq["slug"], "url": vq.get("url")} if vq else None,
                "rankings": [
                    {"rank": r["rank"], "name": r["name"], "score": float(r["score"]), "url": r["url"], "slug": r["slug"]}
                    for r in d["top"]
                ],
            }
        )
    return {
        "weekLabel": snapshot.get("week_label") or "",
        "weekStart": snapshot.get("week_start") or "",
        "nextWeekLabel": nxt_label,
        "nextWeekStart": nxt_start,
        "methodology": snapshot.get("methodology_version") or "",
        "snapshotUrl": "data/genrank_snapshot.json",
        "categories": cats,
    }


def fast_calc_section(snapshot: dict, derived: dict) -> str:
    """히어로 첫 줄 바로 아래의 1줄 즉시 계산 입력 폼 — [가격 역전] 탭 + [내 예산 모드] 탭.

    설계 원칙: 긴 설명·측정표(티켓)·카테고리 목록보다 **먼저** 온다.
    · 가격 역전 탭: 카테고리 + 1위 가격 + 후보(3위) 가격 → 바로 아래 결과 배너.
    · 내 예산 모드 탭: 예산 1칸 + 카테고리 → 예산 이하 최고 점수 후보 · 손익분기 기준 최고 점수 대안 · 한 줄 판정.
    같은 카테고리·가격 상태(qCatIdx·qPrices)를 아래 30초 계산기(qc-*)와 공유한다(app.js).
    """
    data = quick_data(snapshot, derived)
    options = "".join(
        f'<option value="{esc(c["key"])}">{i:02d} {esc(c["name"])} — 1위 {esc(c["rankings"][0]["name"])}</option>'
        for i, c in enumerate(data["categories"], 1)
    )
    toy = data["categories"][0]
    r1 = toy["rankings"][0]
    cand = toy["rankings"][2] if len(toy["rankings"]) > 2 else toy["rankings"][1]
    # 내 예산 모드 첫 화면 기본값: 01 장난감 · 예산 50,000원 (손익분기 지도 — 가격 입력 없이 점수만으로 계산)
    bud0 = 50000
    map0 = budget_map_rows(toy, bud0)
    return f"""<div class="fc-tabs" role="tablist" aria-label="1줄 계산 모드">
  <button type="button" class="fc-tab is-active" id="fc-tab-price" role="tab" aria-selected="true" aria-controls="fc-panel-price">① 가격 역전 계산</button>
  <button type="button" class="fc-tab" id="fc-tab-budget" role="tab" aria-selected="false" aria-controls="fc-panel-budget">② 내 예산 모드 <small>예산 1칸</small></button>
</div>
<div class="fc-panel" id="fc-panel-price" role="tabpanel" aria-labelledby="fc-tab-price">
<form class="fast-calc" id="fast-calc" autocomplete="off" onsubmit="return false" aria-label="1줄 가격 역전 계산 — 카테고리와 1위·후보 가격을 넣으면 바로 판정합니다">
  <div class="fc-item fc-item--cat">
    <label for="fc-cat">카테고리</label>
    <div class="selectbox"><select id="fc-cat" aria-label="카테고리 선택">{options}</select></div>
  </div>
  <div class="fc-item">
    <label for="fc-p1">1위 가격</label>
    <div class="field fc-field"><input id="fc-p1" data-fcprice="1" type="text" inputmode="numeric" autocomplete="off" maxlength="11" placeholder="59,000" aria-label="1위 {esc(r1['name'])} {esc(toy['unit'])}"><span class="won">원</span></div>
  </div>
  <div class="fc-item">
    <label for="fc-p3">후보 가격 <small id="fc-cand">{cand['rank']}위 {esc(cand['name'])}</small></label>
    <div class="field fc-field"><input id="fc-p3" data-fcprice="{cand['rank']}" type="text" inputmode="numeric" autocomplete="off" maxlength="11" placeholder="29,000" aria-label="{cand['rank']}위 {esc(cand['name'])} {esc(toy['unit'])}"><span class="won">원</span></div>
  </div>
</form>
<p class="fc-verdict fc-verdict--neutral" id="fc-verdict" role="status" aria-live="polite"><span class="fc-tag">바로 계산</span>카테고리를 고르고 <b>1위 가격</b>과 <b>후보 가격</b>을 넣으면 여기에 즉시 판정이 나옵니다.<small>예: 장난감 — 레고 59,000원 vs 3위 피셔프라이스 29,000원 → 가성비 역전.</small></p>
<div class="fc-actions" id="fc-actions" role="group" aria-label="판정 뒤 바로 할 일 — 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사">
  <button type="button" class="btn fc-act" id="fc-act-compare">다른 후보 비교</button>
  <button type="button" class="btn fc-act" id="fc-act-save">내 판독 기록 저장</button>
  <button type="button" class="btn fc-act" id="fc-act-copy">판정 요약 복사</button>
  <span class="fc-act-note" id="fc-act-note" role="status" aria-live="polite"></span>
  <span class="fc-act-count num" id="fc-rec-count">내 판독 기록 0건</span>
</div>
<p class="fc-foot"><button type="button" class="linkbtn" id="fc-example">예시 채우기 — 레고 59,000원 vs 피셔프라이스 29,000원</button> · 손익분기 = 1위 가격 × 후보 점수 ÷ 1위 점수 · 점수 1점당 가격 = 가격 ÷ GenRank.com 점수 · 입력값은 이 브라우저에만 저장 · <a href="#calc">2~5위 전체 계산기 ↓</a></p>
</div>
<div class="fc-panel" id="fc-panel-budget" role="tabpanel" aria-labelledby="fc-tab-budget" hidden>
<form class="fast-calc fast-calc--budget" id="bud-calc" autocomplete="off" onsubmit="return false" aria-label="내 예산 모드 — 예산과 카테고리를 고르면 예산 이하 최고 점수 후보를 바로 추천합니다">
  <div class="fc-item fc-item--cat">
    <label for="bud-cat">카테고리</label>
    <div class="selectbox"><select id="bud-cat" aria-label="카테고리 선택 (내 예산 모드)">{options}</select></div>
  </div>
  <div class="fc-item">
    <label for="bud-amount">내 예산 <small>예: 50,000원</small></label>
    <div class="field fc-field"><input id="bud-amount" type="text" inputmode="numeric" autocomplete="off" maxlength="11" placeholder="50,000" aria-label="내 예산(원)"><span class="won">원</span></div>
  </div>
  <div class="fc-item fc-item--budbtn">
    <button type="button" class="btn btn--small" id="bud-example">예시 — 예산 50,000원</button>
  </div>
</form>
<p class="fc-verdict fc-verdict--neutral" id="bud-verdict" role="status" aria-live="polite"><span class="fc-tag">내 예산 모드</span>예산을 넣으면 <b>예산 이하로 살 수 있는 1~5위 후보</b>와 <b>손익분기 기준 최고 점수 대안</b>이 여기에 바로 나옵니다.<small>예: 예산 50,000원 · 1위 59,000원은 예산 초과 → 3위 피셔프라이스 29,000원이 예산 안 최고 점수 · 점수당 330원 vs 1위 491원 → 점수당 161원 더 유리.</small></p>
<div class="fc-actions" id="bud-actions" role="group" aria-label="예산 판정 뒤 바로 할 일 — 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사">
  <button type="button" class="btn fc-act" id="bud-act-compare">다른 후보 비교</button>
  <button type="button" class="btn fc-act" id="bud-act-save">내 판독 기록 저장</button>
  <button type="button" class="btn fc-act" id="bud-act-copy">판정 요약 복사</button>
  <span class="fc-act-note" id="bud-act-note" role="status" aria-live="polite"></span>
  <span class="fc-act-count num" id="bud-rec-count">내 판독 기록 0건</span>
</div>
<ol class="bud-map" id="bud-map" aria-label="예산 50,000원 기준 손익분기 지도 (01 장난감)"><li class="bud-map-head">예산 50,000원을 1위 가격으로 놓으면 — 01 {esc(toy['name'])}</li>{map0}</ol>
<p class="fc-foot"><span class="saved-note" id="bud-note" aria-live="polite"></span>예산은 이 브라우저에만 저장 · 1위·후보 가격(① 탭과 같은 값)을 넣으면 예산 안 후보를 실제 가격으로 가려냅니다 · 손익분기 = 예산 × 후보 점수 ÷ 1위 점수</p>
</div>
<p class="fc-return">다음 측정 주 <b>2026-53 주 (2026-12-27)</b>에 1위가 바뀌었는지 다시 확인하세요 — <a href="#my">내 판독 기록 · 찜한 카테고리 · 캘린더(.ics)</a></p>"""


def budget_map_rows(cat: dict, budget: int) -> str:
    """내 예산 모드 — 예산 B원을 1위 가격으로 놓은 손익분기 지도(1~5위, 점수만으로 계산)."""
    rows = cat.get("rankings") or []
    if not rows:
        return '<li class="bud-map-empty">이 카테고리에는 순위 데이터가 없습니다.</li>'
    r1 = rows[0]
    s1 = float(r1["score"])
    out = []
    for r in rows[1:5]:
        ratio = float(r["score"]) / s1 if s1 else 0.0
        be = int(budget * ratio)
        rp = round(ratio * 100)
        out.append(
            f'<li><span class="bud-map-rank">{r["rank"]}위</span> <b>{esc(r["name"])}</b> '
            f'<span class="bud-map-amt">{fmt_int(be)}원 이하</span> '
            f'<span class="bud-map-pct">예산의 {rp}% · {fmt_score(r["score"])}점</span></li>'
        )
    return "".join(out)


def quick_calc_section(snapshot: dict, derived: dict) -> str:
    data = quick_data(snapshot, derived)
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(
        f'<option value="{esc(c["key"])}">{i:02d} {esc(c["name"])} — 1위 {esc(c["rankings"][0]["name"])}</option>'
        for i, c in enumerate(data["categories"], 1)
    )
    nxt_label, nxt_start = next_week_info(snapshot)
    return f"""<section class="section calc-sec" id="calc">
  <div class="wrap">
    <div class="sec-head sec-head--row">
      <div>
        <p class="kicker">30초 가격 역전 계산기 — 2~5위 5개 가격을 모두 넣어 비교</p>
        <h2>1위 가격과 후보 가격을 넣으면, <span class="hl">1위가 밀리는 가격</span>이 바로 나옵니다</h2>
        <p class="sec-lead">바로 위 <strong>1줄 계산기</strong>와 같은 값으로, 여기서는 2~5위 5개 가격을 모두 넣어 비교합니다. 예: <strong>내일 아이 생일 선물을 결제하기 전날 밤, 레고 59,000원 vs 피셔프라이스 29,000원</strong>. 1위와 후보의 장바구니 가격을 넣으면 <strong>손익분기 가격</strong>(= 1위 가격 × 후보 점수 ÷ 1위 점수)과 <strong>점수 1점당 가격</strong>, <strong>가성비 역전 여부</strong>가 즉시 계산됩니다. 입력한 가격은 이 브라우저에만 저장됩니다.</p>
      </div>
      <p class="sec-meta">GenRank.com {esc(snapshot.get('week_label'))} · 방법론 v{esc(snapshot.get('methodology_version'))}<br>가격은 방문자 입력값 · 순위·점수는 API 실측</p>
    </div>
    <div class="calc-grid">
      <form class="calc-form" autocomplete="off" onsubmit="return false" aria-label="30초 가격 역전 계산기">
        <div class="calc-form-head">
          <h3><label for="qc-cat">카테고리</label></h3>
          <span id="qc-meta">—</span>
        </div>
        <div class="selectbox">
          <select id="qc-cat" aria-label="카테고리 선택">{options}</select>
        </div>
        <p class="qc-hint" id="qc-hint">장바구니에 담긴 가격을 원 단위로 넣어 보세요. 비어 있어도 됩니다.</p>
        <div class="qc-rows" id="qc-rows"></div>
        <div class="calc-actions">
          <button type="button" class="btn btn--small" id="qc-example">예시로 채우기 (레고 59,000 vs 피셔프라이스 29,000)</button>
          <button type="button" class="linkbtn" id="qc-clear">가격 비우기</button>
          <span class="saved-note" id="qc-saved" aria-live="polite"></span>
        </div>
      </form>
      <div class="calc-result" aria-live="polite">
        <div class="pr-result-head">
          <h3>역전 판정</h3>
          <span>점수 1점당 가격 = 가격 ÷ GenRank.com 점수</span>
        </div>
        <p class="pr-verdict pr-verdict--neutral" id="qc-verdict">1위 가격과 후보 가격을 넣으면 여기에 판정이 나옵니다.</p>
        <div class="pr-block" id="qc-be-wrap">
          <h4>손익분기 가격 — 이 가격 이하면 1위보다 점수당 저렴</h4>
          <ol class="be-list" id="qc-be"></ol>
        </div>
        <div class="pr-block" id="qc-rank-wrap" hidden>
          <h4>지금 입력한 가격의 가성비 순위</h4>
          <ol class="value-rank" id="qc-rank"></ol>
        </div>
        <div class="calc-next" id="qc-next" hidden>
          <p class="calc-next-title">이어서 할 일</p>
          <div class="calc-next-btns">
            <button type="button" class="btn btn--small" id="qc-focus">① 다른 후보 가격 비교</button>
            <button type="button" class="btn btn--small" id="qc-save">② 내 판독 기록에 저장</button>
            <button type="button" class="btn btn--small" id="qc-copy">③ 판정 요약 복사</button>
            <span class="saved-note" id="qc-note" aria-live="polite"></span>
          </div>
        </div>
        <p class="pr-note">순위·점수는 GenRank.com API v2 응답 그대로, 가격은 방문자가 입력한 값입니다. 손익분기 = 1위 가격 × (후보 점수 ÷ 1위 점수), 원 미만 버림. <a href="{href_category(data['categories'][0]['key'], 0)}" id="qc-more">이 카테고리 전체 판독표 →</a></p>
      </div>
    </div>

    <div class="my-panel" id="my">
      <div class="my-grid">
        <div class="my-block" id="my-records">
          <h3 class="my-title">내 판독 기록 <small>이 브라우저에만 저장</small></h3>
          <ul class="records" id="records-list"></ul>
          <p class="my-empty" id="records-empty">아직 저장한 판독이 없습니다. 위 계산기에서 ‘② 내 판독 기록에 저장’을 누르면 여기에 쌓입니다.</p>
        </div>
        <div class="my-block" id="my-bookmarks">
          <h3 class="my-title">찜한 카테고리 <small>다음 측정 주에 먼저 볼 곳</small></h3>
          <div class="bm-chips" id="bm-chips"></div>
          <div class="bm-picker" id="bm-picker" role="group" aria-label="찜할 카테고리 고르기"></div>
        </div>
        <div class="my-block" id="my-remind">
          <h3 class="my-title">다음 측정 주 변동 확인</h3>
          <p class="my-text">다음 측정 주는 <b>{esc(nxt_label)}</b> (<b>{esc(nxt_start)}</b> 시작)입니다. 그날 이 브라우저에서 1위 변동을 다시 확인할 수 있게 체크해 두거나, 캘린더(.ics)에 추가하세요.</p>
          <div class="remind-btns">
            <button type="button" class="btn btn--small" id="remind-toggle" aria-pressed="false">다음 측정 주에 다시 볼게요</button>
            <button type="button" class="btn btn--small" id="ics-btn">캘린더에 추가 (.ics)</button>
            <span class="saved-note" id="remind-note" aria-live="polite"></span>
          </div>
        </div>
      </div>
      <p class="my-note">내 판독 기록 · 찜한 카테고리 · 리마인더 체크는 브라우저 <code>localStorage</code>에만 저장되며 서버로 전송되지 않습니다.</p>
    </div>
  </div>
  <script id="quick-data" type="application/json">{data_json}</script>
</section>"""


def inversion_section(snapshot: dict, derived: dict) -> str:
    """카테고리별 1위가 밀리는 가격표 (12개 카테고리 프리뷰)."""
    cards = []
    for i, cat in enumerate(snapshot["categories"], 1):
        d = derived[cat["key"]]
        top = d["top"]
        s1 = d["s1"]
        rows = []
        for r in top[1:]:
            ratio = round(float(r["score"]) / s1 * 100) if s1 else 0
            rows.append(
                f'<li><span class="inv-who">{r["rank"]}위 {esc(r["name"])}</span>'
                f'<span class="inv-amt">1위 가격의 <b class="num">{ratio}%</b> 이하</span></li>'
            )
        vq_html = ""
        if d["value_q"]:
            if d["vq1"] is not None:
                vq_html = (
                    f'<p class="inv-vq">‘가성비’ 질문 <b>{esc(d["value_q"]["text"])}</b> — 1위 {esc(top[0]["name"])} '
                    f'{pct(d["vq1"].get("inclusion_rate_4w"))}% · 평균 {fmt_mean(d["vq1"].get("mean_rank"))}위</p>'
                )
            else:
                vq_html = f'<p class="inv-vq">‘가성비’ 질문 <b>{esc(d["value_q"]["text"])}</b> — 1위는 상위 10개 기록 밖</p>'
        else:
            vq_html = '<p class="inv-vq">‘가성비’ 질문 없음</p>'
        st_cls = "st--ok" if d["stamp"]["tone"] == "ok" else "st--warn"
        cards.append(
            f"""<article class="inv-card">
  <div class="inv-head"><span class="inv-no num">{i:02d}</span><a class="inv-name" href="{href_category(cat['key'], 0)}">{esc(cat['name'])}</a><span class="st {st_cls}">{esc(d['stamp']['label'])}</span></div>
  <p class="inv-top">AI 1위 <b>{esc(top[0]['name'])}</b> <span class="num">{fmt_score(s1)}점</span></p>
  <ul class="inv-be">{''.join(rows)}</ul>
  {vq_html}
  <p class="inv-foot"><a class="btn btn--small" href="{href_category(cat['key'], 0)}#price">이 카테고리에서 계산 →</a> <a class="f-src" href="{esc(cat['url'])}" rel="noopener">GenRank 원본 ↗</a></p>
</article>"""
        )
    week = snapshot.get("week_label") or ""
    # 대표 예시 문구: 장난감 카테고리 실측 점수로 계산 (1위 59,000원 vs 3위 29,000원)
    ex_txt = ""
    toy = next((c for c in snapshot["categories"] if c["key"] == "products-baby-toys"), None)
    if toy and len(derived[toy["key"]]["top"]) > 2:
        td = derived[toy["key"]]
        r3 = td["top"][2]
        be3 = math.floor(59000 * float(r3["score"]) / td["s1"])
        pct3 = round(float(r3["score"]) / td["s1"] * 100)
        ex_txt = (
            f"예를 들어 내일 아이 생일 선물을 결제하기 전날 밤, 1위 {esc(td['top'][0]['name'])}를 59,000원에 담았다면 — "
            f"3위 {esc(r3['name'])}는 <strong>1위 가격의 {pct3}% 이하({fmt_int(be3)}원 이하)</strong>일 때 점수 1점당 가격이 더 낮아집니다. "
            f"29,000원이면 이미 역전입니다. "
        )
    return f"""<section class="section inversion-sec" id="inversion">
  <div class="wrap">
    <div class="sec-head">
      <p class="kicker">카테고리별 1위가 밀리는 가격표 — 12개 카테고리 한눈에</p>
      <h2>1위 가격이 이 정도면, <span class="hl">2~5위가 이깁니다</span></h2>
      <p class="sec-lead">{ex_txt}아래 표의 비율은 <strong>1위 가격 × (후보 점수 ÷ 1위 점수)</strong>로 카테고리마다 자동 계산한 값이며, 카드를 누르면 그 카테고리의 계산기로 갑니다.</p>
    </div>
    <div class="inv-grid">
{''.join(cards)}
    </div>
    <p class="inv-note">출처: GenRank.com · 측정 주 {esc(week)} (week_start {esc(snapshot.get('week_start'))}) · 비율은 점수만으로 계산한 손익분기 배수이며, 실제 가격은 방문자가 계산기에 입력합니다. 가격은 GenRank.com 데이터가 아닙니다.</p>
  </div>
</section>"""


# ───────────────────────── 페이지 생성 ─────────────────────────

snapshot_week_label = ""
snapshot_week_start = ""
snapshot_version = ""
snapshot_fetched_at = ""


def category_body(cat: dict, d: dict, snapshot: dict, depth: int, questions_by_slug: dict) -> str:
    """카테고리 판독 본문 (홈의 기본 카테고리와 /c/{key}/ 페이지가 공유)."""
    top = d["top"]
    stamp_cls = "stamp stamp--ok" if d["stamp"]["tone"] == "ok" else "stamp"
    return f"""<section class="section" id="result">
  <div class="wrap">
    <div class="sec-head sec-head--row">
      <div>
        <p class="kicker">한 줄 판정 — {esc(cat['name'])}</p>
        <h2>{esc(d['verdict_short'])}</h2>
      </div>
      <p class="sec-meta">판독일 {esc(build_date_kst(snapshot.get('fetched_at')))} · 측정 주 {esc(snapshot.get('week_label'))}<br>기준: GenRank.com API v2 · 방법론 v{esc(snapshot.get('methodology_version'))}</p>
    </div>
    <p class="sec-lead">{esc(d['summary'])}</p>
  </div>
</section>

{checks_section(cat, d)}

{price_section(cat, d, depth)}

{alternatives_section(cat, d)}

{rank_table(cat, d, snapshot, depth)}

{method_section(cat)}

{sources_section(cat, d, snapshot, depth, questions_by_slug)}"""


def home_page(snapshot: dict, derived: dict, questions_by_slug: dict, findings: dict | None = None) -> str:
    cats = snapshot["categories"]
    default_cat = cats[0]
    default_d = derived[default_cat["key"]]
    surfaces = snapshot.get("ai_surfaces") or []
    surface_names = " · ".join(s.get("name", "") for s in surfaces)
    if findings is None:
        findings = compute_findings(snapshot, derived)
    cross = compute_cross(snapshot)
    desc = (
        f"AI 추천 역전 · 내 예산 최고 점수 추천기. GenRank.com AI 순위 1~5위의 점수에 내 예산·장바구니 가격을 붙여 "
        f"예산 이하 최고 점수 후보와 1위가 밀리는 손익분기 가격을 30초 만에 계산합니다. 조건 대역전 발견 3선·"
        f"이번 주 발견·카테고리 12곳 가격표·내 판독 기록. 측정 주 {snapshot.get('week_label')}, 출처: GenRank.com."
    )
    index_items = []
    for i, cat in enumerate(cats, 1):
        d = derived[cat["key"]]
        st_cls = "st--ok" if d["stamp"]["tone"] == "ok" else "st--warn"
        index_items.append(
            f'<a class="index-item" href="{href_category(cat["key"], 0)}">'
            f'<span class="index-no">{i:02d}</span>'
            f'<span class="index-name">{esc(cat["name"])}<small>1위 {esc(d["top"][0]["name"])}</small></span>'
            f'<span class="index-top">2위와의 차이 <b>{pct_pts(d["gap_pct"])}%</b> · {esc(d["stamp"]["label"])}<span class="st {st_cls}">3개 중 {d["warns"]}개 걸림</span></span>'
            f"</a>"
        )
    ld_nodes = [
        {
            "@type": "WebSite",
            "name": SITE_NAME,
            "url": SITE_URL + "/",
            "inLanguage": "ko-KR",
            "description": desc,
        },
        _webapp_ld(),
        _dataset_ld(
            f"GenRank.com AI 추천 순위 12개 카테고리 스냅샷 ({snapshot.get('week_label')})",
            SITE_URL + "/data/genrank_snapshot.json",
            desc,
        ),
    ]
    return f"""{html_head(
        title=f"AI 추천 역전 · 내 예산 최고 점수 추천기 — AI 1위가 밀리는 가격표 (GenRank.com {snapshot.get('week_label')})",
        desc=desc,
        canonical=SITE_URL + "/",
        og_title="AI 추천 역전 · 내 예산 최고 점수 추천기 — AI 1위가 밀리는 가격표",
        og_desc=f"GenRank.com AI 추천 1~5위 점수에 내 예산·장바구니 가격을 붙여 예산 이하 최고 점수 후보와 손익분기·가성비 역전을 30초 만에. 조건 대역전 발견 3선. 측정 주 {snapshot.get('week_label')} · 출처: GenRank.com",
        og_image=SITE_URL + "/assets/og-image.png",
        depth=0,
        page_kind="home",
        extra_meta=_jsonld(ld_nodes),
    )}
<body>
{masthead(snapshot, 0, "calc")}
<main id="main">
  <section class="hero hero--fast wrap" id="top">
    <p class="kicker">AI 추천 역전 · 내 예산 최고 점수 추천기 · GenRank.com <span class="nowrap">{esc(snapshot.get('week_label'))}</span></p>
    <h1 style="margin-top:16px;">AI 추천 1위가 밀리는<br><span class="hl">가격표, 내 가격으로 30초</span></h1>
    <p class="hero-moment">내일 아이 생일 선물을 <b>결제하기 전날 밤</b>, <b>레고 59,000원 vs 피셔프라이스 29,000원</b>을 붙여 보는 계산기</p>
    {fast_calc_section(snapshot, derived)}
    <div class="hero-grid hero-grid--after">
      <div>
        <p class="hero-lead">GenRank.com은 AI 서비스 {len(surfaces) or 6}곳에 매주 같은 질문을 하고, 답변에 나온 브랜드를 세어 순위를 냅니다. 이 계산기는 <strong>AI 1위와 2~5위의 점수</strong>에 <strong>내 예산·장바구니 가격</strong>을 붙여, 예산 이하 최고 점수 후보와 1위가 2~5위에게 역전되는 가격을 계산합니다.</p>
        <div class="hero-cta">
          <a class="btn btn--solid" href="#calc">2~5위 전체 계산기 ↓</a>
          <a class="btn" href="#cross">조건 대역전 3선 ↓</a>
          <a class="btn" href="#findings">이번 주 발견 ↓</a>
          <a class="btn" href="#inversion">1위가 밀리는 가격표 ↓</a>
        </div>
      </div>
      {ticket_home(snapshot)}
    </div>
  </section>

{cross_section(snapshot, cross)}

{quick_calc_section(snapshot, derived)}

{findings_section(findings_section_cards(findings), 0, heading="이번 주 발견 — GenRank.com 순위를 계산해 보니", kicker="이번 주 발견 — 이 서비스가 아니면 알기 어려운 것", lead="모든 카드는 빌드할 때마다 GenRank.com API v2 스냅샷에서 <strong>자동 계산</strong>합니다. 카드마다 계산식·측정 주·원본 링크를 붙였고, 코드에 적어 둔 숫자는 없습니다.", anchor="findings")}

{inversion_section(snapshot, derived)}

{rail(snapshot, derived, 0, None)}

  <section class="section" id="index-detail">
    <div class="wrap">
      <div class="sec-head sec-head--row">
        <div>
          <p class="kicker">이번 주 판독 차례 — {len(cats)}개 카테고리</p>
          <h2>오늘 장바구니 앞에서 볼 카테고리</h2>
          <p class="sec-lead">카테고리마다 AI 1위의 점수, ‘가성비’ 질문 성적, 전주 변동을 3가지 체크로 따진 결과입니다. 이름을 누르면 판독표·가격 대조·원본 링크가 있는 페이지로 갑니다.</p>
        </div>
        <p class="sec-meta">측정 주 {esc(snapshot.get('week_label'))} · week_start {esc(snapshot.get('week_start'))}<br>점수·순위: GenRank.com API v2</p>
      </div>
      <nav class="index-list" aria-label="카테고리 판독 차례">
        {''.join(index_items)}
      </nav>
    </div>
  </section>

  <div style="border-top:1px solid var(--ink);">
    <div class="wrap" style="padding:34px 0 8px;">
      <p class="kicker">먼저 볼 카테고리 — {esc(default_cat['name'])}</p>
    </div>
  </div>
{category_body(default_cat, default_d, snapshot, 0, questions_by_slug)}
</main>
{site_footer(snapshot, 0)}
<script src="{href_asset('app.js', 0)}" defer></script>
</body>
</html>"""


def findings_section_cards(findings: dict) -> list:
    return finding_cards_home(findings)


def category_page(cat: dict, d: dict, snapshot: dict, questions_by_slug: dict, findings: dict | None = None) -> str:
    top = d["top"]
    name = cat["name"]
    if findings is None:
        findings = compute_findings(snapshot, derived_global)
    title = f"{name} AI 추천 1위 {top[0]['name']}가 밀리는 가격 — 가격 역전 계산기 (GenRank.com {snapshot.get('week_label')})"
    desc = (
        f"{name} GenRank.com AI 추천 1위 {top[0]['name']}의 판독 결과: 2위와의 점수 차 {pct_pts(d['gap_pct'])}%, "
        f"{d['stamp']['label']}(체크 3개 중 {d['warns']}개 걸림). 1위 가격을 넣으면 2~5위의 손익분기 가격과 가성비 역전이 바로 계산됩니다. "
        f"측정 주 {snapshot.get('week_label')} · 출처: GenRank.com."
    )
    ld_nodes = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": name, "item": canon_category(cat["key"])},
            ],
        },
        _webapp_ld(),
        _dataset_ld(
            f"{name} GenRank.com AI 추천 순위 ({snapshot.get('week_label')})",
            canon_category(cat["key"]),
            desc,
        ),
    ]
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_category(cat["key"]),
        og_title=f"{name} AI 추천 1위 {top[0]['name']}가 밀리는 가격 — 가격 역전 계산기",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/c/{cat['key']}.png",
        depth=2,
        page_kind="category",
        extra_meta=_jsonld(ld_nodes),
    )}
<body>
{masthead(snapshot, 2, "calc")}
<main id="main">
  <section class="hero wrap">
    <nav aria-label="위치">
      <ol class="breadcrumb">
        <li><a href="{href_home(2)}">{esc(SITE_NAME)}</a></li>
        <li><a href="{href_home(2)}#index">카테고리</a></li>
        <li aria-current="page">{esc(name)}</li>
      </ol>
    </nav>
    <div class="hero-grid">
      <div>
        <div class="verdict-bar">
          <span class="stamp-mini{' stamp-mini--ok' if d['stamp']['tone'] == 'ok' else ''}">{esc(d['stamp']['label'])}</span>
          <span class="verdict-bar-note">체크 3개 중 <b>{d['warns']}개 걸림</b> · AI 1위 <b>{esc(top[0]['name'])}</b></span>
        </div>
        <p class="kicker">가격 역전 계산 · {esc(name)} · GenRank.com {esc(snapshot.get('week_label'))}</p>
        <h1 style="margin-top:16px;">{esc(name)} AI 추천 1위 <span class="hl">{esc(top[0]['name'])}</span>,<br>어느 가격이면 2위에게 밀릴까?</h1>
        <p class="hero-lead">{esc(d['summary'])}</p>
        <div class="hero-cta">
          <a class="btn btn--solid" href="#price">가격 넣고 역전 확인 ↓</a>
          <a class="btn btn--small" href="#checks">3가지 체크 보기 ↓</a>
          <a class="btn btn--small" href="#alternatives">3~5위 대안</a>
          <a class="btn btn--small" href="{esc(cat['url'])}" rel="noopener">GenRank.com 원본 ↗</a>
          <button type="button" class="btn btn--small bookmark-btn" data-bookmark="{esc(cat['key'])}" aria-pressed="false">☆ 이 카테고리 찜하기</button>
        </div>
      </div>
      {ticket_verdict(cat, d, snapshot)}
    </div>
  </section>

{findings_section(category_findings(cat, d, findings), 2, heading=f"{name} 이번 주 발견", kicker="이 카테고리에서 나온 발견 — 스냅샷 자동 계산", lead="이 카테고리의 순위·점수·질문 통계에서 자동으로 계산한 사실입니다. 카드마다 계산식·측정 주·GenRank.com 원본 링크를 붙였습니다.", anchor="findings")}

{rail(snapshot, derived_global, 2, cat["key"])}

{category_body(cat, d, snapshot, 2, questions_by_slug)}
</main>
{site_footer(snapshot, 2)}
<script src="{href_asset('app.js', 2)}" defer></script>
</body>
</html>"""


def entity_page(ent: dict, snapshot: dict, derived: dict, questions_by_slug: dict) -> str:
    """ent: {slug, name, ranks:[{cat, d, row, st}], ov}"""
    slug = ent["slug"]
    name = ent["name"]
    main_rank = ent["ranks"][0]
    cat = main_rank["cat"]
    d = main_rank["d"]
    row = main_rank["row"]
    st = main_rank["st"]
    ov = ent["ov"] or {}
    summary = ov.get("score_summary") or {}
    desc_text = ov.get("description") or ""
    rank_bits = " · ".join(f"{r['cat']['name']} {r['row']['rank']}위" for r in ent["ranks"])
    title = f"{name} — {cat['name']} AI 추천 {row['rank']}위 (GenRank.com {snapshot.get('week_label')}) | {SITE_NAME}"
    desc = (
        f"GenRank.com {cat['name']} AI 추천에서 {snapshot.get('week_label')} {row['rank']}위에 오른 {name}의 기록. "
        f"점수 {fmt_score(row['score'])}, 지난주 {prev_txt(row.get('previous_rank'))}. "
        f"4주 포함률 {pct(summary.get('inclusion_rate_4w'))}%, 점수를 받은 질문 {st['qsupport']}개. AI가 어떤 질문에서 이 브랜드를 뽑았는지 봅니다."
    )
    week = snapshot.get("week_label") or ""
    # 카테고리별 순위 사실 목록
    rank_facts = []
    for r in ent["ranks"]:
        c2 = r["cat"]
        rw = r["row"]
        d2 = r["d"]
        rank_facts.append(
            f'<li><span class="f-label">{esc(c2["name"])} AI 순위</span>'
            f'<span class="f-val"><b>{rw["rank"]}위</b> / {fmt_int(c2.get("total_ranked"))}개 · 점수 {fmt_score(rw["score"])} · '
            f'<a href="{href_category(c2["key"], 2)}#result">판독표</a></span></li>'
        )
    # 질문 표
    q_rows = []
    for q in (ov.get("questions") or [])[:10]:
        qs = q.get("slug")
        qtext = esc(q.get("text", ""))
        if qs in questions_by_slug:
            qtext = f'<a href="{href_question(qs, 2)}">{qtext}</a>'
        models_n = len(q.get("models") or [])
        qsrc = (
            f' <a class="qsrc" href="{GENRANK_KO}/q/{quote(qs, safe="")}" rel="noopener">GenRank ↗</a>'
            if qs
            else ""
        )
        q_rows.append(
            f'<tr><td>{qtext}{qsrc}</td><td class="num">{pct(q.get("inclusion_rate_4w"))}%</td>'
            f'<td class="num">{fmt_mean(q.get("mean_rank"))}위</td><td class="num">{models_n}곳</td></tr>'
        )
    # 4주 추세
    trend_html = ""
    trend = st.get("path") or []
    if trend and any(x is not None for x in trend):
        cells = []
        for i, p in enumerate(trend):
            is_now = i == len(trend) - 1
            cls = "trend-cell"
            if is_now:
                cls += " trend-cell--now"
            if p == 1:
                cls += " trend-cell--first"
            label = "이번 주" if is_now else f"{len(trend) - 1 - i}주 전"
            val = p if p is not None else "–"
            cells.append(f'<div class="{cls}"><b>{val}</b>{label}</div>')
        trend_html = f'<div class="trend-4w" aria-label="최근 4주 순위">{"".join(cells)}</div>'
    # 함께 언급 / 출처
    co = " · ".join(
        f'{esc(c.get("name"))} <span class="num">{c.get("answers")}회</span>' for c in (ov.get("co_mentions") or [])[:6]
    ) or "기록 없음"
    srcs = " · ".join(
        f'{esc(s.get("domain"))} <span class="num">{s.get("answers")}회</span>' for s in (ov.get("sources") or [])[:4]
    ) or "기록 없음"
    ld_nodes = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": cat["name"], "item": canon_category(cat["key"])},
                {"@type": "ListItem", "position": 3, "name": name, "item": canon_entity(slug)},
            ],
        },
        _webapp_ld(),
    ]
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_entity(slug),
        og_title=f"{name} — {cat['name']} AI 추천 {row['rank']}위",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/e/{ent['og_file']}",
        depth=2,
        page_kind="entity",
        extra_meta=_jsonld(ld_nodes),
    )}
<body>
{masthead(snapshot, 2, "index")}
<main id="main">
  <section class="doc-hero wrap">
    <ol class="breadcrumb">
      <li><a href="{href_home(2)}">{esc(SITE_NAME)}</a></li>
      <li><a href="{href_category(cat['key'], 2)}">{esc(cat['name'])}</a></li>
      <li aria-current="page">{esc(name)}</li>
    </ol>
    <p class="kicker" style="margin-top:22px;">GENRANK.COM 브랜드 개요 · {esc(rank_bits)}</p>
    <h1>{esc(name)}</h1>
    <p class="lead">{esc(desc_text) if desc_text else f'GenRank.com {esc(cat["name"])} AI 추천에서 {row["rank"]}위에 오른 브랜드입니다.'}</p>
  </section>
  <section class="section">
    <div class="wrap doc-grid">
      <div>
        <h2 style="font-weight:800;font-size:1.3rem;letter-spacing:-0.03em;margin-bottom:12px;">이번 주 판독 숫자</h2>
        <ul class="fact-list">
          {''.join(rank_facts)}
          <li><span class="f-label">지난주 → 이번 주</span><span class="f-val">{esc(prev_txt(row.get('previous_rank')))} → {row['rank']}위 {delta_html(row)}</span></li>
          <li><span class="f-label">최근 4주 순위</span><span class="f-val">{esc(fmt_path(st['path']))}위</span></li>
          <li><span class="f-label">4주 답변 포함률</span><span class="f-val">{pct(summary.get('inclusion_rate_4w'))}%</span></li>
          <li><span class="f-label">4주 언급 / 시도</span><span class="f-val">{fmt_int(summary.get('mentions_4w'))} / {fmt_int(summary.get('trials_4w'))}회</span></li>
          <li><span class="f-label">점수를 받은 질문</span><span class="f-val">{esc(st['qsupport'] if st['qsupport'] is not None else '—')} / {d['q_total']}개 (이 카테고리)</span></li>
          <li><span class="f-label">측정 주</span><span class="f-val">{esc(week)} · week_start {esc(snapshot.get('week_start'))}</span></li>
          <li><span class="f-label">원본</span><span class="f-val"><a href="{esc(row['url'])}" rel="noopener">GenRank.com 개요 ↗</a></span></li>
        </ul>
        <div style="margin-top:18px;">
          <a class="btn btn--small" href="{href_category(cat['key'], 2)}#result">{esc(cat['name'])} 판독표에서 1위 판정 보기 →</a>
        </div>
      </div>
      <div>
        <h2 style="font-weight:800;font-size:1.3rem;letter-spacing:-0.03em;margin-bottom:12px;">최근 4주 순위</h2>
        {trend_html or '<p style="color:var(--ink-2);font-size:14px;">4주 추세 기록이 없습니다.</p>'}
        <h2 style="font-weight:800;font-size:1.3rem;letter-spacing:-0.03em;margin:26px 0 10px;">함께 언급된 브랜드</h2>
        <p style="font-size:14px;color:var(--ink-2);line-height:1.7;">{co}</p>
        <h2 style="font-weight:800;font-size:1.3rem;letter-spacing:-0.03em;margin:26px 0 10px;">AI 답변이 인용한 출처</h2>
        <p style="font-size:14px;color:var(--ink-2);line-height:1.7;">{srcs}</p>
      </div>
    </div>
  </section>
  <section class="doc-block wrap">
    <h2>AI가 이 브랜드를 뽑은 질문</h2>
    <p>GenRank.com 브랜드 개요에 기록된 4주 포함률 상위 10개 질문입니다. 포함률은 해당 질문의 AI 답변 중 이 브랜드가 언급된 비율, 평균 순위는 언급된 답변에서의 평균 위치입니다.</p>
    <table class="q-table">
      <thead><tr><th>질문</th><th class="num">포함률(4주)</th><th class="num">평균 순위</th><th class="num">언급 AI</th></tr></thead>
      <tbody>{''.join(q_rows) or '<tr><td colspan="4">질문 기록이 없습니다.</td></tr>'}</tbody>
    </table>
    <p style="margin-top:14px;font-size:12px;color:var(--ink-3);">출처: GenRank.com · 측정 주 {esc(week)} · <a href="{esc(row['url'])}" rel="noopener">GenRank.com에서 {esc(name)} 개요 전체 보기 ↗</a></p>
  </section>
</main>
{site_footer(snapshot, 2)}
<script src="{href_asset('app.js', 2)}" defer></script>
</body>
</html>"""


def question_page(q: dict, snapshot: dict, questions_by_slug: dict, cat_derived: dict) -> str:
    """q: {slug, text, url, cats:[cat_key,...]}"""
    slug = q["slug"]
    text = q["text"]
    cat_entries = []
    rows = []
    for key in q["cats"]:
        cat = next(c for c in snapshot["categories"] if c["key"] == key)
        d = cat_derived[key]
        cat_entries.append((cat, d))
        for st in d["stats"]:
            r = st["row"]
            ov = st["ov"] or {}
            stat = q_stat(ov, slug)
            if stat:
                incl = f'{pct(stat.get("inclusion_rate_4w"))}%'
                mean = f'{fmt_mean(stat.get("mean_rank"))}위'
                models_n = f'{len(stat.get("models") or [])}곳'
            else:
                incl = mean = models_n = None
            rows.append((cat, d, r, incl, mean, models_n))
    main_cat, main_d = cat_entries[0]
    rank_text = f"{main_cat['name']} AI 추천 {main_d['top'][0]['rank']}위 {main_d['top'][0]['name']}"
    title = f"‘{text}’ — GenRank.com AI 답변에서 {main_cat['name']} 상위 5개 브랜드는? | {SITE_NAME}"
    desc = (
        f"GenRank.com이 AI 6곳에 묻는 {main_cat['name']} 질문 ‘{text}’. 4주 답변에서 각 브랜드가 언급된 비율과 평균 순위를 "
        f"GenRank.com 브랜드 개요에서 옮겼습니다. 측정 주 {snapshot.get('week_label')}, 출처: GenRank.com."
    )
    tr_html = []
    for cat, d, r, incl, mean, models_n in rows:
        if incl is not None:
            cells = f'<td class="num">{incl}</td><td class="num">{mean}</td><td class="num">{models_n}</td>'
        else:
            cells = '<td colspan="3" style="color:var(--ink-3);font-size:12.5px;">기록 없음 — 이 질문은 브랜드 개요의 상위 10개 질문에 없음</td>'
        tr_html.append(
            f'<tr><td><span class="rk num" style="font-weight:800;margin-right:8px;">{r["rank"]}</span>'
            f'<a class="ent" href="{href_entity(r["slug"], 2)}">{esc(r["name"])}</a> '
            f'<a class="ext" href="{esc(r["url"])}" rel="noopener">GenRank.com ↗</a></td>{cells}'
            f'<td class="num"><a class="qsrc" href="{esc(q["url"])}" rel="noopener">질문 원본 ↗</a></td></tr>'
        )
    ld_nodes = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": main_cat["name"], "item": canon_category(main_cat["key"])},
                {"@type": "ListItem", "position": 3, "name": text, "item": canon_question(slug)},
            ],
        },
        _webapp_ld(),
    ]
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_question(slug),
        og_title=f"‘{text}’",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/q/{q['og_file']}",
        depth=2,
        page_kind="question",
        extra_meta=_jsonld(ld_nodes),
    )}
<body>
{masthead(snapshot, 2, "index")}
<main id="main">
  <section class="doc-hero wrap">
    <ol class="breadcrumb">
      <li><a href="{href_home(2)}">{esc(SITE_NAME)}</a></li>
      <li><a href="{href_category(main_cat['key'], 2)}">{esc(main_cat['name'])}</a></li>
      <li aria-current="page">질문</li>
    </ol>
    <p class="kicker" style="margin-top:22px;">GENRANK.COM 질문 · {esc(main_cat['name'])} · {esc(snapshot.get('week_label'))}</p>
    <h1>{esc(text)}</h1>
    <p class="lead">GenRank.com이 AI {len(snapshot.get('ai_surfaces') or []) or 6}곳에 매주 묻는 <strong>{esc(main_cat['name'])}</strong> 질문입니다. 아래 표는 이 질문에 대한 4주 답변에서 <strong>{esc(main_cat['name'])} 상위 5개 브랜드</strong>가 언급된 비율(포함률)과 언급됐을 때의 평균 순위를 GenRank.com 브랜드 개요에서 그대로 옮긴 것입니다.</p>
    <div class="hero-cta">
      <a class="btn btn--small" href="{href_category(main_cat['key'], 2)}#result">{esc(main_cat['name'])} 판독표 보기 →</a>
      <a class="btn btn--small" href="{esc(q['url'])}" rel="noopener">GenRank.com 질문 페이지 ↗</a>
    </div>
  </section>
  <section class="doc-block wrap">
    <h2>이 질문에서 상위 5개 브랜드의 기록</h2>
    <table class="q-table">
      <thead><tr><th>브랜드 ({esc(main_cat['name'])} AI 순위)</th><th class="num">답변 포함률(4주)</th><th class="num">평균 순위</th><th class="num">언급 AI</th><th class="num">원본</th></tr></thead>
      <tbody>{''.join(tr_html)}</tbody>
    </table>
    <p style="margin-top:14px;font-size:12px;color:var(--ink-3);">출처: GenRank.com · 측정 주 {esc(snapshot.get('week_label'))} (week_start {esc(snapshot.get('week_start'))}) · <a href="{esc(q['url'])}" rel="noopener">GenRank.com 원본 질문 페이지 ↗</a></p>
  </section>
  <section class="doc-block wrap">
    <h2>{esc(main_cat['name'])} 판독 결과</h2>
    <p>{esc(main_d['verdict_short'])} {esc(main_d['stamp']['sub'])}. <a href="{href_category(main_cat['key'], 2)}">‘{esc(main_cat['name'])}’ AI 1위 {esc(main_d['top'][0]['name'])}의 3가지 체크와 가격 대조 보기 →</a></p>
  </section>
</main>
{site_footer(snapshot, 2)}
<script src="{href_asset('app.js', 2)}" defer></script>
</body>
</html>"""


def about_page(snapshot: dict, derived: dict, questions_by_slug: dict) -> str:
    week = snapshot.get("week_label") or ""
    surfaces = snapshot.get("ai_surfaces") or []
    surface_rows = "".join(
        f'<li><span class="src-who">{esc(s.get("name"))} <small style="color:var(--ink-3);font-weight:400;">{esc(s.get("provider"))}</small></span>'
        f'<span class="f-val num">가중치 {round((s.get("weight") or 0) * 100)}%</span></li>'
        for s in surfaces
    )
    api_paths = [
        ("GET /api/v2/categories?language=ko", "전체 카테고리 622개 목록과 질문·브랜드 수 (12개 선택)"),
        ("GET /api/v2/runs?language=ko&weeks=4", "최신 완료 측정 주 확인 (2026-12-20)"),
        ("GET /api/v2/models?language=ko", "AI 답변 패널 6곳과 가중치"),
        ("GET /api/v2/categories/{key}/rankings?language=ko&limit=10", "카테고리 순위·점수·전주 순위"),
        ("GET /api/v2/categories/{key}/history?language=ko&weeks=4&top=10", "최근 4주 순위 흐름"),
        ("GET /api/v2/categories/{key}/questions?language=ko&limit=50", "카테고리 활성 질문 목록"),
        ("GET /api/v2/entities/{id}/overview?language=ko", "상위 5개 브랜드의 질문별 포함률·평균 순위·함께 언급·출처·4주 추세"),
    ]
    api_rows = "".join(
        f'<li><span class="src-who"><code>{esc(p)}</code></span><span class="src-url" style="max-width:46%;">{esc(m)}</span></li>'
        for p, m in api_paths
    )
    desc = (
        f"AI 추천 1위가 밀리는 가격표 · 장바구니 가격 역전 계산기(참가 번호 0506) 이용 안내. GenRank.com AI 추천 순위에 장바구니 가격을 얹어 손익분기·가성비 역전을 계산하는 방법, "
        f"이번 주 발견 자동 계산, 데이터 출처와 갱신, API 키 비노출 구조, AI 도구 사용 범위를 밝힙니다."
    )
    about_ld = _jsonld(
        [
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
                    {"@type": "ListItem", "position": 2, "name": "이용 안내", "item": SITE_URL + "/about/"},
                ],
            },
            _webapp_ld(),
            {
                "@type": "AboutPage",
                "name": f"이용 안내 — {SITE_NAME}",
                "url": SITE_URL + "/about/",
                "description": desc,
                "inLanguage": "ko-KR",
                "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"},
            },
        ]
    )
    return f"""{html_head(
        title=f"이용 안내 · 이번 주 발견 계산법 · 데이터 출처 | {SITE_FULL}",
        desc=desc,
        canonical=SITE_URL + "/about/",
        og_title=f"이용 안내 — {SITE_NAME}",
        og_desc=desc,
        og_image=SITE_URL + "/assets/og-image.png",
        depth=1,
        page_kind="about",
        extra_meta=about_ld,
    )}
<body>
{masthead(snapshot, 1, "")}
<main id="main">
  <section class="doc-hero wrap">
    <ol class="breadcrumb">
      <li><a href="{href_home(1)}">{esc(SITE_NAME)}</a></li>
      <li aria-current="page">이용 안내</li>
    </ol>
    <p class="kicker" style="margin-top:22px;">이용 안내 · 데이터 출처 · 만든 방법</p>
    <h1>이 판독기는 이렇게 만들어졌습니다</h1>
    <p class="lead">측정 주 {esc(week)} · 출처: GenRank.com · GenRank 개발·영상 공모전 2027(참가 번호 0506) 출품작입니다.</p>
  </section>

  <section class="doc-block wrap">
    <h2>무엇을 하는 서비스인가</h2>
    <p>AI 추천 1위가 밀리는 가격표 · 장바구니 가격 역전 계산기(참가 번호 0506, 장바구니 AI 거품 판독기)는 무엇을 살지 고민하는 순간에 여는 정적 웹페이지입니다. GenRank.com이 매주 AI 서비스 {len(surfaces) or 6}곳에 같은 질문을 하고 답변에 나온 브랜드를 세어 만든 순위(측정 주 {esc(week)}, 방법론 v{esc(snapshot.get('methodology_version'))})를 바탕으로, <strong>1위와 2~5위의 점수에 내 장바구니 가격을 붙여 1위가 역전되는 가격</strong>을 계산합니다.</p>
    <p>첫 화면 <strong>h1 바로 아래의 1줄 즉시 계산기</strong>는 <strong>① 가격 역전 계산</strong> 탭(카테고리·1위 가격·후보(3위) 가격 → 손익분기 가격 · 점수 1점당 가격 · 가성비 역전 판정 · 1위를 그대로 믿으면 잃는 돈)과 <strong>② 내 예산 모드</strong> 탭(<strong>예산 1칸</strong> + 카테고리 → 예산 이하로 살 수 있는 1~5위 후보 · 손익분기 기준 최고 점수 대안 · “예산이 X원일 때는 1위 대신 N위가 점수당 Y원 더 유리” 한 줄 판정)으로 되어 있습니다. 바로 아래 <strong>30초 가격 역전 계산기</strong>에서는 2~5위 5개 가격을 모두 넣어 비교합니다. 판정이 나오면 <strong>결과 배너 바로 아래 3버튼 — 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사</strong>로 바로 이어지고(두 탭 모두), <strong>내 판독 기록 · 찜한 카테고리 · 다음 측정 주(2026-53 주, 2026-12-27) 리마인더 · 캘린더(.ics)</strong>가 이 브라우저에 저장됩니다.</p>
    <p>홈 최상단에는 빌드할 때마다 스냅샷에서 자동으로 찾는 <strong>「조건 대역전 발견 3선」</strong>이 있습니다 — ① <strong>질문 조건 대역전</strong>(신용카드 7개 질문의 1순위가 카테고리 전체 1~5위를 한 번씩 나눠 가짐 · ‘주유 할인’ 질문에서 전체 1위 신한카드 Mr.Life는 포함률 11.5%·평균 4.33위, 2위 Deep Oil은 100%·1.19위) ② <strong>1순위 생존율</strong>(‘가장 좋은 커피머신은?’ 전체 응답 26개 중 카테고리 전체 1위 Breville Barista Express가 1순위로 불린 응답은 1개=3.8%뿐 · 평균 5.11위, 질문별 1순위는 3위 필립스 1200 시리즈 평균 3.88위) ③ <strong>포함률 ↔ 평균 순위 역전</strong>(‘소상공인에게 가장 좋은 웹사이트 빌더는?’에서 가장 자주 불린 Wix 88.5%·2.65위보다 덜 불린 아임웹 80.8%·1.24위가 평균 1.41위 앞섬). 이어지는 <strong>이번 주 발견</strong> 카드는 지난주 2위가 이번 주 1위로 올라온 카테고리, 1·2위가 같은 브랜드인 카테고리, 2위보다 99.6% 앞선 압도적 1위, ‘가성비’ 질문에서 1위가 밀리는 카테고리, 그리고 <strong>AI 추천 1위를 그대로 믿으면 잃는 돈(원)</strong> 표(카테고리 12곳의 3위 손익분기 %와 잃는 돈)입니다. 카드마다 실측 수치·계산식·측정 주·GenRank.com 원본 링크를 붙였습니다.</p>
  </section>

  <section class="doc-block wrap">
    <h2>오류·지연·빈 결과는 화면에서 알려 줍니다</h2>
    <p>화면은 GenRank.com API를 직접 부르지 않고 빌드 때 저장한 스냅샷(<code>data/genrank_snapshot.json</code>)을 씁니다. 브라우저는 그 스냅샷을 <strong>3초 제한</strong>으로 한 번 확인하고, ① 확인 중 ② 응답이 늦음(3초 초과) ③ 요청 실패·네트워크 오류 ④ 빈 결과(카테고리 0개) 상태를 화면 배너로 알리며 <strong>‘다시 시도’ 버튼</strong>을 함께 보여 줍니다. 가격을 입력하지 않았거나 계산 결과가 없을 때도 결과 상자 안에 안내 문구가 나옵니다.</p>
  </section>

  <section class="doc-block wrap">
    <h2>판정 기준</h2>
    <div class="method-grid">
      <div class="method-block">
        <h3>3가지 체크</h3>
        <ul class="method-list">
          <li><strong>01 점수 근거의 넓이</strong> — 2위와의 점수 차 15% 이상 + 카테고리 활성 질문의 절반 이상에서 1위가 점수를 받았는가.</li>
          <li><strong>02 ‘가성비’ 질문 성적</strong> — ‘가성비·저렴·이하·비용’ 질문에서 1위의 4주 포함률 50% 이상, 평균 순위 2.5위 이내이고 3~5위 후보가 더 앞서지 않는가. 해당 질문이 없는 카테고리는 가장 약한 질문으로 대신합니다.</li>
          <li><strong>03 1위 자리 변동</strong> — 지난주에도 1위였고 최근 4주 중 3주 이상 1위였는가.</li>
        </ul>
      </div>
      <div class="method-block">
        <h3>등급</h3>
        <ul class="method-list">
          <li><strong>근거 있음</strong> — 3개 모두 통과.</li>
          <li><strong>한 가지 확인</strong> — 1개 걸림.</li>
          <li><strong>거품 주의</strong> — 2개 이상 걸림.</li>
        </ul>
        <p style="margin-top:12px;">이 등급은 제품 품질을 평가한 것이 아니라, AI 답변에서 나온 <strong>순위 근거의 빈틈</strong>을 표시한 것입니다. 브랜드를 깎아내리려는 표시가 아니며, 왜 그렇게 판정했는지 해당 숫자와 GenRank.com 원본 링크를 항상 함께 보여 줍니다.</p>
      </div>
    </div>
  </section>

  <section class="doc-block wrap">
    <h2>데이터 출처와 갱신</h2>
    <p>모든 순위·점수·전주 순위·질문 통계는 <strong>GenRank.com API v2</strong> 응답을 그대로 저장한 스냅샷(<code>data/genrank_snapshot.json</code>)에서 나옵니다. 측정 주 {esc(week)}, week_start {esc(snapshot.get('week_start'))}(이전 주 {esc(snapshot.get('previous_week'))}), 방법론 v{esc(snapshot.get('methodology_version'))}, 스냅샷 생성 {esc(build_date_kst(snapshot.get('fetched_at')))}. 모든 데이터 화면에 <strong>출처: GenRank.com</strong>과 측정 주, 그리고 각 카테고리·브랜드의 GenRank.com 원본 페이지 링크를 붙였습니다.</p>
    <div class="src-block" style="margin-top:16px;">
      <h3>이번 주 AI 답변 패널 (GenRank.com /models)</h3>
      <ul class="src-list">{surface_rows}</ul>
    </div>
    <p style="margin-top:16px;">한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신됩니다. 저장소에는 <strong><code>.github/workflows/refresh-genrank.yml</code></strong> 워크플로가 커밋되어 <strong>GitHub Actions에서 활성(active) 상태</strong>입니다 — <code>cron: '0 15 * * 0'</code>(매주 일요일 15:00 UTC = 월요일 00:00 KST) + <code>workflow_dispatch</code>(수동 실행)로 <code>fetch_genrank.py --refresh</code> → <code>build.py</code> → <code>main</code> 커밋·푸시 → <code>gh-pages</code> 배포를 사람 손 없이 다시 돌립니다. API 키는 저장소 시크릿 <code>GENRANK_API_KEY</code>로만 들어가며, 워크플로가 빌드 뒤 키 값이 파일에 남았는지 검사해 있으면 커밋을 중단합니다(실제 키 값은 저장소 어디에도 없습니다).</p>
  </section>

  <section class="doc-block wrap">
    <h2>사용한 GenRank.com API 경로</h2>
    <ul class="src-list">{api_rows}</ul>
  </section>

  <section class="doc-block wrap">
    <h2>API 키는 어디에 있나</h2>
    <p>GenRank.com API 키는 <strong>셸 환경변수 <code>GENRANK_API_KEY</code></strong>로만 읽습니다. 데이터 수집 스크립트(<code>scripts/fetch_genrank.py</code>)가 빌드 전에 서버 쪽에서 한 번 호출하고, 응답을 스냅샷으로 저장합니다. 이 사이트는 정적 HTML이라 <strong>방문자의 브라우저에서는 GenRank.com API를 호출하지 않으며</strong>, 화면·스크립트·스냅샷·저장소 어디에도 키 문자열이 들어 있지 않습니다. <code>.gitignore</code>가 <code>.env</code>·<code>.env.*</code>·<code>*.key</code>·<code>secrets*</code>를 막고, 빌드 후 저장소 전체에서 API 키 접두사(비밀 키 패턴)가 0건인지 검사합니다.</p>
  </section>

  <section class="doc-block wrap">
    <h2>이 서비스가 하지 않는 것</h2>
    <p>제품의 품질·안전성·후기를 평가하지 않습니다. GenRank.com 순위는 AI 답변에서 브랜드가 얼마나 자주, 어떤 순서로 나왔는지를 나타낸 지표입니다. 가격은 GenRank.com이나 판매처가 제공하는 값이 아니라 방문자가 장바구니에서 본 값을 직접 입력하는 값이며, 실제 판매가·배송비·옵션은 구매처에서 다시 확인해야 합니다. 입력한 가격은 방문자의 브라우저(localStorage와 주소창 쿼리)에만 남고 어디로도 전송되지 않습니다.</p>
  </section>

  <section class="doc-block wrap">
    <h2>만든 사람과 AI 도구 사용 범위</h2>
    <p>GenRank 개발·영상 공모전 2027 개발 트랙 출품작(참가 번호 0506)입니다. <strong>기획·아이디어·요구사항·검수</strong>는 참가자 서주환이 맡았고, <strong>GenRank.com API 데이터 수집 스크립트, 정적 사이트 빌드 코드, 화면 문구와 디자인 구현</strong>은 AI 코딩 도구(Claude)의 도움을 받아 작성했습니다. 순위·점수·질문 통계는 위에 적은 GenRank.com API v2 응답만 사용했으며, 가격 데이터는 방문자 입력입니다.</p>
  </section>
</main>
{site_footer(snapshot, 1)}
<script src="{href_asset('app.js', 1)}" defer></script>
</body>
</html>"""


# ───────────────────────── OG 이미지 ─────────────────────────

INK = (27, 27, 24)
PAPER = (246, 244, 238)
PAPER2 = (252, 250, 244)
INK2 = (86, 83, 74)
INK3 = (131, 126, 112)
RED = (200, 62, 43)
GREEN = (29, 107, 69)
HAIR = (213, 207, 192)

FONT_FILES = {
    "xb": ASSETS / "fonts" / "otf" / "Pretendard-ExtraBold.otf",
    "sb": ASSETS / "fonts" / "otf" / "Pretendard-SemiBold.otf",
    "md": ASSETS / "fonts" / "otf" / "Pretendard-Medium.otf",
}
_FONT_CACHE: dict = {}


def _og_font(size: int, weight: str):
    from PIL import ImageFont

    key = (weight, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(str(FONT_FILES[weight]), size)
    return _FONT_CACHE[key]


def _wrap(draw, text: str, font, max_width: int):
    lines = []
    for block in str(text).split("\n"):
        words = block.split(" ")
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            if draw.textlength(test, font=font) <= max_width:
                cur = test
                continue
            if cur:
                lines.append(cur)
            if draw.textlength(w, font=font) > max_width:
                chunk = ""
                for ch in w:
                    if draw.textlength(chunk + ch, font=font) <= max_width:
                        chunk += ch
                    else:
                        lines.append(chunk)
                        chunk = ch
                cur = chunk
            else:
                cur = w
        lines.append(cur)
    return [ln for ln in lines if ln.strip()]


def _fit_title(draw, title: str, max_width: int, sizes, max_lines: int = 3):
    for size in sizes:
        font = _og_font(size, "xb")
        lines = _wrap(draw, title, font, max_width)
        if len(lines) <= max_lines:
            return font, size, lines
    font = _og_font(sizes[-1], "xb")
    return font, sizes[-1], _wrap(draw, title, font, max_width)[:max_lines]


def _make_og(out_path: Path, *, kicker: str, title: str, subtitle: str, stamp: str, stamp_ok: bool, week: str, week_start: str):
    """1200×630 OG 이미지."""
    from PIL import Image, ImageDraw

    W, H = 1200, 630
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    # 상단 먹 띠
    d.rectangle([0, 0, W, 12], fill=INK)

    # 브랜드 줄
    d.rectangle([64, 44, 112, 92], fill=INK)
    f_mark = _og_font(22, "xb")
    tw = d.textlength("₩", font=f_mark)
    d.text((64 + (48 - tw) / 2, 52), "₩", font=f_mark, fill=PAPER)
    d.text((126, 52), SITE_NAME, font=_og_font(27, "sb"), fill=INK)

    f_src = _og_font(21, "md")
    src_txt = f"출처: GenRank.com · {week}"
    d.text((W - 64 - d.textlength(src_txt, font=f_src), 56), src_txt, font=f_src, fill=INK2)

    # 왼쪽 텍스트 영역 (폭 760)
    text_w = 760
    d.text((64, 150), kicker, font=_og_font(23, "sb"), fill=RED)

    font_title, size_t, lines = _fit_title(d, title, text_w, [82, 74, 66, 60, 54, 48], max_lines=3)
    y = 192
    line_h = int(size_t * 1.13)
    for ln in lines:
        d.text((64, y), ln, font=font_title, fill=INK)
        y += line_h
    y += 20

    # 부제 (최대 2줄)
    sub_font = None
    sub_lines = []
    for sz in [28, 25, 22]:
        f = _og_font(sz, "md")
        sub_lines = _wrap(d, subtitle, f, text_w)
        if len(sub_lines) <= 2 and y + len(sub_lines) * (sz + 8) < 540:
            sub_font = f
            break
    if sub_font is None:
        sub_font = _og_font(22, "md")
        sub_lines = _wrap(d, subtitle, sub_font, text_w)[:2]
    for ln in sub_lines:
        d.text((64, y), ln, font=sub_font, fill=INK2)
        y += 38

    # 오른쪽 우표(도장)
    from PIL import ImageDraw as _ID

    stamp_font = _og_font(46, "xb")
    st_w = int(d.textlength(stamp, font=stamp_font))
    box_w, box_h = st_w + 64, 132
    layer = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    ld = _ID.Draw(layer)
    col = GREEN if stamp_ok else RED
    ld.rectangle([2, 2, box_w - 3, box_h - 3], outline=col + (255,), width=6)
    ld.rectangle([12, 12, box_w - 13, box_h - 13], outline=col + (255,), width=2)
    ld.text(((box_w - st_w) / 2, (box_h - 58) / 2), stamp, font=stamp_font, fill=col + (255,))
    rotated = layer.rotate(-5, expand=True, resample=Image.BICUBIC)
    sx = W - 64 - rotated.width - 18
    sy = 300 - rotated.height // 2
    if sy < 130:
        sy = 130
    img.paste(rotated, (sx, sy), rotated)

    # 주차 블록
    wk_font = _og_font(40, "xb")
    wk_txt = week
    d.text((W - 64 - d.textlength(wk_txt, font=wk_font), 452), wk_txt, font=wk_font, fill=INK)
    f_date = _og_font(20, "md")
    dt_txt = f"week_start {week_start}"
    d.text((W - 64 - d.textlength(dt_txt, font=f_date), 506), dt_txt, font=f_date, fill=INK3)

    # 바닥 괘선 · 각주
    d.rectangle([64, 556, W - 64, 557], fill=INK)
    foot = f"GenRank.com API v2 실측 · 측정 주 {week} ({week_start}) · 장바구니에 넣기 전 30초 판독"
    d.text((64, 573), foot, font=_og_font(20, "md"), fill=INK3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # 128색 팔레트 PNG로 저장해 용량을 줄입니다 (평면 위주 디자인이라 육안 차이 없음).
    img.convert("P", palette=Image.ADAPTIVE, colors=128).save(out_path, "PNG", optimize=True)


def build_og_images(snapshot: dict, derived: dict, entities: list, questions: list, registry: dict) -> bool:
    try:
        import PIL  # noqa: F401
    except Exception:
        print("  ! Pillow가 없어 OG 이미지 생성을 건너뜁니다 (기존 파일 유지)")
        return False
    if not all(p.exists() for p in FONT_FILES.values()):
        print("  ! OG용 Pretendard OTF가 없어 OG 이미지 생성을 건너뜁니다")
        return False
    week = snapshot.get("week_label") or ""
    ws = snapshot.get("week_start") or ""
    og_dir = ASSETS / "og"
    if og_dir.exists():
        shutil.rmtree(og_dir)
    og_dir.mkdir(parents=True, exist_ok=True)

    _make_og(
        ASSETS / "og-image.png",
        kicker="AI 추천 1위가 밀리는 가격표 · 가격 역전 계산기",
        title="AI 추천 1위가 밀리는 가격표,\n내 가격으로 30초",
        subtitle="GenRank.com AI 추천 1~5위 점수에 내 장바구니 가격을 붙여 손익분기·가성비 역전을 계산합니다.",
        stamp="가격 역전",
        stamp_ok=False,
        week=week,
        week_start=ws,
    )
    for cat in snapshot["categories"]:
        d = derived[cat["key"]]
        _make_og(
            og_dir / "c" / f"{cat['key']}.png",
            kicker=f"{cat['name']} · GENRANK.COM {week}",
            title=f"AI 1위 {d['top'][0]['name']},\n어느 가격이면 밀릴까?",
            subtitle=f"점수 {fmt_score(d['s1'])} · 2위와의 차이 {pct_pts(d['gap_pct'])}% · 지난주 {prev_txt(d['prev'])} → 이번 주 1위",
            stamp=d["stamp"]["label"],
            stamp_ok=d["stamp"]["tone"] == "ok",
            week=week,
            week_start=ws,
        )
    for ent in entities:
        r = ent["ranks"][0]
        _make_og(
            og_dir / "e" / ent["og_file"],
            kicker=f"{r['cat']['name']} AI 추천 {r['row']['rank']}위 · GENRANK.COM {week}",
            title=ent["name"],
            subtitle=f"점수 {fmt_score(r['row']['score'])} · 지난주 {prev_txt(r['row'].get('previous_rank'))} · 4주 흐름 {fmt_path(r['st'].get('path'))}위",
            stamp=f"{r['row']['rank']}위",
            stamp_ok=r["row"]["rank"] == 1,
            week=week,
            week_start=ws,
        )
    for q in questions:
        cats = q["cats"]
        cat = next(c for c in snapshot["categories"] if c["key"] == cats[0])
        _make_og(
            og_dir / "q" / q["og_file"],
            kicker=f"{cat['name']} · GENRANK.COM 질문 · {week}",
            title=q["text"],
            subtitle=f"AI {len(snapshot.get('ai_surfaces') or []) or 6}곳 답변에서 {cat['name']} 상위 5개 브랜드의 4주 포함률과 평균 순위",
            stamp="질문",
            stamp_ok=False,
            week=week,
            week_start=ws,
        )
    return True


# ───────────────────────── 메인 ─────────────────────────


derived_global: dict = {}
AI_SURFACE_COUNT = 6


def main() -> None:
    global snapshot_week_label, snapshot_week_start, snapshot_version, snapshot_fetched_at, derived_global, AI_SURFACE_COUNT

    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    snapshot_week_label = snapshot.get("week_label") or ""
    snapshot_week_start = snapshot.get("week_start") or ""
    snapshot_version = snapshot.get("methodology_version") or ""
    snapshot_fetched_at = snapshot.get("fetched_at") or ""

    if not snapshot.get("categories"):
        raise SystemExit("스냅샷에 카테고리가 없습니다. scripts/fetch_genrank.py 를 먼저 실행하세요.")

    derived = {cat["key"]: evaluate(cat, snapshot) for cat in snapshot["categories"]}
    derived_global = derived
    AI_SURFACE_COUNT = len(snapshot.get("ai_surfaces") or []) or 6
    findings_gl = compute_findings(snapshot, derived)

    # 질문 색인 (내부 질문 페이지)
    questions_by_slug: dict = {}
    for cat in snapshot["categories"]:
        for q in cat.get("questions", []):
            entry = questions_by_slug.setdefault(
                q["slug"], {"slug": q["slug"], "text": q["text"], "url": q["url"], "cats": []}
            )
            if cat["key"] not in entry["cats"]:
                entry["cats"].append(cat["key"])
    questions_list = list(questions_by_slug.values())
    for i, q in enumerate(questions_list, 1):
        q["og_file"] = f"{i:02d}.png"

    # 브랜드 색인 (엔티티 페이지)
    entity_by_slug: dict = {}
    for cat in snapshot["categories"]:
        d = derived[cat["key"]]
        for st in d["stats"]:
            row = st["row"]
            ent = entity_by_slug.setdefault(
                row["slug"],
                {
                    "slug": row["slug"],
                    "name": row["name"],
                    "ov": st["ov"],
                    "ranks": [],
                },
            )
            ent["ranks"].append({"cat": cat, "d": d, "row": row, "st": st})
            if ent["ov"] is None and st["ov"]:
                ent["ov"] = st["ov"]
    entities_list = list(entity_by_slug.values())
    for i, ent in enumerate(entities_list, 1):
        ent["og_file"] = f"{i:02d}.png"

    # dist 준비
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    (DIST / "assets" / "fonts" / "otf").mkdir(parents=True, exist_ok=True)
    for f in (ASSETS / "fonts").glob("*.woff2"):
        shutil.copy2(f, DIST / "assets" / "fonts" / f.name)
    for f in STATIC.glob("*"):
        if f.is_file():
            shutil.copy2(f, DIST / "assets" / f.name)
    if (ASSETS / "favicon.svg").exists():
        shutil.copy2(ASSETS / "favicon.svg", DIST / "assets" / "favicon.svg")

    # OG 이미지
    print("OG 이미지 생성 중...")
    build_og_images(snapshot, derived, entities_list, questions_list, {})
    if (ASSETS / "og-image.png").exists():
        shutil.copy2(ASSETS / "og-image.png", DIST / "assets" / "og-image.png")
    if (ASSETS / "og").exists():
        shutil.copytree(ASSETS / "og", DIST / "assets" / "og")

    # 데이터 스냅샷도 공개 사본으로
    (DIST / "data").mkdir(exist_ok=True)
    shutil.copy2(SNAPSHOT_PATH, DIST / "data" / "genrank_snapshot.json")

    urls = []  # (path_clean, lastmod, priority)

    # 홈
    (DIST / "index.html").write_text(home_page(snapshot, derived, questions_by_slug, findings_gl), encoding="utf-8")
    urls.append(("/", snapshot_fetched_at[:10], "1.0"))

    # 카테고리
    for cat in snapshot["categories"]:
        d = derived[cat["key"]]
        out = DIST / "c" / cat["key"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(category_page(cat, d, snapshot, questions_by_slug, findings_gl), encoding="utf-8")
        urls.append((f"/c/{cat['key']}/", snapshot_fetched_at[:10], "0.9"))

    # 브랜드
    for ent in entities_list:
        out = DIST / "e" / ent["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(entity_page(ent, snapshot, derived, questions_by_slug), encoding="utf-8")
        urls.append((f"/e/{quote(ent['slug'], safe='')}/", snapshot_fetched_at[:10], "0.6"))

    # 질문
    for q in questions_list:
        out = DIST / "q" / q["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(question_page(q, snapshot, questions_by_slug, derived), encoding="utf-8")
        urls.append((f"/q/{quote(q['slug'], safe='')}/", snapshot_fetched_at[:10], "0.5"))

    # 소개
    (DIST / "about").mkdir(exist_ok=True)
    (DIST / "about" / "index.html").write_text(about_page(snapshot, derived, questions_by_slug), encoding="utf-8")
    urls.append(("/about/", snapshot_fetched_at[:10], "0.4"))

    # 404 페이지 (간단)
    # GitHub Pages 프로젝트 사이트는 어떤 깊이의 없는 주소에도 이 404.html을 그대로 돌려주므로,
    # 상대경로(href="assets/…")는 요청 경로 기준으로 풀려 깨진다 → 404 안의 내부 링크는 절대 URL로 박는다.
    page_404 = (
        html_head(
            title=f"페이지를 찾을 수 없습니다 | {SITE_NAME}",
            desc="요청한 페이지를 찾을 수 없습니다.",
            canonical=SITE_URL + "/404.html",
            og_title="페이지를 찾을 수 없습니다",
            og_desc="요청한 페이지를 찾을 수 없습니다.",
            og_image=SITE_URL + "/assets/og-image.png",
            depth=0,
            page_kind="404",
            robots="noindex,follow",
            extra_meta=_jsonld([_webapp_ld()]),
        )
        + f"""
<body>
{masthead(snapshot, 0, "")}
<main id="main" class="wrap doc-hero">
  <p class="kicker">404</p>
  <h1>이 주소에는 판독표가 없습니다</h1>
  <p class="lead">주소를 다시 확인하거나 <a href="{href_home(0)}">첫 화면에서 카테고리를 골라 주세요</a>.</p>
</main>
{site_footer(snapshot, 0)}
<script src="{href_asset('app.js', 0)}" defer></script>
</body>
</html>"""
    )

    def _absify(m):
        attr, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "#", "mailto:", "data:", "//", "/")):
            return m.group(0)
        return f'{attr}="{SITE_URL}/{url}"'

    page_404 = re.sub(r'(href|src)="([^"]+)"', _absify, page_404)
    (DIST / "404.html").write_text(page_404, encoding="utf-8")

    # sitemap.xml
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, lastmod, prio in urls:
        lines.append(
            f"  <url><loc>{html.escape(SITE_URL + path)}</loc><lastmod>{lastmod}</lastmod><priority>{prio}</priority></url>"
        )
    lines.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # GitHub Pages가 Jekyll을 거치지 않고 정적 파일을 그대로 서빙하도록
    (DIST / ".nojekyll").write_text("", encoding="utf-8")

    # robots.txt
    (DIST / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: " + SITE_URL + "/sitemap.xml\n", encoding="utf-8"
    )

    # 요약
    html_files = list(DIST.rglob("index.html"))
    total_bytes = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print()
    print("빌드 완료")
    print(f"  · 측정 주: {snapshot_week_label} (week_start {snapshot_week_start}) · 방법론 v{snapshot_version}")
    print(f"  · 페이지: 홈 1 · 카테고리 {len(snapshot['categories'])} · 브랜드 {len(entities_list)} · 질문 {len(questions_list)} · 소개 1 (index.html {len(html_files)}개)")
    print(f"  · sitemap URL {len(urls)}개 · dist 크기 {total_bytes / 1024 / 1024:.1f} MB")
    print(f"  · SITE_URL: {SITE_URL}")


if __name__ == "__main__":
    main()
