/* Landing page "Warhammer Statistics". Data: window.LANDING_DATA (data.js, made by landing.py), texts: window.I18N. */
(function () {
  "use strict";
  const D = window.LANDING_DATA;
  const { t, plural, S, nameIndex: NI } = window.I18N;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const nf = new Intl.NumberFormat(S.locale);
  const nf1 = new Intl.NumberFormat(S.locale, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
  const C = {};
  function readColors() {
    Object.assign(C, { ink: css("--ink"), ink2: css("--ink-2"), edge: css("--panel-edge"), panel: css("--panel"),
      blue: css("--c2"), accent: css("--accent"), other: css("--other"), tooltipBg: css("--tooltip-bg"),
      cat: ["--c1", "--c2", "--c3", "--c4", "--c5"].map(css) });
  }
  const GAME_COLORS = { "warhammer-40000": "#d9480f", "age-of-sigmar": "#1c7ed6", "age-of-sigmar-spearhead": "#15aabf",
    "kill-team": "#2f9e44", "warhammer-underworlds": "#7048e8", "the-old-world": "#c2255c", "middle-earth": "#f59f00",
    "blood-bowl": "#868e96", "horus-heresy": "#8d6e63", "warcry": "#82c91e" };
  const color = (g) => GAME_COLORS[g.key] || C.other;
  const BIG = ["warhammer-40000", "age-of-sigmar"];
  // the games of the whole page (the "without 40K and AoS" switch)
  const shownGames = () => D.games.filter((g) => !state.small || !BIG.includes(g.key));
  const links = window.TOURNEY_LINKS || [];
  const gameName = (g) => {
    const l = links.find((x) => x.key === g.key);
    return `<span class="lp-dot" style="background:${color(g)}"></span>${l ? `<a href="${esc(l.href)}">${esc(g.name)}</a>` : esc(g.name)}`;
  };

  // ------------------------------------------------------------------ periods
  const addMonths = (k, n) => {
    const x = +k.slice(0, 4) * 12 + +k.slice(5, 7) - 1 + n;
    return `${Math.floor(x / 12)}-${String((x % 12) + 1).padStart(2, "0")}`;
  };
  const monthRange = (a, b) => { const r = []; for (let k = a; k <= b; k = addMonths(k, 1)) r.push(k); return r; };
  const END = D.meta.end.slice(0, 7);
  // calendar years, newest first; the year of the newest data only from its April on (before that the last
  // 3 months say the same)
  const YEARS = (() => {
    const out = [];
    for (let y = +END.slice(0, 4); y >= +D.meta.start.slice(0, 4); y--) {
      if (y < +END.slice(0, 4) || +END.slice(5) >= 4) out.push(String(y));
    }
    return out;
  })();
  const state = { period: "3m", small: false, perCapita: false, falling: false, tilePerCapita: false };
  // the months of the selected period, of the periods it is compared with and of the trend line
  function windows() {
    if (state.period === "all") {   // everything: there is no period to compare with (`ago` is null)
      const cur = monthRange(D.meta.start.slice(0, 7), END);
      return { cur, ago: null, prev: null, trend: cur };
    }
    if (state.period === "3m") {
      const cur = monthRange(addMonths(END, -2), END);
      return { cur, ago: cur.map((k) => addMonths(k, -12)), prev: cur.map((k) => addMonths(k, -3)), trend: monthRange(addMonths(END, -14), END) };
    }
    const last = state.period === END.slice(0, 4) ? END : `${state.period}-12`;
    const cur = monthRange(`${state.period}-01`, last);
    return { cur, ago: cur.map((k) => addMonths(k, -12)), prev: null, trend: cur };
  }
  const monthLabel = (k) => `${S.months[+k.slice(5) - 1]} ${k.slice(0, 4)}`;
  const rangeLabel = (m) => (m[0].slice(0, 4) === m[m.length - 1].slice(0, 4)
    ? `${S.months[+m[0].slice(5) - 1]}–${monthLabel(m[m.length - 1])}` : `${monthLabel(m[0])} – ${monthLabel(m[m.length - 1])}`);

  // ------------------------------------------------------------------ sums
  function sum(games, months) {
    const s = { e: 0, p: 0, k: 0 };
    for (const g of games) for (const m of months) { const a = g.months[m]; if (a) { s.e += a[0]; s.p += a[1]; s.k += a[2]; } }
    return s;
  }

  // ------------------------------------------------------------------ tables
  function table(el, cols, rows, foot) {
    const cls = (c) => `${c.num ? "num" : ""}${c.wide ? " lp-wide" : ""}`;
    const cells = (r, row) => `<tr class="${row}">${cols.map((c) => `<td class="${cls(c)}">${c.f(r)}</td>`).join("")}</tr>`;
    el.innerHTML = rows.length ? `<table><thead><tr>${cols.map((c) => `<th class="${cls(c)}">${c.t}</th>`).join("")}</tr></thead>`
      + `<tbody>${rows.map((r) => cells(r, "")).join("")}${foot ? cells(foot, "lp-total") : ""}</tbody></table>` : `<p class="note">${t("empty")}</p>`;
  }
  // a column header with a shorter one for phones
  const both = (long, short) => `<span class="lp-long">${long}</span><span class="lp-short">${short}</span>`;
  const value = (x) => (x == null ? "–" : x >= 100 ? nf.format(Math.round(x)) : nf1.format(x));
  function change(a, b) {
    if (a == null || !b) return '<span class="lp-flat">–</span>';
    const d = Math.round(((a - b) / b) * 100);
    if (!d) return '<span class="lp-flat">→ 0 %</span>';
    return d > 0 ? `<span class="lp-up">▲ +${nf.format(d)} %</span>` : `<span class="lp-down">▼ −${nf.format(-d)} %</span>`;
  }
  function spark(vals) {
    const nums = vals.filter((x) => x != null);
    if (nums.length < 2) return "";
    const min = Math.min(...nums), span = Math.max(...nums) - min || 1, W = 110, H = 28, P = 3;
    const pts = vals.map((x, i) => (x == null ? null : [P + (i * (W - 2 * P)) / (vals.length - 1), H - P - ((x - min) / span) * (H - 2 * P)])).filter(Boolean);
    const last = pts[pts.length - 1];
    return `<svg class="lp-spark" viewBox="0 0 ${W} ${H}" aria-hidden="true"><path d="${pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ")}"/>`
      + `<circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="2.6"/></svg>`;
  }
  // one comparison table; `val` makes the number from the sums of a window of months
  function compare(el, head, val, w) {
    const row = (games, name) => {
      // over everything a game counts only from its first month, not from the oldest game's
      const first = games.flatMap((g) => Object.keys(g.months)).sort()[0];
      const since = (months) => (w.ago ? months : months.filter((k) => k >= first));
      const cur = sum(games, w.cur), ago = w.ago && sum(games, w.ago), prev = w.prev && sum(games, w.prev);
      return { name, cur, ago, prev, v: val(cur, since(w.cur)), a: ago && val(ago, w.ago), p: prev && val(prev, w.prev),
        trend: since(w.trend).map((k) => { const m = [addMonths(k, -2), addMonths(k, -1), k]; return val(sum(games, m), m); }) };
    };
    const games = shownGames();
    const rows = games.map((g) => ({ ...row([g], gameName(g)), game: true })).filter((r) => r.cur.e || (r.ago && r.ago.e) || (r.prev && r.prev.e))
      .sort((a, b) => b.cur.e - a.cur.e);
    const low = (r) => (r.game && (r.cur.e < 6 || (r.ago && r.ago.e < 6)) ? '<span class="lp-flat">*</span>' : "");
    const sub = (text, months) => `${text}<br><span class="lp-flat lp-long">${rangeLabel(months)}</span>`;
    const cols = [{ t: t("lpGame"), f: (r) => r.name },
      { t: sub(both(head, w.ago ? t("lpNow") : t("allYears")), w.cur), num: 1, f: (r) => value(r.v) + low(r) }];
    if (w.ago) {
      cols.push({ t: sub(t(w.prev ? "lpSameLastYear" : "lpYearBefore"), w.ago), num: 1, wide: 1, f: (r) => value(r.a) },
        { t: both(t("lpYoY"), t("lpYoYShort")), num: 1, f: (r) => change(r.v, r.a) });
    }
    if (w.prev) {
      cols.push({ t: sub(t("lpPrevious"), w.prev), num: 1, wide: 1, f: (r) => value(r.p) }, { t: both(t("lpVsPrevious"), t("lpVsPreviousShort")), num: 1, f: (r) => change(r.v, r.p) });
    }
    cols.push({ t: t("lpTrend"), num: 1, wide: 1, f: (r) => spark(r.trend) });
    table(el, cols, rows, row(games, t(state.small ? "lpTotal" : "lpAllGames")));
  }

  // ------------------------------------------------------------------ tiles
  // as the dashboards' tiles (app.js): `name` / `short` for phones, the value, one or two lines below
  function tile(color, name, val, subs, extra = {}) {
    const title = extra.short ? `<span class="long">${esc(name)}</span><span class="short">${esc(extra.short)}</span>` : esc(name);
    return `<div class="tile${extra.toggle ? " toggle" : ""}"${extra.toggle ? ` data-toggle="${extra.toggle}" title="${esc(t(extra.hint))}"` : ""} style="--tc:${color}">`
      + `<div class="row"><span class="name">${title}${extra.toggle ? '<span class="flip">⇄</span>' : ""}</span>`
      // thousands separators (cs: no-break space) get a span so phones can narrow them
      + `<span class="val">${val.replace(/[\u00a0\u202f]/g, '<span class="ts">$&</span>')}</span></div>`
      + `<div class="sub stack">${subs.map((s) => `<span>${s}</span>`).join("")}</div></div>`;
  }
  const signed = (d) => `${d > 0 ? "+" : d < 0 ? "−" : ""}${nf.format(Math.abs(d))} %`;
  const growth = (a, b) => Math.round(((a - b) / b) * 100);
  const yoy = (a, b) => (b ? t("lpTileYoY", { c: signed(growth(a, b)) }) : "");
  // the game whose events grew (or fell) most against a year before; games with few events would only show noise
  const GROWTH_MIN_EVENTS = 20;
  function growthTile(w) {
    const found = shownGames().map((g) => ({ g, e: sum([g], w.cur).e, a: w.ago ? sum([g], w.ago).e : 0 }))
      .filter((x) => x.e >= GROWTH_MIN_EVENTS && x.a >= GROWTH_MIN_EVENTS)
      .map((x) => ({ ...x, d: growth(x.e, x.a) }))
      .sort((a, b) => (state.falling ? a.d - b.d : b.d - a.d))[0];
    return tile(C.cat[4], t(state.falling ? "lpTileFalling" : "lpTileGrowing"), found ? signed(found.d) : "–",
      found ? [esc(found.g.name), plural("eventsN", found.e, nf.format(found.e))] : [w.ago ? "" : t("lpTileNoCompare")],
      { toggle: "falling", hint: "lpTileToggle", short: t(state.falling ? "lpTileFallingShort" : "lpTileGrowingShort") });
  }
  // share of events per source in the selected period, as the dashboards' Sources tile
  const srcColor = (i) => C.cat[i % 5];
  function sourceCounts(w) {
    const counts = D.sources.map(() => 0);
    for (const g of shownGames()) for (const m of w.cur) (g.src[m] || []).forEach((n, i) => { counts[i] += n; });
    return counts;
  }
  function sourcesTile(counts) {
    const total = counts.reduce((a, b) => a + b, 0) || 1;
    const shown = D.sources.map((s, i) => i).filter((i) => counts[i] > 0).sort((a, b) => counts[b] - counts[a]);
    const share = (n) => (Math.round((100 * n) / total) ? nf.format(Math.round((100 * n) / total)) : "&lt;\u00a01");
    const legend = shown.map((i) => `<span title="${esc(D.sources[i])}: ${nf.format(counts[i])}"><i class="sw" style="background:${srcColor(i)}"></i>`
      + `${esc(D.sourcesShort[i])} ${share(counts[i])} %</span>`).join("");
    return `<div class="tile tile-sources" style="--tc:${C.other}"><div class="row"><span class="name">${esc(t("tileSources"))}</span>`
      + `<span class="val">${nf.format(shown.length)}</span></div>`
      + `<div class="src-body"><div class="src-donut" id="src-donut"></div><div class="src-legend">${legend}</div></div></div>`;
  }
  // the two countries with the most events, on click with the most events per million inhabitants (as in the map)
  function countriesTile(countries, events) {
    const perMillion = (r) => r.e / popOf(r.iso);
    const top = state.tilePerCapita
      ? countries.filter((r) => perCapitaOk(r.iso, r.e)).sort((a, b) => perMillion(b) - perMillion(a))
      : countries;
    const lines = top.slice(0, 2).map((r) => `${esc(countryName(r.iso))} ${(state.tilePerCapita
      ? t("lpTilePerMillion", { n: nf1.format(perMillion(r)) }) : pct(r.e, events)).replace(/ /g, "\u00a0")}`);
    return tile(C.cat[3], t("tileCountries"), nf.format(countries.length), lines,
      { toggle: "tilePerCapita", hint: "lpTileCountriesToggle" });
  }
  function renderTiles(w, countries) {
    const cur = sum(shownGames(), w.cur), ago = w.ago ? sum(shownGames(), w.ago) : { e: 0, p: 0, k: 0 };
    const avg = (s) => (s.k ? s.p / s.k : null);
    const counts = sourceCounts(w);
    if (charts["src-donut"]) { charts["src-donut"].dispose(); delete charts["src-donut"]; }   // the element is replaced
    $("tiles").innerHTML = [
      tile(C.cat[1], t("tileEvents"), nf.format(cur.e), [yoy(cur.e, ago.e)]),
      tile(C.cat[0], t("tileAttendance"), nf.format(cur.p), [yoy(cur.p, ago.p)], { short: t("tileAttendanceShort") }),
      tile(C.cat[2], t("tileAvg"), avg(cur) ? nf1.format(avg(cur)) : "–",
        [avg(ago) ? t("lpTileAgo", { v: nf1.format(avg(ago)) }) : ""], { short: t("tileAvgShort") }),
      countriesTile(countries, cur.e),
      growthTile(w),
      sourcesTile(counts),
    ].join("");
    fitTiles();
    chart("src-donut").setOption({
      animation: false,
      tooltip: { ...tooltip(), trigger: "item", formatter: (p) => `${esc(p.name)}<br>${nf.format(p.value)} (${nf1.format(p.percent)} %)` },
      series: [{ type: "pie", radius: ["48%", "88%"], label: { show: false }, labelLine: { show: false }, emphasis: { scaleSize: 3 },
        itemStyle: { borderColor: C.panel, borderWidth: 2 },
        data: D.sources.map((s, i) => ({ name: s, value: counts[i], itemStyle: { color: srcColor(i) } })).filter((x) => x.value) }],
    }, true);
  }
  // a value that does not fit beside the tile name makes the tile look as on phones (as in the dashboards)
  function fitTiles() {
    document.querySelectorAll("#tiles .tile").forEach((el) => {
      el.classList.remove("tighter");
      const row = el.querySelector(".row");
      if (row.scrollWidth > row.clientWidth + 1) el.classList.add("tighter");
    });
  }

  // ------------------------------------------------------------------ charts
  const charts = {};
  const chart = (id) => charts[id] || (charts[id] = echarts.init($(id)));
  const tooltip = () => ({ backgroundColor: C.tooltipBg, borderColor: C.edge, textStyle: { color: C.ink, fontSize: 13 }, confine: true });
  const pct = (v, total) => {
    if (!total) return "–";
    const p = (v / total) * 100;
    return `${p > 0 && p < 0.1 ? `< ${nf1.format(0.1)}` : p < 10 ? nf1.format(p) : nf.format(Math.round(p))} %`;
  };
  // share of the games (key: "e" events, "p" players) now and a year before: two pies and a table
  function shares(kind, key, w) {
    const rows = shownGames().map((g) => ({ g, now: sum([g], w.cur)[key], ago: w.ago ? sum([g], w.ago)[key] : 0 })).filter((r) => r.now || r.ago).sort((a, b) => b.now - a.now);
    const total = (k) => rows.reduce((s, r) => s + r[k], 0);
    const now = total("now"), ago = total("ago");
    const radius = $(`lp-pie-${kind}`).clientWidth < 420 ? ["24%", "46%"] : ["34%", "68%"];
    const pie = (k, x, months, sumOf) => ({ type: "pie", radius, center: [x, "58%"], label: { show: false },
      itemStyle: { borderColor: C.panel, borderWidth: 1.5 }, name: rangeLabel(months),
      data: rows.map((r) => ({ name: r.g.name, value: r[k], itemStyle: { color: color(r.g) } })),
      tooltip: { formatter: (p) => `<b>${esc(p.name)}</b><br>${rangeLabel(months)}: ${nf.format(p.value)} (${pct(p.value, sumOf)})` } });
    const title = (x, months, sumOf) => ({ text: `${rangeLabel(months)}\n${nf.format(sumOf)}`, left: x, top: 0, textAlign: "center",
      textStyle: { color: C.ink2, fontSize: 12.5, fontWeight: 400, lineHeight: 17 } });
    chart(`lp-pie-${kind}`).setOption({ animation: false, tooltip: { ...tooltip(), trigger: "item" },
      title: w.ago ? [title("25%", w.cur, now), title("75%", w.ago, ago)] : [title("50%", w.cur, now)],
      series: w.ago ? [pie("now", "25%", w.cur, now), pie("ago", "75%", w.ago, ago)] : [pie("now", "50%", w.cur, now)] }, true);
    const cols = [{ t: t("lpGame"), f: (r) => gameName(r.g) }, { t: w.ago ? t("lpNow") : t("allYears"), num: 1, f: (r) => pct(r.now, now) }];
    if (w.ago) cols.push({ t: both(t("lpAgo"), String(+w.ago[w.ago.length - 1].slice(0, 4))), num: 1, f: (r) => pct(r.ago, ago) });
    table($(`lp-share-${kind}`), cols, rows);
  }

  // ------------------------------------------------------------------ countries
  const countryName = (iso) => (D.countries[iso] ? D.countries[iso][NI] : iso);
  const popOf = (iso) => (D.countries[iso] || [])[3];
  const MAP_BINS = [[1, 1], [2, 5], [6, 20], [21, 50], [51, 150], [151, 500], [501, 1500], [1501, Infinity]];
  const PC_BINS = [[0, 0.5], [0.5, 1], [1, 2], [2, 5], [5, 10], [10, 20], [20, 50], [50, Infinity]];
  const PC_MIN_EVENTS = 10;
  const perCapitaOk = (iso, n) => popOf(iso) >= 1 && n >= PC_MIN_EVENTS;
  function countryRows(months) {
    const by = {};
    for (const g of shownGames()) for (const m of months) for (const [iso, a] of Object.entries(g.geo[m] || {})) {
      const r = by[iso] || (by[iso] = { iso, e: 0, p: 0, k: 0 });
      r.e += a[0]; r.p += a[1]; r.k += a[2];
    }
    return Object.values(by).sort((a, b) => b.e - a.e || countryName(a.iso).localeCompare(countryName(b.iso), S.locale));
  }
  function mixHex(a, b, w) {   // w = share of a
    const x = parseInt(a.slice(1), 16), y = parseInt(b.slice(1), 16);
    const ch = (s) => Math.round(((x >> s) & 255) * w + ((y >> s) & 255) * (1 - w));
    return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
  }
  let mapReady = false;
  function renderMap(rows) {
    if (!window.WORLD_GEO) return;
    if (!mapReady) { echarts.registerMap("world", window.WORLD_GEO); mapReady = true; }
    const onMap = new Set(window.WORLD_GEO.features.map((f) => f.properties.name));
    const known = rows.filter((r) => onMap.has(r.iso));
    const shown = state.perCapita ? known.filter((r) => perCapitaOk(r.iso, r.e)) : known;
    const val = (r) => (state.perCapita ? r.e / popOf(r.iso) : r.e);
    const max = Math.max(1, ...shown.map(val));
    const bins = (state.perCapita ? PC_BINS : MAP_BINS).filter(([a], i) => i === 0 || a <= max);
    const shade = (i) => {
      const x = bins.length > 1 ? i / (bins.length - 1) : 1;
      return x <= 0.6 ? mixHex(C.blue, C.panel, 0.4 + (0.6 * x) / 0.6) : mixHex(C.blue, C.ink, 1 - (0.55 * (x - 0.6)) / 0.4);
    };
    const num = (x) => (Number.isInteger(x) ? nf.format(x) : nf1.format(x));
    const pieces = bins.map(([a, b], i) => (state.perCapita
      ? { gte: a, lt: b === Infinity ? undefined : b, color: shade(i), label: b === Infinity ? `${num(a)}+` : a === 0 ? `< ${num(b)}` : `${num(a)}–${num(b)}` }
      : { min: a, max: b === Infinity ? undefined : b, color: shade(i), label: b === Infinity ? `${num(a)}+` : a === b ? num(a) : `${num(a)}–${num(b)}` }));
    const narrow = $("lp-map").clientWidth < 600;   // phones: the legend goes below the map
    const events = (n) => plural("eventsN", n, nf.format(n));
    const byIso = Object.fromEntries(known.map((r) => [r.iso, r]));
    chart("lp-map").setOption({
      animation: false,
      tooltip: { ...tooltip(), trigger: "item", formatter: (p) => {
        const r = byIso[p.name];
        return `<b>${esc(countryName(p.name))}</b><br>${events(r ? r.e : 0)}`
          + (state.perCapita && r && perCapitaOk(r.iso, r.e) ? `<br>${t("mapPerMillion", { n: nf1.format(val(r)) })}` : "");
      } },
      visualMap: { type: "piecewise", left: 0, bottom: 0, orient: "vertical", itemWidth: 14, itemHeight: 10, itemGap: 4,
        textStyle: { color: C.ink2 }, showLabel: true, pieces, outOfRange: { color: C.edge } },
      series: [{ type: "map", map: "world", roam: true, nameProperty: "name", selectedMode: false, scaleLimit: { min: 1, max: 40 },
        ...(narrow ? { layoutCenter: ["50%", Math.round(($("lp-map").clientHeight - bins.length * 15) / 2)], layoutSize: "100%", zoom: 1 }
          : { center: [12, 18], zoom: 1.15 }),
        itemStyle: { areaColor: C.edge, borderColor: C.panel, borderWidth: 0.6 },
        emphasis: { label: { show: false }, itemStyle: { areaColor: C.accent } },
        data: shown.map((r) => ({ name: r.iso, value: val(r) })) }],
    }, true);
    $("lp-map-led").textContent = plural("countriesN", known.length, nf.format(known.length));
    const online = rows.filter((r) => !onMap.has(r.iso)).reduce((s, r) => s + r.e, 0);
    $("lp-map-note").textContent = (state.perCapita ? t("lpNotePerCapita", { n: PC_MIN_EVENTS }) : t("lpNoteMap"))
      + (online ? ` ${t("mapOnline", { n: nf.format(online) })}` : "");
  }
  function renderCountries(rows) {
    const max = rows.length ? rows[0].e : 1;
    const total = rows.reduce((s, r) => s + r.e, 0);
    $("lp-countries-led").textContent = `Σ ${nf.format(total)}`;
    table($("lp-countries"), [
      { t: t("thCountry"), f: (r) => esc(countryName(r.iso)) },
      // the cell's shade is the country's share of the busiest one (a heat map in the table)
      { t: t("thEvents"), num: 1, f: (r) => `<span class="lp-heat" style="--heat:${Math.round(8 + 52 * Math.sqrt(r.e / max))}%">${nf.format(r.e)}</span>` },
      { t: t("thShare"), num: 1, wide: 1, f: (r) => pct(r.e, total) },
      { t: t("thAttendance"), num: 1, wide: 1, f: (r) => nf.format(r.p) },
      { t: t("thAvgPlayers"), num: 1, f: (r) => (r.k ? nf1.format(r.p / r.k) : "–") },
    ], rows);
  }

  // ------------------------------------------------------------------ page
  function renderPeriods() {
    const button = (p, text) => `<button type="button" data-p="${p}" class="${state.period === p ? "on" : ""}">${esc(text)}</button>`;
    const recent = YEARS.slice(0, 3), older = YEARS.slice(3);
    $("years").innerHTML = button("all", t("allYears")) + button("3m", plural("lastMonthsN", 3, "3")) + recent.map((y) => button(y, y)).join("")
      + (older.length ? `<select class="older ${older.includes(state.period) ? "on" : ""}"><option value="" disabled ${older.includes(state.period) ? "" : "selected"}>${esc(t("olderYears"))}</option>`
        + `${older.map((y) => `<option value="${y}" ${state.period === y ? "selected" : ""}>${y}</option>`).join("")}</select>` : "");
  }
  function render() {
    const w = windows();
    const hash = [state.period !== "3m" && `p=${state.period}`, state.small && "small"].filter(Boolean).join("&");
    history.replaceState(null, "", hash ? `#${hash}` : location.pathname + location.search);
    renderPeriods();
    $("lp-events-led").textContent = `Σ ${nf.format(sum(shownGames(), w.cur).e)}`;
    $("lp-players-led").textContent = `Σ ${nf.format(sum(shownGames(), w.cur).p)}`;
    compare($("lp-events"), t("lpAvgEvents"), (s, months) => s.e / months.length, w);
    compare($("lp-players"), t("lpAvgPlayers"), (s) => (s.k ? s.p / s.k : null), w);
    $("no-big").setAttribute("aria-checked", String(state.small));
    shares("events", "e", w);
    shares("players", "p", w);
    $("lp-map-mode").querySelectorAll("button").forEach((b) => b.classList.toggle("on", (b.dataset.m === "pc") === state.perCapita));
    const rows = countryRows(w.cur);
    renderTiles(w, rows);
    renderMap(rows);
    renderCountries(rows);
    Object.values(charts).forEach((c) => c.resize());
  }
  function renderFooter() {
    const extra = window.TOURNEY_FOOTER;
    let line = extra && (extra[window.I18N.lang] || extra.en);
    if (line) {
      const list = Intl.ListFormat ? new Intl.ListFormat(window.I18N.lang, { type: "disjunction" }).format(D.sources) : D.sources.join(", ");
      line = line.split("[sources]").join(list);
    }
    $("footer").innerHTML = [t("generatedFrom", { date: D.meta.generated, sources: D.sources.join(", ") }),
      t("lpWholeMonths", { date: D.meta.end }), line].filter(Boolean).map(esc).join("<br>");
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
    window.I18N.apply();
    document.title = t("siteName");
    readColors();
    $("switch-dash").hidden = !links.length;
    $("dash-btn").title = t("otherDashboards");
    $("dash-btn").setAttribute("aria-label", t("otherDashboards"));
    $("dash-menu").innerHTML = links.map((l) => `<a href="${esc(l.href)}">${esc(l.label)}</a>`).join("");
    $("dash-btn").addEventListener("click", () => toggleDashMenu($("dash-btn").getAttribute("aria-expanded") !== "true"));
    document.addEventListener("click", (e) => { if (!e.target.closest("#switch-dash")) toggleDashMenu(false); });
    const hash = location.hash.slice(1).split("&");
    const year = hash.map((x) => x.replace(/^p=/, "")).find((x) => x === "all" || YEARS.includes(x));
    if (year) state.period = year;
    state.small = hash.includes("small");
    $("years").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { state.period = b.dataset.p; render(); } });
    $("years").addEventListener("change", (e) => { state.period = e.target.value; render(); });
    $("tiles").addEventListener("click", (e) => { const el = e.target.closest(".tile.toggle"); if (el) { state[el.dataset.toggle] = !state[el.dataset.toggle]; render(); } });
    $("no-big").addEventListener("click", () => { state.small = !state.small; render(); });
    $("lp-map-mode").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { state.perCapita = b.dataset.m === "pc"; render(); } });
    // a plain wheel scrolls the page, with Ctrl / Cmd it zooms the map (as in the dashboards)
    ["wheel", "mousewheel", "DOMMouseScroll"].forEach((type) => $("lp-map").addEventListener(type, (e) => {
      if (e.ctrlKey || e.metaKey) e.preventDefault();
      else e.stopPropagation();
    }, { capture: true, passive: false }));
    document.querySelector(".map-zoom").addEventListener("click", (e) => {
      const b = e.target.closest("button"), c = charts["lp-map"];
      if (!b || !c) return;
      const zoom = Math.min(40, Math.max(1, (c.getOption().series[0].zoom || 1) * (b.dataset.z === "in" ? 1.5 : 1 / 1.5)));
      c.setOption({ series: [{ zoom }] });
    });
    document.querySelectorAll(".map-zoom button").forEach((b) => { b.title = t(b.dataset.z === "in" ? "zoomIn" : "zoomOut"); b.setAttribute("aria-label", b.title); });
    let width = window.innerWidth;
    window.addEventListener("resize", () => {
      Object.values(charts).forEach((c) => c.resize());
      if (window.innerWidth !== width) { width = window.innerWidth; render(); }
    });
    // redraw when the OS switches between light and dark mode
    window.matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => { readColors(); render(); });
    renderFooter();
    render();
  }
  init();
})();
