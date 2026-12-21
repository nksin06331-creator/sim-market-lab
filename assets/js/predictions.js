(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isNum = (v) => typeof v === "number" && Number.isFinite(v);

  const pct = (v, digits = 0) => {
    if (!isNum(v)) return "—";
    const n = (v * 100).toFixed(digits);
    return `${v > 0 ? "+" : v < 0 ? "−" : "±"}${n.replace("-", "")}%`;
  };
  const usd = (v) => {
    if (!isNum(v)) return "—";
    return `$${v.toFixed(2)}`;
  };
  const mdDate = (iso) => {
    if (!iso) return "—";
    const [, m, d] = iso.split("-");
    return `${Number(m)}/${Number(d)}`;
  };
  const todayJst = () => {
    const now = new Date(Date.now() + 9 * 3600 * 1000);
    return now.toISOString().slice(0, 10);
  };
  const daysBetween = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 86400000);

  function caseText(side, fmt) {
    if (fmt === "price" && isNum(side.price)) {
      const lo = side.priceLow ?? side.priceHigh;
      const hi = side.priceHigh ?? side.priceLow;
      const range = isNum(side.priceLow) && isNum(side.priceHigh)
        ? `${usd(Math.min(lo, hi))}〜${usd(Math.max(lo, hi))}` : "";
      return { main: usd(side.price), range };
    }
    const lo = Math.min(side.low ?? NaN, side.high ?? NaN);
    const hi = Math.max(side.low ?? NaN, side.high ?? NaN);
    return {
      main: pct(side.pct),
      range: isNum(lo) && isNum(hi) ? `${pct(lo)}〜${pct(hi)}` : "",
    };
  }

  // Range bar: failure band (red), success band (green), zero line, actual move.
  function rangeBar(item) {
    const s = item.prediction.success;
    const f = item.prediction.failure;
    const move = item.outcome?.move;
    const vals = [s.low, s.high, f.low, f.high, move, 0].filter(isNum);
    if (vals.length < 3) return "";
    let min = Math.min(...vals);
    let max = Math.max(...vals);
    const pad = (max - min) * 0.06 || 0.05;
    min -= pad; max += pad;
    const x = (v) => ((v - min) / (max - min)) * 100;
    const band = (lo, hi, cls) => {
      if (!isNum(lo) || !isNum(hi)) return "";
      const a = Math.min(lo, hi), b = Math.max(lo, hi);
      return `<span class="bar-band ${cls}" style="left:${x(a).toFixed(2)}%;width:${Math.max(x(b) - x(a), 1).toFixed(2)}%"></span>`;
    };
    const marker = isNum(move)
      ? `<span class="bar-actual" style="left:${x(move).toFixed(2)}%"><span class="bar-actual-label">${pct(move, 1)}</span></span>` : "";
    const label = isNum(move)
      ? `予想の幅と実際の値動き。実際は${pct(move, 1)}` : "失敗時と成功時に予想した値動きの幅";
    return `<div class="bar${isNum(move) ? " has-actual" : ""}" role="img" aria-label="${esc(label)}">
      <span class="bar-zero" style="left:${x(0).toFixed(2)}%"></span>
      ${band(f.low, f.high, "is-fail")}${band(s.low, s.high, "is-success")}${marker}
    </div>`;
  }

  function whenText(item, today) {
    if (!item.eventDate) return "";
    const d = daysBetween(today, item.eventDate);
    if (d > 0) return `あと${d}日`;
    if (d === 0) return "今日";
    return "結果待ち";
  }

  function itemHtml(item, today) {
    const p = item.prediction;
    const s = caseText(p.success, p.format);
    const f = caseText(p.failure, p.format);
    const o = item.outcome;
    const base = isNum(p.basePrice)
      ? `<span>基準 ${usd(p.basePrice)}（${mdDate(p.baseDate)}終値）</span>` : "";
    const prob = isNum(p.probability) ? `<span>成功の見込み ${Math.round(p.probability * 100)}%</span>` : "";
    const conf = item.dateConfidence && item.dateConfidence !== "確定" ? `（${esc(item.dateConfidence)}）` : "";

    let status = `<span class="pred-when">${esc(whenText(item, today))}</span>`;
    let result = "";
    if (o) {
      const cls = o.result === "成功" ? "is-success" : o.result === "失敗" ? "is-fail" : "is-hold";
      status = `<span class="pred-result ${cls}">${esc(o.result)}</span>`;
      const judge = o.inRange === true ? `<span class="pred-judge is-hit">予想の幅に入った</span>`
        : o.inRange === false ? `<span class="pred-judge is-miss">予想の幅から外れた</span>` : "";
      const closes = isNum(o.closeBefore) && isNum(o.closeAfter)
        ? `<span>${usd(o.closeBefore)} → ${usd(o.closeAfter)}</span>` : "";
      result = o.result === "延期"
        ? `<p class="pred-outcome">発表が延期されたため、判定の対象外です。</p>`
        : `<p class="pred-outcome"><span class="pred-move ${o.move > 0 ? "is-up" : o.move < 0 ? "is-down" : ""}">実際 ${pct(o.move, 1)}</span>${closes}${judge}</p>`;
    }

    return `<li class="pred-item">
      <div class="pred-id">
        <p class="pred-date"><time datetime="${esc(item.eventDate || "")}">${esc(mdDate(item.eventDate))}</time>${conf} ${status}</p>
        <h2><span class="pred-ticker">${esc(item.ticker)}</span><span class="pred-company">${esc(item.company || "")}</span></h2>
        <p class="pred-meta"><span>${esc(item.eventType || "")}</span><span>${esc(item.sector || "")}</span></p>
      </div>
      <dl class="pred-cases">
        <div class="pred-case is-success"><dt>成功したら</dt><dd><strong>${esc(s.main)}</strong><span>${esc(s.range)}</span></dd></div>
        <div class="pred-case is-fail"><dt>失敗したら</dt><dd><strong>${esc(f.main)}</strong><span>${esc(f.range)}</span></dd></div>
      </dl>
      <div class="pred-visual">
        ${rangeBar(item)}
        <p class="pred-sub">${base}${prob}</p>
        ${result}
      </div>
    </li>`;
  }

  function recordHtml(done) {
    const judged = done.filter((i) => i.outcome.inRange === true || i.outcome.inRange === false);
    const hits = judged.filter((i) => i.outcome.inRange).length;
    const held = done.filter((i) => i.outcome.result === "延期").length;
    if (!done.length) return `<p class="pred-record-empty">まだ結果の出た予想はありません。</p>`;
    const rate = judged.length ? Math.round((hits / judged.length) * 100) : null;
    return `<p class="pred-record-main"><strong>${hits}<small>/${judged.length}件</small></strong>
      <span>予想の幅に入った${rate === null ? "" : `（${rate}%）`}</span></p>
      <p class="pred-record-sub">結果が出た${done.length}件のうち${held ? `、延期の${held}件は判定から除いています` : "すべてを判定しています"}。</p>`;
  }

  function setupTabs() {
    const tabs = [$("tab-upcoming"), $("tab-done")];
    const select = (tab, focus) => {
      tabs.forEach((t) => {
        const on = t === tab;
        t.classList.toggle("is-active", on);
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
        $(t.getAttribute("aria-controls")).hidden = !on;
      });
      if (focus) tab.focus();
    };
    tabs.forEach((t, i) => {
      t.addEventListener("click", () => select(t));
      t.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        select(tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length], true);
      });
    });
  }

  async function init() {
    setupTabs();
    try {
      const res = await fetch("../data/predictions.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      const today = todayJst();
      const items = data.items || [];
      const upcoming = items.filter((i) => !i.outcome);
      const done = items.filter((i) => i.outcome).sort((a, b) => (b.outcome.announcedOn || b.eventDate || "").localeCompare(a.outcome.announcedOn || a.eventDate || ""));
      $("count-upcoming").textContent = upcoming.length;
      $("count-done").textContent = done.length;
      $("list-upcoming").innerHTML = upcoming.length ? upcoming.map((i) => itemHtml(i, today)).join("")
        : `<li class="pred-empty">いま予想中のイベントはありません。</li>`;
      $("list-done").innerHTML = done.length ? done.map((i) => itemHtml(i, today)).join("")
        : `<li class="pred-empty">まだ結果の出た予想はありません。</li>`;
      $("pred-record").innerHTML = recordHtml(done);
      const stamp = data.sheetUpdatedAt || data.generatedAt;
      const t = stamp ? new Date(stamp) : null;
      $("pred-updated").textContent = t
        ? `予想の更新：${t.toLocaleString("ja-JP", { timeZone: "Asia/Tokyo", year: "numeric", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}（日本時間）`
        : "";
    } catch (err) {
      $("pred-updated").textContent = "予想を読み込めませんでした。時間をおいて再読み込みしてください。";
      $("pred-record").innerHTML = "";
    }
  }

  init();
})();
