/* 国家队 · 宽基ETF份额全景 — interactions and charts (vanilla + ECharts) */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.remove("no-js");
  root.classList.add("js");

  var D = window.NT_DATA;
  if (!D || !Array.isArray(D.categories) || !Array.isArray(D.dates)) {
    if (window.console) console.error("NT_DATA is missing or incomplete.");
    return;
  }

  var MINUS = "\u2212";
  var UP = "#a95035";
  var DOWN = "#1f6e75";

  /* Half-up rounding for display. Raw shares are reported to 0.0001 亿份, so
     values such as 741.265 sit exactly on a two-decimal rounding boundary;
     binary floating point can otherwise render them as 741.26. */
  function roundForDisplay(value, digits) {
    var d = typeof digits === "number" ? digits : 2;
    var n = Number(value);
    if (!isFinite(n)) return n;
    var factor = Math.pow(10, d);
    var abs = Number(Math.abs(n).toFixed(10));
    var scaled = Number((abs * factor).toFixed(8));
    var rounded = Math.floor(scaled + 0.5) / factor;
    return n < 0 ? -rounded : rounded;
  }
  function fmt(value, digits) {
    var d = typeof digits === "number" ? digits : 2;
    return roundForDisplay(value, d).toLocaleString("en-US", {
      minimumFractionDigits: d, maximumFractionDigits: d
    });
  }
  function signed(value, digits, suffix) {
    var d = typeof digits === "number" ? digits : 2;
    var suffixText = suffix || "";
    if (Math.abs(value) < 0.5 * Math.pow(10, -d)) return "0." + (d ? new Array(d + 1).join("0") : "") + suffixText;
    return (value > 0 ? "+" : MINUS) + fmt(Math.abs(value), d) + suffixText;
  }
  function dirClass(value) {
    return value > 0 ? "v-up" : (value < 0 ? "v-down" : "v-flat");
  }
  function dirColor(value) {
    return value > 0 ? UP : (value < 0 ? DOWN : "#6f7a79");
  }
  function isoShort(iso) {
    return iso.replace(/-/g, ".");
  }
  function shiftMonths(ymd, delta) {
    var y = parseInt(ymd.slice(0, 4), 10);
    var m = parseInt(ymd.slice(4, 6), 10) - 1 + delta;
    var d = parseInt(ymd.slice(6, 8), 10);
    var lastDay = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    if (d > lastDay) d = lastDay;
    var dt = new Date(Date.UTC(y, m, d));
    return dt.getUTCFullYear() + String(dt.getUTCMonth() + 1).padStart(2, "0") + String(dt.getUTCDate()).padStart(2, "0");
  }
  function hexToRgba(hex, alpha) {
    var h = hex.replace("#", "");
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    var n = parseInt(h, 16);
    return "rgba(" + ((n >> 16) & 255) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + alpha + ")";
  }

  var charts = [];
  var hasECharts = typeof window.echarts !== "undefined";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------------------------------------------------------------
     01 · Six small multiples
     --------------------------------------------------------------------- */
  var RANGE_LABELS = {
    "20d": { label: "近20日", note: "近20个交易日" },
    "6m": { label: "近半年", note: "近半年" },
    "ytd": { label: "今年以来", note: "今年以来" },
    "1y": { label: "近1年", note: "近1年" },
    "all": { label: "全部", note: "成立以来" }
  };

  function rangeTarget(rangeId) {
    if (rangeId === "20d") return D.summary.base20;
    if (rangeId === "ytd") return D.summary.ytdBase;
    if (rangeId === "6m") return shiftMonths(D.asOf, -6);
    if (rangeId === "1y") return shiftMonths(D.asOf, -12);
    return D.range[0];
  }
  function baselineIndex(rangeId) {
    var target = rangeTarget(rangeId);
    for (var i = D.dates.length - 1; i >= 0; i -= 1) {
      if (D.dates[i].replace(/-/g, "") <= target) return i;
    }
    return 0;
  }

  var tapeCharts = {};
  var tapeCards = Array.prototype.slice.call(document.querySelectorAll("[data-tape]"));
  var rangeNote = document.getElementById("rangeNote");

  function tooltipCard(cat, iso, value, prevValue) {
    var html = '<div class="tt-card">';
    html += '<div class="tt-year">' + isoShort(iso) + '<span>' + cat.name + "</span></div>";
    html += '<div class="tt-row"><i style="background:' + cat.color + '"></i>总份额<strong>' + fmt(value, 2) + " 亿份</strong></div>";
    if (typeof prevValue === "number") {
      var delta = value - prevValue;
      var pct = prevValue ? delta / prevValue * 100 : 0;
      html += '<div class="tt-row"><i style="background:' + dirColor(delta) + '"></i>较上一交易日<strong>' + signed(delta, 2) + " / " + signed(pct, 2, "%") + "</strong></div>";
    }
    html += '<div class="tt-note">交易所披露的 ETF 总份额。份额变化是净申购/赎回的结果。</div></div>';
    return html;
  }

  function buildTapeOption(cat, startIdx) {
    var values = cat.values.slice(startIdx);
    var dates = D.dates.slice(startIdx);
    var lastIdx = dates.length - 1;
    var gradient = new echarts.graphic.LinearGradient(0, 0, 0, 1, [
      { offset: 0, color: hexToRgba(cat.color, 0.24) },
      { offset: 1, color: hexToRgba(cat.color, 0.012) }
    ]);
    return {
      animation: !reduceMotion,
      animationDuration: 680,
      animationDurationUpdate: 420,
      animationEasingUpdate: "cubicOut",
      textStyle: { fontFamily: '"Noto Sans SC", "Microsoft YaHei", sans-serif' },
      grid: { left: 42, right: 12, top: 18, bottom: 25 },
      tooltip: {
        trigger: "axis",
        confine: true,
        backgroundColor: "#0b2633",
        borderColor: "rgba(234,200,141,.25)",
        borderWidth: 1,
        padding: 0,
        transitionDuration: 0.12,
        extraCssText: "border-radius:12px;overflow:hidden;box-shadow:0 18px 34px -14px rgba(8,30,40,.55);",
        axisPointer: { type: "line", lineStyle: { color: hexToRgba(cat.color, 0.55), width: 1, type: "dashed" } },
        formatter: function (params) {
          var p = Array.isArray(params) ? params[0] : params;
          if (!p) return "";
          var idx = p.dataIndex;
          return tooltipCard(cat, p.axisValue, p.value, idx > 0 ? values[idx - 1] : null);
        }
      },
      xAxis: {
        type: "category",
        data: dates,
        boundaryGap: false,
        axisLine: { show: true, lineStyle: { color: "rgba(19,44,55,.12)" } },
        axisTick: { show: false },
        axisLabel: {
          interval: 0,
          color: "#989b92",
          fontSize: 9.5,
          margin: 10,
          formatter: function (value, index) {
            if (index === 0) return isoShort(value).slice(5);
            if (index === lastIdx) return isoShort(value).slice(5);
            if (lastIdx > 8 && index === Math.round(lastIdx / 2)) return isoShort(value).slice(5);
            return "";
          }
        }
      },
      yAxis: {
        type: "value",
        scale: true,
        splitNumber: 3,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: "#a0a197",
          fontSize: 9.5,
          margin: 8,
          formatter: function (v) {
            if (Math.abs(v) >= 10000) return fmt(v / 10000, 1) + "万";
            return fmt(v, 0);
          }
        },
        splitLine: { lineStyle: { color: "rgba(19,44,55,.08)", type: "dashed" } }
      },
      series: [{
        name: cat.name + "总份额",
        type: "line",
        data: values,
        smooth: 0.24,
        showSymbol: false,
        symbol: "circle",
        symbolSize: 6,
        lineStyle: { color: cat.color, width: 2.3 },
        itemStyle: { color: cat.color, borderColor: "#fffdf8", borderWidth: 1.5 },
        areaStyle: { color: gradient },
        emphasis: { focus: "series", scale: 1.3 }
      }]
    };
  }

  if (hasECharts) {
    tapeCards.forEach(function (card) {
      var id = card.getAttribute("data-tape");
      var cat = D.categories.filter(function (c) { return c.id === id; })[0];
      var el = card.querySelector(".tape-chart");
      if (!cat || !el) return;
      var chart = echarts.init(el, null, { renderer: "svg" });
      tapeCharts[id] = chart;
      charts.push(chart);
    });
  }

  function applyRange(rangeId) {
    var cfg = RANGE_LABELS[rangeId] ? rangeId : "ytd";
    var startIdx = baselineIndex(cfg);
    var startDate = D.dates[startIdx];
    tapeCards.forEach(function (card) {
      var id = card.getAttribute("data-tape");
      var cat = D.categories.filter(function (c) { return c.id === id; })[0];
      if (!cat) return;
      var first = cat.values[startIdx];
      var last = cat.values[cat.values.length - 1];
      var delta = last - first;
      var pct = first ? delta / first * 100 : 0;
      var badge = card.querySelector("[data-tape-badge]");
      var deltaEl = card.querySelector("[data-tape-delta]");
      if (badge) {
        badge.textContent = signed(pct, 2, "%");
        badge.className = "tape-badge " + dirClass(pct);
      }
      if (deltaEl) deltaEl.textContent = "区间 " + signed(delta, 2) + " 亿份";
      var chartEl = card.querySelector(".tape-chart");
      if (chartEl) chartEl.setAttribute("aria-label", cat.name + "ETF份额走势，" + RANGE_LABELS[cfg].label + " " + signed(pct, 2, "%"));
      var chart = tapeCharts[id];
      if (chart) chart.setOption(buildTapeOption(cat, startIdx), true);
    });
    if (rangeNote) rangeNote.textContent = RANGE_LABELS[cfg].note + " · 对比 " + isoShort(startDate);
    var buttons = document.querySelectorAll("#rangeToggle button");
    Array.prototype.forEach.call(buttons, function (b) {
      var on = b.getAttribute("data-range") === cfg;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.body.setAttribute("data-range", cfg);
  }

  var rangeButtons = document.querySelectorAll("#rangeToggle button");
  Array.prototype.forEach.call(rangeButtons, function (btn) {
    btn.addEventListener("click", function () { applyRange(btn.getAttribute("data-range")); });
  });

  /* ---------------------------------------------------------------------
     02 · Composition donut
     --------------------------------------------------------------------- */
  var mixChart = null;
  var mixBasis = "latest";
  var donutTotal = document.getElementById("donutTotal");
  var donutKicker = document.getElementById("donutKicker");
  var donutAsOf = document.getElementById("donutAsOf");
  var mixCaption = document.getElementById("mixCaption");
  var mixEl = document.getElementById("mixChart");
  var mixToggle = document.getElementById("mixToggle");
  var growthIds = ["star50", "chinext"];
  var coreIds = ["sse50", "csi300"];

  function mixSnapshot(basis) {
    var isLatest = basis !== "base";
    var values = D.categories.map(function (c) { return isLatest ? c.latest : c.ytdBase; });
    var total = values.reduce(function (a, b) { return a + b; }, 0);
    var weights = {};
    D.categories.forEach(function (c, i) { weights[c.id] = values[i] / total * 100; });
    return { values: values, total: total, weights: weights };
  }
  function sumWeights(snapshot, ids) {
    return ids.reduce(function (acc, id) { return acc + snapshot.weights[id]; }, 0);
  }

  function updateMixCaption(basis) {
    if (!mixCaption) return;
    var cur = mixSnapshot(basis);
    var growth = sumWeights(cur, growthIds);
    var core = sumWeights(cur, coreIds);
    if (basis === "base") {
      mixCaption.innerHTML = '<span class="legend-dot" style="--dot:#607ba4;display:inline-block;margin-right:6px;vertical-align:1px"></span>年初：科创50 + 创业板合计 <strong>' + fmt(growth) + '%</strong>，上证50 + 沪深300合计 <strong>' + fmt(core) + '%</strong>';
    } else {
      var first = mixSnapshot("base");
      var diff = growth - sumWeights(first, growthIds);
      mixCaption.innerHTML = '<span class="legend-dot" style="--dot:#607ba4;display:inline-block;margin-right:6px;vertical-align:1px"></span>科创50 + 创业板合计 <strong>' + fmt(growth) + '%</strong>，较年初提高 <strong>' + signed(diff, 2) + ' 个百分点</strong>';
    }
  }

  function applyMix(basis) {
    var isLatest = basis !== "base";
    mixBasis = isLatest ? "latest" : "base";
    var snap = mixSnapshot(mixBasis);
    if (donutTotal) donutTotal.textContent = fmt(snap.total);
    if (donutKicker) donutKicker.textContent = isLatest ? "六类合计 · 亿份" : "2025年末 · 亿份";
    if (donutAsOf) donutAsOf.textContent = isLatest ? "FY 2026 · 12.31" : "FY 2025 · 12.31";
    D.categories.forEach(function (c) {
      var weightEl = document.querySelector('[data-mix-weight="' + c.id + '"]');
      var subEl = document.querySelector('[data-mix-sub="' + c.id + '"]');
      if (weightEl) weightEl.textContent = fmt(snap.weights[c.id]) + "%";
      if (subEl) subEl.textContent = isLatest ? "年内 " + signed(c.ytdPct, 2, "%") : "年初份额 " + fmt(c.ytdBase) + " 亿份";
    });
    updateMixCaption(mixBasis);
    if (mixChart) {
      mixChart.setOption({
        tooltip: {
          show: true,
          backgroundColor: "#0b2633",
          borderColor: "rgba(234,200,141,.25)",
          borderWidth: 1,
          padding: 0,
          extraCssText: "border-radius:12px;overflow:hidden;box-shadow:0 18px 34px -14px rgba(8,30,40,.55);"
        },
        series: [{
          data: D.categories.map(function (c, i) {
            return { name: c.name, value: snap.values[i], itemStyle: { color: c.color } };
          })
        }]
      });
    }
    if (mixEl) mixEl.setAttribute("aria-label", "六类宽基ETF份额构成环形图，" + (isLatest ? "截至2026年12月31日" : "2025年末") + "，科创50占" + fmt(snap.weights.star50) + "%，创业板占" + fmt(snap.weights.chinext) + "%");
    var buttons = document.querySelectorAll("#mixToggle button");
    Array.prototype.forEach.call(buttons, function (b) {
      var on = b.getAttribute("data-basis") === mixBasis;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  if (hasECharts && mixEl) {
    mixChart = echarts.init(mixEl, null, { renderer: "svg" });
    charts.push(mixChart);
    mixChart.setOption({
      animation: !reduceMotion,
      animationDuration: 700,
      tooltip: {
        trigger: "item",
        confine: true,
        formatter: function (p) {
          return '<div class="tt-card"><div class="tt-row"><i style="background:' + p.color + '"></i>' + p.name + "<strong>" + fmt(p.percent) + "%</strong></div>" + '<div class="tt-note">' + fmt(p.value) + " 亿份 · 总份额的占比</div></div>";
        }
      },
      series: [{
        type: "pie",
        radius: ["67%", "88%"],
        center: ["50%", "50%"],
        startAngle: 96,
        avoidLabelOverlap: false,
        padAngle: 1.4,
        itemStyle: { borderRadius: 5, borderColor: "#fffdf8", borderWidth: 2 },
        label: { show: false },
        labelLine: { show: false },
        emphasis: { scale: true, scaleSize: 4 },
        data: D.categories.map(function (c) { return { name: c.name, value: c.latest, itemStyle: { color: c.color } }; })
      }]
    });
    if (mixToggle) {
      mixToggle.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("button[data-basis]") : null;
        if (btn) applyMix(btn.getAttribute("data-basis"));
      });
    }
  }

  /* ---------------------------------------------------------------------
     Reveal on scroll + responsive
     --------------------------------------------------------------------- */
  var revealEls = Array.prototype.slice.call(document.querySelectorAll(".reveal"));
  if (reduceMotion || !("IntersectionObserver" in window)) {
    revealEls.forEach(function (el) { el.classList.add("is-visible"); });
  } else {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08, rootMargin: "0px 0px -24px 0px" });
    revealEls.forEach(function (el) { observer.observe(el); });
  }

  var resizeTimer = null;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      charts.forEach(function (c) { try { c.resize(); } catch (e) {} });
    }, 120);
  });
  window.addEventListener("load", function () {
    setTimeout(function () { charts.forEach(function (c) { try { c.resize(); } catch (e) {} }); }, 80);
  });

  /* ---------------------------------------------------------------------
     Share / copy link
     --------------------------------------------------------------------- */
  var toast = document.getElementById("toast");
  var toastTimer = null;
  function showToast(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove("show"); }, 2400);
  }
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand("copy");
        document.body.removeChild(ta);
        if (ok) resolve(); else reject(new Error("copy command failed"));
      } catch (e) { reject(e); }
    });
  }
  function publicUrl() {
    var canonical = document.querySelector('link[rel="canonical"]');
    if (location.protocol === "http:" || location.protocol === "https:") {
      return location.origin + location.pathname;
    }
    return canonical ? canonical.href : location.href;
  }
  Array.prototype.forEach.call(document.querySelectorAll("[data-copy-link]"), function (btn) {
    btn.addEventListener("click", function () {
      copyText(publicUrl()).then(function () {
        showToast("链接已复制，可以直接分享了");
      }).catch(function () {
        showToast("复制失败，请手动复制地址栏链接");
      });
    });
  });

  /* ---------------------------------------------------------------------
     Boot
     --------------------------------------------------------------------- */
  if (hasECharts) {
    applyRange("ytd");
    applyMix("latest");
  } else {
    // Static content is complete without ECharts; keep the controls useful.
    Array.prototype.forEach.call(rangeButtons, function (btn) {
      btn.addEventListener("click", function () {
        Array.prototype.forEach.call(rangeButtons, function (b) {
          b.classList.toggle("is-active", b === btn);
          b.setAttribute("aria-pressed", b === btn ? "true" : "false");
        });
        if (rangeNote) rangeNote.textContent = RANGE_LABELS[btn.getAttribute("data-range")].note + " · 图表引擎未加载";
      });
    });
    if (mixToggle) {
      mixToggle.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("button[data-basis]") : null;
        if (btn) applyMix(btn.getAttribute("data-basis"));
      });
    }
  }
  window.__NT_READY__ = true;
})();
