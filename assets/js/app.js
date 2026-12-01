const DATA_URL = "./data/stocks.json";
const PRICE_URL = "./data/prices.json";
const SIGNAL_URL = "./data/signals.json";

const state = {
  stocks: [],
  prices: {},
  signals: {},
  scenarios: {},
  market: "all",
  query: "",
  sort: "default",
  view: "list"
};

const VIEW_STORAGE_KEY = "sim-market-lab-view-v1";
let savedScroll = 0;
try {
  const saved = JSON.parse(sessionStorage.getItem(VIEW_STORAGE_KEY) || "null");
  if (saved) {
    if (["all", "JP", "US"].includes(saved.market)) state.market = saved.market;
    if (["default", "name", "price-desc", "signal-asc", "signal-desc"].includes(saved.sort)) state.sort = saved.sort;
    if (["card", "list"].includes(saved.view)) state.view = saved.view;
    if (typeof saved.query === "string") state.query = saved.query;
    if (Number.isFinite(saved.scroll)) savedScroll = Math.max(0, saved.scroll);
  }
} catch { /* Storage can be unavailable in private browsing. */ }

function saveView() {
  try {
    sessionStorage.setItem(VIEW_STORAGE_KEY, JSON.stringify({
      market: state.market, query: state.query, sort: state.sort, view: state.view,
      scroll: window.scrollY
    }));
  } catch { /* Browsing remains usable without storage. */ }
}
window.addEventListener("pagehide", saveView);
document.addEventListener("click", (event) => {
  if (event.target.closest("a[href]")) saveView();
});

const compactMediaQuery = window.matchMedia("(max-width: 760px)");

const elements = {
  results: document.querySelector("#stock-results"),
  resultStatus: document.querySelector("#result-status"),
  search: document.querySelector("#stock-search"),
  filters: document.querySelector("#market-filters"),
  sort: document.querySelector("#stock-sort"),
  cardView: document.querySelector("#card-view"),
  listView: document.querySelector("#list-view"),
  totalCount: document.querySelector("#total-count"),
  japanCount: document.querySelector("#japan-count"),
  usCount: document.querySelector("#us-count"),
  priceSummary: document.querySelector("#price-summary")
};

function formatPrice(value, currency) {
  if (!Number.isFinite(value)) return "取得準備中";
  return new Intl.NumberFormat("ja-JP", {
    style: "currency",
    currency,
    maximumFractionDigits: currency === "JPY" ? 0 : 2
  }).format(value);
}

function formatChange(price) {
  if (!Number.isFinite(price?.change) || !Number.isFinite(price?.changePct)) return "前日比 —";
  const sign = price.change > 0 ? "+" : "";
  const digits = price.currency === "JPY" ? 0 : 2;
  return `${sign}${price.change.toFixed(digits)} (${sign}${price.changePct.toFixed(2)}%)`;
}

function changeClassName(price) {
  const change = Number(price?.change);
  if (!Number.isFinite(change) || change === 0) return "";
  return change > 0 ? "is-positive" : "is-negative";
}

const ZONE_CLASSES = { "売られすぎ": "is-oversold", "中立": "is-neutral", "買われすぎ": "is-overbought" };

function zoneChip(signal) {
  const chip = document.createElement("span");
  chip.className = `zone-chip ${ZONE_CLASSES[signal.zone] || "is-pending"}`;
  chip.textContent = signal.zone;
  return chip;
}

function staleBadge(price) {
  if (price?.status !== "stale") return null;
  const badge = document.createElement("span");
  badge.className = "stale-badge";
  badge.textContent = "前回値";
  badge.title = "最新株価の取得に失敗したため、前回の正常値を表示しています";
  return badge;
}

function formatDate(value) {
  if (!value) return "株価未取得";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("ja-JP", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}

function parseScenarioPrice(text) {
  if (!text) return null;
  const normalized = String(text).replace(/,/g, "").replace(/[^\d.-]/g, "");
  const value = Number(normalized);
  return Number.isFinite(value) ? value : null;
}

function clampPercent(value) {
  if (!Number.isFinite(value)) return null;
  return Math.min(100, Math.max(0, value));
}

function liveValuationPosition(stockId) {
  const price = state.prices[stockId]?.price;
  const scenario = state.scenarios[stockId];
  if (!Number.isFinite(price) || !scenario) return null;
  const { bear, bull } = scenario;
  if (!Number.isFinite(bear) || !Number.isFinite(bull) || bear >= bull) return null;
  return clampPercent(((price - bear) / (bull - bear)) * 100);
}

function getSignal(stockId) {
  const source = state.signals[stockId];
  const position = source?.position;
  const livePosition = liveValuationPosition(stockId);
  const allowedZones = ["売られすぎ", "中立", "買われすぎ"];
  if (!Number.isFinite(position) || !allowedZones.includes(source?.zone)) {
    return { position: 50, valuationPosition: livePosition, zone: "判定保留", asOf: null, pending: true };
  }
  return {
    position: Math.min(100, Math.max(0, position)),
    valuationPosition: livePosition,
    zone: source.zone,
    asOf: source.asOf || null,
    pending: false
  };
}

function parseScenarioDocument(stock, html) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const labels = Array.from(doc.querySelectorAll(".position-labels span"));
  if (labels.length < 3) return null;
  const bear = parseScenarioPrice(labels[0].textContent);
  const base = parseScenarioPrice(labels[1].textContent);
  const bull = parseScenarioPrice(labels[2].textContent);
  if (![bear, base, bull].every(Number.isFinite)) return null;
  return { bear, base, bull };
}

async function loadScenarioBounds(stocks) {
  const entries = await Promise.all(stocks.map(async (stock) => {
    const path = stock.reports?.valuation?.path;
    if (!stock.reports?.valuation?.available || !path) return null;
    try {
      const response = await fetch(`${path}?v=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) return null;
      const scenario = parseScenarioDocument(stock, await response.text());
      return scenario ? [stock.id, scenario] : null;
    } catch (error) {
      console.warn(`Failed to load scenario bounds for ${stock.id}`, error);
      return null;
    }
  }));
  return Object.fromEntries(entries.filter(Boolean));
}

function reportLink(report, number, label, compact = false) {
  const available = Boolean(report?.available && report?.path);
  const link = document.createElement(available ? "a" : "span");
  link.className = `report-link${available ? "" : " is-disabled"}`;
  if (available) link.href = report.path;
  else {
    link.setAttribute("aria-disabled", "true");
    link.title = "レポート準備中";
  }
  const numberLabel = compact ? number : `REPORT ${number}`;
  link.innerHTML = `<small>${numberLabel}</small><span>${label}${available ? " →" : "（準備中）"}</span>`;
  return link;
}

function quoteStatusText(price) {
  return `${formatDate(price?.marketTime)}${price?.status === "stale" ? "（取得失敗・前回の正常値）" : ""}`;
}

function signalNoteText(signal) {
  const analysis = signal.asOf ? `分析基準日：${signal.asOf}` : "3つのレポート作成後に判定します";
  const current = Number.isFinite(signal.valuationPosition) ? ` ／ 現在株価の位置（参考）：${signal.valuationPosition.toFixed(1)}%` : "";
  return analysis + current;
}

function createCard(stock) {
  const price = state.prices[stock.id] || null;
  const signal = getSignal(stock.id);
  const card = document.createElement("article");
  card.className = "stock-card";

  const head = document.createElement("div");
  head.className = "card-head";
  const identity = document.createElement("div");
  const ticker = document.createElement("p");
  ticker.className = "ticker";
  ticker.textContent = stock.ticker;
  const name = document.createElement("h3");
  name.className = "company-name";
  name.textContent = stock.name;
  const englishName = document.createElement("p");
  englishName.className = "company-name-en";
  englishName.textContent = stock.nameEn;
  identity.append(ticker, name, englishName);
  const badge = document.createElement("span");
  badge.className = "market-badge";
  badge.textContent = stock.marketLabel;
  head.append(identity, badge);

  const sector = document.createElement("p");
  sector.className = "sector";
  sector.textContent = stock.sector;

  const changeClass = changeClassName(price) ? ` ${changeClassName(price)}` : "";
  const pricePanel = document.createElement("div");
  pricePanel.className = "price-panel";
  pricePanel.innerHTML = `
    <div><span class="metric-label">現在株価</span><strong class="price-value">${formatPrice(Number(price?.price), stock.currency)}</strong><small class="price-date">${formatDate(price?.marketTime)}</small></div>
    <div><span class="metric-label">前日比</span><strong class="change-value${changeClass}">${formatChange(price)}</strong><small class="price-date">${price?.status === "stale" ? "前回の正常値を表示中" : "前営業日との比較"}</small></div>`;

  const signalBlock = document.createElement("div");
  signalBlock.className = "signal-block";
  signalBlock.innerHTML = `
    <div class="signal-heading"><span>3レポート総合判定</span><strong class="zone-chip ${ZONE_CLASSES[signal.zone] || "is-pending"}">${signal.zone}</strong></div>
    <div class="signal-track" aria-label="3レポート総合判定 ${signal.zone}"><span class="signal-marker${signal.pending ? " is-pending" : ""}" style="left:${signal.position}%"></span></div>
    <div class="signal-scale"><span>売られすぎ</span><span>中立</span><span>買われすぎ</span></div>
    <p class="signal-zone" data-signal-note="${stock.id}">${signalNoteText(signal)}</p>`;

  const actions = document.createElement("div");
  actions.className = "card-actions";
  actions.append(
    reportLink(stock.reports.company, "01", "企業について"),
    reportLink(stock.reports.valuation, "02", "現在の株価"),
    reportLink(stock.reports.catalysts, "03", "今後のカタリスト")
  );

  card.append(head, sector, pricePanel, signalBlock, actions);
  return card;
}

function closeOtherCompactRows(currentRow) {
  document.querySelectorAll(".stock-row.is-expanded").forEach((row) => {
    if (row === currentRow) return;
    const toggle = row.querySelector(".stock-row-toggle");
    const details = row.querySelector(".stock-row-details");
    row.classList.remove("is-expanded");
    if (toggle) {
      toggle.textContent = "+";
      toggle.setAttribute("aria-expanded", "false");
    }
    if (details) details.hidden = true;
  });
}

function createCompactRow(stock) {
  const price = state.prices[stock.id] || null;
  const signal = getSignal(stock.id);
  const row = document.createElement("article");
  row.className = "stock-row stock-row-compact";

  const summary = document.createElement("div");
  summary.className = "stock-row-summary";

  const identity = document.createElement("div");
  identity.className = "stock-row-identity";
  const ticker = document.createElement("strong");
  ticker.textContent = stock.ticker;
  const name = document.createElement("span");
  name.textContent = stock.name;
  identity.append(ticker, name);

  const priceCell = document.createElement("div");
  priceCell.className = "stock-row-price";
  const priceLabel = document.createElement("small");
  priceLabel.textContent = "現在株価";
  const priceStrong = document.createElement("strong");
  priceStrong.textContent = formatPrice(Number(price?.price), stock.currency);
  priceCell.append(priceLabel, priceStrong);

  const toggle = document.createElement("button");
  toggle.className = "stock-row-toggle";
  toggle.type = "button";
  toggle.textContent = "+";
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-label", `${stock.ticker}の詳細を開く`);

  const judgment = document.createElement("small");
  judgment.className = "compact-judgment";
  judgment.append("総合判定 ", zoneChip(signal));
  identity.append(judgment);
  const stale = staleBadge(price);
  if (stale) priceCell.append(stale);
  summary.append(identity, priceCell, toggle);

  const details = document.createElement("div");
  details.className = "stock-row-details";
  details.hidden = true;

  const tags = document.createElement("div");
  tags.className = "stock-row-tags";
  const market = document.createElement("span");
  market.textContent = stock.marketLabel;
  const sector = document.createElement("span");
  sector.textContent = stock.sector;
  const date = document.createElement("span");
  date.textContent = quoteStatusText(price);
  tags.append(market, sector, date);

  const detailGrid = document.createElement("div");
  detailGrid.className = "stock-row-detail-grid";
  detailGrid.innerHTML = `
    <div>
      <small>前日比</small>
      <strong class="change-value ${changeClassName(price)}">${formatChange(price)}</strong>
    </div>
    <div>
      <small>3レポート総合判定</small>
      <strong><span class="zone-chip ${ZONE_CLASSES[signal.zone] || "is-pending"}">${signal.zone}</span></strong>
    </div>`;

  const signalNote = document.createElement("p");
  signalNote.className = "stock-row-note";
  signalNote.dataset.signalNote = stock.id;
  signalNote.textContent = signalNoteText(signal);

  const actions = document.createElement("div");
  actions.className = "stock-row-actions";
  actions.append(
    reportLink(stock.reports.company, "01", "企業について"),
    reportLink(stock.reports.valuation, "02", "現在の株価"),
    reportLink(stock.reports.catalysts, "03", "今後のカタリスト")
  );

  details.append(tags, detailGrid, signalNote, actions);
  row.append(summary, details);

  // The whole summary row is a tap target; the button keeps keyboard and screen-reader semantics.
  summary.addEventListener("click", (event) => {
    if (event.target.closest(".stock-row-toggle")) return;
    toggle.click();
  });
  toggle.addEventListener("click", () => {
    const nextExpanded = !row.classList.contains("is-expanded");
    closeOtherCompactRows(row);
    row.classList.toggle("is-expanded", nextExpanded);
    details.hidden = !nextExpanded;
    toggle.textContent = nextExpanded ? "−" : "+";
    toggle.setAttribute("aria-expanded", String(nextExpanded));
    toggle.setAttribute("aria-label", `${stock.ticker}の詳細を${nextExpanded ? "閉じる" : "開く"}`);
  });

  return row;
}

function createList(stocks, compact = false) {
  const list = document.createElement("div");
  list.className = "stock-list";
  if (!compact) {
    const header = document.createElement("div");
    header.className = "stock-row stock-row-header";
    header.setAttribute("aria-hidden", "true");
    for (const label of ["銘柄", "市場", "現在株価・前日比", "3レポート総合判定", "レポート"]) {
      const cell = document.createElement("span");
      cell.textContent = label;
      header.append(cell);
    }
    list.append(header);
  }
  stocks.forEach((stock) => {
    if (compact) {
      list.append(createCompactRow(stock));
      return;
    }
    const price = state.prices[stock.id] || null;
    const signal = getSignal(stock.id);
    const row = document.createElement("article");
    row.className = "stock-row";

    const identity = document.createElement("div");
    identity.className = "stock-row-identity";
    const ticker = document.createElement("strong");
    ticker.textContent = stock.ticker;
    const name = document.createElement("span");
    name.textContent = stock.name;
    identity.append(ticker, name);

    const market = document.createElement("span");
    market.className = "stock-row-market";
    market.textContent = stock.marketLabel;

    const priceCell = document.createElement("div");
    priceCell.className = "stock-row-price";
    const priceStrong = document.createElement("strong");
    priceStrong.textContent = formatPrice(Number(price?.price), stock.currency);
    const priceChange = document.createElement("span");
    priceChange.className = `change-value ${changeClassName(price)}`;
    priceChange.textContent = formatChange(price);
    const priceSmall = document.createElement("small");
    priceSmall.textContent = formatDate(price?.marketTime);
    const stale = staleBadge(price);
    if (stale) priceSmall.append(" ", stale);
    priceCell.append(priceStrong, priceChange, priceSmall);

    const signalCell = document.createElement("div");
    signalCell.className = "stock-row-signal";
    const signalStrong = document.createElement("strong");
    signalStrong.append(zoneChip(signal));
    const signalSmall = document.createElement("small");
    signalSmall.textContent = signal.asOf ? `分析基準日：${signal.asOf}` : "判定保留";
    signalCell.append(signalStrong, signalSmall);

    const actions = document.createElement("div");
    actions.className = "stock-row-actions";
    actions.append(
      reportLink(stock.reports.company, "01", "企業", true),
      reportLink(stock.reports.valuation, "02", "株価", true),
      reportLink(stock.reports.catalysts, "03", "材料", true)
    );
    row.append(identity, market, priceCell, signalCell, actions);
    list.append(row);
  });
  return list;
}

function visibleStocks() {
  const query = state.query.trim().toLocaleLowerCase("ja");
  const filtered = state.stocks.filter((stock) => {
    const marketMatch = state.market === "all" || stock.market === state.market;
    const searchable = [stock.ticker, stock.quoteSymbol, stock.name, stock.nameEn, stock.sector, stock.marketLabel].join(" ").toLocaleLowerCase("ja");
    return marketMatch && searchable.includes(query);
  });

  return filtered.sort((a, b) => {
    if (state.sort === "name") return a.name.localeCompare(b.name, "ja");
    if (state.sort === "price-desc") return (Number(state.prices[b.id]?.price) || -Infinity) - (Number(state.prices[a.id]?.price) || -Infinity);
    if (state.sort === "signal-asc" || state.sort === "signal-desc") {
      const left = getSignal(a.id);
      const right = getSignal(b.id);
      if (left.pending !== right.pending) return left.pending ? 1 : -1;
      if (left.pending) return a.order - b.order;
      return state.sort === "signal-asc" ? left.position - right.position : right.position - left.position;
    }
    return a.order - b.order;
  });
}

function syncControls() {
  if (state.market === "all" && state.sort === "price-desc") state.sort = "default";
  elements.sort.querySelector('[value="price-desc"]').disabled = state.market === "all";
  elements.search.value = state.query;
  elements.sort.value = state.sort;
  elements.filters.querySelectorAll("[data-market]").forEach((item) => {
    const active = item.dataset.market === state.market;
    item.classList.toggle("is-active", active);
    item.setAttribute("aria-pressed", String(active));
  });
  for (const [button, view] of [[elements.cardView, "card"], [elements.listView, "list"]]) {
    button.classList.toggle("is-active", state.view === view);
    button.setAttribute("aria-pressed", String(state.view === view));
  }
}

function render() {
  syncControls();
  saveView();
  const stocks = visibleStocks();
  const compact = compactMediaQuery.matches;
  elements.results.replaceChildren();
  const marketLabel = { JP: "日本株", US: "米国株" }[state.market];
  const query = state.query.trim();
  const context = [marketLabel, query && `「${query}」`].filter(Boolean).join(" ・ ");
  elements.resultStatus.textContent = `${context ? `${context}：` : ""}${stocks.length}件 / 全${state.stocks.length}件を表示`;
  elements.results.className = state.view === "card" ? "stock-grid" : "";

  if (!stocks.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const message = document.createElement("p");
    message.textContent = "条件に一致する銘柄がありません。";
    const reset = document.createElement("button");
    reset.type = "button";
    reset.className = "reset-button";
    reset.textContent = "検索と絞り込みをクリア";
    reset.addEventListener("click", () => {
      state.query = "";
      state.market = "all";
      render();
      elements.search.focus();
    });
    empty.append(message, reset);
    elements.results.append(empty);
    return;
  }

  if (state.view === "list") elements.results.append(createList(stocks, compact));
  else stocks.forEach((stock) => elements.results.append(createCard(stock)));
}

function updateSummary(pricePayload) {
  elements.totalCount.textContent = state.stocks.length;
  elements.japanCount.textContent = state.stocks.filter((stock) => stock.market === "JP").length;
  elements.usCount.textContent = state.stocks.filter((stock) => stock.market === "US").length;
  const quotes = Object.values(state.prices);
  const times = quotes.map((quote) => quote.marketTime).filter((time) => time && Number.isFinite(Date.parse(time)));
  times.sort((a, b) => Date.parse(a) - Date.parse(b));
  const staleCount = quotes.filter((quote) => quote.status === "stale").length;
  const failedCount = Math.max(staleCount, Number(pricePayload.errorCount) || 0);
  const range = times.length ? `${formatDate(times[0])}〜${formatDate(times[times.length - 1])}` : "未取得";
  elements.priceSummary.textContent = `株価の基準日時：${range}${failedCount ? ` ／ ${failedCount}銘柄で取得失敗（前回値または未取得）` : ""}`;
}

function showLoadError(error) {
  console.error(error);
  elements.resultStatus.textContent = "読み込みに失敗しました";
  const panel = document.createElement("p");
  panel.className = "error-state";
  panel.textContent = "銘柄データを読み込めませんでした。時間をおいて再度お試しください。";
  elements.results.replaceChildren(panel);
}

async function init() {
  try {
    const [stockResponse, priceResponse, signalResponse] = await Promise.all([
      fetch(`${DATA_URL}?v=${Date.now()}`, { cache: "no-store" }),
      fetch(`${PRICE_URL}?v=${Date.now()}`, { cache: "no-store" }),
      fetch(`${SIGNAL_URL}?v=${Date.now()}`, { cache: "no-store" })
    ]);
    if (!stockResponse.ok || !priceResponse.ok || !signalResponse.ok) throw new Error("Data request failed");
    const stockPayload = await stockResponse.json();
    const pricePayload = await priceResponse.json();
    const signalPayload = await signalResponse.json();
    state.stocks = Array.isArray(stockPayload.stocks) ? stockPayload.stocks : [];
    state.prices = pricePayload.prices || {};
    state.signals = signalPayload.signals || {};
    updateSummary(pricePayload);
    render();
    requestAnimationFrame(() => {
      if (!location.hash && savedScroll) window.scrollTo({ top: savedScroll, behavior: "instant" });
    });
    // Scenario positions are supplementary; they never delay the catalogue.
    loadScenarioBounds(state.stocks).then((scenarios) => {
      state.scenarios = scenarios;
      // Update only the supplementary text, preserving focus and expanded rows.
      document.querySelectorAll("[data-signal-note]").forEach((node) => {
        node.textContent = signalNoteText(getSignal(node.dataset.signalNote));
      });
    });
  } catch (error) {
    showLoadError(error);
  }
}

document.addEventListener("keydown", (event) => {
  if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
  if (event.target.closest("input, select, textarea, [contenteditable]")) return;
  event.preventDefault();
  elements.search.focus();
});

elements.search.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && state.query) {
    state.query = "";
    render();
  }
});

elements.search.addEventListener("input", (event) => {
  state.query = event.target.value;
  render();
});

elements.filters.addEventListener("click", (event) => {
  const button = event.target.closest("[data-market]");
  if (!button) return;
  state.market = button.dataset.market;
  elements.filters.querySelectorAll("[data-market]").forEach((item) => {
    const active = item === button;
    item.classList.toggle("is-active", active);
    item.setAttribute("aria-pressed", String(active));
  });
  render();
});

elements.sort.addEventListener("change", (event) => {
  state.sort = event.target.value;
  render();
});

function setView(view) {
  state.view = view;
  const cardActive = view === "card";
  elements.cardView.classList.toggle("is-active", cardActive);
  elements.listView.classList.toggle("is-active", !cardActive);
  elements.cardView.setAttribute("aria-pressed", String(cardActive));
  elements.listView.setAttribute("aria-pressed", String(!cardActive));
  render();
}

elements.cardView.addEventListener("click", () => setView("card"));
elements.listView.addEventListener("click", () => setView("list"));

if (compactMediaQuery.addEventListener) {
  compactMediaQuery.addEventListener("change", render);
} else {
  compactMediaQuery.addListener(render);
}

init();
