/* Hand-drawn SVG charts: no libraries, work offline, follow the theme. */
const SVGNS = 'http://www.w3.org/2000/svg';

function svgEl(name, attrs, children) {
  const el = document.createElementNS(SVGNS, name);
  for (const k in (attrs || {})) el.setAttribute(k, attrs[k]);
  for (const c of (children || [])) el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
  return el;
}

function scoreBand(score) {
  if (score >= 80) return 'good';
  if (score >= 60) return 'warn';
  return 'bad';
}

const BAND_COLOR = { good: 'var(--good)', warn: 'var(--warn)', bad: 'var(--bad)' };

/* Ring gauge 0-100 with the number in the middle. */
function gaugeChart(score, size) {
  size = size || 190;
  const r = size / 2 - 16, c = 2 * Math.PI * r;
  const value = Math.max(0, Math.min(100, score)) / 100;
  const color = BAND_COLOR[scoreBand(score)];
  return svgEl('svg', { viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: 'img',
      'aria-label': String(score) }, [
    svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: 'var(--surface-2)', 'stroke-width': 16 }),
    svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: color, 'stroke-width': 16,
      'stroke-linecap': 'round', 'stroke-dasharray': `${c * value} ${c}`,
      transform: `rotate(-90 ${size / 2} ${size / 2})` }),
    svgEl('text', { x: size / 2, y: size / 2 + 4, 'text-anchor': 'middle', 'font-size': size * 0.27,
      'font-weight': 800, fill: 'var(--text)' }, [String(score)]),
    svgEl('text', { x: size / 2, y: size / 2 + size * 0.17, 'text-anchor': 'middle', 'font-size': size * 0.075,
      fill: 'var(--muted)' }, ['/ 100'])
  ]);
}

/* Donut of {label, value, color} parts. */
function donutChart(parts, size, centerText) {
  size = size || 150;
  const total = parts.reduce((s, p) => s + p.value, 0);
  const r = size / 2 - 14, c = 2 * Math.PI * r;
  const svg = svgEl('svg', { viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: 'img' });
  svg.appendChild(svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: 'var(--surface-2)', 'stroke-width': 22 }));
  let offset = 0;
  if (total > 0) {
    for (const p of parts) {
      if (!p.value) continue;
      const len = c * p.value / total;
      svg.appendChild(svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: p.color,
        'stroke-width': 22, 'stroke-dasharray': `${Math.max(len - 2, 0.5)} ${c}`, 'stroke-dashoffset': -offset,
        transform: `rotate(-90 ${size / 2} ${size / 2})` }));
      offset += len;
    }
  }
  svg.appendChild(svgEl('text', { x: size / 2, y: size / 2 + 8, 'text-anchor': 'middle', 'font-size': 26,
    'font-weight': 800, fill: 'var(--text)' }, [String(centerText != null ? centerText : total)]));
  return svg;
}

/* Stacked columns: buckets = [{critical, error, warning}] */
function timelineChart(buckets, labels, width, height) {
  width = width || 520; height = height || 200;
  const pad = { l: 30, r: 8, t: 8, b: 24 };
  const iw = width - pad.l - pad.r, ih = height - pad.t - pad.b;
  const totals = buckets.map(b => b.critical + b.error + b.warning);
  const max = Math.max(1, ...totals);
  const svg = svgEl('svg', { viewBox: `0 0 ${width} ${height}`, width: '100%', role: 'img',
    preserveAspectRatio: 'xMidYMid meet', style: 'direction:ltr;max-height:' + (height + 40) + 'px' });
  for (let i = 0; i <= 3; i++) {
    const y = pad.t + ih - ih * i / 3;
    svg.appendChild(svgEl('line', { x1: pad.l, x2: width - pad.r, y1: y, y2: y, stroke: 'var(--border)', 'stroke-width': 1 }));
    svg.appendChild(svgEl('text', { x: pad.l - 6, y: y + 4, 'text-anchor': 'end', 'font-size': 11, fill: 'var(--muted)' },
      [String(Math.round(max * i / 3))]));
  }
  const n = Math.max(buckets.length, 1), slot = iw / n, bw = Math.max(slot - 4, 2);
  buckets.forEach((b, i) => {
    let y = pad.t + ih;
    for (const [key, color] of [['critical', 'var(--critical)'], ['error', 'var(--sev-error)'], ['warning', 'var(--sev-warning)']]) {
      const h = ih * b[key] / max;
      if (h <= 0) continue;
      y -= h;
      svg.appendChild(svgEl('rect', { x: pad.l + i * slot + 2, y, width: bw, height: h, rx: 2, fill: color }));
    }
  });
  if (labels) {
    svg.appendChild(svgEl('text', { x: pad.l, y: height - 6, 'font-size': 11, fill: 'var(--muted)' }, [labels[0]]));
    svg.appendChild(svgEl('text', { x: width - pad.r, y: height - 6, 'text-anchor': 'end', 'font-size': 11, fill: 'var(--muted)' }, [labels[1]]));
  }
  return svg;
}

/* Tiny line of scores (oldest first). */
function sparkline(values, width, height) {
  width = width || 110; height = height || 30;
  const svg = svgEl('svg', { viewBox: `0 0 ${width} ${height}`, width, height, role: 'img' });
  if (values.length < 2) {
    svg.appendChild(svgEl('circle', { cx: width / 2, cy: height / 2, r: 3, fill: 'var(--muted)' }));
    return svg;
  }
  const step = (width - 6) / (values.length - 1);
  const lo = Math.max(0, Math.min(...values) - 8), hi = Math.min(100, Math.max(...values) + 8);
  const pts = values.map((v, i) => [3 + i * step, 3 + (height - 6) * (1 - (v - lo) / Math.max(hi - lo, 1))]);
  svg.appendChild(svgEl('polyline', { points: pts.map(p => p.join(',')).join(' '), fill: 'none',
    stroke: 'var(--accent)', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
  const last = pts[pts.length - 1];
  svg.appendChild(svgEl('circle', { cx: last[0], cy: last[1], r: 3.5, fill: BAND_COLOR[scoreBand(values[values.length - 1])] }));
  return svg;
}

/* Progress ring: pct 0-100, spins slowly so it never looks frozen. */
function progressRing(pct, size) {
  size = size || 180;
  const r = size / 2 - 12, c = 2 * Math.PI * r;
  return svgEl('svg', { viewBox: `0 0 ${size} ${size}`, width: size, height: size, role: 'img' }, [
    svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: 'var(--surface-2)', 'stroke-width': 12 }),
    svgEl('circle', { cx: size / 2, cy: size / 2, r, fill: 'none', stroke: 'var(--accent)', 'stroke-width': 12,
      'stroke-linecap': 'round', 'stroke-dasharray': `${c * Math.max(pct, 4) / 100} ${c}`, class: 'ring-spin' }),
    svgEl('text', { id: 'ring-text', x: size / 2, y: size / 2 + 10, 'text-anchor': 'middle', 'font-size': 34,
      'font-weight': 800, fill: 'var(--text)' }, [Math.round(pct) + '%'])
  ]);
}
