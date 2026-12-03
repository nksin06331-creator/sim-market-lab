"use strict";

// Market money-flow panel. Reads data/market-flows.json (scripts/update_market_flows.py).
// Display only: these estimates never change report signals or stock ordering.
(() => {
  const FLOW_URL = "./data/market-flows.json";
  const STOCKS_URL = "./data/stocks.json";
  const root = document.getElementById("market-flow");
  if (!root) return;

  const els = {
    tabs: root.querySelector("#flow-market-tabs"),
    verdict: root.querySelector("#flow-verdict"),
    stats: root.querySelector("#flow-stats"),
    chart: root.querySelector("#flow-chart"),
    lineChart: root.querySelector("#flow-line-chart"),
    detail: root.querySelector("#theme-detail"),
    detailTitle: root.querySelector("#theme-detail-title"),
    detailStats: root.querySelector("#theme-detail-stats"),
    detailBars: root.querySelector("#theme-chart"),
    detailLine: root.querySelector("#theme-line-chart"),
    detailRate: root.querySelector("#theme-rate-chart"),
    detailStocks: root.querySelector("#theme-stocks"),
    summary: root.querySelector("#flow-summary"),
    expand: root.querySelector("#flow-expand"),
    detailHint: root.querySelector("#theme-hint"),
    themeBar: root.querySelector("#theme-bar"),
    themeList: root.querySelector("#theme-list"),
    themeNote: root.querySelector("#theme-note"),
    updated: root.querySelector("#flow-updated"),
    tooltip: root.querySelector("#flow-tooltip")
  };

  let data = null;
  let activeTheme = null;
  try { activeTheme = sessionStorage.getItem("simFlowTheme"); } catch { /* storage unavailable */ }
  let activeMarket = "us";
  try { activeMarket = sessionStorage.getItem("simFlowMarket") || "us"; } catch { /* storage unavailable */ }
  let themeRegion = "us";
  try { themeRegion = sessionStorage.getItem("simFlowRegion") === "jp" ? "jp" : "us"; } catch { /* storage unavailable */ }
  let stocksById = null; // site stocks, for "related stocks" links in theme detail

  // Theme sets: US theme ETFs, and Japanese themes built from baskets of representative stocks.
  const regionThemes = (region = themeRegion) => (region === "jp" ? data.themesJp : data.themes) || [];
  const regionBaseline = () => (themeRegion === "jp" ? data.themesJpBaseline : data.themeBaseline);
  const regionStatus = () => (themeRegion === "jp" ? data.themesJpStatus : data.themesStatus);
  const allThemes = () => [...(data.themes || []), ...(data.themesJp || [])];

  const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function formatMoney(value, currency) {
    const unit = currency === "JPY" ? "円" : "ドル";
    const abs = Math.abs(value);
    const sign = value > 0 ? "+" : value < 0 ? "−" : "";
    if (abs >= 1e12) return `${sign}${(abs / 1e12).toFixed(abs >= 1e13 ? 1 : 2)}兆${unit}`;
    if (abs >= 1e8) return `${sign}${(abs / 1e8).toLocaleString("ja-JP", { maximumFractionDigits: abs >= 1e10 ? 0 : 1 })}億${unit}`;
    if (abs >= 1e4) return `${sign}${(abs / 1e4).toLocaleString("ja-JP", { maximumFractionDigits: 0 })}万${unit}`;
    return `${sign}${Math.round(abs).toLocaleString("ja-JP")}${unit}`;
  }

  const formatPct = (ratio, digits = 0) => `${ratio > 0 ? "+" : ratio < 0 ? "−" : "±"}${Math.abs(ratio * 100).toFixed(digits)}%`;
  const formatShortDate = (iso) => { const [, m, d] = iso.split("-"); return `${Number(m)}/${Number(d)}`; };

  // flowRatio = net / traded value, in -1..1. Small values are treated as balanced.
  // ±20%: at ±10% the label fired on 70-80% of days over six months, so it said little.
  const FLOW_THRESHOLD = 0.2;
  function flowState(ratio) {
    if (ratio >= FLOW_THRESHOLD) return { key: "in", label: "流入超" };
    if (ratio <= -FLOW_THRESHOLD) return { key: "out", label: "流出超" };
    return { key: "flat", label: "拮抗" };
  }

  function showTooltip(event, html) {
    els.tooltip.innerHTML = html;
    els.tooltip.hidden = false;
    const box = root.getBoundingClientRect();
    const tip = els.tooltip.getBoundingClientRect();
    let x = event.clientX - box.left + 12;
    let y = event.clientY - box.top - tip.height - 12;
    if (x + tip.width > box.width - 8) x = event.clientX - box.left - tip.width - 12;
    if (y < 4) y = event.clientY - box.top + 16;
    els.tooltip.style.transform = `translate(${Math.max(4, x)}px, ${y}px)`;
  }
  const hideTooltip = () => {
    els.tooltip.hidden = true;
    root.querySelectorAll(".hit.is-hover").forEach((node) => node.classList.remove("is-hover"));
    root.querySelectorAll(".crosshair").forEach((node) => { node.hidden = true; });
  };
  // On phones a tapped value stays until the next tap elsewhere or a scroll.
  document.addEventListener("pointerdown", (event) => {
    if (!event.target.closest?.(".flow-chart .hit, .theme-seg")) hideTooltip();
  });
  window.addEventListener("scroll", () => { if (!els.tooltip.hidden) hideTooltip(); }, { passive: true });

  function renderTabs() {
    els.tabs.innerHTML = "";
    for (const market of data.markets) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `flow-tab${market.id === activeMarket ? " is-active" : ""}`;
      button.setAttribute("aria-pressed", String(market.id === activeMarket));
      button.textContent = market.label;
      button.addEventListener("click", () => {
        activeMarket = market.id;
        try { sessionStorage.setItem("simFlowMarket", activeMarket); } catch { /* ignore */ }
        renderMarket();
      });
      els.tabs.append(button);
    }
  }

  // How unusual the latest 5 days are against every 5-day window of the last ~6 months.
  function percentileText(market) {
    const p = market.flowPercentile5d;
    if (typeof p !== "number") return "";
    if (p >= 0.5) return `過去6か月で買いの強さ上位${Math.max(1, Math.round((1 - p) * 100 + 0.5))}%`;
    return `過去6か月で売りの強さ上位${Math.max(1, Math.round(p * 100 + 0.5))}%`;
  }
  const percentileHtml = (market) => (percentileText(market) ? `<span class="flow-verdict-rank">${percentileText(market)}</span>` : "");

  function renderMarket() {
    if (!data.markets.some((m) => m.id === activeMarket)) activeMarket = data.markets[0].id;
    renderTabs();
    const market = data.markets.find((m) => m.id === activeMarket);
    const short = flowState(market.flowRatio5d);
    const long = flowState(market.flowRatio20d);

    els.verdict.className = `flow-verdict is-${short.key}`;
    // Lead with the size-neutral buying pressure. The dollar figure is buy-leaning minus
    // sell-leaning traded value, not money that entered the fund, so it stays secondary.
    els.verdict.innerHTML = `
      <span class="flow-verdict-label">直近5日</span>
      <strong>${short.key === "in" ? "買い優勢（資金流入）" : short.key === "out" ? "売り優勢（資金流出）" : "売り買い拮抗"}</strong>
      <span class="flow-verdict-value">買い圧力 ${formatPct(market.flowRatio5d)}</span>${percentileHtml(market)}`;
    els.stats.innerHTML = `
      <div><dt>20日</dt><dd class="is-${long.key}">${long.label}（${formatPct(market.flowRatio20d)}）</dd></div>
      <div><dt>買い越し額（推定・5日）</dt><dd>${formatMoney(market.net5d, market.currency)}</dd></div>
      <div><dt>対象</dt><dd>${escapeHtml(market.proxy)}${market.status === "stale" ? ' <span class="stale-badge">前回値</span>' : ""}</dd></div>`;
    renderChart(market);
  }

  function renderBars(market, el) {
    const series = market.series;
    const width = Math.max(280, Math.round(el.clientWidth || 640));
    const height = width < 480 ? 150 : 180;
    const pad = { top: 10, right: 8, bottom: 22, left: 8 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const max = Math.max(...series.map((p) => Math.abs(p.net)), 1);
    const zeroY = pad.top + plotH / 2;
    const step = plotW / series.length;
    const barW = Math.max(2, step - 2);

    const bars = series.map((point, i) => {
      const h = Math.max(1, (Math.abs(point.net) / max) * (plotH / 2));
      const x = pad.left + i * step + (step - barW) / 2;
      const y = point.net >= 0 ? zeroY - h : zeroY;
      const cls = point.net >= 0 ? "bar-in" : "bar-out";
      return `<rect class="${cls}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${h.toFixed(1)}" rx="1.5"></rect>`
        + `<rect class="hit" data-index="${i}" x="${(pad.left + i * step).toFixed(1)}" y="${pad.top}" width="${step.toFixed(1)}" height="${plotH}"></rect>`;
    }).join("");

    const tickEvery = Math.ceil(series.length / 6);
    const ticks = series.map((point, i) => (i % tickEvery === 0 || i === series.length - 1)
      ? `<text x="${(pad.left + i * step + step / 2).toFixed(1)}" y="${height - 6}" text-anchor="middle">${formatShortDate(point.date)}</text>` : "").join("");

    el.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(market.label)}の日次資金フロー推定（直近${series.length}営業日）。緑は流入超、赤は流出超。">
        <line class="zero" x1="${pad.left}" x2="${width - pad.right}" y1="${zeroY}" y2="${zeroY}"></line>
        <text class="axis-label" x="${pad.left}" y="${pad.top + 8}">流入</text>
        <text class="axis-label" x="${pad.left}" y="${pad.top + plotH - 2}">流出</text>
        ${bars}
        <g class="ticks">${ticks}</g>
      </svg>`;

    el.querySelectorAll(".hit").forEach((hit) => {
      const point = series[Number(hit.dataset.index)];
      const html = `<strong>${escapeHtml(point.date)}</strong><span>${point.net >= 0 ? "買い越し" : "売り越し"} ${formatMoney(point.net, market.currency)}（推定）</span>`;
      const show = (event) => {
        el.querySelectorAll(".hit.is-hover").forEach((node) => node.classList.remove("is-hover"));
        hit.classList.add("is-hover");
        showTooltip(event, html);
      };
      hit.addEventListener("pointermove", show);
      hit.addEventListener("pointerdown", show);
      hit.addEventListener("pointerleave", (event) => {
        if (event.pointerType === "touch") return; // keep the tapped value visible on phones
        hit.classList.remove("is-hover");
        hideTooltip();
      });
    });
  }

  function renderLine(market, el) {
    // Cumulative estimated net flow over the window: a rising line means money is coming in.
    const series = market.series;
    const width = Math.max(280, Math.round(el.clientWidth || 640));
    const height = width < 480 ? 150 : 180;
    const pad = { top: 12, right: 10, bottom: 22, left: 10 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const values = series.map((p) => p.cumulative);
    const hi = Math.max(0, ...values);
    const lo = Math.min(0, ...values);
    const span = hi - lo || 1;
    const x = (i) => pad.left + (series.length === 1 ? plotW / 2 : (i / (series.length - 1)) * plotW);
    const y = (v) => pad.top + ((hi - v) / span) * plotH;
    const zeroY = y(0);
    const pts = series.map((p, i) => `${x(i).toFixed(1)},${y(p.cumulative).toFixed(1)}`);
    const line = `M${pts.join("L")}`;
    const area = `${line}L${x(series.length - 1).toFixed(1)},${zeroY.toFixed(1)}L${x(0).toFixed(1)},${zeroY.toFixed(1)}Z`;
    const uid = `${el.id}-${market.id}`;

    const tickEvery = Math.ceil(series.length / 6);
    const ticks = series.map((point, i) => (i % tickEvery === 0 || i === series.length - 1)
      ? `<text x="${x(i).toFixed(1)}" y="${height - 6}" text-anchor="${i === 0 ? "start" : i === series.length - 1 ? "end" : "middle"}">${formatShortDate(point.date)}</text>` : "").join("");
    const last = series[series.length - 1];

    el.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(market.label)}の累積資金フロー推定（直近${series.length}営業日）。線が上がると流入、下がると流出。最新 ${formatMoney(last.cumulative, market.currency)}。">
        <defs>
          <clipPath id="${uid}-above"><rect x="0" y="0" width="${width}" height="${zeroY.toFixed(1)}"></rect></clipPath>
          <clipPath id="${uid}-below"><rect x="0" y="${zeroY.toFixed(1)}" width="${width}" height="${(height - zeroY).toFixed(1)}"></rect></clipPath>
        </defs>
        <path class="area-in" d="${area}" clip-path="url(#${uid}-above)"></path>
        <path class="area-out" d="${area}" clip-path="url(#${uid}-below)"></path>
        <line class="zero" x1="${pad.left}" x2="${width - pad.right}" y1="${zeroY.toFixed(1)}" y2="${zeroY.toFixed(1)}"></line>
        <path class="flow-line" d="${line}"></path>
        <circle class="flow-end" cx="${x(series.length - 1).toFixed(1)}" cy="${y(last.cumulative).toFixed(1)}" r="4"></circle>
        <g class="crosshair" hidden><line y1="${pad.top}" y2="${pad.top + plotH}"></line><circle r="4"></circle></g>
        <g class="ticks">${ticks}</g>
        <rect class="hit" x="${pad.left}" y="${pad.top}" width="${plotW}" height="${plotH}"></rect>
      </svg>`;

    const svg = el.querySelector("svg");
    const hit = svg.querySelector(".hit");
    const cross = svg.querySelector(".crosshair");
    const pick = (event) => {
      const box = svg.getBoundingClientRect();
      const px = ((event.clientX - box.left) / box.width) * width;
      const i = Math.max(0, Math.min(series.length - 1, Math.round(((px - pad.left) / plotW) * (series.length - 1))));
      const point = series[i];
      cross.hidden = false;
      cross.querySelector("line").setAttribute("x1", x(i));
      cross.querySelector("line").setAttribute("x2", x(i));
      cross.querySelector("circle").setAttribute("cx", x(i));
      cross.querySelector("circle").setAttribute("cy", y(point.cumulative));
      showTooltip(event, `<strong>${escapeHtml(point.date)}</strong>`
        + `<span>累積 ${formatMoney(point.cumulative, market.currency)}（推定）</span>`
        + `<span>当日 ${point.net >= 0 ? "買い越し" : "売り越し"} ${formatMoney(point.net, market.currency)}</span>`);
    };
    hit.addEventListener("pointermove", pick);
    hit.addEventListener("pointerdown", pick);
    hit.addEventListener("pointerleave", (event) => {
      if (event.pointerType === "touch") return;
      cross.hidden = true;
      hideTooltip();
    });
  }

  function renderChart(market) {
    renderBars(market, els.chart);
    renderLine(market, els.lineChart);
  }

  // Rolling 5-day inflow rate (net / traded value). Above the 0% line = buying outweighs selling.
  // Shows whether a theme's move is a lasting trend or a one-off spike.
  function renderRateLine(theme, el) {
    const series = theme.rateSeries || [];
    if (series.length < 2) { el.innerHTML = '<p class="flow-chart-empty">推移データがありません</p>'; return; }
    const width = Math.max(280, Math.round(el.clientWidth || 640));
    const height = width < 480 ? 150 : 180;
    const pad = { top: 12, right: 10, bottom: 22, left: 34 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const values = series.map((p) => p.rate);
    const hi = Math.max(0.1, ...values);
    const lo = Math.min(-0.1, ...values);
    const span = hi - lo || 1;
    const x = (i) => pad.left + (i / (series.length - 1)) * plotW;
    const y = (v) => pad.top + ((hi - v) / span) * plotH;
    const zeroY = y(0);
    const line = `M${series.map((p, i) => `${x(i).toFixed(1)},${y(p.rate).toFixed(1)}`).join("L")}`;
    const area = `${line}L${x(series.length - 1).toFixed(1)},${zeroY.toFixed(1)}L${x(0).toFixed(1)},${zeroY.toFixed(1)}Z`;
    const uid = `${el.id}-${theme.id}`;
    const tickEvery = Math.ceil(series.length / 5);
    const ticks = series.map((point, i) => (i % tickEvery === 0 || i === series.length - 1)
      ? `<text x="${x(i).toFixed(1)}" y="${height - 6}" text-anchor="${i === 0 ? "start" : i === series.length - 1 ? "end" : "middle"}">${formatShortDate(point.date)}</text>` : "").join("");
    const last = series[series.length - 1];
    el.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(theme.label)}の流入率（5日平均）の推移。最新 ${pct(last.rate)}。">
        <defs>
          <clipPath id="${uid}-above"><rect x="0" y="0" width="${width}" height="${zeroY.toFixed(1)}"></rect></clipPath>
          <clipPath id="${uid}-below"><rect x="0" y="${zeroY.toFixed(1)}" width="${width}" height="${(height - zeroY).toFixed(1)}"></rect></clipPath>
        </defs>
        <path class="area-in" d="${area}" clip-path="url(#${uid}-above)"></path>
        <path class="area-out" d="${area}" clip-path="url(#${uid}-below)"></path>
        <line class="zero" x1="${pad.left}" x2="${width - pad.right}" y1="${zeroY.toFixed(1)}" y2="${zeroY.toFixed(1)}"></line>
        <text class="axis-label" x="${pad.left - 4}" y="${(y(hi) + 4).toFixed(1)}" text-anchor="end">${pct(hi)}</text>
        <text class="axis-label" x="${pad.left - 4}" y="${(zeroY + 3).toFixed(1)}" text-anchor="end">0%</text>
        <text class="axis-label" x="${pad.left - 4}" y="${y(lo).toFixed(1)}" text-anchor="end">${pct(lo)}</text>
        <path class="flow-line" d="${line}"></path>
        <circle class="flow-end" cx="${x(series.length - 1).toFixed(1)}" cy="${y(last.rate).toFixed(1)}" r="4"></circle>
        <g class="crosshair" hidden><line y1="${pad.top}" y2="${pad.top + plotH}"></line><circle r="4"></circle></g>
        <g class="ticks">${ticks}</g>
        <rect class="hit" x="${pad.left}" y="${pad.top}" width="${plotW}" height="${plotH}"></rect>
      </svg>`;
    const svg = el.querySelector("svg");
    const hit = svg.querySelector(".hit");
    const cross = svg.querySelector(".crosshair");
    const pick = (event) => {
      const box = svg.getBoundingClientRect();
      const px = ((event.clientX - box.left) / box.width) * width;
      const i = Math.max(0, Math.min(series.length - 1, Math.round(((px - pad.left) / plotW) * (series.length - 1))));
      const point = series[i];
      cross.hidden = false;
      cross.querySelector("line").setAttribute("x1", x(i));
      cross.querySelector("line").setAttribute("x2", x(i));
      cross.querySelector("circle").setAttribute("cx", x(i));
      cross.querySelector("circle").setAttribute("cy", y(point.rate));
      showTooltip(event, `<strong>${escapeHtml(point.date)}まで5日</strong><span>流入率 ${pct(point.rate)}</span>`);
    };
    hit.addEventListener("pointermove", pick);
    hit.addEventListener("pointerdown", pick);
    hit.addEventListener("pointerleave", (event) => {
      if (event.pointerType === "touch") return;
      cross.hidden = true;
      hideTooltip();
    });
  }

  const mobileQuery = window.matchMedia("(max-width: 760px)");

  // The bar shows the biggest inflow themes by name; the rest of the inflow is folded into
  // "その他" so every visible segment is wide enough to label (fewer, wider on phones).
  // Japan: the bar is each theme's share of the whole market's traded value (market = 100%).
  // US: no free daily total for the whole US market, so 100% = the theme ETFs' combined traded value.
  function marketValue() {
    if (themeRegion === "jp") return data.jpMarketValue;
    const themes = data.themes || [];
    const total = themes.reduce((sum, t) => sum + (t.valueDaily5d || 0), 0);
    return total > 0 ? { label: `米国テーマETF ${themes.length}本の合計`, valueDaily5d: total, days: 5, themesOnly: true, currency: "USD" } : null;
  }
  const valueShareMode = () => Boolean(marketValue()?.valueDaily5d > 0);
  const marketShareOf = (theme) => (theme.valueDailyRaw5d ?? theme.valueDaily5d ?? 0) / marketValue().valueDaily5d * 100;

  function renderValueShareBar(themes) {
    const market = marketValue();
    const ranked = [...themes].sort((a, b) => marketShareOf(b) - marketShareOf(a));
    const mobile = mobileQuery.matches;
    const maxShown = mobile ? 4 : 9;
    // Every named segment must be wide enough for its name (about 64px), or it goes into "他◯テーマ".
    const minShare = Math.max(mobile ? 6 : 3, 4800 / Math.max(280, els.themeBar.clientWidth || 640));
    const shown = [];
    for (const theme of ranked) {
      if (shown.length >= maxShown || (shown.length > 0 && marketShareOf(theme) < minShare)) break;
      shown.push(theme);
    }
    const covered = ranked.reduce((sum, t) => sum + marketShareOf(t), 0);
    const restThemes = ranked.slice(shown.length);
    const restShare = restThemes.reduce((sum, t) => sum + marketShareOf(t), 0);
    const outside = market.themesOnly ? 0 : Math.max(0, 100 - covered);
    const currency = market.currency || "JPY";
    const seg = (cls, grow, attrs, name, share, label) => `<div class="theme-seg ${cls}" style="flex-grow:${grow}" tabindex="0" role="button" ${attrs} aria-label="${escapeHtml(label)} ${share.toFixed(1)}%">
        <span class="theme-seg-name">${escapeHtml(name)}</span><span class="theme-seg-share">${share.toFixed(0)}%</span></div>`;
    const segments = shown.map((t) => seg(`is-${{ in: "buy", out: "sell", flat: "even" }[flowState(t.flowRatio5d).key]}`, marketShareOf(t), `data-id="${escapeHtml(t.id)}"`, t.short || t.label, marketShareOf(t), `${t.label} 市場の売買代金に占める割合`));
    if (restThemes.length) segments.push(seg("is-other", restShare, 'data-other="1"', `他${restThemes.length}テーマ`, restShare, `その他${restThemes.length}テーマ`));
    if (outside > 0) segments.push(seg("is-outside", outside, 'data-outside="1"', "テーマ外", outside, "どのテーマにも入っていない銘柄"));
    els.themeBar.innerHTML = segments.join("");

    const caption = root.querySelector("#theme-bar-caption");
    const item = (cls, text) => `<span class="legend-item"><span class="theme-swatch is-${cls}" aria-hidden="true"></span>${text}</span>`;
    const legend = `<span class="caption-legend">${item("in", "買い優勢")}${item("flat", "拮抗")}${item("out", "売り優勢")}<span class="legend-item">（直近5日の流入率±20%で判定）</span></span>`;
    caption.innerHTML = market.themesOnly
      ? `100％＝${escapeHtml(market.label)}の売買代金（直近5営業日の1日平均 約${formatValue(market.valueDaily5d, currency)}）。米国株全体ではなく、テーマETFの中でどこが多く売買されているかを示します。${legend}`
      : `100％＝${escapeHtml(market.label)}の売買代金（直近${market.days || 5}営業日の1日平均 約${formatValue(market.valueDaily5d, currency)}）。`
        + `${themes.length}テーマの代表銘柄で約${Math.round(covered)}％、残り約${Math.round(outside)}％はテーマに入れていない銘柄です。${legend}`
        + (market.source ? `<span class="caption-source">出典: ${escapeHtml(market.source)}${market.asOf ? `（${market.from ? `${escapeHtml(market.from)}〜` : ""}${escapeHtml(market.asOf)}）` : ""}${market.status === "stale" ? "・前回値" : ""}</span>` : "");

    els.themeBar.querySelectorAll(".theme-seg").forEach((node) => {
      let html;
      if (node.dataset.outside) {
        html = "<strong>テーマ外</strong><span>どのテーマのバスケットにも入っていない銘柄の売買代金です</span>";
      } else if (node.dataset.other) {
        html = `<strong>その他 ${restThemes.length}テーマ</strong><span>${restThemes.map((t) => `${escapeHtml(t.short || t.label)} ${marketShareOf(t).toFixed(1)}%`).join("・")}</span>`;
      } else {
        const theme = themes.find((t) => t.id === node.dataset.id);
        html = `<strong>${escapeHtml(theme.label)}</strong>`
          + `<span>${market.themesOnly ? "テーマETF合計" : "市場"}の売買代金の ${marketShareOf(theme).toFixed(1)}%（1日 約${formatValue(theme.valueDailyRaw5d ?? theme.valueDaily5d, currency)}）</span>`
          + `<span>流入率 ${pct(theme.flowRatio5d)}（${theme.net5d >= 0 ? "買い優勢" : "売り優勢"}）</span>`;
        bindSelect(node, theme.id);
      }
      node.addEventListener("pointermove", (event) => showTooltip(event, html));
      node.addEventListener("pointerleave", hideTooltip);
      const fit = () => {
        node.classList.toggle("is-compact", node.clientWidth < 44);
        node.classList.toggle("is-narrow", node.clientWidth < 28);
      };
      fit();
      new ResizeObserver(fit).observe(node);
    });
  }

  function renderThemeBar() {
    const themes = regionThemes();
    if (valueShareMode()) { renderValueShareBar(themes); return; }
    const inflow = themes.filter((t) => t.share > 0);
    if (!inflow.length) {
      els.themeBar.innerHTML = '<p class="theme-bar-empty">直近5日は資金が流入しているテーマがありません</p>';
      return;
    }
    const mobile = mobileQuery.matches;
    const maxShown = mobile ? 5 : 10;
    const minShare = Math.max(mobile ? 8 : 3, 4800 / Math.max(280, els.themeBar.clientWidth || 640));
    const shown = [];
    for (const theme of inflow) {
      if (shown.length >= maxShown || (shown.length > 0 && theme.share < minShare)) break;
      shown.push(theme);
    }
    const rest = inflow.slice(shown.length);
    const restShare = rest.reduce((sum, t) => sum + t.share, 0);

    const segments = shown.map((theme) => {
      return `<div class="theme-seg is-in" style="flex-grow:${theme.share}" tabindex="0" role="button"
          data-id="${escapeHtml(theme.id)}" aria-label="${escapeHtml(theme.label)} 流入テーマ内の内訳${theme.share.toFixed(1)}%">
          <span class="theme-seg-name">${escapeHtml(theme.short || theme.label)}</span><span class="theme-seg-share">${theme.share.toFixed(0)}%</span>
        </div>`;
    });
    if (rest.length) {
      segments.push(`<div class="theme-seg is-other" style="flex-grow:${restShare}" tabindex="0" role="button" data-other="1"
          aria-label="その他${rest.length}テーマ ${restShare.toFixed(1)}%">
          <span class="theme-seg-name">その他${rest.length}</span><span class="theme-seg-share">${restShare.toFixed(0)}%</span>
        </div>`);
    }
    els.themeBar.innerHTML = segments.join("");
    renderBarCaption(themes, inflow);

    els.themeBar.querySelectorAll(".theme-seg").forEach((seg) => {
      let html;
      if (seg.dataset.other) {
        html = `<strong>その他 ${rest.length}テーマ</strong><span>${rest.map((t) => escapeHtml(t.short || t.label)).join("・")}</span>`;
        seg.addEventListener("click", () => {
          els.themeList.classList.add("is-expanded");
          const more = root.querySelector("#theme-more");
          if (more) { more.setAttribute("aria-expanded", "true"); more.textContent = "上位10テーマだけ表示"; }
          els.themeList.scrollIntoView({ block: "nearest", behavior: "smooth" });
        });
      } else {
        const theme = themes.find((t) => t.id === seg.dataset.id);
        html = `<strong>${escapeHtml(theme.label)}（${escapeHtml(theme.symbol)}）</strong>`
          + `<span>流入テーマ内の内訳 ${theme.share.toFixed(1)}%</span>`
          + (typeof theme.valueDaily5d === "number" ? `<span>1日の売買代金 約${formatValue(theme.valueDaily5d, theme.currency)}</span>` : "")
          + `<span>5日の買い越し額 ${formatMoney(theme.net5d, theme.currency)}（推定）</span>`;
        bindSelect(seg, theme.id);
      }
      seg.addEventListener("pointermove", (event) => showTooltip(event, html));
      seg.addEventListener("pointerleave", hideTooltip);
      const fit = () => {
        seg.classList.toggle("is-compact", seg.clientWidth < 44);
        seg.classList.toggle("is-narrow", seg.clientWidth < 28);
      };
      fit();
      new ResizeObserver(fit).observe(seg);
    });
  }

  const formatValue = (value, currency) => formatMoney(value, currency).replace(/^\+/, "");
  const median = (values) => {
    const sorted = [...values].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  };

  // Say what the 100% is, and why a theme can take most of it: the estimate grows with how much
  // the theme trades, so a heavily traded theme dominates even when its buying is not the strongest.
  function renderBarCaption(themes, inflow) {
    const caption = root.querySelector("#theme-bar-caption");
    const currency = themes[0]?.currency;
    const inTotal = inflow.reduce((sum, t) => sum + t.net5d, 0);
    const outflow = themes.filter((t) => t.net5d < 0);
    const outTotal = outflow.reduce((sum, t) => sum + t.net5d, 0);
    let text = `100％＝買い越しになった${inflow.length}テーマの推定額の合計（${formatMoney(inTotal, currency)}）。`
      + (outflow.length ? `売り越しの${outflow.length}テーマ（${formatMoney(outTotal, currency)}）は含みません。` : "");
    const top = inflow[0];
    const values = themes.map((t) => t.valueDaily5d).filter((v) => typeof v === "number" && v > 0);
    if (top && top.share >= 40 && typeof top.valueDaily5d === "number" && values.length > 2) {
      const typical = median(values);
      const times = top.valueDaily5d / typical;
      const byRate = [...themes].sort((a, b) => b.flowRatio5d - a.flowRatio5d);
      const rank = byRate.indexOf(top) + 1;
      text += `<strong>${escapeHtml(top.short || top.label)}が大きいのは、1日の売買代金が約${formatValue(top.valueDaily5d, currency)}と、`
        + `ほかのテーマ（中央値 約${formatValue(typical, currency)}）の約${times >= 10 ? Math.round(times) : times.toFixed(1)}倍あるためです。</strong>`
        + `売買代金に対する買いの偏り（流入率 ${pct(top.flowRatio5d)}）は${themes.length}テーマ中${rank}位${rank > 1 ? `で、${escapeHtml(byRate[0].short || byRate[0].label)}（${pct(byRate[0].flowRatio5d)}）のほうが強く買われています` : "です"}。`;
    }
    caption.innerHTML = text;
  }

  const TRENDS = {
    new: { label: "新たに流入", cls: "new" },
    accelerating: { label: "加速", cls: "up" },
    steady: { label: "横ばい", cls: "flat" },
    fading: { label: "出遅れ", cls: "down" },
    reversing: { label: "流出に転換", cls: "rev" }
  };
  const trendOf = (theme) => TRENDS[theme.trend] || TRENDS.steady;
  // How many trading days in a row the theme has carried its current label (needs history).
  const streakText = (theme) => (theme.trend && theme.trend !== "steady" && theme.trendStreak >= 2
    ? `${theme.trendStreak >= 10 ? "10日以上" : `${theme.trendStreak}日`}連続` : "");
  const surgeText = (theme) => (typeof theme.volumeSurge === "number" ? `平常の${theme.volumeSurge.toFixed(1)}倍` : "—");
  const pts = (diff) => `${diff > 0 ? "+" : diff < 0 ? "−" : "±"}${Math.abs(Math.round((diff || 0) * 100))}pt`;
  const pct = (ratio) => `${ratio > 0 ? "+" : ratio < 0 ? "−" : "±"}${Math.abs(Math.round((ratio || 0) * 100))}%`;

  let themeMode = "amount";
  try { themeMode = sessionStorage.getItem("simFlowThemeMode") === "trend" ? "trend" : "amount"; } catch { /* storage unavailable */ }

  function renderModeTabs() {
    root.querySelectorAll("#theme-mode-tabs .flow-tab").forEach((button) => {
      const on = button.dataset.mode === themeMode;
      button.classList.toggle("is-active", on);
      button.setAttribute("aria-pressed", String(on));
      button.onclick = () => {
        themeMode = button.dataset.mode;
        try { sessionStorage.setItem("simFlowThemeMode", themeMode); } catch { /* ignore */ }
        renderThemes();
      };
    });
    const regionTabs = root.querySelector("#theme-region-tabs");
    regionTabs.hidden = !(data.themesJp || []).length;
    regionTabs.querySelectorAll(".flow-tab").forEach((button) => {
      const on = button.dataset.region === themeRegion;
      button.classList.toggle("is-active", on);
      button.setAttribute("aria-pressed", String(on));
      button.onclick = () => {
        themeRegion = button.dataset.region;
        try { sessionStorage.setItem("simFlowRegion", themeRegion); } catch { /* ignore */ }
        renderThemes();
        if (!regionThemes().some((t) => t.id === activeTheme)) renderThemeDetail(false);
      };
    });
    root.querySelector("#theme-amount-view").hidden = themeMode !== "amount";
    root.querySelector("#theme-trend-view").hidden = themeMode !== "trend";
    els.themeList.classList.toggle("mode-trend", themeMode === "trend");
  }

  // Trend view: which themes money is starting to move into, measured size-neutrally as
  // net flow / traded value, last 5 days vs the 20 days before, relative to the median theme.
  function renderTrendSummary(themes) {
    const rising = themes.filter((t) => t.trend === "new" || t.trend === "accelerating").slice(0, 5);
    const falling = themes.filter((t) => t.trend === "reversing" || t.trend === "fading").slice(-3).reverse();
    const hot = themes.filter((t) => t.attention && !rising.includes(t)).slice(0, 3);
    const chip = (t) => {
      const extra = [streakText(t) ? `${trendOf(t).label}${streakText(t)}` : "", t.attention ? "売買急増" : ""].filter(Boolean).join("・");
      return `<button type="button" class="trend-chip is-${trendOf(t).cls}" data-id="${escapeHtml(t.id)}">${escapeHtml(t.short || t.label)}${extra ? `<em>${extra}</em>` : ""}<small>${pct(t.flowRatioPrior20d)}→${pct(t.flowRatio5d)}・中央値比${pts(t.flowAccelVsThemes)}</small></button>`;
    };
    const view = root.querySelector("#theme-trend-view");
    const base = regionBaseline();
    const hotGroup = hot.length ? `<div class="trend-group"><p class="trend-heading is-hot">売買代金が急に増えているテーマ</p><div class="trend-chips">${hot.map(chip).join("")}</div></div>` : "";
    const baseline = base ? `<p class="trend-baseline">比較の基準（${themes.length}テーマの中央値）: 流入率 ${pct(base.flowRatioPrior20d)} → ${pct(base.flowRatio5d)}（変化 ${pts(base.flowAccel)}）。これより大きく上がったテーマが「加速・新たに流入」です。</p>` : "";
    view.innerHTML = `${baseline}
      <div class="trend-group"><p class="trend-heading is-up">資金が向かい始めているテーマ</p>
        <div class="trend-chips">${rising.length ? rising.map(chip).join("") : '<span class="trend-none">目立った加速はありません</span>'}</div></div>
      <div class="trend-group"><p class="trend-heading is-down">出遅れている・勢いが落ちているテーマ</p>
        <div class="trend-chips">${falling.length ? falling.map(chip).join("") : '<span class="trend-none">目立った減速はありません</span>'}</div></div>${hotGroup}`;
    view.querySelectorAll(".trend-chip").forEach((node) => bindSelect(node, node.dataset.id));
  }

  function renderThemes() {
    if (themeRegion === "jp" && !(data.themesJp || []).length) themeRegion = "us";
    const all = regionThemes();
    if (!all.length) {
      els.themeBar.innerHTML = "";
      els.themeList.innerHTML = '<li class="theme-empty">テーマデータを取得できませんでした</li>';
      return;
    }
    const hasTrend = all.some((t) => typeof t.flowRatioPrior20d === "number");
    if (!hasTrend) themeMode = "amount";
    root.querySelector("#theme-mode-tabs").hidden = !hasTrend;
    renderModeTabs();
    const trendMode = themeMode === "trend";
    const valueMode = !trendMode && valueShareMode();
    const themes = trendMode ? [...all].sort((a, b) => (b.flowAccelVsThemes ?? 0) - (a.flowAccelVsThemes ?? 0))
      : valueMode ? [...all].sort((a, b) => marketShareOf(b) - marketShareOf(a)) : all;
    root.querySelector('#theme-mode-tabs [data-mode="amount"]').textContent = valueShareMode() ? "売買代金シェア" : "金額シェア";
    if (trendMode) renderTrendSummary(themes); else renderThemeBar();

    els.themeList.innerHTML = themes.map((theme, index) => {
      const state = flowState(theme.flowRatio5d);
      const inflow = theme.net5d > 0;
      const trend = trendOf(theme);
      return `<li class="theme-row${index >= 10 ? " is-extra" : ""}" data-id="${escapeHtml(theme.id)}" tabindex="0" role="button" aria-label="${escapeHtml(theme.label)}の資金フローを表示">
          <span class="theme-rank">${index + 1}</span>
          <span class="theme-swatch is-${trendMode ? trend.cls : state.key}" aria-hidden="true"></span>
          <span class="theme-name"><span class="name-full">${escapeHtml(theme.label)}</span><span class="name-short">${escapeHtml(theme.short || theme.label)}</span>${theme.attention ? ' <span class="attention-badge" title="売買代金が平常の1.5倍以上で、買いが優勢">売買急増</span>' : ""} <small>${escapeHtml(theme.symbol)}</small></span>
          ${valueMode
            ? `<span class="theme-share amount-only" title="市場全体の売買代金に占める割合">${marketShareOf(theme).toFixed(1)}%</span>
          <span class="theme-amount amount-only" title="1日平均の売買代金（直近5日）">${formatValue(theme.valueDailyRaw5d ?? theme.valueDaily5d, theme.currency)}</span>`
            : `<span class="theme-share amount-only">${inflow ? `${theme.share.toFixed(1)}%` : "—"}</span>
          <span class="theme-amount amount-only is-${inflow ? "in" : "out"}">${formatMoney(theme.net5d, theme.currency)}</span>`}
          <span class="theme-state amount-only is-${state.key}" title="流入率（5日の純流入÷売買代金）">${pct(theme.flowRatio5d)}</span>
          <span class="theme-rate trend-only" title="流入率（前20日→直近5日）">${pct(theme.flowRatioPrior20d)}<span aria-hidden="true">→</span><strong class="is-${state.key}">${pct(theme.flowRatio5d)}</strong></span>
          <span class="trend-badge trend-only is-${trend.cls}">${trend.label}${streakText(theme) ? `<small>${streakText(theme)}</small>` : ""}</span>
        </li>`;
    }).join("");
    els.themeList.querySelectorAll(".theme-row").forEach((row) => bindSelect(row, row.dataset.id));
    const more = root.querySelector("#theme-more");
    if (more) {
      more.hidden = themes.length <= 10;
      els.themeList.classList.remove("is-expanded");
      more.setAttribute("aria-expanded", "false");
      more.textContent = `すべてのテーマを見る（${themes.length}）`;
      more.onclick = () => {
        const expanded = els.themeList.classList.toggle("is-expanded");
        more.setAttribute("aria-expanded", String(expanded));
        more.textContent = expanded ? "上位10テーマだけ表示" : `すべてのテーマを見る（${themes.length}）`;
      };
    }
    root.querySelector("#theme-source").textContent = themeRegion === "jp"
      ? `日本株テーマ ${all.length}（代表銘柄の合計）` : `米国上場テーマETF ${all.length}本`;
    root.querySelector("#theme-note-region").textContent = themeRegion === "jp"
      ? "日本株テーマはETFではなく、各テーマの代表銘柄2〜5社のバスケットです。売買代金シェアは実際の売買代金の合計、流入率と勢いは各銘柄を同じ重みで合算した推定です（1銘柄に引っ張られないように）。"
      : "半導体（SMH）など時価総額加重のETFは大型株の比重が高く、AI・ソフトウェアなど他テーマと銘柄が重なることがあります。ロボット（ROBO）とクラウド（WCLD）は重なりを減らすため均等配分型のETFを使っています。";
    root.querySelector("#theme-sub-amount").textContent = valueMode
      ? `${marketValue().label}の売買代金＝100％（1日平均）` : "買い越しになったテーマの中での内訳（推定）";
    els.themeList.classList.toggle("region-jp", themeRegion === "jp");
    root.querySelector("#theme-note-amount").hidden = trendMode || valueMode;
    root.querySelector("#theme-note-value").hidden = !valueMode;
    root.querySelector("#theme-sub-amount").hidden = trendMode;
    root.querySelector("#theme-sub-trend").hidden = !trendMode;
    root.querySelector("#theme-note-trend").hidden = !trendMode;
    els.themeNote.textContent = regionStatus() === "stale" ? "最新の取得に失敗したため前回値を表示しています。" : "";
    if (activeTheme && all.some((t) => t.id === activeTheme)) renderThemeDetail(false);
  }

  function bindSelect(node, id) {
    const select = () => {
      activeTheme = activeTheme === id ? null : id;
      try { activeTheme ? sessionStorage.setItem("simFlowTheme", activeTheme) : sessionStorage.removeItem("simFlowTheme"); } catch { /* ignore */ }
      hideTooltip();
      renderThemeDetail(true);
    };
    node.addEventListener("click", select);
    node.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); select(); }
    });
  }

  function renderThemeDetail(scroll) {
    const theme = regionThemes().find((t) => t.id === activeTheme);
    root.querySelectorAll(".theme-seg, .theme-row, .trend-chip").forEach((node) => {
      const on = Boolean(theme) && node.dataset.id === theme.id;
      node.classList.toggle("is-selected", on);
      node.setAttribute("aria-pressed", String(on));
    });
    if (!theme || !Array.isArray(theme.series) || !theme.series.length) {
      els.detail.hidden = true;
      els.detailHint.hidden = false;
      return;
    }
    els.detail.hidden = false;
    els.detailHint.hidden = true;
    const short = flowState(theme.flowRatio5d);
    const long = flowState(theme.flowRatio20d ?? 0);
    els.detailTitle.innerHTML = `${escapeHtml(theme.label)} <small>${escapeHtml(theme.symbol)}</small>`;
    els.detailStats.innerHTML = `
      <div><dt>直近5日</dt><dd class="is-${short.key}">${short.label}（買い越し ${formatMoney(theme.net5d ?? 0, theme.currency)}）</dd></div>
      <div><dt>20日</dt><dd class="is-${long.key}">${long.label}（${formatMoney(theme.net20d ?? 0, theme.currency)}）</dd></div>
      <div><dt>流入率</dt><dd>${typeof theme.flowRatioPrior20d === "number" ? `${pct(theme.flowRatioPrior20d)} → ` : ""}<span class="is-${short.key}">${pct(theme.flowRatio5d)}</span>${theme.trend ? `（${trendOf(theme).label}${typeof theme.flowAccelVsThemes === "number" ? `・中央値比 ${pts(theme.flowAccelVsThemes)}` : ""}）` : ""}</dd></div>
      ${valueShareMode() ? `<div><dt>${marketValue().themesOnly ? "テーマETF合計に占める割合" : "市場の売買代金に占める割合"}</dt><dd>${marketShareOf(theme).toFixed(1)}%</dd></div>`
        : `<div><dt>流入テーマ内の内訳</dt><dd>${theme.share > 0 ? `${theme.share.toFixed(1)}%` : "—（売り越し）"}</dd></div>`}
      ${typeof (theme.valueDailyRaw5d ?? theme.valueDaily5d) === "number" ? `<div><dt>1日の売買代金</dt><dd>約${formatValue(theme.valueDailyRaw5d ?? theme.valueDaily5d, theme.currency)}</dd></div>` : ""}
      ${Array.isArray(theme.trendHistory) ? `<div><dt>勢いの履歴（10日）</dt><dd>${trendHistoryHtml(theme)}${streakText(theme) ? ` ${trendOf(theme).label}${streakText(theme)}` : ""}<span class="trend-history-note">右が最新・緑=流入へ／赤=流出へ</span></dd></div>` : ""}
      ${typeof theme.volumeSurge === "number" ? `<div><dt>売買代金</dt><dd class="${theme.attention ? "is-hot" : ""}">${surgeText(theme)}${theme.attention ? "（注目度が急上昇）" : ""}</dd></div>` : ""}`;
    renderBars(theme, els.detailBars);
    renderLine(theme, els.detailLine);
    renderRateLine(theme, els.detailRate);
    renderRelatedStocks(theme);
    renderBreakdown(theme);
    if (scroll) els.detail.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  // Oldest → newest, one square per trading day, coloured by that day's trend label.
  function trendHistoryHtml(theme) {
    const cells = theme.trendHistory.map((key, i) => {
      const t = TRENDS[key] || TRENDS.steady;
      const back = theme.trendHistory.length - 1 - i;
      return `<span class="trend-cell is-${t.cls}" title="${back ? `${back}日前` : "最新"}: ${t.label}"></span>`;
    }).join("");
    return `<span class="trend-history" role="img" aria-label="直近10営業日の勢い: ${theme.trendHistory.map((k) => (TRENDS[k] || TRENDS.steady).label).join("、")}">${cells}</span>`;
  }

  // Japanese baskets: which stocks make up the theme's trading. The flow itself is equal-weighted,
  // so a dominant stock is shown here rather than silently driving the theme.
  function renderBreakdown(theme) {
    let box = els.detail.querySelector(".theme-breakdown");
    if (!Array.isArray(theme.breakdown) || !theme.breakdown.length) { box?.remove(); return; }
    if (!box) {
      box = document.createElement("div");
      box.className = "theme-breakdown";
      els.detailStocks.before(box);
    }
    const lead = theme.breakdown[0];
    box.innerHTML = `<p class="theme-stocks-title">構成銘柄の売買代金の内訳（直近5日）${lead.valueShare >= 50 ? `<span class="breakdown-warn">${escapeHtml(lead.name)}が${Math.round(lead.valueShare)}%</span>` : ""}</p>
      <ul>${theme.breakdown.map((m) => {
        const state = flowState(m.flowRatio5d);
        return `<li><span class="breakdown-bar" style="--w:${m.valueShare}%"></span><span class="breakdown-name">${escapeHtml(m.name)}</span><span class="breakdown-share">${m.valueShare.toFixed(0)}%</span><span class="breakdown-rate is-${state.key}">流入率 ${pct(m.flowRatio5d)}</span></li>`;
      }).join("")}</ul>
      <p class="breakdown-note">テーマの資金フローは各銘柄を同じ重みで合算しています（売買代金の大きい1銘柄に引っ張られないように）。</p>`;
  }

  function renderRelatedStocks(theme) {
    const ids = theme.stocks || [];
    const stocks = stocksById ? ids.map((id) => stocksById.get(id)).filter(Boolean) : [];
    els.detailStocks.hidden = !stocks.length;
    if (!stocks.length) { els.detailStocks.innerHTML = ""; return; }
    els.detailStocks.innerHTML = `<p class="theme-stocks-title">このテーマに関連する掲載銘柄</p>
      <ul>${stocks.map((stock) => {
        const report = stock.reports?.company;
        const label = `${escapeHtml(stock.name)} <small>${escapeHtml(stock.ticker || "")}</small>`;
        return `<li>${report?.available && report.path ? `<a href="${escapeHtml(report.path)}">${label}</a>` : `<span>${label}</span>`}</li>`;
      }).join("")}</ul>`;
  }

  async function loadStocks() {
    try {
      const response = await fetch(STOCKS_URL, { cache: "no-cache" });
      if (!response.ok) return;
      const payload = await response.json();
      stocksById = new Map((payload.stocks || []).map((stock) => [stock.id, stock]));
      if (activeTheme) renderThemeDetail(false);
    } catch { /* related stocks are optional */ }
  }

  // Phones: a two-line summary first, so the stock list is not pushed far down the page.
  // The full charts and theme list open with "グラフと全テーマを見る".
  let expanded = false;
  try { expanded = sessionStorage.getItem("simFlowExpanded") === "1"; } catch { /* storage unavailable */ }

  function setExpanded(next) {
    expanded = next;
    try { sessionStorage.setItem("simFlowExpanded", next ? "1" : "0"); } catch { /* ignore */ }
    root.classList.toggle("is-expanded", expanded);
    els.expand.setAttribute("aria-expanded", String(expanded));
    els.expand.textContent = expanded ? "要約だけ表示" : "グラフと全テーマを見る";
    if (expanded) {
      renderChart(data.markets.find((m) => m.id === activeMarket));
      if (themeMode === "amount") renderThemeBar();
      if (activeTheme) renderThemeDetail(false);
    }
  }

  function renderSummary() {
    const rows = data.markets.map((market) => {
      const state = flowState(market.flowRatio5d);
      const word = state.key === "in" ? "買い優勢" : state.key === "out" ? "売り優勢" : "拮抗";
      return `<div class="summary-market"><span>${escapeHtml(market.label)}</span><strong class="is-${state.key}">${word}</strong><span>買い圧力 ${formatPct(market.flowRatio5d)}</span>${percentileText(market) ? `<small>${percentileText(market)}</small>` : ""}</div>`;
    }).join("");
    const picks = [];
    for (const region of ["us", "jp"]) {
      const themes = regionThemes(region);
      const rising = themes.filter((t) => t.trend === "new" || t.trend === "accelerating")
        .sort((a, b) => (b.flowAccelVsThemes ?? 0) - (a.flowAccelVsThemes ?? 0)).slice(0, 2);
      rising.forEach((t) => picks.push({ theme: t, region }));
    }
    const chips = picks.map(({ theme, region }) => `<button type="button" class="summary-chip" data-id="${escapeHtml(theme.id)}" data-region="${region}">
        <span>${region === "jp" ? "日本" : "米国"}</span>${escapeHtml(theme.short || theme.label)}<small>${trendOf(theme).label}${streakText(theme) ? `<wbr>・${streakText(theme)}` : ""}</small></button>`).join("");
    els.summary.innerHTML = `<div class="summary-markets">${rows}</div>
      <p class="summary-heading">資金が向かい始めているテーマ</p>
      <div class="summary-chips">${chips || '<span class="trend-none">目立った加速はありません</span>'}</div>`;
    els.summary.querySelectorAll(".summary-chip").forEach((node) => {
      node.addEventListener("click", () => {
        themeRegion = node.dataset.region;
        themeMode = "trend";
        activeTheme = node.dataset.id;
        try {
          sessionStorage.setItem("simFlowRegion", themeRegion);
          sessionStorage.setItem("simFlowThemeMode", themeMode);
          sessionStorage.setItem("simFlowTheme", activeTheme);
        } catch { /* ignore */ }
        setExpanded(true);
        renderThemes();
        renderThemeDetail(true);
      });
    });
  }

  function renderUpdated() {
    const asOf = data.markets.map((m) => `${m.label} ${m.asOf}`).join(" / ")
      + (data.jpMarketValue?.asOf ? ` / 東証全体の売買代金 ${data.jpMarketValue.asOf}` : "");
    const generated = new Date(data.generatedAt).toLocaleString("ja-JP", { dateStyle: "medium", timeStyle: "short" });
    els.updated.textContent = `データ基準日: ${asOf}（取得 ${generated}）`;
  }

  async function init() {
    try {
      const response = await fetch(`${FLOW_URL}?v=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      data = await response.json();
      if (!Array.isArray(data.markets) || !data.markets.length) throw new Error("no market data");
      renderMarket();
      renderThemes();
      renderSummary();
      els.expand.addEventListener("click", () => setExpanded(!expanded));
      setExpanded(expanded);
      loadStocks();
      mobileQuery.addEventListener?.("change", () => { if (themeMode === "amount") renderThemeBar(); renderThemeDetail(false); });
      renderUpdated();
      root.classList.remove("is-loading");
    } catch (error) {
      root.classList.add("is-error");
      els.verdict.textContent = "資金フローデータを読み込めませんでした";
      console.warn("market-flow:", error);
    }
  }

  let resizeTimer = 0;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (!data) return;
      renderChart(data.markets.find((m) => m.id === activeMarket));
      if (activeTheme) renderThemeDetail(false);
    }, 150);
  });

  init();
})();
