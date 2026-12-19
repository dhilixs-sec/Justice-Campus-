/* Crisp zero-dependency SVG charts harmonized to Charcoal, Warm Taupe, Muted Gold */
import { esc } from "./ui.js";

const PALETTE = [
  "#1F2124", // Charcoal
  "#B8975A", // Muted Gold
  "#8C7E72", // Warm Taupe
  "#3F6B52", // Muted Sage
  "#3B556B", // Deep Slate
  "#9A7B43", // Deep Gold
  "#6B6056", // Dark Taupe
];

export function barChartSVG(entries, maxHeight = 175) {
  if (!entries.length) return `<p class="muted">No data yet.</p>`;
  const maxVal = Math.max(1, ...entries.map((e) => e.value));
  const width = 460;
  const padX = 28;
  const gap = 14;
  const barW = Math.max(18, (width - padX * 2 - gap * (entries.length - 1)) / entries.length);

  return `
    <svg viewBox="0 0 ${width} ${maxHeight + 52}" style="width:100%;height:auto;display:block;" role="img" aria-label="Bar chart">
      <line x1="${padX - 6}" y1="${maxHeight}" x2="${width - padX + 6}" y2="${maxHeight}" stroke="#DFD7CE" stroke-width="1.2"/>
      ${entries.map((e, i) => {
        const h = Math.max(3, Math.round((e.value / maxVal) * (maxHeight - 24)));
        const x = padX + i * (barW + gap);
        const y = maxHeight - h;
        const label = e.label.length > 10 ? e.label.slice(0, 9) + "…" : e.label;
        const fill = e.color || PALETTE[i % PALETTE.length];
        return `
          <g>
            <rect x="${x}" y="${y}" width="${barW}" height="${h}" rx="4" fill="${fill}">
              <title>${esc(e.label)}: ${e.value}</title>
            </rect>
            <text x="${x + barW / 2}" y="${y - 6}" text-anchor="middle" font-size="11" font-weight="700" fill="#1F2124">${e.value}</text>
            <text x="${x + barW / 2}" y="${maxHeight + 18}" text-anchor="middle" font-size="10" fill="#6B6056">${esc(label)}</text>
          </g>
        `;
      }).join("")}
    </svg>
  `;
}

export function donutChartSVG(entries) {
  const active = entries.filter((e) => e.value > 0);
  const total = active.reduce((acc, e) => acc + e.value, 0);
  if (!total) {
    return `<div class="muted" style="padding:20px 0;">No complaints recorded yet.</div>`;
  }
  const r = 58;
  const c = 2 * Math.PI * r;
  let offset = 0;

  const slices = active.map((e, i) => {
    const len = (e.value / total) * c;
    const stroke = e.color || PALETTE[i % PALETTE.length];
    const seg = `<circle r="${r}" cx="78" cy="78" fill="transparent" stroke="${stroke}" stroke-width="24"
      stroke-dasharray="${len} ${c}" stroke-dashoffset="${-offset}" transform="rotate(-90 78 78)">
      <title>${esc(e.label)}: ${e.value}</title></circle>`;
    offset += len;
    return seg;
  });

  return `
    <div style="display:flex;align-items:center;gap:22px;flex-wrap:wrap;">
      <svg viewBox="0 0 156 156" style="width:152px;height:152px;flex-shrink:0;" role="img" aria-label="Status distribution donut chart">
        <circle r="${r}" cx="78" cy="78" fill="transparent" stroke="#EDE8E1" stroke-width="24"/>
        ${slices.join("")}
        <text x="78" y="76" text-anchor="middle" font-family="Georgia,serif" font-size="24" font-weight="700" fill="#1F2124">${total}</text>
        <text x="78" y="94" text-anchor="middle" font-size="10" fill="#6B6056" letter-spacing="1">TOTAL</text>
      </svg>
      <div class="chart-legend" style="flex:1;min-width:160px;">
        ${entries.map((e, i) => {
          const pct = total ? Math.round((e.value / total) * 100) : 0;
          const swatch = e.color || PALETTE[i % PALETTE.length];
          return `
            <div class="legend-row">
              <span class="flex items-center gap-2"><span class="legend-swatch" style="background:${swatch};"></span>${esc(e.label)}</span>
              <strong>${e.value} <span class="muted" style="font-weight:400;">(${pct}%)</span></strong>
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `;
}

export function dualBarTrendSVG(series) {
  if (!series.length) return `<p class="muted">No trend data available.</p>`;
  const maxVal = Math.max(1, ...series.map((s) => s.total));
  const width = 460;
  const maxH = 160;
  const padX = 32;
  const slot = (width - padX * 2) / series.length;
  const bw = Math.min(24, slot * 0.34);

  return `
    <svg viewBox="0 0 ${width} ${maxH + 54}" style="width:100%;height:auto;display:block;" role="img" aria-label="Monthly complaint trend">
      <line x1="${padX - 8}" y1="${maxH}" x2="${width - padX + 8}" y2="${maxH}" stroke="#DFD7CE" stroke-width="1.2"/>
      ${series.map((s, i) => {
        const cx = padX + slot * i + slot / 2;
        const h1 = Math.max(3, Math.round((s.total / maxVal) * (maxH - 22)));
        const h2 = Math.max(2, Math.round((s.resolved / maxVal) * (maxH - 22)));
        return `
          <g>
            <rect x="${cx - bw - 2}" y="${maxH - h1}" width="${bw}" height="${h1}" rx="3" fill="#1F2124">
              <title>${esc(s.month)} Submitted: ${s.total}</title>
            </rect>
            <rect x="${cx + 2}" y="${maxH - h2}" width="${bw}" height="${h2}" rx="3" fill="#B8975A">
              <title>${esc(s.month)} Resolved: ${s.resolved}</title>
            </rect>
            <text x="${cx}" y="${maxH + 17}" text-anchor="middle" font-size="10" fill="#6B6056">${esc(s.month)}</text>
          </g>
        `;
      }).join("")}
      <g transform="translate(${padX}, ${maxH + 34})">
        <rect width="10" height="10" rx="2" fill="#1F2124"/>
        <text x="15" y="9" font-size="11" fill="#4F463F">Filed</text>
        <rect x="64" width="10" height="10" rx="2" fill="#B8975A"/>
        <text x="79" y="9" font-size="11" fill="#4F463F">Resolved / Closed</text>
      </g>
    </svg>
  `;
}
