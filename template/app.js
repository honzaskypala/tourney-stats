/* Tourney stats – offline dashboard. Data: window.TOURNEY_DATA (data.js), texts: window.I18N (i18n.js). */
(function () {
  "use strict";
  const D = window.TOURNEY_DATA;
  const E = D.events, R = D.results, M = D.meta;
  const { t, plural, S, nameIndex: NI } = window.I18N;
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  // Colours come from CSS custom properties, so they follow the light/dark OS setting.
  const C = {};
  function readColors() {
    Object.assign(C, {
      ink: css("--ink"), ink2: css("--ink-2"), muted: css("--muted"), edge: css("--panel-edge"), panel: css("--panel"),
      cat: ["--c1", "--c2", "--c3", "--c4", "--c5"].map(css), other: css("--other"), accent: css("--accent"),
      tooltipBg: css("--tooltip-bg"), grid: css("--grid-line"), glow: +css("--glow") || 0, gold: css("--c-gold"),
    });
  }
  readColors();
  // Continents are always stacked in this order, and the colours were validated (normal vision and
  // colour blindness, light and dark mode) for the neighbours in it: green, blue, red, purple, gold.
  const CONT_ORDER = ["EU", "NA", "SA", "AS", "OC"];
  const contColor = (k) => ({ EU: C.cat[0], NA: C.cat[1], SA: C.cat[4], AS: C.cat[3], OC: C.gold })[k] || C.other;
  const FL_KEY = M.factionLabel || "Faction";
  const FL = (S.factionSingular || {})[FL_KEY] || FL_KEY;
  const FLP = S.factionPlural[FL_KEY] || FL_KEY;
  const nf = new Intl.NumberFormat(S.locale);
  const nf1 = new Intl.NumberFormat(S.locale, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // ------------------------------------------------------------------ state
  const state = { view: "overview", cont: null, country: null, faction: null, minN: 10, sort: "wr", search: "",
    period: null, formatOnly: false, gtOnly: false, legal: "all", tileFaction: "best", mapPerCapita: false, nemWarband: null, nemDeck: null, nemMin: 5, nemSort: "n", trendMin: M.trendMin || 10 };
  function readHash() {
    const h = new URLSearchParams(location.hash.slice(1));
    state.view = h.get("v") || "overview";
    state.cont = h.get("c") || null;
    state.country = h.get("k") || null;
    state.faction = h.has("f") ? +h.get("f") : null;
    // no "p" = the default period; "All" is then written as p=all
    state.period = h.get("p") === "all" ? null : PERIODS.includes(h.get("p")) ? h.get("p") : DEFAULT_PERIOD;
    state.formatOnly = ONLY_FMT >= 0 && h.get("n") === "1";
    state.gtOnly = HAS_GT && h.get("g") === "1";
    state.legal = LEGAL && ["legal", "legacy"].includes(h.get("l")) ? h.get("l") : "all";
    state.nemWarband = h.has("nw") ? +h.get("nw") : null;
    state.nemDeck = h.has("nd") ? +h.get("nd") : null;
  }
  function writeHash() {
    const h = new URLSearchParams();
    if (state.view !== "overview") h.set("v", state.view);
    if (state.cont) h.set("c", state.cont);
    if (state.country) h.set("k", state.country);
    if (state.faction !== null) h.set("f", state.faction);
    if (state.period !== DEFAULT_PERIOD) h.set("p", state.period || "all");
    if (state.formatOnly) h.set("n", "1");
    if (state.gtOnly) h.set("g", "1");
    if (state.legal !== "all") h.set("l", state.legal);
    if (state.nemWarband !== null) h.set("nw", state.nemWarband);
    if (state.nemDeck !== null) h.set("nd", state.nemDeck);
    history.replaceState(null, "", "#" + h.toString());
  }

  // ------------------------------------------------------------------ data
  const contOf = (iso) => (D.countries[iso] || [0, 0, "XX"])[2];
  const countryName = (iso) => (D.countries[iso] ? D.countries[iso][NI] : iso);
  const contName = (k) => (D.continents[k] ? D.continents[k][NI] : k);
  // the reader's local date (toISOString would give the UTC date: yesterday just after midnight in Europe)
  const today = ((d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`)(new Date());
  const ALL_MONTHS = (() => {
    const out = [];
    let [y, m] = M.start.slice(0, 7).split("-").map(Number);
    const last = (M.end < today ? M.end : today).slice(0, 7);
    for (;;) {
      const k = `${y}-${String(m).padStart(2, "0")}`;
      if (k > last) break;
      out.push(k);
      if (++m > 12) { m = 1; y++; }
    }
    return out;
  })();
  // time periods: the newest calendar year (only when the data spans at least two years), the last
  // 1 / 3 / 6 months rolling back from the newest event in the data (27 Oct → 27 Sep, across years; only
  // when shorter than the whole data) and older years
  const YEARS = [...new Set(ALL_MONTHS.map((k) => k.slice(0, 4)))];
  const NEWEST_YEAR = YEARS.length > 1 ? YEARS[YEARS.length - 1] : null;
  const OLDER_YEARS = YEARS.slice(0, -1).reverse();
  // the newest event minus n months; a day missing in that month becomes its last day (31 Mar − 1 month = 28/29 Feb)
  const LATEST = E.date.reduce((a, b) => (b > a ? b : a), M.start);
  const monthsBack = (n) => {
    const [y, m, d] = LATEST.split("-").map(Number);
    const t = new Date(Date.UTC(y, m - 1 - n, 1));
    const last = new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate();
    return `${t.getUTCFullYear()}-${String(t.getUTCMonth() + 1).padStart(2, "0")}-${String(Math.min(d, last)).padStart(2, "0")}`;
  };
  // which ones per game (M.rolling, generate.ROLLING_MONTHS: none or fewer where the meta changes rarely)
  // Underworlds (M.newsDate, wu_news.py): last 1 / 3 / 6 months only when news came out less than 3 / 6 / 12
  // months before the newest event (agreed with the user)
  const NEWS_MONTHS = { 1: 3, 3: 6, 6: 12 };
  const LAST_N = (M.rolling || [1, 3, 6]).filter((n) => monthsBack(n) > M.start
    && (!M.newsDate || M.newsDate > monthsBack(NEWS_MONTHS[n])));
  // the newest month when the data ends before its last day (the end of the period, the generation day or today)
  const DATA_END = [M.end, (M.generated || M.end).slice(0, 10), today].sort()[0];
  const monthEnd = (k) => new Date(Date.UTC(+k.slice(0, 4), +k.slice(5, 7), 0)).toISOString().slice(0, 10);
  const OPEN_MONTH = ALL_MONTHS.length && monthEnd(ALL_MONTHS[ALL_MONTHS.length - 1]) > DATA_END ? ALL_MONTHS[ALL_MONTHS.length - 1] : null;
  // a rolling period starts the day after "n months back", so it is exactly n months (1 – 31 Oct, not 30 Sep – 31 Oct)
  const dayAfter = (iso) => new Date(Date.parse(iso + "T00:00:00Z") + 864e5).toISOString().slice(0, 10);
  // the current edition (Warhammer Underworlds "2nd Edition" since Embergard, Kill Team "KT24" since Hivestorm):
  // M.edition, set only when the data has events before and since it, up to the newest event; it is the
  // default period, "All" has to be chosen
  const EDITION = M.edition && LATEST >= M.edition ? M.edition : null;
  // edition numbers: "4." in Czech ("4. edice"), "4th" in English ("4th Edition")
  const ordinal = (n) => (window.I18N.lang === "en"
    ? n + ({ one: "st", two: "nd", few: "rd" }[new Intl.PluralRules("en", { type: "ordinal" }).select(n)] || "th") : `${n}.`);
  const PERIODS = [...(EDITION ? ["e2"] : []), ...(NEWEST_YEAR ? YEARS : []), ...LAST_N.map((n) => `${n}m`)];
  const DEFAULT_PERIOD = EDITION ? "e2" : null;
  // first and last day of a period (null = everything)
  const periodRange = (p) => !p ? null : p === "e2" ? [EDITION, LATEST] : p.endsWith("m") ? [dayAfter(monthsBack(parseInt(p, 10))), LATEST] : [`${p}-01-01`, `${p}-12-31`];
  // the period of the same length just before (winners & losers); null = nothing to compare with
  const prevRange = (p) => {
    if (!p || p === "e2") return null;
    if (p.endsWith("m")) {
      const n = parseInt(p, 10), r = [dayAfter(monthsBack(2 * n)), monthsBack(n)];
      return r[0] >= M.start ? r : null;
    }
    const y = String(+p - 1);
    return YEARS.includes(y) ? [`${y}-01-01`, `${y}-12-31`] : null;
  };
  // months shown in the charts: every month the period touches (a rolling period starts mid-month)
  const periodMonths = (p) => { const r = periodRange(p); return r ? ALL_MONTHS.filter((k) => k >= r[0].slice(0, 7) && k <= r[1].slice(0, 7)) : ALL_MONTHS; };
  // length of the period in whole months for "N months" (a rolling period is exactly n months)
  const periodLength = () => (state.period && state.period.endsWith("m") ? parseInt(state.period, 10) : MONTHS.length);
  // the elapsed part of OPEN_MONTH (days up to DATA_END / days in the month): "avg per month" counts the open month only by
  // this fraction, so the average does not drop on the 1st and climb back up during the month (agreed with the user)
  const OPEN_FRACTION = OPEN_MONTH
    ? Math.max(0, Math.min(1, (DATA_END.slice(0, 7) === OPEN_MONTH ? +DATA_END.slice(8, 10) : 0) / +monthEnd(OPEN_MONTH).slice(8, 10)))
    : 1;
  // months for "avg per month": like periodLength, but an open newest month counts only by its elapsed fraction
  // (a rolling period already ends at the newest event, so it stays exactly n)
  const periodMonthsElapsed = () => (state.period && state.period.endsWith("m") ? parseInt(state.period, 10)
    : MONTHS.length - (OPEN_MONTH && MONTHS[MONTHS.length - 1] === OPEN_MONTH ? 1 - OPEN_FRACTION : 0));
  let MONTHS = ALL_MONTHS, RANGE = null;
  const monthLabel = (k) => `${S.months[+k.slice(5) - 1]} ${k.slice(2, 4)}`;

  function regionEvents(cont = state.cont, country = state.country, allTime = false) {
    const out = [];
    for (let i = 0; i < E.name.length; i++) {
      const iso = E.country[i];
      if (country && iso !== country) continue;
      if (cont && contOf(iso) !== cont) continue;
      if (state.period && !allTime && (E.date[i] < RANGE[0] || E.date[i] > RANGE[1])) continue;
      if (state.formatOnly && E.format[i] !== ONLY_FMT) continue;
      if (state.gtOnly && !E.gt[i]) continue;
      out.push(i);
    }
    return out;
  }
  // child regions of the current view: world → continents, continent → countries, country → none
  function childKey(i) {
    if (state.country) return null;
    return state.cont ? E.country[i] : contOf(E.country[i]);
  }
  function childName(k) { return state.cont ? countryName(k) : contName(k); }

  function summarize(idx) {
    let players = 0, withPlayers = 0;
    const sizes = [];
    for (const i of idx) if (E.players[i]) { players += E.players[i]; withPlayers++; sizes.push(E.players[i]); }
    sizes.sort((a, b) => a - b);
    return { events: idx.length, players, avg: withPlayers ? players / withPlayers : null,
      median: sizes.length ? sizes[Math.floor(sizes.length / 2)] : null, max: sizes.length ? sizes[sizes.length - 1] : null,
      countries: new Set(idx.map((i) => E.country[i])).size };
  }
  // the monthly average players per event is shown only for months with at least this many events
  // that have a player count; a month with 1-2 big events would otherwise make a spike. Games with very few
  // events (M.avgMinEvents, generate.FEW_EVENTS: Warcry, Blood Bowl) count every month with an event
  const AVG_MIN_EVENTS_PER_MONTH = M.avgMinEvents || 5;
  function byMonth(idx) {
    const ev = {}, pl = {}, plN = {};
    for (const i of idx) {
      const k = E.date[i].slice(0, 7);
      ev[k] = (ev[k] || 0) + 1;
      if (E.players[i]) { pl[k] = (pl[k] || 0) + E.players[i]; plN[k] = (plN[k] || 0) + 1; }
    }
    return {
      events: MONTHS.map((k) => ev[k] || 0),
      players: MONTHS.map((k) => pl[k] || 0),
      avg: MONTHS.map((k) => (plN[k] >= AVG_MIN_EVENTS_PER_MONTH ? +(pl[k] / plN[k]).toFixed(1) : null)),
    };
  }
  function movingAvg(arr, n = 3) {
    return arr.map((_, i) => (i < n - 1 ? null : +(arr.slice(i - n + 1, i + 1).reduce((a, b) => a + b, 0) / n).toFixed(2)));
  }
  function childRows(idx) {
    const g = new Map();
    for (const i of idx) {
      const k = childKey(i);
      const a = g.get(k) || { key: k, events: 0, players: 0, withP: 0 };
      a.events++;
      if (E.players[i]) { a.players += E.players[i]; a.withP++; }
      g.set(k, a);
    }
    return [...g.values()].map((a) => ({ ...a, name: childName(a.key), avg: a.withP ? a.players / a.withP : null }))
      .sort((a, b) => b.events - a.events);
  }

  // vsClassified (Kill Team, "Classified" switch): wins / draws / losses only from games against Classified teams
  function factionStats(idx, vsClassified = false) {
    const W = vsClassified ? R.wc : R.w, T = vsClassified ? R.tc : R.t, L = vsClassified ? R.lc : R.l;
    const inSet = new Uint8Array(E.name.length);
    for (const i of idx) inSet[i] = 1;
    const st = D.factions.map((name, f) => ({ f, name, n: 0, ev: new Set(), w: 0, l: 0, t: 0, pctSum: 0, pctN: 0, first: 0, second: 0, third: 0, top3: 0 }));
    let total = 0;
    for (let j = 0; j < R.e.length; j++) {
      if (!inSet[R.e[j]]) continue;
      const f = R.f[j];
      if (f < 0) continue;
      total++;
      const s = st[f];
      s.n++; s.ev.add(R.e[j]); s.w += W[j]; s.l += L[j]; s.t += T[j];
      const p = R.p[j], n = R.n[j];
      if (p && n >= 2) { s.pctSum += (100 * (n - p)) / (n - 1); s.pctN++; if (p === 1) s.first++; else if (p === 2) s.second++; else if (p === 3) s.third++; if (p <= 3) s.top3++; }
    }
    return st.filter((s) => s.n > 0).map((s) => {
      const g = s.w + s.l + s.t;
      return { ...s, events: s.ev.size, games: g, wr: g ? (100 * (s.w + s.t / 2)) / g : null,
        pct: s.pctN ? s.pctSum / s.pctN : null, share: (100 * s.n) / total, podRate: s.pctN ? (100 * s.top3) / s.pctN : null };
    });
  }
  // Warhammer Underworlds: D.factionLegal[f] = 1 legal at tournaments, 0 Legacy, null unknown (only under "all")
  const LEGAL = D.factionLegal || null;
  // Kill Team: 1 = Classified, 0 = Declassified (D.factionLegal), R.wc/tc/lc = W/D/L against Classified teams only
  const CLASSIFIED = M.legalKind === "classified" && R.wc ? true : false;
  const legalOk = (f) => !LEGAL || state.legal === "all" || LEGAL[f] === (state.legal === "legal" ? 1 : 0);
  // the minimum entries actually used: lowered automatically when fewer than AUTO_MIN_FACTIONS factions
  // would reach the slider value (e.g. Legacy warbands in one year), so that at least that many are shown
  const AUTO_MIN_FACTIONS = 5;
  // "Most successful" rankings (relative = true) also need MIN_SHARE % of all entries, so that a rarely played faction
  // with a lucky win rate does not lead; the slider value is the lower bound and the 5-factions rule still applies
  const MIN_SHARE = 0.25;
  function minFor(list, relative = false) {
    const ns = list.map((s) => s.n).sort((a, b) => b - a);
    if (!ns.length) return state.minN;
    const share = relative ? Math.ceil((MIN_SHARE * ns.reduce((a, n) => a + n, 0)) / 100) : 0;
    return Math.max(1, Math.min(Math.max(state.minN, share), ns[Math.min(AUTO_MIN_FACTIONS, ns.length) - 1]));
  }
  function sortFactions(list, k = state.sort, relative = false) {
    const min = minFor(list, relative);
    return list.filter((s) => s.n >= min).sort((a, b) => (b[k] ?? -1) - (a[k] ?? -1) || b.n - a.n);
  }

  // ------------------------------------------------------------------ charts
  const charts = {};
  function chart(id) {
    const el = $(id);
    if (!charts[id] || charts[id].getDom() !== el) {
      if (charts[id]) charts[id].dispose();   // the element was re-rendered (e.g. the tiles)
      charts[id] = echarts.init(el, null, { renderer: "canvas" });
    }
    return charts[id];
  }
  // A legend at the top (right-aligned, as in the line charts) wraps on narrow charts (phones): room above the grid for all its rows, so the
  // second row does not cover the chart. ECharts' legend: 12 px text, 12 px icon + 5 px, 10 px between items,
  // 5 px padding, rows ~24 px apart. Kept per chart and re-applied on resize (legendRoom.refit).
  const legendCtx = document.createElement("canvas").getContext("2d");
  const legendNames = {};
  function legendRoom(id, names, base) {
    legendNames[id] = [names, base];
    const width = $(id).clientWidth - 10;
    if (width <= 0) return base;   // a hidden view; it is laid out again when shown
    legendCtx.font = "12px sans-serif";
    let rows = 1, x = 0;
    for (const n of names) {
      const w = 17 + legendCtx.measureText(n).width;
      if (x > 0 && x + w > width) { rows += 1; x = 0; }
      x += w + 10;
    }
    return base + (rows - 1) * 24;
  }
  legendRoom.refit = () => Object.entries(legendNames).forEach(([id, [names, base]]) => {
    if (charts[id] && charts[id].getDom() === $(id) && $(id).clientWidth) charts[id].setOption({ grid: { top: legendRoom(id, names, base) } });
  });
  const tooltip = () => ({ backgroundColor: C.tooltipBg, borderColor: C.edge, textStyle: { color: C.ink, fontSize: 13 }, confine: true,
    valueFormatter: (v) => (typeof v === "number" ? nf.format(v) : v) });
  function tintGrid(color) {
    return { left: 46, right: 18, top: 28, bottom: 30, containLabel: false, show: true,
      backgroundColor: hexA(color, 0.05), borderColor: hexA(color, 0.45), borderWidth: 1 };
  }
  function hexA(hex, a) {
    const n = parseInt(hex.slice(1), 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  }
  function timeAxis(months = MONTHS) {
    return { type: "category", data: months.map(monthLabel), boundaryGap: false,
      axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: C.ink2, hideOverlap: true },
      splitLine: { show: true, lineStyle: { color: C.grid } } };
  }
  function valueAxis(color, extra = {}) {
    // numbers in the page's language ("1 500" in Czech; ECharts itself writes "1,500" everywhere)
    return { type: "value", axisLabel: { color: C.ink2, formatter: (v) => nf.format(v) }, splitLine: { lineStyle: { color: hexA(color, 0.15) } }, ...extra };
  }
  function glowLine(name, data, color, extra = {}) {
    return { name, type: "line", data, smooth: false, symbol: "circle", symbolSize: 8, showSymbol: false, connectNulls: false,
      lineStyle: { width: 2, color, shadowBlur: C.glow, shadowColor: hexA(color, 0.7) }, itemStyle: { color },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: hexA(color, 0.28) }, { offset: 1, color: hexA(color, 0) }]) },
      emphasis: { focus: "none" }, ...extra };
  }
  // slider for picking the period (the mouse wheel stays free for scrolling the page)
  // Stacked monthly bars: a 2 px border in the panel colour separates the parts – but with many months the
  // bars are only a few pixels wide and the borders covered them completely (an empty frame on an iPad over
  // 2018–2026). The border follows the bar width, also when the slider zooms in.
  function stackBorder(id, months) {
    const bar = Math.min(28, (($(id).clientWidth - 70) / Math.max(1, months)) * 0.6);
    return bar >= 14 ? 2 : bar >= 7 ? 1 : 0;
  }
  const stackRefits = {};   // id → refit, also run on resize
  function fitStackBorders(c, id) {
    const refit = () => {
      if (c.isDisposed() || !$(id).clientWidth) return;
      const z = (c.getOption().dataZoom || [])[0];
      const months = z ? Math.max(1, Math.round(((z.end - z.start) / 100) * MONTHS.length)) : MONTHS.length;
      c.setOption({ series: c.getOption().series.map(() => ({ itemStyle: { borderWidth: stackBorder(id, months) } })) });
    };
    c.off("datazoom");
    c.on("datazoom", refit);
    stackRefits[id] = refit;
    refit();
  }
  function zoomSlider() {
    return { type: "slider", height: 18, bottom: 6, borderColor: C.edge, backgroundColor: "transparent",
      fillerColor: hexA(C.accent, 0.12), handleStyle: { color: C.ink2, borderColor: C.ink2 },
      moveHandleSize: 0, textStyle: { color: C.muted }, dataBackground: { lineStyle: { color: C.muted }, areaStyle: { color: C.grid } } };
  }
  // 3-month moving average of event counts in the current region. It is computed over the whole
  // period, so with a period filter its first months still use the preceding months.
  function movingAvgLine() {
    const counts = {};
    for (const i of regionEvents(state.cont, state.country, true)) { const k = E.date[i].slice(0, 7); counts[k] = (counts[k] || 0) + 1; }
    const ma = movingAvg(ALL_MONTHS.map((k) => counts[k] || 0));
    return { name: t("seriesMovingAvg"), type: "line", data: MONTHS.map((k) => ma[ALL_MONTHS.indexOf(k)]), smooth: false, symbol: "none",
      lineStyle: { width: 2, type: "dashed", color: C.ink2 }, itemStyle: { color: C.ink2 } };
  }
  // opts.closedOnly: counts per month leave out the newest month while it is not over (a third of a month
  // looked like a sudden drop) – unless fewer than two months would be left (a line needs two points; "last month"
  // spans two partial months anyway)
  function lineChart(id, series, color, opts = {}) {
    const cut = opts.closedOnly && OPEN_MONTH && MONTHS.length > 2 && MONTHS[MONTHS.length - 1] === OPEN_MONTH;
    const months = cut ? MONTHS.slice(0, -1) : MONTHS;
    if (cut) series = series.map((s) => ({ ...s, data: s.data.slice(0, -1) }));
    const grid = tintGrid(color);
    if (opts.zoom) grid.bottom = 60;
    chart(id).setOption({
      animationDuration: 500, grid, tooltip: { ...tooltip(), trigger: "axis",
        axisPointer: { type: "line", lineStyle: { color: C.muted } }, valueFormatter: opts.fmt || ((v) => (v == null ? "–" : nf.format(v))) },
      legend: series.length > 1 ? { top: 0, right: 0, textStyle: { color: C.ink2 }, itemWidth: 16, itemHeight: 3, icon: "rect" } : { show: false },
      xAxis: timeAxis(months), yAxis: valueAxis(color, opts.y || {}),
      dataZoom: opts.zoom && months.length > 12 ? [zoomSlider()] : [], series,
    }, true);
  }

  // ------------------------------------------------------------------ tiles
  // extra: { label } = small text before the value (hidden on phones), { subRight } = small text right-aligned under the value,
  // { shortName } = name shown on phones instead of `name`, { wrap } = the text may wrap into the row's empty space (fitTiles)
  function tile(color, name, val, sub, share, toggle, extra = {}) {
    const segs = share == null ? "" :
      `<div class="segs" title="${nf1.format(share)} %">${Array.from({ length: 20 }, (_, i) => `<i class="${i < Math.round(share / 5) ? "on" : ""}"></i>`).join("")}</div>`;
    // thousands separators (cs: no-break space) get a span so phones can narrow them
    if (!val.includes("<")) val = val.replace(/[\u00a0\u202f]/g, '<span class="ts">$&</span>');
    const cls = `tile${toggle ? " toggle" : ""}${extra.wrap ? " wrap-sub" : ""}`;
    const attrs = toggle ? ` class="${cls}" data-toggle="${toggle}" title="${esc(t("tileToggleHint"))}"` : ` class="${cls}"`;
    return `<div${attrs} style="--tc:${color}"><div class="row"><span class="name">${extra.shortName ? `<span class="long">${esc(name)}</span><span class="short">${esc(extra.shortName)}</span>` : esc(name)}${toggle ? `<span class="flip">⇄</span>` : ""}</span><span class="val">${extra.label ? `<span class="val-label">${esc(extra.label)}</span>` : ""}${val}</span></div>
      <div class="sub${extra.sub2 != null ? " stack" : ""}"><span>${sub}</span>${extra.subRight ? `<span>${extra.subRight}</span>` : ""}${extra.sub2 != null ? `<span>${extra.sub2}</span>` : ""}</div>${segs}</div>`;
  }
  // every tile has its own colour (blue, green, orange, purple | red, grey, cyan, gold): with 8 tiles in 4 + 4,
  // 3 + 3 or 2 per row no colour repeats, so the grid shows no vertical stripes
  function renderTiles(idx) {
    const s = summarize(idx), w = summarize(regionEvents(null, null));
    const regional = state.cont || state.country;
    const share = (a, b) => (b ? (100 * a) / b : 0);
    const fs = factionStats(idx).sort((a, b) => b.n - a.n);
    const perCountry = {};
    for (const i of idx) perCountry[E.country[i]] = (perCountry[E.country[i]] || 0) + 1;

    $("tiles").innerHTML = [
      tile(C.cat[1], t("tileEvents"), nf.format(s.events),
        regional ? t("shareOfWorld", { p: nf1.format(share(s.events, w.events)) })
          : `<span class="long">${plural("monthsN", periodLength())}</span><span class="short">${plural("monthsShortN", periodLength())}</span>`, share(s.events, w.events),
        null, { label: t("total"), subRight: ((n) => `<span class="long">${t("perMonth", { n })}</span><span class="short">${t("perMonthShort", { n })}</span>`)(nf1.format(periodMonthsElapsed() > 0 ? s.events / periodMonthsElapsed() : 0)) }),
      tile(C.cat[0], t("tileAttendance"), nf.format(s.players),
        regional ? t("shareOfWorld", { p: nf1.format(share(s.players, w.players)) }) : t("attendanceSub"), share(s.players, w.players),
        null, { shortName: t("tileAttendanceShort") }),
      tile(C.cat[2], t("tileAvg"), s.avg ? nf1.format(s.avg) : "–", t("medianMax", { m: s.median ?? "–", x: s.max ?? "–" }), null,
        null, { shortName: t("tileAvgShort") }),
      state.country
        ? tile(C.cat[3], t("tileCountry"), esc(countryName(state.country)), esc(contName(contOf(state.country))), null)
        : countryTile(s, perCountry),
      factionTile(fs),
      sourcesTile(idx),
      ...nemesisTiles(idx),
    ].join("");
    $("tiles").classList.toggle("n8", !!NEM);
    renderSourcesDonut(idx);
    fitTiles();
  }
  // a value that does not fit beside the tile name (iPad portrait, 4 tiles per row: "Celkem: 3 058") drops its
  // "Total:" label; when even that does not fit, the tile looks as on phones (short name, smaller value)
  function fitTiles() {
    document.querySelectorAll("#tiles .tile").forEach((tile) => {
      tile.classList.remove("tight", "tighter");
      const row = tile.querySelector(".row");
      const over = () => row.scrollWidth > row.clientWidth + 1;
      if (over()) tile.classList.add("tight");
      if (over()) tile.classList.add("tighter");
    });
    // the text of the faction and deck combination tiles wraps onto as many lines as fit into the empty space left by
    // taller tiles in their row (phones, 4 + 4), so the tile never gets taller than the others; no space – one line
    const wrapping = document.querySelectorAll("#tiles .tile.wrap-sub");
    wrapping.forEach((ft) => ft.querySelector(".sub").classList.remove("wrap"));
    wrapping.forEach((ft) => {
      const sub = ft.querySelector(".sub"), css = getComputedStyle(ft);
      const lineH = sub.firstElementChild.getBoundingClientRect().height;
      const free = ft.getBoundingClientRect().bottom - parseFloat(css.borderBottomWidth) - parseFloat(css.paddingBottom)
        - ft.lastElementChild.getBoundingClientRect().bottom;
      const lines = 1 + Math.floor(free / lineH);
      if (lines > 1) {
        sub.style.setProperty("--lines", lines);
        sub.classList.add("wrap");
      }
    });
  }
  // share of events per source; shown only when the complete data comes from at least two sources
  const srcColor = (i) => C.cat[i % 5];
  function sourceCounts(idx) {
    const counts = D.sources.map(() => 0);
    for (const i of idx) counts[E.src[i]]++;
    return counts;
  }
  function sourcesTile(idx) {
    if (D.sources.length < 2) return "";
    const counts = sourceCounts(idx), total = idx.length || 1;
    // sources without events in the view are left out; a share that rounds to 0 % shows as "< 1 %"
    const shown = D.sources.map((s, i) => [s, i]).filter(([, i]) => counts[i] > 0);
    const pct = (n) => (Math.round((100 * n) / total) ? nf.format(Math.round((100 * n) / total)) : "&lt;\u00a01");
    const legend = shown
      .sort((a, b) => counts[b[1]] - counts[a[1]])
      .map(([s, i]) => `<span title="${esc(s)}: ${nf.format(counts[i])}"><i class="sw" style="background:${srcColor(i)}"></i>`
        + `${esc((D.sourcesShort || D.sources)[i])} ${pct(counts[i])} %</span>`).join("");
    return `<div class="tile tile-sources" style="--tc:${C.other}"><div class="row"><span class="name">${esc(t("tileSources"))}</span>`
      + `<span class="val">${nf.format(shown.length)}</span></div>`
      + `<div class="src-body"><div class="src-donut" id="src-donut"></div><div class="src-legend">${legend}</div></div></div>`;
  }
  function renderSourcesDonut(idx) {
    if (D.sources.length < 2) return;
    const counts = sourceCounts(idx);
    chart("src-donut").setOption({
      animation: false,
      // the tooltip goes beside the small donut, not over it: to the left when the viewport has room, else to the right
      tooltip: { ...tooltip(), trigger: "item", confine: false,
        position: (pt, params, dom, rect, size) => {
          const [w, h] = size.contentSize, gap = 8;
          const x = $("src-donut").getBoundingClientRect().left - w - gap >= 0 ? -w - gap : size.viewSize[0] + gap;
          return [x, (size.viewSize[1] - h) / 2];
        },
        formatter: (p) => `${esc(p.name)}<br>${nf.format(p.value)} (${nf1.format(p.percent)} %)` },
      // the hovered slice grows by 3 px only and the outer radius leaves room for it in the 52 px canvas (no clipping)
      series: [{ type: "pie", radius: ["48%", "88%"], label: { show: false }, labelLine: { show: false }, emphasis: { scaleSize: 3 },
        itemStyle: { borderColor: C.panel, borderWidth: 2 },
        data: D.sources.map((s, i) => ({ name: s, value: counts[i], itemStyle: { color: srcColor(i) } })).filter((x) => x.value) }],
    }, true);
  }
  // events per million inhabitants (the countries tile, the map): only countries with at least 1 million
  // inhabitants (San Marino would win with one event) and enough events in the period – M.capitaMin: at least
  // 5 in periods shorter than 3 months, 10 from 3 months on (Underworlds 2 / 5; 4 small events in Costa Rica
  // topped Kill Team's last month)
  const POP_MIN = 1;
  const popOf = (iso) => (D.countries[iso] || [])[3];
  const capitaMinEvents = () => (M.capitaMin || [5, 10])[periodLength() < 3 ? 0 : 1];
  const perCapitaOk = (iso, n) => popOf(iso) >= POP_MIN && n >= capitaMinEvents();
  function countryTile(s, perCountry) {
    const pop = popOf;
    const most = Object.keys(perCountry).sort((a, b) => perCountry[b] - perCountry[a])[0];
    const capita = Object.keys(perCountry).filter((iso) => perCapitaOk(iso, perCountry[iso]))
      .sort((a, b) => perCountry[b] / pop(b) - perCountry[a] / pop(a))[0];
    const args = capita && { name: esc(countryName(capita)), n: nf1.format(perCountry[capita] / pop(capita)) };
    return tile(C.cat[3], t("tileCountries"), nf.format(s.countries),
      most ? t("mostEvents", { name: esc(countryName(most)), n: plural("eventsN", perCountry[most], nf.format(perCountry[most])) }) : "", null, null,
      { sub2: capita ? `<span class="long">${t("mostPerCapita", args)}</span><span class="short">${t("mostPerCapitaShort", args)}</span>` : "" });
  }
  // the faction tile switches on click between the most successful (default) and the most played faction
  function factionTile(fs) {
    // full text on wide screens, a shorter one on phones (CSS .long / .short)
    const both = (key, args) => `<span class="long">${t(key, args)}</span><span class="short">${t(key + "Short", args)}</span>`;
    if (state.tileFaction === "best") {
      const best = fs.filter((s) => s.n >= minFor(fs, true) && s.wr != null).sort((a, b) => b.wr - a.wr || b.n - a.n)[0];
      return tile(C.cat[4], FLP, nf.format(fs.length),
        best ? both("mostSuccessful", { name: esc(best.name), p: nf1.format(best.wr) }) : t("noData"), best ? best.wr : null, "faction", { wrap: true });
    }
    return tile(C.cat[4], FLP, nf.format(fs.length),
      fs[0] ? both("mostPlayed", { name: esc(fs[0].name), p: nf1.format(fs[0].share) }) : t("noData"), fs[0] ? fs[0].share : null, "faction", { wrap: true });
  }

  // ------------------------------------------------------------------ tables
  function table(el, cols, rows, onClick, selected) {
    const head = `<tr>${cols.map((c) => `<th class="${c.num ? "num" : ""}">${c.t}</th>`).join("")}</tr>`;
    const body = rows.map((r, i) => `<tr class="${onClick ? "click" : ""} ${selected != null && selected === r._key ? "sel" : ""}" data-i="${i}">${
      cols.map((c) => `<td class="${c.num ? "num" : ""} ${c.cls || ""}">${c.f(r)}</td>`).join("")}</tr>`).join("");
    el.innerHTML = rows.length ? `<table><thead>${head}</thead><tbody>${body}</tbody></table>` : `<p class="note">${t("empty")}</p>`;
    if (onClick) el.querySelectorAll("tbody tr").forEach((tr) => tr.addEventListener("click", () => onClick(rows[+tr.dataset.i])));
  }
  const bar = (v, max, color = C.cat[0]) => `<span class="bar" style="width:${Math.max(2, Math.round((40 * v) / (max || 1)))}px;background:${color}"></span>`;
  const eventLink = (i) => `<a href="${esc(E.url[i])}" target="_blank" rel="noopener">${esc(E.name[i])}</a>`;

  function regionTable(el, idx, compact) {
    if (state.country) { // at country level, show the most recent events
      const rows = idx.slice().sort((a, b) => E.date[b].localeCompare(E.date[a])).slice(0, compact ? 12 : 1e9).map((i) => ({ i }));
      table(el, [
        { t: t("thDate"), f: (r) => E.date[r.i] },
        { t: t("thEvent"), cls: "name", f: (r) => eventLink(r.i) },
        { t: t("thCity"), cls: "name", f: (r) => esc(E.city[r.i]) },
        { t: t("thPlayers"), num: true, f: (r) => E.players[r.i] ?? "–" },
      ], rows);
      return;
    }
    const rows = childRows(idx);
    const max = rows[0] ? rows[0].events : 1;
    const colorOf = childColors(rows);
    table(el, [
      { t: state.cont ? t("thCountry") : t("thContinent"), cls: "name", f: (r) => `<span class="sw" style="background:${colorOf(r.key)}"></span>${esc(r.name)}` },
      { t: t("thEvents"), num: true, f: (r) => `${bar(r.events, max, colorOf(r.key))}${nf.format(r.events)}` },
      { t: t("thAttendance"), num: true, f: (r) => nf.format(r.players) },
      { t: t("thAvgPlayers"), num: true, f: (r) => (r.avg ? nf1.format(r.avg) : "–") },
    ], rows, (r) => drill(r.key));
  }
  // child region colour: continents have fixed colours, countries the top 5 by event count
  function childColors(rows) {
    if (!state.cont) return contColor;
    const top = rows.slice(0, 5).map((r) => r.key);
    return (k) => (top.includes(k) ? C.cat[top.indexOf(k)] : C.other);
  }
  const childTitle = () => (state.country ? t("recentEvents") : state.cont ? t("countries") : t("continents"));

  // ------------------------------------------------------------------ navigation
  function drill(key) {
    if (key === "XX") return;
    if (!state.cont) { state.cont = key; } else if (!state.country) { state.country = key; }
    state.faction = null;
    render();
  }
  function renderCrumbs() {
    const parts = [state.cont ? `<a data-l="0">${t("world")}</a>` : `<span class="cur">${t("world")}</span>`];
    if (state.cont) parts.push(`<span class="sep">›</span>`, state.country ? `<a data-l="1">${esc(contName(state.cont))}</a>` : `<span class="cur">${esc(contName(state.cont))}</span>`);
    if (state.country) parts.push(`<span class="sep">›</span>`, `<span class="cur">${esc(countryName(state.country))}</span>`);
    $("crumbs").innerHTML = `<span>${t("region")}</span> ${parts.join(" ")}`;
    $("crumbs").querySelectorAll("a").forEach((a) => a.addEventListener("click", () => {
      if (a.dataset.l === "0") { state.cont = null; state.country = null; } else { state.country = null; }
      state.faction = null;
      render();
    }));
  }
  function regionLabel() { return state.country ? countryName(state.country) : state.cont ? contName(state.cont) : t("world"); }

  // ------------------------------------------------------------------ views
  // a total next to a "per month" title: "Total: 3 070" (phones "Σ 3 070"), not to be read as a monthly value
  const totalLed = (el, n, extra = "") => window.I18N.setText(el, `${t("total")} ${nf.format(n)}${extra}`, `Σ ${nf.format(n)}`);
  function renderOverview(idx) {
    const m = byMonth(idx);
    totalLed($("ov-ev-led"), idx.length);
    lineChart("ov-ev-chart", [glowLine(t("seriesEvents"), m.events, C.cat[0]), movingAvgLine()], C.cat[0], { y: { minInterval: 1 }, closedOnly: true });
    $("ov-reg-title").textContent = childTitle();
    $("ov-reg-led").textContent = regionLabel();
    regionTable($("ov-reg-table"), idx, true);
    const s = summarize(idx);
    $("ov-pl-led").textContent = s.avg ? nf1.format(s.avg) : "–";
    lineChart("ov-pl-chart", [glowLine(t("seriesAvgPlayers"), m.avg, C.cat[2])], C.cat[2], { fmt: (v) => (v == null ? "–" : nf1.format(v)) });
    const ovAll = factionStats(idx), ovMin = minFor(ovAll, true);
    const fs = sortFactions(ovAll, state.sort, true).slice(0, 10);
    window.I18N.setText($("ov-fa-title"), t("topFactions", { factions: FLP }), t("topFactionsShort", { factions: FLP }));
    window.I18N.setText($("ov-fa-led"), plural("minEntriesShort", ovMin), `min ${ovMin}`);
    factionTable($("ov-fa-table"), fs, true);
    renderFormats(idx, "ov");
  }

  // ------------------------------------------------------------------ formats
  const fmtName = (k) => (k < 0 ? t("unknownFormat") : D.formats[k]);
  const fmtColor = (k) => (k < 0 || k >= 5 ? C.other : C.cat[k]);
  // A format panel (prefix "ov" = Overview, "ev" = Events tab). It exists only when the complete
  // data contains at least two known formats (decided by the generator); region and year filters
  // never hide it, so a country where only one format is played still shows that.
  function renderFormats(idx, p, zoom) {
    const panel = $(`${p}-fmt-panel`);
    const rows = D.formats.length ? [...D.formats.keys(), -1].map((k) => ({ key: k, name: fmtName(k), color: fmtColor(k),
      ...groupRow(idx.filter((i) => E.format[i] === k)) })).filter((r) => r.events) : [];
    // most events first (table, legend, stack from the bottom), unknown last; colours stay with the format
    rows.sort((a, b) => (a.key < 0) - (b.key < 0) || b.events - a.events);
    panel.hidden = !D.formats.length;
    if (panel.hidden) return;
    $(`${p}-fmt-led`).textContent = `${rows.filter((r) => r.key >= 0).length} / ${D.formats.length}`;
    groupTable($(`${p}-fmt-table`), t("thFormat"), rows, idx.length);
    stackChart(`${p}-fmt-chart`, rows, "f", zoom && MONTHS.length > 12);
  }

  // events, attendance and average players of the events `ev` (a row of a groupTable)
  function groupRow(ev) {
    const withP = ev.filter((i) => E.players[i]);
    const players = withP.reduce((a, i) => a + E.players[i], 0);
    return { ev, events: ev.length, players, avg: withP.length ? players / withP.length : null };
  }
  // a table of groups of events (rows: groupRow + name, color): events, their share of `total`, attendance, average
  function groupTable(el, title, rows, total) {
    const max = Math.max(1, ...rows.map((r) => r.events));
    table(el, [
      { t: title, cls: "name", f: (r) => `<span class="sw" style="background:${r.color}"></span>${esc(r.name)}` },
      { t: t("thEvents"), num: true, f: (r) => `${bar(r.events, max, r.color)}${nf.format(r.events)}` },
      { t: t("thShareEvents"), num: true, f: (r) => `${nf1.format(total ? (100 * r.events) / total : 0)} %` },
      { t: t("thAttendance"), num: true, f: (r) => nf.format(r.players) },
      { t: t("thAvgPlayers"), num: true, f: (r) => (r.avg ? nf1.format(r.avg) : "–") },
    ], rows);
  }
  // events per month as stacked bars, one series per group of events (rows: name, color, ev = event indices)
  function stackChart(id, rows, stack, slider, style = {}) {
    const c = chart(id);
    c.setOption({
      animationDuration: 500, grid: { ...tintGrid(C.cat[1]), top: legendRoom(id, rows.map((r) => r.name), 36), bottom: slider ? 60 : 30 },
      dataZoom: slider ? [zoomSlider()] : [],
      tooltip: { ...tooltip(), trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0, right: 0, textStyle: { color: C.ink2 }, itemWidth: 12, itemHeight: 12 },
      xAxis: { ...timeAxis(), boundaryGap: true }, yAxis: valueAxis(C.cat[1], { minInterval: 1 }),
      series: rows.map((r) => {
        const counts = {};
        for (const i of r.ev) { const k = E.date[i].slice(0, 7); counts[k] = (counts[k] || 0) + 1; }
        return { name: r.name, type: "bar", stack, barMaxWidth: 28, data: MONTHS.map((k) => counts[k] || 0),
          itemStyle: { color: r.color, borderColor: C.panel, borderWidth: 2, ...style } };
      }),
    }, true);
    fitStackBorders(c, id);
    return c;
  }

  // Grand Tournaments (16+ players, 4+ rounds; E.gt from the generator): GT vs other events per month
  const HAS_GT = !!E.gt && E.gt.some(Boolean);
  function renderGT(idx) {
    const panel = $("ev-gt-panel");
    panel.hidden = !HAS_GT;
    if (panel.hidden) return;
    const rows = [[1, t("gtRow"), C.cat[0]], [0, t("gtOther"), C.other]].map(([g, name, color]) => ({ g, name, color,
      ...groupRow(idx.filter((i) => E.gt[i] === g)) }));
    const total = idx.length;
    $("ev-gt-led").textContent = `${nf.format(rows[0].events)} (${nf1.format(total ? (100 * rows[0].events) / total : 0)} %)`;
    groupTable($("ev-gt-table"), t("thType"), rows.filter((r) => r.events), total);
    stackChart("ev-gt-chart", rows.filter((r) => r.events), "g", MONTHS.length > 12);
  }

  function renderEvents(idx) {
    const m = byMonth(idx);
    totalLed($("ev-led"), idx.length, ` · ${regionLabel()}`);   // phones: the region is in the breadcrumb
    lineChart("ev-chart", [
      glowLine(t("seriesEvents"), m.events, C.cat[0], { showSymbol: true }),
      movingAvgLine(),
    ], C.cat[0], { y: { minInterval: 1 }, zoom: true, closedOnly: true });

    $("ev-split-panel").hidden = !!state.country;
    if (!state.country) renderSplit(idx);
    renderMap(idx);
    renderFormats(idx, "ev", true);
    renderGT(idx);
    renderEventList(idx);
  }
  // events per month by continent (the world) or by country (a continent: the 5 with most events and the others)
  function renderSplit(idx) {
    $("ev-split-title").textContent = state.cont ? t("byCountry") : t("byContinent");
    const rows = childRows(idx), colorOf = childColors(rows);
    const keys = state.cont ? rows.slice(0, 5).map((r) => r.key) : CONT_ORDER.filter((k) => rows.some((r) => r.key === k));
    const rest = rows.filter((r) => !keys.includes(r.key)).map((r) => r.key);
    const groups = keys.map((k) => ({ name: childName(k), key: k, keys: [k], color: colorOf(k) }));
    if (rest.length) groups.push({ name: state.cont ? t("otherCountries") : t("otherOnline"), key: null, keys: rest, color: C.other });
    groups.forEach((g) => { g.ev = idx.filter((i) => g.keys.includes(childKey(i))); });
    const c = stackChart("ev-split-chart", groups, "s", MONTHS.length > 12, { borderRadius: 0 });
    c.off("click");
    c.on("click", (p) => { const g = groups[p.seriesIndex]; if (g && g.key) drill(g.key); });
  }
  function renderEventList(idx) {
    const q = state.search.trim().toLowerCase();
    let rows = idx.filter((i) => !q || E.name[i].toLowerCase().includes(q) || E.city[i].toLowerCase().includes(q))
      .sort((a, b) => E.date[b].localeCompare(E.date[a]));
    $("ev-list-led").textContent = nf.format(rows.length);
    const LIMIT = 1000;
    const cut = rows.length > LIMIT;
    rows = rows.slice(0, LIMIT).map((i) => ({ i }));
    table($("ev-table"), [
      { t: t("thDate"), f: (r) => E.date[r.i] },
      { t: t("thEvent"), cls: "name", f: (r) => eventLink(r.i) },
      { t: t("thCity"), cls: "name", f: (r) => esc(E.city[r.i]) },
      { t: t("thCountry"), f: (r) => esc(countryName(E.country[r.i])) },
      { t: t("thPlayers"), num: true, f: (r) => E.players[r.i] ?? "–" },
      ...(D.formats.length ? [{ t: t("thFormat"), f: (r) => esc(fmtName(E.format[r.i])) }] : []),
      ...(HAS_GT ? [{ t: t("gtShort"), f: (r) => (E.gt[r.i] ? t("yes") : "") }] : []),
      { t: t("thResults"), f: (r) => (E.results[r.i] ? t("yes") : t("hiddenOrMissing")) },
      ...(D.sources.length > 1 ? [{ t: t("thSource"), f: (r) => esc(D.sources[E.src[r.i]]) }] : []),
    ], rows);
    if (cut) $("ev-table").insertAdjacentHTML("beforeend", `<p class="note">${t("listCut", { n: LIMIT })}</p>`);
  }

  function renderPlayers(idx) {
    const m = byMonth(idx), s = summarize(idx);
    $("pl-avg-led").textContent = s.avg ? nf1.format(s.avg) : "–";
    lineChart("pl-avg-chart", [glowLine(t("avgPlayersPerEvent"), m.avg, C.cat[2], { showSymbol: true })], C.cat[2],
      { fmt: (v) => (v == null ? "–" : nf1.format(v)) });
    totalLed($("pl-sum-led"), s.players);
    lineChart("pl-sum-chart", [glowLine(t("seriesAttendance"), m.players, C.cat[0], { showSymbol: true })], C.cat[0], { closedOnly: true });

    const buckets = [[2, 8], [9, 16], [17, 32], [33, 64], [65, Infinity]];
    const counts = buckets.map(([a, b]) => idx.filter((i) => E.players[i] >= a && E.players[i] <= b).length);
    chart("pl-hist-chart").setOption({
      animationDuration: 500, grid: { ...tintGrid(C.cat[1]), bottom: 44 },   // room for the axis name ("players") tooltip: { ...tooltip(), trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "category", data: buckets.map(([a, b]) => (b === Infinity ? `${a}+` : `${a}–${b}`)), name: t("axisPlayers"), nameLocation: "middle", nameGap: 26,
        nameTextStyle: { color: C.muted }, axisLabel: { color: C.ink2 }, axisTick: { show: false }, axisLine: { show: false } },
      yAxis: valueAxis(C.cat[1], { minInterval: 1 }),
      series: [{ name: t("seriesEvents"), type: "bar", data: counts, barMaxWidth: 56,
        itemStyle: { color: C.cat[1], borderRadius: [4, 4, 0, 0], shadowBlur: C.glow, shadowColor: hexA(C.cat[1], 0.5) },
        label: { show: true, position: "top", color: C.ink2, formatter: (p) => nf.format(p.value) } }],
    }, true);
    $("pl-reg-title").textContent = state.country ? t("eventsTitle") : state.cont ? t("countries") : t("continents");
    regionTable($("pl-reg-table"), idx, false);
  }

  function factionTable(el, list, compact) {
    const cols = [
      { t: "#", num: true, f: (r) => r._rank },
      { t: FL, cls: "name", f: (r) => esc(r.name) },
      { t: t("thOccurrences"), num: true, f: (r) => nf.format(r.n) },
      { t: t("thWinRate"), num: true, f: (r) => (r.wr == null ? "–" : `${bar(r.wr, 100, r.wr >= 50 ? C.cat[0] : C.cat[4])}${nf1.format(r.wr)} %`) },
      { t: t("thPct"), num: true, f: (r) => (r.pct == null ? "–" : nf1.format(r.pct)) },
    ];
    if (!compact) cols.push(
      { t: t("thShare"), num: true, f: (r) => `${nf1.format(r.share)} %` },
      { t: t("thEvents"), num: true, f: (r) => nf.format(r.events) },
      { t: t("thWins"), num: true, f: (r) => nf.format(r.w) },
      { t: t("thDraws"), num: true, f: (r) => nf.format(r.t) },
      { t: t("thLosses"), num: true, f: (r) => nf.format(r.l) },
      { t: t("thFirsts"), num: true, f: (r) => nf.format(r.first) },
      { t: t("thPodium"), num: true, f: (r) => nf.format(r.top3) });
    list.forEach((r, i) => { r._rank = i + 1; r._key = r.f; });
    table(el, cols, list, (r) => { state.faction = r.f; state.view = "factions"; render(); }, state.faction);
  }

  function renderFactions(idx) {
    const vsCls = CLASSIFIED && state.legal === "legal";
    const all = factionStats(idx, vsCls).filter((s) => legalOk(s.f));
    const list = sortFactions(all);
    $("fa-legal").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.l === state.legal));
    renderPodium(all);
    renderTrend(all, vsCls);
    window.I18N.setText($("fa-led-title"), t("factionsSuccess", { factions: FLP }), t("factionsSuccessShort"));
    $("fa-led").textContent = `${list.length} / ${all.length}`;
    const min = minFor(all);
    $("fa-min-auto").textContent = min < state.minN ? t("minAuto", { n: min }) : "";
    factionTable($("fa-table"), list, false);
    renderFactionScatter(list);
    renderFactionDetail(idx, all.find((s) => s.f === state.faction), vsCls);
  }

  // popularity (log axis) × win rate of the factions in the table
  function renderFactionScatter(list) {
    const c = chart("fa-scatter");
    const x = scatterAxis(list);
    // phones: the labels inside the same margin on both sides, so the chart uses the width and sits in the middle
    const narrow = $("fa-scatter").clientWidth < 600;
    c.setOption({
      animationDuration: 500, grid: { ...tintGrid(C.cat[1]), bottom: 44, top: 34, ...(narrow ? { left: 6, right: 6, containLabel: true } : { left: 50 }) },
      tooltip: { ...tooltip(), trigger: "item", formatter: (p) => { const s = p.data.s;
        return `<b>${esc(s.name)}</b><br>${t("tipEntries")}: ${nf.format(s.n)} (${nf1.format(s.share)} %)<br>${t("tipWinRate")}: ${nf1.format(s.wr)} %` +
          `<br>${t("tipPct")}: ${s.pct == null ? "–" : nf1.format(s.pct)}<br>${t("tipFirsts")}: ${s.first}`; } },
      xAxis: { type: "log", name: t("axisPopularity"), nameLocation: "middle", nameGap: 28, nameTextStyle: { color: C.muted },
        axisLabel: { color: C.ink2, customValues: x.ticks, formatter: (v) => nf.format(v) }, axisTick: { customValues: x.ticks },
        splitLine: { lineStyle: { color: C.grid } }, min: x.min, max: x.max },
      yAxis: valueAxis(C.cat[1], { name: t("axisWinRate"), nameTextStyle: { color: C.muted, align: narrow ? "left" : "center" }, scale: true }),
      series: [{ type: "scatter", symbolSize: 11, labelLayout: { hideOverlap: true }, data: scatterPoints(list, x, narrow),
        markLine: { silent: true, symbol: "none", lineStyle: { color: C.muted, type: "dashed" }, label: { color: C.muted, formatter: "50 %", position: narrow ? "insideEndTop" : "end" }, data: [{ yAxis: 50 }] } }],
    }, true);
    c.off("click");
    c.on("click", (p) => { state.faction = p.data.s.f; render(); });
  }
  // the popularity axis: it starts a little before the least played faction (not at the slider minimum), with round
  // labels between the ends (1-2-5, or 1-2-3-5-7 when the range is short)
  function scatterAxis(list) {
    const ns = list.filter((s) => s.wr != null).map((s) => s.n);
    const min = ns.length ? Math.max(1, Math.floor(Math.min(...ns) * 0.8)) : 1, max = ns.length ? Math.ceil(Math.max(...ns) * 1.2) : 10;
    const steps = Math.log10(max / min) > 1.2 ? [1, 2, 5] : [1, 2, 3, 5, 7], ticks = [];
    for (let e = Math.floor(Math.log10(min)); e <= Math.ceil(Math.log10(max)); e++)
      for (const st of steps) { const v = st * 10 ** e; if (v >= min && v <= max) ticks.push(v); }
    return { min, max, ticks };
  }
  function scatterPoints(list, x, narrow) {
    // labels: the selected faction, the 8 most played and the 3 with the highest win rate. Overlapping
    // labels are hidden in data order (all points have the same size), so the data starts with them.
    const labelOrder = [state.faction, ...list.slice().sort((a, b) => b.n - a.n).slice(0, 8).map((s) => s.f),
      ...list.filter((s) => s.wr != null).sort((a, b) => b.wr - a.wr).slice(0, 3).map((s) => s.f)];
    const top = new Set(labelOrder);
    const rank = (f) => (top.has(f) ? labelOrder.indexOf(f) : labelOrder.length);
    return list.filter((s) => s.wr != null).sort((a, b) => rank(a.f) - rank(b.f)).map((s) => ({ value: [s.n, +s.wr.toFixed(1)], s,
      itemStyle: { color: s.f === state.faction ? C.cat[2] : C.cat[1], borderColor: C.panel, borderWidth: 2,
        shadowBlur: C.glow, shadowColor: hexA(s.f === state.faction ? C.cat[2] : C.cat[1], 0.6) },
      label: { show: top.has(s.f) || s.f === state.faction, formatter: s.name,
        // points in the right quarter (narrow charts: right half) get the label on the left, so it is not cut off
        position: Math.log(s.n / x.min) / Math.log(x.max / x.min) > (narrow ? 0.5 : 0.75) ? "left" : "right", color: C.ink2, fontSize: 11 } }));
  }

  // the selected faction `sel` (none: hidden): its share of the entries and its win rate per month
  function renderFactionDetail(idx, sel, vsCls) {
    $("fa-detail").hidden = !sel;
    if (!sel) return;
    $("fa-detail-title").textContent = sel.name;
    window.I18N.setText($("fa-detail-led"), plural("entriesN", sel.n, nf.format(sel.n)), nf.format(sel.n));
    const { tot, mine, w, g } = factionMonths(idx, sel.f, vsCls);
    const pctFmt = (v) => (v == null ? "–" : `${nf1.format(v)} %`);
    lineChart("fa-share-chart", [glowLine(t("seriesShare"), MONTHS.map((k) => (tot[k] ? +((100 * (mine[k] || 0)) / tot[k]).toFixed(1) : null)), C.cat[3], { showSymbol: true })],
      C.cat[3], { fmt: pctFmt });
    lineChart("fa-wr-chart", [glowLine(t("seriesWinRate"), MONTHS.map((k) => (g[k] >= 6 ? +((100 * w[k]) / g[k]).toFixed(1) : null)), C.cat[1], { showSymbol: true })],
      C.cat[1], { fmt: pctFmt, y: { min: 0, max: 100 } });
  }
  // per month: entries of all factions (tot) and of faction `f` (mine), its wins + draws / 2 (w) and games (g)
  function factionMonths(idx, f, vsCls) {
    const inSet = new Uint8Array(E.name.length);
    for (const i of idx) inSet[i] = 1;
    const tot = {}, mine = {}, w = {}, g = {};
    for (let j = 0; j < R.e.length; j++) {
      if (!inSet[R.e[j]] || R.f[j] < 0) continue;
      const k = E.date[R.e[j]].slice(0, 7);
      tot[k] = (tot[k] || 0) + 1;
      if (R.f[j] !== f) continue;
      mine[k] = (mine[k] || 0) + 1;
      const [ww, tt, ll] = vsCls ? [R.wc[j], R.tc[j], R.lc[j]] : [R.w[j], R.t[j], R.l[j]];
      w[k] = (w[k] || 0) + ww + tt / 2;
      g[k] = (g[k] || 0) + ww + tt + ll;
    }
    return { tot, mine, w, g };
  }

  // podium = placed 1st–3rd at an event; bars: the 15 factions with most podiums, table: all of them
  function renderPodium(all) {
    const list = sortFactions(all, "top3").filter((s) => s.top3 > 0);
    $("fa-pod-led").textContent = nf.format(list.reduce((a, s) => a + s.top3, 0));
    list.forEach((r, i) => { r._rank = i + 1; r._key = r.f; });
    const max = list[0] ? list[0].top3 : 1;
    table($("fa-pod-table"), [
      { t: "#", num: true, f: (r) => r._rank },
      { t: FL, cls: "name", f: (r) => esc(r.name) },
      { t: t("thPodium"), num: true, f: (r) => `${bar(r.top3, max, C.gold)}${nf.format(r.top3)}` },
      { t: t("th1st"), num: true, f: (r) => nf.format(r.first) },
      { t: t("th2nd"), num: true, f: (r) => nf.format(r.second) },
      { t: t("th3rd"), num: true, f: (r) => nf.format(r.third) },
      { t: t("thPodiumRate"), num: true, f: (r) => (r.podRate == null ? "–" : `${nf1.format(r.podRate)} %`) },
      { t: t("thOccurrences"), num: true, f: (r) => nf.format(r.n) },
    ], list, (r) => { state.faction = r.f; render(); }, state.faction);
    renderPodiumChart(list.slice(0, 15).reverse());   // horizontal bars: the best at the top
  }
  function renderPodiumChart(top) {
    const places = [["first", t("seriesFirst"), C.gold], ["second", t("seriesSecond"), C.other], ["third", t("seriesThird"), C.cat[2]]];
    const c = chart("fa-pod-chart");
    c.setOption({
      animationDuration: 500, grid: { ...tintGrid(C.gold), left: 8, right: 18, top: legendRoom("fa-pod-chart", places.map((p) => p[1]), 30), bottom: 26, containLabel: true },
      tooltip: { ...tooltip(), trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0, right: 0, textStyle: { color: C.ink2 }, itemWidth: 12, itemHeight: 12 },
      xAxis: valueAxis(C.gold, { minInterval: 1 }),
      yAxis: { type: "category", data: top.map((s) => s.name), axisLabel: { color: C.ink2, width: 170, overflow: "truncate" },
        axisTick: { show: false }, axisLine: { show: false } },
      series: places.map(([k, name, color], i) => ({ name, type: "bar", stack: "p", barMaxWidth: 18, data: top.map((s) => s[k]),
        itemStyle: { color, borderColor: C.panel, borderWidth: 1, borderRadius: i === 2 ? [0, 4, 4, 0] : 0 } })),
    }, true);
    c.off("click");
    c.on("click", (p) => { const s = top[p.dataIndex]; if (s) { state.faction = s.f; render(); } });
  }

  // winners & losers: change of win rate against the same-length period just before; a faction needs
  // at least state.trendMin entries (slider) in each of the two periods
  function renderTrend(all, vsCls) {
    const pr = prevRange(state.period);
    // nothing to compare with ("All", the oldest year, "2nd Edition"): the panel is hidden (agreed with the user)
    $("fa-trend").hidden = !pr;
    if (!pr) return;
    const prev = new Map();
    const prevIdx = regionEvents(state.cont, state.country, true).filter((i) => E.date[i] >= pr[0] && E.date[i] <= pr[1]);
    for (const s of factionStats(prevIdx, vsCls)) if (s.wr != null && s.n >= state.trendMin) prev.set(s.f, s);
    const rows = all.filter((s) => s.wr != null && s.n >= state.trendMin && prev.has(s.f)).map((s) => ({ ...s, before: prev.get(s.f).wr, d: s.wr - prev.get(s.f).wr }));
    const maxD = Math.max(1, ...rows.map((r) => Math.abs(r.d)));
    const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + nf1.format(Math.abs(v));
    const pctCell = (v) => `${nf1.format(v)} %`;
    const show = (el, list) => {
      list.forEach((r, i) => { r._rank = i + 1; r._key = r.f; });
      table(el, [
        { t: "#", num: true, f: (r) => r._rank },
        { t: FL, cls: "name", f: (r) => esc(r.name) },
        // the change first: on phones the table scrolls sideways
        { t: t("thChange"), num: true, f: (r) => `${bar(Math.abs(r.d), maxD, r.d >= 0 ? C.cat[0] : C.cat[4])}${sign(r.d)}` },
        { t: t("thBefore"), num: true, f: (r) => pctCell(r.before) },
        { t: t("thNow"), num: true, f: (r) => pctCell(r.wr) },
        { t: t("thOccurrences"), num: true, f: (r) => nf.format(r.n) },
      ], list, (r) => { state.faction = r.f; render(); }, state.faction);
    };
    show($("fa-up-table"), rows.filter((r) => r.d > 0).sort((a, b) => b.d - a.d || b.n - a.n).slice(0, 10));
    show($("fa-down-table"), rows.filter((r) => r.d < 0).sort((a, b) => a.d - b.d || b.n - a.n).slice(0, 10));
    $("fa-trend-led").textContent = state.period.endsWith("m") ? "" : `vs ${pr[0].slice(0, 4)}`;
    $("fa-trend-note").textContent = t("noteTrend", { range: `${pr[0]} – ${pr[1]}`, factions: FLP.toLowerCase() });
  }

  // ------------------------------------------------------------------ world map (Events tab)
  // events per country as a heat map; online events have no place on it. Bins instead of a
  // continuous scale: a few countries have hundreds of events, most of them only a few.
  const MAP_BINS = [[1, 1], [2, 5], [6, 20], [21, 50], [51, 150], [151, Infinity]];
  // events per million inhabitants (world / continent map, switch "Per million inhabitants"): [from, below]
  const PC_BINS = [[0, 0.2], [0.2, 0.5], [0.5, 1], [1, 2], [2, 5], [5, 10], [10, Infinity]];
  const nfv = (x) => (Number.isInteger(x) ? nf.format(x) : nf1.format(x));   // "0,5", "1", "10"
  const MAP_VIEW = { EU: [[19, 53], 4.2], NA: [[-98, 42], 2.6], SA: [[-60, -22], 2.4], AS: [[95, 30], 1.8], OC: [[145, -28], 3.2], AF: [[20, 2], 2.2] };
  function mixHex(a, b, w) {   // w = share of a
    const x = parseInt(a.slice(1), 16), y = parseInt(b.slice(1), 16);
    const ch = (s) => Math.round(((x >> s) & 255) * w + ((y >> s) & 255) * (1 - w));
    return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
  }
  let mapReady = false;
  // map stretched to the screen height: what is left of the window after the sticky header, the panel's title and note
  let mapExpanded = false;
  function sizeMap() {
    const el = $("ev-map"), top = document.querySelector(".top");
    const header = getComputedStyle(top).position === "sticky" ? top.offsetHeight : 0;
    el.style.height = mapExpanded ? `${Math.max(360, innerHeight - header - 140)}px` : "";
  }
  const MAP_ISO = new Set(window.WORLD_GEO ? window.WORLD_GEO.features.map((f) => f.properties.name) : []);
  const regionNames = window.Intl && Intl.DisplayNames ? new Intl.DisplayNames([S.locale], { type: "region" }) : null;
  const mapCountryName = (iso) => (D.countries[iso] ? countryName(iso) : (regionNames && regionNames.of(iso)) || iso);
  // centre and zoom showing one country: from the bounding box of its outline (zoom 1 = the whole world)
  // (fill = share of the map the country takes; the town map zooms in more and only to the biggest
  // polygon – the mainland, without Alaska or the Canary Islands)
  function countryView(iso, fill = 0.4, maxZoom = 10, mainland = false) {
    const f = window.WORLD_GEO.features.find((x) => x.properties.name === iso);
    if (!f) return null;
    const box = (polys) => {
      let x0 = 180, x1 = -180, y0 = 90, y1 = -90;
      for (const poly of polys) for (const [x, y] of poly[0]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      return [x0, x1, y0, y1];
    };
    const area = (b) => (b[1] - b[0]) * (b[3] - b[2]);
    const [x0, x1, y0, y1] = mainland
      ? f.geometry.coordinates.map((p) => box([p])).reduce((a, b) => (area(b) > area(a) ? b : a))
      : box(f.geometry.coordinates);
    return [[(x0 + x1) / 2, (y0 + y1) / 2], Math.max(1, Math.min(maxZoom, fill * Math.min(360 / Math.max(x1 - x0, 1), 160 / Math.max(y1 - y0, 1)))),
      [x0, x1, y0, y1]];
  }
  // A country's polygons in groups: polygons whose boxes are less than 3° apart belong together (Jutland + Zealand,
  // the islands of New Zealand, the Philippines or Japan). The town map shows the group with the most events and
  // the other groups with events in framed insets; the Canaries, Alaska and Hawaii always get one.
  const ALWAYS_INSET = { ES: [[-15.5, 28.3]], US: [[-150, 63], [-157, 20.5]] };
  const clusterCache = {};
  function countryClusters(iso) {
    if (clusterCache[iso]) return clusterCache[iso];
    const f = window.WORLD_GEO.features.find((x) => x.properties.name === iso);
    if (!f) return [];
    let groups = f.geometry.coordinates.map((poly) => {
      let x0 = 180, x1 = -180, y0 = 90, y1 = -90;
      for (const [x, y] of poly[0]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      return { box: [x0, x1, y0, y1], polys: [poly] };
    });
    const gap = (a, b) => Math.max(a[0] - b[1], b[0] - a[1], a[2] - b[3], b[2] - a[3]);
    for (let merged = true; merged;) {
      merged = false;
      for (let i = 0; i < groups.length && !merged; i++)
        for (let j = i + 1; j < groups.length && !merged; j++)
          if (gap(groups[i].box, groups[j].box) < 3) {
            const a = groups[i].box, b = groups[j].box;
            groups[i] = { box: [Math.min(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.max(a[3], b[3])],
              polys: groups[i].polys.concat(groups[j].polys) };
            groups.splice(j, 1);
            merged = true;
          }
    }
    groups.forEach((g, i) => { g.area = (g.box[1] - g.box[0]) * (g.box[3] - g.box[2]); g.map = `inset-${iso}-${i}`; });
    return (clusterCache[iso] = groups);
  }
  const inBox = (b, lon, lat) => lon >= b[0] - 1 && lon <= b[1] + 1 && lat >= b[2] - 1 && lat <= b[3] + 1;
  const insetMaps = new Set();

  function renderMap(idx) {
    if (!window.WORLD_GEO || !window.echarts) return;
    if (!mapReady) { echarts.registerMap("world", window.WORLD_GEO); mapReady = true; }
    const m = mapCounts(idx);
    // the world / a continent can be coloured by events per million inhabitants (countries with ≥ POP_MIN million)
    $("ev-map-mode").hidden = !!state.country;
    $("ev-map-mode").querySelectorAll("button").forEach((b) => b.classList.toggle("on", (b.dataset.m === "pc") === state.mapPerCapita));
    m.perCap = !state.country && state.mapPerCapita;
    m.pcValue = (iso) => (perCapitaOk(iso, m.counts[iso]) ? m.counts[iso] / popOf(iso) : null);
    const values = m.perCap ? Object.keys(m.counts).map(m.pcValue).filter((v) => v != null) : Object.values(m.cities || m.counts);
    m.max = Math.max(0, ...values);
    const bins = m.perCap ? PC_BINS.filter(([a], i) => i === 0 || a <= m.max) : MAP_BINS.filter(([a]) => a <= Math.max(1, m.max));
    mapNotes(m, values.length);
    m.view = state.country ? (m.cities ? countryView(state.country, 0.85, 40, true) : countryView(state.country)) : state.cont ? MAP_VIEW[state.cont] : null;
    const c = chart("ev-map");
    m.visualMap = mapLegend(bins, m.perCap, m.cities);
    m.layout = mapLayout(m.view, bins.length);
    if (m.cities) renderTownMap(c, m);
    else renderCountryMap(c, m);
  }
  // events per country on the map (counts), the online ones; a country selected: per town (cities, D.places =
  // [name, lat, lon]) and the events without a town
  function mapCounts(idx) {
    const counts = {};
    let online = 0, noTown = 0;
    for (const i of idx) { const k = E.country[i]; if (MAP_ISO.has(k)) counts[k] = (counts[k] || 0) + 1; else online++; }
    // a country is selected: circles per town instead of the coloured country
    const cities = state.country && D.places && E.place ? {} : null;
    if (cities) for (const i of idx) { const p = E.place[i]; if (p >= 0) cities[p] = (cities[p] || 0) + 1; else if (MAP_ISO.has(E.country[i])) noTown++; }
    return { counts, cities, online, noTown };
  }
  // the map's title led (towns / countries) and the note below it
  function mapNotes(m, n) {
    const nc = Object.keys(m.counts).length;
    $("ev-map-led").textContent = m.cities ? plural("townsN", n, nf.format(n)) : plural("countriesN", nc, nf.format(nc));
    // without a touch screen: how to zoom by the wheel, with the modifier of this platform only (Cmd on a Mac, else Ctrl)
    const wheelHint = navigator.maxTouchPoints > 0 || matchMedia("(any-pointer: coarse)").matches ? ""
      : " " + t("mapWheelZoom", { key: /Mac/.test(navigator.platform) ? "Cmd ⌘" : "Ctrl" });
    $("ev-map-note").textContent = (m.cities ? t("noteMapTowns") + (m.noTown ? " " + t("mapNoTown", { n: nf.format(m.noTown) }) : "")
      : (m.perCap ? t("noteMapPerCapita", { n: capitaMinEvents() }) : t("noteMap")) + (m.online ? " " + t("mapOnline", { n: nf.format(m.online) }) : "")) + wheelHint;
  }
  // the legend: one hue, light → dark (sequential); in dark mode the strongest bin is the brightest
  // (blue mixed with the panel colour for low counts, with the text colour for the highest ones)
  function mapLegend(bins, perCap, cities) {
    const shade = (i) => {
      const x = bins.length > 1 ? i / (bins.length - 1) : 1;
      return x <= 0.6 ? mixHex(C.cat[1], C.panel, 0.4 + (0.6 * x) / 0.6) : mixHex(C.cat[1], C.ink, 1 - (0.55 * (x - 0.6)) / 0.4);
    };
    return { type: "piecewise", left: 0, bottom: 0, orient: "vertical", itemWidth: 14, itemHeight: 10, itemGap: 4,
      textStyle: { color: C.ink2 }, showLabel: true, ...(cities ? { seriesIndex: 0 } : {}),
      pieces: bins.map(([a, b], i) => (perCap
        ? { gte: a, lt: b === Infinity ? undefined : b, color: shade(i),
          label: b === Infinity ? `${nfv(a)}+` : a === 0 ? `< ${nfv(b)}` : `${nfv(a)}–${nfv(b)}` }
        : { min: a, max: b === Infinity ? undefined : b, color: shade(i),
          label: b === Infinity ? `${a}+` : a === b ? `${a}` : `${a}–${b}` })), outOfRange: { color: C.edge } };
  }
  // where the map is drawn (`view`: [centre, zoom] or none = the whole world; `nBins`: the legend's rows)
  function mapLayout(view, nBins) {
    const narrow = $("ev-map").clientWidth < 600;   // phones: the legend goes below the map
    // phones, the whole world: the map in the middle between the top and the legend (bins × ~15 px) below it
    const mapMid = view ? "30%" : Math.round(($("ev-map").clientHeight - nBins * 15) / 2);
    return { roam: true,...(narrow ? { layoutCenter: ["50%", mapMid], layoutSize: "100%" } : {}), nameProperty: "name",
      center: view ? view[0] : narrow ? undefined : [12, 18], zoom: view ? view[1] : narrow ? 1 : 1.15, scaleLimit: { min: 1, max: 40 },
      itemStyle: { areaColor: C.edge, borderColor: C.panel, borderWidth: 0.6 } };
  }
  const mapEventsText = (n) => plural("eventsN", n, nf.format(n));
  // the country's mainland box (+8 %) fitted into the chart, whatever the chart's shape (a centre and zoom
  // assumed a wide map and left a tall phone map mostly empty). The proportions are kept: east–west
  // degrees are shortened by cos(latitude) like on a usual map, and the size is computed here, because
  // ECharts stretches the map when it is given all four edges.
  // rect = [left, top, width, height] in px (default: the whole chart minus 8 px around)
  function fitBox([x0, x1, y0, y1], rect) {
    const mapEl = $("ev-map");
    const px = 0.08 * (x1 - x0), py = 0.08 * (y1 - y0);
    const aspectScale = Math.cos((((y0 + y1) / 2) * Math.PI) / 180);
    const aspect = ((x1 - x0 + 2 * px) * aspectScale) / (y1 - y0 + 2 * py);   // width / height on screen
    const [L, T, W, H] = rect || [8, 8, mapEl.clientWidth - 16, mapEl.clientHeight - 16];
    return { boundingCoords: [[x0 - px, y1 + py], [x1 + px, y0 - py]], aspectScale, center: undefined, zoom: 1,
      layoutCenter: [L + W / 2, T + H / 2], layoutSize: aspect >= 1 ? Math.min(W, H * aspect) : Math.min(H, W / aspect) };
  }
  // the world or a continent: countries coloured by their events (or events per million inhabitants)
  function renderCountryMap(c, m) {
    const { counts, perCap, pcValue } = m;
    c.setOption({
      animation: false,
      tooltip: { ...tooltip(), trigger: "item", formatter: (p) => `<b>${esc(mapCountryName(p.name))}</b><br>${mapEventsText(counts[p.name] || 0)}`
        + (perCap && counts[p.name] ? `<br>${pcValue(p.name) != null ? t("mapPerMillion", { n: nf1.format(pcValue(p.name)) })
          : popOf(p.name) >= POP_MIN ? t("mapFewEvents", { n: capitaMinEvents() }) : t("mapSmallCountry")}` : "") },
      visualMap: m.visualMap,
      series: [{ type: "map", map: "world", ...m.layout, selectedMode: false,
        emphasis: { label: { show: false }, itemStyle: { areaColor: C.accent } },
        data: Object.entries(counts).filter(([name]) => !perCap || pcValue(name) != null).map(([name, n]) => ({ name, value: perCap ? pcValue(name) : n,
          itemStyle: name === state.country ? { borderColor: C.ink, borderWidth: 1.5 } : undefined })) }],
    }, true);
    c.off("click");
    c.on("click", (p) => {
      if (!counts[p.name]) return;
      state.cont = contOf(p.name); state.country = p.name; state.faction = null;
      render();
    });
  }
  // a country: a circle per town (area ∝ events), the main group of its polygons and insets for the others
  function renderTownMap(c, m) {
    // the biggest towns are drawn first so small ones stay on top
    const data = Object.entries(m.cities).sort((a, b) => b[1] - a[1])
      .map(([p, n]) => ({ name: D.places[p][0], value: [D.places[p][2], D.places[p][1], n] }));
    const { main, insets } = townGroups(data);
    const mapEl = $("ev-map");
    const { slots, mainRect, wide } = insetSlots(insets, mapEl.clientWidth - 16, mapEl.clientHeight - 16);
    registerInsets(insets);
    const countryStyle = { areaColor: mixHex(C.cat[1], C.panel, 0.12), borderColor: C.ink2, borderWidth: 1 };
    const inMain = (d) => !insets.some((g) => inBox(g.box, d.value[0], d.value[1]));
    c.setOption({
      animation: false,
      tooltip: { ...tooltip(), trigger: "item", formatter: (p) => p.componentType === "series"
        ? `<b>${esc(p.name)}</b><br>${mapEventsText(p.value[2])}`
        : `<b>${esc(mapCountryName(p.name))}</b><br>${mapEventsText(m.counts[p.name] || 0)}` },
      // the legend goes to the right when the insets take the left side
      visualMap: { ...m.visualMap, dimension: 2, seriesIndex: [0, ...insets.map((g, i) => i + 1)], ...(insets.length && wide ? { left: "right" } : {}) },
      geo: [{ map: "world", ...m.layout, ...(main ? fitBox(main.box, mainRect) : m.view && m.view[2] ? fitBox(m.view[2]) : {}), selectedMode: false, silent: false,
        emphasis: { disabled: true }, tooltip: { show: true }, regions: [{ name: state.country, itemStyle: countryStyle }] },
      ...insets.map((g, i) => ({ map: g.map, ...fitBox(g.box, [slots[i][0] + 6, slots[i][1] + 6, slots[i][2] - 12, slots[i][3] - 12]),
        roam: false, silent: true, z: 6, itemStyle: countryStyle }))],
      // the inset frames cover the main map below them
      graphic: insets.map((g, i) => ({ type: "rect", z: 5, shape: { x: slots[i][0], y: slots[i][1], width: slots[i][2], height: slots[i][3], r: 6 },
        style: { fill: C.panel, stroke: C.edge, lineWidth: 1 } })),
      series: [townScatter(0, main ? data.filter(inMain) : data, m.max),
        ...insets.map((g, i) => townScatter(i + 1, data.filter((d) => inBox(g.box, d.value[0], d.value[1])), m.max))],
    }, true);
    c.off("click");
  }
  // the main group of the country's polygons (most events, else the biggest) and up to 3 insets: other groups with
  // events + ALWAYS_INSET
  function townGroups(data) {
    const groups = countryClusters(state.country).map((g) => ({ ...g, n: data.reduce((a, d) => a + (inBox(g.box, d.value[0], d.value[1]) ? d.value[2] : 0), 0) }));
    const main = groups.reduce((a, g) => (!a || g.n > a.n || (g.n === a.n && g.area > a.area) ? g : a), null);
    const always = ALWAYS_INSET[state.country] || [];
    const insets = groups.filter((g) => g !== main && (g.n || always.some(([x, y]) => inBox(g.box, x, y))))
      .sort((a, b) => b.n - a.n).slice(0, 3);
    return { main, insets };
  }
  // the inset frames [left, top, width, height] and the main map's rect in a W × H chart: the insets in a strip on
  // the left of a wide map, at the top of a tall one (the legend is at the bottom left)
  function insetSlots(insets, W, H) {
    const wide = W >= H, gapPx = 8;
    const rowW = W - 48;   // a tall map's inset row leaves room for the zoom buttons on the right
    const strip = insets.length ? Math.round(wide ? Math.min(0.24 * W, 240) : Math.min(0.24 * H, 150)) : 0;
    const mainRect = wide ? [8 + strip + (strip ? gapPx : 0), 8, W - strip - (strip ? gapPx : 0), H]
      : [8, 8 + strip + (strip ? gapPx : 0), W, H - strip - (strip ? gapPx : 0)];
    // each frame shaped like its inset (width / height on screen, as in fitBox); wide maps stack them from the
    // bottom left, tall ones put them side by side from the top left
    const shape = ([x0, x1, y0, y1]) => ((x1 - x0) * 1.16 * Math.cos((((y0 + y1) / 2) * Math.PI) / 180)) / ((y1 - y0) * 1.16);
    const slots = [];
    let pos = wide ? 8 + H : 8;
    for (const g of insets) {
      const a = shape(g.box);
      if (wide) {
        const h = Math.min(H / insets.length - gapPx, (strip - 12) / a + 12);
        pos -= h;
        slots.push([8, pos, strip, h]);
        pos -= gapPx;
      } else {
        const w = Math.min(rowW / insets.length - gapPx, (strip - 12) * a + 12);
        slots.push([pos, 8, w, strip]);
        pos += w + gapPx;
      }
    }
    return { slots, mainRect, wide };
  }
  function registerInsets(insets) {
    for (const g of insets) if (!insetMaps.has(g.map)) {
      echarts.registerMap(g.map, { type: "FeatureCollection", features: [{ type: "Feature", properties: { name: state.country },
        geometry: { type: "MultiPolygon", coordinates: g.polys } }] });
      insetMaps.add(g.map);
    }
  }
  // the circles of the towns on map `geoIndex` (0 = the main one): the main map's circles stay under the inset frames
  // (z 5) when it is zoomed or moved, the insets' above them
  function townScatter(geoIndex, rows, max) {
    return { type: "scatter", coordinateSystem: "geo", geoIndex, z: geoIndex ? 7 : 2, data: rows, symbolSize: (v) => 6 + 30 * Math.sqrt(v[2] / Math.max(1, max)),
      itemStyle: { opacity: 0.85, borderColor: C.panel, borderWidth: 1 }, emphasis: { scale: 1.15 } };
  }

  // ------------------------------------------------------------------ Nemesis (Warhammer Underworlds)
  // D.nemesis: decks, abbr, edition, cards {name, type, decks}, lists {r: result index, d: deck indexes, c: card indexes or 0}
  const NEM = D.nemesis || null;
  // global "<format> only" switch: Warhammer Underworlds "Nemesis only", Kill Team "Classified only"
  // (offered when the data has that format; older data without meta.onlyFormat: Nemesis when there are decklists)
  const ONLY_FMT = E.format ? D.formats.indexOf(M.onlyFormat || (NEM ? "Nemesis" : null)) : -1;
  const deckName = (d) => NEM.decks[d];
  // decklists of the events in idx, optionally narrowed to a warband / a deck
  function nemLists(idx, narrow = true) {
    const inSet = new Uint8Array(E.name.length);
    for (const i of idx) inSet[i] = 1;
    const out = [];
    const L = NEM.lists;
    for (let k = 0; k < L.r.length; k++) {
      const j = L.r[k];
      if (!inSet[R.e[j]]) continue;
      if (narrow && state.nemWarband !== null && R.f[j] !== state.nemWarband) continue;
      if (narrow && state.nemDeck !== null && !L.d[k].includes(state.nemDeck)) continue;
      out.push(k);
    }
    return out;
  }
  // groups of decklists with their player count and win rate; key(k) → group key or null
  function nemGroups(lists, key) {
    const g = new Map();
    for (const k of lists) {
      const keys = key(k);
      for (const gk of keys) {
        const j = NEM.lists.r[k];
        const a = g.get(gk) || { key: gk, n: 0, w: 0, t: 0, l: 0, pod: 0 };
        a.n++; a.w += R.w[j]; a.t += R.t[j]; a.l += R.l[j];
        if (R.p[j] && R.p[j] <= 3 && R.n[j] >= 2) a.pod++;
        g.set(gk, a);
      }
    }
    return [...g.values()].map((a) => { const games = a.w + a.t + a.l; return { ...a, wr: games ? (100 * (a.w + a.t / 2)) / games : null }; });
  }
  function nemTop(rows, total) {
    rows.forEach((r) => { r.share = total ? (100 * r.n) / total : 0; });
    const list = state.nemSort === "wr"
      ? rows.filter((r) => r.n >= state.nemMin && r.wr != null).sort((a, b) => b.wr - a.wr || b.n - a.n)
      : rows.sort((a, b) => b.n - a.n || (b.wr ?? -1) - (a.wr ?? -1));
    return list.slice(0, 12).map((r, i) => ({ ...r, _rank: i + 1 }));
  }
  const pickDeck = (d) => `<a class="pick" data-deck="${d}" title="${esc(deckName(d))}">${esc(deckName(d))}</a>`;
  const pickWarband = (f) => (f < 0 ? "–" : `<a class="pick" data-warband="${f}">${esc(D.factions[f])}</a>`);
  const ownCards = (ds) => (ds.length === 1 && NEM.edition[ds[0]] === 1 ? `<span class="plus">+</span><span class="ab">${esc(t("nemOwnCards"))}</span>` : "");
  const decksCell = (ds) => ds.map(pickDeck).join(`<span class="plus">+</span>`) + ownCards(ds);
  // warband + decks on phones: the decks as abbreviations ("BA+RF", full names on hover), so the row fits
  const decksAbbrCell = (ds) => `<span class="long">${decksCell(ds)}</span><span class="short">`
    + ds.map((d) => `<a class="pick" data-deck="${d}" title="${esc(deckName(d))}">${esc(NEM.abbr[d])}</a>`).join(`<span class="plus">+</span>`)
    + ownCards(ds) + `</span>`;
  const wrCell = (r) => (r.wr == null ? "–" : `${bar(r.wr, 100, r.wr >= 50 ? C.cat[0] : C.cat[4])}${nf1.format(r.wr)} %`);
  // full = also wins / draws / losses / podiums (warband + decks, deck combinations)
  const nemCols = (first, full) => [
    { t: "#", num: true, f: (r) => r._rank }, ...first,
    { t: t("thOccurrences"), num: true, f: (r) => nf.format(r.n) },
    { t: t("thShare"), num: true, f: (r) => `${nf1.format(r.share)} %` },
    { t: t("thWinRate"), num: true, f: wrCell },
    ...(full ? [
      { t: t("thWins"), num: true, f: (r) => nf.format(r.w) },
      { t: t("thDraws"), num: true, f: (r) => nf.format(r.t) },
      { t: t("thLosses"), num: true, f: (r) => nf.format(r.l) },
      { t: t("thPodium"), num: true, f: (r) => nf.format(r.pod) },
    ] : []),
  ];
  function nemPairKey(k) { const d = NEM.lists.d[k]; return d.length === 2 ? [d.join(",")] : []; }

  function renderNemesis(idx) {
    const lists = nemLists(idx);
    const withCards = lists.filter((k) => NEM.lists.c[k]);
    // active drill-down filters
    const chips = [];
    if (state.nemWarband !== null) chips.push(`<button class="chip" data-clear="w">${esc(t("filterWarband", { name: D.factions[state.nemWarband] }))}<b>×</b></button>`);
    if (state.nemDeck !== null) chips.push(`<button class="chip" data-clear="d">${esc(t("filterDeck", { name: deckName(state.nemDeck) }))}<b>×</b></button>`);
    $("nem-filters").innerHTML = chips.join("");
    $("nem-summary").textContent = t("nemSummary", { lists: plural("listsN", lists.length, nf.format(lists.length)), cards: nf.format(withCards.length) });
    renderNemDecks(lists);
    renderNemCards(withCards);
  }
  // the warband + decks combinations, the deck combinations and the decks
  function renderNemDecks(lists) {
    const combos = nemTop(nemGroups(lists, (k) => [`${R.f[NEM.lists.r[k]]}|${NEM.lists.d[k].join(",")}`]), lists.length);
    $("nem-combo-led").textContent = nf.format(lists.length);
    table($("nem-combo-table"), nemCols([
      { t: t("thWarband"), cls: "name", f: (r) => pickWarband(+r.key.split("|")[0]) },
      { t: t("thDecks"), cls: "name", f: (r) => decksAbbrCell(r.key.split("|")[1].split(",").map(Number)) },
    ], true), combos);

    const pairLists = lists.filter((k) => NEM.lists.d[k].length === 2);
    const pairs = nemTop(nemGroups(pairLists, nemPairKey), pairLists.length);
    $("nem-pair-led").textContent = nf.format(pairLists.length);
    table($("nem-pair-table"), nemCols([{ t: t("thDecks"), cls: "name", f: (r) => decksCell(r.key.split(",").map(Number)) }], true), pairs);

    const decks = nemTop(nemGroups(lists, (k) => NEM.lists.d[k]), lists.length);
    $("nem-deck-led").textContent = `${nf.format(new Set(lists.flatMap((k) => NEM.lists.d[k])).size)} / ${NEM.decks.length}`;
    table($("nem-deck-table"), nemCols([{ t: t("thDeck"), cls: "name", f: (r) => `${pickDeck(r.key)} <span class="ab">${esc(NEM.abbr[r.key])}</span>` }]), decks);
  }
  // cards: how many complete decklists contain them; with a deck selected only that deck's cards
  // (a card found in several decks counts when the selected deck is one of them)
  function renderNemCards(withCards) {
    const counts = new Map();
    for (const k of withCards) for (const c of NEM.lists.c[k]) {
      if (state.nemDeck !== null && !NEM.cards.decks[c].includes(state.nemDeck)) continue;
      counts.set(c, (counts.get(c) || 0) + 1);
    }
    for (const type of [0, 1, 2]) {
      const rows = [...counts].filter(([c]) => NEM.cards.type[c] === type).sort((a, b) => b[1] - a[1]).slice(0, 12)
        .map(([c, n], i) => ({ _rank: i + 1, c, n, share: (100 * n) / withCards.length }));
      $(`nem-c${type}-led`).textContent = nf.format(withCards.length);
      table($(`nem-c${type}-table`), [
        { t: "#", num: true, f: (r) => r._rank },
        { t: t("thCard"), cls: "name", f: (r) => `<span title="${esc(NEM.cards.decks[r.c].map(deckName).join(", "))}">${esc(NEM.cards.name[r.c])}</span> <span class="ab">${esc(NEM.cards.decks[r.c].map((d) => NEM.abbr[d]).join("/"))}</span>` },
        { t: t("thLists"), num: true, f: (r) => nf.format(r.n) },
        { t: t("thShare"), num: true, f: (r) => `${bar(r.share, 100, C.cat[1])}${nf1.format(r.share)} %` },
      ], rows);
    }
  }
  // the two Nemesis tiles: most played deck and most played deck pair in the current region / year
  function nemesisTiles(idx) {
    if (!NEM) return [];
    const lists = nemLists(idx, false);
    const decks = nemGroups(lists, (k) => NEM.lists.d[k]).sort((a, b) => b.n - a.n);
    const pairLists = lists.filter((k) => NEM.lists.d[k].length === 2);
    const pairs = nemGroups(pairLists, nemPairKey).sort((a, b) => b.n - a.n);
    const d = decks[0], p = pairs[0];
    const dShare = d ? (100 * d.n) / lists.length : null, pShare = p ? (100 * p.n) / pairLists.length : null;
    const pd = p ? p.key.split(",").map(Number) : [];
    return [
      // the deck names may be cut short, the share stays visible (subRight)
      tile(C.accent, t("tileTopDeck"), d ? `<span title="${esc(deckName(d.key))}">${esc(NEM.abbr[d.key])}</span>` : "–",
        d ? `<span title="${esc(deckName(d.key))}">${esc(deckName(d.key))}</span>` : t("noData"), dShare, null,
        { shortName: t("tileTopDeckShort"), ...(d ? { subRight: `${nf1.format(dShare)} %` } : {}) }),
      tile(C.gold, t("tileTopPair"), p ? `<span title="${esc(pd.map(deckName).join(" + "))}">${esc(pd.map((x) => NEM.abbr[x]).join("+"))}</span>` : "–",
        p ? `<span title="${esc(pd.map(deckName).join(" + "))}">${esc(pd.map(deckName).join(" + "))}</span>` : t("noData"), pShare, null,
        { shortName: t("tileTopPairShort"), wrap: true, ...(p ? { subRight: `${nf1.format(pShare)} %` } : {}) }),
    ];
  }

  // ------------------------------------------------------------------ main render
  // Buttons: All, the newest year, the last 1 / 3 / 6 months (short labels on phones); older years in a
  // drop-down that shows the selected older year.
  // Phones show only the edition (without one: All, then the default), the newest year and the last 3 months;
  // the other periods are in an "Other" menu (CSS .wide / .older / .other; own buttons, not a <select>: big
  // enough to tap, and iOS zooms the page into a select with text under 16 px). All = period null.
  const PHONE_PERIODS = [EDITION ? "e2" : "all", NEWEST_YEAR, "3m"].filter(Boolean);
  const onPhone = (p) => PHONE_PERIODS.includes(p || "all");
  // periods that do not fit in one row (iPad portrait; fitFilters): the last 6 months go into the "Older" drop-down
  let foldPeriods = false;
  // hover texts: the edition and since when, the rolling periods from – to (periodRange, so exactly what is filtered)
  const dayFmt = new Intl.DateTimeFormat(S.locale, { dateStyle: "medium", timeZone: "UTC" });
  const day = (iso) => dayFmt.format(new Date(iso + "T00:00:00Z"));
  const periodHint = (p) => {
    if (p === "e2") return M.editionName ? t("hintEditionName", { name: M.editionName, from: day(EDITION) })
      : t("hintEditionN", { n: ordinal(M.editionNumber || 2), from: day(EDITION) });
    if (p && p.endsWith("m")) { const [a, b] = periodRange(p); return t("hintRolling", { from: day(a), to: day(b) }); }
    return "";
  };
  const titleAttr = (p) => (periodHint(p) ? ` title="${esc(periodHint(p))}"` : "");
  function renderPeriods() {
    const box = $("years");
    box.hidden = !PERIODS.length;
    if (box.hidden) return;
    const button = (p, label, short) => `<button data-p="${p || ""}" class="${state.period === p ? "on" : ""}${onPhone(p) ? "" : " wide"}"${titleAttr(p)}>`
      + (short ? `<span class="long">${esc(label)}</span><span class="short">${esc(short)}</span>` : esc(label)) + `</button>`;
    const folded = foldPeriods ? LAST_N.filter((n) => n === 6).map((n) => [`${n}m`, window.I18N.plural("lastMonthsShortN", n)]) : [];   // short: the drop-down is as wide as its longest item
    const older = [...folded, ...OLDER_YEARS.map((y) => [y, y])];
    const olderOn = older.some(([p]) => p === state.period);
    const other = [[null, t("allYears")], ...LAST_N.filter((n) => n !== 3).map((n) => [`${n}m`, window.I18N.plural("lastMonthsShortN", n)]),
      ...OLDER_YEARS.map((y) => [y, y])].filter(([p]) => !onPhone(p));
    const otherOn = other.some(([p]) => p === state.period);
    box.innerHTML = `<span class="lbl">${t("period")}</span>` + button(null, t("allYears"))
      + (EDITION ? button("e2", M.editionName || t("editionN", { n: ordinal(M.editionNumber || 2) }),
        M.editionName ? null : t("editionNShort", { n: ordinal(M.editionNumber || 2) })) : "")
      + (NEWEST_YEAR ? button(NEWEST_YEAR, NEWEST_YEAR) : "")
      + LAST_N.filter((n) => !folded.some(([p]) => p === `${n}m`)).map((n) => button(`${n}m`, window.I18N.plural("lastMonthsN", n), window.I18N.plural("lastMonthsShortN", n))).join("")
      + (older.length ? `<select class="older${olderOn ? " on" : ""}" aria-label="${esc(t("olderYears"))}">`
        + `<option value="" disabled ${olderOn ? "" : "selected"}>${esc(t("olderYears"))}</option>`
        + older.map(([p, label]) => `<option value="${p}" ${state.period === p ? "selected" : ""}${titleAttr(p)}>${esc(label)}</option>`).join("") + `</select>` : "")
      + `<span class="other"><button class="other-btn${otherOn ? " on" : ""}" aria-haspopup="true" aria-expanded="false">`
      + `${esc(otherOn ? other.find(([p]) => p === state.period)[1] : t("otherPeriods"))}</button>`
      + `<span class="other-menu" hidden>${other.map(([p, label]) =>
        `<button data-p="${p || ""}" class="${state.period === p ? "on" : ""}"${titleAttr(p)}>${esc(label)}</button>`).join("")}</span></span>`;
  }
  function toggleOtherMenu(open) {
    const btn = document.querySelector("#years .other-btn");
    if (!btn) return;
    btn.nextElementSibling.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
  }
  // the header filters in one row when they fit, else in two (CSS .top.stacked); phones have their own layout
  function fitFilters() {
    const top = document.querySelector(".top"), switches = document.querySelector(".switches");
    top.classList.remove("stacked", "title-stacked", "title-wrap", "switches-up");
    document.querySelector(".filters-right").appendChild(switches);
    if (foldPeriods) { foldPeriods = false; renderPeriods(); }
    if (window.innerWidth <= 640) return;
    // title, dates and Excel do not fit in one row (iPad portrait): the sources below the dates, Excel still beside
    // them; when even that does not fit, the title on its own row
    const row = [$("title"), $("subtitle"), $("switch-dash"), $("excel")].filter((e) => e.getClientRects().length);
    const titleWraps = () => row[row.length - 1].getBoundingClientRect().top >= row[0].getBoundingClientRect().bottom - 4;
    if (titleWraps()) top.classList.add("title-stacked");
    if (titleWraps()) top.classList.add("title-wrap");
    const oneRow = (els) => {
      const mids = els.filter((e) => e.getClientRects().length).map((e) => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; });
      return Math.max(...mids) - Math.min(...mids) <= 8;
    };
    fitFilterRows(top, switches, oneRow);
    // the periods still take two rows (iPad portrait): the last 6 months into the "Older" drop-down
    if (!oneRow([...$("years").children]) && LAST_N.includes(6)) {
      foldPeriods = true;
      renderPeriods();
      top.classList.remove("stacked", "switches-up");
      document.querySelector(".filters-right").appendChild(switches);
      fitFilterRows(top, switches, oneRow);
    }
  }
  function fitFilterRows(top, switches, oneRow) {
    if (oneRow([$("crumbs"), ...$("years").children, ...switches.children])) return;
    // filters do not fit in one row (iPad landscape): the switches up beside the tabs, the region with the periods below –
    // one row less than the stacked arrangement; when even that does not fit, the stacked one
    if (switches.offsetParent) {
      top.classList.add("switches-up");
      $("tabs-row").appendChild(switches);
      if ($("tabs").scrollWidth <= $("tabs").clientWidth && oneRow([...switches.children]) && oneRow([$("crumbs"), ...$("years").children])) return;
      top.classList.remove("switches-up");
      document.querySelector(".filters-right").appendChild(switches);
    }
    top.classList.add("stacked");
  }
  function render() {
    MONTHS = periodMonths(state.period);
    RANGE = periodRange(state.period);
    writeHash();
    renderPeriods();
    $("nem-only").setAttribute("aria-checked", String(state.formatOnly));
    $("gt-only").setAttribute("aria-checked", String(state.gtOnly));
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.view === state.view));
    document.querySelectorAll("section.view").forEach((s) => (s.hidden = s.dataset.view !== state.view));
    renderCrumbs();
    fitFilters();
    const idx = regionEvents();
    renderTiles(idx);
    ({ overview: renderOverview, events: renderEvents, players: renderPlayers, factions: renderFactions, nemesis: renderNemesis })[state.view](idx);
    Object.values(charts).forEach((c) => c.resize());
  }

  // game -> background tint (style.css html[data-game]); exact names only (a game's other dashboards must not share it)
  const GAME_TINT = { "warhammer underworlds": "underworlds", "age of sigmar": "aos", "warhammer age of sigmar": "aos",
    "kill team": "killteam", "warhammer 40000 kill team": "killteam", "warhammer 40000": "40k", "magic the gathering": "mtg",
    "age of sigmar spearhead": "spearhead", "warcry": "warcry", "blood bowl": "bloodbowl", "horus heresy": "heresy",
    "middleearth sbg": "mesbg", "warhammer the old world": "tow" };

  // the other dashboards (window.TOURNEY_LINKS from dashboards.js, made by links.py): a drop-down beside the title
  function renderDashLinks() {
    const links = window.TOURNEY_LINKS || [];
    $("switch-dash").hidden = !links.length;
    $("dash-btn").setAttribute("aria-label", t("otherDashboards"));
    $("dash-btn").title = t("otherDashboards");
    $("dash-menu").innerHTML = links.map((l) => `<a href="${esc(l.href)}">${esc(l.home ? t("siteName") : l.label)}</a>`).join("");
  }
  function toggleDashMenu(open) {
    $("dash-menu").hidden = !open;
    $("dash-btn").setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {   // under the button, but not out of the window
      const m = $("dash-menu");
      m.style.left = "0";
      const over = m.getBoundingClientRect().right - (document.documentElement.clientWidth - 16);
      if (over > 0) m.style.left = -Math.min(over, m.getBoundingClientRect().left - 16) + "px";
    }
  }

  function init() {
    // Kill Team: the Formats notes (Overview, Events) add that Classified / Declassified exist only since KT 2024
    if (M.onlyFormat === "Classified") document.querySelectorAll('[data-i18n="noteFormats"]').forEach((el) => { el.dataset.i18n = "noteFormatsKT"; });
    window.I18N.apply();
    const tint = GAME_TINT[M.game.toLowerCase().replace(/[^a-z0-9 ]/g, "").replace(/\s+/g, " ").trim()];
    if (tint) document.documentElement.dataset.game = tint;
    document.title = t("pageTitle", { game: M.game });
    renderDashLinks();   // the game's name and the subtitle are in index.html (generate.fill_header)
    $("tab-factions").textContent = FLP;
    const xlsx = M.excel && (M.excel[window.I18N.lang] || M.excel.en);
    if (xlsx) { const a = $("excel"); a.href = xlsx; a.hidden = false; }
    renderFooter();
    renderBanner();
    document.querySelectorAll("#tabs button").forEach((b) => b.addEventListener("click", () => { state.view = b.dataset.view; render(); }));
    document.querySelectorAll(".panel[data-goto] .led").forEach((l) => l.addEventListener("click", () => {
      state.view = l.closest(".panel").dataset.goto; render(); window.scrollTo({ top: 0 });
    }));
    initFactionControls();
    initMenus();
    initSwitches();
    if (NEM) initNemesis();   // the Nemesis tab is in index.html only then (generate.fill_header)
    initMap();
    // redraw when the OS switches between light and dark mode
    window.matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => { readColors(); render(); });
    readHash();
    if (!["overview", "events", "players", "factions", ...(NEM ? ["nemesis"] : [])].includes(state.view)) state.view = "overview";
    render();
  }
  // the footer: sources, excluded events and results, decklists, and the optional extra line
  function renderFooter() {
    const skipped = Object.entries(M.skipped || {}).map(([k, v]) => `${S.skip[k] || k}: ${v}`).join(", ");
    const perSource = D.sources.map((s) => `${s}: ${nf.format((M.sourceCounts || {})[s] || 0)}`).join(", ");
    const facOut = Object.entries(M.factionExcluded || {}).filter(([, n]) => n)
      .map(([k, n]) => (S.factionOut[k] || k).replace("{n}", nf.format(n)).replace("{min}", M.minFactionField)).join(", ");
    $("footer").innerHTML = [
      t("generatedFrom", { date: M.generated, sources: D.sources.join(", ") }),
      D.sources.length > 1 && t("eventsBySource", { list: perSource }),
      skipped && t("skippedEvents", { list: skipped }),
      M.notFetched && t("notFetched", { n: nf.format(M.notFetched) }),
      M.unknownCountries && M.unknownCountries.length && t("unknownCountries", { list: M.unknownCountries.join(", ") }),
      facOut && t("factionExcluded", { list: facOut, of: (S.factionOf || {})[FL_KEY] || S.factionOf.Faction }),
      NEM && M.decklists && t("decklistsFooter", { n: nf.format(M.decklists.recognised), nem: nf.format(M.decklists.nemesis) }),
      footerExtra(),
    ].filter(Boolean).map(esc).join("<br>");
  }
  // the optional promo strip from dashboards.json (window.TOURNEY_BANNER in dashboards.js, see links.py): a link above
  // the tiles, shown until its "until" (an ISO date-time with offset; the reader's clock decides)
  function renderBanner() {
    const b = window.TOURNEY_BANNER;
    const text = b && b.text && (b.text[window.I18N.lang] || b.text.en);
    if (!text || !b.url || (b.until && !(Date.now() < Date.parse(b.until)))) return;
    const a = $("promo");
    a.href = b.url;
    a.innerHTML = '<span class="promo-dot"></span><span>' + esc(text) + '</span><svg class="promo-go" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 6h8M6.5 2.5 10 6l-3.5 3.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    a.hidden = false;
  }
  // the optional extra line from dashboards.json (window.TOURNEY_FOOTER in dashboards.js, see links.py), the last
  // line of the footer; "[sources]" = this dashboard's sources ("A, B, or C" / "A, B nebo C"), "[game]" = the game's name
  function footerExtra() {
    const extra = window.TOURNEY_FOOTER;
    const line = extra && (extra[window.I18N.lang] || extra.en);
    if (!line) return null;
    const srcList = window.Intl && Intl.ListFormat
      ? new Intl.ListFormat(window.I18N.lang, { type: "disjunction" }).format(D.sources) : D.sources.join(", ");
    return line.split("[sources]").join(srcList).split("[game]").join(M.game);
  }
  // the Factions tab: minimum entries, winners & losers minimum, sorting, the legality switch
  function initFactionControls() {
    $("fa-min").addEventListener("input", (e) => { state.minN = +e.target.value; $("fa-min-out").textContent = state.minN; render(); });
    $("fa-trend-min").value = state.trendMin;
    $("fa-trend-min-out").textContent = state.trendMin;
    $("fa-trend-min").addEventListener("input", (e) => { state.trendMin = +e.target.value; $("fa-trend-min-out").textContent = state.trendMin; render(); });
    $("fa-sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });
    if (!LEGAL) return;
    $("fa-legal").hidden = false;
    $("fa-legal-note").hidden = false;
    if (CLASSIFIED) {   // Kill Team: Všechny | Classified | Declassified
      $("fa-legal").querySelector('[data-l="legal"]').textContent = t("classifiedOnly");
      $("fa-legal").querySelector('[data-l="legacy"]').textContent = t("declassifiedOnly");
      $("fa-legal-note").textContent = t("noteClassified");
    }
    $("fa-legal").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b) { state.legal = b.dataset.l; render(); }
    });
  }
  // the periods (with the phones' "Other" menu) and the other dashboards' menu
  function initMenus() {
    $("years").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b && b.classList.contains("other-btn")) { toggleOtherMenu(b.getAttribute("aria-expanded") !== "true"); return; }
      if (b) { state.period = b.dataset.p || null; render(); }
    });
    // the phones' "Other" menu closes on a tap elsewhere or Escape
    document.addEventListener("click", (e) => { if (!e.target.closest("#years .other")) toggleOtherMenu(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") toggleOtherMenu(false); });
    // the other dashboards' menu: the same
    $("dash-btn").addEventListener("click", () => toggleDashMenu($("dash-btn").getAttribute("aria-expanded") !== "true"));
    document.addEventListener("click", (e) => { if (!e.target.closest("#switch-dash")) toggleDashMenu(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") toggleDashMenu(false); });
    $("years").addEventListener("change", (e) => {
      if (e.target.tagName === "SELECT") { state.period = e.target.value || null; render(); }
    });
  }
  // the faction tile's best / most played toggle, the "<format> only" and "GT only" switches
  function initSwitches() {
    $("tiles").addEventListener("click", (e) => {
      if (!e.target.closest(".tile.toggle")) return;
      state.tileFaction = state.tileFaction === "best" ? "played" : "best";
      renderTiles(regionEvents());
    });
    if (ONLY_FMT >= 0) {
      const sw = $("nem-only"), f = D.formats[ONLY_FMT];
      sw.hidden = false;
      window.I18N.setText(sw.querySelector("span"), t("formatOnly", { f }), f);   // phones: just the format
      sw.title = t("formatOnlyHint", { f });
      sw.addEventListener("click", () => { state.formatOnly = !state.formatOnly; render(); });
    }
    if (HAS_GT) {
      const sw = $("gt-only");
      sw.hidden = false;
      sw.title = t("gtOnlyHint");
      sw.addEventListener("click", () => { state.gtOnly = !state.gtOnly; render(); });
    }
  }
  function initNemesis() {
    $("nem-min").addEventListener("input", (e) => { state.nemMin = +e.target.value; $("nem-min-out").textContent = state.nemMin; render(); });
    $("nem-sort").addEventListener("change", (e) => { state.nemSort = e.target.value; render(); });
    // drill-down: click a warband or a deck in any Nemesis table; × on a chip clears it
    document.querySelector('section[data-view="nemesis"]').addEventListener("click", (e) => {
      const a = e.target.closest("[data-deck],[data-warband],[data-clear]");
      if (!a) return;
      if (a.dataset.deck !== undefined) state.nemDeck = +a.dataset.deck;
      else if (a.dataset.warband !== undefined) state.nemWarband = +a.dataset.warband;
      else if (a.dataset.clear === "w") state.nemWarband = null;
      else state.nemDeck = null;
      render();
    });
  }
  // the Events tab: the map's mode, the event search, resizing, the map's zoom and its stretching
  function initMap() {
    $("ev-map-mode").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b) { state.mapPerCapita = b.dataset.m === "pc"; renderMap(regionEvents()); }
    });
    $("ev-search").addEventListener("input", (e) => { state.search = e.target.value; renderEventList(regionEvents()); });
    window.addEventListener("resize", () => {
      fitFilters();
      fitTiles();
      legendRoom.refit();
      if (mapExpanded) sizeMap();
      Object.values(charts).forEach((c) => c.resize());
      Object.values(stackRefits).forEach((refit) => refit());
      if (state.view === "events" && (state.country || !state.cont)) renderMap(regionEvents());   // sizes in pixels (town map, world on phones)
    });
    initMapZoom();
    initMapExpand();
  }
  function initMapZoom() {
    // roam true also zooms by the mouse wheel, which would take the page's scrolling over the map – a plain wheel
    // is stopped before it reaches ECharts (its inner div), so the page still scrolls; with Ctrl (Windows) / Cmd (Mac)
    // – and a Mac trackpad pinch, which the browser sends as a wheel with Ctrl – it zooms the map, not the page
    ["wheel", "mousewheel", "DOMMouseScroll"].forEach((type) => $("ev-map").addEventListener(type, (e) => {
      if (e.ctrlKey || e.metaKey) e.preventDefault();
      else e.stopPropagation();
    }, { capture: true, passive: false }));
    // zoom buttons (+ / −) around the current centre; not below zoom 1 (the whole map as first drawn)
    document.querySelector(".map-zoom").addEventListener("click", (e) => {
      const b = e.target.closest("button"), c = charts["ev-map"];
      if (!b || !c) return;
      const o = c.getOption(), geo = o.geo && o.geo.length;
      const zoom = Math.min(40, Math.max(1, ((geo ? o.geo[0].zoom : o.series[0].zoom) || 1) * (b.dataset.z === "in" ? 1.5 : 1 / 1.5)));
      c.setOption(geo ? { geo: [{ zoom }] } : { series: [{ zoom }] });
    });
    document.querySelectorAll(".map-zoom button").forEach((b) => { b.title = t(b.dataset.z === "in" ? "zoomIn" : "zoomOut"); b.setAttribute("aria-label", b.title); });
  }
  // the button in the map's title stretches it to the screen height (minus the sticky header) and back
  function initMapExpand() {
    const expand = $("ev-map-expand");
    const expandLabel = () => { expand.title = t(mapExpanded ? "mapCollapse" : "mapExpand"); expand.setAttribute("aria-label", expand.title);
      expand.setAttribute("aria-pressed", String(mapExpanded)); };
    expandLabel();
    expand.addEventListener("click", () => {
      mapExpanded = !mapExpanded;
      sizeMap();
      expandLabel();
      if (charts["ev-map"]) charts["ev-map"].resize();
      renderMap(regionEvents());
      if (mapExpanded) {
        const top = document.querySelector(".top"), sticky = getComputedStyle(top).position === "sticky";
        window.scrollTo({ top: expand.closest(".panel").getBoundingClientRect().top + scrollY - (sticky ? top.offsetHeight : 0) - 8 });
      }
    });
  }
  init();
})();
