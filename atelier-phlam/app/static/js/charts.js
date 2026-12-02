/* Graphiques SVG légers, sans dépendance (fonctionne hors ligne / intranet). */
(function () {
  "use strict";
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function niceMax(v) {
    if (v <= 0) return 1;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    const n = v / p;
    const m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10;
    return m * p;
  }

  function shortMoney(v) {
    const a = Math.abs(v);
    if (a >= 1e6) return (v / 1e6).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " M€";
    if (a >= 1e3) return (v / 1e3).toLocaleString("fr-FR", { maximumFractionDigits: 0 }) + " k€";
    return Math.round(v).toLocaleString("fr-FR") + " €";
  }

  /**
   * Barres empilées par catégorie (x), avec ligne optionnelle (enveloppe).
   * opts: {labels:[], series:[{label,color,values:[]}], line:{label,color,values:[]}, height, fmt}
   */
  function stackedBars(opts) {
    const W = 720, H = opts.height || 280, L = 64, R = 16, T = 16, B = 34;
    const n = opts.labels.length;
    const totals = opts.labels.map((_, i) => opts.series.reduce((s, se) => s + (se.values[i] || 0), 0));
    const lineVals = opts.line ? opts.line.values : [];
    if (!totals.some((t) => t > 0) && !lineVals.some((v) => v > 0)) {
      return '<div class="empty"><strong>Aucune donnée sur la période</strong>Ajoutez des lignes au plan ou saisissez des enveloppes.</div>';
    }
    const max = niceMax(Math.max(1, ...totals, ...lineVals));
    const fmt = opts.fmt || shortMoney;
    const pw = W - L - R, ph = H - T - B;
    const bw = Math.min(70, (pw / Math.max(n, 1)) * 0.55);
    const x = (i) => L + (pw / n) * (i + 0.5);
    const y = (v) => T + ph - (v / max) * ph;
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.title || "Graphique")}">`;
    for (let k = 0; k <= 4; k++) {
      const v = (max / 4) * k, yy = y(v);
      s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}"/>`;
      s += `<text x="${L - 8}" y="${yy + 4}" text-anchor="end">${esc(fmt(v))}</text>`;
    }
    s += `<line class="axis" x1="${L}" x2="${W - R}" y1="${T + ph}" y2="${T + ph}"/>`;
    opts.labels.forEach((lab, i) => {
      let acc = 0;
      opts.series.forEach((se) => {
        const v = se.values[i] || 0;
        if (v <= 0) return;
        const y1 = y(acc + v), y0 = y(acc);
        s += `<rect x="${x(i) - bw / 2}" y="${y1}" width="${bw}" height="${Math.max(0, y0 - y1)}" fill="${esc(se.color)}" rx="2"><title>${esc(lab)} — ${esc(se.label)} : ${esc(fmt(v))}</title></rect>`;
        acc += v;
      });
      if (totals[i] > 0) s += `<text class="lbl" x="${x(i)}" y="${y(totals[i]) - 6}" text-anchor="middle">${esc(fmt(totals[i]))}</text>`;
      s += `<text x="${x(i)}" y="${H - 12}" text-anchor="middle" class="lbl">${esc(lab)}</text>`;
    });
    if (opts.line && lineVals.some((v) => v > 0)) {
      // une année sans enveloppe saisie n'est pas une enveloppe nulle : on coupe la ligne
      let seg = [];
      const flush = () => { if (seg.length > 1) s += `<polyline points="${seg.join(" ")}" fill="none" style="stroke:${esc(opts.line.color)}" stroke-width="2.5" stroke-dasharray="6 4"/>`; seg = []; };
      lineVals.forEach((v, i) => {
        if (v > 0) {
          seg.push(`${x(i)},${y(v)}`);
          s += `<circle cx="${x(i)}" cy="${y(v)}" r="4" style="fill:${esc(opts.line.color)}"><title>${esc(opts.line.label)} ${esc(opts.labels[i])} : ${esc(fmt(v))}</title></circle>`;
        } else flush();
      });
      flush();
    }
    s += "</svg>";
    let lg = '<div class="legend">' + opts.series.map((se) => `<span><i style="background:${esc(se.color)}"></i>${esc(se.label)}</span>`).join("");
    if (opts.line) lg += `<span><i class="line" style="background:${esc(opts.line.color)}"></i>${esc(opts.line.label)}</span>`;
    lg += "</div>";
    return s + lg;
  }

  /** Anneau. items: [{label,color,value}] */
  function donut(items, center, sub) {
    const total = items.reduce((s, i) => s + i.value, 0);
    const R = 70, r = 46, C = 90;
    let s = `<svg class="chart" viewBox="0 0 180 180" style="max-width:200px;margin:auto" role="img" aria-label="${esc(center || "")}">`;
    if (total <= 0) {
      s += `<circle cx="${C}" cy="${C}" r="${(R + r) / 2}" fill="none" stroke="var(--line)" stroke-width="${R - r}"/>`;
    } else {
      let a0 = -Math.PI / 2;
      items.forEach((it) => {
        if (it.value <= 0) return;
        const frac = it.value / total;
        const a1 = a0 + frac * Math.PI * 2;
        if (frac >= 0.9999) {
          s += `<circle cx="${C}" cy="${C}" r="${(R + r) / 2}" fill="none" stroke="${esc(it.color)}" stroke-width="${R - r}"><title>${esc(it.label)}</title></circle>`;
        } else {
          const large = a1 - a0 > Math.PI ? 1 : 0;
          const p = (rad, a) => `${C + rad * Math.cos(a)},${C + rad * Math.sin(a)}`;
          s += `<path d="M${p(R, a0)} A${R},${R} 0 ${large} 1 ${p(R, a1)} L${p(r, a1)} A${r},${r} 0 ${large} 0 ${p(r, a0)} Z" fill="${esc(it.color)}"><title>${esc(it.label)} : ${it.value.toLocaleString("fr-FR")}</title></path>`;
        }
        a0 = a1;
      });
    }
    s += `<text x="${C}" y="${C + 2}" text-anchor="middle" style="font-size:22px;font-weight:800;fill:var(--text)">${esc(center || "")}</text>`;
    if (sub) s += `<text x="${C}" y="${C + 20}" text-anchor="middle">${esc(sub)}</text>`;
    s += "</svg>";
    s += '<div class="legend" style="justify-content:center">' + items.filter((i) => i.value > 0).map((i) => `<span><i style="background:${esc(i.color)}"></i>${esc(i.label)} (${i.value.toLocaleString("fr-FR")})</span>`).join("") + "</div>";
    return s;
  }

  window.Charts = { stackedBars, donut, shortMoney };
})();
