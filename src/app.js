/* 출생의 비밀. 라이브러리 없음. 적은 것은 이 브라우저(localStorage)에만 남고 어디로도 보내지 않는다. */
"use strict";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const BASE = document.body.dataset.base, WEEK = document.body.dataset.week;
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.append(...String(text).split(/(\d{4}-\d\d-\d\d)/).map((x, i) => { if (!(i % 2)) return x; const t = document.createElement("time"); t.textContent = x; return t; })); return n; }; // 날짜는 줄 끝에서 갈라지지 않게 묶는다
/** 쪽마다 들어 있는 그림(도장, 아이콘)을 하나 베껴 온다. */
const bit = (c) => $("#bits").content.querySelector("." + c).cloneNode(true);
const CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;

const KINDS = { same: "같은 제품", kin: "형제", cousin: "사촌", apart: "다른 곳" };
const PER = { 개: "하나에", g: "1g에", ml: "1ml에" };
const shown = (x) => (x < 1 ? +x.toPrecision(2) : x < 100 ? Math.round(x * 10) / 10 : Math.round(x)); // 화면에 보이는 만큼만 남긴 값
const won = (x) => (x ? shown(x).toLocaleString("ko", { maximumFractionDigits: 6 }) + "원" : "");
const gap = (a, b) => (+Math.abs(shown(a) - shown(b)).toPrecision(9)).toLocaleString("ko", { maximumFractionDigits: 6 }) + "원"; // 보이는 두 값을 빼면 그대로 나오게
const today = () => new Date().toLocaleDateString("sv");

/* ── 저장: 막혀 있거나 가득 차도 화면은 그대로 돌고, 까닭을 띠로 알린다 */
const KEY = "kin:book";
const Store = {
  read() {
    try {
      const v = JSON.parse(localStorage.getItem(KEY) || "{}");
      const obj = (x) => (x && typeof x === "object" && !Array.isArray(x) ? x : {});
      const some = (x, ok) => Object.fromEntries(Object.entries(obj(x)).filter(([, y]) => ok(y))); // 깨진 것만 버리고 성한 것은 살린다
      const paid = (x) => ({ unit: x?.unit > 0 ? +x.unit : 0, by: PER[x?.by] ? x.by : "개", day: typeof x?.day === "string" ? x.day : "" });
      const one = (x, p) => ({ no: x.no, tail: typeof x.tail === "string" ? x.tail : "", name: typeof x.name === "string" && x.name ? x.name : "이름 없는 제품", typed: typeof x.typed === "string" ? x.typed : "", ...paid({ by: p.by, day: p.day, ...x }), was: x.was?.unit > 0 ? paid(x.was) : null });
      const good = (x) => x && typeof x.no === "string" && /^\d{11}$/.test(x.no);
      const pairs = (Array.isArray(v?.pairs) ? v.pairs : []).filter((p) => p && good(p.a) && good(p.b)).map((p) => {
        const a = one(p.a, p), b = one(p.b, p);
        [a, b].forEach((x) => { if (!x.tail || full(a) === full(b)) x.typed ||= x.name; }); // 이름으로 가리는 쌍은 이름이 비어 있으면 안 된다
        return { a, b, kind: KINDS[p.kind] ? p.kind : "", by: PER[p.by] ? p.by : "개", day: typeof p.day === "string" ? p.day : "" };
      });
      return { pairs, seen: typeof v?.seen === "string" ? v.seen : "", watch: some(v?.watch, (w) => w && typeof w.week === "string" && Number.isFinite(w.both)), kin: some(v?.kin, Array.isArray) };
    } catch { return { pairs: [], seen: "", watch: {}, kin: {} }; }
  },
  write(v) {
    try { localStorage.setItem(KEY, JSON.stringify(v)); return true; }
    catch { const w = $("#store-warning"); w.textContent = w.dataset.fail; w.hidden = false; w.scrollIntoView({ block: "nearest" }); return false; }
  },
};

/* ── 적어 둔 쌍 가리기: 뒤 번호가 있으면 번호가 곧 그 제품이다. 뒤 번호가 없거나 두 번호가 똑같으면 적은 이름까지 같아야 같은 제품으로 본다 */
const wide = (raw) => raw.normalize("NFKC"); // 전각 숫자와 글자를 보통 것으로
function full(x) { return x.no + (x.tail && "-" + x.tail); }
const byName = (x, y) => !x.tail || full(x) === full(y);
const keyOf = (x, y) => full(x) + (byName(x, y) ? "~" + wide(x.typed).replace(/\s/g, "").toLowerCase() : "");
const idOf = (a, b) => [keyOf(a, b), keyOf(b, a)].sort().join("|");
/** 맞대기 화면으로 가는 주소. 번호와 이름은 # 뒤에 두어 서버로 가지 않는다. */
const toCheck = (p) => `${BASE}/check/#${new URLSearchParams({ a: full(p.a), b: full(p.b), na: p.a.typed, nb: p.b.typed })}`;

/* ── 번호표(쪽 안에 들어 있다)와, 지난번에 본 뒤로 달라진 것 */
const KIN = $("#kin") ? JSON.parse($("#kin").textContent) : { nos: {}, pairs: {} };
const NOS = KIN.nos;
/** 자료 옆에 붙이는 GenRank.com 링크. 글에 어디로 가는지 적는다. */
const goTo = (url, text) => { const cut = text.lastIndexOf(" ") + 1, a = el("a", "gr", text.slice(0, cut)), end = el("span", "nb", text.slice(cut)); a.href = url; end.append(bit("out")); a.append(end); return a; };
const askLink = (q, full) => goTo(KIN.asks[q].url, full ? KIN.asks[q].text : "GenRank.com에서 이 질문 보기");
const askLinks = (qs) => {
  if (qs.length === 1) { const p = el("p", "src"); p.append(askLink(qs[0])); return p; }
  const box = el("details", "src"), ul = el("ul");
  qs.forEach((q) => { const li = el("li"); li.append(askLink(q, true)); ul.append(li); });
  box.append(el("summary", "", `GenRank.com 질문 ${qs.length}개`), ul);
  return box;
};
const brandLink = (m) => goTo(m.url, `GenRank.com에서 ${m.name} 보기`);
const names = (no) => (NOS[no]?.members || []).map((m) => m.name);

/** 담아 둔 쌍의 편수와 맞댄 번호의 이름을 저장해 둔 것과 견준다. 달라진 것마다 글(text)과 그 수가 나온 GenRank 링크(from)를 돌려준다. */
function changes(v) {
  const out = [];
  for (const [slug, was] of Object.entries(v.watch)) {
    const now = KIN.pairs[slug];
    if (!now || !(was.week < WEEK)) continue;
    const add = (text) => out.push({ text, from: () => [askLinks(now.qs)] });
    if (now.both > was.both) add(`${now.name}: 함께 권한 답이 ${was.both}편에서 ${now.both}편이 됐습니다.`);
    else if (now.both < was.both) add(`${now.name}: 다시 세어 함께 권한 답을 ${was.both}편에서 ${now.both}편으로 고쳤습니다.`);
    else if (!now.now) add(`${now.name}: 새 측정 주에는 함께 불리지 않았습니다.`);
  }
  for (const [no, was] of Object.entries(v.kin)) {
    const fresh = Array.isArray(was) ? names(no).filter((n) => !was.includes(n)) : [];
    if (fresh.length) out.push({ text: `${no}: 새로 찾은 이름 ${fresh.join(", ")}`, from: () => NOS[no].members.filter((m) => fresh.includes(m.name)).map(brandLink) });
  }
  return out;
}
const changeList = (rows) => { const ul = el("ul"); rows.forEach((x) => { const li = el("li", "", x.text); li.append(" ", ...x.from()); ul.append(li); }); return ul; };

/* ── 형제 확인서: 맞댄 결과를 한 장 그림으로. 이 기기 안에서 그리고 서버로 보내지 않는다 */
const INK = { bench: "#F1ECE0", paper: "#FBFAF6", white: "#FFFEFB", ink: "#1F1B16", soft: "#625A4E", line: "#DAD1C0", a: "#3F5C5A", b: "#D6B27A", seal: "#B8232F", sealbg: "#FBE9E5" };
function drawPaper({ key, what, maker, a, b }) {
  const W = 1080, H = 1350, L = 90, R = W - 90, cv = document.createElement("canvas"), c = cv.getContext("2d");
  cv.width = W; cv.height = H;
  const sans = (px, weight = 700) => { c.font = `${weight} ${px}px "Pretendard", "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif`; };
  const title = (px) => { c.font = `800 ${px}px Title, "Noto Serif KR", "Apple Myungjo", Batang, serif`; };
  const box = (x, y, w, h, fill, line, wide = 2) => { if (fill) { c.fillStyle = fill; c.fillRect(x, y, w, h); } if (line) { c.strokeStyle = line; c.lineWidth = wide; c.strokeRect(x, y, w, h); } };
  /** 낱말 단위로 줄을 나눠 적는다. 넘치면 마지막 줄 끝을 …로 줄인다. 다음 줄의 자리를 돌려준다. */
  const write = (text, x, y, room, step, most) => {
    const lines = [""];
    for (const word of String(text).split(" ").flatMap((w) => (c.measureText(w).width > room ? [...w] : [w + " "]))) {
      if (c.measureText(lines.at(-1) + word.trimEnd()).width > room && lines.at(-1)) lines.push("");
      lines[lines.length - 1] += word;
    }
    const shownLines = lines.slice(0, most).map((l) => l.trimEnd());
    if (lines.length > most) { let l = shownLines[most - 1]; while (c.measureText(l + "…").width > room) l = l.slice(0, -1); shownLines[most - 1] = l + "…"; }
    shownLines.forEach((l, i) => c.fillText(l, x, y + i * step));
    return y + shownLines.length * step;
  };
  box(0, 0, W, H, INK.paper); box(0, 0, W, 660, INK.bench); box(0, 660, W, 18, INK.ink);
  c.textBaseline = "top"; c.textAlign = "left"; c.fillStyle = INK.ink; title(72); c.fillText("형제 확인서", L, 62);
  [[a, 178, INK.a], [b, 414, INK.b]].forEach(([x, y, tone]) => { // 두 제품의 쪽지
    box(L, y, R - L, 218, INK.white, INK.line); box(L + 34, y + 36, 26, 26, tone);
    c.fillStyle = INK.ink; sans(38); write(x.name, L + 76, y + 28, R - L - 110, 46, 1);
    sans(33, 500); const end = write(x.text ? `“${x.text}”` : "이 제품을 소개한 AI 문장은 아직 자료에 없습니다.", L + 34, y + 86, R - L - 68, 42, 2);
    if (x.src) { c.fillStyle = INK.soft; sans(24, 400); write(x.src, L + 34, end + 6, R - L - 68, 28, 1); }
  });
  c.fillStyle = INK.soft; sans(28, 500); c.fillText(what, L, 712);
  if (/^\d{11}$/.test(key)) [764, 872].forEach((y, row) => [...key].forEach((n, i) => {
    const w = (R - L + 8) / 11, x = L + i * w;
    box(x, y, w - 8, 92, INK.sealbg); c.fillStyle = INK.seal; c.textAlign = "center"; sans(56, 800); c.fillText(n, x + (w - 8) / 2, y + 16);
    if (!row) box(x + (w - 8) / 2 - 2, y + 92, 4, 16, INK.seal);
  }));
  else { box(L, 780, R - L, 150, INK.sealbg); c.fillStyle = INK.seal; sans(60, 800); c.textAlign = "center"; c.fillText(key, W / 2, 820); }
  c.textAlign = "left"; c.fillStyle = INK.ink; title(40);
  const y = /^\d{11}$/.test(key) ? write(maker ? `${maker}에 함께 올라 있습니다.` : "", L, write("번호 앞 11자리가 같습니다.", L, 1006, 640, 54, 1), 640, 54, 2) : write("두 제품의 상품고시에 같은 회사가 제조업자로 적혀 있습니다.", L, 1006, 640, 54, 3);
  c.fillStyle = INK.soft; sans(26, 400); write("같은 곳에서 만들었다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다.", L, y + 10, 640, 38, 3);
  c.save(); c.translate(760, 975); c.rotate(-.13); c.scale(2.05, 2.05); // 화면의 도장과 같은 윤곽선
  const [edge, thin, word] = $$("path", bit("seal")).map((x) => new Path2D(x.getAttribute("d")));
  c.strokeStyle = c.fillStyle = INK.seal; c.lineJoin = "round"; c.save(); c.fillStyle = INK.paper; c.fill(edge); c.restore(); c.lineWidth = 5.5; c.stroke(edge); c.lineWidth = 1.6; c.stroke(thin); c.fill(word); c.restore();
  c.fillStyle = INK.ink; sans(27); c.fillText("출처: GenRank.com, 식품안전나라", L, 1254); c.fillStyle = INK.soft; sans(23, 400); c.fillText(`출생의 비밀. 놀이용이고 실제 증명서가 아닙니다. ${location.host}${BASE}/`, L, 1292, R - L); // 글꼴이 넓어도 가장자리를 넘지 않게
  return cv;
}
function Paper(box, read) {
  const fig = $("figure", box), told = $(".told", box), save = $(".save", box);
  let file = null;
  const clear = () => { fig.hidden = true; told.textContent = ""; file = null; };
  $(".make", box).addEventListener("click", async () => {
    const x = read();
    try { await document.fonts.load("800 72px Title", "형제 확인서"); } catch { /* 제목 글꼴이 없으면 기기 글꼴로 그린다 */ }
    drawPaper(x).toBlob((blob) => {
      if (!blob) { told.textContent = "이 브라우저에서는 그림을 만들지 못했습니다. [결과 보내기]로 주소를 보내세요."; return; }
      file = new File([blob], "형제확인서.png", { type: "image/png" });
      const img = $("img", fig) || new Image();
      if (img.src) URL.revokeObjectURL(img.src);
      img.width = 1080; img.height = 1350; img.alt = `형제 확인서. ${x.a.name}, ${x.b.name}. ${x.what} ${x.key}. 출처: GenRank.com`;
      img.src = save.href = URL.createObjectURL(blob);
      if (!img.parentNode) fig.prepend(img);
      fig.hidden = false; told.textContent = "그림을 만들었습니다. 보내거나 저장하세요.";
    }, "image/png");
  });
  $(".send", box).addEventListener("click", async () => {
    if (!navigator.canShare?.({ files: [file] })) { told.textContent = "이 브라우저는 그림을 바로 보내지 못합니다. [그림 저장하기]로 저장한 뒤 대화창에 붙이세요."; return; }
    try { await navigator.share({ files: [file] }); } catch (e) { if (e.name !== "AbortError") told.textContent = "보내지 못했습니다. [그림 저장하기]로 저장한 뒤 대화창에 붙이세요."; }
  });
  return clear;
}

/* ── 맞대는 자리: 끌면 --p가 0에서 1로 가고, 다 가면 도장이 찍힌다 */
function Stage(box) {
  const packs = $(".packs", box);
  let from = null, p = 0, met = false, drag = false, turn = 0;
  const set = (v) => { p = Math.max(0, Math.min(1, v)); box.style.setProperty("--p", p); };
  const finish = () => {
    if (met) return;
    met = true; const p0 = p; box.classList.toggle("quick", p > .6); box.classList.add("snap", "met"); set(1);
    const wide = matchMedia("(min-width: 56.25em)").matches, land = () => { box.classList.remove("turning"); box.classList.add("landed"); };
    clearTimeout(turn); // 넓은 화면은 도장이 찍힐 때까지 AI가 한 말과 지금 하는 일을 옆에 남겨 둔다
    if (wide && !CALM) { box.classList.add("turning"); turn = setTimeout(land, p0 > .6 ? 1350 : 2150); }
    // 손으로 거의 다 돌렸으면 바로 번호부터 맞물린다
    setTimeout(() => {
      const foot = wide ? 16 : $(".nav").offsetHeight + 12;
      const low = (wide ? $(".make", box) : $(".todo li", box)).getBoundingClientRect().bottom - innerHeight + foot, top = (wide ? box : $(".lock .who", box)).getBoundingClientRect().top - (wide ? 0 : 46);
      if (low > 0) scrollBy({ top: Math.min(low, Math.max(top, 0)), behavior: CALM ? "auto" : "smooth" }); // 맞물린 번호, 도장, 결과, 첫 할 일이 한 화면에 오게
      $(".verdict [tabindex]", box).focus({ preventScroll: true }); // 화면 읽기 프로그램이 결과부터 읽게
    }, CALM ? 0 : !wide ? 500 : p0 > .6 ? 1400 : 2200);
    if (navigator.vibrate && !CALM) setTimeout(() => { try { navigator.vibrate(18); } catch { /* 떨림이 없어도 된다 */ } }, box.classList.contains("quick") ? 1350 : 2150);
  };
  const back = () => { met = false; $$("details[open]", box).forEach((x) => { x.open = false; }); box.classList.add("snap"); clearTimeout(turn); box.classList.remove("met", "quick", "turning", "landed"); set(0); };
  packs.addEventListener("pointerdown", (e) => {
    drag = false;
    if (met || e.target.closest("a")) return;
    from = { x: e.clientX, y: e.clientY, side: e.target.closest(".pack.b") ? -1 : 1, moved: false };
    box.classList.remove("snap");
  });
  addEventListener("pointermove", (e) => {
    if (!from || met) return;
    const dx = (e.clientX - from.x) * from.side;
    if (Math.abs(dx) > 6) { from.moved = true; if (Math.abs(dx) > Math.abs(e.clientY - from.y)) drag = true; }
    set(dx / (packs.clientWidth * .4));
    if (p >= .98) { from = null; finish(); }
  });
  packs.addEventListener("touchmove", (e) => { if (e.cancelable && drag) e.preventDefault(); }, { passive: false }); // 옆으로 끄는 손짓을 브라우저가 쪽 넘기기로 읽어 다음 두드림을 삼키지 않게
  const up = (e) => {
    if (!from) return;
    const tap = !from.moved && e.type === "pointerup" && e.target.closest(".turn");
    from = null; box.classList.add("snap");
    if (tap || p > .45) finish(); else set(0);
  };
  addEventListener("pointerup", up); addEventListener("pointercancel", up);
  $(".meet", box).addEventListener("click", finish);
  $(".apart", box).addEventListener("click", () => { back(); box.scrollIntoView({ block: "nearest" }); $(".meet", box).focus({ preventScroll: true }); });
  Paper($(".sheet", box), () => JSON.parse(box.dataset.paper));
  const keep = $(".watch", box), out = $(".kept", box), slug = keep.dataset.watch;
  const paint = () => { keep.textContent = Store.read().watch[slug] ? "담아 둠. 빼기" : "이 쌍 담아 두기"; };
  keep.addEventListener("click", () => {
    const v = Store.read(), on = !v.watch[slug];
    if (on) v.watch[slug] = { week: WEEK, both: +keep.dataset.both }; else delete v.watch[slug];
    if (!Store.write(v)) return;
    paint(); out.textContent = on ? "수첩에 담았습니다. 새 측정 주에 달라지면 첫 화면 맨 위에서 알려 드립니다." : "수첩에서 뺐습니다.";
  });
  paint();
}
$$(".stage").forEach(Stage);

const Tab = { get() { try { return sessionStorage.getItem("kin:stage"); } catch { return null; } }, set(v) { try { sessionStorage.setItem("kin:stage", v); } catch { /* 못 적어도 된다 */ } } };
function putStage(a, move) {
  const t = $$("template[data-for]").find((x) => x.dataset.for === a.dataset.stage);
  if (!t) return false;
  $("#stage-box").replaceChildren(t.content.cloneNode(true));
  $$("#chips a").forEach((x) => (x === a ? x.setAttribute("aria-current", "true") : x.removeAttribute("aria-current")));
  Stage($("#stage-box .stage"));
  if (move) $("#stage-box").scrollIntoView({ block: "start", behavior: CALM ? "auto" : "smooth" });
  return true;
}
$("#chips")?.addEventListener("click", (e) => {
  const a = e.target.closest("[data-stage]");
  if (a && putStage(a, true)) { e.preventDefault(); Tab.set(a.dataset.stage); }
});
{ const a = $$("#chips [data-stage]").find((x) => x.dataset.stage === Tab.get()); if (a && !a.hasAttribute("aria-current")) putStage(a, false); } // 다른 쪽에 갔다 와도 고른 분야 그대로

/* ── 번호 읽기와 판정 */
let REGS = { makers: {}, items: {} }; // 공공데이터포털에서 미리 받아 둔 건강기능식품 등록 제품
const say = (m, v = {}) => $(`#msgs [data-m="${m}"]`).textContent.replace(/\{(\w+)\}/g, (_, k) => v[k]);

/** 사람이 넣은 글에서 번호를 모두 찾는다. 날짜와 무게·개수, F1·F2 글자를 먼저 떼고, 11자리 이상 이어진 덩어리를 번호로 본다. */
const trim0 = (x) => x.replace(/^0+(?=\d)/, ""); // 뒤 번호 0039와 39는 같은 번호
const DATES = [
  /(?:19|20)\d\d\s*[.\/년-]\s*(?:0?[1-9]|1[0-2])\s*[.\/월-]\s*(?:3[01]|[12]\d|0?[1-9])(?!\d)\s*일?/g, // 2027.10.01
  /(?<![\d-])\d\d\s*[.\/년]\s*(?:0?[1-9]|1[0-2])\s*[.\/월]\s*(?:3[01]|[12]\d|0?[1-9])(?!\d)\s*일?/g, // 27.10.01
  /(?<!\d)20\d\d\s*[.\/년]\s*(?:1[0-2]|0?[1-9])(?!\d)\s*월?/g, // 2027.10
];
const AMOUNT = /(?<![\d-])(?:\d{1,3}(?:,\d{3})+|\d{1,6})(?:\.\d+)?\s*(?:kg|mg|ml|g|l|개|알|정|캡슐|포|봉|팩|입|원|%)/gi; // 80g, 5,580원
function scan(raw) {
  const text = [...DATES, AMOUNT].reduce((x, re) => x.replace(re, " ; "), wide(raw)).replace(/F\s*([1-9])(?=\D|19|20|$)\s*[):.,]*/gi, " ; @$1 ; ");
  const seq = [], rest = [];
  for (const part of text.split(/[;\/,\n]/)) {
    const mark = part.match(/@(\d)/)?.[1], flat = (part.replace(/@\d/, " ").match(/\d+/g) || []);
    if (mark) seq.push(mark);
    if (!flat.some((x) => x.length >= 11)) { const d = flat.join(""); if (d.length >= 11 && d.length <= 15) seq.push({ d }); else if (d) rest.push(d); continue; }
    flat.forEach((x, i) => {
      if (x.length < 11) return;
      const next = flat[i + 1] || "";
      seq.push({ d: x.length === 11 && next && next.length <= 4 ? x + next : x });
    });
  }
  const found = seq.filter((x) => x.d), lead = seq.length && !seq[0].d ? 1 : 0;
  // 글자와 번호가 하나씩 번갈아 나올 때만 짝을 짓는다. 글자가 앞에 붙든(F1 번호) 뒤에 붙든(번호 F1) 같다. 어긋나면 틀리게 붙이느니 글자를 뺀다
  const paired = seq.length === found.length * 2 && seq.every((x, i) => !!x.d === (i % 2 === lead));
  found.forEach((x, i) => { x.mark = paired ? seq[i * 2 + 1 - lead] : ""; });
  if (!found.length && rest.length) found.push({ d: rest.join(""), mark: "" });
  return found;
}

/** 앞 11자리와 뒤 번호를 꺼낸다. 돌려주는 것: {no, tail} 또는 {err, n, d, list} */
function parse(raw) {
  const all = scan(raw).map(({ d, mark }) => {
    if (/^88\d{11}$/.test(d)) return { err: "barcode", d };
    if (d.length < 11) return { err: "short", n: d.length, d };
    if (d.length > 15) return { err: "long", n: d.length, d };
    if (!/^(19|20)/.test(d) || +d.slice(0, 4) < 1950 || +d.slice(0, 4) > new Date().getFullYear()) return { err: "year", d };
    return { no: d.slice(0, 11), tail: trim0(d.slice(11)), mark, d };
  });
  const good = all.filter((x, i) => !x.err && all.findIndex((y) => y.no === x.no && y.tail === x.tail) === i);
  if (good.length > 1) return { err: "two", list: good, d: good[0].d };
  if (good[0] || all[0]) return good[0] || all[0];
  return { err: !raw.trim() ? "empty" : DATES.some((re) => wide(raw).search(re) >= 0) ? "date" : "none" };
}

/** 두 번호의 사이. same: 전체가 같음, kin: 형제, cousin: 회사만 같음, apart: 번호로는 다른 곳 */
function judge(a, b) {
  const firm = (x) => NOS[x.no]?.company || REGS.makers[x.no] || "";
  if (a.no === b.no) return a.tail && a.tail === b.tail ? "same" : "kin";
  return firm(a) && firm(a) === firm(b) ? "cousin" : "apart";
}
const TITLE = {
  same: "같은 번호입니다. 등록된 제품이 하나입니다",
  kin: "형제입니다. 같은 곳에 올라 있습니다",
  cousin: "사촌입니다. 회사는 같고 등록된 곳이 다릅니다",
  apart: "번호로는 다른 곳입니다",
};

/** 번호에 딸린 AI의 소개 문장. 뒤 번호가 있으면 바로 그 제품의 것만, 없으면 앞 11자리에 올라 있는 것 모두. */
function saysFor(r) {
  const all = NOS[r?.no]?.says || [];
  return r?.tail ? all.filter((s) => s.tails.includes(r.tail)).slice(0, 1) : all;
}
/** 등록 제품의 이름: 공공데이터, 조회해 둔 기록 차례로 찾는다. */
const regName = (r) => (r.tail && ((REGS.items[r.no] || []).find((x) => trim0(x[0]) === r.tail)?.[1] || NOS[r.no]?.regs[r.tail]?.[0])) || "";
const known = (r) => !!(NOS[r.no] || REGS.makers[r.no]);
const health = (r) => (NOS[r.no] ? NOS[r.no].hf : !!REGS.makers[r.no]); // 콜라겐, 유산균 같은 건강기능식품의 번호인가

const form = $("#check");
let last = null, picked = false; // picked: 번호를 이름으로 골라 넣었는가
function checker() {
  const inA = $("#no-a"), inB = $("#no-b"), result = $("#result"), price = $("#price"), F = price.elements;
  const live = () => {
    const [a, b] = [inA, inB].map((i) => (parse(i.value).d || "").slice(0, 11));
    [[inA, a, b], [inB, b, a]].forEach(([i, me, you]) => {
      $(".live", i.parentNode).replaceChildren(...Array.from({ length: 11 }, (_, k) => el("i", !me[k] ? "" : !you[k] ? "on" : me[k] === you[k] ? "same" : "diff")));
    });
  };
  const err = (input, r) => {
    const p = $("#err-" + input.dataset.side), pick = $("#pick-" + input.dataset.side);
    p.textContent = r?.err ? say(r.err, r) : "";
    input.toggleAttribute("aria-invalid", !!r?.err);
    pick.hidden = r?.err !== "two";
    pick.replaceChildren(...(r?.list || []).map((x) => { // 번호가 둘이면 어느 쪽인지 사람이 고른다
      const go = el("button", "ghost num", `${x.mark ? `F${x.mark} ` : ""}${x.no} ${x.tail}`.trim()); go.type = "button";
      go.addEventListener("click", () => { input.value = x.no + (x.tail && "-" + x.tail); err(input, null); live(); hide(); if (inA.value && inB.value) run(); else (inA.value ? inB : inA).focus(); });
      return go;
    }));
  };
  const sheet = $("#sheet");
  const wipePaper = Paper(sheet, () => {
    const one = (s) => { const x = last[s].tail && saysFor(last[s])[0]; return { name: label(s), text: x ? x.text : "", src: x ? `${x.ai}, 측정 주 ${x.week}` : "" }; };
    return { key: last.a.no, what: "번호 앞 11자리", maker: NOS[last.a.no]?.maker || REGS.makers[last.a.no] || "", a: one("a"), b: one("b") };
  });
  const hide = () => { result.hidden = price.hidden = sheet.hidden = true; };
  const place = (r) => {
    const items = REGS.items[r.no] || [], mine = regName(r);
    const box = el("div", "place"), k = NOS[r.no] || (items.length ? { maker: REGS.makers[r.no], members: [] } : null);
    if (!k) box.append(el("h4", "", "아직 자료에 없는 번호"));
    box.append(el("b", "num", r.no), " ", k ? k.maker : "");
    if (mine) box.append(el("p", "", `등록 이름: ${mine}`));
    if (!k) {
      box.append(el("p", "", say("unknown")));
      const a = $('#msgs [data-m="food"]').cloneNode(true); a.removeAttribute("data-m"); box.append(a);
    } else if (k.members.length) {
      const ul = el("ul");
      k.members.forEach((m) => { const li = el("li", "", m.n ? `${m.name} (AI 답 ${m.n}편에 나옴) ` : `${m.name} (AI는 상표만 말함) `); li.append(brandLink(m)); ul.append(li); });
      box.append(el("p", "small", "여기에 올라 있는 AI 추천 제품"), ul);
    }
    return box;
  };
  const quote = (s) => {
    const q = el("figure", "say"), c = el("figcaption", "", `${s.name}. ${s.ai}, 측정 주 ${s.week}. `);
    c.append(askLink(s.q)); q.append(el("blockquote", "", `“${s.text}”`), c);
    return q;
  };
  /** 뒤 번호까지 맞는 제품의 소개. 어느 손의 것인지 적는다. */
  const mine = (...rs) => {
    const got = rs.map((r, i) => ({ r, who: rs.length < 2 ? "이 제품" : full(rs[0]) === full(rs[1]) ? "두 제품" : i ? "오른손 제품" : "왼손 제품", s: saysFor(r)[0] })).filter((x) => x.r.tail && NOS[x.r.no]?.members.length);
    return got.filter((x, i) => got.findIndex((y) => full(y.r) === full(x.r)) === i).map(({ who, s }) => {
      if (!s) return el("p", "small", say("nosay", { who }));
      const q = quote(s); if (who.startsWith("오른손")) q.classList.add("right"); q.prepend(el("p", "small", say("mine", { who }))); return q;
    });
  };
  /** 앞 11자리만 알 때: 그 번호에 올라 있는 제품 가운데 AI가 권한 것을 상표별로. */
  const near = (...rs) => rs.filter((r, i) => !r.tail && rs.findIndex((x) => x.no === r.no && !x.tail) === i && saysFor(r).length).map((r) => {
    const box = el("div", "near"); box.append(el("p", "small", say("near", { no: r.no, ro: "036".includes(r.no.at(-1)) ? "으로" : "로" })));
    for (const name of new Set(saysFor(r).map((s) => s.name))) box.append(el("b", "", name), ...saysFor(r).filter((s) => s.name === name).map(quote));
    return box;
  });

  /* 수첩에서 같은 쌍 찾기 */
  let joined = null; // 뒤 번호 없이 적어 둔 쌍 가운데 이번 쌍이라고 고른 것: {id, a, b}(왼손과 오른손이 그 쌍의 어느 쪽인지)
  let touched = false; // 맞댄 뒤 번호 칸에 손을 댔는가
  const other = (s) => (s === "a" ? "b" : "a");
  const hand = (s) => ({ ...last[s], typed: F["n" + s].value.trim() });
  const needName = (s) => byName(last[s], last[other(s)]);
  const nameless = () => ["a", "b"].find((s) => needName(s) && !hand(s).typed);
  const saved = () => {
    if (!last || nameless()) return undefined;
    const all = Store.read().pairs, id = idOf(hand("a"), hand("b"));
    return all.find((p) => idOf(p.a, p.b) === id) || (joined && all.find((p) => idOf(p.a, p.b) === joined.id));
  };
  const side = (p, s) => (joined && idOf(p.a, p.b) === joined.id ? joined[s] : keyOf(p.a, p.b) === keyOf(hand(s), hand(other(s))) ? "a" : "b"); // 그때 왼손이 지금 오른손일 수 있다
  /** 번호만으로 가릴 수 없는 쌍이면, 같은 번호로(또는 뒤 번호 없이) 적어 둔 것들을 보여 주고 고르게 한다. */
  const which = () => {
    const box = $("#which"), weak = needName("a") || needName("b");
    const fits = (x, s) => x.no === last[s].no && (x.tail === last[s].tail || !x.tail);
    const list = saved() ? [] : Store.read().pairs.map((p) => {
      const turn = (l, r) => fits(p[l], "a") && fits(p[r], "b") && { p, a: l, b: r, less: p[l].tail !== last.a.tail || p[r].tail !== last.b.tail };
      return turn("a", "b") || turn("b", "a");
    }).filter((x) => x && (x.less || weak)).slice(0, 8);
    box.hidden = !list.length;
    box.replaceChildren(el("span", "", say(list.some((x) => x.less) ? "less" : "which")), ...list.map(({ p, a, b, less }) => {
      const l = p[a], r = p[b], go = el("button", "ghost", `왼손 ${l.typed || l.name}, 오른손 ${r.typed || r.name}`);
      go.type = "button";
      go.addEventListener("click", () => { joined = less ? { id: idOf(p.a, p.b), a, b } : null; F.na.value = l.typed; F.nb.value = r.typed; if (F.by.value !== p.by) { F.by.value = p.by; amounts(); F.ca.value = F.cb.value = ""; } unit(); remember(); F.pa.focus(); });
      return go;
    }));
  };
  const draw = (a, b) => {
    const kind = judge(a, b), vh = el("div", "vh"), box = [vh];
    if (kind === "kin") {
      vh.append(bit("seal"));
    }
    const h = el("h3", "", TITLE[kind]); h.tabIndex = -1; vh.append(h);
    const dg = el("div", "digits"); dg.setAttribute("aria-hidden", "true");
    [["ra", a, b], ["rb", b, a]].forEach(([c, me, you]) => { const ol = el("ol", c); [...me.no].forEach((x, i) => ol.append(el("li", x === you.no[i] ? "same" : "diff", x))); dg.append(ol); });
    box.push(dg); if (picked) box.push(el("p", "small", say("byname")));
    if (a.no !== b.no) box.push(el("p", "", `앞에서 ${[...a.no].findIndex((x, i) => x !== b.no[i]) + 1}번째 자리에서 갈라졌습니다.` + (kind === "apart" ? " 한 회사가 번호를 여러 개 갖기도 합니다." : "")));
    const hf = health(a) && health(b) ? "-health" : "";
    if (kind === "kin") { const t = $(`#msgs [data-m="todo${hf}"]`).cloneNode(true); t.removeAttribute("data-m"); box.push(t); }
    else box.push(el("p", "now", say(kind === "same" ? "same" : kind === "apart" && !(known(a) && known(b)) ? "maybe" : kind + hf)));
    box.push(...mine(a, b), ...near(a, b), place(a)); if (a.no !== b.no) box.push(place(b));
    if (kind !== "apart") box.push(el("p", "honest", say("honest")));
    result.replaceChildren(...box); result.hidden = price.hidden = false; sheet.hidden = kind !== "kin"; wipePaper();
    return { h, kind };
  };
  /** 뒤로 왔을 때 다시 보이게 이 화면의 기록(history.state)에만 남긴다. 주소에는 적지 않는다. */
  const FIELDS = ["na", "pa", "ca", "nb", "pb", "cb", "by"];
  const remember = () => history.replaceState({ kin: { a: full(last.a), b: full(last.b), f: Object.fromEntries(FIELDS.map((n) => [n, F[n].value])) } }, "", location.pathname + (location.hash.startsWith("#a=") ? "" : location.hash));
  const show = (a, b, f) => {
    const { h, kind } = draw(a, b), moved = !last || full(last.a) !== full(a) || full(last.b) !== full(b);
    last = { a, b, kind };
    if (moved || (touched && (needName("a") || needName("b")))) { // 다른 쌍이면 앞 쌍의 이름과 값을 비운다. 앞 11자리뿐이면 번호가 같아도 다른 봉지일 수 있다
      price.reset(); amounts(); joined = null;
      if (f) { ["na", "nb"].forEach((n) => { F[n].value = f[n] || ""; }); }
      const p = saved(); // 수첩에 있던 이름과 단위를 채운다
      if (p) { ["a", "b"].forEach((s) => { F["n" + s].value ||= p[side(p, s)].typed; }); F.by.value = p.by; }
      if (f) FIELDS.slice().reverse().forEach((n) => { if (f[n] && (n !== "by" || PER[f[n]])) F[n].value = f[n]; });
      amounts();
    }
    touched = false;
    unit(); remember();
    $("#kept").textContent = "";
    h.focus({ preventScroll: true }); result.scrollIntoView({ block: "start", behavior: CALM ? "auto" : "smooth" });
  };
  const run = (f) => {
    const a = parse(inA.value), b = parse(inB.value);
    err(inA, a); err(inB, b); hide();
    if (a.err || b.err) {
      // 하나만 제대로 넣었으면 그 번호에 딸린 것이라도 보여 준다
      const one = !a.err && b.err === "empty" ? a : !b.err && a.err === "empty" ? b : null;
      if (one) { result.replaceChildren(el("h3", "", "이 번호는 여기입니다"), ...mine(one), ...near(one), place(one)); result.hidden = false; }
      (a.err ? inA : inB).focus();
      return;
    }
    show(a, b, f);
  };

  /* 하나에 얼마 */
  const by = () => F.by.value;
  const amounts = () => $$(".amount", price).forEach((x) => { x.textContent = by() === "개" ? "개수" : by(); });
  const UNITS = { 개: /(?:개|알|정|캡슐|포|봉지|봉|팩|묶음|스틱|링|병|매|입|ea)+$/i, g: /(?:kg|g|그램|그람|킬로)$/i, ml: /(?:ml|l|cc|밀리리터|밀리|리터)$/i };
  const kindOf = (t) => Object.keys(UNITS).find((k) => UNITS[k].test(t)); // 숫자 뒤에 적힌 단위가 무엇을 세는 말인가
  const text = (n) => wide(F[n].value).replace(/[,\s]/g, "");
  const num = (n) => { const t = text(n).replace(n[0] === "p" ? /^[₩\\]|원$/g : by() === "g" ? /(?:g|그램|그람)$/i : by() === "ml" ? /(?:ml|cc|밀리리터|밀리)$/i : UNITS.개, ""); return /^\d*\.?\d+$/.test(t) ? parseFloat(t) : NaN; };
  const mixed = () => ["ca", "cb"].some((n) => (kindOf(text(n)) || by()) !== by());
  const unit = () => {
    const v = {}, out = $("#unit"), was = $("#was"), p = saved();
    which();
    $("#over").textContent = p ? say(![p.a, p.b].some((x) => x.unit) ? "overblank" : [p.a, p.b].some((x) => x.unit && x.day === today()) ? "overday" : "over", { day: [p.a, p.b].filter((x) => x.unit).map((x) => x.day).sort().at(-1) }) : nameless() ? say("needname") : "";
    ["a", "b"].forEach((s) => { const p = num("p" + s), c = num("c" + s); if (p > 0 && c > 0) v[s] = p / c; });
    const bad = ["pa", "ca", "pb", "cb"].some((n) => F[n].value.trim() && !(num(n) > 0));
    if (mixed()) { out.textContent = say("mixed", { by: by() }); return { bad: true }; } // 한쪽은 g, 한쪽은 개수면 견주지 않는다
    if (bad) { out.textContent = say("price"); return { bad: true }; }
    out.textContent = v.a && v.b
      ? `${PER[by()]} 왼손 ${won(v.a)}, 오른손 ${won(v.b)}. ` + (won(v.a) === won(v.b) ? "같은 값입니다." : `${v.a < v.b ? "왼손" : "오른손"} 쪽이 ${gap(v.a, v.b)} 쌉니다.`) : "";
    const rows = !p ? [] : ["a", "b"].map((s) => {
      const x = p[side(p, s)], then = x.day === today() ? x.was : x, now = v[s];
      if (!then?.unit || then.by !== by()) return ""; // 같은 단위로 적었을 때만 견준다
      return `${s === "a" ? "왼손" : "오른손"}: 지난번(${then.day}) ${PER[by()]} ${won(then.unit)}.` + (now ? ` 오늘 ${won(now)}, ` + (won(now) === won(then.unit) ? "그대로입니다." : `${gap(now, then.unit)} ${now > then.unit ? "올랐습니다" : "내렸습니다"}.`) : "");
    }).filter(Boolean);
    was.replaceChildren(...rows.map((x) => el("span", "", x))); was.hidden = !rows.length;
    return v;
  };
  price.addEventListener("input", (e) => {
    if (e.target.name === "by") { amounts(); ["ca", "cb"].forEach((n) => { F[n].value = ""; }); }
    $("#kept").textContent = "";
    unit(); remember();
  });
  price.addEventListener("submit", (e) => e.preventDefault());
  /** 적거나 보낼 이름: 적은 이름, 수첩의 이름, 뒤 번호까지 맞는 등록 이름이나 AI가 말한 제품. 모르면 어느 손인지만 적는다. */
  const label = (s) => {
    const r = last[s], p = saved();
    return hand(s).typed || (p && p[side(p, s)].typed) || (r.tail && NOS[r.no]?.regs[r.tail]?.[1]) || regName(r) || (s === "a" ? "왼손 제품" : "오른손 제품");
  };
  $("#keep").addEventListener("click", () => {
    const v = unit(), book = Store.read();
    if (v.bad) { $("#kept").textContent = say("fix"); (["pa", "ca", "pb", "cb"].map((n) => F[n]).find((x) => x.value.trim() && !(num(x.name) > 0)) || F.pa).focus(); return; }
    const stop = (m, box) => { $("#kept").textContent = say(m); box.focus(); };
    for (const s of ["a", "b"]) { // 값과 양 가운데 하나만 넣었으면 적은 척하지 않는다
      const lack = F["p" + s].value.trim() ? !F["c" + s].value.trim() && "c" : F["c" + s].value.trim() && "p";
      if (lack) { $("#kept").textContent = say("half", { side: s === "a" ? "왼손" : "오른손", what: lack === "p" ? "값이" : by() === "개" ? "개수가" : `${by()} 칸이` }); F[lack + s].focus(); return; }
    }
    if (nameless()) return stop("name", F["n" + nameless()]); // 번호만으로는 어느 봉지인지 모른다
    if (keyOf(hand("a"), hand("b")) === keyOf(hand("b"), hand("a"))) return stop("samename", F.nb);
    const old = saved(), day = today();
    if (!old && book.pairs.length >= 100) return stop("full", $("#keep"));
    const one = (s) => {
      const o = old?.[side(old, s)], { unit, by: per, day: then, was } = o || { unit: 0, by: by(), day: "", was: null }, x = { ...hand(s), typed: hand(s).typed || o?.typed || "", name: label(s) };
      if (!v[s]) return { ...x, unit, by: per, day: then, was }; // 비워 두면 적어 둔 값을 그대로 둔다
      return { ...x, unit: v[s], by: by(), day, was: unit && then !== day ? { unit, by: per, day: then } : was }; // 같은 날 고쳐 적으면 지난번은 그대로 둔다
    };
    const now = { a: one("a"), b: one("b"), kind: last.kind, by: v.a || v.b || !old ? by() : old.by, day: v.a || v.b || !old ? day : old.day };
    book.pairs = [now, ...book.pairs.filter((p) => !old || idOf(p.a, p.b) !== idOf(old.a, old.b))];
    book.seen = WEEK;
    [now.a.no, now.b.no].forEach((no) => { if (names(no).length && !book.kin[no]) book.kin[no] = names(no); });
    if (!Store.write(book)) return;
    const k = $("#kept"), link = el("a", "", "수첩 열기"); link.href = BASE + "/note/";
    joined = null;
    const left = old && ["a", "b"].filter((s) => !v[s] && old[side(old, s)].unit).length;
    unit();
    k.replaceChildren(!old ? "수첩에 적었습니다. " : left === 2 || (left && !v.a && !v.b) ? "값을 비워 두어 적어 둔 값을 그대로 두었습니다. " : left ? "수첩의 값을 새로 적었습니다. 비워 둔 쪽은 적어 둔 값을 그대로 두었습니다. " : "수첩의 값을 새로 적었습니다. ", link);
  });
  $("#share").addEventListener("click", () => {
    const link = `${location.origin}${BASE}/check/#a=${full(last.a)}&b=${full(last.b)}`, v = unit();
    send(`${label("a")}, ${label("b")}: ${TITLE[last.kind]}. ${v.bad ? "" : $("#unit").textContent}`.trim(), link, $("#kept"));
  });

  form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  form.addEventListener("input", (e) => { touched = true; picked = false; live(); hide(); if ($("#err-" + e.target.dataset.side).textContent) err(e.target, null); }); // 번호를 고치면 앞 결과를 거둔다
  $$("[data-ex]").forEach((x) => x.addEventListener("click", () => { [inA.value, inB.value] = x.dataset.ex.split(" "); live(); run(); }));
  /** 다른 쪽에서 건네받은 번호(# 뒤)나, 뒤로 왔을 때 이 화면에 남겨 둔 것을 다시 편다. */
  const open = () => {
    const h = location.hash.startsWith("#a=") && new URLSearchParams(location.hash.slice(1));
    const go = h ? { a: h.get("a"), b: h.get("b"), f: { na: h.get("na"), nb: h.get("nb") } } : history.state?.kin;
    if (go?.a) { inA.value = String(go.a).slice(0, 40); inB.value = String(go.b || "").slice(0, 40); touched = true; }
    live();
    if (go?.b) run(go.f); else if (go?.a) { hide(); inB.focus(); }
  };
  open();
  form.querySelectorAll("button").forEach((x) => { x.disabled = false; }); $("#wait").hidden = true;
  // 같은 쪽 안에서 뒤로, 앞으로 갔을 때: 그 기록에 남겨 둔 쌍을 편다. 아무것도 맞대지 않았던 기록이면 비운다
  addEventListener("popstate", (e) => {
    if (location.hash.startsWith("#a=")) return; // 아래 hashchange가 편다
    if (e.state?.kin) open(); else if (!location.hash) { inA.value = inB.value = ""; last = null; live(); hide(); err(inA, null); err(inB, null); }
  });
  addEventListener("hashchange", () => { if (location.hash.startsWith("#a=")) open(); });
  // 등록 제품 이름은 뒤에서 받는다. 늦거나 못 받아도 맞대기, 값, 적기는 이미 된다. 못 받으면 까닭과 [다시 불러오기]를 보인다
  const fail = $("#regs-fail"), again = $("#regs-again");
  const load = () => fetch(BASE + "/assets/regs.json", { signal: AbortSignal.timeout?.(15000) }).then((r) => (r.ok ? r.json().catch(() => Promise.reject("broken")) : Promise.reject(r.status))).then((x) => {
    if (!x?.makers || !x?.items) return Promise.reject("broken");
    REGS = x; fail.hidden = true;
    if (last && !result.hidden && !price.hidden) { const held = result.contains(document.activeElement), { h, kind } = draw(last.a, last.b); last.kind = kind; if (held) h.focus({ preventScroll: true }); }
  }).catch((why) => {
    $("#regs-why").textContent = typeof why === "number" ? say("regs-http", { n: why }) : say(why === "broken" ? "regs-broken" : "regs-net");
    fail.hidden = false;
  }).finally(() => { again.disabled = false; });
  again.addEventListener("click", () => { again.disabled = true; load(); });
  load();

  /* 상표로 찾아보기 */
  const word = $("#brand");
  if (!word) return;
  const flat = (x) => wide(x).toLowerCase().replace(/\s/g, ""), puts = $$("#brand-list .put"), none = $("#brand-none"), told = $("#brand-told"), list = $("#brand-list");
  const sift = () => {
    const w = flat(word.value);
    puts.forEach((x) => { x.parentNode.hidden = !flat(x.dataset.name).includes(w); });
    $$("li", list).forEach((x) => { x.hidden = !$("div:not([hidden])", x); });
    const found = puts.some((x) => !x.parentNode.hidden);
    none.hidden = found; none.textContent = found ? "" : say("nobrand", { word: word.value.trim() });
    list.open = (!!w && found) || innerWidth >= 1024;
  };
  sift();
  word.addEventListener("input", sift);
  $$("[data-word]").forEach((x) => x.addEventListener("click", () => { word.value = x.dataset.word; sift(); }));
  list.addEventListener("click", (e) => { // 왼손부터 채우고, 둘이 차면 바로 맞댄다. 이미 둘이 차 있으면 새로 고르는 것이다
    const a = e.target.closest(".put");
    if (!a) return;
    e.preventDefault();
    if (inA.value && inB.value) { inA.value = inB.value = ""; }
    const left = !inA.value, box = left ? inA : inB; box.value = a.dataset.no; touched = true; live(); hide(); err(inA, null); err(inB, null);
    const both = inA.value && inB.value;
    told.textContent = say("picked", { side: left ? "왼손" : "오른손", name: a.dataset.name.replace(/^(.+) \1/, "$1"), next: both ? "" : `이제 ${left ? "오른손" : "왼손"} 제품을 고르세요.` }); told.hidden = false;
    word.value = ""; sift();
    if (both) { picked = true; run(); } else { word.focus({ preventScroll: true }); $("#byname").scrollIntoView({ block: "start", behavior: CALM ? "auto" : "smooth" }); }
  });
}

if (form) checker();

async function send(text, link, out) {
  try {
    if (navigator.share) { await navigator.share({ text, url: link }); return; }
    await navigator.clipboard.writeText(`${text}\n${link}`);
    out.textContent = "결과와 주소를 복사했습니다. 대화창에 붙여 넣으세요.";
  } catch (e) {
    if (e.name !== "AbortError") out.textContent = `복사가 막혀 있습니다. 이 주소를 길게 눌러 복사하세요: ${link}`;
  }
}

/* ── 형제 수첩 */
function book() {
  const box = $("#book"), v = Store.read(), rows = changes(v), kept = Object.entries(v.watch).filter(([s]) => KIN.pairs[s]);
  $("#changes").hidden = !rows.length;
  if (rows.length) {
    const ok = el("button", "ghost", "확인함"); ok.type = "button";
    ok.addEventListener("click", () => {
      const w = Store.read(); w.seen = WEEK;
      for (const s in w.watch) if (KIN.pairs[s]) w.watch[s] = { week: WEEK, both: KIN.pairs[s].both };
      for (const no in w.kin) if (NOS[no]) w.kin[no] = names(no);
      if (Store.write(w)) book();
    });
    $("#changes").replaceChildren(el("b", "", "지난번 이후 달라진 것"), changeList(rows), ok);
  }
  $("#watching").replaceChildren(...(kept.length ? [el("h2", "", "담아 둔 쌍"), ...kept.map(([s]) => {
    const p = KIN.pairs[s], m = el("div", "kept"), a = el("a", "", p.name), del = el("button", "link", "빼기");
    a.href = `${BASE}/pair/${encodeURIComponent(s)}/`; del.type = "button"; del.setAttribute("aria-label", `${p.name} 빼기`);
    del.addEventListener("click", () => { const w = Store.read(); delete w.watch[s]; if (Store.write(w)) book(); });
    m.append(a, el("span", "small", `함께 권한 답 지금까지 ${p.both}편, 이번 주 ${p.now}편`), askLinks(p.qs), del);
    return m;
  })] : []));
  $("#wipe").hidden = !v.pairs.length && !kept.length;
  $("#demo").hidden = !!(v.pairs.length || kept.length); document.body.classList.toggle("noted", !!v.pairs.length);
  if (!v.pairs.length) return;
  box.replaceChildren(...v.pairs.map((p, i) => {
    const m = el("article", "memo entry"), top = el("header");
    top.append(el("h2", "", `${p.a.name}, ${p.b.name}`));
    if (p.kind === "kin") { const s = bit("seal"); s.setAttribute("class", "mini"); top.append(s); }
    m.append(top, el("p", "small", `${KINDS[p.kind] || ""}. ${p.day}`), el("p", "small", `번호 ${full(p.a)}, ${full(p.b)}`));
    const paid = [["a", p.a], ["b", p.b]].filter(([, x]) => x.unit);
    if (paid.length) {
      const t = el("table"), head = el("tr"), rows = el("tbody"), th = el("thead");
      head.append(...["제품", "지난번", "적은 값"].map((x) => el("th", "", x))); th.append(head); t.append(th, rows);
      paid.forEach(([s, x]) => {
        const tr = el("tr"), name = el("th", "", x.name), was = el("td"), now = el("td");
        name.scope = "row"; name.prepend(el("i", "dot " + s));
        if (x.was) was.append(el("span", "", `${PER[x.was.by]} ${won(x.was.unit)}`), el("span", "", x.was.day)); else was.append("없음");
        now.append(el("span", "", PER[x.by]), el("b", "", won(x.unit)));
        if (x.day !== p.day) now.append(el("span", "", `${x.day}에 적은 값`));
        if (x.was && x.was.by === x.by && won(x.unit) !== won(x.was.unit)) now.append(el("span", x.unit > x.was.unit ? "up" : "down", `${gap(x.unit, x.was.unit)} ${x.unit > x.was.unit ? "올랐습니다" : "내렸습니다"}`)); // 같은 단위로 적었을 때만
        tr.append(name, was, now); rows.append(tr);
      });
      m.append(t);
    }
    for (const no of new Set([p.a.no, p.b.no])) {
      if (!NOS[no]?.members.length) continue;
      const kin = el("p", "small", `${no}에 올라 있는 AI 추천 제품: `);
      NOS[no].members.forEach((y) => kin.append(brandLink(y), " ")); m.append(kin);
    }
    const row = el("p", "row"), go = el("a", "", "다시 맞대고 새 값 적기"), del = el("button", "link", "이 쌍 지우기");
    go.href = toCheck(p);
    del.type = "button"; del.setAttribute("aria-label", `${p.a.name}, ${p.b.name} 지우기`);
    del.addEventListener("click", () => { const w = Store.read(); w.pairs.splice(i, 1); if (Store.write(w)) w.pairs.length ? book() : location.reload(); });
    row.append(go, del); m.append(row);
    return m;
  }));
  $("#book-share").hidden = false;
}
if ($("#book")) {
  book();
  $("#wipe-ask").addEventListener("click", () => { $("#wipe-sure").hidden = false; $("#wipe-no").focus(); });
  $("#wipe-no").addEventListener("click", () => { $("#wipe-sure").hidden = true; $("#wipe-ask").focus(); });
  $("#wipe-yes").addEventListener("click", () => { try { localStorage.removeItem(KEY); } catch { /* 막혀 있으면 지울 것도 없다 */ } location.reload(); });
  $("#book-share").addEventListener("click", (e) => send(Store.read().pairs.slice(0, 10).map((p) => `${p.a.name}, ${p.b.name}: ${KINDS[p.kind]}`).join("\n"), `${location.origin}${BASE}/check/`, e.target));
}

/* ── 다시 온 사람: 첫 화면 맨 위 한 줄에서 달라진 것과 지난 값을 알린다. 맞대기 단추가 화면 밖으로 밀리지 않게 자세한 것은 접어 둔다 */
if ($("#again")) {
  const v = Store.read(), rows = changes(v), box = $("#again"), p = v.pairs[0], fresh = v.seen && v.seen < WEEK;
  if (rows.length || p) {
    const more = el("details"), a = el("a", "", "수첩 열기"), now = p?.day === today();
    a.href = BASE + "/note/";
    const moved = p && [p.a, p.b].find((x) => x.was && x.was.by === x.by && won(x.unit) !== won(x.was.unit)); // 지난번보다 오르내린 것
    const diff = moved && `지난번보다 ${gap(moved.unit, moved.was.unit)} ${moved.unit > moved.was.unit ? "올랐습니다" : "내렸습니다"}`;
    more.append(el("summary", "", rows.length ? `달라진 것 ${rows.length}가지` : fresh ? "새 측정 주가 들어왔습니다" : diff ? diff : p.a.unit || p.b.unit ? (now ? "오늘 적은 값" : "지난 장날 값") : "지난번에 맞댄 둘"));
    if (rows.length) more.append(changeList(rows));
    if (p) {
      const said = [p.a, p.b].map((x) => x.name + (x.unit ? `: ${PER[x.by]} ${won(x.unit)}` : "")).join(", ");
      more.append(el("p", "", `${now ? "오늘" : `지난 장날(${p.day})`} ${p.a.unit || p.b.unit ? "적은 값" : "맞댄 둘"}. ${said}${diff ? `. ${moved.name}: ${diff}` : ""}`));
    }
    more.append(a); box.append(more);
    if (p) { const go = el("a", "btn", "오늘 값 넣기"); go.href = toCheck(p); box.append(go); }
    box.hidden = false; document.body.classList.add("been");
  }
}

/* ── 직접 찍은 사진 크게 보기 */
{
  const look = $("#look"), links = $$("[data-look]");
  if (look?.showModal) {
    let at = 0;
    const show = (i) => { at = (i + links.length) % links.length; $(".page", look).replaceChildren($(`template[data-look-for="${at}"]`).content.cloneNode(true)); look.scrollTop = 0; };
    links.forEach((a, i) => a.addEventListener("click", (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); show(i); look.showModal(); $("h2", look).focus({ preventScroll: true }); }));
    look.addEventListener("click", (e) => { if (e.target === look || e.target.closest(".shut")) look.close(); else { const b = e.target.closest("[data-step]"); if (b) show(at + +b.dataset.step); } });
    look.addEventListener("close", () => links[at].focus({ preventScroll: true }));
  }
}
/* 머리의 이번 주 줄은 바깥을 누르거나 Esc를 누르면 접힌다 */
{
  const bar = $(".weekbar");
  if (bar) { addEventListener("click", (e) => { if (bar.open && (!bar.contains(e.target) || e.target.closest('a[href^="#"]'))) bar.open = false; }); addEventListener("keydown", (e) => { if (e.key === "Escape" && bar.open) { bar.open = false; $("summary", bar).focus(); } }); }
}

/* ── 상태 띠와 오프라인 */
/* 새 주는 일요일에 나오고 이 사이트는 월·화에 받는다. 열흘이 넘도록 새 주가 없으면 받지 못한 것이다 */
{
  const days = (Date.now() - Date.parse(WEEK)) / 864e5, w = $("#old-week");
  if (days >= 10) { w.textContent = w.textContent.replace("{n}", Math.floor(days / 7)); w.hidden = false; }
}
const net = () => { $("#offline").hidden = navigator.onLine; };
addEventListener("online", net); addEventListener("offline", net); net();
if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register(BASE + "/sw.js").catch(() => { /* 못 켜도 화면은 그대로 된다 */ });
/* 인터넷이 느려 보관본이 나온 쪽이면 그렇다고 알린다. 서비스 워커에게 물어본다 */
if (navigator.serviceWorker?.controller && navigator.onLine) {
  navigator.serviceWorker.addEventListener("message", (e) => { if (e.data === "kept") $("#kept-copy").hidden = false; });
  navigator.serviceWorker.startMessages();
  navigator.serviceWorker.controller.postMessage(location.pathname);
}
