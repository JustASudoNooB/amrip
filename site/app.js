"use strict";
const D = __DATA__;
/* include engine.js */

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const still = matchMedia("(prefers-reduced-motion:reduce)").matches, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const pct = (v, d = 0) => (v < -5e-5 ? "\u2212" : "") + Math.abs(v * 100).toFixed(d) + "%", num = (v, d = 2) => (v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(d);
const segn = s => s.replace(/\u2212/g, "-").replace("%", ""), MON = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const when = i => MON[day(i).getUTCMonth()] + " " + day(i).getUTCFullYear(), COL = ["#ff5a1f", "#3aa0ff", "#ffc23d", "#4fe37a"], LOW = ["Nifty 50", "Nasdaq-100", "gold", "G-Secs"];
for (const e of check()) console.error("differs from Python", e);

const o = { ...MAVT, share: MAVT.share.slice(), on: ALL.slice() }, mute = [false, false, false, false], solo = [false, false, false, false];
let R, RAW, NIF, pf = at("2020-01-06"), playing = false, slow = true, lit = null;
const base = { mavt: play(MAVT), xmom: play(XMOM) };
const NIFTYFROM = s0 => { const l = new Float64Array(N).fill(NaN); for (let i = s0; i < N; i++) l[i] = CLEAN.px[0][i] / CLEAN.px[0][s0] * 100; return { lv: l, s0, ...grade(l, s0) }; };

function pen(c) {
  const b = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1), w = Math.round(b.width * d), h = Math.round(b.height * d);
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  const g = c.getContext("2d"); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, b.width, b.height); g.lineJoin = "round"; return [g, b.width, b.height];
}
const line = (g, pts) => { g.beginPath(); pts.forEach((q, k) => k ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1])); g.stroke(); };

/* ---------- the tape ---------- */
const TP = { L: 46, R: 14, T: 34 };
const tapeX = (w, i) => TP.L + (i - R.s0) / (N - 1 - R.s0) * (w - TP.L - TP.R);
function record() {                                    // everything on the tape that does not move
  const c = $("#tape"), b = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1); if (!b.width) return;
  lit = document.createElement("canvas"); lit.width = Math.round(b.width * d); lit.height = Math.round(b.height * d);
  const g = lit.getContext("2d"), w = b.width, h = b.height; g.setTransform(d, 0, 0, d, 0, 0); g.lineJoin = "round";
  const sm = w < 620, top = TP.T, mid = h * (sm ? .47 : .55), wy = h * (sm ? .605 : .695), wh = h * (sm ? .1 : .118), lo = Math.log(70), hi = Math.log(Math.max(700, R.end * 1.25, NIF.end * 1.25)), Y = v => mid - (Math.log(v) - lo) / (hi - lo) * (mid - top);
  g.font = "400 13px B"; g.fillStyle = "#7f8d85"; g.textAlign = "right"; g.strokeStyle = "#1f2925"; g.lineWidth = 1;
  for (const v of [100, 200, 400, 800, 1600]) if (v < Math.exp(hi)) { g.fillText(v, TP.L - 8, Y(v) + 4); line(g, [[TP.L, Y(v)], [w - TP.R, Y(v)]]); }
  g.textAlign = "center"; const every = w < 620 ? 4 : 2;
  for (let y = 2014; y <= 2026; y += every) { const x = tapeX(w, at(y + "-01-01")); g.fillText(y, x, wy + wh + 17); g.fillRect(x, wy + wh + 1, 1, 4); }
  const bw = 3, n = Math.floor((w - TP.L - TP.R) / bw), S = .045;
  const bars = (lv, col) => { g.fillStyle = col; for (let k = 0; k < n; k++) { const a = Math.max(R.s0 + 1, Math.round(R.s0 + k / n * (N - 1 - R.s0))), z = Math.min(N - 1, Math.round(R.s0 + (k + 1) / n * (N - 1 - R.s0))); let u = 0, v = 0; for (let i = a; i <= z; i++) { const r = lv[i] / lv[i - 1] - 1; if (r > u) u = r; if (r < v) v = r; } const y1 = wy - Math.min(1, u / S) * wh, y2 = wy - Math.max(-1, v / S) * wh; g.fillRect(TP.L + k * bw, y1, bw - 1, Math.max(1, y2 - y1)); } };
  if (o.limiter) bars(RAW.lv, "#59625d"); bars(R.lv, "#4fe37a");
  const path = (lv, col, lw) => { g.strokeStyle = col; g.lineWidth = lw; const q = []; for (let i = R.s0; i < N; i += 4) q.push([tapeX(w, i), Y(lv[i])]); q.push([tapeX(w, N - 1), Y(lv[N - 1])]); line(g, q); };
  path(NIF.lv, "#77827c", 1.6); path(R.lv, "#ff6a2f", 2.8);
}
function tape() {
  const [g, w, h] = pen($("#tape")); if (!lit || !w) return;
  const i = Math.round(pf), x = tapeX(w, pf), d = lit.width / w;
  g.globalAlpha = 1; g.drawImage(lit, 0, 0, x * d, lit.height, 0, 0, x, h); g.globalAlpha = .42; g.drawImage(lit, x * d, 0, lit.width - x * d, lit.height, x, 0, w - x, h); g.globalAlpha = 1;
  g.font = "600 14px B"; g.textAlign = "left"; g.fillStyle = "#ff7d49"; const name = o.rule === "hand" ? "Your mix" : o.rule.toUpperCase();
  g.fillText(name + " " + R.lv[i].toFixed(0), TP.L, 21); const k = g.measureText(name + " " + R.lv[i].toFixed(0)).width; g.fillStyle = "#a3ada7"; g.fillText("Nifty 50 " + NIF.lv[i].toFixed(0), TP.L + k + 18, 21);
  if (w > 560) { g.textAlign = "right"; g.fillStyle = "#7f8d85"; g.font = "400 14px B"; g.fillText("Calculated history. Both start at 100", w - TP.R, 21); }
  g.fillStyle = "#fff"; g.fillRect(x - 1, 28, 2, h * (w < 620 ? .705 : .815) - 28); g.beginPath(); g.moveTo(x - 7, 27); g.lineTo(x + 7, 27); g.lineTo(x, 36); g.fill();
}

/* ---------- strips ---------- */
$("#strips").innerHTML = NAMES.map((n, a) => `<div class="strip" style="--c:${COL[a]}"><div class="tapeL">${n.replace("-100", "<span>-100</span>")}</div>
 <div class="ms"><button class="mute" aria-pressed="false" aria-label="Mute ${n}">Mute</button><button class="solo" aria-pressed="false" aria-label="Solo ${n}">Solo</button></div>
 <div class="lane"><div class="scale" aria-hidden="true">${[0, 20, 40, 60, 80, 100].map(v => `<i style="bottom:calc(22px + ${v / 100}*(100% - 44px))">${v}</i>`).join("")}</div><div class="fader" role="slider" tabindex="0" aria-orientation="vertical" aria-label="${n} weight, percent" aria-valuemin="0" aria-valuemax="100"><b></b></div><canvas class="lad" style="width:100%;height:100%" aria-hidden="true"></canvas></div>
 <div class="out"><b class="seg"></b></div><p class="loud"></p></div>`).join("");
$("#strips").append($(".master"));
const strips = $$(".strip").map(e => ({ e, f: e.querySelector(".fader"), l: e.querySelector(".lad"), w: e.querySelector(".out b"), t: e.querySelector(".loud"), m: e.querySelector(".mute"), s: e.querySelector(".solo"), v: 0 }));
const VOL21 = [0, 1, 2, 3].map(a => { const w = [0, 0, 0, 0]; w[a] = 1; return Float64Array.from({ length: N }, (_, i) => volOf(CLEAN, w, i, 21)); });
function ladder(c, v) {
  const [g, w, h] = pen(c), n = 24, u = (h - 6) / n, k = Math.round(clamp(v / .6, 0, 1) * n);
  for (let s = 0; s < n; s++) { const on = s < k, hue = s < 9 ? "79,227,122" : s < 15 ? "255,190,60" : "255,70,58"; g.fillStyle = `rgba(${hue},${on ? 1 : .13})`; g.fillRect(4, h - 3 - (s + 1) * u + 1.5, w - 8, u - 2.5); }
}
function io(i) {                                       // loudness into and out of the limiter
  const [g, w, h] = pen($("#io")); if (!w) return; const L = 62, Rr = 48, n = 40, u = (w - L - Rr) / n, one = (lv, y, t) => { let s = 0, q = 0, c = 0; for (let k = Math.max(R.s0 + 1, i - 20); k <= i; k++) { const r = lv[k] / lv[k - 1] - 1; s += r; q += r * r; c++; } const v = c > 5 ? Math.sqrt(Math.max(0, (q - s * s / c) / (c - 1)) * 252) : 0, m = Math.round(clamp(v / .4, 0, 1) * n);
    for (let k = 0; k < n; k++) { const hue = k < 10 ? "79,227,122" : k < 20 ? "255,190,60" : "255,70,58"; g.fillStyle = `rgba(${hue},${k < m ? 1 : .13})`; g.fillRect(L + k * u, y, u - 2, 16); } g.font = "400 14px B"; g.fillStyle = "#c9d6ce"; g.textAlign = "right"; g.fillText(t, L - 9, y + 13); g.textAlign = "left"; g.fillText(pct(v), w - Rr + 8, y + 13); };
  one(RAW.lv, 14, o.limiter ? "before" : "index"); if (o.limiter) { one(R.lv, 40, "after"); const x = L + o.target / .4 * n * u - 1; g.fillStyle = "#fff"; g.fillRect(x - 1, 9, 2, 52); } else { g.fillStyle = "#93a39a"; g.fillText("The limiter is off", L, 54); }
}
const live = () => { const s = solo.some(x => x); return [0, 1, 2, 3].map(a => s ? solo[a] : !mute[a]); };
strips.forEach((s, a) => {
  s.m.onclick = () => { mute[a] = !mute[a]; if (mute[a]) solo[a] = false; mix(); }; s.s.onclick = () => { solo[a] = !solo[a]; if (solo[a]) mute[a] = false; mix(); };
  const take = v => { if (o.rule !== "hand") byHand(); o.share[a] = clamp(Math.round(v * 100) / 100, 0, 1); s.v = o.share[a]; mix(); };
  s.f.onpointerdown = e => { if (e.pointerType === "touch" && e.target.tagName !== "B") return; e.preventDefault(); s.f.focus({ preventScroll: true }); s.f.setPointerCapture(e.pointerId); const b = s.f.getBoundingClientRect(), go = q => take(1 - (q.clientY - b.top - 22) / (b.height - 44)); go(e); s.f.onpointermove = go; s.f.onpointerup = s.f.onpointercancel = () => { s.f.onpointermove = null; }; };
  s.f.onkeydown = e => { const k = { ArrowUp: .01, ArrowRight: .01, ArrowDown: -.01, ArrowLeft: -.01, PageUp: .1, PageDown: -.1 }[e.key], v = o.rule === "hand" ? o.share[a] : R.W[a][Math.round(pf)]; if (k || e.key === "Home" || e.key === "End") { e.preventDefault(); take(e.key === "Home" ? 0 : e.key === "End" ? 1 : v + k); } };
});
function byHand() { const i = Math.round(pf), e = R.ex[i] || 1; o.share = [0, 1, 2, 3].map(a => Math.round(R.W[a][i] / e * 100) / 100); if (!o.share.some(x => x)) o.share = [.25, .25, .25, .25]; o.rule = "hand"; }

/* ---------- needle meters ---------- */
function face(el, lo, hi, ticks, opt = {}) {
  const A = v => (-52 + 104 * clamp((v - lo) / (hi - lo), 0, 1)) * Math.PI / 180, P = (v, r) => [120 + r * Math.sin(A(v)), 168 - r * Math.cos(A(v))], arc = (a, z, r) => { const [x, y] = P(a, r), [u, v] = P(z, r); return `M${x} ${y}A${r} ${r} 0 0 1 ${u} ${v}`; };
  const id = el.id || "f" + Math.random().toString(36).slice(2);
  el.innerHTML = `<defs><radialGradient id="g${id}" cx=".5" cy="1.05" r="1.05"><stop offset="0" stop-color="#ffe9b0"/><stop offset=".7" stop-color="#f6e7c1"/><stop offset="1" stop-color="#dcc894"/></radialGradient></defs><rect width="240" height="150" rx="8" fill="url(#g${id})"/>
  ${opt.band ? `<path d="${arc(opt.band[0], opt.band[1], 100)}" stroke="#17181a" stroke-opacity=".2" stroke-width="17" fill="none"/>` : ""}<path d="${arc(lo, hi, 112)}" stroke="#17181a" stroke-width="2.5" fill="none"/>${opt.red != null ? `<path d="${arc(opt.red, hi, 112)}" stroke="#d92d1c" stroke-width="7" fill="none"/>` : ""}
  ${ticks.map(v => { const [x, y] = P(v, 112), [u, w] = P(v, 122), [q, r] = P(v, 134); return `<path d="M${x} ${y}L${u} ${w}" stroke="${opt.red != null && v > opt.red ? "#d92d1c" : "#17181a"}" stroke-width="2.5"/><text x="${q}" y="${r + 4}" text-anchor="middle" font-family="C" font-weight="600" font-size="14" fill="${opt.red != null && v > opt.red ? "#b3200f" : "#17181a"}">${opt.f ? opt.f(v) : v}</text>`; }).join("")}
  <text x="13" y="134" font-family="C" font-weight="800" font-size="19" fill="#17181a">${opt.t || ""}</text><text x="227" y="133" text-anchor="end" font-family="B" font-size="13" fill="#4d4535">${opt.u || ""}</text>
  <g class="nd"><path d="M120 168V50" stroke="#17181a" stroke-width="2.6"/><path d="M121.6 168V52" stroke="#000" stroke-opacity=".16" stroke-width="3"/></g><path d="M0 142H240V150H0Z" fill="#1c1d1f"/><circle cx="120" cy="150" r="15" fill="#1c1d1f"/>`;
  const nd = el.querySelector(".nd"); return v => nd.setAttribute("transform", `rotate(${A(v) * 180 / Math.PI} 120 168)`);
}
const needle = face($("#vu"), 0, 2, [0, .5, 1, 1.5, 2], { red: 1, f: v => v * 100, t: "At work, %", u: "red: borrowed" }); let nv = 1, nvel = 0;

/* ---------- knobs, switch, programmes ---------- */
function knob(id, key, a, z, step, show) {
  const k = $(id), put = () => { k.style.setProperty("--a", -135 + 270 * (o[key] * 100 - a) / (z - a) + "deg"); k.setAttribute("aria-valuenow", Math.round(o[key] * 100)); $(show).textContent = Math.round(o[key] * 100); }, set = v => { o[key] = clamp(Math.round(v / step) * step, a, z) / 100; if (!o.limiter) o.limiter = true; put(); mix(); };
  k.onpointerdown = e => { e.preventDefault(); k.focus({ preventScroll: true }); k.setPointerCapture(e.pointerId); const y = e.clientY, x = e.clientX, v0 = o[key] * 100; k.onpointermove = q => set(v0 + ((y - q.clientY) + (q.clientX - x)) / 150 * (z - a)); k.onpointerup = k.onpointercancel = () => { k.onpointermove = null; }; };
  k.onkeydown = e => { const d = { ArrowUp: step, ArrowRight: step, ArrowDown: -step, ArrowLeft: -step }[e.key]; if (d) { e.preventDefault(); set(o[key] * 100 + d); } };
  put(); return put;
}
const pT = knob("#kT", "target", 4, 14, 1, "#vT"), pC = knob("#kC", "cap", 100, 200, 10, "#vC");
$("#lim").onclick = () => { o.limiter = !o.limiter; mix(); };
$$(".prog button").forEach(b => b.onclick = () => { const r = b.dataset.r; if (r === "hand" && o.rule !== "hand") byHand(); o.rule = r; if (r === "mavt") { o.limiter = true; o.target = .08; o.cap = 1.5; } if (r === "xmom") o.limiter = false; pT(); pC(); mix(); });

/* ---------- recalculate everything ---------- */
function mix() {
  o.on = live(); R = play(o); RAW = o.limiter ? play({ ...o, limiter: false }) : R; NIF = NIFTYFROM(R.s0); pf = clamp(pf, R.s0, N - 1);
  strips.forEach((s, a) => { s.m.setAttribute("aria-pressed", mute[a]); s.s.setAttribute("aria-pressed", solo[a]); s.e.classList.toggle("off", !o.on[a]); });
  $$(".prog button").forEach(b => b.setAttribute("aria-pressed", b.dataset.r === o.rule)); $("#lim").setAttribute("aria-checked", o.limiter); $(".knobs").classList.toggle("off", !o.limiter);
  const cells = [["a year", R.cagr, NIF.cagr, 1], ["volatility", R.vol, NIF.vol, 1], ["worst fall", R.dd, NIF.dd, 1]].map(([t, v, n, d]) => `<div><dd>${segn(pct(v, d))}<small>Nifty 50 ${pct(n, d)}</small></dd><dt>% ${t}</dt></div>`);
  $("#res").innerHTML = cells.join("") + `<div><dd>${segn(num(R.sharpe))}<small>Nifty 50 ${num(NIF.sharpe)}</small></dd><dt>Sharpe ratio</dt></div>`;
  rows(); record(); show(true);
}
let said = -1;
function show(force) {
  const i = Math.round(pf);
  if (force || i !== said) {
    said = i; $("#date").textContent = iso(i); $("#tape").setAttribute("aria-valuenow", Math.round((i - R.s0) / (N - 1 - R.s0) * 100)); $("#tape").setAttribute("aria-valuetext", when(i) + ", level " + R.lv[i].toFixed(0));
    strips.forEach((s, a) => { const w = R.W[a][i], in_ = CLEAN.ok[a][i] >= 63; s.w.textContent = (w * 100).toFixed(0); s.t.textContent = !in_ ? "joins in 2021" : "volatility " + pct(VOL21[a][i]); ladder(s.l, VOL21[a][i]); s.f.setAttribute("aria-valuenow", Math.round((o.rule === "hand" ? o.share[a] : w) * 100)); });
    $("#cap").textContent = caption(i); io(i);
  }
  tape();
}
function caption(i) {
  const e = R.ex[i], held = [0, 1, 2, 3].filter(a => R.W[a][i] > .005).map(a => LOW[a]), list = held.length > 1 ? held.slice(0, -1).join(", ") + " and " + held[held.length - 1] : held[0];
  if (!held.length) return when(i) + ". Every channel is silent, so the money sits in cash.";
  if (!o.limiter) return when(i) + ". Holding " + list + (e < .97 ? ", with " + pct(1 - e) + " in cash." : e > 1.03 ? ", " + pct(e - 1) + " of it borrowed." : ".");
  return when(i) + (e < .55 ? ". Markets are loud. The limiter has cut the desk to " + pct(e) + " and the rest sits in cash." : e > 1.04 ? ". Quiet markets, so the limiter has turned the desk up to " + pct(e) + " with borrowed money." : ". " + pct(Math.min(1, e)) + " of the money is at work in " + list + ".");
}

/* ---------- transport ---------- */
const reels = [$("#reelL"), $("#reelR")]; let spin = 0;
function reel(el, full) { const r = 20 + 24 * full; el.innerHTML = `<circle r="48" fill="#8f8e86"/><circle r="47" fill="#d9d8d1"/><circle r="${r}" fill="#3a2419"/><circle r="${r - 1.5}" fill="none" stroke="#6b4433" stroke-width=".8"/><g transform="rotate(${spin})"><circle r="17" fill="#e9e8e3" stroke="#77766f"/>${[0, 120, 240].map(d => `<path transform="rotate(${d})" d="M-3 -47H3L2 -14H-2Z" fill="#c3c2bb" stroke="#8d8c85" stroke-width=".7"/>`).join("")}<circle r="6" fill="#17181a"/>${[0, 120, 240].map(d => `<rect transform="rotate(${d})" x="-1.2" y="-9" width="2.4" height="5" fill="#17181a"/>`).join("")}</g>`; }
const go = v => { playing = v; $("#go").textContent = v ? "Stop" : "Play"; if (v && pf >= N - 2) pf = R.s0; if (v) { last = 0; wake(); } };
$("#go").onclick = () => { go(!playing); };
$$("#speed button").forEach((b, k) => b.onclick = () => { slow = k === 0; $$("#speed button").forEach((x, j) => x.setAttribute("aria-pressed", j === k)); });
$("#jump").innerHTML = [["Taper tantrum, 2013", "2013-05-15"], ["Covid crash, 2020", "2020-02-12"], ["Rate rises, 2022", "2022-01-03"]].map(j => `<button data-d="${j[1]}">${j[0]}</button>`).join("");
$$("#jump button").forEach(b => b.onclick = () => { pf = clamp(at(b.dataset.d), R.s0, N - 1); slow = true; $$("#speed button").forEach((x, j) => x.setAttribute("aria-pressed", j === 0)); if (still) show(true); else go(true); wake(); });
const T = $("#tape"), scrub = e => { const b = T.getBoundingClientRect(); pf = clamp(R.s0 + (e.clientX - b.left - TP.L) / (b.width - TP.L - TP.R) * (N - 1 - R.s0), R.s0, N - 1); wake(); };
T.onpointerdown = e => { go(false); T.setPointerCapture(e.pointerId); scrub(e); T.onpointermove = scrub; T.onpointerup = T.onpointercancel = () => { T.onpointermove = null; }; };
T.onkeydown = e => { const k = { ArrowRight: 21, ArrowLeft: -21, PageUp: 252, PageDown: -252 }[e.key]; if (k) { e.preventDefault(); pf = clamp(pf + k, R.s0, N - 1); wake(); } };

/* ---------- sound: each month plays one note per channel, as loud as its weight ---------- */
let ac = null, bus, hear = false; const PENTA = [0, 2, 4, 7, 9];
$("#snd").onclick = () => { hear = !hear; $("#snd").setAttribute("aria-pressed", hear); if (hear && !ac) { ac = new (window.AudioContext || window.webkitAudioContext)(); const cp = ac.createDynamicsCompressor(); bus = ac.createGain(); bus.gain.value = .5; bus.connect(cp); cp.connect(ac.destination); } if (ac) hear ? ac.resume() : ac.suspend(); if (hear && !playing) go(true); };
function month(i) {
  const t = ac.currentTime + .03, v = [["triangle", 110, .9], ["sawtooth", 220, .22], ["sine", 440, .5], ["sine", 165, .7]];
  for (let a = 0; a < 4; a++) {
    const w = R.W[a][i]; if (w < .02) continue;
    const j = Math.max(0, i - 21), ret = CLEAN.px[a][i] / CLEAN.px[a][j] - 1, s = clamp(Math.round(ret * 60), -5, 9), f = v[a][1] * 2 ** ((PENTA[((s % 5) + 5) % 5] + 12 * Math.floor(s / 5)) / 12), at_ = t + a * .11, len = a === 2 ? 1.4 : .75;
    const q = ac.createOscillator(), g = ac.createGain(), l = ac.createBiquadFilter(); q.type = v[a][0]; q.frequency.value = f; l.type = "lowpass"; l.frequency.value = a === 1 ? 1400 : 4000;
    g.gain.setValueAtTime(.0001, at_); g.gain.exponentialRampToValueAtTime(Math.max(.001, v[a][2] * Math.min(1, w) * .8), at_ + .02); g.gain.exponentialRampToValueAtTime(.0001, at_ + len); q.connect(l); l.connect(g); g.connect(bus); q.start(at_); q.stop(at_ + len + .05);
  }
}

/* ---------- the loop ---------- */
let last = 0, raf = 0, seen = true, beat = -1;
new IntersectionObserver(e => { seen = e[0].isIntersecting; if (seen) wake(); }).observe($(".desk"));
function wake() { if (!raf) raf = requestAnimationFrame(tick); }
function tick(t) {
  raf = 0; const dt = last ? Math.min(60, t - last) : 16; last = t; let busy = playing;
  if (playing) { pf += dt * (slow ? .021 : .125); if (pf >= N - 1) { pf = N - 1; go(false); } const m = Math.floor(pf / 21); if (hear && m !== beat && ac) { beat = m; month(Math.round(pf)); } spin -= dt * (slow ? .12 : .4); }
  const i = Math.round(pf);
  strips.forEach((s, a) => { const g = o.rule === "hand" ? o.share[a] : clamp(R.W[a][i], 0, 1), d = g - s.v; if (Math.abs(d) > .002) { s.v += d * (still ? 1 : Math.min(1, dt * .013)); busy = true; } else s.v = g; s.f.style.setProperty("--v", s.v.toFixed(4)); });
  const f = (R.ex[i] - nv) * .00035 - nvel * .02; if (still) nv = R.ex[i]; else { nvel += f * dt; nv += nvel * dt; if (Math.abs(R.ex[i] - nv) > .002 || Math.abs(nvel) > 1e-5) busy = true; else { nv = R.ex[i]; nvel = 0; } } needle(nv);
  if (seen) { show(); const z = (pf - R.s0) / (N - 1 - R.s0); if (reels[0].getBoundingClientRect().width) { reel(reels[0], 1 - z); reel(reels[1], z); } }
  if (busy && seen) wake(); else last = 0;
}

/* ---------- mute rows ---------- */
const MUTES = [-1, 0, 1, 2, 3].map(k => { const on = ALL.map((_, a) => a !== k); return { k, m: play({ ...MAVT, on }), x: play({ ...XMOM, on }) }; });
$("#mutes").innerHTML = MUTES.map(r => `<button data-k="${r.k}" aria-pressed="false"><span>${r.k < 0 ? "All four" : "No " + LOW[r.k]}</span><span class="bars">${[["MAVT", r.m, "#ff6a2f"], ["XMOM", r.x, "#4fe37a"]].map(([n, s, c]) => `<span class="bar" style="--k:${c};--w:${(s.cagr * 100 / 20 * 100).toFixed(1)}%"><i role="img" aria-label="${n} ${pct(s.cagr, 1)} a year"></i><b>${segn(pct(s.cagr, 1))}</b></span>`).join("")}</span></button>`).join("") + `<p class="fine"><i class="k" style="background:#ff6a2f"></i>MAVT <i class="k" style="background:#4fe37a"></i>XMOM, percent a year</p>`;
$$("#mutes button").forEach(b => b.onclick = () => { const k = +b.dataset.k; for (let a = 0; a < 4; a++) { mute[a] = a === k; solo[a] = false; } if (o.rule === "hand") { Object.assign(o, { rule: "mavt", limiter: true, target: .08, cap: 1.5 }); pT(); pC(); } mix(); scrollTo({ top: 0, behavior: still ? "auto" : "smooth" }); });
function rows() { const s = solo.some(x => x), n = mute.filter(x => x).length, k = s ? -2 : n === 0 ? -1 : n === 1 ? mute.indexOf(true) : -2; $$("#mutes button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.k === k && o.rule !== "hand")); }
$("#muteText").textContent = `With all four markets MAVT makes ${pct(MUTES[0].m.cagr, 1)} a year and XMOM ${pct(MUTES[0].x.cagr, 1)}. Without the Nasdaq-100 they make ${pct(MUTES[2].m.cagr, 1)} and ${pct(MUTES[2].x.cagr, 1)}. No other channel matters as much.`;

/* ---------- limiter close-up ---------- */
const EV = [["Covid crash, 2020", "2020-02-19", "2020-03-23", "2020-01-15", "2020-06-15"], ["Taper tantrum, 2013", "2013-05-22", "2013-08-28", "2013-04-15", "2013-10-15"], ["Rate rises, 2022", "2022-01-03", "2022-06-30", "2021-12-01", "2022-08-15"]];
const OPEN = play({ ...MAVT, limiter: false }); let ev = 0;
$("#ev").innerHTML = EV.map((e, k) => `<button aria-pressed="${k === 0}">${e[0]}</button>`).join(""); $$("#ev button").forEach((b, k) => b.onclick = () => { ev = k; $$("#ev button").forEach((x, j) => x.setAttribute("aria-pressed", j === k)); closeup(); });
function closeup() {
  const [g, w, h] = pen($("#lm")), [, a, z, va, vz] = EV[ev], i0 = at(va), i1 = at(vz), ia = at(a), iz = at(z), L = 50, Rr = w > 560 ? 76 : 54, X = i => L + (i - i0) / (i1 - i0) * (w - L - Rr), M = base.mavt, S = .07, yT = 40, y1 = h * .47, wy = h * .72, wh = h * .17;
  g.fillStyle = "rgba(255,255,255,.06)"; g.fillRect(X(ia), 26, X(iz) - X(ia), h - 52); g.font = "400 14px B"; g.fillStyle = "#aab4ae"; g.textAlign = "center"; g.fillText(w < 560 ? "the shock" : "19 Feb to 23 Mar 2020|22 May to 28 Aug 2013|3 Jan to 30 Jun 2022".split("|")[ev], (X(ia) + X(iz)) / 2, 20);
  const nf = i => CLEAN.px[0][i] / CLEAN.px[0][ia] * 100, rw = i => OPEN.lv[i] / OPEN.lv[ia] * 100, ou = i => M.lv[i] / M.lv[ia] * 100; let lo = 1e9, hi = 0; for (let i = i0; i <= i1; i++) for (const f of [nf, rw, ou]) { lo = Math.min(lo, f(i)); hi = Math.max(hi, f(i)); }
  const Y = v => y1 - (v - lo) / (hi - lo) * (y1 - yT); g.textAlign = "right"; for (const v of [100, Math.round(lo)]) { g.fillStyle = "#7f8d85"; g.fillText(v, L - 8, Y(v) + 4); g.fillStyle = "#1f2925"; g.fillRect(L, Y(v), w - L - Rr, 1); }
  const curve = (f, c, lw) => { g.strokeStyle = c; g.lineWidth = lw; const q = []; for (let i = i0; i <= i1; i++) q.push([X(i), Y(f(i))]); line(g, q); }; curve(nf, "#77827c", 1.6); curve(rw, "#b9c2bc", 2.2); curve(ou, "#4fe37a", 3);
  g.textAlign = "left"; g.font = "600 13px B"; const end = [["Nifty", nf(i1), "#8d9891"], [w > 560 ? "No limiter" : "No lim.", rw(i1), "#c9d1cc"], ["MAVT", ou(i1), "#4fe37a"]].sort((p, q) => q[1] - p[1]); let py = -99; for (const [t, v, c] of end) { const y = Math.max(Y(v) + 4, py + 15); py = y; g.fillStyle = c; g.fillText(t, w - Rr + 6, y); }
  const bw = (w - L - Rr) / (i1 - i0); for (let i = i0 + 1; i <= i1; i++) { const a_ = OPEN.lv[i] / OPEN.lv[i - 1] - 1, b_ = M.lv[i] / M.lv[i - 1] - 1; const bar = (r, c, f) => { g.fillStyle = c; const y = wy - clamp(r / S, -1, 1) * wh; g.fillRect(X(i) - bw * f / 2, Math.min(y, wy), Math.max(1, bw * f), Math.max(1, Math.abs(y - wy))); }; bar(a_, "#5c6660", .86); bar(b_, "#4fe37a", .42); }
  g.strokeStyle = "#ff6a2f"; g.lineWidth = 2.6; const E = v => h - 12 - v / 1.6 * (h * .5), q = []; for (let i = i0; i <= i1; i++) q.push([X(i), E(M.ex[i])]); line(g, q); g.fillStyle = "#ff8a5c"; g.font = "600 13px B"; g.fillText(pct(M.ex[i1]), w - Rr + 6, E(M.ex[i1]) + 4); g.textAlign = "right"; g.fillText(pct(M.ex[i0]), L - 6, E(M.ex[i0]) + 4);
  const chg = l => l[iz] / l[ia] - 1, n = chg(CLEAN.px[0]), r = chg(OPEN.lv), m = chg(M.lv); let mn = 9, mx = 0; for (let i = ia; i <= iz; i++) { mn = Math.min(mn, M.ex[i]); mx = Math.max(mx, M.ex[i]); }
  $("#lmText").innerHTML = [[n, "Nifty 50 over the shaded days."], [r, "The same four markets with no limiter."], [m, "MAVT. " + (m > r ? `The limiter took the desk from ${pct(M.ex[ia])} to ${pct(mn)}, which saved ${((m - r) * 100).toFixed(1)} points.` : r > 0 ? `The mix was rising, so a smaller desk gave up ${((r - m) * 100).toFixed(1)} points.` : `The limiter cost ${((r - m) * 100).toFixed(1)} points this time. The slide was slow, and exposure moved between ${pct(mn)} and ${pct(mx)}.`)]].map(([v, t]) => `<div><b>${v > 0 ? "+" : ""}${pct(v, 1)}</b><p>${t}</p></div>`).join("") + `<p style="grid-column:1/-1;max-width:70ch">Over all ${Math.round(M.years)} years the limiter costs ${((OPEN.cagr - M.cagr) * 100).toFixed(1)} points of return a year (${pct(OPEN.cagr, 1)} without it, ${pct(M.cagr, 1)} with it) and cuts the worst fall from ${pct(OPEN.dd, 1)} to ${pct(M.dd, 1)}.</p>`;
}

/* ---------- the gate ---------- */
const BADRUN = play({ ...MAVT, gate: false }); let gate = true;
$("#gateText").textContent = `Left in, those two days take MAVT from ${pct(base.mavt.cagr, 1)} a year to ${pct(BADRUN.cagr, 1)}, and its worst fall from ${pct(base.mavt.dd, 1)} to ${pct(BADRUN.dd, 1)}. The checks catch them and carry the last good price forward. Switch the checks off to see it.`;
$("#gate").onclick = () => { gate = !gate; $("#gate").setAttribute("aria-checked", gate); $("#gateLab").textContent = gate ? "Price checks on" : "Price checks off"; gateDraw(); };
function gateDraw() {
  const [g, w, h] = pen($("#gt")), i0 = at("2019-07-01"), L = 50, Rr = 18, lo = Math.log(40), hi = Math.log(480), X = i => L + (i - i0) / (N - 1 - i0) * (w - L - Rr), Y = v => h - 34 - (Math.log(v) - lo) / (hi - lo) * (h - 62), M = gate ? base.mavt : BADRUN;
  g.font = "400 13px B"; g.textAlign = "right"; for (const v of [50, 100, 200, 400]) { g.fillStyle = "#7f8d85"; g.fillText(v, L - 8, Y(v) + 4); g.fillStyle = "#1f2925"; g.fillRect(L, Y(v), w - L - Rr, 1); } g.textAlign = "center"; g.fillStyle = "#7f8d85"; for (let y = 2020; y <= 2026; y += w < 420 ? 2 : 1) g.fillText(y, X(at(y + "-01-01")), h - 12);
  const curve = (l, c, lw) => { g.strokeStyle = c; g.lineWidth = lw; const q = []; for (let i = i0; i < N; i += i < i0 + 160 ? 1 : 3) q.push([X(i), Y(l[i])]); q.push([X(N - 1), Y(l[N - 1])]); line(g, q); }; if (!gate) curve(base.mavt.lv, "#3d4a43", 2); curve(M.lv, gate ? "#4fe37a" : "#ff4b3e", 2.8);
  g.textAlign = "left"; g.font = "600 14px B"; g.fillStyle = gate ? "#7ff0a0" : "#ff8a80"; g.fillText(gate ? "MAVT with the checks" : "MAVT with two bad days left in", L + 10, 24);
}
const LN = { stale_price: "stale prices", special_session_print: "special session prints", price_jump: "big jumps, reviewed", spike_repaired: "spikes repaired", forward_filled: "gaps filled", missing_trading_day: "missing days", print_on_exchange_holiday: "holiday print", eligibility_start: "late start" };
$("#lamps").innerHTML = D.log.sort((a, b) => b[2] - a[2]).map(l => `<div><b>${l[2]}</b><span>${LN[l[0]] || l[0]}</span></div>`).join("");

/* ---------- signal or hiss ---------- */
const NB = NIFTYFROM(base.mavt.s0), RG = s => { const e = 1.96 * Math.sqrt((1 + .5 * s.sharpe ** 2) / s.years); return [s.sharpe - e, s.sharpe + e]; };
$("#vus").innerHTML = [["Nifty 50", NB], ["MAVT", base.mavt], ["XMOM", base.xmom]].map(([n, s]) => `<div><svg viewBox="0 0 240 150" role="img" aria-label="${n} Sharpe ratio ${num(s.sharpe)}"></svg><p><b>${n}: ${num(s.sharpe)}</b>. The range runs from ${num(RG(s)[0])} to ${num(RG(s)[1])}.</p></div>`).join("");
$$("#vus svg").forEach((v, k) => { const s = [NB, base.mavt, base.xmom][k]; face(v, -.5, 1.5, [-.5, 0, .5, 1, 1.5], { band: RG(s), t: ["Nifty 50", "MAVT", "XMOM"][k], u: "Sharpe ratio", f: x => num(x, 1) })(s.sharpe); });
$("#hiss").textContent = `The low end for MAVT is ${num(RG(base.mavt)[0])}, so fourteen years of prices cannot rule out luck. XMOM's low end is ${num(RG(base.xmom)[0])}, and that still leans on the Nasdaq-100.`;

/* ---------- signal path ---------- */
$("#path").innerHTML = [["Prices", "Daily closes for four markets from Yahoo Finance, turned into rupees."], ["Checks", "16 checks look for stale prices, missed splits and holiday prints before anything is calculated."], ["Weights", "Set on the first trading day of the month and traded the day after, so no price is used early."], ["Limiter", "Checked every day. It trades when the right size is more than 10% away from the current one."], ["Costs", "Trading, borrowing and the yearly fee come off the level."], ["Second take", "A separate program rebuilds the level from the holdings. It agreed on all 3,559 MAVT days and 3,372 XMOM days."]].map(p => `<div><h3>${p[0]}</h3><p>${p[1]}</p></div>`).join("") + `<svg aria-hidden="true"></svg>`;
function cables() { const s = $("#path svg"), b = s.getBoundingClientRect(); if (!b.width) return; const u = b.width / 6, C = ["#ff5a1f", "#4fe37a", "#ffc23d", "#3aa0ff", "#ff4b3e"]; s.innerHTML = C.map((c, k) => { const x = k * u + 22, y = x + u; return `<path d="M${x} 28C${x + u * .2} 92 ${y - u * .2} 92 ${y} 28" fill="none" stroke="#000" stroke-opacity=".5" stroke-width="8" transform="translate(0 4)"/><path d="M${x} 28C${x + u * .2} 92 ${y - u * .2} 92 ${y} 28" fill="none" stroke="${c}" stroke-width="6" stroke-linecap="round"/>`; }).join("") + [0, 1, 2, 3, 4, 5].map(k => `<circle cx="${k * u + 22}" cy="28" r="9" fill="#d9d8d1" stroke="#55544e" stroke-width="2"/>`).join(""); }

const paint = () => { record(); show(true); closeup(); gateDraw(); cables(); wake(); };
mix(); strips.forEach((s, a) => { s.v = clamp(R.W[a][Math.round(pf)], 0, 1); }); nv = R.ex[Math.round(pf)]; if (still) { pf = at("2020-03-23"); nv = R.ex[Math.round(pf)]; }
document.fonts.ready.then(() => { paint(); if (!still) go(true); }); let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(paint, 80); });
