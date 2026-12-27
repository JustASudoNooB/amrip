/* The rulebook in JavaScript. Every function mirrors indexing/engine.py and strategies.py; check() compares the two. */
const N = D.day.length, NAMES = ["Nifty 50", "Nasdaq-100", "Gold", "G-Secs"], COST = [3e-4, 20e-4, 10e-4, 25e-4], FEE = .005, T0 = Date.parse(D.start);
const day = i => new Date(T0 + D.day[i] * 864e5), iso = i => day(i).toISOString().slice(0, 10);
const at = s => { const k = (Date.parse(s) - T0) / 864e5; let i = D.day.findIndex(x => x >= k); return i < 0 ? N - 1 : i; };
const RATE = (() => { const a = new Float64Array(N); let k = 0; for (let i = 0; i < N; i++) { while (k + 1 < D.cash.length && D.cash[k + 1][0] <= D.day[i]) k++; a[i] = D.cash[k][1]; } return a; })();
const FIRST = D.day.map((_, i) => i).filter(i => i === 0 || iso(i).slice(0, 7) !== iso(i - 1).slice(0, 7));

function book(px) {
  const r = [], lr = [], ok = [];
  for (const p of px) {
    const a = new Float64Array(N), b = new Float64Array(N).fill(NaN), c = new Int32Array(N);
    for (let i = 1; i < N; i++) if (p[i] > 0 && p[i - 1] > 0) { a[i] = p[i] / p[i - 1] - 1; b[i] = Math.log(p[i] / p[i - 1]); c[i] = c[i - 1] + 1; }
    r.push(a); lr.push(b); ok.push(c);
  }
  return { px, r, lr, ok };
}
const CLEAN = book(D.px.map(a => Float64Array.from(a, v => v ?? NaN)));
const DIRTY = book((() => { const p = CLEAN.px.map(a => a.slice()); for (const [a, i, v] of D.bad) p[a][i] = v; return p; })());

function volOf(B, w, i, L) {
  let n = 0, s = 0, q = 0;
  for (let j = Math.max(1, i - L + 1); j <= i; j++) { let x = 0; for (let a = 0; a < 4; a++) if (w[a]) x += w[a] * B.lr[a][j]; if (x === x) { n++; s += x; q += x * x; } }
  return n < 10 ? 0 : Math.sqrt(Math.max(0, (q - s * s / n) / (n - 1)) * 252);
}
const loudest = (B, w, i) => Math.max(volOf(B, w, i, 63), volOf(B, w, i, 21));

function rawWeights(B, o, i) {
  const w = [0, 0, 0, 0];
  if (o.rule === "xmom") {
    const m = [0, 1, 2, 3].filter(a => o.on[a] && B.px[a][i - 21] > 0 && B.px[a][i - 252] > 0).map(a => [B.px[a][i - 21] / B.px[a][i - 252] - 1, a]).sort((x, y) => y[0] - x[0]).slice(0, 2);
    for (const [s, a] of m) if (s > 0) w[a] = .5;
    return w;
  }
  const el = [0, 1, 2, 3].filter(a => o.on[a] && B.ok[a][i] >= 63);
  if (!el.length) return w;
  if (o.rule === "hand") { const t = el.reduce((s, a) => s + o.share[a], 0); for (const a of el) w[a] = o.limiter ? (t ? o.share[a] / t : 0) : o.share[a]; return w; }
  const one = [0, 0, 0, 0]; let t = 0;
  for (const a of el) { const e = one.slice(); e[a] = 1; w[a] = 1 / volOf(B, e, i, 63); t += w[a]; }
  for (const a of el) w[a] /= t;
  if (.6 * el.length < 1) { for (const a of el) w[a] = 1 / el.length; return w; }
  for (let k = 0; k < 50; k++) {
    const over = el.filter(a => w[a] > .6 + 1e-12); if (!over.length) break;
    const ex = over.reduce((s, a) => s + w[a] - .6, 0), free = el.filter(a => w[a] < .6 && !over.includes(a)), f = free.reduce((s, a) => s + w[a], 0);
    for (const a of over) w[a] = .6; for (const a of free) w[a] += ex * w[a] / f;
  }
  return w;
}

/* o: rule mavt|xmom|hand, on [4], share [4], limiter, target, cap, gate */
function play(o) {
  const B = o.gate === false ? DIRTY : CLEAN, warm = o.rule === "xmom" ? 253 : 64, tgt = new Array(N).fill(null); let s0 = -1;
  for (const i of FIRST) {
    if (i < warm || i + 1 >= N) continue;
    let w = rawWeights(B, o, i);
    if (o.limiter && w.some(x => x)) { const v = loudest(B, w, i), k = v > 0 ? Math.min(o.target / v, o.cap) : 0; w = w.map(x => x * k); }
    tgt[i + 1] = w; if (s0 < 0) s0 = i + 1;
  }
  const lv = new Float64Array(N).fill(NaN), W = [0, 1, 2, 3].map(() => new Float64Array(N)), ex = new Float64Array(N);
  let w = tgt[s0].slice(), c = 1 - w[0] - w[1] - w[2] - w[3], pend = null, trades = 0;
  lv[s0] = 100; for (let a = 0; a < 4; a++) W[a][s0] = w[a]; ex[s0] = 1 - c;
  for (let i = s0 + 1; i < N; i++) {
    const yf = (D.day[i] - D.day[i - 1]) / 365, rc = (RATE[i - 1] + (c < 0 ? D.spread : 0)) * yf; let g = c * rc;
    for (let a = 0; a < 4; a++) g += w[a] * B.r[a][i];
    const dr = g - FEE * yf; let cost = 0;
    for (let a = 0; a < 4; a++) w[a] = w[a] * (1 + B.r[a][i]) / (1 + g); c = c * (1 + rc) / (1 + g);
    const t = tgt[i] || pend; pend = null;
    if (t) { for (let a = 0; a < 4; a++) cost += COST[a] * Math.abs(t[a] - w[a]); w = t.slice(); c = 1 - w[0] - w[1] - w[2] - w[3]; trades++; }
    if (o.limiter && i + 1 < N && !tgt[i + 1]) {
      const e = w[0] + w[1] + w[2] + w[3];
      if (e > 0) { const rel = w.map(x => x / e), v = loudest(B, rel, i); if (v > 0) { const ne = Math.min(o.target / v, o.cap); if (Math.abs(ne / e - 1) > .1) pend = rel.map(x => x * ne); } }
    }
    lv[i] = lv[i - 1] * (1 + dr - cost * (1 + dr)); for (let a = 0; a < 4; a++) W[a][i] = w[a]; ex[i] = w[0] + w[1] + w[2] + w[3];
  }
  return { lv, W, ex, s0, trades, ...grade(lv, s0) };
}
function grade(lv, s0) {
  let n = 0, s = 0, q = 0, pk = 0, dd = 0, cs = 0;
  for (let i = s0; i < N; i++) { cs += RATE[i]; pk = Math.max(pk, lv[i]); dd = Math.min(dd, lv[i] / pk - 1); if (i > s0) { const r = lv[i] / lv[i - 1] - 1; n++; s += r; q += r * r; } }
  const years = (D.day[N - 1] - D.day[s0]) / 365.25, cagr = (lv[N - 1] / lv[s0]) ** (1 / years) - 1, vol = Math.sqrt((q - s * s / n) / (n - 1) * 252);
  return { years, cagr, vol, sharpe: (cagr - cs / (N - s0)) / vol, dd, end: lv[N - 1] };
}
const ALL = [true, true, true, true], NONDX = [true, false, true, true];
const MAVT = { rule: "mavt", on: ALL, share: [.25, .25, .25, .25], limiter: true, target: .08, cap: 1.5, gate: true }, XMOM = { ...MAVT, rule: "xmom", limiter: false };
function check() {
  const cases = { "MAVT": MAVT, "MAVT without NDX": { ...MAVT, on: NONDX }, "XMOM": XMOM, "XMOM without NDX": { ...XMOM, on: NONDX }, "MAVT limiter off": { ...MAVT, limiter: false }, "MAVT at 12% and 200%": { ...MAVT, target: .12, cap: 2 }, "hand, even, limited": { ...MAVT, rule: "hand" }, "hand, 60/20/10/30, open": { ...MAVT, rule: "hand", share: [.6, .2, .1, .3], limiter: false }, "XMOM limited": { ...XMOM, limiter: true }, "MAVT, gate off": { ...MAVT, gate: false } };
  const bad = [];
  for (const [k, o] of Object.entries(cases)) { const r = play(o), a = [r.cagr, r.vol, r.sharpe, r.dd, r.end], b = D.check[k]; a.forEach((v, j) => { if (Math.abs(v - b[j]) > (j === 4 ? 2e-4 * b[j] : 2e-5)) bad.push(k + " " + j + " " + v + " " + b[j]); }); }
  return bad;
}
