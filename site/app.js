// Renders snapshot.json. All scoring logic lives in Python; this file only displays.
(function () {
  "use strict";

  const STATES = ["green", "yellow", "red"];
  const LEVEL = ["green", "yellow", "red"];           // score 0/1/2 -> class
  const ICON = { green: "●", yellow: "▲", red: "■", gray: "?" };
  const LABEL = { green: "绿", yellow: "黄", red: "红", gray: "无数据" };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function pill(cls, text) {
    return `<span class="pill ${cls}" aria-label="${esc(text || LABEL[cls])}">${ICON[cls]} ${esc(text || LABEL[cls])}</span>`;
  }

  function fmt(v, unit) {
    if (v === null || v === undefined) return "—";
    const abs = Math.abs(v);
    let s;
    if (unit === "人") s = Math.round(v).toLocaleString("en-US");
    else if (unit === "bp") s = (v > 0 ? "+" : "") + v.toFixed(0);
    else s = (abs >= 100 ? v.toFixed(0) : v.toFixed(2));
    return unit && unit !== "人" ? `${s}${unit === "%" ? "%" : " " + unit}` : s;
  }

  function renderHero(s) {
    const a = s.actions[s.state];
    const lamps = STATES.slice().reverse().map((st) =>
      `<div class="lamp ${st} ${st === s.state ? "on" : ""}" aria-hidden="true"><span>${st === s.state ? ICON[st] : ""}</span></div>`
    ).join("");
    const missing = s.missing_dimensions.length
      ? `<div class="warn-line">▲ 数据缺失/过期，以下维度未参与判定：${esc(s.missing_dimensions.join("、"))}</div>` : "";
    return `
      <section class="card hero ${s.state}" aria-label="综合状态">
        <div class="lights">${lamps}</div>
        <div>
          <h2>${esc(a.title)}</h2>
          <p class="summary">${esc(a.summary)}</p>
          <p class="reason"><span class="muted">判定依据：</span>${esc(s.reason)}</p>
          ${missing}
          <div class="meta">数据截至 ${esc(s.as_of)} · 生成于 ${esc(new Date(s.generated_at).toLocaleString("zh-CN"))}</div>
        </div>
      </section>`;
  }

  function renderActions(s) {
    const a = s.actions[s.state];
    const items = a.items.map((i) => `<li>${esc(i)}</li>`).join("");
    let reentry = "";
    if (s.reentry) {
      const r = s.reentry;
      const pct = Math.min(100, (r.weeks / r.required) * 100);
      reentry = `
        <div class="reentry">
          <strong>回补进度</strong>（上次红灯以来，信用 ≤ 黄 且综合 ≤ 黄）：${r.weeks} / ${r.required} 周
          ${r.met ? pill("green", "已满足，可分批回补") : ""}
          <div class="bar" role="progressbar" aria-valuenow="${r.weeks}" aria-valuemax="${r.required}"><div style="width:${pct}%"></div></div>
        </div>`;
    }
    const others = STATES.filter((st) => st !== s.state).map((st) => {
      const o = s.actions[st];
      return `<details><summary>${pill(st)} ${esc(o.title)}</summary>
        <p class="muted" style="margin:4px 0;font-size:13px">${esc(o.summary)}</p>
        <ul>${o.items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul></details>`;
    }).join("");
    const al = s.allocation;
    return `
      <section class="card actions" aria-label="操作建议">
        <h3>当前操作建议 · 仓位纪律 ${pill(s.state)}</h3>
        <ol>${items}</ol>
        ${reentry}
        <div class="meta">目标配置：股票 ${al.equity_target}% / 债券或现金 ${al.bond_target}% · 防御下限 ${al.equity_floor}%</div>
        ${others}
      </section>`;
  }

  function renderIndicator(i) {
    const cls = i.score === null ? "gray" : LEVEL[i.score];
    const rules = i.bands.map((b) => {
      const cur = b.metric && b.metric !== "value" && i.metrics[b.metric] !== undefined
        ? ` <b>${esc(fmt(i.metrics[b.metric], b.unit))}</b>` : "";
      return `<li><span>${esc(b.label)}${cur}</span><span>${esc(b.text)}</span></li>`;
    }).join("");
    const reasons = i.reasons.length ? ` · ${esc(i.reasons.join("、"))}` : "";
    const asof = i.stale
      ? `<div class="asof stale">▲ 数据过期或获取失败${i.as_of ? `（最新 ${esc(i.as_of)}）` : ""}，不参与判定</div>`
      : `<div class="asof">数据日期 ${esc(i.as_of)} · FRED ${esc(i.series)}${reasons}</div>`;
    return `
      <div class="ind">
        <div class="ind-head">
          <span class="ind-name">${esc(i.name)}</span>
          ${pill(cls)}
        </div>
        <div class="ind-value">${esc(fmt(i.value, i.unit))}</div>
        <ul class="rules">${rules}</ul>
        ${asof}
      </div>`;
  }

  function renderDims(s) {
    const cards = s.dimensions.map((d) => {
      const cls = d.score === null ? "gray" : LEVEL[d.score];
      return `
        <article class="card dim ${cls}">
          <div class="dim-head"><h4>${esc(d.name)}</h4>${pill(cls)}</div>
          ${d.indicators.map(renderIndicator).join("")}
        </article>`;
    }).join("");
    return `<section aria-label="维度指标"><h3>六大维度</h3><div class="dims">${cards}</div></section>`;
  }

  async function main() {
    const app = document.getElementById("app");
    try {
      const resp = await fetch("snapshot.json", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const s = await resp.json();
      app.innerHTML = renderHero(s) +
        `<div class="grid">${renderActions(s)}${renderDims(s)}</div>`;
      document.title = `${s.actions[s.state].title} · MacroDash`;
    } catch (e) {
      app.innerHTML = `<p class="error">无法加载 snapshot.json：${esc(e.message)}。请先运行 <code>python -m macrodash.refresh</code>。</p>`;
    }
  }

  main();
})();
