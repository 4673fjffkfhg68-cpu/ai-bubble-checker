/* 장바구니 AI 거품 판독기 — 가격 대조 계산 (정적 페이지 위에서 동작, 외부 요청 없음) */
(function () {
  "use strict";

  var dataEl = document.getElementById("verdict-data");
  if (!dataEl) return;
  var DATA;
  try {
    DATA = JSON.parse(dataEl.textContent);
  } catch (e) {
    return;
  }
  if (!DATA || !DATA.rankings || !DATA.rankings.length) return;

  var STORE_KEY = "bubble-checker:prices:" + DATA.key;
  var nf = new Intl.NumberFormat("ko-KR");
  var inputs = Array.prototype.slice.call(document.querySelectorAll("input[data-price]"));
  if (!inputs.length) return;

  var emptyEl = document.getElementById("price-empty");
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

  var byRank = {};
  DATA.rankings.forEach(function (r) {
    byRank[r.rank] = r;
  });
  var r1 = byRank[1];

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

  function clearKids(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function wpsText(score, price) {
    if (price === 0) return "0원";
    var w = price / score;
    if (w < 10) return (Math.round(w * 10) / 10).toFixed(1) + "원";
    return nf.format(Math.round(w)) + "원";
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

    // ── 대안 섹션의 손익분기 금액 ──
    Array.prototype.forEach.call(document.querySelectorAll("[data-alt-breakeven]"), function (el) {
      var rank = el.getAttribute("data-alt-breakeven");
      var r = byRank[rank];
      if (!r) return;
      if (p1 !== null && p1 > 0) {
        var be = Math.floor((p1 * r.score) / r1.score);
        el.textContent = " → 1위 " + formatWon(p1) + "원이면 " + formatWon(be) + "원 이하";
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

    // ── 손익분기 목록 ──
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
          // 실제 입력된 가격이 손익분기 이하인지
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

    // ── 한 줄 판정 ──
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
        // 입력된 후보들의 점수 1점당 가격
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
            document.createTextNode(
              "1위 " + r1.name + " " + formatWon(p1) + "원 → 점수 1점당 " + wpsText(r1.score, p1)
            )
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
          verdictEl.appendChild(
            document.createTextNode(best.rank === 1 ? "" : best.name + " 쪽이 더 쌉니다")
          );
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

        // ── 가성비 순위 ──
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
      var v = verdictEl ? verdictEl.textContent.replace(/\s+/g, " ").trim() : "";
      if (v) lines.push(v);
      DATA.rankings.forEach(function (r) {
        var p = prices[String(r.rank)];
        if (p !== null) lines.push(r.rank + "위 " + r.name + " " + formatWon(p) + "원 → 점수 1점당 " + wpsText(r.score, p));
      });
      lines.push("출처: GenRank.com");
      var text = lines.join("\n");
      function done(ok) {
        if (copyNote) {
          copyNote.textContent = ok ? "판독 요약을 복사했습니다." : "복사가 막혔습니다. 직접 선택해 복사해 주세요.";
          window.setTimeout(function () {
            copyNote.textContent = "";
          }, 2600);
        }
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(
          function () {
            done(true);
          },
          function () {
            done(fallbackCopy(text));
          }
        );
      } else {
        done(fallbackCopy(text));
      }
    });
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

  // 초기화: URL 파라미터 → localStorage 순으로 불러오기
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
