/* 뒷면 번호 비추기(/scan/). app.js 다음에 실린다. 카메라 영상과 사진은 이 기기 안에서만 읽고 어디로도 보내지 않는다.
   차례: 카메라나 사진에서 틀 안만 잘라 반듯이 돌린다 → 숫자를 읽는다(tesseract) → 등록된 번호인지 조각과 맞댄다 → 거듭 같게 읽히면 출생 기록을 그린다 */
"use strict";
{
const SET = JSON.parse($("#scan-set").textContent), TOOL = BASE + "/vendor/tesseract/", PAGE = document.title;
const ui = Object.fromEntries(["scope", "view", "cam", "still", "aim", "load", "now", "heard", "help", "shoot", "pick", "type", "try", "torch", "zoom", "small", "large", "stop", "file", "hand", "no", "no-told", "record", "mine", "keys-idle", "keys-live"].map((x) => [x, $("#" + x)]));
const born = () => $("#stamp").content.firstElementChild.cloneNode(true); // 등록 도장
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const num = (n) => n.toLocaleString("ko");
/** 화면의 상태 줄. 훑는 동안 자주 바뀌므로 읽어 주는 기기에는 loud인 것만 따로 알린다. */
const now = (text, loud) => { if (ui.now.textContent !== text) ui.now.textContent = text; if (loud) ui.heard.textContent = text; };
const button = (text, cls, go) => { const b = el("button", cls, text); b.type = "button"; b.addEventListener("click", go); return b; };
const link = (text, href) => { const a = el("a", "", text); a.href = href; return a; };
const para = (cls, ...kids) => { const p = el("p", cls); p.append(...kids); return p; };
/** 막혔을 때: 까닭과 다음 할 일을 적고, 할 일을 단추로 놓는다. */
function help(text, ...acts) {
  ui.help.hidden = !text;
  ui.help.replaceChildren(...(text ? [el("p", "", text)] : []));
  if (text && acts.length) ui.help.append(para("row", ...acts));
}

/* ── 받기. 정한 시간 안에 답이 없으면 그만두고 까닭을 담아 던진다. 3초가 지나면 느리다고 알린다 */
const RECORD = "등록 기록", READER = "번호 읽는 도구", QUIET = 20000;
class Lost extends Error { constructor(why, what, old) { super(why); this.what = what; this.old = !!old; } } // old: 쪽을 새로 고쳐야 하는 것
const got = new Map();
async function piece(name) {
  if (got.has(name)) return got.get(name);
  const slow = setTimeout(() => now("인터넷이 느립니다. 등록 기록을 받고 있습니다."), 3000), stop = new AbortController(), end = setTimeout(() => stop.abort(), QUIET);
  try {
    let r, v;
    try { r = await fetch(`${BASE}/scan/${SET.ver}/${name}`, { signal: stop.signal }); } catch { throw new Lost(stop.signal.aborted ? "20초 동안 답이 없음" : "인터넷에 닿지 않음", RECORD); }
    if (r.status === 404) throw new Lost("등록 기록이 새 자료로 바뀌었습니다.", RECORD, true);
    if (!r.ok) throw new Lost(`응답 ${r.status}`, RECORD);
    try { v = await r.json(); } catch { throw new Lost(stop.signal.aborted ? "받다가 멈춤" : "자료가 깨져 있음", RECORD); }
    if (!v || typeof v !== "object" || Array.isArray(v)) throw new Lost("자료가 깨져 있음", RECORD);
    got.set(name, v);
    return v;
  } finally { clearTimeout(slow); clearTimeout(end); }
}
let book0 = null;
/** 색인: 등록된 업소번호 전부와, 어느 조각에 무엇이 있는지. */
async function index() {
  if (book0) return book0;
  const x = await piece("i.json");
  if (typeof x.d !== "string" || !Array.isArray(x.h)) throw new Lost("자료가 깨져 있음", RECORD);
  let last = 0;
  const ids = x.d.split(",").map((g) => String(last += parseInt(g, 36)));
  return (book0 = { ids, at: new Map(ids.map((h, i) => [h, i])), h: x.h, n: x.n.split(",").map((s) => s.split("-")), kinds: x.k });
}
/** 차례대로 놓인 조각들 가운데, 이것이 들어 있을 마지막 조각. */
const within = (list, over) => { let lo = 0, hi = list.length; while (lo < hi) { const mid = (lo + hi) >> 1; if (over(list[mid])) hi = mid; else lo = mid + 1; } return lo - 1; };
/** 업소 한 곳의 자료. 색인에 없으면 null. 색인에는 있는데 조각에 없으면 없는 번호라고 하지 않고 자료가 잘못됐다고 알린다. */
async function homeOf(h) {
  const x = await index(), at = x.at.get(h);
  if (at == null) return null;
  const v = (await piece(`h/${within(x.h, (s) => s > at)}.json`))[h];
  if (!v) throw new Lost("받은 등록 기록이 서로 맞지 않습니다.", RECORD, true);
  return v;
}
/** 뒷번호가 범위 글(1-30,32) 안에 있는가. */
const inside = (t, tail) => t.split(",").some((r) => { if (r === tail) return true; const [a, b] = r.split("-"); return b && tail[0] !== "0" && +a <= +tail && +tail <= +b; });
const NONAME = "이름이 적히지 않은 등록"; // 등록 기록에 제품 이름 칸이 비어 있는 것
async function nameOf(h, tail) {
  const x = await index(), at = x.at.get(h), i = within(x.n, ([s, t]) => +s > at || (+s === at && (t.length > tail.length || (t.length === tail.length && t > tail))));
  const row = (await piece(`n/${i}.json`))[h]?.[tail];
  if (!row) throw new Lost("받은 등록 기록이 서로 맞지 않습니다.", RECORD, true); // 범위 안에 있다고 한 번호라 이름도 있어야 한다
  const cut = row.indexOf(":");
  return { name: row.slice(cut + 1) || NONAME, kind: x.kinds[+row.slice(0, cut)] };
}

/* ── 읽는 도구. 한가할 때 미리 받아 두고(데이터 절약이 켜져 있으면 누른 뒤에), 한 번 받으면 이 브라우저에 남는다(sw.js) */
const SIMD = (() => { try { return WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])); } catch { return false; } })();
const CORE = SIMD ? "tesseract-core-simd-lstm.wasm.js" : "tesseract-core-lstm.wasm.js", WHOLE = SET.engine[SIMD ? "simd" : "core"] + SET.engine.eng;
let engine = null, ready = false, words = "", taking = null, had = 0;
const progress = () => { const p = Math.min(1, had / WHOLE); $("i", ui.load).style.width = `${p * 100}%`; if (!ready && engine && ui.scope.dataset.state !== "idle") now(`번호 읽는 도구를 받고 있습니다. ${Math.round(p * 100)}%`); };
/** 한 파일을 받으며 얼마나 받았는지 센다. 20초 동안 한 조각도 오지 않으면 그만둔다. */
async function take(name) {
  const stop = new AbortController(); let t, r;
  const wait = () => { clearTimeout(t); t = setTimeout(() => stop.abort(), QUIET); }, step = (k) => { had += k; progress(); wait(); };
  wait();
  try {
    try { r = await fetch(TOOL + name, { signal: stop.signal }); } catch { throw new Lost(stop.signal.aborted ? "20초 동안 답이 없음" : "인터넷에 닿지 않음", READER); }
    if (!r.ok) throw new Lost(`응답 ${r.status}`, READER);
    const rd = r.body?.getReader?.();
    try { if (!rd) step((await r.arrayBuffer()).byteLength); else for (;;) { const { done, value } = await rd.read(); if (done) break; step(value.length); } } catch { throw new Lost("받다가 끊김", READER); }
  } finally { clearTimeout(t); }
}
/** 도구 파일을 받아 둔다. 미리 받는 것과 누른 뒤에 받는 것이 같은 한 번을 나눠 쓴다. */
function fetchTool() {
  if (!taking) { had = 0; taking = Promise.all([take("eng.traineddata.gz"), take(CORE)]); taking.catch(() => { taking = null; }); }
  return taking;
}
function warm() {
  if (engine) return engine;
  ui.load.hidden = false;
  const mine = engine = (async () => {
    if (!window.WebAssembly || !window.Worker) throw new Lost("이 브라우저에서는 돌지 않음", READER);
    const script = window.Tesseract ? null : new Promise((ok, no) => { const s = document.createElement("script"); s.src = TOOL + "tesseract.min.js"; s.onload = ok; s.onerror = () => { s.remove(); no(new Lost("인터넷에 닿지 않음", READER)); }; document.head.append(s); });
    await Promise.all([fetchTool(), script]);
    if (ui.scope.dataset.state !== "idle") now("번호 읽는 도구를 켜고 있습니다.");
    let fail;
    const broke = new Promise((_, no) => { fail = () => no(new Lost("켜지지 않음", READER)); });
    const made = Tesseract.createWorker("eng", 1, { langPath: TOOL.slice(0, -1), workerPath: TOOL + "worker.min.js", corePath: TOOL + CORE, workerBlobURL: false, cacheMethod: "none", errorHandler: fail });
    made.then((w) => { if (engine !== mine) w.terminate(); }, () => { /* 아래에서 알린다 */ }); // 늦게 켜진 것은 쓰지 않는다
    const w = await Promise.race([made, broke, pause(45000).then(fail).then(() => broke)]);
    await w.setParameters({ tessedit_char_whitelist: "0123456789-/() F", tessedit_pageseg_mode: "6" });
    ready = true;
    return w;
  })();
  engine.catch(() => { if (engine === mine) engine = null; }).finally(() => { ui.load.hidden = true; });
  progress();
  return engine;
}
/** 한 장을 읽는다. 도구가 죽거나 20초 넘게 답하지 않으면 끝내고, 다음에는 새로 켠다. */
async function recognize(cv) {
  const w = await warm(); let t;
  try { return (await Promise.race([w.recognize(cv), new Promise((_, no) => { t = setTimeout(() => no(new Lost("답하지 않음", READER)), QUIET); })])).data; }
  catch (e) { engine = null; ready = false; Promise.resolve(w.terminate()).catch(() => { /* 이미 멈춤 */ }); throw e instanceof Lost ? e : new Lost("읽다가 멈춤", READER); }
  finally { clearTimeout(t); }
}

/* ── 한 장 읽기 */
/** 글자가 또렷해지게: 회색으로 바꾸고 둘레의 밝기로 나눈다. 그늘과 누런 포장에서도 글자만 남는다. hard면 검정과 흰색으로만. */
function clean(cv, hard) {
  const g = cv.getContext("2d", { willReadFrequently: true }), W = cv.width, H = cv.height, im = g.getImageData(0, 0, W, H), d = im.data, y = new Float32Array(W * H), S = new Float64Array((W + 1) * (H + 1)), r = Math.round(H * (hard ? .2 : .35));
  for (let i = 0; i < y.length; i++) y[i] = .3 * d[4 * i] + .59 * d[4 * i + 1] + .11 * d[4 * i + 2];
  for (let j = 0; j < H; j++) for (let i = 0, s = 0; i < W; i++) { s += y[j * W + i]; S[(j + 1) * (W + 1) + i + 1] = S[j * (W + 1) + i + 1] + s; }
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    const a = Math.max(0, i - r), b = Math.min(W, i + r + 1), e = Math.max(0, j - r), f = Math.min(H, j + r + 1);
    const q = y[j * W + i] / ((S[f * (W + 1) + b] - S[e * (W + 1) + b] - S[f * (W + 1) + a] + S[e * (W + 1) + a]) / ((b - a) * (f - e)) || 1), k = 4 * (j * W + i);
    d[k] = d[k + 1] = d[k + 2] = hard ? (q < .86 ? 0 : 255) : (q - .55) / .4 * 255;
  }
  g.putImageData(im, 0, 0);
}
/** 원본의 네모 box를 너비 wide로 옮겨 그린다. turn도만큼 기운 글줄이 반듯해지게 box의 가운데를 축으로 돌린다. */
function grab(src, box, wide, turn, fat = 1) { // fat: 반듯이 돌린 뒤 가로로 이만큼 늘인다(세로를 줄여 그린다). 폭이 좁은 글꼴의 붙은 숫자가 떨어진다
  const cv = document.createElement("canvas"), g = cv.getContext("2d", { willReadFrequently: true }), s = wide / box.w, pad = box.w * .1, W = src.videoWidth || src.naturalWidth || src.width, H = src.videoHeight || src.naturalHeight || src.height;
  cv.width = wide; cv.height = Math.max(24, Math.round(box.h * s / fat));
  g.imageSmoothingQuality = "high"; g.fillStyle = "#fff"; g.fillRect(0, 0, cv.width, cv.height);
  g.translate(cv.width / 2, cv.height / 2); g.scale(1, 1 / fat); g.rotate(-turn * Math.PI / 180); g.scale(s, s); g.translate(-box.x - box.w / 2, -box.y - box.h / 2);
  const x = Math.max(0, box.x - pad), y = Math.max(0, box.y - pad), w = Math.min(W, box.x + box.w + pad) - x, h = Math.min(H, box.y + box.h + pad) - y;
  if (w > 0 && h > 0) g.drawImage(src, x, y, w, h, x, y, w, h);
  g.setTransform(1, 0, 0, 1, 0, 0);
  return cv;
}
/** 글줄이 몇 도 기울었는지. 여러 각도로 눕혀 보며, 줄과 줄 사이가 가장 뚜렷하게 갈리는 각도를 고른다. */
const LEAN = 10;
function lean(src, box) {
  const cv = grab(src, box, 480, 0), W = cv.width, H = cv.height; clean(cv, true);
  const d = cv.getContext("2d").getImageData(0, 0, W, H).data, xs = [], ys = [];
  for (let i = 0; i < W * H; i++) if (d[4 * i] < 128) { xs.push(i % W - W / 2); ys.push((i / W) | 0); }
  const pad = Math.ceil(W / 2 * Math.tan(LEAN * Math.PI / 180)) + 2; let best = 0, top = -1;
  for (let a = -LEAN; a <= LEAN; a += .5) {
    const k = Math.tan(a * Math.PI / 180), rows = new Float32Array(H + 2 * pad); let sum = 0;
    for (let i = 0; i < xs.length; i++) rows[Math.round(ys[i] - xs[i] * k) + pad]++;
    for (let i = 1; i < rows.length; i++) sum += (rows[i] - rows[i - 1]) ** 2;
    if (sum > top) { top = sum; best = a; }
  }
  return best;
}
const WAYS = [[800, false, 1], [1100, false, 1.7], [600, true, 1], [1100, false, 1], [800, false, 1.7]]; // 너비, 손질, 가로로 늘인 배율. 사진 7장으로 재어 골랐고, 늘인 것은 실제 휴대폰 녹화에서 좁은 글꼴(음료 병)을 못 읽어 더했다. 읽을 때마다 바꿔 가며 읽는다
const SWAY = [0, .8, -.8, .4, -.4]; // 읽을 때마다 조금씩 달리 돌린다. 같은 잘못을 되풀이하지 않게
const swayOf = (i) => SWAY[(i + Math.floor(i / WAYS.length)) % SWAY.length]; // 손질이 한 바퀴 돌 때마다 각도를 한 칸 민다. 손질과 각도의 수가 같아도 같은 짝이 되풀이되지 않는다(25번까지 모두 다름)
/** 읽은 글줄과, 그 글줄이 있던 그림(raw)을 돌려준다. */
async function look(src, box, [wide, hard, fat = 1], sway = 0) {
  const turn = lean(src, box) + sway, cv = grab(src, box, wide, turn, fat), raw = document.createElement("canvas");
  raw.width = cv.width; raw.height = cv.height; raw.getContext("2d").drawImage(cv, 0, 0);
  clean(cv, hard);
  const data = await recognize(cv);
  words = data.text;
  return { raw, turn, box, fat, way: `${wide}${hard}${fat}`, lines: data.lines.map((l) => l.words.map((w) => ({ text: w.text, ...w.bbox, each: w.symbols?.map((s) => s.text).join("") === w.text ? w.symbols.map((s) => ({ ...s.bbox, sure: s.confidence })) : null }))) };
}
/** 뒷번호나 그 바로 오른쪽이 빛에 하얗게 날아갔는지. 손질하기 전 그림(raw)에서 숫자 한 칸씩 바탕의 밝기를 재어, 번호 줄의 보통 바탕보다 흰색에 훨씬 가까우면 날아간 것으로 본다.
    문턱 .6은 반사 시험과 기울기 시험(read_score.py)의 읽기 하나하나를 견줘 골랐다. 바탕이 이미 거의 흰 포장에서는 가려내지 못한다. */
function washed(raw, digits, size) {
  const mid = (a) => [...a].sort((x, y) => x - y)[a.length >> 1], at = digits.map((d) => (d.x0 + d.x1) / 2), step = mid(at.slice(1).map((x, i) => x - at[i])), low = digits.slice(-4), g = raw.getContext("2d", { willReadFrequently: true });
  const paper = (x, y0, y1) => {
    const a = Math.max(0, Math.round(x)), b = Math.max(0, Math.round(y0)), w = Math.min(raw.width, Math.round(x + step)) - a, h = Math.min(raw.height, Math.round(y1)) - b;
    if (w < 2 || h < 2) return null;
    const d = g.getImageData(a, b, w, h).data, v = []; for (let i = 0; i < d.length; i += 4) v.push(.3 * d[i] + .59 * d[i + 1] + .11 * d[i + 2]);
    return v.sort((m, n) => m - n)[v.length * .8 | 0]; // 글자가 아니라 바탕의 밝기
  };
  const usual = mid(digits.map((d, i) => paper(at[i] - step / 2, d.y0, d.y1)).filter((x) => x !== null)), y0 = Math.min(...low.map((d) => d.y0)), y1 = Math.max(...low.map((d) => d.y1)), end = digits.at(-1).x1 + step * .12;
  let most = paper(end, y0, y1); for (let x = digits.at(-size - 1).x1; x < end; x += step / 2) most = Math.max(most, paper(x, y0, y1)); // 앞 11자리가 끝난 데서 마지막 숫자 다음 칸까지 반 칸씩
  return most > usual + Math.max(4, (255 - usual) * .6);
}
/** 이 뒷번호로 시작하는 더 긴 뒷번호가 그 업소에 있는지. 있으면 끝이 가려진 번호일 수 있다. */
function longer(t, tail) {
  return t.split(",").some((r) => {
    if (r[0] === "0" || tail[0] === "0") return r.length > tail.length && r.startsWith(tail);
    const [a, b = a] = r.split("-").map(Number);
    for (let k = 10; k < 1e5; k *= 10) if (tail * k <= b && tail * k + k > a) return true;
    return false;
  });
}
/** 읽은 글줄에서 등록된 번호만 고른다. 앞 11자리가 등록 업소인 것만 남기고, 뒷번호는 숫자가 끝나는 자리까지 통째로 그 업소에 등록돼 있을 때만 받는다. 뒤를 줄여 보며 맞추지 않는다.
    돌려주는 것: 업소 → {tail(없으면 빈 글), open(더 긴 뒷번호가 있을 수 있음), at(번호가 있던 네모)} */
async function registered(read) {
  const { at } = await index(), out = new Map(); out.runs = 0; // 품목보고번호처럼 긴 숫자 줄의 수. 틀 밖으로 잘려 업소를 모르는 것도 센다
  for (const line of read.lines) {
    let text = ""; const own = [];
    for (const w of line) { text += w.text + " "; for (let i = 0; i <= w.text.length; i++) own.push(w.each?.[i] || w); }
    for (const [x] of text.matchAll(/\d(?:[ \-]{0,3}\d){8,}/g)) if (!/^(?:8 ?8 ?0|0\d{1,2}-)/.test(x)) out.runs += x.replace(/\D/g, "").length > 24 ? 2 : 1; // 바코드와 전화번호는 뺀다
    for (const run of text.matchAll(/\d(?:[ \-]{0,3}\d){10,}/g)) {
      let s = ""; const who = [], ends = new Set(); // ends: 뒤에 띄어쓰기나 줄표가 있던 자리
      [...run[0]].forEach((c, i) => { if (/\d/.test(c)) { s += c; who.push(own[run.index + i]); } else ends.add(s.length); });
      if (who.at(-1).x1 < read.raw.width * .985) ends.add(s.length); // 오른쪽 끝에 닿은 숫자는 뒤가 잘렸을 수 있다
      for (let i = 0; i + 11 <= s.length; i++) {
        const h = s.slice(i, i + 11);
        if (!at.has(h)) continue;
        const { t } = await homeOf(h), fits = [...ends].filter((e) => e > i + 11 && e <= i + 16 && inside(t, s.slice(i + 11, e))), said = fits.length === 1 ? s.slice(i + 11, fits[0]) : "";
        const last = Math.min(s.length, said ? fits[0] : i + 16) - 1, own2 = who.slice(i, last + 1), old = out.get(h), tail = said && !washed(read.raw, own2, said.length) ? said : ""; // 빛에 날아간 자리가 있으면 업소까지만
        if (old && old.tail !== tail) { old.tail ||= tail; if (tail && old.tail !== tail) old.tail = ""; } // 한 장에서 두 가지로 읽히면 제품은 모르는 것으로 둔다
        else if (!old) out.set(h, { tail, open: !!tail && longer(t, tail), at: { x0: Math.min(...own2.map((w) => w.x0)), y0: Math.min(...own2.map((w) => w.y0)), x1: Math.max(...own2.map((w) => w.x1)), y1: Math.max(...own2.map((w) => w.y1)) } });
        i = last;
      }
    }
  }
  return out;
}
/** 읽은 번호 줄만 사진에서 오려 낸다. 결과에서 포장과 견주게 보인다. 저장하지 않는다. */
function snip({ raw, fat = 1 }, at) {
  const pad = (at.y1 - at.y0) * .35, x = Math.max(0, at.x0 - pad), y = Math.max(0, at.y0 - pad), w = Math.min(raw.width, at.x1 + pad) - x, h = Math.min(raw.height, at.y1 + pad) - y, cv = document.createElement("canvas");
  cv.width = Math.round(w); cv.height = Math.round(h * fat); // 늘여 읽은 것(세로가 눌린 그림)은 포장에 적힌 모양으로 되돌려 보인다
  cv.getContext("2d").drawImage(raw, x, y, w, h, 0, 0, cv.width, cv.height);
  return cv;
}
/** 여러 번 읽은 것을 모아 정한다.
    - 제품: 업소와 뒷번호가 똑같이 두 번 이상 읽혀야 한다. 같은 업소에서 다른 뒷번호도 읽혔으면 세 번 이상, 그리고 다른 것의 두 배 이상.
     - 그 뒷번호로 시작하는 더 긴 뒷번호가 같은 업소에 있으면 끝이 가려졌을 수 있으므로, 두 가지 이상의 손질에서 세 번 이상.
    - 업소까지만: 앞 11자리는 거듭 맞는데 뒷번호가 정해지지 않을 때. 뒷번호는 사람이 고른다.
    - 한 번만 스친 업소는 쓰지 않는다. 숫자 한둘만 다르고 한 장에 함께 나온 적이 없는 두 업소는 하나를 잘못 읽은 것으로 보고, 많이 나온 쪽만 남기거나 정하지 않는다. */
function Tally() {
  const homes = new Map(), pairs = new Set(); let reads = 0, first = 0, double = 0; // double: 번호처럼 생긴 줄이 둘 이상 보인 장
  const twin = (a, b) => [...a].filter((c, i) => c !== b[i]).length <= 2 && !pairs.has([a, b].sort().join());
  const best = (m) => [...m.tails].sort((a, b) => b[1].n - a[1].n);
  const sure = (m) => { const [a, b] = best(m); return a && a[1].n >= (a[1].open ? 3 : 2) && (!a[1].open || a[1].ways.size > 1) && (!b || (a[1].n >= 3 && a[1].n >= b[1].n * 2)) ? a[0] : ""; };
  return {
    get hits() { return homes.size; },
    get since() { return first ? reads - first + 1 : 0; }, // 처음 읽힌 때부터 몇 장째인가
    add(found, read) {
      reads++; if (found.size) first ||= reads; if (found.runs > 1) double++;
      for (const [h, { tail, open, at }] of found) {
        const m = homes.get(h) || homes.set(h, { n: 0, tails: new Map() }).get(h); m.n++;
        const shot = () => snip(read, at);
        if (tail) { const x = m.tails.get(tail) || m.tails.set(tail, { n: 0, open, ways: new Set(), shot: shot() }).get(tail); x.n++; x.ways.add(read.way); } else m.shot ||= shot();
      }
      const all = [...found.keys()]; all.forEach((a) => all.forEach((b) => { if (a !== b) pairs.add([a, b].sort().join()); }));
    },
    /** 정해졌으면 {nos, part, shots}, 더 읽어야 하면 null. last면 지금까지로 정한다. */
    decide(last) {
      let list = [...homes].filter(([, m]) => m.n >= 2);
      list = list.filter(([h, m]) => !list.some(([k, o]) => k !== h && twin(h, k) && o.n >= m.n * 2));
      if (!list.length || list.some(([h]) => list.some(([k]) => k !== h && twin(h, k)))) return null;
      const lone = [...homes].some(([h, m]) => m.n === 1 && !list.some(([k]) => twin(h, k)));
      if (!last && (list.some(([, m]) => !sure(m)) || (lone && reads - first < 4))) return null; // 번호가 둘인 포장의 나머지 하나를 조금 더 기다린다
      const rows = list.filter(([, m]) => sure(m) || m.n >= 3).slice(0, 3);
      if (!rows.length) return null;
      const out = { nos: [], part: {}, shots: [], more: rows.length === 1 && (lone || double > 0) }; // more: 번호가 하나 더 적혀 있을 수 있음
      for (const [h, m] of rows) { const t = sure(m); out.nos.push(h + t); out.shots.push(t ? m.tails.get(t).shot : m.shot || best(m)[0]?.[1].shot); if (!t) out.part[h] = best(m).map(([x]) => x).slice(0, 4); }
      return out;
    },
  };
}
/** 멈춰 있는 그림을 정해질 때까지 거듭 읽는다. boxes(i)가 i번째에 읽을 자리와 손질을 준다. */
async function steady(src, boxes, most, alive = () => true, seen = () => { /* 없음 */ }) {
  const t = Tally();
  for (let i = 0; i < most; i++) {
    const [box, way] = boxes(i, t), read = await look(src, box, way, swayOf(i));
    if (!alive()) return null;
    t.add(await registered(read), read);
    if (t.hits) seen();
    const d = t.decide(i === most - 1);
    if (d) return d;
    if (!t.hits && i >= 5) return null;
  }
  return null;
}
const nine = (box) => (i) => [box, WAYS[i % WAYS.length]];

/* ── 틀이 가리키는 원본의 자리 */
const AIM = 6; // 틀의 가로는 세로의 6배
let mag = 1; // 카메라에 확대가 없을 때 화면에서 키워 보이는 배율. 틀이 가리키는 원본의 자리는 그만큼 좁아진다
function boxOf(w, h) { // 화면에는 가득 차게 잘려 보이므로 그만큼 되돌린다
  const v = ui.view.getBoundingClientRect(), a = ui.aim.getBoundingClientRect(), s = Math.max(v.width / w, v.height / h);
  const b = { x: (w * s - v.width) / 2 / s + (a.left - v.left) / s, y: (h * s - v.height) / 2 / s + (a.top - v.top) / s, w: a.width / s, h: a.height / s };
  if (mag === 1) return b;
  const cx = w / 2, cy = h / 2; // 화면 가운데를 축으로 키웠으므로 원본의 가운데를 축으로 줄인다
  return { x: cx + (b.x - cx) / mag, y: cy + (b.y - cy) / mag, w: b.w / mag, h: b.h / mag };
}

/* ── 화면의 상태: idle(쉼) live(카메라) photo(사진) sample(보기) */
let job = 0, stream = null, pic = null; // job이 바뀌면 앞의 읽기는 버린다
function state(s) {
  ui.scope.dataset.state = s;
  $(".tag-draw").toggleAttribute("hidden", s !== "idle");
  ui.cam.hidden = s !== "live"; ui.still.hidden = !["photo", "sample"].includes(s); ui.aim.hidden = s === "idle";
  ui["keys-idle"].hidden = s !== "idle"; ui["keys-live"].hidden = s === "idle";
  ui.small.hidden = ui.large.hidden = s !== "photo";
  ui.torch.hidden = ui.zoom.hidden = true; ui.torch.setAttribute("aria-pressed", "false"); ui.zoom.setAttribute("aria-pressed", "false"); ui.torch.textContent = "손전등 켜기"; ui.zoom.textContent = "두 배로 보기";
  mag = 1; ui.cam.style.transform = "";
  ui.aim.removeAttribute("style"); ui.view.removeAttribute("style"); ui.aim.classList.remove("hit");
  ui.view.setAttribute("aria-label", { idle: "번호를 비추는 자리", live: "카메라 화면. 번호 줄을 가운데 틀에 맞추세요", photo: "고른 사진. 화살표로 틀을 옮기고 엔터를 누르면 읽습니다", sample: "보기 제품의 뒷면 사진" }[s]);
  if (s === "photo") ui.view.tabIndex = 0; else ui.view.removeAttribute("tabindex");
  if (s !== "idle") { ui.hand.hidden = true; ui.stop.focus({ preventScroll: true }); } // 누른 단추가 사라지므로 초점을 [그만두기]로 옮긴다
}
function rest(text, loud) {
  const was = ui["keys-live"].contains(document.activeElement);
  job++; stream?.getTracks().forEach((t) => t.stop()); stream = null; ui.cam.srcObject = null; pic = null;
  state("idle"); help(""); now(text || "뒷면 표에서 ‘품목보고번호’ 줄을 찾으세요.", loud);
  if (was) ui.shoot.focus({ preventScroll: true });
}
const toType = () => button("번호 넣기", "ghost", () => typing()), toPhoto = () => button("사진으로", "ghost", () => ui.file.click());
/** 조각이나 도구를 못 받음. 무엇을 왜 못 받았는지와 다시 할 단추를 놓는다. */
function stuck(e, again) {
  if (!(e instanceof Lost)) { help("읽다가 멈췄습니다. 다시 하거나 번호를 직접 넣으세요.", button("다시 하기", "go", again), toType()); return; }
  if (e.old) { help(`${e.message} 쪽을 새로 고치면 이어서 찾을 수 있습니다.`, button("새로 고치기", "go", () => location.reload())); return; }
  help(`${e.what === READER ? "번호 읽는 도구를 쓰지" : "등록 기록을 받지"} 못했습니다(${e.message}). 연결을 확인하고 다시 받으세요.`, button("다시 받기", "go", again), ...(e.what === READER ? [toType()] : []));
}

/* ── 비추기 */
async function shoot() {
  closeRecord(); rest(); const me = job;
  now("카메라를 켜고 있습니다. 허용을 묻는 창이 뜨면 허용을 누르세요.", true);
  warm().catch(() => { /* 아래에서 다시 만나 알린다 */ }); index().catch(() => { /* 위와 같음 */ });
  const no = (why) => { rest("카메라를 켜지 못했습니다."); help(why); }; // 다른 길(사진, 번호)은 바로 아래 단추에 있다
  if (!navigator.mediaDevices?.getUserMedia) { no("이 브라우저는 쪽 안에서 카메라를 켜지 못합니다. 아래에서 사진을 고르거나 번호를 직접 넣으세요. 다른 앱 안에서 열었다면 사파리나 크롬에서 여세요."); return; }
  let s;
  try { s = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 3840 }, height: { ideal: 2160 } } }); } // 작은 글씨도 점이 모자라지 않게 가장 촘촘한 화면을 청한다. 안 되는 기기는 되는 만큼 준다
  catch (e) {
    if (me !== job) return;
    no({ NotAllowedError: "카메라가 허용되지 않았습니다. 주소창 옆의 사이트 설정에서 카메라를 허용한 뒤 다시 누르세요. 아래의 사진이나 번호로도 찾을 수 있습니다.", NotFoundError: "이 기기에서 카메라를 찾지 못했습니다. 아래에서 사진이나 번호로 찾으세요.", NotReadableError: "다른 앱이 카메라를 쓰고 있습니다. 그 앱을 닫고 다시 누르세요." }[e.name] || "카메라를 켜지 못했습니다. 아래에서 사진이나 번호로 찾으세요.");
    return;
  }
  if (me !== job) { s.getTracks().forEach((t) => t.stop()); return; }
  stream = s; state("live"); ui.cam.srcObject = s; ui.heard.textContent = "카메라가 켜졌습니다. 번호 줄을 화면 가운데에 맞추세요.";
  if (had < WHOLE) progress(); // 허용을 묻는 말이 남지 않게, 도구를 얼마나 받았는지로 바꾼다
  await ui.cam.play().catch(() => { /* 멈춰 있어도 첫 장면은 읽는다 */ });
  const track = s.getVideoTracks()[0], can = track.getCapabilities?.() || {};
  ui.torch.hidden = !can.torch; ui.zoom.hidden = false; ui.zoom.dataset.lens = can.zoom?.max >= 2 ? "1" : ""; // 렌즈로 못 키우는 기기는 화면에서 키운다
  if (can.focusMode?.includes("continuous")) track.applyConstraints({ advanced: [{ focusMode: "continuous" }] }).catch(() => { /* 그대로 쓴다 */ });
  track.addEventListener("ended", () => { if (me === job) { rest("카메라가 꺼졌습니다."); help("카메라가 꺼졌습니다. 다시 누르면 켜집니다."); } });
  watch(me);
}
const PATIENT = 8; // 처음 읽힌 뒤 이만큼 더 읽어도 정해지지 않으면 업소까지만 알린다
async function watch(me) {
  const bars = "BarcodeDetector" in window ? await eye() : null, bar = { last: "", missed: new Set() };
  let votes = Tally(), from = 0, n = 0, told = false;
  while (me === job) {
    try {
      if (!ui.cam.videoWidth) { await pause(100); continue; }
      if (!ready) { const waiting = warm(); await Promise.race([waiting, pause(300)]); if (!ready) { if (bars && await barcode(bars, bar, me)) return; continue; } } // 도구를 받는 동안에는 바코드만 본다
      if (me !== job) return;
      from ||= Date.now();
      if (!votes.hits) now("번호를 읽는 중입니다. 틀을 줄에 맞추고 잠깐 멈추세요.");
      const start = Date.now(), read = await look(ui.cam, boxOf(ui.cam.videoWidth, ui.cam.videoHeight), WAYS[n % WAYS.length], swayOf(n)); n++;
      if (me !== job) return;
      votes.add(await registered(read), read);
      if (me !== job) return;
      if (votes.hits) {
        ui.aim.classList.add("hit"); now("번호가 보입니다. 같은지 거듭 확인합니다.");
        const end = votes.since >= PATIENT, d = votes.decide(end);
        if (d) { found(d); return; }
        if (end) { votes = Tally(); ui.aim.classList.remove("hit"); now("읽을 때마다 숫자가 다릅니다. 번호 줄이 반듯하게, 끝까지 들어오게 맞추세요."); await pause(700); }
        continue;
      }
      if (bars && await barcode(bars, bar, me)) return; // 이번 장면에서 번호가 읽히지 않았을 때만 바코드를 본다
      if (!told && Date.now() - from > 10000) { told = true; help(`아직 읽히지 않습니다. ${ui.zoom.getAttribute("aria-pressed") === "true" ? "더 가까이 대 글씨를 틀에 채우고" : "글씨가 작으면 [두 배로 보기]를 누르고"}, 빛이 번들거리면 포장을 조금 기울이세요. 번호를 직접 넣어도 됩니다.`, toType()); }
      await pause(Math.max(30, 300 - (Date.now() - start)));
    } catch (e) {
      if (me !== job) return;
      now("잠깐 멈췄습니다."); stuck(e, () => { help(""); watch(me); });
      return;
    }
  }
}
async function eye() { try { const f = await BarcodeDetector.getSupportedFormats(), use = ["ean_13", "ean_8"].filter((x) => f.includes(x)); return use.length ? new BarcodeDetector({ formats: use }) : null; } catch { return null; } }
/** 바코드는 덤이다. 틀 가운데에 크게 놓고 비춘 것만, 두 번 이어 같게 잡혔을 때 쓴다. 끝난 등록이거나 살아 있는 등록이 여러 업소에 걸쳐 있으면 업소를 말하지 않고 번호 줄을 비추라고 한다. 여기서 나는 잘못은 번호 읽기를 막지 않는다. */
async function barcode(bars, bar, me) {
  let code;
  try {
    const a = boxOf(ui.cam.videoWidth, ui.cam.videoHeight), cx = a.x + a.w / 2, cy = a.y + a.h / 2;
    code = (await bars.detect(ui.cam)).find(({ rawValue: x, boundingBox: b }) => /^\d{8,14}$/.test(x) && !bar.missed.has(x) && b && b.width >= a.w * .4 && Math.abs(b.x + b.width / 2 - cx) < a.w * .25 && Math.abs(b.y + b.height / 2 - cy) < Math.max(a.h, b.height / 2))?.rawValue || "";
  } catch { return false; }
  const again = code && code === bar.last; bar.last = code;
  if (!again || me !== job) return false;
  bar.missed.add(code);
  try {
    const row = (await piece(`b/${code.slice(-3)}.json`))[code];
    if (me !== job) return true;
    if (row?.[2] && !row[3] && !row[4]) {
      const h = row[2], tail = row[0].startsWith(h) ? row[0].slice(11) : "", home = await homeOf(h);
      if (home) { found({ nos: [tail && inside(home.t, tail) ? h + tail : h], part: {}, shots: [] }, { code, name: row[1] }); return true; }
    }
    help(row?.[3] ? "이 바코드의 등록은 끝난 것입니다. 뒷면 번호 줄을 비추세요." : row?.[4] ? "이 바코드는 업소 여러 곳에 등록돼 있습니다. 뒷면 번호 줄을 비추세요." : "이 바코드에 이어진 등록 업소가 없습니다. 뒷면 번호 줄을 비추세요.");
  } catch { /* 번호 줄로 찾는다 */ }
  return false;
}
ui.torch.addEventListener("click", async () => {
  const on = ui.torch.getAttribute("aria-pressed") !== "true";
  try { await stream.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: on }] }); ui.torch.setAttribute("aria-pressed", on); ui.torch.textContent = on ? "손전등 끄기" : "손전등 켜기"; } catch { ui.torch.hidden = true; }
});
ui.zoom.addEventListener("click", async () => {
  const on = ui.zoom.getAttribute("aria-pressed") !== "true";
  const soft = () => { mag = on ? 2 : 1; ui.cam.style.transform = on ? "scale(2)" : ""; };
  if (ui.zoom.dataset.lens) { try { await stream.getVideoTracks()[0].applyConstraints({ advanced: [{ zoom: on ? 2 : 1 }] }); } catch { ui.zoom.dataset.lens = ""; soft(); } } else soft();
  ui.zoom.setAttribute("aria-pressed", on); ui.zoom.textContent = on ? "원래대로 보기" : "두 배로 보기";
});
document.addEventListener("visibilitychange", () => { if (document.hidden && stream) rest("화면을 떠나 카메라를 껐습니다. 다시 누르면 켜집니다."); });

/* ── 사진으로: 띠로 나눠 가운데부터 훑고, 손가락으로 번호 줄을 짚으면 그 자리를 바로 읽는다 */
async function open(file) {
  closeRecord(); rest(); const me = job;
  now("사진을 열고 있습니다.", true);
  const im = new Image();
  try { im.src = URL.createObjectURL(file); await im.decode(); if (!im.naturalWidth) throw 0; }
  catch { if (me === job) { rest("사진을 열지 못했습니다."); help("이 파일은 사진으로 열리지 않습니다. 다른 사진을 고르거나 번호를 직접 넣으세요."); } return; }
  finally { URL.revokeObjectURL(im.src); }
  if (me !== job) return;
  const s = Math.min(1, Math.sqrt(12e6 / (im.naturalWidth * im.naturalHeight))), cv = ui.still; // 아이폰의 그림판은 이보다 크면 비어 버린다
  cv.width = Math.round(im.naturalWidth * s); cv.height = Math.round(im.naturalHeight * s);
  cv.getContext("2d").drawImage(im, 0, 0, cv.width, cv.height);
  pic = cv; state("photo");
  Object.assign(ui.view.style, { aspectRatio: `${cv.width}/${cv.height}`, width: `min(100%, calc(62svh * ${(cv.width / cv.height).toFixed(4)}))` }); // 세로로 긴 사진도 잘리지 않고 통째로 보인다
  cv.setAttribute("aria-label", "고른 사진");
  sweep(me);
}
/** 돌리고 늘여 읽은 그림 안의 네모를 원본의 자리로 되돌려, 번호 줄이 틀을 80% 채우는 자리를 만든다. */
function around(read, at) {
  const { raw, turn, box, fat = 1 } = read, s = box.w / raw.width, a = turn * Math.PI / 180, x = ((at.x0 + at.x1) / 2 - raw.width / 2) * s, y = ((at.y0 + at.y1) / 2 - raw.height / 2) * s * fat, w = (at.x1 - at.x0) * s / .8;
  return { x: box.x + box.w / 2 + x * Math.cos(a) - y * Math.sin(a) - w / 2, y: box.y + box.h / 2 + x * Math.sin(a) + y * Math.cos(a) - w / AIM / 2, w, h: w / AIM };
}
const BANDS = [[1600, false], [1200, false], [1400, false]];
async function sweep(me) {
  const W = pic.width, H = pic.height, h = W / 8, tops = [];
  for (let y = 0; y < H; y += h * .6) tops.push(y);
  tops.sort((a, b) => Math.abs(a + h / 2 - H * .55) - Math.abs(b + h / 2 - H * .55));
  try {
    await index(); await warm();
    for (const [i, y] of tops.entries()) {
      if (me !== job) return;
      now(`사진을 훑는 중입니다. ${tops.length}줄 가운데 ${i + 1}줄째. 번호 줄을 손가락으로 짚으면 더 빠릅니다.`);
      place(W / 2, y + h / 2, W);
      const band = { x: 0, y, w: W, h: Math.min(h, H - y) }, read = await look(pic, band, BANDS[0]), hit = [...await registered(read)];
      if (me !== job) return;
      if (!hit.length) continue;
      ui.aim.classList.add("hit"); now("번호가 보입니다. 같은지 거듭 확인합니다.");
      const near = around(read, { x0: Math.min(...hit.map(([, v]) => v.at.x0)), y0: Math.min(...hit.map(([, v]) => v.at.y0)), x1: Math.max(...hit.map(([, v]) => v.at.x1)), y1: Math.max(...hit.map(([, v]) => v.at.y1)) });
      const mid = { x: 0, y: near.y + near.h / 2 - h * .6, w: W, h: h * 1.2 }; // 찾은 번호를 가운데 둔 띠. 바로 위아래 줄에 있는 둘째 번호까지 들어온다
      const d = await steady(pic, (k) => (k % 2 ? [near, WAYS[(k >> 1) % WAYS.length]] : [mid, BANDS[(k >> 1) % BANDS.length]]), 9, () => me === job); // 띠와 번호 둘레를 번갈아 읽는다
      if (me !== job) return;
      if (d) { found(d); return; }
      ui.aim.classList.remove("hit");
    }
    if (me === job) { place(W / 2, H / 2, W * .7); now("사진에서 번호를 찾지 못했습니다."); help("‘품목보고번호’ 줄을 손가락으로 짚으세요. 틀이 그 자리로 갑니다. 글씨가 흐리면 더 가까이서 다시 찍으세요.", toPhoto(), toType()); }
  } catch (e) { if (me === job) { now("잠깐 멈췄습니다."); stuck(e, () => { help(""); sweep(me); }); } }
}
let spot = null;
/** 틀을 사진의 그 자리에 놓는다. 사진의 화소로 받는다. */
function place(cx, cy, w) {
  const s = ui.view.clientWidth / pic.width;
  w = Math.max(pic.width * .2, Math.min(pic.width, w));
  spot = { x: Math.max(0, Math.min(pic.width, cx)), y: Math.max(0, Math.min(pic.height, cy)), w };
  Object.assign(ui.aim.style, { left: `${(spot.x - w / 2) * s}px`, top: `${(spot.y - w / AIM / 2) * s}px`, width: `${w * s}px`, transform: "none" });
}
async function readSpot() {
  const me = ++job;
  ui.aim.classList.remove("hit"); help(""); now("짚은 자리를 읽고 있습니다.");
  try {
    await index(); await warm();
    let half = null; // 업소까지만 읽힌 것. 번호 끝이 틀 밖일 수 있어 틀을 넓혀도 보고, 그래도 같으면 이것을 쓴다
    for (const grow of [1, 1.4, .7]) {
      const w = spot.w * grow, d = await steady(pic, nine({ x: spot.x - w / 2, y: spot.y - w / AIM / 2, w, h: w / AIM }), 9, () => me === job, () => ui.aim.classList.add("hit"));
      if (me !== job) return;
      if (d && !Object.keys(d.part).length) { found(d); return; }
      half ||= d;
    }
    if (half) { found(half); return; }
    ui.aim.classList.remove("hit");
    now("그 자리에서 번호를 읽지 못했습니다."); help("틀이 번호 줄을 덮도록 [틀 작게]나 [틀 크게]로 맞추고 다시 짚으세요. 번호를 직접 넣어도 됩니다.", toType());
  } catch (e) { if (me === job) { now("잠깐 멈췄습니다."); stuck(e, () => readSpot()); } }
}
let held = null;
const touched = (e) => { const v = ui.view.getBoundingClientRect(), s = pic.width / v.width; place((e.clientX - v.left) * s, (e.clientY - v.top) * s, held.w); };
ui.view.addEventListener("pointerdown", (e) => { if (ui.scope.dataset.state !== "photo") return; job++; held = { w: spot && spot.w < pic.width * .95 ? spot.w : pic.width * .6 }; ui.view.setPointerCapture?.(e.pointerId); touched(e); now("번호 줄에 틀을 맞추고 손을 떼세요."); });
ui.view.addEventListener("pointermove", (e) => { if (held) touched(e); });
ui.view.addEventListener("pointerup", () => { if (held) { held = null; readSpot(); } });
ui.view.addEventListener("pointercancel", () => { held = null; });
ui.view.addEventListener("keydown", (e) => {
  if (ui.scope.dataset.state !== "photo" || !spot) return;
  const d = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[e.key];
  if (d) { e.preventDefault(); job++; place(spot.x + d[0] * pic.width * .03, spot.y + d[1] * pic.width * .03, Math.min(spot.w, pic.width * .7)); now("번호 줄에 맞추고 엔터를 누르세요."); }
  if (e.key === "Enter") { e.preventDefault(); readSpot(); }
});
[[ui.small, .8], [ui.large, 1.25]].forEach(([b, k]) => b.addEventListener("click", () => { if (!spot) return; place(spot.x, spot.y, Math.min(spot.w, pic.width * .95) * k); readSpot(); }));

/* ── 보기 제품: 직접 찍은 뒷면 사진. 미리 읽어 둔 번호로 바로 보이고, 원하면 같은 도구로 정말 읽는다 */
async function photoOf(key) { const im = new Image(); im.src = SET.samples[key].src; await im.decode(); return im; }
async function sample(key) {
  const { nos, at: [cx, cy, w] } = SET.samples[key], h = w / 13;
  closeRecord(); rest();
  const shot = await photoOf(key).then((im) => snip({ raw: im }, { x0: cx - w / 2, x1: cx + w / 2, y0: cy - h, y1: cy + h }), () => null); // 사진을 못 받아도 결과는 보인다
  go({ nos, part: {}, shots: [shot] }, null, key);
}
async function really(key) {
  closeRecord(); rest(); const me = job, { at: [cx, cy, w] } = SET.samples[key]; let im;
  now("보기 사진을 받고 있습니다.", true);
  try { im = await photoOf(key); } catch { if (me === job) { rest("보기 사진을 받지 못했습니다."); help("보기 사진을 받지 못했습니다. 연결을 확인하고 다시 누르세요.", button("다시 받기", "go", () => really(key)), toType()); } return; }
  if (me !== job) return;
  state("sample"); ui.scope.scrollIntoView({ block: "nearest" });
  const v = ui.view.getBoundingClientRect(), a = ui.aim.getBoundingClientRect(), s = a.width * .84 / w, cv = ui.still, k = 1 / s; // 번호 줄이 틀의 84%를 채우게
  cv.width = Math.round(v.width * k); cv.height = Math.round(v.height * k);
  const g = cv.getContext("2d"), ox = (a.left + a.width / 2 - v.left) * k - cx, oy = (a.top + a.height / 2 - v.top) * k - cy;
  g.fillStyle = "#F1ECE0"; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(im, ox, oy);
  cv.setAttribute("aria-label", "보기 제품의 뒷면 표"); pic = cv;
  try {
    await index(); await warm();
    if (me !== job) return;
    now("보기 사진의 번호를 읽는 중입니다.");
    const d = await steady(cv, nine(boxOf(cv.width, cv.height)), 9, () => me === job, () => ui.aim.classList.add("hit"));
    if (me !== job) return;
    if (d) found(d);
    else { now("보기 사진을 읽지 못했습니다."); help("이 화면 크기에서는 보기 사진이 읽히지 않았습니다. 번호를 넣어 보세요.", toType()); }
  } catch (e) { if (me === job) { now("잠깐 멈췄습니다."); stuck(e, () => really(key)); } }
}

/* ── 번호 넣기. F1) F2) 글자나 띄어쓰기, 빗금이 섞여도 받고, 둘을 함께 넣어도 된다(app.js의 scan) */
function typing(no = "") {
  closeRecord(); rest("앞 11자리나 번호 전체를 넣으세요."); ui.hand.hidden = false; wrong("");
  if (no) ui.no.value = no;
  ui.no.focus({ preventScroll: true }); ui.hand.scrollIntoView({ block: "nearest", behavior: "instant" });
}
const TOLD = ui["no-told"].textContent;
/** 까닭은 넣는 칸 바로 아래에 적는다. */
function wrong(text, ...more) { ui["no-told"].replaceChildren(text || TOLD, ...more.flatMap((x) => [" ", x])); ui["no-told"].classList.toggle("err", !!text); if (text) ui.no.setAttribute("aria-invalid", "true"); else ui.no.removeAttribute("aria-invalid"); if (text) ui.hand.scrollIntoView({ block: "nearest", behavior: "instant" }); }
ui.no.addEventListener("input", () => wrong(""));
ui.hand.addEventListener("submit", (e) => {
  e.preventDefault();
  const all = [...new Set(scan(ui.no.value).map((x) => x.d))], good = all.filter((d) => d.length >= 11 && d.length <= 16 && !/^88\d{11}$/.test(d)), one = all[0] || "";
  if (good.length) { wrong(""); go({ nos: good.slice(0, 3), part: {}, shots: [] }, null, "typed"); }
  else if (/^88\d{11}$/.test(one)) wrong("바코드 숫자로 보입니다. ‘품목보고번호’ 줄의 숫자를 넣으세요.");
  else if (one.length > 16) wrong("번호가 너무 깁니다. 번호가 둘이면 사이에 빗금(/)을 넣으세요.");
  else wrong(one ? `11자리가 안 됩니다. 지금 ${one.length}자리입니다. 앞에서부터 그대로 넣으세요.` : "번호가 비어 있습니다. 뒷면의 품목보고번호를 넣으세요.");
});

/* ── 찾기: 번호(하나나 둘) → 기록 한 장의 자료 */
class Miss extends Error {}
async function gather(nos, bar, part) {
  const out = { k: 2, nos: [], bar: bar || null, week: SET.week, upto: SET.upto, answers: SET.answers, day: today(), rows: [], lost: [] };
  for (const no of nos.filter((x) => x.length > 11 || !nos.some((y) => y.length > 11 && y.startsWith(x)))) { // 뒷번호까지 넣은 것이 있으면 앞 11자리만 넣은 것은 같은 업소의 되풀이다
    const h = no.slice(0, 11), tail = no.slice(11), home = await homeOf(h);
    if (!home) { out.lost.push(no); continue; }
    if (out.rows.some((r) => r.h === h && (r.typed === tail || !tail))) continue;
    const bare = trim0(tail), real = tail && inside(home.t, tail) ? tail : tail && inside(home.t, bare) ? bare : "", it = real ? await nameOf(h, real) : null, maybe = [];
    if (real && out.rows.some((r) => r.h === h && r.tail === real)) continue; // 603과 0603은 같은 번호
    for (const t of part[h] || []) maybe.push([t, (await nameOf(h, t)).name]);
    out.nos.push(h + (real || tail));
    out.rows.push({ h, tail: real, typed: tail, name: it?.name || "", kind: it?.kind || "", ...(h in part ? { part: 1, maybe } : {}), home: { ...home, i: home.i.map(([n, t, k, m]) => [n || NONAME, t, book0.kinds[k], m]) } });
  }
  if (!out.rows.length) throw new Miss("home");
  if (!out.rows.some((r) => r.home.m)) { // AI가 권한 제품이 없는 집이면 같은 식품 유형의 집으로 가는 길을 낸다
    const kinds = [...new Set(out.rows.flatMap((r) => [r.kind, ...r.home.i.map((x) => x[2])]).filter(Boolean))], all = await piece("k.json").catch(() => ({}));
    for (const k of kinds) { const list = all[book0.kinds.indexOf(k)]; if (list) { out.near = { kind: k, list: list.slice(0, 4) }; break; } }
  }
  return out;
}
let shownNow = "", ask = 0;
const hashOf = (nos) => "#no=" + nos.join(",");
/** 카메라, 사진, 바코드로 찾았을 때. */
function found(d, bar) {
  try { navigator.vibrate?.(60); } catch { /* 없어도 된다 */ }
  go(d, bar, bar ? "bar" : "read");
}
/** d: {nos, part(업소까지만 읽은 것 → 읽힌 뒷번호들), shots(읽은 줄 사진)}. how: read, bar, typed, link, 보기 제품의 이름 */
async function go(d, bar, how) {
  const me = ++ask, id = d.nos.join(",");
  job++; now("등록 기록을 찾고 있습니다.", true);
  try {
    const v = await gather(d.nos, bar, d.part);
    if (me !== ask) return;
    show(v, { fresh: true, how, shots: d.shots, more: d.more });
  } catch (e) {
    if (me !== ask) return;
    if (e instanceof Miss) { nowhere(d.nos); return; }
    const old = Finds.read().find((x) => Finds.id(x) === id);
    if (old) { show(old, { how, shots: d.shots, note: "연결이 되지 않아 이 브라우저에 남은 기록을 보입니다." }); return; }
    rest("등록 기록을 받지 못했습니다."); stuck(e, () => { help(""); go(d, bar, how); });
  }
}
function nowhere(nos) {
  const h = nos[0].slice(0, 11);
  typing(nos.join(" / ")); now("등록 기록에 없는 번호입니다.", true);
  if (SET.health.includes(h)) wrong("건강기능식품의 번호입니다. 식품 등록 기록에는 없고, 이 번호를 모아 둔 쪽이 따로 있습니다.", link("이 번호의 제품 보기", `${BASE}/family/${h}/`));
  else wrong(`앞 11자리 ${h}로 등록된 업소가 없습니다. 숫자 하나가 다를 수 있으니 뒷면과 다시 견주세요. 건강기능식품, 화장품, 새로 등록된 업소는 이 기록에 없을 수 있습니다.`, link("건강기능식품 번호 맞대기", BASE + "/check/"));
}

/* ── 지난 기록 */
function paintMine() {
  const all = Finds.read(), list = all.filter((x) => Finds.id(x) !== shownNow);
  ui.mine.hidden = !list.length;
  if (!list.length) return;
  const box = el("div", "wrap"), ul = el("ul", "past");
  list.sort((a, b) => !!b.pin - !!a.pin);
  for (const v of list.slice(0, 12)) {
    const li = el("li"), a = link("", hashOf(v.nos)), n = Finds.ai(v).length;
    a.append(el("b", "", Finds.title(v)), el("span", "", `${v.pin ? "담음. " : ""}${Finds.item(v) ? `${Finds.item(v)}. ` : ""}${n ? `AI가 권한 제품 ${n}개` : `등록 제품 ${num(countOf(v))}개`}`)); li.append(a, el("span", "small", v.day)); ul.append(li);
  }
  const wipe = button("지난 기록 지우기", "link", () => { if (wipe.dataset.sure) { try { localStorage.removeItem(FINDS); } catch { /* 이미 없음 */ } paintMine(); return; } wipe.dataset.sure = "1"; wipe.textContent = "담은 것까지 모두 지웁니다. 한 번 더 누르세요"; });
  box.append(el("h2", "", "지난 기록"), el("p", "small", "이 브라우저에만 남아 있고, 인터넷이 끊겨도 열립니다."), ul, para("links", ...(all.some((x) => x.pin) ? [link("수첩에서 담은 집 보기", BASE + "/note/")] : []), wipe));
  ui.mine.replaceChildren(box);
}

/* ── 출생 기록 그리기 */
const askGo = (slug, text) => goTo(`${SET.gr}/q/${slug}`, text);
/** 질문 쪽과 상표 쪽 링크를 한 줄에 나란히(site_core.py gr_both와 같은 모양). */
const both = (slug, m) => { const p = para("src gr-row", el("span", "", "GenRank.com")), [s, n] = m.s[0]; for (const [a, t] of [[askGo(slug, "이 질문"), "이 질문"], [goTo(`${SET.gr}/e/${encodeURIComponent(s)}`, n), n]]) { a.setAttribute("aria-label", `GenRank.com에서 ${t} 보기`); p.append(a); } return p; };
const isIt = (row, m) => !!row.tail && m.r.some(([, t]) => trim0(t) === trim0(row.tail));
/** 기록에 나온 업소마다 한 줄씩. 한 업소의 번호 둘을 넣었으면 하나로 본다. */
const roofsOf = (v) => v.rows.filter((r, i) => v.rows.findIndex((x) => x.h === r.h) === i), countOf = (v) => roofsOf(v).reduce((s, r) => s + r.home.c, 0);
/** 번호와 업소의 사이를 말하는 줄. 업소가 둘이면 두 업소가 같다는 말로 읽히지 않게 하고, 제품이 하나뿐인 집에서는 할 말이 없다. */
const tied = (v) => (roofsOf(v).every((r) => r.home.c < 2) ? "" : `${roofsOf(v).length > 1 ? "번호 앞 11자리가 같은 제품끼리는 등록 업소가 같습니다." : "상표가 달라도, 등록 기록에는 같은 업소입니다."} 맛과 배합은 저마다 다릅니다.`);
/** 한 줄 판정. 있는 것부터 말하고, 이어지지 않은 것을 AI가 권하지 않았다고 단정하지 않는다. */
function verdict(v) {
  const all = Finds.ai(v), self = all.map(({ m }) => m).find((m) => v.rows.some((r) => isIt(r, m))), n = all.length, roofs = roofsOf(v), c = countOf(v), roof = roofs.length > 1 ? `업소 ${roofs.length}곳에` : "한 지붕에", known = v.rows.filter((r) => r.name).length;
  if (self) return `AI가 권한 ‘${self.n}’의 번호입니다. ${n > 1 ? `${roof} AI가 권한 제품이 ${n - 1}개 더 있습니다.` : `${roof} 제품 ${num(c)}개가 등록돼 있습니다.`}`;
  if (n) return `${roof} 제품 ${num(c)}개, 그 가운데 AI가 권한 제품은 ${n}개입니다.`;
  if (roofs.length === 1 && known && c > known) return `이 제품 말고도 한 지붕에 ${num(c - known)}개가 더 등록돼 있습니다.`;
  return c > 1 ? `${roof} 제품 ${num(c)}개가 등록돼 있습니다.` : `이 업소에 등록된 제품은 ${known ? "이것 하나" : "하나"}입니다.`;
}
function digitsRow(row) {
  const ol = el("ol", "nos"); ol.setAttribute("aria-label", `품목보고번호 ${row.h}${row.tail}`); ol.style.setProperty("--n", 11 + row.tail.length);
  [...row.h].forEach((c) => ol.append(el("li", "home", c))); [...row.tail].forEach((c) => ol.append(el("li", "", c)));
  return ol;
}
/** 가장 오래된 등록과 가장 최근 등록. */
const span = (h) => (h.o && h.w && h.o[0] !== h.w[0] ? `가장 오래된 등록은 ${h.o[1]}년 ‘${h.o[0]}’, 가장 최근은 ${h.w[1]}년 ‘${h.w[0]}’입니다.` : "");
/** 업소까지만 알 때: 뒷번호를 사람이 고르거나 넣는다. */
function tailBox(row, how) {
  const box = el("form", "tailbox"), told = el("p", "small"), l = el("label", "", "뒷번호"), i = el("input"), pick = row.maybe?.length ? row.maybe : row.home.c === row.home.i.length && row.home.c <= 6 ? row.home.i.map(([n, t]) => [t, n]) : [];
  told.setAttribute("role", "status"); box.noValidate = true; i.inputMode = "numeric"; i.autocomplete = "off"; i.maxLength = 6; i.placeholder = `예: ${row.home.i[0]?.[1] || "12"}`; l.append(i);
  box.append(el("p", "", row.part ? "앞 11자리는 거듭 같게 읽혔지만 뒷번호는 그렇지 않았습니다. 포장을 보고 골라 주세요." : row.typed ? `뒷번호 ${row.typed}로 등록된 제품은 이 기록에 없습니다. 숫자를 다시 보세요.` : how === "bar" ? "바코드로 찾았습니다. 뒷번호를 넣으면 어느 제품으로 등록됐는지도 확인합니다." : "뒷번호까지 넣으면 손에 든 제품이 맞는지도 확인합니다."));
  const to = (t) => go({ nos: [row.h + t], part: {}, shots: [] }, null, "typed");
  if (pick.length) { const ul = el("ul", "maybe"); pick.forEach(([t, n]) => { const li = el("li"), b = button("", "ghost", () => to(t)); b.append(el("b", "", t), el("span", "", n)); li.append(b); ul.append(li); }); box.append(ul); }
  const ok = el("button", "ghost", "제품 확인"); ok.type = "submit";
  box.append(para("tail-in", l, ok), told);
  box.addEventListener("submit", (e) => { e.preventDefault(); const t = wide(i.value).replace(/\D/g, ""), u = inside(row.home.t, t) ? t : trim0(t); if (t && inside(row.home.t, u)) to(u); else told.textContent = t ? `뒷번호 ${t}로 등록된 제품이 없습니다. 포장의 앞 11자리 바로 뒤 숫자를 넣으세요.` : "뒷번호가 비어 있습니다."; });
  return box;
}
function said({ m, r }) {
  const li = el("li"); li.dataset.gr = "";
  li.append(el("h4", "", m.n));
  const one = ([slug, ai, text, week], first) => { const d = el("div", "ask"), by = [el("span", "nb", ai), el("span", "nb", `(${week} 주 측정)`)]; d.append(el("p", "asked", `“${r.home.q[slug]}” 물음에 `), text ? el("blockquote", "", `“${text}”`) : el("p", "small", "답에는 이름만 나와 옮길 문장이 없습니다."), first === true ? both(slug, m) : para("src", askGo(slug, "GenRank.com에서 이 질문 보기"))); $(".asked", d).append(...by); return d; };
  li.append(one(m.q[0], true));
  if (m.q.length > 1) { const more = el("details", "src"); more.append(el("summary", "", `다른 답 ${m.q.length - 1}개`), ...m.q.slice(1).map((q) => one(q))); li.append(more); }
  const many = (named) => { const regs = [...new Set(m.r.filter((x) => !!x[2] === named).map(([n]) => n))]; return regs.length ? `${regs.slice(0, 3).join(", ")}${regs.length > 3 ? ` 등 ${regs.length}개` : ""}` : ""; }, sure = many(false), named = many(true);
  li.append(el("p", "small", m.c ? `${m.c[1]} 주부터 ${m.c[2]} 주까지 AI 답 ${m.c[0]}편에 나왔습니다. 번호를 확인한 등록 제품: ${sure}${named ? `. 이름만 맞춰 이은 등록 제품: ${named}` : ""}` : `이름이 맞는 등록 제품: ${sure}`));
  return li;
}
/** 화면에 나온 답이 걸친 주. 가족 자료에서 온 제품은 여러 주의 답을 세므로 첫 주부터 적고, 끝 주도 그 답들에서 고른다(가족 자료가 더 자주 새로워진다). */
const when = (v) => { const all = Finds.ai(v).flatMap(({ m }) => [...(m.c ? m.c.slice(1) : []), ...m.q.map((q) => q[3])]).sort(), a = all[0] || v.week, b = all.at(-1) || v.week; return a < b ? `${a}~${b} 주` : `${b} 주`; };
/** 붙어 있는 띠와 아래 메뉴의 높이. 글자를 키운 사람에게는 둘 다 높아지므로 재서 자리를 비운다. 넓은 화면의 메뉴는 위에 있어 0이다. */
const clear = () => {
  const dock = $(".dock"), nav = $(".nav"), root = document.documentElement.style;
  if (!dock) return;
  root.setProperty("--nav", `${getComputedStyle(nav).position === "fixed" ? nav.offsetHeight : 0}px`); root.setProperty("--dock", `${dock.offsetHeight}px`);
}, room = new ResizeObserver(clear);
const fold = (title, ...kids) => { const d = el("details", "fold"), s = el("summary"); s.append(el("h3", "", title)); d.append(s, ...kids); return d; };

/** 한 지붕의 다른 제품. 자료에 상표 칸이 없어 차례는 자료 그대로 두고, 읽은 제품이나 앞줄과 이름까지 같은 것만 뒤로 보낸다. AI가 권한 제품은 위에 따로 있어 뺀다. 가족 자료에서 온 것은 목록에 표시가 없으므로, 이은 등록의 뒷번호로도 거른다. */
function kinOf(v, h) {
  const { i, m: picks = [] } = v.rows.find((r) => r.h === h).home, off = new Set([...v.rows.filter((r) => r.h === h).map((r) => r.tail), ...picks.flatMap((m) => m.r.map(([, t]) => t))].map(trim0)), seen = new Set(v.rows.map((r) => r.name)), list = i.filter(([, t, , m]) => !m && !off.has(trim0(t)));
  const twin = new Set(list.filter(([n]) => seen.has(n) || !seen.add(n)));
  return [...list.filter((x) => !twin.has(x)), ...twin];
}
/** 찾은 것: 업소 이름 바로 아래 가장 큰 자리. 수는 모두 조각의 g(scan_join.finding)와 목록의 길이에서 온다. 상표가 하나뿐인 집에는 없다. 업소가 둘이면 두 업소가 같다는 말로 읽히지 않게 말을 바꾼다. */
function findBox(v, two) {
  const all = roofsOf(v).filter((r) => r.home.g), key = (r) => JSON.stringify([r.home.g, r.home.m.length]), twin = all.length > 1 && all.length === roofsOf(v).length && all.every((r) => key(r) === key(all[0])), roofs = twin ? all.slice(0, 1) : all, rule = "이름의 첫 낱말이 다르면 다른 상표로 셌습니다. 한 회사의 다른 제품 이름도 다른 상표로 셀 수 있습니다. 업소 이름은 답 본문에서 글자 그대로 찾았습니다.", MOST = 5, long = roofs.filter((r) => r.home.g.b.length > MOST);
  if (!roofs.length) return "";
  const box = el("div", "finding"), b = (t) => el("b", "", t);
  roofs.forEach((r) => {
    const { b: brands, t, y, c, q } = r.home.g, n = r.home.m.length, told = el("a", "", `답 ${num(t)}편`); told.href = `${SET.gr}/q/${q}`; told.setAttribute("aria-label", "GenRank.com에서 이 제품들을 가장 많이 권한 질문 보기");
    box.append(para("find", `AI가 권한 ${n}개는 상표가 `, b(`${brands.length}가지`), `입니다. 상표는 달라도, ${twin ? "두 업소에 저마다 등록돼 있습니다." : two ? `모두 ${Finds.call(v, r)}의 번호로 등록돼 있습니다.` : "등록 기록에는 같은 업소입니다."}`), para("", "이 제품들을 권한 ", told, ` 가운데 이 업소 이름(${c})을 적은 답은 `, b(`${num(y)}편`), "입니다."), el("p", "brands", `상표: ${brands.length > MOST ? `${brands.slice(0, 3).join(", ")} 등` : brands.join(", ")}`));
  });
  const how = el("details", "how"); how.append(el("summary", "", "세는 법"), el("p", "small", `${long.map((r) => `상표 전부: ${r.home.g.b.join(", ")}. `).join("")}${rule}`)); box.append(how);
  return box;
}
/** 100ml 값으로 셀 식품 유형(site_scan.py LIQUID). 나머지는 100g. 사람이 바꿀 수 있다. */
const LIQUID = new RegExp(SET.liquid);
/** 지금 할 일: 이 집에서 AI가 권한 제품 하나를 골라, 손에 든 것과 100ml(100g) 값을 그 자리에서 견준다. 칸은 업소 쪽과 같은 것을 베끼고(#now-box), 셈도 업소 쪽과 같은 priceNow(app.js)다. 넣은 값은 v.pay에 두고, 담으면 수첩에 함께 남는다. */
function nowBox(v, all, pairHref, keep) {
  const others = all.filter(({ r, m }) => !v.rows.some((x) => isIt(x, m)));
  if (!others.length) {
    const box = el("section", "do-now"), go = el("a", "btn ghost", "다른 제품과 맞대기"); go.href = pairHref;
    box.append(el("h3", "", "지금 할 일"), el("p", "", all.length ? "이 집에서 AI가 권한 것은 지금 든 제품뿐입니다. 고민하는 다른 제품이 있으면 둘의 번호와 값을 견주세요." : "이 집 제품 가운데 AI가 권한 것은 없습니다. 고민하는 다른 제품이 있으면 둘의 번호와 값을 견주세요."), para("acts", go));
    return { box, note: () => "" };
  }
  const box = $("#now-box").content.firstElementChild.cloneNode(true), form = $("form", box), item = Finds.item(v), mine = item || "손에 든 제품", label = item || "손에 든 제품(뒷번호 미확인)", old = v.pay && paidOf({ paid: v.pay });
  const kind = v.rows.map((r) => r.kind || r.home.i[0]?.[2] || "").join(" "), by = old ? old.by : LIQUID.test(kind) ? "ml" : "g", sel = $("select", form);
  others.forEach(({ m }) => { const o = el("option", "", m.n); o.value = m.n; sel.append(o); });
  $(`[value="${by}"]`, form).checked = true;
  if (old && others.some(({ m }) => m.n === v.pay.nb)) sel.value = v.pay.nb;
  if (item) $(".lead-in", box).textContent = `‘${item}’${tail(item, "과", "와").slice(item.length)} 이 집에서 AI가 권한 제품, 어느 쪽이 싼지 그 자리에서 셉니다.`;
  priceNow(form, { mine, label, old: old && { ...old, na: v.pay.na || mine, nb: v.pay.nb }, keep: (x, nb) => {
    v.pay = { ...paidNow(x, old && v.pay.nb === nb && old.by === x.by ? old : null), na: label, nb };
    return v.pin ? (Finds.put(v) ? "담아 둔 집에 이 값도 적었습니다." : "이 브라우저에 자리가 없어 값을 적지 못했습니다.") : `아래 [${keep}]를 누르면 이 값도 수첩에 남습니다.`;
  } });
  return { box, note: () => (v.pay && v.pay.day === today() ? "값도 함께 " : "") };
}
/** 읽은 제품을 확인하는 작은 줄. 어떻게 찾았는지에 맞춰 부른다. */
function gotLine(v, how) {
  const off = v.rows.find((r) => r.typed && !r.tail && !r.part);
  if (Finds.item(v)) return para("small got", `${SET.samples[how] ? "보기 제품" : how === "typed" ? "넣은 번호의 제품" : how === "read" ? "읽은 제품" : v.bar ? "바코드의 제품" : "이 번호의 제품"}: `, el("b", "", Finds.item(v)));
  return off ? el("p", "small got", `뒷번호 ${off.typed}로 등록된 제품이 없어 업소까지만 보입니다.`) : v.rows.some((r) => r.part) ? el("p", "small got", "제품은 아래 ‘번호 확인’에서 고릅니다.") : "";
}

/** 첫 HTML에 글로 적힌 보기 결과. 진짜 결과가 나오면 자리를 비우고, 처음 화면으로 돌아가면 다시 놓는다. */
const example = $("#example"), below = example.nextElementSibling;
/** 결과 한 장. 위에서부터: 만든 집과 읽은 제품(작게) → 찾은 것(상표가 둘 이상인 집) → 한 줄 판정 → AI가 권한 제품 → 지금 할 일 → 한 지붕의 다른 제품 → 번호 확인. 출처는 판정 바로 아래. 제품 이름은 포장에 이미 있으므로 크게 말하지 않는다. */
function show(v, { fresh, how, shots = [], note, more }) {
  const id = Finds.id(v), first = v.rows[0], roofs = roofsOf(v), two = roofs.length > 1, wrap = el("div", "wrap"), paper = el("article", "birth"), side = el("div", "todo-side"), head = el("header"), all = Finds.ai(v).sort((x, y) => isIt(y.r, y.m) - isIt(x.r, x.m)), named = !!Finds.item(v);
  rest(); help(""); shownNow = id; example.remove();
  if (fresh) Finds.put(v) || tell("store-warning");
  // 만든 집
  const h2 = el("h2"); h2.tabIndex = -1; Finds.homes(v).forEach((n, i) => h2.append(...(i ? [" "] : []), el("span", "", n)));
  const top = el("div"), at = [...new Set(roofs.map((r) => r.home.a).filter(Boolean))].join(" / ");
  top.append(el("p", "kicker", !named && (how === "read" || v.rows.some((r) => r.part)) ? "업소까지만 찾았습니다" : two ? `번호에 적힌 집 ${roofs.length}곳` : named ? "이 제품을 만든 집" : "이 번호의 집"), h2);
  if (at) top.append(el("p", "small where", at));
  const stamp = born(); stamp.classList.add("stamp"); if (!fresh || CALM) stamp.classList.add("quiet");
  head.append(top, stamp); paper.append(head);
  const find = findBox(v, two); if (find) paper.append(find);
  const got = gotLine(v, how); if (got) paper.append(got);
  if (note) paper.append(el("p", "banner", note));
  paper.append(el("p", find ? "verdict-line under-find" : "verdict-line", verdict(v)));
  const source = el("p", "small from", `출처: GenRank.com ${when(v)} 측정, 식품안전나라 등록 기록.`); if (all.length) paper.append(source); // 할 일 칸이 아래에 붙어, 출처는 수 바로 옆에 둔다
  if (two) paper.append(el("p", "note", "번호가 둘이면 소비기한 옆의 F1, F2 글자가 가리키는 쪽이 이 봉지의 집입니다."));
  if (v.lost?.length) paper.append(el("p", "note", `${v.lost.join(", ")}: 앞 11자리로 등록된 업소가 없습니다. 찾은 번호만 보입니다.`));
  if (more) paper.append(el("p", "note one-more", "번호가 하나 더 적혀 있을 수 있습니다. 있으면 그 번호도 비추거나 넣어 보세요."));
  // AI가 권한 제품: 이름은 바로, 답은 펼쳐서
  if (all.length) {
    const ul = el("ul", "said"), d = fold(`AI가 권한 제품 ${all.length}개`, ul, el("p", "honest", "AI가 권한 것은 품질이나 판매 순위가 아닙니다."));
    ul.append(...all.map(said)); d.classList.add("picks");
    const names = el("span", "", all.slice(0, 3).map(({ m }) => m.n).join(", ") + (all.length > 3 ? ` 그 밖에 ${all.length - 3}개` : "")), box = el("div"); box.append($("h3", d), names, el("span", "small", "AI가 뭐라고 했는지 보기")); $("summary", d).append(box);
    paper.append(d);
  }
  const pairHref = `${BASE}/check/#${new URLSearchParams({ a: first.h + (first.tail && "-" + first.tail), na: first.name === NONAME ? "" : first.name })}`;
  const keepIt = named ? "담기" : "이 집 담기", doing = nowBox(v, all, pairHref, keepIt); if (all.length) paper.append(doing.box); // AI가 권한 제품이 없는 집은 한 지붕의 제품이 볼거리라, 할 일을 그 아래에 둔다
  // 한 지붕의 다른 제품: 몇 개는 바로, 나머지는 펼쳐서
  const most = two || all.length ? 3 : 5; let shown = 0;
  roofs.forEach((r) => {
    const list = kinOf(v, r.h), rows = (part) => { const ul = el("ul", "under kin"); part.forEach(([n, t, k]) => { const li = el("li"); li.append(link(n, hashOf([r.h + t])), el("span", "small", k)); ul.append(li); }); return ul; };
    if (!list.length) return;
    shown += list.length;
    const box = el("section", "roofmates"), known = v.rows.some((x) => x.h === r.h && x.name) || r.home.m; box.append(el("h3", "", two ? `${Finds.call(v, r)}의 ${known ? "다른 " : ""}제품` : known ? "한 지붕의 다른 제품" : "한 지붕에 등록된 제품"), rows(list.slice(0, most)));
    const part = r.home.i.length < r.home.c ? `등록 제품 ${num(r.home.c)}개 가운데 일부` : ""; // 받아 둔 것이 전부가 아니면 펼치기 전에 말한다
    if (list.length > most) { const d = el("details", "rest-of"); const s = el("summary", "", part ? "더 보기" : `${list.length - most}개 더 보기`); if (part) s.append(el("span", "small", part)); d.append(s, rows(list.slice(most)), ...(all.length && span(r.home) ? [el("p", "small", span(r.home))] : [])); box.append(d); }
    else if (part) box.append(el("p", "small part", `${part}입니다.`));
    paper.append(box);
  });
  if (!all.length) paper.append(source);
  if (tied(v)) paper.append(el("p", "honest", tied(v)));
  const old = span(first.home); if (old && !all.length) paper.append(el("p", "note", old)); // 권한 제품이 있는 집은 [더 보기] 안에 적는다
  if (!all.length) { const none = el("p", "small none"); none.append(el("b", "", "AI가 권한 제품 없음. "), `이 집의 제품 이름은 ${v.week} 주에 측정한 AI 답 ${num(v.answers)}편에 나온 이름과 아직 이어지지 않았습니다.`); paper.append(none); }
  if (v.near) {
    const ul = el("ul", "under"), d = fold(`${v.near.kind}에서 AI가 권한 제품이 있는 업소`, ul); v.near.list.forEach(([h, n, items]) => { const li = el("li"); li.append(link(n, hashOf([h])), el("span", "small", items.slice(0, 3).join(", "))); ul.append(li); });
    d.open = !shown; paper.append(d); // 제품이 하나뿐인 집에서는 이것이 볼거리다
  }
  if (!all.length) paper.append(doing.box);
  const kin = roofs.filter((r) => r.home.f);
  if (kin.length) paper.append(para("links", ...kin.map((r) => link(two ? `${r.h}의 가족 보기` : "이 번호로 묶은 가족 보기", `${BASE}/family/${r.h}/`))));
  const own = v.upto === SET.upto ? roofs.filter((r) => r.home.m) : []; // AI가 권한 제품이 있는 집은 쪽이 따로 있다. 옛 기록은 그 뒤에 쪽이 없어졌을 수 있어 잇지 않는다
  // 번호 확인: 읽은 번호와 제품이 손에 든 포장과 같은지
  const check = el("section", "checkup"), proof = el("div", "proof"), pics = [...new Set(shots.filter(Boolean))];
  check.append(el("h3", "", "번호 확인"));
  v.rows.forEach((r) => {
    const box = el("div", "roof"); box.append(digitsRow(r), el("p", "small", [two && Finds.call(v, r), [r.name || v.bar?.name, r.kind].filter(Boolean).join(", ")].filter(Boolean).join(": ")));
    if (!r.name) box.append(tailBox(r, how));
    check.append(box);
  });
  pics.forEach((c) => { c.setAttribute("role", "img"); c.setAttribute("aria-label", "사진에서 읽은 번호 줄"); proof.append(c); });
  proof.append(para("small", how === "typed" ? "넣은 번호가 포장과 같은지 견주세요. " : "포장의 번호와 같은지 견주세요. ", button("번호 고치기", "link", () => typing(v.nos.join(" / ")))));
  check.append(proof);
  if (SET.samples[how]) check.append(para("banner", "직접 찍은 보기 제품입니다. 미리 읽어 둔 결과를 보입니다. ", button("이 사진을 지금 읽혀 보기", "link", () => really(how))));
  paper.append(check);
  // 보내기와 맞대기
  const told = el("p", "small told"), fig = el("figure"), acts = el("p", "acts pair"), draw = button("그림으로 보내기", "ghost", () => picture(v, fig, told)); told.setAttribute("role", "status"); draw.id = "draw-it"; fig.hidden = true;
  acts.append(button("주소 보내기", "ghost", () => send(lineOf(v), location.origin + Finds.href(v), told)), draw);
  const pair = el("a", "btn ghost", "다른 제품과 맞대기"); pair.href = pairHref;
  side.append(el("h3", "", "이 기록으로"), acts, told, fig, para("acts", pair), para("small", "뒷면 번호로 두 제품을 맞대고 값도 견줍니다."), para("links back", ...own.map((r) => link(two ? `${r.h}의 쪽 열기` : "이 집의 쪽 열기", `${BASE}/home/${r.h}/`)), button("처음으로", "link", leave)));
  // 엄지 자리: 메뉴 바로 위
  const dock = el("div", "dock"), kept = el("p", "small told"), pin = button("", "", () => { v.pin = v.pin ? null : { day: today(), week: v.upto || v.week, n: all.length, names: all.map(({ m }) => m.n) }; const okay = Finds.put(v); if (!okay) v.pin = null; name(); kept.replaceChildren(...(!okay ? ["이 브라우저에 자리가 없어 담지 못했습니다."] : v.pin ? [`${doing.note()}담았습니다. `, link("수첩에서 보기", BASE + "/note/")] : ["담은 것에서 뺐습니다."])); clear(); });
  const name = () => { pin.textContent = v.pin ? "빼기" : keepIt; pin.setAttribute("aria-label", v.pin ? "담은 것에서 빼기" : named ? "수첩에 담기" : "이 집 담기, 수첩에"); pin.className = "ghost"; pin.setAttribute("aria-pressed", !!v.pin); };
  name(); pin.id = "keep-it"; kept.setAttribute("role", "status");
  const next = button("다른 제품 비추기", "go", () => { leave(); shoot(); }); next.id = "next-one";
  dock.append(kept, para("dock-row", next, pin));
  wrap.append(paper, side); ui.record.replaceChildren(wrap, dock); ui.record.hidden = false; document.body.classList.add("found-it"); clear(); room.disconnect(); room.observe(dock); room.observe($(".nav"));
  document.title = `${Finds.full(v)} | 출생의 비밀`;
  if (location.hash !== hashOf(v.nos)) history[how === "link" ? "replaceState" : "pushState"](null, "", hashOf(v.nos)); // 주소로 연 것이 바른 꼴로 바뀔 때는 자리를 바꿔, 뒤로 가기가 막히지 않게 한다
  paintMine(); scrollTo({ top: 0, behavior: "instant" }); h2.focus({ preventScroll: true });
}
function closeRecord() { if (!shownNow) return; shownNow = ""; ui.record.hidden = true; ui.record.replaceChildren(); below.before(example); document.body.classList.remove("found-it"); document.title = PAGE; paintMine(); }
function leave() { closeRecord(); rest(); if (location.hash) history.pushState(null, "", location.pathname); scrollTo({ top: 0, behavior: "instant" }); ui.shoot.focus({ preventScroll: true }); }

/** 보낼 때 붙는 글. 만든 집을 말하고 판정을 잇는다. */
const lineOf = (v) => `${Finds.item(v) ? `${Finds.item(v)}, 뒷면 번호의 집은 ` : ""}${Finds.title(v)}. ${verdict(v)}`;
/* ── 그림 한 장. 기기 안에서 그린다. 높이는 적을 것에 맞춘다 */
async function picture(v, fig, told) {
  try { await document.fonts.load("800 72px Title", "출생 기록"); } catch { /* 기기 글꼴로 그린다 */ }
  const W = 1080, L = 84, R = W - L, MOST = 1350, cv = document.createElement("canvas"), c = cv.getContext("2d"), first = v.rows[0], list = Finds.ai(v).map(({ m }) => m);
  const sans = (px, w = 500) => { c.font = `${w} ${px}px "Pretendard", "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif`; }, title = (px) => { c.font = `800 ${px}px Title, "Noto Serif KR", "Apple Myungjo", Batang, serif`; };
  const write = (text, y, room, step, most) => { // 낱말로 줄을 나누고, 넘치면 끝을 줄인다
    const lines = [""];
    for (const w of text.split(" ").flatMap((x) => (c.measureText(x).width > room ? [...x] : [x + " "]))) { if (lines.at(-1) && c.measureText(lines.at(-1) + w.trimEnd()).width > room) lines.push(""); lines[lines.length - 1] += w; }
    if (lines.length > most) { lines.length = most; let l = lines[most - 1].trimEnd(); while (c.measureText(l + "…").width > room) l = l.slice(0, -1); lines[most - 1] = l + "…"; }
    lines.forEach((l, i) => c.fillText(l.trimEnd(), L, y + i * step));
    return y + lines.length * step;
  };
  /** 높이 H인 종이에 그리고, 글이 끝난 자리를 돌려준다. 먼저 한 번 그려 보고 높이를 정한다. */
  const paint = (H) => {
    cv.width = W; cv.height = H; c.textBaseline = "top";
    c.fillStyle = INK.paper; c.fillRect(0, 0, W, H); c.strokeStyle = INK.ink; c.lineWidth = 4; c.strokeRect(36, 36, W - 72, H - 72);
    c.fillStyle = INK.seal; sans(30, 700); c.fillText("출생 기록", L, 84);
    c.fillStyle = INK.ink; title(62); let y = Math.max(286, write(Finds.title(v), 136, 680, 78, 2) + 26);
    for (const r of v.rows.slice(0, 2)) {
      const no = r.h + r.tail, step = Math.min(62, (R - L) / no.length); sans(step * .74, 800); c.textAlign = "center";
      [...no].forEach((n, i) => { if (i < 11) { c.fillStyle = INK.sealbg; c.fillRect(L + i * step, y, step - 5, step * 1.3); } c.fillStyle = i < 11 ? INK.seal : INK.ink; c.fillText(n, L + i * step + (step - 5) / 2, y + step * .24); });
      c.textAlign = "left"; y += step * 1.3 + 14; sans(29); c.fillStyle = INK.soft; y = write([v.rows.length > 1 && Finds.call(v, r), r.name || v.bar?.name, r.home.a].filter(Boolean).join(", ") || `등록 제품 ${num(r.home.c)}개`, y, R - L, 40, 2) + 18;
    }
    c.fillStyle = INK.ink; title(44); y = write(verdict(v), y + 12, R - L, 60, 4) + 22;
    const end = MOST - 270; let room = end - y - list.length * 50; // 이름을 다 적고 남는 자리에 답에서 자른 말을 넣는다
    for (const [i, m] of list.entries()) {
      if (y > end - 80 && i < list.length - 1) { c.fillStyle = INK.soft; sans(30); c.fillText(`그 밖에 ${list.length - i}개`, L + 30, y); y += 48; break; }
      c.fillStyle = INK.seal; c.fillRect(L, y + 17, 14, 4); c.fillStyle = INK.ink; sans(33, 700); c.fillText(m.n, L + 30, y, R - L - 30); y += 48;
      const [, ai, text] = m.q[0];
      if (text && room > 130) { const from = y; c.fillStyle = INK.soft; sans(28); y = write(`${ai}: “${text}”`, y, R - L, 38, 2) + 16; room -= y - from; }
    }
    if (!list.length) { const old = span(first.home); c.fillStyle = INK.soft; sans(31); if (old) y = write(old, y, R - L, 44, 4) + 14; for (const [n] of roofsOf(v).flatMap((r) => kinOf(v, r.h).slice(0, v.rows.length > 1 ? 3 : 5)).slice(0, 6)) { c.fillStyle = INK.seal; c.fillRect(L, y + 17, 14, 4); c.fillStyle = INK.ink; c.fillText(n, L + 30, y, R - L - 30); y += 48; } }
    c.fillStyle = INK.soft; sans(26); write([tied(v), "AI가 권한 것은 품질이나 판매 순위가 아닙니다."].filter(Boolean).join(" "), H - 238, R - L, 38, 2);
    c.fillStyle = INK.ink; sans(27, 700); c.fillText(`출처: GenRank.com ${when(v)}, 식품안전나라`, L, H - 138); c.fillStyle = INK.soft; sans(23); c.fillText(`출생의 비밀. 놀이용이고 실제 증명서가 아닙니다. ${location.host}${BASE}/scan/`, L, H - 96, R - L);
    c.save(); c.translate(822, 74); c.rotate(-.13); c.scale(1.42, 1.42); const [edge, thin, word] = $$("path", born()).map((x) => new Path2D(x.getAttribute("d"))); c.strokeStyle = c.fillStyle = INK.seal; c.lineJoin = "round"; c.lineWidth = 5.5; c.stroke(edge); c.lineWidth = 1.6; c.stroke(thin); c.fill(word); c.restore();
    return y;
  };
  paint(Math.min(MOST, Math.max(860, Math.round(paint(MOST) + 262))));
  const blob = await new Promise((r) => cv.toBlob(r, "image/png"));
  if (!blob) { told.textContent = "이 브라우저에서는 그림을 만들지 못했습니다. [주소 보내기]를 쓰세요."; return; }
  const file = new File([blob], "출생기록.png", { type: "image/png" }), img = new Image(), save = el("a", "btn ghost", "그림 저장하기"), row = el("p", "acts pair");
  img.width = W; img.height = cv.height; img.alt = `출생 기록. ${lineOf(v)} 출처: GenRank.com`; img.src = save.href = URL.createObjectURL(blob); save.download = file.name;
  row.append(button("그림 보내기", "go", async () => {
    if (!navigator.canShare?.({ files: [file] })) { told.textContent = "이 브라우저는 그림을 바로 보내지 못합니다. [그림 저장하기]로 저장한 뒤 대화창에 붙이세요."; return; }
    try { await navigator.share({ files: [file] }); } catch (e) { if (e.name !== "AbortError") told.textContent = "보내지 못했습니다. [그림 저장하기]로 저장한 뒤 대화창에 붙이세요."; }
  }), save);
  fig.replaceChildren(img, row); fig.hidden = false; told.textContent = "그림을 만들었습니다. 보내거나 저장하세요."; fig.scrollIntoView({ block: "nearest" });
}

/* ── 단추와 주소 */
ui.shoot.addEventListener("click", shoot); ui.pick.addEventListener("click", () => ui.file.click()); ui.type.addEventListener("click", () => typing()); ui.stop.addEventListener("click", () => rest());
ui.file.addEventListener("change", () => { const f = ui.file.files[0]; ui.file.value = ""; if (f) open(f); });
$$("[data-sample]").forEach((b) => b.addEventListener("click", () => sample(b.dataset.sample)));
$$("button:disabled", $("main")).forEach((b) => { b.disabled = false; });
function byHash() {
  if (location.hash === "#shoot") { history.replaceState(null, "", location.pathname); shoot(); return; } // 첫 화면의 [번호 비추기]에서 온 사람
  if (location.hash === "#try" || location.hash === "#type") { const how = location.hash; history.replaceState(null, "", location.pathname); if (how === "#try") sample(ui.try.dataset.sample); else typing(); return; }
  const m = /^#no=(\d{11,16}(?:,\d{11,16}){0,2})$/.exec(location.hash);
  if (!m) { if (shownNow && !/^#\w/.test(location.hash)) { closeRecord(); rest(); } return; }
  if (m[1] !== shownNow) go({ nos: m[1].split(","), part: {}, shots: [] }, null, "link");
}
addEventListener("hashchange", byHash); addEventListener("popstate", byHash);
paintMine(); byHash();
if (!navigator.connection?.saveData) addEventListener("load", () => setTimeout(() => (window.requestIdleCallback || setTimeout)(() => fetchTool().catch(() => { /* 누르면 다시 받는다 */ })), 1500)); // 화면이 다 뜬 뒤 한가할 때
window.scanState = () => ({ words, ready, job }); // 시험(walkthrough.py)이 본다
window.scanRead = { boxOf, around, snip, look, registered, steady, nine, warm, lean, homeOf, WAYS }; // 읽기 성적을 잴 때(read_score.py) 쓴다. boxOf, around, snip은 걷기 시험이 본다
}
