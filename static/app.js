/* 가격 역전 계산기 — 30초 가격 역전 계산기 · 내 판독 기록 · 찜한 카테고리 · 다음 측정 주(.ics)
   · 스냅샷 상태 확인(3초 timeout · 다시 시도) · 카테고리 페이지 가격 대조 계산
   정적 페이지 위에서만 동작하며, 입력한 가격은 브라우저 localStorage에만 저장됩니다. */
(function () {
  "use strict";

  var nf = new Intl.NumberFormat("ko-KR");

  function $(sel, root) {
    return (root || document).querySelector(sel);
  }
  function $$(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }
  function readJSON(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return null;
    }
  }
  function clearKids(el) {
    if (!el) return;
    while (el.firstChild) el.removeChild(el.firstChild);
  }
  function toNum(v) {
    if (v === null || v === undefined) return null;
    var s = String(v).replace(/[^0-9]/g, "");
    if (!s) return null;
    var n = parseInt(s, 10);
    if (!isFinite(n)) return null;
    if (n > 999999999) n = 999999999;
    return n;
  }
  function formatWon(n) {
    return nf.format(n);
  }
  function wpsText(score, price) {
    if (price === 0) return "0원";
    if (!score) return "—";
    var w = price / score;
    if (w < 10) return (Math.round(w * 10) / 10).toFixed(1) + "원";
    return nf.format(Math.round(w)) + "원";
  }
  function storageGet(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      if (!raw) return fallback;
      var v = JSON.parse(raw);
      return v === null || v === undefined ? fallback : v;
    } catch (e) {
      return fallback;
    }
  }
  function storageSet(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (e) {
      return false;
    }
  }
  function storageDel(key) {
    try {
      window.localStorage.removeItem(key);
    } catch (e) {
      /* 저장소가 막혀 있어도 화면은 계속 동작 */
    }
  }
  function fmtTime(ts) {
    try {
      return new Intl.DateTimeFormat("ko-KR", {
        month: "numeric",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(ts));
    } catch (e) {
      return "";
    }
  }
  function fallbackCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (e) {
      return false;
    }
  }
  function copyText(text, cb) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        function () {
          cb(true);
        },
        function () {
          cb(fallbackCopy(text));
        }
      );
    } else {
      cb(fallbackCopy(text));
    }
  }
  function setNote(el, text, ms) {
    if (!el) return;
    el.textContent = text;
    if (ms) {
      window.setTimeout(function () {
        if (el.textContent === text) el.textContent = "";
      }, ms);
    }
  }

  var META = readJSON("page-meta") || {};

  /* ───────────────────────── 1. 스냅샷 상태 확인 (로딩 · 3초 지연 · 실패 · 빈 결과 + 다시 시도) ───────────────────────── */

  var dataCheckEl = document.getElementById("data-check");
  var bannerEl = document.getElementById("data-banner");

  function setDataCheck(text, tone) {
    if (!dataCheckEl) return;
    dataCheckEl.textContent = text;
    dataCheckEl.className = "data-check" + (tone ? " data-check--" + tone : "");
  }

  var BANNER_TAG = {
    loading: "확인 중",
    slow: "응답 늦음",
    fail: "요청 실패",
    empty: "빈 결과",
    info: "알림",
  };

  function showBanner(kind, msg, withRetry) {
    if (!bannerEl) return;
    clearKids(bannerEl);
    bannerEl.hidden = false;
    bannerEl.className = "data-banner data-banner--" + kind;
    var inner = document.createElement("div");
    inner.className = "wrap data-banner-inner";
    var tag = document.createElement("span");
    tag.className = "data-banner-tag";
    tag.textContent = BANNER_TAG[kind] || "알림";
    var span = document.createElement("span");
    span.className = "data-banner-msg";
    span.textContent = msg;
    inner.appendChild(tag);
    inner.appendChild(span);
    if (withRetry) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn--small data-banner-retry";
      btn.textContent = "다시 시도";
      btn.addEventListener("click", function () {
        checkSnapshot(true);
      });
      inner.appendChild(btn);
    }
    bannerEl.appendChild(inner);
  }
  function hideBanner() {
    if (!bannerEl) return;
    bannerEl.hidden = true;
    clearKids(bannerEl);
  }

  var checking = false;
  function checkSnapshot(manual) {
    var url = META.snapshotUrl;
    if (!url || checking) return;
    checking = true;
    setDataCheck("스냅샷 확인 중…", "wait");
    if (manual) showBanner("loading", "스냅샷을 다시 확인하고 있습니다…", false);

    var ctrl = null;
    var timer = null;
    var timedOut = false;
    var done = false;
    function finish() {
      done = true;
      checking = false;
      if (timer) window.clearTimeout(timer);
    }
    try {
      ctrl = new AbortController();
    } catch (e) {
      ctrl = null;
    }
    if (ctrl) {
      timer = window.setTimeout(function () {
        timedOut = true;
        if (!done) {
          try {
            ctrl.abort();
          } catch (e) {
            /* noop */
          }
        }
      }, 3000);
    }
    fetch(url, { cache: "no-store", signal: ctrl ? ctrl.signal : undefined })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (json) {
        if (done) return;
        finish();
        var cats = json && json.categories ? json.categories : [];
        if (!cats.length) {
          setDataCheck("스냅샷 빈 결과", "warn");
          showBanner("empty", "빈 결과 — 스냅샷에 표시할 카테고리가 없습니다. 잠시 후 다시 시도해 주세요.", true);
          return;
        }
        setDataCheck("스냅샷 연결됨 · " + (json.week_label || "") + " · " + cats.length + "개 카테고리", "ok");
        hideBanner();
      })
      .catch(function (err) {
        if (done) return;
        finish();
        if (timedOut || (err && err.name === "AbortError")) {
          setDataCheck("스냅샷 응답 3초 초과", "warn");
          showBanner(
            "slow",
            "응답이 늦습니다 — GenRank 스냅샷 확인이 3초 안에 끝나지 않았습니다. 화면의 순위표는 저장된 스냅샷으로 그대로 보이고, 가격 계산도 계속 쓸 수 있습니다.",
            true
          );
        } else {
          setDataCheck("스냅샷 확인 실패", "warn");
          showBanner(
            "fail",
            "데이터를 불러오지 못했습니다 — 네트워크 오류로 스냅샷을 확인하지 못했습니다. 화면은 저장된 스냅샷으로 계속 동작합니다.",
            true
          );
        }
      });
  }
  if (META.snapshotUrl) checkSnapshot(false);

  /* ───────────────────────── 2. 찜한 카테고리 (localStorage) ───────────────────────── */

  var BM_KEY = "bubble-checker:bookmarks:v1";

  function getBookmarks() {
    var a = storageGet(BM_KEY, []);
    return Array.isArray(a) ? a : [];
  }
  function isBookmarked(key) {
    return getBookmarks().indexOf(key) >= 0;
  }
  function toggleBookmark(key) {
    var a = getBookmarks();
    var i = a.indexOf(key);
    if (i >= 0) a.splice(i, 1);
    else a.push(key);
    storageSet(BM_KEY, a);
    syncBookmarkButtons();
    renderBookmarks();
    return i < 0;
  }
  function syncBookmarkButtons() {
    $$("[data-bookmark]").forEach(function (btn) {
      var key = btn.getAttribute("data-bookmark");
      var on = isBookmarked(key);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.textContent = on ? "★ 찜한 카테고리" : "☆ 이 카테고리 찜하기";
      btn.className = "btn btn--small bookmark-btn" + (on ? " is-on" : "");
    });
    $$("[data-bm-pick]").forEach(function (btn) {
      var key = btn.getAttribute("data-bm-pick");
      var name = btn.getAttribute("data-bm-name") || key;
      var on = isBookmarked(key);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.textContent = (on ? "★ " : "☆ ") + name;
      btn.className = "bm-pick" + (on ? " is-on" : "");
    });
  }
  $$("[data-bookmark]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      toggleBookmark(btn.getAttribute("data-bookmark"));
    });
  });

  /* ───────────────────────── 공통: 내 판독 기록 저장소 ───────────────────────── */

  var REC_KEY = "bubble-checker:records:v1";

  function getRecords() {
    var a = storageGet(REC_KEY, []);
    return Array.isArray(a) ? a : [];
  }
  function saveRecord(rec) {
    var list = getRecords();
    list.unshift(rec);
    if (list.length > 12) list = list.slice(0, 12);
    var ok = storageSet(REC_KEY, list);
    renderRecords();
    return ok;
  }
  function deleteRecord(id) {
    storageSet(
      REC_KEY,
      getRecords().filter(function (r) {
        return r.id !== id;
      })
    );
    renderRecords();
  }
  function updateRecCount() {
    var n = getRecords().length;
    $$(".fc-act-count").forEach(function (el) {
      el.textContent = "내 판독 기록 " + n + "건";
    });
  }
  function recordTimeText(rec) {
    var list = [];
    if (rec.unit) list.push(rec.unit);
    return "1위 " + formatWon(rec.prices["1"]) + "원";
  }

  /* ───────────────────────── 3. 30초 가격 역전 계산기 (홈 첫 화면) ───────────────────────── */

  var QUICK = readJSON("quick-data");
  var QKEY = "bubble-checker:quick:v1";
  var qCatIdx = 0;
  var qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
  var qReady = false;
  var budAmount = null; /* 내 예산 모드 — 예산 1칸 */
  var fcTab = "price"; /* "price" | "budget" */

  function qcat() {
    return QUICK && QUICK.categories ? QUICK.categories[qCatIdx] : null;
  }

  function qSaveState() {
    var c = qcat();
    storageSet(QKEY, { cat: c ? c.key : null, prices: qPrices, budget: budAmount, tab: fcTab });
  }

  function qFormatInput(inp) {
    var raw = inp.value.replace(/[^0-9]/g, "");
    if (raw.length > 9) raw = raw.slice(0, 9);
    inp.value = raw ? nf.format(parseInt(raw, 10)) : "";
  }

  function renderQuickRows() {
    var rowsEl = document.getElementById("qc-rows");
    var cat = qcat();
    if (!rowsEl || !cat) return;
    clearKids(rowsEl);
    if (!cat.rankings || !cat.rankings.length) {
      var p = document.createElement("p");
      p.className = "qc-empty";
      p.textContent = "빈 결과 — 이 카테고리에는 순위 데이터가 없습니다. 다른 카테고리를 골라 주세요.";
      rowsEl.appendChild(p);
      return;
    }
    cat.rankings.forEach(function (r) {
      var wrap = document.createElement("div");
      wrap.className = "qc-row";

      var label = document.createElement("label");
      label.className = "price-label";
      label.setAttribute("for", "qc-p" + r.rank);
      var rank = document.createElement("span");
      rank.className = "pr-rank" + (r.rank === 1 ? " pr-rank--1" : "");
      rank.textContent = r.rank + "위";
      var name = document.createElement("span");
      name.className = "pr-name";
      name.textContent = r.name;
      var unit = document.createElement("span");
      unit.className = "pr-unit";
      unit.textContent = r.rank === 1 ? "1위 · " + (cat.unit || "가격") : "후보 · " + (cat.unit || "가격");
      label.appendChild(rank);
      label.appendChild(name);
      label.appendChild(unit);

      var field = document.createElement("div");
      field.className = "field";
      var inp = document.createElement("input");
      inp.id = "qc-p" + r.rank;
      inp.setAttribute("data-qprice", String(r.rank));
      inp.type = "text";
      inp.inputMode = "numeric";
      inp.autocomplete = "off";
      inp.maxLength = 11;
      inp.placeholder = r.rank === 1 ? "1위 가격" : "비교할 가격";
      inp.setAttribute("aria-label", r.rank + "위 " + r.name + " " + (cat.unit || "가격"));
      var v = qPrices[String(r.rank)];
      if (v !== null && v !== undefined) inp.value = formatWon(v);
      inp.addEventListener("input", function () {
        qFormatInput(inp);
        qPrices[String(r.rank)] = toNum(inp.value);
        qSaveState();
        mirrorPrice(String(r.rank), inp);
        renderQuick();
      });
      inp.addEventListener("blur", function () {
        var n = toNum(inp.value);
        inp.value = n === null ? "" : formatWon(n);
      });
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          inp.blur();
        }
      });
      var won = document.createElement("span");
      won.className = "won";
      won.textContent = "원";
      field.appendChild(inp);
      field.appendChild(won);

      wrap.appendChild(label);
      wrap.appendChild(field);
      rowsEl.appendChild(wrap);
    });
  }

  function verdictTextOf(el) {
    if (!el) return "";
    var parts = [];
    Array.prototype.forEach.call(el.childNodes, function (n) {
      var t = (n.textContent || "").replace(/\s+/g, " ").trim();
      if (t) parts.push(t);
    });
    return parts.join(" — ");
  }

  function setVerdict(el, tone, tagText, mainText, subText) {
    if (!el) return;
    el.className = "pr-verdict pr-verdict--" + tone;
    clearKids(el);
    if (tagText) {
      var tag = document.createElement("span");
      tag.className = "tagline";
      tag.textContent = tagText;
      el.appendChild(tag);
    }
    el.appendChild(document.createTextNode(mainText || ""));
    if (subText) {
      var sm = document.createElement("small");
      sm.textContent = subText;
      el.appendChild(sm);
    }
  }

  function quickSummary(cat, prices) {
    var rows = cat.rankings;
    var r1 = rows[0];
    var p1 = prices["1"];
    var lines = [];
    lines.push("[가격 역전 계산기] " + cat.name + " — GenRank.com " + (QUICK.weekLabel || "") + " 측정");
    lines.push("1위 " + r1.name + " (GenRank.com 점수 " + r1.score.toFixed(2) + ")");
    var entered = rows.filter(function (r) {
      return prices[String(r.rank)] !== null && prices[String(r.rank)] !== undefined;
    });
    entered.forEach(function (r) {
      lines.push(
        r.rank + "위 " + r.name + " " + formatWon(prices[String(r.rank)]) + "원 → 점수 1점당 " + wpsText(r.score, prices[String(r.rank)]) + (r.rank === 1 ? "" : " · 손익분기 " + formatWon(Math.floor((p1 * r.score) / r1.score)) + "원 이하")
      );
    });
    var v = document.getElementById("qc-verdict");
    if (v) lines.push("판정: " + verdictTextOf(v));
    lines.push("출처: GenRank.com · 가격은 입력값");
    return lines.join("\n");
  }

  function renderQuickCore() {
    if (!QUICK || !qReady) return;
    var cat = qcat();
    if (!cat) return;
    var rows = cat.rankings || [];
    var verdictEl = document.getElementById("qc-verdict");
    var beEl = document.getElementById("qc-be");
    var beWrap = document.getElementById("qc-be-wrap");
    var rankEl = document.getElementById("qc-rank");
    var rankWrap = document.getElementById("qc-rank-wrap");
    var nextEl = document.getElementById("qc-next");
    var metaEl = document.getElementById("qc-meta");
    var moreEl = document.getElementById("qc-more");
    var hintEl = document.getElementById("qc-hint");

    if (metaEl) metaEl.textContent = cat.no + " " + cat.name + " · 판정 " + cat.verdict + " · 1위 " + (rows[0] ? rows[0].name : "—");
    if (moreEl) moreEl.setAttribute("href", cat.href);
    if (hintEl) hintEl.textContent = "1위 가격만 넣어도 2~5위의 '이 가격 이하' 선이 계산됩니다. 후보 가격까지 넣으면 가성비 역전을 알려 드립니다.";

    if (!rows.length) {
      setVerdict(verdictEl, "neutral", "빈 결과", "이 카테고리에는 순위 데이터가 없습니다", "다른 카테고리를 골라 주세요.");
      if (beWrap) beWrap.hidden = true;
      if (rankWrap) rankWrap.hidden = true;
      if (nextEl) nextEl.hidden = true;
      return;
    }

    var r1 = rows[0];
    var p1 = qPrices["1"];
    var hasChallenger = false;
    [2, 3, 4, 5].forEach(function (k) {
      if (qPrices[String(k)] !== null && qPrices[String(k)] !== undefined) hasChallenger = true;
    });

    // ── 손익분기 목록 ──
    if (beEl && beWrap) {
      clearKids(beEl);
      rows.slice(1).forEach(function (r) {
        var li = document.createElement("li");
        var who = document.createElement("span");
        who.className = "be-who";
        who.textContent = r.rank + "위 " + r.name;
        var small = document.createElement("small");
        small.textContent = "1위의 " + Math.round((r.score / r1.score) * 100) + "%";
        who.appendChild(small);
        var amt = document.createElement("span");
        amt.className = "be-amt";
        var sub = document.createElement("small");
        if (p1 !== null && p1 !== undefined && p1 > 0) {
          var be = Math.floor((p1 * r.score) / r1.score);
          amt.textContent = formatWon(be) + "원 이하";
          sub.textContent = "이 가격이면 점수당 1위보다 저렴";
          var pj = qPrices[String(r.rank)];
          if (pj !== null && pj !== undefined && pj > 0 && pj <= be) li.className = "is-hit";
        } else {
          amt.textContent = "1위 가격의 " + Math.round((r.score / r1.score) * 100) + "%";
          sub.textContent = "1위 가격을 넣으면 금액이 계산됩니다";
        }
        amt.appendChild(sub);
        li.appendChild(who);
        li.appendChild(amt);
        beEl.appendChild(li);
      });
      beWrap.hidden = false;
    }

    // ── 판정 ──
    if (p1 === null || p1 === undefined) {
      setVerdict(
        verdictEl,
        "neutral",
        "1위 가격 입력 대기",
        "1위 가격을 넣으면 바로 계산됩니다",
        "위에서 1위 가격을 채우면 2~5위의 손익분기 금액이 나오고, 후보 가격까지 넣으면 어느 쪽이 점수당 더 싼지 판정합니다."
      );
      if (rankWrap) rankWrap.hidden = true;
      if (nextEl) nextEl.hidden = true;
      return;
    }

    var entered = rows
      .filter(function (r) {
        return qPrices[String(r.rank)] !== null && qPrices[String(r.rank)] !== undefined;
      })
      .map(function (r) {
        var p = qPrices[String(r.rank)];
        return { rank: r.rank, name: r.name, score: r.score, price: p, w: p === 0 ? 0 : p / r.score };
      })
      .sort(function (a, b) {
        if (a.w !== b.w) return a.w - b.w;
        return a.rank - b.rank;
      });
    var w1 = p1 === 0 ? 0 : p1 / r1.score;
    var best = entered[0];
    var second = entered[1];

    if (!hasChallenger || entered.length < 2) {
      setVerdict(
        verdictEl,
        "neutral",
        "1위 단독 입력",
        "1위 " + r1.name + " " + formatWon(p1) + "원 → 점수 1점당 " + wpsText(r1.score, p1),
        "아래 손익분기 목록에서 2~5위가 '이 가격 이하'일 때 점수당 가격이 1위보다 낮아집니다. 후보 가격을 넣으면 가성비 순위까지 계산합니다."
      );
      if (rankWrap) rankWrap.hidden = true;
    } else if (best.rank !== 1) {
      var multiple = w1 === 0 ? null : (w1 / best.w).toFixed(1);
      setVerdict(
        verdictEl,
        "reversal",
        "가성비 역전",
        best.name + " 쪽이 더 쌉니다",
        "점수 1점당 " +
          wpsText(best.score, best.price) +
          " vs 1위 " +
          wpsText(r1.score, p1) +
          (multiple && isFinite(multiple) ? " · 같은 점수를 " + multiple + "배 더 싸게 삽니다." : ".") +
          " → " + best.name + " " + formatWon(best.price) + "원이면 1위 " + r1.name + " " + formatWon(p1) + "원을 이깁니다."
      );
    } else {
      setVerdict(
        verdictEl,
        "keep",
        "1위 유지",
        "지금 가격으로는 1위가 가장 쌉니다",
        "점수 1점당 " +
          wpsText(r1.score, p1) +
          (second ? " · 가장 가까운 후보 " + second.name + "는 " + wpsText(second.score, second.price) : "") +
          "."
      );
    }

    // ── 가성비 순위 ──
    if (rankEl && rankWrap) {
      clearKids(rankEl);
      if (entered.length >= 2) {
        rankWrap.hidden = false;
        entered.forEach(function (row, i) {
          var li = document.createElement("li");
          if (i === 0) li.className = "is-best";
          var no = document.createElement("span");
          no.className = "vr-no";
          no.textContent = String(i + 1);
          var nm = document.createElement("span");
          nm.className = "vr-name";
          nm.textContent = row.name;
          var smN = document.createElement("small");
          smN.textContent = row.rank + "위 · " + formatWon(row.price) + "원 · 점수 " + row.score.toFixed(2);
          nm.appendChild(smN);
          var wps = document.createElement("span");
          wps.className = "vr-wps";
          wps.textContent = wpsText(row.score, row.price) + " /점";
          li.appendChild(no);
          li.appendChild(nm);
          li.appendChild(wps);
          rankEl.appendChild(li);
        });
      } else {
        rankWrap.hidden = true;
      }
    }
    if (nextEl) nextEl.hidden = false;
  }

  function renderQuick() {
    renderQuickCore();
    renderFast();
    renderBudget();
  }

  /* ── 1줄 즉시 계산 (히어로 첫 줄 바로 아래) — qc 계산기와 같은 qCatIdx·qPrices 상태를 공유 ── */

  function fastCandidate(cat) {
    var rows = (cat && cat.rankings) || [];
    if (rows.length >= 3) return rows[2];
    return rows.length === 2 ? rows[1] : null;
  }

  function setFastVerdict(tone, tagText, mainText, subText) {
    var el = document.getElementById("fc-verdict");
    if (!el) return;
    el.className = "fc-verdict fc-verdict--" + tone;
    clearKids(el);
    var tag = document.createElement("span");
    tag.className = "fc-tag";
    tag.textContent = tagText;
    el.appendChild(tag);
    el.appendChild(document.createTextNode(mainText || ""));
    if (subText) {
      var sm = document.createElement("small");
      sm.textContent = subText;
      el.appendChild(sm);
    }
  }

  function renderFast() {
    if (!QUICK || !qReady) return;
    var out = document.getElementById("fc-verdict");
    if (!out) return;
    var cat = qcat();
    if (!cat) return;
    var rows = cat.rankings || [];
    var r1 = rows[0];
    var rc = fastCandidate(cat);
    if (!r1 || !rc) {
      setFastVerdict("neutral", "빈 결과", "이 카테고리에는 순위 데이터가 없습니다", "다른 카테고리를 골라 주세요.");
      return;
    }
    var candEl = document.getElementById("fc-cand");
    if (candEl) candEl.textContent = rc.rank + "위 " + rc.name;
    var p1in = document.getElementById("fc-p1");
    if (p1in) p1in.setAttribute("aria-label", "1위 " + r1.name + " " + (cat.unit || "가격"));
    var pcin = document.getElementById("fc-p3");
    if (pcin) pcin.setAttribute("aria-label", rc.rank + "위 " + rc.name + " " + (cat.unit || "가격"));

    var p1 = qPrices["1"];
    var pc = qPrices[String(rc.rank)];
    var ratioPct = Math.round((rc.score / r1.score) * 100);

    if (p1 === null || p1 === undefined) {
      setFastVerdict(
        "neutral",
        "가격 입력",
        "1위 가격을 넣으면 바로 계산됩니다 — " + rc.rank + "위 " + rc.name + "는 1위 가격의 " + ratioPct + "% 이하일 때 이깁니다",
        "예: 1위 가격 59,000원 → " + rc.rank + "위 " + rc.name + " 손익분기 " + formatWon(Math.floor((59000 * rc.score) / r1.score)) + "원 이하 · 후보 가격까지 넣으면 가성비 역전을 판정합니다."
      );
      return;
    }
    var be = Math.floor((p1 * rc.score) / r1.score);
    var loss = p1 - be;
    var w1 = wpsText(r1.score, p1);
    if (pc === null || pc === undefined) {
      setFastVerdict(
        "neutral",
        "1위 단독 입력",
        "1위 " + r1.name + " " + formatWon(p1) + "원 → " + rc.rank + "위 " + rc.name + " 손익분기 " + formatWon(be) + "원 이하 (1위 가격의 " + ratioPct + "%)",
        "1위를 그대로 믿으면 잃는 돈 " + formatWon(loss) + "원 (1위 가격 − " + rc.rank + "위 손익분기) · 후보 가격을 넣으면 가성비 역전을 판정합니다."
      );
      return;
    }
    var wc = wpsText(rc.score, pc);
    if (pc <= be) {
      setFastVerdict(
        "reversal",
        "가성비 역전",
        rc.rank + "위 " + rc.name + " " + formatWon(pc) + "원이 더 쌉니다 — 점수 1점당 " + wc + " vs 1위 " + w1,
        rc.rank + "위 손익분기 " + formatWon(be) + "원 이하 · 1위를 그대로 믿으면 잃는 돈 " + formatWon(loss) + "원"
      );
    } else {
      setFastVerdict(
        "keep",
        "1위 유지",
        "1위 " + r1.name + " " + formatWon(p1) + "원이 더 쌉니다 — 점수 1점당 " + w1 + " vs " + rc.rank + "위 " + wc,
        rc.rank + "위 " + rc.name + "는 " + formatWon(be) + "원 이하일 때 1위를 이깁니다 · 1위를 그대로 믿으면 잃는 돈 " + formatWon(loss) + "원"
      );
    }
  }

  /* ── 내 예산 모드 (같은 히어로 1줄 계산기 옆 탭) — 예산 1칸 + 카테고리 → 예산 이하 최고 점수 후보 · 손익분기 기준 대안 ── */

  function budVerdict(tone, tagText, mainText, subText) {
    var el = document.getElementById("bud-verdict");
    if (!el) return;
    el.className = "fc-verdict fc-verdict--" + tone;
    clearKids(el);
    var tag = document.createElement("span");
    tag.className = "fc-tag";
    tag.textContent = tagText;
    el.appendChild(tag);
    el.appendChild(document.createTextNode(mainText || ""));
    if (subText) {
      var sm = document.createElement("small");
      sm.textContent = subText;
      el.appendChild(sm);
    }
  }

  function renderBudgetMap(cat, rows, r1, b) {
    var mapEl = document.getElementById("bud-map");
    if (!mapEl) return;
    clearKids(mapEl);
    var head = document.createElement("li");
    head.className = "bud-map-head";
    head.textContent =
      "예산 " + (b ? formatWon(b) + "원" : "—") + "을 1위 가격으로 놓으면 — " + (cat.no ? cat.no + " " : "") + cat.name;
    mapEl.appendChild(head);
    if (!b) {
      var le = document.createElement("li");
      le.className = "bud-map-empty";
      le.textContent = "예산을 넣으면 2~5위의 손익분기 금액(예산 × 후보 점수 ÷ 1위 점수)이 여기에 나옵니다.";
      mapEl.appendChild(le);
      return;
    }
    rows.slice(1).forEach(function (r) {
      var ratio = r1.score ? r.score / r1.score : 0;
      var be = Math.floor(b * ratio);
      var li = document.createElement("li");
      var rk = document.createElement("span");
      rk.className = "bud-map-rank";
      rk.textContent = r.rank + "위";
      var nm = document.createElement("b");
      nm.textContent = r.name;
      var amt = document.createElement("span");
      amt.className = "bud-map-amt";
      amt.textContent = formatWon(be) + "원 이하";
      var pc = document.createElement("span");
      pc.className = "bud-map-pct";
      pc.textContent = "예산의 " + Math.round(ratio * 100) + "% · " + r.score.toFixed(2) + "점";
      li.appendChild(rk);
      li.appendChild(document.createTextNode(" "));
      li.appendChild(nm);
      li.appendChild(document.createTextNode(" "));
      li.appendChild(amt);
      li.appendChild(document.createTextNode(" "));
      li.appendChild(pc);
      mapEl.appendChild(li);
    });
  }

  function renderBudget() {
    if (!QUICK || !qReady) return;
    var out = document.getElementById("bud-verdict");
    if (!out) return;
    var cat = qcat();
    if (!cat) return;
    var rows = (cat.rankings || []).slice(0, 5);
    if (!rows.length) {
      budVerdict("neutral", "빈 결과", "이 카테고리에는 순위 데이터가 없습니다", "다른 카테고리를 골라 주세요.");
      renderBudgetMap(cat, rows, { score: 0 }, budAmount);
      return;
    }
    var r1 = rows[0];
    var b = budAmount;
    renderBudgetMap(cat, rows, r1, b);
    if (b === null || b === undefined || b <= 0) {
      budVerdict(
        "neutral",
        "내 예산 모드",
        "예산을 넣으면 예산 이하 최고 점수 후보가 여기에 나옵니다",
        "예: 예산 50,000원 · 1위 59,000원은 예산 초과 → 3위 피셔프라이스 29,000원이 예산 안 최고 점수 · 점수당 330원 vs 491원."
      );
      return;
    }
    var priced = rows.filter(function (r) {
      var p = qPrices[String(r.rank)];
      return p !== null && p !== undefined && p > 0;
    });
    var p1 = qPrices["1"];
    var p1known = p1 !== null && p1 !== undefined && p1 > 0;

    /* 가격 입력이 없으면 예산만으로: 손익분기 기준 최고 점수 대안(2위) */
    if (!priced.length) {
      var r2 = rows[1];
      if (!r2) {
        budVerdict("neutral", "내 예산 모드", "이 카테고리에는 비교할 상위 후보가 없습니다", "");
        return;
      }
      var ratio2 = r2.score / r1.score;
      var be2 = Math.floor(b * ratio2);
      budVerdict(
        "keep",
        "손익분기 기준 최고 점수 대안",
        "예산 " + formatWon(b) + "원 → 2위 " + r2.name + " (" + r2.score.toFixed(2) + "점)가 예산 이하 " + formatWon(be2) + "원이면 1위를 이깁니다",
        "1위 가격을 예산 " + formatWon(b) + "원으로 놓으면 1위 점수당 " + wpsText(r1.score, b) + " · 2위 손익분기 " + formatWon(be2) + "원 이하(예산의 " + Math.round(ratio2 * 100) + "%) · 1위·후보 가격을 넣으면 예산 안 후보를 실제 가격으로 가려냅니다."
      );
      return;
    }

    var afford = priced.filter(function (r) {
      return qPrices[String(r.rank)] <= b;
    });
    var over = priced.filter(function (r) {
      return qPrices[String(r.rank)] > b;
    });
    if (!afford.length) {
      var cheapest = priced.slice().sort(function (a, c) {
        return qPrices[String(a.rank)] - qPrices[String(c.rank)];
      })[0];
      budVerdict(
        "neutral",
        "예산 초과",
        "예산 " + formatWon(b) + "원 이하로 살 수 있는 후보가 없습니다",
        "가장 싼 입력 가격은 " + cheapest.rank + "위 " + cheapest.name + " " + formatWon(qPrices[String(cheapest.rank)]) + "원입니다. 카테고리를 바꾸거나 예산을 늘려 보세요."
      );
      return;
    }
    var rec = afford.slice().sort(function (a, c) {
      return a.rank - c.rank;
    })[0];
    var recPrice = qPrices[String(rec.rank)];
    var bestVal = afford.slice().sort(function (a, c) {
      return qPrices[String(a.rank)] / a.score - qPrices[String(c.rank)] / c.score;
    })[0];
    var overTxt = "";
    if (over.length) {
      var o = over[0];
      overTxt =
        " · " + o.rank + "위 " + o.name + " " + formatWon(qPrices[String(o.rank)]) + "원은 예산 초과(+" + formatWon(qPrices[String(o.rank)] - b) + "원)";
    }
    var affordTxt = afford
      .map(function (a) {
        return a.rank + "위 " + a.name + " " + formatWon(qPrices[String(a.rank)]) + "원";
      })
      .join(", ");

    if (p1known && p1 <= b) {
      if (bestVal.rank === 1) {
        budVerdict(
          "keep",
          "예산 안 최고 점수",
          "1위 " + r1.name + " " + formatWon(p1) + "원이 예산 " + formatWon(b) + "원 안 최고 점수(" + r1.score.toFixed(2) + "점)이자 가성비 1등",
          "점수 1점당 " + wpsText(r1.score, p1) + " · 예산 안 후보: " + affordTxt + overTxt
        );
      } else {
        var y1 = p1 / r1.score - qPrices[String(bestVal.rank)] / bestVal.score;
        budVerdict(
          "reversal",
          "가성비 역전",
          "예산 " + formatWon(b) + "원 안에서는 1위 " + r1.name + " 대신 " + bestVal.rank + "위 " + bestVal.name + "가 점수당 " + formatWon(Math.round(y1)) + "원 더 유리",
          bestVal.rank + "위 " + formatWon(qPrices[String(bestVal.rank)]) + "원 → 점수당 " + wpsText(bestVal.score, qPrices[String(bestVal.rank)]) + " vs 1위 " + wpsText(r1.score, p1) + " · 예산 안 후보: " + affordTxt + overTxt
        );
      }
      return;
    }
    if (p1known && p1 > b) {
      var y2 = p1 / r1.score - recPrice / rec.score;
      var sub2 =
        "1위 " + r1.name + " " + formatWon(p1) + "원은 예산을 " + formatWon(p1 - b) + "원 넘습니다 · 예산 안 후보: " + affordTxt + " · 점수당 " + wpsText(rec.score, recPrice) + " vs 1위 " + wpsText(r1.score, p1) + " · 손익분기(예산 기준) " + formatWon(Math.floor((b * rec.score) / r1.score)) + "원 이하";
      if (y2 > 0) {
        budVerdict(
          "reversal",
          "예산 안 최고 점수",
          "예산 " + formatWon(b) + "원일 때는 1위 " + r1.name + " 대신 " + rec.rank + "위 " + rec.name + "가 예산 안 최고 점수 — 점수당 " + formatWon(Math.round(y2)) + "원 더 유리",
          sub2
        );
      } else {
        budVerdict("keep", "1위 유지", "예산 " + formatWon(b) + "원 안 최고 점수는 " + rec.rank + "위 " + rec.name + " (" + rec.score.toFixed(2) + "점)", sub2);
      }
      return;
    }
    /* 1위 가격은 모르고 후보 가격만 있는 경우 */
    budVerdict(
      "keep",
      "예산 안 후보",
      "예산 " + formatWon(b) + "원 이하 후보: " + affordTxt + " → 그중 최고 점수는 " + rec.rank + "위 " + rec.name + " (" + rec.score.toFixed(2) + "점)",
      "점수당 " + wpsText(rec.score, recPrice) + " · 1위 가격을 넣으면 1위보다 점수당 싼지 비교합니다" + overTxt
    );
  }

  function budgetSummary(cat) {
    var v = document.getElementById("bud-verdict");
    var r1 = (cat.rankings || [])[0] || { name: "—", score: 0 };
    var lines = [];
    lines.push("[내 예산 모드] " + cat.name + " — 예산 " + formatWon(budAmount || 0) + "원 · GenRank.com " + (QUICK.weekLabel || "") + " 측정");
    lines.push("1위 " + r1.name + " (GenRank.com 점수 " + r1.score.toFixed(2) + ")");
    lines.push("판정: " + verdictTextOf(v));
    lines.push("출처: GenRank.com · 예산은 입력값");
    return lines.join("\n");
  }

  function mirrorPrice(k, exceptEl) {
    var v = qPrices[k];
    var text = v === null || v === undefined ? "" : formatWon(v);
    $$('[data-qprice="' + k + '"], [data-fcprice="' + k + '"]').forEach(function (el) {
      if (el !== exceptEl) el.value = text;
    });
  }

  function syncQuickInputs() {
    $$("[data-qprice], [data-fcprice]").forEach(function (inp) {
      var k = inp.getAttribute("data-qprice") || inp.getAttribute("data-fcprice");
      var v = qPrices[k];
      inp.value = v === null || v === undefined ? "" : formatWon(v);
    });
  }

  function setQuickCategory(key) {
    if (!QUICK || !QUICK.categories) return;
    for (var i = 0; i < QUICK.categories.length; i++) {
      if (QUICK.categories[i].key === key) {
        qCatIdx = i;
        return;
      }
    }
  }

  function initQuick() {
    if (!QUICK || !QUICK.categories || !QUICK.categories.length) return;
    var select = document.getElementById("qc-cat");
    if (!select) return;
    var saved = storageGet(QKEY, null);
    if (saved && saved.cat) setQuickCategory(saved.cat);
    if (saved && saved.prices && typeof saved.prices === "object") {
      ["1", "2", "3", "4", "5"].forEach(function (k) {
        qPrices[k] = saved.prices[k] === undefined ? null : toNum(saved.prices[k]);
      });
    }
    if (saved && saved.budget !== undefined && saved.budget !== null) budAmount = toNum(saved.budget);
    if (saved && (saved.tab === "budget" || saved.tab === "price")) fcTab = saved.tab;
    select.value = QUICK.categories[qCatIdx].key;
    select.addEventListener("change", function () {
      setQuickCategory(select.value);
      var fcSel = document.getElementById("fc-cat");
      if (fcSel) fcSel.value = select.value;
      var budSel0 = document.getElementById("bud-cat");
      if (budSel0) budSel0.value = select.value;
      qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
      qSaveState();
      renderQuickRows();
      syncQuickInputs();
      renderQuick();
      var savedEl = document.getElementById("qc-saved");
      setNote(savedEl, "카테고리를 바꿔서 가격 입력을 비웠습니다.", 2200);
    });
    // 1줄 즉시 계산 (히어로) — 같은 qCatIdx·qPrices 상태를 공유
    var fcCat = document.getElementById("fc-cat");
    if (fcCat) {
      fcCat.value = QUICK.categories[qCatIdx].key;
      fcCat.addEventListener("change", function () {
        setQuickCategory(fcCat.value);
        if (select) select.value = fcCat.value;
        var bs = document.getElementById("bud-cat");
        if (bs) bs.value = fcCat.value;
        qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
        qSaveState();
        renderQuickRows();
        syncQuickInputs();
        renderQuick();
      });
    }
    /* ── 내 예산 모드 입력 · 탭 (같은 qCatIdx·qPrices 상태 공유) ── */
    var budCatEl = document.getElementById("bud-cat");
    if (budCatEl) {
      budCatEl.value = QUICK.categories[qCatIdx].key;
      budCatEl.addEventListener("change", function () {
        setQuickCategory(budCatEl.value);
        if (select) select.value = budCatEl.value;
        var fcs = document.getElementById("fc-cat");
        if (fcs) fcs.value = budCatEl.value;
        qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
        qSaveState();
        renderQuickRows();
        syncQuickInputs();
        renderQuick();
      });
    }
    var budInput = document.getElementById("bud-amount");
    if (budInput) {
      if (budAmount !== null && budAmount !== undefined) budInput.value = formatWon(budAmount);
      budInput.addEventListener("input", function () {
        qFormatInput(budInput);
        budAmount = toNum(budInput.value);
        qSaveState();
        renderBudget();
      });
      budInput.addEventListener("blur", function () {
        var n = toNum(budInput.value);
        budInput.value = n === null ? "" : formatWon(n);
      });
      budInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          budInput.blur();
        }
      });
    }
    function setFcTab(name) {
      fcTab = name === "budget" ? "budget" : "price";
      var tp = document.getElementById("fc-tab-price");
      var tb = document.getElementById("fc-tab-budget");
      var pp = document.getElementById("fc-panel-price");
      var pb = document.getElementById("fc-panel-budget");
      if (tp) {
        tp.classList.toggle("is-active", fcTab === "price");
        tp.setAttribute("aria-selected", fcTab === "price" ? "true" : "false");
      }
      if (tb) {
        tb.classList.toggle("is-active", fcTab === "budget");
        tb.setAttribute("aria-selected", fcTab === "budget" ? "true" : "false");
      }
      if (pp) pp.hidden = fcTab !== "price";
      if (pb) pb.hidden = fcTab !== "budget";
      qSaveState();
      renderBudget();
    }
    var tabPrice = document.getElementById("fc-tab-price");
    if (tabPrice) tabPrice.addEventListener("click", function () { setFcTab("price"); });
    var tabBudget = document.getElementById("fc-tab-budget");
    if (tabBudget) tabBudget.addEventListener("click", function () { setFcTab("budget"); });
    if (fcTab === "budget") setFcTab("budget");
    var budExBtn = document.getElementById("bud-example");
    if (budExBtn) {
      budExBtn.addEventListener("click", function () {
        if (exBtn) exBtn.click();
        budAmount = 50000;
        if (budInput) budInput.value = formatWon(50000);
        qSaveState();
        renderBudget();
      });
    }
    $$("[data-fcprice]").forEach(function (inp) {
      inp.addEventListener("input", function () {
        qFormatInput(inp);
        var k = inp.getAttribute("data-fcprice");
        qPrices[k] = toNum(inp.value);
        qSaveState();
        mirrorPrice(k, inp);
        renderQuick();
      });
      inp.addEventListener("blur", function () {
        var n = toNum(inp.value);
        inp.value = n === null ? "" : formatWon(n);
      });
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          inp.blur();
        }
      });
    });
    qReady = true;
    renderQuickRows();
    syncQuickInputs();
    renderQuick();

    var exBtn = document.getElementById("qc-example");
    if (exBtn) {
      exBtn.addEventListener("click", function () {
        var toy = QUICK.categories.filter(function (c) {
          return c.key === "products-baby-toys";
        })[0];
        if (toy) {
          setQuickCategory(toy.key);
          if (select) select.value = toy.key;
          var fcSel = document.getElementById("fc-cat");
          if (fcSel) fcSel.value = toy.key;
          var budSelE = document.getElementById("bud-cat");
          if (budSelE) budSelE.value = toy.key;
        }
        qPrices = { "1": 59000, "2": null, "3": 29000, "4": null, "5": null };
        qSaveState();
        renderQuickRows();
        syncQuickInputs();
        renderQuick();
        var note = document.getElementById("qc-note");
        var msg = "예시 입력: 레고 59,000원 vs 피셔프라이스 29,000원";
        var c = qcat();
        if (c && c.rankings && c.rankings.length >= 3) {
          var be3 = Math.floor((59000 * c.rankings[2].score) / c.rankings[0].score);
          msg += " (1위 59,000원 기준 3위 손익분기 " + formatWon(be3) + "원 이하)";
        }
        setNote(note, msg, 4200);
      });
    }
    var fcExBtn = document.getElementById("fc-example");
    if (fcExBtn) {
      fcExBtn.addEventListener("click", function () {
        if (exBtn) exBtn.click();
      });
    }
    var clearBtn = document.getElementById("qc-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
        qSaveState();
        syncQuickInputs();
        renderQuick();
        var first = document.getElementById("qc-p1");
        if (first) first.focus();
      });
    }
    var focusBtn = document.getElementById("qc-focus");
    if (focusBtn) {
      focusBtn.addEventListener("click", function () {
        var target = null;
        [2, 3, 4, 5].forEach(function (k) {
          if (!target) {
            var el = document.getElementById("qc-p" + k);
            if (el && !el.value) target = el;
          }
        });
        if (!target) target = document.getElementById("qc-p2");
        if (target) {
          target.focus();
          if (target.scrollIntoView) target.scrollIntoView({ block: "center" });
        }
        var note = document.getElementById("qc-note");
        setNote(note, "2~5위 후보의 장바구니 가격을 넣어 비교해 보세요.", 3200);
      });
    }
    var saveBtn = document.getElementById("qc-save");
    if (saveBtn) {
      saveBtn.addEventListener("click", function () {
        var cat = qcat();
        if (!cat) return;
        var note = document.getElementById("qc-note");
        var v = document.getElementById("qc-verdict");
        var any = ["1", "2", "3", "4", "5"].some(function (k) {
          return qPrices[k] !== null && qPrices[k] !== undefined;
        });
        if (!any) {
          setNote(note, "가격을 먼저 넣어 주세요.", 2600);
          return;
        }
        var verdictText = verdictTextOf(v);
        var tone = "single";
        if (v && v.className.indexOf("reversal") >= 0) tone = "reversal";
        else if (v && v.className.indexOf("keep") >= 0) tone = "keep";
        var names = {};
        (cat.rankings || []).forEach(function (r) {
          names[String(r.rank)] = r.name;
        });
        var ok = saveRecord({
          id: "r" + Date.now() + "-" + Math.floor(Math.random() * 1000),
          ts: Date.now(),
          cat: cat.key,
          catName: cat.name,
          href: cat.href,
          unit: cat.unit || "가격",
          names: names,
          prices: { "1": qPrices["1"], "2": qPrices["2"], "3": qPrices["3"], "4": qPrices["4"], "5": qPrices["5"] },
          verdict: verdictText,
          tone: tone,
        });
        setNote(note, ok ? "② 내 판독 기록에 저장했습니다 (총 " + getRecords().length + "건)." : "저장소에 저장하지 못했습니다.", 3200);
        var recEl = document.getElementById("my-records");
        if (recEl && recEl.scrollIntoView) recEl.scrollIntoView({ block: "center" });
      });
    }
    var copyBtn = document.getElementById("qc-copy");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var cat = qcat();
        if (!cat) return;
        var note = document.getElementById("qc-note");
        copyText(quickSummary(cat, qPrices), function (ok) {
          setNote(note, ok ? "③ 판정 요약을 복사했습니다." : "복사가 막혔습니다. 화면에서 직접 선택해 복사해 주세요.", 3000);
        });
      });
    }

    /* ── 결과 배너 바로 아래 3버튼: 다른 후보 비교 · 내 판독 기록 저장 · 판정 요약 복사 ── */
    function currentBaseUrl() {
      return (window.location.origin + window.location.pathname).replace(/index\.html$/, "");
    }
    function verdictParts(el) {
      var out = { tag: "", main: "", sub: "" };
      if (!el) return out;
      Array.prototype.forEach.call(el.childNodes, function (n) {
        var t = (n.textContent || "").replace(/\s+/g, " ").trim();
        if (!t) return;
        if (n.nodeType === 1 && n.className && String(n.className).indexOf("fc-tag") >= 0) out.tag = t;
        else if (n.nodeType === 1 && n.tagName === "SMALL") out.sub = t;
        else out.main = out.main ? out.main + " " + t : t;
      });
      return out;
    }
    function fastCopyLines() {
      var cat = qcat();
      var v = verdictParts(document.getElementById("fc-verdict"));
      var lines = [];
      lines.push("[" + cat.no + " " + cat.name + "] " + (v.tag ? v.tag + " — " : "") + v.main);
      lines.push((v.sub ? v.sub + " · " : "") + "GenRank.com " + (QUICK.weekLabel || "") + " 측정 · 출처: GenRank.com");
      lines.push(currentBaseUrl() + "#top");
      return lines.join("\n");
    }
    function budgetCopyLines() {
      var cat = qcat();
      var v = verdictParts(document.getElementById("bud-verdict"));
      var lines = [];
      lines.push(
        "[" + cat.no + " " + cat.name + " · 내 예산 " + (budAmount ? formatWon(budAmount) + "원" : "—") + "] " + (v.tag ? v.tag + " — " : "") + v.main
      );
      lines.push((v.sub ? v.sub + " · " : "") + "GenRank.com " + (QUICK.weekLabel || "") + " 측정 · 출처: GenRank.com");
      lines.push(currentBaseUrl() + "#top");
      return lines.join("\n");
    }
    function flashAct(btn, text) {
      if (!btn) return;
      if (!btn.getAttribute("data-fc-label")) btn.setAttribute("data-fc-label", btn.textContent);
      btn.textContent = text;
      btn.classList.add("is-done");
      window.setTimeout(function () {
        btn.textContent = btn.getAttribute("data-fc-label") || btn.textContent;
        btn.classList.remove("is-done");
      }, 1800);
    }
    function setActNote(el, text, tone, ms) {
      if (!el) return;
      el.textContent = text;
      el.className = "fc-act-note" + (tone ? " is-" + tone : "");
      if (ms) {
        window.setTimeout(function () {
          if (el.textContent === text) {
            el.textContent = "";
            el.className = "fc-act-note";
          }
        }, ms);
      }
    }
    function goCompare() {
      var calc = document.getElementById("calc");
      var target = null;
      [2, 3, 4, 5].forEach(function (k) {
        if (target) return;
        var el = document.getElementById("qc-p" + k);
        if (el && !el.value) target = el;
      });
      if (!target) {
        var p1 = document.getElementById("qc-p1");
        if (p1 && !p1.value) target = p1;
      }
      if (!target) target = document.getElementById("qc-cat");
      var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (calc) {
        calc.classList.add("is-target");
        window.setTimeout(function () {
          calc.classList.remove("is-target");
        }, 1800);
      }
      if (target && target.scrollIntoView) target.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
      if (target && target.focus) {
        try {
          target.focus({ preventScroll: true });
        } catch (e) {
          target.focus();
        }
      }
      setNote(document.getElementById("qc-note"), "2~5위 후보의 장바구니 가격을 넣어 비교해 보세요.", 3200);
    }
    function saveFast(kind, btn, noteEl) {
      var cat = qcat();
      if (!cat) return;
      if (kind === "budget") {
        if (budAmount === null || budAmount === undefined || budAmount <= 0) {
          setActNote(noteEl, "예산을 먼저 넣어 주세요.", "warn", 2600);
          return;
        }
        var bv = document.getElementById("bud-verdict");
        var bTone = "budget";
        if (bv && bv.className.indexOf("reversal") >= 0) bTone = "reversal";
        else if (bv && bv.className.indexOf("keep") >= 0) bTone = "keep";
        var bNames = {};
        (cat.rankings || []).forEach(function (r) {
          bNames[String(r.rank)] = r.name;
        });
        var bR1 = (cat.rankings || [])[0] || null;
        var bExtra = bR1 ? "1위 " + bR1.name + " " + wpsText(bR1.score, budAmount) + "/점 기준" : "";
        var bOk = saveRecord({
          id: "b" + Date.now() + "-" + Math.floor(Math.random() * 1000),
          ts: Date.now(),
          mode: "budget",
          budget: budAmount,
          extra: bExtra,
          cat: cat.key,
          catName: cat.name,
          href: cat.href,
          unit: cat.unit || "가격",
          names: bNames,
          prices: { "1": qPrices["1"], "2": qPrices["2"], "3": qPrices["3"], "4": qPrices["4"], "5": qPrices["5"] },
          verdict: verdictTextOf(bv),
          tone: bTone,
        });
        if (bOk) {
          flashAct(btn, "저장됨 ✓");
          setActNote(noteEl, "내 판독 기록에 저장했습니다 · 총 " + getRecords().length + "건", "ok", 3200);
        } else setActNote(noteEl, "저장소에 저장하지 못했습니다.", "warn", 3200);
        updateRecCount();
        return;
      }
      var any = ["1", "2", "3", "4", "5"].some(function (k) {
        return qPrices[k] !== null && qPrices[k] !== undefined;
      });
      if (!any) {
        setActNote(noteEl, "1위 가격을 먼저 넣으면 저장됩니다.", "warn", 2600);
        return;
      }
      var fv = document.getElementById("fc-verdict");
      var fTone = "single";
      if (fv && fv.className.indexOf("reversal") >= 0) fTone = "reversal";
      else if (fv && fv.className.indexOf("keep") >= 0) fTone = "keep";
      var fNames = {};
      (cat.rankings || []).forEach(function (r) {
        fNames[String(r.rank)] = r.name;
      });
      var fOk = saveRecord({
        id: "f" + Date.now() + "-" + Math.floor(Math.random() * 1000),
        ts: Date.now(),
        mode: "fast",
        cat: cat.key,
        catName: cat.name,
        href: cat.href,
        unit: cat.unit || "가격",
        names: fNames,
        prices: { "1": qPrices["1"], "2": qPrices["2"], "3": qPrices["3"], "4": qPrices["4"], "5": qPrices["5"] },
        verdict: verdictTextOf(fv),
        tone: fTone,
      });
      if (fOk) {
        flashAct(btn, "저장됨 ✓");
        setActNote(noteEl, "내 판독 기록에 저장했습니다 · 총 " + getRecords().length + "건", "ok", 3200);
      } else setActNote(noteEl, "저장소에 저장하지 못했습니다.", "warn", 3200);
      updateRecCount();
    }
    function copyFast(kind, btn, noteEl) {
      var text = kind === "budget" ? budgetCopyLines() : fastCopyLines();
      copyText(text, function (ok) {
        if (ok) {
          flashAct(btn, "복사됨 ✓");
          setActNote(noteEl, "복사됨 — 판정 2줄과 링크를 클립보드에 복사했습니다.", "ok", 2800);
        } else {
          setActNote(noteEl, "복사가 막혔습니다. 판정 문구를 직접 선택해 복사해 주세요.", "warn", 3200);
        }
      });
    }
    function wireAct(prefix, kind) {
      var compareBtn = document.getElementById(prefix + "-act-compare");
      var saveActBtn = document.getElementById(prefix + "-act-save");
      var copyActBtn = document.getElementById(prefix + "-act-copy");
      var noteEl = document.getElementById(prefix + "-act-note");
      if (compareBtn) compareBtn.addEventListener("click", goCompare);
      if (saveActBtn)
        saveActBtn.addEventListener("click", function () {
          saveFast(kind, saveActBtn, noteEl);
        });
      if (copyActBtn)
        copyActBtn.addEventListener("click", function () {
          copyFast(kind, copyActBtn, noteEl);
        });
    }
    wireAct("fc", "price");
    wireAct("bud", "budget");
    updateRecCount();
  }
  initQuick();

  /* ───────────────────────── 4. 내 판독 기록 · 찜한 카테고리 · 다음 측정 주 ───────────────────────── */

  function renderRecords() {
    var listEl = document.getElementById("records-list");
    var emptyEl = document.getElementById("records-empty");
    if (!listEl) return;
    clearKids(listEl);
    var list = getRecords();
    if (emptyEl) emptyEl.hidden = list.length > 0;
    list.forEach(function (rec) {
      var li = document.createElement("li");
      li.className = "record";
      var main = document.createElement("div");
      main.className = "record-main";
      var top = document.createElement("div");
      top.className = "record-top";
      var nm = document.createElement("b");
      nm.textContent = rec.catName || "판독";
      var time = document.createElement("span");
      time.className = "record-time";
      time.textContent = fmtTime(rec.ts);
      var vd = document.createElement("span");
      vd.className = "record-verdict record-verdict--" + (rec.tone || "single");
      vd.textContent = rec.verdict || "";
      top.appendChild(nm);
      top.appendChild(time);
      top.appendChild(vd);
      var pricesEl = document.createElement("div");
      pricesEl.className = "record-prices";
      if (rec.mode === "budget") {
        pricesEl.textContent = "예산 " + formatWon(rec.budget) + "원" + (rec.extra ? " · " + rec.extra : "");
      } else {
        var bits = [];
        ["1", "2", "3", "4", "5"].forEach(function (k) {
          if (rec.prices && rec.prices[k] !== null && rec.prices[k] !== undefined) {
            var nmk = rec.names && rec.names[k] ? " " + rec.names[k] : "";
            bits.push(k + "위" + nmk + " " + formatWon(rec.prices[k]) + "원");
          }
        });
        pricesEl.textContent = bits.join(" · ");
      }
      main.appendChild(top);
      main.appendChild(pricesEl);
      var btns = document.createElement("div");
      btns.className = "record-btns";
      var load = document.createElement("button");
      load.type = "button";
      load.className = "linkbtn";
      load.setAttribute("data-rec-load", rec.id);
      load.textContent = "불러오기";
      var del = document.createElement("button");
      del.type = "button";
      del.className = "linkbtn";
      del.setAttribute("data-rec-del", rec.id);
      del.textContent = "삭제";
      btns.appendChild(load);
      btns.appendChild(del);
      li.appendChild(main);
      li.appendChild(btns);
      listEl.appendChild(li);
    });
    $$("[data-rec-load]", listEl).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-rec-load");
        var rec = getRecords().filter(function (r) {
          return r.id === id;
        })[0];
        if (!rec) return;
        if (QUICK && document.getElementById("qc-cat")) {
          setQuickCategory(rec.cat);
          var select = document.getElementById("qc-cat");
          if (select) select.value = rec.cat;
          var fcSel2 = document.getElementById("fc-cat");
          if (fcSel2) fcSel2.value = rec.cat;
          var budSel3 = document.getElementById("bud-cat");
          if (budSel3) budSel3.value = rec.cat;
          qPrices = { "1": null, "2": null, "3": null, "4": null, "5": null };
          ["1", "2", "3", "4", "5"].forEach(function (k) {
            qPrices[k] = rec.prices && rec.prices[k] !== undefined ? toNum(rec.prices[k]) : null;
          });
          if (rec.mode === "budget") {
            budAmount = rec.budget === undefined || rec.budget === null ? null : toNum(rec.budget);
            var bi = document.getElementById("bud-amount");
            if (bi) bi.value = budAmount === null ? "" : formatWon(budAmount);
            var tb = document.getElementById("fc-tab-budget");
            if (tb) tb.click();
            var topEl = document.getElementById("top");
            if (topEl && topEl.scrollIntoView) topEl.scrollIntoView({ block: "start" });
            var bnote = document.getElementById("bud-note");
            setNote(bnote, "저장한 예산 판독을 불러왔습니다 (" + fmtTime(rec.ts) + ").", 3000);
          }
          qSaveState();
          renderQuickRows();
          syncQuickInputs();
          renderQuick();
          if (rec.mode !== "budget") {
            var calc = document.getElementById("calc");
            if (calc && calc.scrollIntoView) calc.scrollIntoView({ block: "start" });
            var note = document.getElementById("qc-note");
            setNote(note, "저장한 판독을 불러왔습니다 (" + fmtTime(rec.ts) + ").", 3000);
          }
        } else {
          window.location.href = (META.prefix || "") + "index.html#calc";
        }
      });
    });
    $$("[data-rec-del]", listEl).forEach(function (btn) {
      btn.addEventListener("click", function () {
        deleteRecord(btn.getAttribute("data-rec-del"));
      });
    });
    updateRecCount();
  }

  function renderBookmarks() {
    var chipsEl = document.getElementById("bm-chips");
    var pickerEl = document.getElementById("bm-picker");
    if (!chipsEl || !QUICK || !QUICK.categories) return;
    clearKids(chipsEl);
    var marks = getBookmarks();
    if (!marks.length) {
      var p = document.createElement("p");
      p.className = "my-empty";
      p.textContent = "아직 찜한 카테고리가 없습니다. 아래에서 고르거나 카테고리 페이지의 ‘☆ 이 카테고리 찜하기’를 누르면 여기에 남습니다.";
      chipsEl.appendChild(p);
    } else {
      QUICK.categories.forEach(function (c) {
        if (marks.indexOf(c.key) < 0) return;
        var a = document.createElement("a");
        a.className = "bm-chip";
        a.href = c.href;
        a.textContent = "★ " + c.name + " → 가격표";
        chipsEl.appendChild(a);
      });
    }
    if (pickerEl && !pickerEl.getAttribute("data-ready")) {
      pickerEl.setAttribute("data-ready", "1");
      QUICK.categories.forEach(function (c) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "bm-pick";
        btn.setAttribute("data-bm-pick", c.key);
        btn.setAttribute("data-bm-name", c.name);
        btn.setAttribute("aria-pressed", "false");
        btn.textContent = "☆ " + c.name;
        btn.addEventListener("click", function () {
          toggleBookmark(c.key);
        });
        pickerEl.appendChild(btn);
      });
    }
    syncBookmarkButtons();
  }

  /* ───────────────────────── 5. 다음 측정 주 리마인더 · .ics ───────────────────────── */

  var RMD_KEY = "bubble-checker:remind:v1";

  function icsDatePlusOne(yyyymmdd) {
    try {
      var y = parseInt(yyyymmdd.slice(0, 4), 10);
      var m = parseInt(yyyymmdd.slice(4, 6), 10) - 1;
      var d = parseInt(yyyymmdd.slice(6, 8), 10);
      var t = new Date(Date.UTC(y, m, d + 1));
      return (
        String(t.getUTCFullYear()) +
        String(t.getUTCMonth() + 1).padStart(2, "0") +
        String(t.getUTCDate()).padStart(2, "0")
      );
    } catch (e) {
      return yyyymmdd;
    }
  }

  function buildICS(label, startISO) {
    var d = (startISO || "").replace(/-/g, "");
    var stamp = new Date().toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
    var url = META.siteUrl || "https://4673fjffkfhg68-cpu.github.io/ai-bubble-checker/";
    return [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//ai-bubble-checker//price-inversion-calculator//KO",
      "CALSCALE:GREGORIAN",
      "METHOD:PUBLISH",
      "BEGIN:VEVENT",
      "UID:bubble-checker-" + d + "@ai-bubble-checker",
      "DTSTAMP:" + stamp,
      "DTSTART;VALUE=DATE:" + d,
      "DTEND;VALUE=DATE:" + icsDatePlusOne(d),
      "SUMMARY:GenRank " + label + " 측정 — AI 1위 변동 확인",
      "DESCRIPTION:가격 역전 계산기 — " + label + " (" + startISO + ") 측정 주가 시작됩니다. 찜한 카테고리의 AI 1위가 바뀌었는지 확인하세요. 출처: GenRank.com",
      "URL:" + url,
      "BEGIN:VALARM",
      "TRIGGER:PT0S",
      "ACTION:DISPLAY",
      "DESCRIPTION:GenRank " + label + " 측정 주 — 1위 변동 확인",
      "END:VALARM",
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");
  }

  function renderRemind() {
    var btn = document.getElementById("remind-toggle");
    if (!btn) return;
    var st = storageGet(RMD_KEY, null);
    var on = !!(st && st.on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.textContent = on ? "✓ 다음 측정 주에 다시 볼게요 (켜짐)" : "다음 측정 주에 다시 볼게요";
    btn.className = "btn btn--small" + (on ? " is-on" : "");
    var note = document.getElementById("remind-note");
    if (!note) return;
    if (!on) {
      note.textContent = "";
      return;
    }
    var due = false;
    if (META.nextWeekStart) {
      var parts = META.nextWeekStart.split("-");
      var dline = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
      due = new Date() >= dline;
    }
    note.textContent = due
      ? "리마인더 시각(" + META.nextWeekStart + ")이 지났습니다 — 새 측정 주 " + (META.nextWeekLabel || "") + "를 확인해 보세요."
      : "체크됨 · " + (META.nextWeekLabel || "") + " (" + (META.nextWeekStart || "") + ")에 이 브라우저에서 다시 확인합니다.";
  }

  function initRemind() {
    var btn = document.getElementById("remind-toggle");
    if (!btn) return;
    renderRemind();
    btn.addEventListener("click", function () {
      var st = storageGet(RMD_KEY, null);
      var on = !!(st && st.on);
      if (on) {
        storageDel(RMD_KEY);
      } else {
        storageSet(RMD_KEY, { on: true, ts: Date.now(), weekLabel: META.nextWeekLabel || "", weekStart: META.nextWeekStart || "" });
      }
      renderRemind();
    });
    var icsBtn = document.getElementById("ics-btn");
    if (icsBtn) {
      icsBtn.addEventListener("click", function () {
        var label = META.nextWeekLabel || "다음 측정 주";
        var start = META.nextWeekStart || "";
        var ics = buildICS(label, start);
        var note = document.getElementById("remind-note");
        try {
          var blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
          var url = URL.createObjectURL(blob);
          var a = document.createElement("a");
          a.href = url;
          a.download = "genrank-" + label.replace(/\s+/g, "") + ".ics";
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          window.setTimeout(function () {
            URL.revokeObjectURL(url);
          }, 1500);
          if (note) note.textContent = "캘린더 파일(" + a.download + ")을 내려받았습니다 — " + start + " (종일)";
        } catch (e) {
          if (note) note.textContent = "캘린더 파일을 만들지 못했습니다.";
        }
      });
    }
    // 리마인더 시각이 지났으면 맨 위에 안내
    var st = storageGet(RMD_KEY, null);
    if (st && st.on && META.nextWeekStart) {
      var p = META.nextWeekStart.split("-");
      var dline = new Date(parseInt(p[0], 10), parseInt(p[1], 10) - 1, parseInt(p[2], 10));
      if (new Date() >= dline && bannerEl && bannerEl.hidden) {
        showBanner("info", "지난 측정 주 리마인더 — " + (META.nextWeekLabel || META.nextWeekLabel) + " 측정 주가 시작됐습니다. 1위가 바뀐 카테고리를 확인해 보세요.", false);
      }
    }
  }

  if (document.getElementById("records-list") || document.getElementById("bm-chips")) {
    renderRecords();
    renderBookmarks();
    syncBookmarkButtons();
  }
  initRemind();

  /* ───────────────────────── 6. 카테고리 페이지: 가격 대조 계산 (기존 로직) ───────────────────────── */

  (function initPriceCalculator() {
    var dataEl = document.getElementById("verdict-data");
    if (!dataEl) return;
    var DATA;
    try {
      DATA = JSON.parse(dataEl.textContent);
    } catch (e) {
      return;
    }
    var inputs = $$("input[data-price]");
    var emptyEl = document.getElementById("price-empty");
    if (!DATA || !DATA.rankings || !DATA.rankings.length) {
      if (emptyEl) emptyEl.textContent = "빈 결과 — 이 카테고리에는 가격 대조에 쓸 순위 데이터가 없습니다. GenRank.com 원본 페이지에서 확인해 주세요.";
      return;
    }
    if (!inputs.length) return;

    var STORE_KEY = "bubble-checker:prices:" + DATA.key;
    var staticEl = document.getElementById("price-static");
    var outputEl = document.getElementById("price-output");
    var verdictEl = document.getElementById("price-verdict");
    var beEl = document.getElementById("price-breakeven");
    var rankEl = document.getElementById("price-rank");
    var rankWrap = document.getElementById("price-rank-wrap");
    var beWrap = document.getElementById("price-breakeven-wrap");
    var savedNote = document.getElementById("saved-note");
    var clearBtn = document.getElementById("price-clear");
    var copyBtn = document.getElementById("copy-summary");
    var copyNote = document.getElementById("copy-note");
    var saveRecBtn = document.getElementById("save-record");

    var byRank = {};
    DATA.rankings.forEach(function (r) {
      byRank[r.rank] = r;
    });
    var r1 = byRank[1];

    function readPrices() {
      var out = {};
      inputs.forEach(function (inp) {
        out[inp.getAttribute("data-price")] = toNum(inp.value);
      });
      return out;
    }
    function writeQuery(prices) {
      try {
        var url = new URL(window.location.href);
        ["1", "2", "3", "4", "5"].forEach(function (k) {
          var v = prices[k];
          if (v === null || v === undefined) url.searchParams.delete("p" + k);
          else url.searchParams.set("p" + k, String(v));
        });
        window.history.replaceState(null, "", url.toString());
      } catch (e) {
        /* file:// 등에서 막혀도 계산은 계속 */
      }
    }
    function saveLocal(prices) {
      try {
        var any = Object.keys(prices).some(function (k) {
          return prices[k] !== null;
        });
        if (any) window.localStorage.setItem(STORE_KEY, JSON.stringify(prices));
        else window.localStorage.removeItem(STORE_KEY);
      } catch (e) {
        /* 저장이 막혀도 계산은 계속 */
      }
    }
    function loadLocal() {
      try {
        var raw = window.localStorage.getItem(STORE_KEY);
        if (!raw) return null;
        return JSON.parse(raw);
      } catch (e) {
        return null;
      }
    }
    function setSavedNote(prices) {
      if (!savedNote) return;
      var n = 0;
      Object.keys(prices).forEach(function (k) {
        if (prices[k] !== null) n += 1;
      });
      if (n === 0) savedNote.textContent = "입력한 가격은 이 브라우저에만 저장됩니다.";
      else savedNote.textContent = "이 브라우저에만 저장됨 · 입력 " + n + "개";
    }

    function render() {
      var prices = readPrices();
      var p1 = prices["1"];
      var hasAny = Object.keys(prices).some(function (k) {
        return prices[k] !== null;
      });
      var hasChallenger = ["2", "3", "4", "5"].some(function (k) {
        return prices[k] !== null;
      });

      Array.prototype.forEach.call(document.querySelectorAll("[data-alt-breakeven]"), function (el) {
        var rank = el.getAttribute("data-alt-breakeven");
        var r = byRank[rank];
        if (!r) return;
        if (p1 !== null && p1 > 0) {
          var be0 = Math.floor((p1 * r.score) / r1.score);
          el.textContent = " → 1위 " + formatWon(p1) + "원이면 " + formatWon(be0) + "원 이하";
        } else {
          el.textContent = "";
        }
      });

      if (!hasAny) {
        if (emptyEl) emptyEl.hidden = false;
        if (staticEl) staticEl.hidden = false;
        if (outputEl) outputEl.hidden = true;
        setSavedNote(prices);
        return;
      }
      if (emptyEl) emptyEl.hidden = true;
      if (staticEl) staticEl.hidden = true;
      if (outputEl) outputEl.hidden = false;

      if (beWrap && beEl) {
        clearKids(beEl);
        if (p1 !== null && p1 > 0) {
          beWrap.hidden = false;
          [2, 3, 4, 5].forEach(function (rank) {
            var r = byRank[rank];
            if (!r) return;
            var be = Math.floor((p1 * r.score) / r1.score);
            var li = document.createElement("li");
            var who = document.createElement("span");
            who.className = "be-who";
            who.textContent = rank + "위 " + r.name;
            var small = document.createElement("small");
            small.textContent = "1위의 " + Math.round((r.score / r1.score) * 100) + "%";
            who.appendChild(small);
            var amt = document.createElement("span");
            amt.className = "be-amt";
            amt.textContent = formatWon(be) + "원 이하";
            var sub = document.createElement("small");
            sub.textContent = "이 가격이면 점수당 1위보다 저렴";
            amt.appendChild(sub);
            var pj = prices[String(rank)];
            if (pj !== null && pj > 0 && pj <= be) li.className = "is-hit";
            li.appendChild(who);
            li.appendChild(amt);
            beEl.appendChild(li);
          });
        } else {
          beWrap.hidden = true;
        }
      }

      if (verdictEl) {
        verdictEl.className = "pr-verdict";
        clearKids(verdictEl);
        var tag = document.createElement("span");
        tag.className = "tagline";

        if (p1 === null) {
          tag.textContent = "1위 가격 입력 대기";
          verdictEl.appendChild(tag);
          verdictEl.appendChild(document.createTextNode("1위 가격을 넣어야 비교가 됩니다"));
          var sm0 = document.createElement("small");
          sm0.textContent = "2~5위 가격만으로는 1위와 견줄 수 없습니다. 위 입력란의 1위 가격을 채워 주세요.";
          verdictEl.appendChild(sm0);
        } else {
          var rows = DATA.rankings
            .filter(function (r) {
              return prices[String(r.rank)] !== null;
            })
            .map(function (r) {
              var p = prices[String(r.rank)];
              var w = p === 0 ? 0 : p / r.score;
              return { rank: r.rank, name: r.name, score: r.score, price: p, w: w };
            })
            .sort(function (a, b) {
              if (a.w !== b.w) return a.w - b.w;
              return a.rank - b.rank;
            });
          var w1 = p1 === 0 ? 0 : p1 / r1.score;
          var best = rows[0];
          var second = rows[1];

          if (!hasChallenger || rows.length < 2) {
            verdictEl.className = "pr-verdict pr-verdict--neutral";
            tag.textContent = "1위 단독 입력";
            verdictEl.appendChild(tag);
            verdictEl.appendChild(
              document.createTextNode("1위 " + r1.name + " " + formatWon(p1) + "원 → 점수 1점당 " + wpsText(r1.score, p1))
            );
            var sm1 = document.createElement("small");
            sm1.textContent =
              "아래 손익분기 목록에서 2~5위가 ‘이 가격 이하’일 때 점수당 가격이 1위보다 낮아집니다. 후보 가격을 넣으면 가성비 순위까지 계산합니다.";
            verdictEl.appendChild(sm1);
            if (rankWrap) rankWrap.hidden = true;
          } else if (best.rank !== 1) {
            verdictEl.className = "pr-verdict pr-verdict--reversal";
            tag.textContent = "가성비 역전";
            verdictEl.appendChild(tag);
            verdictEl.appendChild(document.createTextNode(best.rank === 1 ? "" : best.name + " 쪽이 더 쌉니다"));
            var multiple = w1 === 0 ? null : (w1 / best.w).toFixed(1);
            var sm2 = document.createElement("small");
            sm2.textContent =
              "점수 1점당 " +
              wpsText(best.score, best.price) +
              " vs 1위 " +
              wpsText(r1.score, p1) +
              (multiple && isFinite(multiple) ? " · 같은 점수를 " + multiple + "배 더 싸게 삽니다." : ".");
            verdictEl.appendChild(sm2);
          } else {
            verdictEl.className = "pr-verdict pr-verdict--keep";
            tag.textContent = "1위 유지";
            verdictEl.appendChild(tag);
            verdictEl.appendChild(document.createTextNode("지금 가격으로는 1위가 가장 쌉니다"));
            var sm3 = document.createElement("small");
            sm3.textContent =
              "점수 1점당 " +
              wpsText(r1.score, p1) +
              (second ? " · 가장 가까운 후보 " + second.name + "는 " + wpsText(second.score, second.price) : "") +
              ".";
            verdictEl.appendChild(sm3);
          }

          if (rankWrap && rankEl) {
            clearKids(rankEl);
            if (rows.length >= 2) {
              rankWrap.hidden = false;
              rows.forEach(function (row, i) {
                var li = document.createElement("li");
                if (i === 0) li.className = "is-best";
                var no = document.createElement("span");
                no.className = "vr-no";
                no.textContent = String(i + 1);
                var nm = document.createElement("span");
                nm.className = "vr-name";
                nm.textContent = row.name;
                var smN = document.createElement("small");
                smN.textContent = row.rank + "위 · " + formatWon(row.price) + "원 · 점수 " + row.score.toFixed(2);
                nm.appendChild(smN);
                var wps = document.createElement("span");
                wps.className = "vr-wps";
                wps.textContent = wpsText(row.score, row.price) + " /점";
                li.appendChild(no);
                li.appendChild(nm);
                li.appendChild(wps);
                rankEl.appendChild(li);
              });
            } else {
              rankWrap.hidden = true;
            }
          }
        }
      }
      setSavedNote(prices);
    }

    function syncInputs(prices) {
      inputs.forEach(function (inp) {
        var k = inp.getAttribute("data-price");
        var v = prices[k];
        if (v === null || v === undefined) inp.value = "";
        else inp.value = formatWon(v);
      });
    }

    function applyPrices(prices, writeUrl) {
      syncInputs(prices);
      var normal = {};
      ["1", "2", "3", "4", "5"].forEach(function (k) {
        normal[k] = prices[k] === undefined ? null : prices[k];
      });
      saveLocal(normal);
      if (writeUrl) writeQuery(normal);
      render();
    }

    inputs.forEach(function (inp) {
      inp.addEventListener("input", function () {
        var raw = inp.value.replace(/[^0-9]/g, "");
        if (raw.length > 9) raw = raw.slice(0, 9);
        inp.value = raw ? nf.format(parseInt(raw, 10)) : "";
        var prices = readPrices();
        saveLocal(prices);
        writeQuery(prices);
        render();
      });
      inp.addEventListener("blur", function () {
        var n = toNum(inp.value);
        inp.value = n === null ? "" : formatWon(n);
      });
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          inp.blur();
        }
      });
    });

    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        var empty = { "1": null, "2": null, "3": null, "4": null, "5": null };
        applyPrices(empty, true);
        if (inputs[0]) inputs[0].focus();
      });
    }

    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var prices = readPrices();
        var lines = [];
        lines.push("[" + DATA.name + "] AI 1위 거품 판독 — GenRank.com " + DATA.weekLabel + " 측정");
        lines.push("1위 " + r1.name + " (점수 " + r1.score.toFixed(2) + ") · 판정: " + (DATA.verdict || ""));
        var v = verdictTextOf(verdictEl);
        if (v) lines.push(v);
        DATA.rankings.forEach(function (r) {
          var p = prices[String(r.rank)];
          if (p !== null) lines.push(r.rank + "위 " + r.name + " " + formatWon(p) + "원 → 점수 1점당 " + wpsText(r.score, p));
        });
        lines.push("출처: GenRank.com");
        copyText(lines.join("\n"), function (ok) {
          setNote(copyNote, ok ? "판독 요약을 복사했습니다." : "복사가 막혔습니다. 직접 선택해 복사해 주세요.", 2600);
        });
      });
    }

    if (saveRecBtn) {
      saveRecBtn.addEventListener("click", function () {
        var prices = readPrices();
        var any = Object.keys(prices).some(function (k) {
          return prices[k] !== null;
        });
        if (!any) {
          setNote(copyNote, "가격을 먼저 넣어 주세요.", 2600);
          return;
        }
        var v = verdictTextOf(verdictEl);
        var tone = "single";
        if (verdictEl && verdictEl.className.indexOf("reversal") >= 0) tone = "reversal";
        else if (verdictEl && verdictEl.className.indexOf("keep") >= 0) tone = "keep";
        var names2 = {};
        (DATA.rankings || []).forEach(function (r) {
          names2[String(r.rank)] = r.name;
        });
        var ok = saveRecord({
          id: "r" + Date.now() + "-" + Math.floor(Math.random() * 1000),
          ts: Date.now(),
          cat: DATA.key,
          catName: DATA.name,
          href: "../" + "c/" + DATA.key + "/index.html",
          unit: DATA.priceUnit || "가격",
          names: names2,
          prices: { "1": prices["1"], "2": prices["2"], "3": prices["3"], "4": prices["4"], "5": prices["5"] },
          verdict: v,
          tone: tone,
        });
        setNote(copyNote, ok ? "내 판독 기록에 저장했습니다 (총 " + getRecords().length + "건 · 홈의 ‘내 판독 기록’에서 볼 수 있습니다)." : "저장소에 저장하지 못했습니다.", 3600);
      });
    }

    var initial = { "1": null, "2": null, "3": null, "4": null, "5": null };
    try {
      var params = new URLSearchParams(window.location.search);
      var fromUrl = false;
      ["1", "2", "3", "4", "5"].forEach(function (k) {
        if (params.has("p" + k)) {
          fromUrl = true;
          initial[k] = toNum(params.get("p" + k));
        }
      });
      if (!fromUrl) {
        var stored = loadLocal();
        if (stored) {
          ["1", "2", "3", "4", "5"].forEach(function (k) {
            if (stored[k] !== undefined && stored[k] !== null) initial[k] = toNum(stored[k]);
          });
        }
      }
    } catch (e) {
      /* 무시 */
    }
    applyPrices(initial, false);
  })();
})();
