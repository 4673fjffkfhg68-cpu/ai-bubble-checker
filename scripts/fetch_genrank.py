#!/usr/bin/env python3
"""GenRank.com API v2 데이터 수집 스크립트 (장바구니 AI 거품 판독기)

- API 키는 셸 환경변수 GENRANK_API_KEY 에서만 읽습니다. 어떤 파일에도 저장하지 않습니다.
- 응답은 raw_api/ 에 그대로 캐시하고, 화면에서 쓰는 요약본을 data/genrank_snapshot.json 으로 만듭니다.
- 수치는 모두 API 응답 그대로입니다. (URL·주차 표기만 key/slug/week_start 에서 파생)

사용법:
    export GENRANK_API_KEY=...        # 셸 환경변수로만 설정
    python3 scripts/fetch_genrank.py            # 캐시가 있으면 캐시 사용
    python3 scripts/fetch_genrank.py --refresh  # 새 측정 주가 나왔을 때 전체 다시 읽기
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_api"
DATA_DIR = ROOT / "data"
BASE = "https://www.genrank.com/api/v2"
SITE = "https://www.genrank.com"

# 장바구니에 담기 전 가격·이용료를 따져 보는 소비자 구매·생활 밀접 카테고리 12개
CATEGORIES = [
    {"key": "products-baby-toys", "price_unit": "제품 가격", "price_hint": "예: 레고 세트 가격"},
    {"key": "products-baby-boardgames", "price_unit": "제품 가격", "price_hint": "예: 보드게임 가격"},
    {"key": "products-baby-educational-toys", "price_unit": "제품 가격", "price_hint": "예: 교구 세트 가격"},
    {"key": "products-baby-dolls", "price_unit": "제품 가격", "price_hint": "예: 인형·피규어 가격"},
    {"key": "products-home-coffee-machines", "price_unit": "제품 가격", "price_hint": "예: 커피머신 가격"},
    {"key": "products-home-vacuums", "price_unit": "제품 가격", "price_hint": "예: 청소기 가격"},
    {"key": "services-restaurant-brands", "price_unit": "1인 식사 가격", "price_hint": "예: 세트 메뉴 가격"},
    {"key": "places-study-cafes", "price_unit": "1시간 이용권", "price_hint": "예: 1시간권 요금"},
    {"key": "services-financial-creditcards", "price_unit": "연회비", "price_hint": "예: 연회비 (0원 가능)"},
    {"key": "software-ecommerce-pos", "price_unit": "월 이용료", "price_hint": "예: 월 이용료"},
    {"key": "software-ecommerce-platforms", "price_unit": "월 이용료", "price_hint": "예: 월 이용료·수수료"},
    {"key": "software-ecommerce-sitebuilders", "price_unit": "월 요금", "price_hint": "예: 월 요금"},
]

TOP_ENTITIES = 5  # overview 를 읽을 상위 브랜드 수
RANKING_LIMIT = 10  # 카테고리 순위 응답에서 보관할 상위 개수
HISTORY_WEEKS = 4
HISTORY_TOP = 10
RATE_PER_MIN = 27  # 개발 트랙 한도 30/분 아래로 여유를 두고 호출


def week_label(week_start: str) -> str:
    """GenRank.com 이 화면에 쓰는 주차 표기. week_start(일요일)이 아니라 그 주 목요일의 ISO 주차를 씁니다.
    (예: 2026-12-20 → 목요일 2026-12-24 → 2026-52 주, 공모전 페이지의 '2026-52 주'와 같음)"""
    d = dt.date.fromisoformat(week_start) + dt.timedelta(days=4)
    iso = d.isocalendar()
    return f"{iso.year}-{iso.week:02d} 주"


class Api:
    def __init__(self, key: str, refresh: bool):
        self.key = key
        self.refresh = refresh
        self.calls = 0
        self.stamps: list[float] = []
        self.session = requests.Session()

    def _throttle(self) -> None:
        now = time.monotonic()
        self.stamps = [s for s in self.stamps if now - s < 60]
        if len(self.stamps) >= RATE_PER_MIN:
            wait = 60 - (now - self.stamps[0]) + 0.5
            print(f"  · 한도 여유를 위해 {wait:.1f}초 대기")
            time.sleep(max(wait, 0))
            now = time.monotonic()
            self.stamps = [s for s in self.stamps if now - s < 60]
        self.stamps.append(time.monotonic())

    def get(self, path: str, cache_name: str, required: bool = True):
        cache = RAW_DIR / f"{cache_name}.json"
        if cache.exists() and not self.refresh:
            try:
                return json.loads(cache.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass  # 깨진 캐시는 다시 받습니다
        url = f"{BASE}{path}"
        last_err = None
        for attempt in range(4):
            self._throttle()
            try:
                r = self.session.get(
                    url,
                    headers={"Authorization": f"Bearer {self.key}", "Accept": "application/json"},
                    timeout=45,
                )
            except requests.RequestException as e:  # 네트워크 오류
                last_err = f"network: {e}"
                time.sleep(min(2 * (attempt + 1), 10))
                continue
            self.calls += 1
            if r.status_code == 200:
                payload = r.json()
                RAW_DIR.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
                return payload
            if r.status_code == 429:
                try:
                    wait = float(r.json().get("retry_after_seconds", 10))
                except Exception:
                    wait = float(r.headers.get("Retry-After", 10))
                last_err = f"429 rate limited ({wait:.0f}s 대기)"
                print(f"  · {last_err}")
                time.sleep(min(wait + 1, 90))
                continue
            if r.status_code in (500, 502, 503, 504):
                wait = float(r.headers.get("Retry-After", 3))
                last_err = f"{r.status_code}"
                time.sleep(min(wait + 1, 30))
                continue
            if r.status_code == 404 and not required:
                return None
            # 응답 본문에는 키가 절대 들어 있지 않지만, 메시지 길이를 제한해 기록합니다.
            msg = r.text[:300].replace(self.key, "[REDACTED]")
            last_err = f"HTTP {r.status_code}: {msg}"
            break
        if required:
            raise SystemExit(f"GenRank API 실패 ({path}): {last_err}")
        print(f"  ! 건너뜀 ({path}): {last_err}")
        return None


def entity_url(slug: str) -> str:
    return f"{SITE}/ko-kr/e/{quote(slug, safe='')}"


def category_url(key: str) -> str:
    return f"{SITE}/ko-kr/c/{key}"


def question_url(slug: str) -> str:
    return f"{SITE}/ko-kr/q/{slug}"


def trim_overview(ov: dict, cat_key: str) -> dict:
    ent = ov.get("entity", {})
    cats = [c for c in ov.get("categories", []) if c.get("key") == cat_key]
    in_cat = cats[0] if cats else None
    trend = None
    for t in ov.get("trend", []):
        if (t.get("category") or {}).get("key") == cat_key:
            trend = [
                {"week_start": p.get("week_start"), "rank": p.get("rank"), "total": p.get("total")}
                for p in t.get("points", [])
            ]
            break
    site = ent.get("site") or None
    return {
        "id": ent.get("id"),
        "slug": ent.get("slug"),
        "name": ent.get("name"),
        "type": ent.get("type"),
        "description": ent.get("description"),
        "website": ent.get("website"),
        "url": entity_url(ent.get("slug", "")),
        "score_summary": ent.get("score_summary"),
        "category_rank": None
        if not in_cat
        else {
            "rank": in_cat.get("rank"),
            "total": in_cat.get("total"),
            "score": in_cat.get("score"),
            "mentions_4w": in_cat.get("mentions_4w"),
            "questions": in_cat.get("questions"),
        },
        "questions": [
            {
                "slug": q.get("slug"),
                "text": q.get("text"),
                "status": q.get("status"),
                "inclusion_rate_4w": q.get("inclusion_rate_4w"),
                "mean_rank": q.get("mean_rank"),
                "models": [
                    {
                        "model_id": m.get("model_id"),
                        "trials": m.get("trials"),
                        "mentions": m.get("mentions"),
                        "mean_rank": m.get("mean_rank"),
                    }
                    for m in q.get("models", [])
                ],
            }
            for q in ov.get("questions", [])
        ],
        "co_mentions": [
            {"name": c.get("name"), "slug": c.get("slug"), "answers": c.get("answers")}
            for c in ov.get("co_mentions", [])[:6]
        ],
        "sources": [
            {"domain": s.get("domain"), "type": s.get("type"), "answers": s.get("answers")}
            for s in ov.get("sources", [])[:5]
        ],
        "trend": trend,
        "site_cited_answers": (site or {}).get("cited_answers") if site else None,
        "partial": ov.get("partial", []),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="GenRank.com API v2 스냅샷 수집")
    ap.add_argument("--refresh", action="store_true", help="캐시를 무시하고 API에서 다시 읽기")
    ap.add_argument("--top-entities", type=int, default=TOP_ENTITIES)
    args = ap.parse_args()

    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "GENRANK_API_KEY 환경변수가 비어 있습니다. 셸에서만 설정하세요 (파일에 적지 마세요).\n"
            "  export GENRANK_API_KEY=...   # 셸 세션에만"
        )
    if len(key) < 16:
        print("경고: GENRANK_API_KEY 값이 너무 짧아 GenRank.com API 키 형식이 아닌 것 같습니다. 계속 진행합니다.")

    api = Api(key, refresh=args.refresh)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("1) 카테고리 목록 읽기 (/categories?language=ko)")
    cats_payload = api.get("/categories?language=ko", "categories_ko")
    all_cats = {c["key"]: c for c in cats_payload.get("categories", [])}
    print(f"   전체 {cats_payload.get('total')}개 카테고리 중 {len(CATEGORIES)}개 선택")

    print("2) 최신 측정 주 상태 (/runs?language=ko)")
    runs_payload = api.get("/runs?language=ko&weeks=4", "runs_ko")
    runs = runs_payload.get("runs", [])
    latest_completed = next((r for r in runs if r.get("status") == "completed"), None)
    if not latest_completed:
        raise SystemExit("완료된 측정 주(runs)가 없습니다.")
    latest_week = latest_completed["week_start"]
    print(f"   최신 완료 측정 주: {latest_week} ({week_label(latest_week)})")

    models_payload = api.get("/models?language=ko", "models_ko", required=False)
    ai_surfaces = [
        {
            "model_id": m.get("model_id"),
            "name": m.get("name"),
            "provider": m.get("provider"),
            "weight": m.get("weight"),
            "collection": m.get("collection"),
        }
        for m in (models_payload or {}).get("models", [])
    ]

    snapshot_categories = []
    snapshot_week = None
    snapshot_prev = None
    saw_entities: set[str] = set()

    for i, meta in enumerate(CATEGORIES, 1):
        key_cat = meta["key"]
        if key_cat not in all_cats:
            raise SystemExit(f"API 카테고리 목록에 없는 key: {key_cat}")
        cat_info = all_cats[key_cat]
        print(f"3-{i:02d}) {cat_info['name_ko']} ({key_cat})")

        rankings = api.get(
            f"/categories/{key_cat}/rankings?language=ko&limit={RANKING_LIMIT}", f"rankings__{key_cat}"
        )
        week_start = rankings.get("week_start")
        if snapshot_week is None:
            snapshot_week = week_start
            snapshot_prev = rankings.get("previous_week")
        elif week_start != snapshot_week:
            print(f"   ! 주차 불일치: {key_cat} 는 {week_start} (기준 {snapshot_week})")

        history = api.get(
            f"/categories/{key_cat}/history?language=ko&weeks={HISTORY_WEEKS}&top={HISTORY_TOP}",
            f"history__{key_cat}",
            required=False,
        )
        questions = api.get(
            f"/categories/{key_cat}/questions?language=ko&limit=50", f"questions__{key_cat}", required=False
        )

        top_rows = []
        for row in rankings.get("rankings", [])[:RANKING_LIMIT]:
            prev = row.get("previous_rank")
            top_rows.append(
                {
                    "id": row["id"],
                    "slug": row["slug"],
                    "name": row["name"],
                    "rank": row["rank"],
                    "score": row["score"],
                    "previous_rank": prev,
                    "delta": (prev - row["rank"]) if prev is not None else None,
                    "url": entity_url(row["slug"]),
                }
            )

        hist_series = []
        if history:
            for e in history.get("entities", []):
                points = [p for p in history.get("points", []) if p.get("entity_id") == e.get("id")]
                by_week = {p["week_start"]: p for p in points}
                hist_series.append(
                    {
                        "id": e.get("id"),
                        "slug": e.get("slug"),
                        "name": e.get("name"),
                        "current_rank": e.get("current_rank"),
                        "points": [
                            {
                                "week_start": w,
                                "rank": by_week.get(w, {}).get("rank"),
                                "score": by_week.get(w, {}).get("score"),
                            }
                            for w in [wk.get("week_start") for wk in history.get("weeks", [])]
                        ],
                    }
                )

        q_rows = []
        if questions:
            for q in questions.get("questions", []):
                if q.get("status") != "active":
                    continue
                q_rows.append(
                    {
                        "slug": q.get("slug"),
                        "text": q.get("text"),
                        "intent": q.get("intent"),
                        "topic": q.get("topic"),
                        "first_measured_week": q.get("first_measured_week"),
                        "weeks_measured": q.get("weeks_measured"),
                        "url": question_url(q.get("slug", "")),
                    }
                )

        entity_overviews = []
        for row in top_rows[: args.top_entities]:
            ov = api.get(
                f"/entities/{row['id']}/overview?language=ko", f"overview__{row['id']}", required=False
            )
            if not ov:
                continue
            saw_entities.add(row["id"])
            entity_overviews.append(trim_overview(ov, key_cat))

        snapshot_categories.append(
            {
                "key": key_cat,
                "name": cat_info.get("name_ko"),
                "name_en": cat_info.get("name_en"),
                "url": category_url(key_cat),
                "price_unit": meta["price_unit"],
                "price_hint": meta["price_hint"],
                "week_start": week_start,
                "previous_week": rankings.get("previous_week"),
                "total_ranked": rankings.get("total"),
                "active_questions": cat_info.get("questions"),
                "rankings": top_rows,
                "history": {
                    "weeks": [wk.get("week_start") for wk in (history or {}).get("weeks", [])],
                    "series": hist_series,
                },
                "questions": q_rows,
                "entities": entity_overviews,
            }
        )

    snapshot = {
        "source": "GenRank.com",
        "source_url": SITE,
        "language": "ko",
        "scope": "national",
        "methodology_version": latest_completed.get("methodology_version") or cats_payload.get("meta", {}).get("methodology_version"),
        "week_start": snapshot_week,
        "week_label": week_label(snapshot_week) if snapshot_week else None,
        "previous_week": snapshot_prev,
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "api_generated_at": rankings.get("meta", {}).get("generated_at") if snapshot_categories else None,
        "total_categories_in_index": cats_payload.get("total"),
        "ai_surfaces": ai_surfaces,
        "runs": [
            {"week_start": r.get("week_start"), "status": r.get("status"), "completed_at": r.get("completed_at")}
            for r in runs[:4]
        ],
        "categories": snapshot_categories,
    }
    out = DATA_DIR / "genrank_snapshot.json"
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")

    print()
    print("완료:")
    print(f"  · 측정 주: {snapshot_week} ({snapshot['week_label']}), 이전 주: {snapshot_prev}")
    print(f"  · 카테고리 {len(snapshot_categories)}개, 브랜드 overview {len(saw_entities)}개")
    print(f"  · 이번 실행 API 호출 {api.calls}회 (캐시 사용 시 0회)")
    print(f"  · 저장: {out.relative_to(ROOT)} ({out.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
