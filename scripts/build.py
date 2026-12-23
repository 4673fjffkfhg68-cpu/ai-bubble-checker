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
SITE_NAME = "장바구니 AI 거품 판독기"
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


def html_head(*, title, desc, canonical, og_title, og_desc, og_image, depth, page_kind, extra_meta="") -> str:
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
<meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(og_title)}">
<meta name="twitter:description" content="{esc(og_desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<meta name="robots" content="index,follow,max-image-preview:large">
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
        (href_home(depth) + "#index", "카테고리 차례", "index"),
        (href_home(depth) + "#checks", "3가지 체크", "checks"),
        (href_home(depth) + "#price", "가격 대조", "price"),
        (href_home(depth) + "#method", "계산 방법", "method"),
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
<header class="masthead">
  <div class="wrap masthead-inner">
    <a class="brand" href="{href_home(depth)}">
      <span class="brand-mark" aria-hidden="true">AI?</span>
      <span class="brand-text">{esc(SITE_NAME)}</span>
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
</header>"""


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
    for c in d["checks"]:
        cls = "check check--ok" if c["ok"] else "check check--warn"
        chip_cls = "chip chip--ok" if c["ok"] else "chip chip--warn"
        chip_txt = "통과" if c["ok"] else "확인"
        items.append(
            f"""      <li class="{cls}">
        <span class="check-no num" aria-hidden="true">{c['no']}</span>
        <div class="check-body">
          <h3 class="check-title">{c['title']}</h3>
          <p class="check-data num">{c['data']}</p>
          <p class="check-detail">{c['detail']}</p>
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
        if col_stat:
            vq_cell = (
                f'<span class="vqstat num">{pct(col_stat.get("inclusion_rate_4w"))}% · {fmt_mean(col_stat.get("mean_rank"))}위'
                f'<small>포함률 · 평균 순위</small></span>'
            )
        else:
            vq_cell = '<span class="vqstat"><span class="none">기록 없음<small>상위 10개 질문 밖</small></span></span>'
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
      <p class="sec-meta">측정 주 {esc(week)} · week_start {esc(week_start)} · 이전 주 {esc(snapshot.get('previous_week'))}<br>점수·순위·전주 순위: GenRank.com API v2</p>
    </div>
    <div class="table-wrap">
      <table class="rank-table">
        <caption>{esc(cat['name'])} — GenRank.com AI 추천 1~5위 ({esc(week)}, week_start {esc(week_start)}). {esc(vq_note)}. 각 브랜드 이름과 ‘GenRank.com ↗’은 원본 페이지로 연결됩니다.</caption>
        <thead>
          <tr><th>순위</th><th>브랜드 · 최근 4주 흐름</th><th>점수</th><th>지난주</th><th>{esc(vq_head)}</th></tr>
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
        <p>GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신됩니다. 이 사이트는 API 응답을 스냅샷으로 저장해 쓰며, 새 측정 주가 나오면 <code>scripts/fetch_genrank.py --refresh</code> 후 <code>scripts/build.py</code>로 다시 빌드합니다.</p>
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
      <p class="f-brand">{esc(SITE_NAME)}</p>
      <p class="f-line">AI가 1위로 미는 게 정말 가장 합리적인 선택일까. GenRank.com의 AI 추천 순위와 내 장바구니 가격을 맞대어, 오늘 사기 전에 확인할 세 가지를 짚어 줍니다.</p>
    </div>
    <nav class="f-nav" aria-label="바닥글 메뉴">
      <a href="{href_about(depth)}">이용 안내 · 데이터 출처 · AI 도구 사용 범위</a>
      <a href="{GENRANK_KO}" rel="noopener">GenRank.com ↗</a>
      <a href="https://www.genrank.com/ko-kr/contest" rel="noopener">GenRank 개발·영상 공모전 2027 ↗</a>
    </nav>
    <p class="f-fine">출처: GenRank.com · 측정 주 {esc(week)} (week_start {esc(snapshot.get('week_start'))}) · 이 사이트의 순위·점수·질문 통계는 GenRank.com API v2 응답으로 만들었습니다. 가격은 방문자가 입력한 값이며 저장되지 않고 브라우저에만 남습니다. GenRank.com과 이 사이트는 별개이며, GenRank.com이 이 서비스를 보증하지 않습니다.</p>
  </div>
</footer>"""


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


def home_page(snapshot: dict, derived: dict, questions_by_slug: dict) -> str:
    cats = snapshot["categories"]
    default_cat = cats[0]
    default_d = derived[default_cat["key"]]
    surfaces = snapshot.get("ai_surfaces") or []
    surface_names = " · ".join(s.get("name", "") for s in surfaces)
    desc = (
        f"장바구니에 넣기 전 30초. GenRank.com AI 추천 순위 1~5위의 점수·전주 변동과 ‘가성비’ 질문 성적, "
        f"내가 본 가격을 맞대어 AI 1위가 정말 살 만한지 판독합니다. 측정 주 {snapshot.get('week_label')}, 출처: GenRank.com."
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
    ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": SITE_URL + "/",
        "inLanguage": "ko-KR",
        "description": desc,
        "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI 추천 순위", "url": GENRANK_KO},
    }
    ld_json = json.dumps(ld, ensure_ascii=False)
    return f"""{html_head(
        title=f"{SITE_NAME} — AI 1위, 정말 살 만할까? (GenRank.com {snapshot.get('week_label')})",
        desc=desc,
        canonical=SITE_URL + "/",
        og_title="AI가 1위로 미는 그거, 정말 제일 살 만할까?",
        og_desc=f"GenRank.com AI 추천 1~5위의 점수와 ‘가성비’ 질문 성적, 내 장바구니 가격을 맞대어 판독합니다. 측정 주 {snapshot.get('week_label')} · 출처: GenRank.com",
        og_image=SITE_URL + "/assets/og-image.png",
        depth=0,
        page_kind="home",
        extra_meta=f'<script type="application/ld+json">{ld_json}</script>',
    )}
<body>
{masthead(snapshot, 0, "index")}
<main id="main">
  <section class="hero wrap">
    <div class="hero-grid">
      <div>
        <p class="kicker">장바구니에 넣기 전 30초 · GenRank.com <span class="nowrap">{esc(snapshot.get('week_label'))}</span></p>
        <h1 style="margin-top:16px;">AI가 1위로 미는 그거,<br><span class="hl">정말 제일 살 만할까?</span></h1>
        <p class="hero-lead">GenRank.com은 {esc(surface_names or 'AI 6곳')} 같은 AI 서비스 {len(surfaces) or 6}곳에 매주 같은 질문을 하고, 답변에 나온 브랜드를 세어 순위를 냅니다. 이 판독기는 <strong>AI 1위가 정말 1위인지</strong> — 점수 근거의 넓이, ‘가성비’ 질문 성적, 전주 변동 — 를 확인하고, <strong>내 장바구니 가격</strong>과 맞대어 3~5위가 더 유리해지는 순간을 계산합니다.</p>
        <div class="hero-cta">
          <a class="btn btn--solid" href="#index">카테고리 고르기 ↓</a>
          <a class="btn" href="{href_category(default_cat['key'], 0)}">{esc(default_cat['name'])} 판독표 보기 →</a>
        </div>
      </div>
      {ticket_home(snapshot)}
    </div>
  </section>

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


def category_page(cat: dict, d: dict, snapshot: dict, questions_by_slug: dict) -> str:
    top = d["top"]
    name = cat["name"]
    title = f"{name} AI 추천 1위 {top[0]['name']}, 정말 살 만할까? — {SITE_NAME}"
    desc = (
        f"{name} GenRank.com AI 추천 1위 {top[0]['name']}의 판독 결과: 2위와의 점수 차 {pct_pts(d['gap_pct'])}%, "
        f"{d['stamp']['label']}(체크 3개 중 {d['warns']}개 걸림). ‘가성비’ 질문 성적과 장바구니 가격 대조, 3~5위 대안까지. "
        f"측정 주 {snapshot.get('week_label')} · 출처: GenRank.com."
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": name, "item": canon_category(cat["key"])},
        ],
    }
    ld_json = json.dumps(ld, ensure_ascii=False)
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_category(cat["key"]),
        og_title=f"{name} AI 추천 1위 {top[0]['name']} — 정말 살 만할까?",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/c/{cat['key']}.png",
        depth=2,
        page_kind="category",
        extra_meta=f'<script type="application/ld+json">{ld_json}</script>',
    )}
<body>
{masthead(snapshot, 2, "index")}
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
        <p class="kicker">판독표 · {esc(name)} · GenRank.com {esc(snapshot.get('week_label'))}</p>
        <h1 style="margin-top:16px;">{esc(name)} AI 추천 1위 <span class="hl">{esc(top[0]['name'])}</span>,<br>장바구니에 넣어도 될까?</h1>
        <p class="hero-lead">{esc(d['summary'])}</p>
        <div class="hero-cta">
          <a class="btn btn--solid" href="#checks">3가지 체크 보기 ↓</a>
          <a class="btn" href="#price">가격 대조로 가기 ↓</a>
          <a class="btn" href="{esc(cat['url'])}" rel="noopener">GenRank.com 원본 순위 ↗</a>
        </div>
      </div>
      {ticket_verdict(cat, d, snapshot)}
    </div>
  </section>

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
        q_rows.append(
            f'<tr><td>{qtext}</td><td class="num">{pct(q.get("inclusion_rate_4w"))}%</td>'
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
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": cat["name"], "item": canon_category(cat["key"])},
            {"@type": "ListItem", "position": 3, "name": name, "item": canon_entity(slug)},
        ],
    }
    ld_json = json.dumps(ld, ensure_ascii=False)
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_entity(slug),
        og_title=f"{name} — {cat['name']} AI 추천 {row['rank']}위",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/e/{ent['og_file']}",
        depth=2,
        page_kind="entity",
        extra_meta=f'<script type="application/ld+json">{ld_json}</script>',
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
            f'<a class="ext" href="{esc(r["url"])}" rel="noopener">GenRank.com ↗</a></td>{cells}</tr>'
        )
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": main_cat["name"], "item": canon_category(main_cat["key"])},
            {"@type": "ListItem", "position": 3, "name": text, "item": canon_question(slug)},
        ],
    }
    ld_json = json.dumps(ld, ensure_ascii=False)
    return f"""{html_head(
        title=title,
        desc=desc,
        canonical=canon_question(slug),
        og_title=f"‘{text}’",
        og_desc=desc,
        og_image=f"{SITE_URL}/assets/og/q/{q['og_file']}",
        depth=2,
        page_kind="question",
        extra_meta=f'<script type="application/ld+json">{ld_json}</script>',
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
      <thead><tr><th>브랜드 ({esc(main_cat['name'])} AI 순위)</th><th class="num">답변 포함률(4주)</th><th class="num">평균 순위</th><th class="num">언급 AI</th></tr></thead>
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
        f"장바구니 AI 거품 판독기의 이용 안내. GenRank.com AI 추천 순위 위에 ‘가성비’ 질문 성적과 장바구니 가격을 얹어 "
        f"1위의 빈틈을 짚는 방법, 데이터 출처와 갱신, API 키 비노출 구조, AI 도구 사용 범위를 밝힙니다."
    )
    return f"""{html_head(
        title=f"이용 안내 · 데이터 출처 · AI 도구 사용 범위 | {SITE_NAME}",
        desc=desc,
        canonical=SITE_URL + "/about/",
        og_title=f"이용 안내 — {SITE_NAME}",
        og_desc=desc,
        og_image=SITE_URL + "/assets/og-image.png",
        depth=1,
        page_kind="about",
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
    <p>장바구니 AI 거품 판독기는 무엇을 살지 고민하는 순간에 여는 정적 웹페이지입니다. GenRank.com이 매주 AI 서비스 {len(surfaces) or 6}곳에 같은 질문을 하고 답변에 나온 브랜드를 세어 만든 순위(측정 주 {esc(week)}, 방법론 v{esc(snapshot.get('methodology_version'))})를 바탕으로, “AI가 1위로 미는 브랜드가 정말 가장 합리적인 선택인지”를 세 가지 체크와 가격 대조로 따져 봅니다.</p>
    <p>순위를 다시 그리는 대시보드가 아니라, 장바구니에 담기 직전에 <strong>1위의 근거가 어디서 왔는지</strong>, <strong>‘가성비’ 질문에서는 몇 위였는지</strong>, <strong>1위 자리가 얼마나 안정적인지</strong>, 그리고 <strong>내가 본 가격 기준으로 3~5위가 언제 더 유리해지는지</strong>를 보여 줍니다.</p>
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
    <p style="margin-top:16px;">한국어 지수는 매주 일요일 00:00(KST)에 시작하는 측정 주 단위로 갱신됩니다. 새 측정 주가 나오면 <code>scripts/fetch_genrank.py --refresh</code>로 API를 다시 읽고 <code>scripts/build.py</code>로 사이트를 다시 빌드합니다. 화면의 모든 숫자는 API 응답에서 계산되며, 코드에 적어 둔 순위 데이터는 없습니다.</p>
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
    tw = d.textlength("AI?", font=f_mark)
    d.text((64 + (48 - tw) / 2, 52), "AI?", font=f_mark, fill=PAPER)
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
        kicker="장바구니에 넣기 전 30초 판독",
        title="AI가 1위로 미는 그거,\n정말 제일 살 만할까?",
        subtitle="GenRank.com AI 추천 1~5위의 점수·‘가성비’ 질문 성적·전주 변동을 내 장바구니 가격과 맞대어 판독합니다.",
        stamp="거품 판독",
        stamp_ok=False,
        week=week,
        week_start=ws,
    )
    for cat in snapshot["categories"]:
        d = derived[cat["key"]]
        _make_og(
            og_dir / "c" / f"{cat['key']}.png",
            kicker=f"{cat['name']} · GENRANK.COM {week}",
            title=f"AI 1위 {d['top'][0]['name']},\n정말 살 만할까?",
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
    (DIST / "index.html").write_text(home_page(snapshot, derived, questions_by_slug), encoding="utf-8")
    urls.append(("/", snapshot_fetched_at[:10], "1.0"))

    # 카테고리
    for cat in snapshot["categories"]:
        d = derived[cat["key"]]
        out = DIST / "c" / cat["key"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(category_page(cat, d, snapshot, questions_by_slug), encoding="utf-8")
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
