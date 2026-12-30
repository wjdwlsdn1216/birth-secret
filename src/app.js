/* 출생의 비밀. 라이브러리 없음. 적은 것은 이 브라우저(localStorage)에만 남고 어디로도 보내지 않는다. */
"use strict";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const BASE = document.body.dataset.base, WEEK = document.body.dataset.week;
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.append(...String(text).split(/(\d{4}-\d\d-\d\d)/).map((x, i) => { if (!(i % 2)) return x; const t = document.createElement("time"); t.textContent = x; return t; })); return n; }; // 날짜는 줄 끝에서 갈라지지 않게 묶는다
/** 쪽마다 들어 있는 그림(도장, 아이콘)을 하나 베껴 온다. */
const bit = (c) => $("#bits").content.querySelector("." + c).cloneNode(true);
/** 맨 위의 상태 띠. 첫 HTML에는 없고, 알릴 일이 생겼을 때 만든다. 자리의 차례는 TELL에 적힌 차례다. */
const TELL = {
  "store-warning": () => "이 브라우저는 저장이 막혀 있거나 자리가 없습니다. 맞대기는 그대로 되지만 수첩에는 남지 않습니다.",
  "old-week": (weeks) => `자료가 ${weeks}주 전 것입니다. 새 측정을 받지 못해 ${WEEK} 측정 주의 자료를 그대로 보입니다. 맞대기와 수첩은 그대로 됩니다.`,
  offline: () => "지금은 인터넷이 끊겨 있습니다. 전에 받아 둔 화면으로 맞대기는 그대로 됩니다.",
  "kept-copy": () => "인터넷이 느려 전에 받아 둔 화면을 먼저 보입니다. 연결이 나아진 뒤 다시 열면 새 화면이 나옵니다.",
};
function tell(id, on = true, value) {
  $("#" + id)?.remove();
  if (!on) return null;
  const p = el("p", "banner"), ids = Object.keys(TELL); p.id = id; p.setAttribute("role", "status");
  $(".tell").insertBefore(p, ids.slice(ids.indexOf(id) + 1).map((x) => $("#" + x)).find(Boolean) || null);
  p.append(...el("p", "", TELL[id](value)).childNodes); // 읽어 주는 기기가 알아채게 빈 칸을 먼저 놓고 글을 넣는다
  return p;
}
const CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;

const KINDS = { same: "같은 제품", kin: "형제", cousin: "사촌", apart: "다른 곳" };
const PER = { 개: "하나에", g: "100g에", ml: "100ml에", 일: "하루에" };
const shown = (x) => (x < 1 ? +x.toPrecision(2) : x < 100 ? Math.round(x * 10) / 10 : Math.round(x)); // 화면에 보이는 만큼만 남긴 값
const many = (by) => (by === "ml" || by === "g" ? 100 : 1); // 음료는 100ml, 먹을거리는 100g 값으로 보인다. 적어 두는 값은 1ml, 1g의 값 그대로다
const won = (x, by) => (x ? shown(x * many(by)).toLocaleString("ko", { maximumFractionDigits: 6 }) + "원" : "");
const gap = (a, b, by) => (+Math.abs(shown(a * many(by)) - shown(b * many(by))).toPrecision(9)).toLocaleString("ko", { maximumFractionDigits: 6 }) + "원"; // 보이는 두 값을 빼면 그대로 나오게
const today = () => new Date().toLocaleDateString("sv");

/* ── 값과 양 읽기, 어느 쪽이 얼마 싼지, 그래서 무엇을 고를지. 첫 화면과 맞대기 화면이 함께 쓴다 */
const wide = (raw) => raw.normalize("NFKC"); // 전각 숫자와 글자를 보통 것으로
const UNITS = { 개: /(?:개|알|정|캡슐|포|봉지|봉|팩|묶음|스틱|링|병|매|입|ea)+$/i, g: /(?:kg|g|그램|그람|킬로)$/i, ml: /(?:ml|l|cc|밀리리터|밀리|리터)$/i, 일: /(?:일치|일분|일)$/ };
const STRIP = { ...UNITS, g: /(?:g|그램|그람)$/i, ml: /(?:ml|cc|밀리리터|밀리)$/i }; // kg과 L는 1000배라 떼지 않고 되묻는다
const COUNT = { 개: "개수", 일: "며칠 치" };
const flatNum = (raw) => wide(raw).replace(/[,\s]/g, "");
const kindOf = (raw) => Object.keys(UNITS).find((k) => UNITS[k].test(flatNum(raw))); // 숫자 뒤에 적힌 단위가 무엇을 세는 말인가
const toNum = (raw, by) => { const t = flatNum(raw).replace(by ? STRIP[by] : /^[₩\\]|원$/g, ""); return /^\d*\.?\d+$/.test(t) ? parseFloat(t) : NaN; };
/** 칸 넷(pa, ca, pb, cb)의 글에서 하나에 얼마인지 센다. text는 화면에 적을 답, cheap은 싼 쪽(a, b, 같으면 same). 값만 있으면 포장값만 견준다. */
function tally(raw, by, who) {
  if (["ca", "cb"].some((n) => (kindOf(raw[n]) || by) !== by)) return { bad: "mixed", text: "" };
  if (["pa", "ca", "pb", "cb"].some((n) => raw[n].trim() && !(toNum(raw[n], n[0] === "c" && by) > 0))) return { bad: "price", text: "" };
  const v = { text: "", cheap: "" }, p = { a: toNum(raw.pa), b: toNum(raw.pb) };
  for (const s of ["a", "b"]) { const c = toNum(raw["c" + s], by); if (p[s] > 0 && c > 0) v[s] = p[s] / c; }
  const less = (x, per) => `${x.a < x.b ? who.a : who.b} 쪽이 ${gap(x.a, x.b, per)} 쌉니다.`;
  if (v.a && v.b) {
    v.cheap = won(v.a, by) === won(v.b, by) ? "same" : v.a < v.b ? "a" : "b"; v.gap = gap(v.a, v.b, by);
    v.text = `${PER[by]} ${who.a} ${won(v.a, by)}, ${who.b} ${won(v.b, by)}. ` + (v.cheap === "same" ? "같은 값입니다." : less(v, by));
  } else if (p.a > 0 && p.b > 0) v.text = `포장값은 ${won(p.a) === won(p.b) ? "같습니다." : less(p)} ${COUNT[by] || by} 칸까지 넣으면 ${PER[by]} 얼마인지 나옵니다.`;
  return v;
}
const FRONT = { food: "원재료명 앞쪽이", health: "기능성분의 하루 양이", cosmetic: "전성분 앞쪽이" };
/** 그래서 무엇을 고를지 한 문장. 사이(kind), 견준 답(like: yes, no, 빈 값), 싼 쪽에 따라 다르다. 품질을 말하지 않고 넣은 것만 가지고 말한다. */
function decide({ kind, front, like, v, who, by }) {
  const cheap = v.cheap === "same" ? "" : who[v.cheap], tie = v.cheap === "same", what = FRONT[front] || FRONT.food;
  if (kind === "same") return cheap ? `같은 제품이니 ${cheap} 쪽을 고르고, 소비기한만 한 번 보세요.` : tie ? "같은 제품이고 값도 같습니다. 소비기한이 더 남은 쪽을 고르세요." : "";
  if (kind === "maybe") return like === "yes" ? `회사가 같습니다. 원재료명 앞쪽까지 비슷하면 ${cheap ? `${cheap} 쪽을` : "싼 쪽을"} 고르세요.` : like === "no" ? "회사도 다릅니다. 원재료를 먼저 보고, 비슷할 때만 값으로 고르세요." : cheap ? "값은 나왔습니다. 제조업소 이름도 견줘 위에서 눌러 주세요." : "";
  const near = { kin: "같은 곳에 올라 있고", cousin: "회사가 같고", apart: "만든 곳은 달라도" }[kind];
  if (like === "yes") return `${near} ${what} 비슷합니다. ${cheap ? `${cheap} 쪽을 고르면 됩니다.` : tie ? "값도 같으니 소비기한이 더 남은 쪽을 고르세요." : "이제 값을 넣으면 고를 쪽이 나옵니다."}`;
  if (like === "no") return `${what} 다릅니다. ${cheap ? `${PER[by]} ${v.gap} 더 낼 만한지 보고 ` : "값보다 "}${front === "health" ? "필요한 양에" : front === "cosmetic" ? "차단 지수와 바르는 느낌에" : "입맛에"} 맞는 쪽을 고르세요.`;
  return cheap ? `${what} 비슷하면 ${cheap} 쪽입니다. 견준 답을 위에서 눌러 주세요.` : "";
}
/** 수첩에 남길 말: 견준 답. */
const likeText = (front, like) => (!like ? "" : front === "firm" ? `제조업소 이름이 ${like === "yes" ? "같음" : "다름"}` : `${FRONT[front]} ${like === "yes" ? "비슷함" : "다름"}`);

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
        return { a, b, said: typeof p.said === "string" ? p.said : "", kind: KINDS[p.kind] ? p.kind : "", by: PER[p.by] ? p.by : "개", day: typeof p.day === "string" ? p.day : "" };
      });
      return { ...obj(v), pairs, seen: typeof v?.seen === "string" ? v.seen : "", last: typeof v?.last === "string" ? v.last : "", watch: some(v?.watch, (w) => w && typeof w.week === "string" && Number.isFinite(w.both)), kin: some(v?.kin, Array.isArray) };
    } catch { return { pairs: [], seen: "", last: "", watch: {}, kin: {} }; }
  },
  write(v, quiet) {
    try { localStorage.setItem(KEY, JSON.stringify(v)); return true; }
    catch { if (quiet) return false; tell("store-warning").scrollIntoView({ block: "nearest" }); return false; }
  },
};

/* ── 비춰서 찾은 집(/scan/). 받은 자료째 남겨 끊겨도 다시 열고, 수첩에서도 읽는다. 담은 것(pin)에는 그때의 주와 AI가 권한 제품 이름을 함께 적는다 */
const FINDS = "kin:scan";
const Finds = {
  read() {
    try {
      const v = JSON.parse(localStorage.getItem(FINDS) || "[]"), row = (r) => r && /^\d{11}$/.test(r.h) && typeof r.tail === "string" && typeof r.home?.n === "string" && Array.isArray(r.home.i);
      return (Array.isArray(v) ? v : []).filter((x) => x?.k === 2 && Array.isArray(x.nos) && x.nos.length && x.nos.every((n) => /^\d{11,16}$/.test(n)) && Array.isArray(x.rows) && x.rows.length && x.rows.every(row))
        .map((x) => ({ ...x, pin: x.pin && typeof x.pin === "object" && Array.isArray(x.pin.names) && typeof x.pin.week === "string" ? x.pin : null }));
    } catch { return []; }
  },
  write(list) {
    const pinned = list.filter((x) => x.pin).slice(0, 60), rest = list.filter((x) => !x.pin).slice(0, 12);
    try { localStorage.setItem(FINDS, JSON.stringify(list.filter((x) => pinned.includes(x) || rest.includes(x)))); return true; } catch { return false; }
  },
  id: (v) => v.nos.join(","),
  put(v) { const list = this.read(), old = list.find((x) => this.id(x) === this.id(v)); if (old && v.pin === undefined) v.pin = old.pin; if (old && v.pay === undefined) v.pay = old.pay; return this.write([v, ...list.filter((x) => x !== old)]); },
  /** 그 기록의 업소들에 등록된, AI가 권한 제품. 두 업소에 함께 있는 것은 한 번만. */
  ai(v) { const seen = new Set(); return v.rows.flatMap((r) => (r.home.m || []).map((m) => ({ m, r }))).filter(({ m }) => !m.s.some(([s]) => seen.has(s)) && m.s.forEach(([s]) => seen.add(s)) === undefined); },
  /** 제목은 만든 집이다. 제품 이름(item)은 어느 포장에서 찾았는지 알아보는 데 쓴다. */
  call: (v, r) => (v.rows.some((x) => x.h !== r.h && x.home.n === r.home.n) ? `${r.home.n}(${r.h})` : r.home.n), homes(v) { return [...new Set(v.rows.map((r) => this.call(v, r)))]; }, // 이름이 같은 두 업소는 번호 앞 11자리로 가른다
  title(v) { return this.homes(v).join(", "); },
  item: (v) => [...new Set(v.rows.map((r) => r.name).filter(Boolean))].join(", ") || v.bar?.name || "",
  full(v) { return [this.title(v), this.item(v)].filter(Boolean).join(", "); },
  href: (v) => `${BASE}/scan/#no=${v.nos.join(",")}`,
};

/* ── 적어 둔 쌍 가리기: 뒤 번호가 있으면 번호가 곧 그 제품이다. 뒤 번호가 없거나 두 번호가 똑같으면 적은 이름까지 같아야 같은 제품으로 본다 */
function full(x) { return x.no + (x.tail && "-" + x.tail); }
const byName = (x, y) => !x.tail || full(x) === full(y);
const keyOf = (x, y) => full(x) + (byName(x, y) ? "~" + wide(x.typed).replace(/\s/g, "").toLowerCase() : "");
const idOf = (a, b) => [keyOf(a, b), keyOf(b, a)].sort().join("|");
/** 맞대기 화면으로 가는 주소. 번호와 이름은 # 뒤에 두어 서버로 가지 않는다. */
const toCheck = (p) => `${BASE}/check/#${new URLSearchParams({ a: full(p.a), b: full(p.b), na: p.a.typed, nb: p.b.typed })}`;

/* ── 번호표(쪽 안에 들어 있다)와, 지난번에 본 뒤로 달라진 것 */
const KIN = $("#kin") ? JSON.parse($("#kin").textContent) : { nos: {}, pairs: {}, weeks: [] };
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
    const add = (text) => out.push({ slug, text, from: () => [askLinks(now.qs)] });
    if (now.both > was.both) add(`${now.name}: 함께 권한 답이 ${was.both}편에서 ${now.both}편이 됐습니다.`);
    else if (now.both < was.both) add(`${now.name}: 다시 세어 함께 권한 답을 ${was.both}편에서 ${now.both}편으로 고쳤습니다.`);
    else if (!now.now && now.w[KIN.weeks.indexOf(was.week)] > 0) add(`${now.name}: 새 측정 주에는 함께 불리지 않았습니다.`); // 그때도 0편이었으면 달라진 것이 아니다
  }
  for (const [no, was] of Object.entries(v.kin)) {
    const fresh = Array.isArray(was) ? names(no).filter((n) => !was.includes(n)) : [];
    if (fresh.length) out.push({ text: `${no}: 새로 찾은 이름 ${fresh.join(", ")}`, from: () => NOS[no].members.filter((m) => fresh.includes(m.name)).map(brandLink) });
  }
  return out;
}
/** 담아 두지 않은 쌍까지: 마지막으로 본 측정 주(v.seen)와 이번 주를 저장된 주별 기록으로 견준다. */
function since(v) {
  if (!v.seen || !(v.seen < WEEK)) return { rows: [], note: "" };
  const at = Math.max(0, KIN.weeks.findLastIndex((w) => w <= v.seen)), from = KIN.weeks[at], rows = [];
  for (const [slug, p] of Object.entries(KIN.pairs)) {
    const was = p.w[at], now = p.w.at(-1);
    if (v.watch[slug] || was == null || now == null || !was === !now) continue; // 담아 둔 쌍은 changes가 말하고, 그때 세지 않던 분야는 견줄 것이 없다
    rows.push({ slug, came: !!now, name: p.name.replace(", ", " × "), qs: p.qs });
  }
  return { rows, note: from === v.seen ? `마지막으로 보신 ${from} 주와 이번 ${WEEK} 주를 견줬습니다.` : `${v.seen} 주의 자료는 저장된 것이 없어 ${from} 주와 견줬습니다.` };
}
/** 본 것으로 친다. 담아 둔 쌍의 편수와 이름도 이번 주 것으로 맞춘다. */
function seenAll() {
  const w = Store.read(); w.seen = WEEK;
  for (const s in w.watch) if (KIN.pairs[s]) w.watch[s] = { ...w.watch[s], week: WEEK, both: KIN.pairs[s].both };
  for (const no in w.kin) if (NOS[no]) w.kin[no] = names(no);
  return Store.write(w);
}
/** 주별 기록 한 줄: 붉은 칸은 AI가 둘을 한 답에서 함께 권한 주, 빈 칸은 없던 주, 줄은 세지 않아 자료가 없는 주. */
function record(p) {
  const box = el("div", "record"), days = el("div", "marks days"), row = el("div", "marks"), weeks = KIN.weeks.slice(-9), w = p.w.slice(-9), word = (n) => (n == null ? "세지 않음" : n ? "함께 권함" : "없음");
  days.setAttribute("aria-hidden", "true"); row.setAttribute("role", "img"); row.setAttribute("aria-label", weeks.map((x, i) => `${x} ${word(w[i])}`).join(", "));
  weeks.forEach((x, i) => { days.append(el("span", "", `${+x.slice(5, 7)}/${+x.slice(8)}`)); row.append(el("i", w[i] == null ? "na" : w[i] ? "yes" : "off")); });
  box.append(el("p", "", p.state), days, row, recordKey(w.includes(null)), askLinks(p.qs));
  return box;
}
const recordKey = (gaps) => { const p = el("p", "small key"); for (const [c, t] of [["yes", "AI가 한 답에서 둘을 함께 권한 주"], ["off", "함께 권하지 않은 주"], ...(gaps ? [["na", "세지 않은 주"]] : [])]) { const s = el("span"), m = el("i", "marks"); m.append(el("i", c)); s.append(m, t); p.append(s, " "); } return p; };
/** 수첩의 번호 쌍이 AI가 함께 권한 형제 쌍이면 그 쌍. 앞 11자리와 두 상표가 모두 맞을 때만. */
const kinPair = ({ a, b }) => { const who = [a, b].map((x) => NOS[x.no]?.regs[x.tail]?.[1]); return a.no === b.no && who[0] && who[1] && Object.values(KIN.pairs).find((p) => p.key === a.no && (p.name === who.join(", ") || p.name === who.slice().reverse().join(", "))); };
/** 담아 둔 것은 한 줄씩, 나머지 쌍은 새로 권함과 빠짐으로 묶어 적는다. */
const changeList = (rows) => {
  const ul = el("ul");
  rows.filter((x) => x.text).forEach((x) => { const li = el("li", "", x.text); li.append(" ", ...x.from()); ul.append(li); });
  for (const [came, what] of [[true, "그때는 없었고 이번 주에는 함께 권한 쌍"], [false, "그때는 있었고 이번 주에는 빠진 쌍"]]) {
    const got = rows.filter((x) => x.came === came);
    if (!got.length) continue;
    const li = el("li"); li.append(el("b", "", `${what} ${got.length}쌍`), el("p", "", got.map((x) => x.name).join(", ")), askLinks([...new Set(got.flatMap((x) => x.qs))])); ul.append(li);
  }
  return ul;
};

/* ── 형제 확인서: 맞댄 결과를 한 장 그림으로. 이 기기 안에서 그리고 서버로 보내지 않는다 */
const INK = { bench: "#F1ECE0", paper: "#FBFAF6", white: "#FFFEFB", ink: "#1F1B16", soft: "#625A4E", line: "#DAD1C0", a: "#3F5C5A", b: "#D6B27A", seal: "#B8232F", sealbg: "#FBE9E5" };
function drawPaper({ head = "형제 확인서", key, what, maker, care, a, b }) {
  const W = 1080, H = 1440, L = 90, R = W - 90, cv = document.createElement("canvas"), c = cv.getContext("2d");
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
  c.textBaseline = "top"; c.textAlign = "left"; c.fillStyle = INK.ink; let big = 72; do title(big); while (c.measureText(head).width > R - L && (big -= 4) > 40); c.fillText(head, L, 62);
  [[a, 178, INK.a], [b, 414, INK.b]].forEach(([x, y, tone]) => { // 두 제품의 쪽지
    box(L, y, R - L, 218, INK.white, INK.line); box(L + 34, y + 36, 26, 26, x.tone || tone);
    let room = R - L - 110;
    if (x.cost) { c.fillStyle = INK.ink; sans(34, 800); c.textAlign = "right"; c.fillText(x.cost, R - 34, y + 31); room -= c.measureText(x.cost).width + 24; c.textAlign = "left"; } // 쓰는 사람이 넣은 오늘 값
    c.fillStyle = INK.ink; sans(38); write(x.name, L + 76, y + 28, room, 46, 1);
    const said = x.text ? `“${x.text}”` : "이 제품을 소개한 AI 문장은 아직 자료에 없습니다."; // 두 줄에 다 들어가지 않으면 글자를 줄여 세 줄로
    sans(33, 500); const long = c.measureText(said).width > (R - L - 68) * 1.88; if (long) sans(27, 500);
    const end = write(said, L + 34, y + (long ? 80 : 86), R - L - 68, long ? 33 : 42, long ? 3 : 2);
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
  c.fillStyle = INK.soft; sans(25, 400); const low = write("같은 곳에 올라 있다고 같은 제품은 아닙니다. 원료와 배합은 브랜드마다 다를 수 있습니다.", L, y + 10, 640, 36, 3);
  if (care) write(care, L, Math.max(low + 8, 1244), R - L, 36, 2); // 무엇을 보고 견줬는지와 확인한 날
  c.save(); c.translate(760, 975); c.rotate(-.13); c.scale(2.05, 2.05); // 화면의 도장과 같은 윤곽선
  const [edge, thin, word] = $$("path", bit("seal")).map((x) => new Path2D(x.getAttribute("d")));
  c.strokeStyle = c.fillStyle = INK.seal; c.lineJoin = "round"; c.save(); c.fillStyle = INK.paper; c.fill(edge); c.restore(); c.lineWidth = 5.5; c.stroke(edge); c.lineWidth = 1.6; c.stroke(thin); c.fill(word); c.restore();
  c.fillStyle = INK.ink; sans(27); c.fillText("출처: GenRank.com, 식품안전나라", L, 1344); c.fillStyle = INK.soft; sans(23, 400); c.fillText(`출생의 비밀. 놀이용이고 실제 증명서가 아닙니다. ${location.host}${BASE}/`, L, 1382, R - L); // 글꼴이 넓어도 가장자리를 넘지 않게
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
      img.width = 1080; img.height = 1440; img.alt = `형제 확인서. ${x.a.name}, ${x.b.name}. ${x.what} ${x.key}. 출처: GenRank.com`;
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
      const low = (wide ? $(".watch", box) : $(".todo li", box)).getBoundingClientRect().bottom - innerHeight + foot, top = (wide ? box : $(".lock .who", box)).getBoundingClientRect().top - (wide ? 0 : 46);
      if (low > 0) scrollBy({ top: Math.min(low, Math.max(top, 0)), behavior: CALM ? "auto" : "smooth" }); // 맞물린 번호, 도장, 결과, 첫 할 일이 한 화면에 오게
      $(".verdict [tabindex]", box).focus({ preventScroll: true }); // 화면 읽기 프로그램이 결과부터 읽게
    }, CALM ? 0 : p0 > .6 ? 1500 : 2300); // 뒤집히고 번호가 맞물리고 도장이 찍히는 동안에는 쪽을 움직이지 않는다
    if (navigator.vibrate && !CALM) setTimeout(() => { try { navigator.vibrate(18); } catch { /* 떨림이 없어도 된다 */ } }, box.classList.contains("quick") ? 1350 : 2150);
  };
  const back = () => { met = false; $$("details[open]", box).forEach((x) => { x.open = false; }); box.classList.add("snap"); clearTimeout(turn); box.classList.remove("met", "quick", "turning", "landed", "still"); set(0); };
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
  const cost = Buy($(".buy", box)), wipe = Paper($(".sheet", box), () => { const x = JSON.parse(box.dataset.paper), c = cost(); ["a", "b"].forEach((s) => { x[s].cost = c[s]; }); return x; });
  $(".buy", box).addEventListener("input", wipe); // 값을 고치면 앞서 만든 확인서를 거둔다
  if (location.hash === "#today" && !box.closest("#stage-box")) { // 수첩과 첫 화면의 [오늘 값 넣기]로 왔다. 이미 본 도장은 건너뛰고 값 칸부터 편다
    met = true; box.classList.add("met", "landed", "still"); set(1);
    const cell = $("[data-n=pa]", box); cell.focus({ preventScroll: true }); cell.closest("fieldset").scrollIntoView({ block: "center" });
  }
}

/* ── 쌍 담아 두기: 누르는 곳이 여럿이라도 한 가지로. 담을 때 넣어 둔 값과 견준 답도 함께 남긴다 */
function paintWatch() {
  const { watch } = Store.read();
  $$("[data-watch]").forEach((x) => { const on = !!watch[x.dataset.watch], few = "short" in x.dataset; if (!few) { x.classList.toggle("go", !on); x.classList.toggle("ghost", on); } x.textContent = on ? (few ? "빼기" : "담아 둠. 빼기") : few ? "담기" : "이 쌍 담아 두기"; if (few) x.setAttribute("aria-label", `${KIN.pairs[x.dataset.watch]?.name || ""} ${on ? "빼기" : "담아 두기"}`); });
}
const paidNow = (x, was) => ({ a: x.a, b: x.b, by: x.by, ca: x.ca, cb: x.cb, day: today(), was: was?.day && was.day !== today() ? { ...was, was: null } : was?.was || null });
/** 담아 둔 쌍에 적힌 값. 깨졌거나 없으면 null. was는 그보다 앞서 적은 값. */
const paidOf = (w) => { const good = (x) => x && x.a > 0 && x.b > 0 && PER[x.by] && typeof x.day === "string", x = w?.paid; return good(x) ? { ...x, was: good(x.was) && x.was.by === x.by ? x.was : null } : null; };
/** 지금 할 일의 값 칸(site_home.py now_box)을 움직인다. 업소 쪽(/home/)과 비추기 결과(/scan/)가 함께 쓴다. mine은 문장에 적을 손에 든 제품의 이름, label은 칸 옆에 적을 이름, old는 지난번에 적은 값과 두 이름. keep(값, 견준 제품)은 두 값이 다 나올 때마다 부르고, 돌려준 말을 칸 아래에 적는다. */
function priceNow(form, { mine = "손에 든 제품", label = mine, old = null, keep = () => "" } = {}) {
  const sel = $("select", form), F = Object.fromEntries($$("[data-n]", form).map((x) => [x.dataset.n, x])), [out, sum, told] = ["pick", "sum", "kept"].map((c) => $("." + c, form));
  if (old) for (const n of ["ca", "cb"]) if (old[n]) F[n].value = old[n];
  const paint = (typed) => {
    const by = $("[name=now-by]:checked", form).value, who = { a: mine, b: sel.value }, amount = COUNT[by] || `용량(${by})`, t = tally(Object.fromEntries(Object.entries(F).map(([k, x]) => [k, x.value])), by, who);
    for (const s of ["a", "b"]) {
      $(`.${s} b`, form).textContent = s === "a" ? label : who.b; F["c" + s].previousElementSibling.textContent = amount; F["c" + s].placeholder = `예: ${{ ml: 500, g: 120 }[by] || 10}`;
      F["p" + s].setAttribute("aria-label", `${who[s]} 값(원)`); F["c" + s].setAttribute("aria-label", `${who[s]} ${amount}`);
    }
    const done = t.a && t.b;
    out.textContent = !done ? "" : t.cheap === "same" ? `둘은 ${PER[by]} 같은 값입니다.` : `${tail(who[t.cheap], "이", "가")} ${PER[by]} ${t.gap} 쌉니다.`;
    sum.textContent = t.bad === "mixed" ? `두 쪽 모두 ${by === "개" ? "개수" : by} 숫자로 넣어 주세요.` : t.bad ? `값과 양은 0보다 큰 숫자로 넣어 주세요.${by === "ml" ? " 0.3L는 300으로 넣습니다." : by === "g" ? " 0.5kg은 500으로 넣습니다." : ""}` : done ? `${PER[by]} ${who.a} ${won(t.a, by)}, ${who.b} ${won(t.b, by)}. 맛과 배합은 저마다 다르니, 원재료명 앞쪽이 비슷하면 싼 쪽을 고르세요.` : t.text || (old && !typed ? `지난번(${old.day}) ${PER[old.by]} ${old.na} ${won(old.a, old.by)}, ${old.nb} ${won(old.b, old.by)}. 오늘 값을 넣으면 다시 셉니다.` : `두 포장의 값과 양을 넣으면 ${PER[by]} 어느 쪽이 싼지 나옵니다.`);
    told.textContent = typed && done ? keep({ a: t.a, b: t.b, by, ca: F.ca.value, cb: F.cb.value }, who.b) : "";
  };
  form.addEventListener("submit", (e) => e.preventDefault());
  form.addEventListener("input", (e) => { if (e.target === sel) { F.pb.value = ""; F.cb.value = ""; } paint(true); });
  paint();
}
const priceGo = (slug) => `${BASE}/pair/${encodeURIComponent(slug)}/#today`;
function toggleWatch(slug, both, out, extra) {
  const v = Store.read(), on = !v.watch[slug];
  if (on) v.watch[slug] = { week: WEEK, both, ...extra }; else delete v.watch[slug];
  if (!Store.write(v)) return;
  paintWatch();
  const link = el("a", "", "수첩 열기"); link.href = BASE + "/note/";
  out.replaceChildren(...(on ? [`수첩에 담았습니다. ${extra?.paid ? "넣은 값도 함께 적었습니다. " : ""}새 측정 주에 달라지면 첫 화면 맨 위에서 알려 드립니다. `, link] : ["수첩에서 뺐습니다."]));
}
/** 도장 아래에서 바로 하는 일: 견준 답과 값을 넣으면 고를 쪽이 나오고, 그대로 담는다. 돌려주는 것은 확인서에 적을 두 값. */
function Buy(box) {
  const by = box.dataset.by, sum = $(".unit", box), pick = $(".pick", box), out = $(".kept", box), keep = $(".watch", box), first = sum.textContent, slug = keep.dataset.watch;
  const who = Object.fromEntries(["a", "b"].map((s) => [s, $(`.cost .${s} b`, box).textContent])), front = $(".ask", box).dataset.ask;
  const read = () => { const raw = Object.fromEntries($$("[data-n]", box).map((x) => [x.dataset.n, x.value])); return { raw, v: tally(raw, by, who), like: $("[name=like]:checked", box)?.value || "" }; };
  const BAD = { mixed: `두 쪽 모두 ${COUNT[by] || by} 숫자로 넣어 주세요.`, price: "값과 양은 0보다 큰 숫자로 넣어 주세요." + (by === "ml" ? " 0.3L는 300으로 넣습니다." : "") };
  const win = $(".win", box), then = $(".then", box), old = paidOf(Store.read().watch[slug]);
  if (old) for (const n of ["ca", "cb"]) { const x = $(`[data-n=${n}]`, box); if (old[n]) x.value = old[n]; } // 지난번에 넣은 양은 채워 두고 값만 고치게 한다
  const show = () => {
    const { raw, v, like } = read(), blank = !raw.pa.trim() && !raw.pb.trim(), had = paidOf(Store.read().watch[slug]), past = had && (had.day === today() ? had.was : had);
    sum.textContent = v.bad ? BAD[v.bad] : v.text || (blank ? first : "");
    pick.textContent = v.bad ? "" : decide({ kind: "kin", front, like, v, who, by });
    out.textContent = "";
    win.hidden = !v[v.cheap]; if (v[v.cheap]) win.replaceChildren($(`.pack.${v.cheap} .front`, box.closest(".stage")).firstElementChild.cloneNode(true)); // 싼 쪽의 포장을 답 옆에 세운다
    then.textContent = !past ? "" : `지난번(${past.day}) ${PER[by]} ${who.a} ${won(past.a, by)}, ${who.b} ${won(past.b, by)}.` + (v.a && v.b ? ["a", "b"].map((s) => ` ${who[s]} ${won(v[s], by) === won(past[s], by) ? "그대로입니다." : `${gap(v[s], past[s], by)} ${v[s] > past[s] ? "올랐습니다" : "내렸습니다"}.`}`).join("") : "");
    return { raw, v, like };
  };
  box.addEventListener("input", () => { // 담아 둔 뒤에 고친 값은 그대로 이어 적는다
    const { raw, v, like } = show(), book = Store.read(), had = book.watch[slug];
    if (!had || v.bad || !((v.a && v.b) || like)) return;
    book.watch[slug] = { ...had, ...(like && { said: likeText(front, like) }), ...(v.a && v.b && { paid: paidNow({ a: v.a, b: v.b, by, ca: raw.ca, cb: raw.cb }, had.paid) }) };
    if (Store.write(book)) out.textContent = v.a && v.b ? "담아 둔 쌍에 이어 적었습니다." : had.paid ? "견준 답만 적었습니다. 값은 전에 적은 그대로입니다." : "견준 답을 이어 적었습니다.";
  });
  box.addEventListener("submit", (e) => e.preventDefault());
  keep.addEventListener("click", () => {
    const { raw, v, like } = read();
    toggleWatch(slug, +keep.dataset.both, out, { ...(like && { said: likeText(front, like) }), ...(v.a && v.b && { paid: paidNow({ a: v.a, b: v.b, by, ca: raw.ca, cb: raw.cb }) }) });
  });
  show();
  return () => { const { v } = read(); return v.a && v.b ? { a: `${PER[by]} ${won(v.a, by)}`, b: `${PER[by]} ${won(v.b, by)}` } : {}; };
}
$$(".stage").forEach(Stage);
$$(".roll .watch").forEach((x) => x.addEventListener("click", () => toggleWatch(x.dataset.watch, +x.dataset.both, $("#roll-told"))));
paintWatch();

const Tab = { get() { try { return sessionStorage.getItem("kin:stage"); } catch { return null; } }, set(v) { try { sessionStorage.setItem("kin:stage", v); } catch { /* 못 적어도 된다 */ } } };
function putStage(a, move) {
  const t = $$("template[data-for]").find((x) => x.dataset.for === a.dataset.stage);
  if (!t) return false;
  $("#stage-box").replaceChildren(t.content.cloneNode(true));
  $$("#chips a").forEach((x) => (x === a ? x.setAttribute("aria-current", "true") : x.removeAttribute("aria-current")));
  Stage($("#stage-box .stage")); paintWatch();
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
const MSGS = $("#msgs") && JSON.parse($("#msgs").textContent); // 맞대기 화면의 문구
const say = (m, v = {}) => MSGS.text[m].replace(/\{(\w+)\}/g, (_, k) => v[k]);
const foodLink = () => { const a = el("a", "", MSGS.food.text); a.href = MSGS.food.href; return a; };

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
  if (!good.length && /\d[oO]|[oO]\d/.test(wide(raw)) && parse(wide(raw).replace(/[oO]/g, "0")).no) return { err: "letter", d: all[0]?.d }; // 2OO80395120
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
  maybe: "번호가 다릅니다. 회사는 아직 모릅니다",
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
let last = null, picked = false, named = false; // picked: 번호를 이름으로 골라 넣었는가, named: 왼손·오른손 대신 이름으로 부를까(이름으로 골랐거나 수첩에서 왔을 때)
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
  const sheet = $("#sheet"), proof = $("#proof"), then = $("#then");
  const wipePaper = Paper(sheet, () => {
    const one = (s) => { const x = last[s].tail && saysFor(last[s])[0]; return { name: label(s), text: x ? x.text : "", src: x ? `${x.ai}, 측정 주 ${x.week}` : "" }; };
    const v = tally(raws(), by(), who()), cost = (s) => (v.a && v.b ? `${PER[by()]} ${won(v[s], by())}` : ""), pair = kinPair(last);
    return { care: pair ? pair.paper : say("care"), key: last.a.no, what: "번호 앞 11자리", maker: NOS[last.a.no]?.maker || REGS.makers[last.a.no] || "", a: { ...one("a"), cost: cost("a") }, b: { ...one("b"), cost: cost("b") } };
  });
  const hide = () => { result.hidden = price.hidden = sheet.hidden = proof.hidden = true; };
  const place = (r) => {
    const items = REGS.items[r.no] || [], mine = regName(r);
    const box = el("div", "place"), k = NOS[r.no] || (items.length ? { maker: REGS.makers[r.no], members: [] } : null);
    if (!k) box.append(el("h4", "", "아직 자료에 없는 번호"));
    box.append(el("b", "num", r.no), " ", k ? k.maker : "");
    if (mine) box.append(el("p", "", `등록 이름: ${mine}`));
    if (!k) {
      box.append(el("p", "", say("unknown")));
      box.append(foodLink());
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
    const got = rs.map((r, i) => ({ r, right: i > 0, who: rs.length < 2 ? "이 제품" : full(rs[0]) === full(rs[1]) ? "두 제품" : named ? regName(r) || (i ? "오른손 제품" : "왼손 제품") : i ? "오른손 제품" : "왼손 제품", s: saysFor(r)[0] })).filter((x) => x.r.tail && NOS[x.r.no]?.members.length);
    return got.filter((x, i) => got.findIndex((y) => full(y.r) === full(x.r)) === i).map(({ who, s, right }) => {
      if (!s) return el("p", "small", say("nosay", { who }));
      const q = quote(s); if (right) q.classList.add("right"); q.prepend(el("p", "small", say("mine", { who }))); return q;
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
  let plan = { kind: "", front: "" };
  const HANDS = { a: "왼손", b: "오른손" };
  /** 결과에서 두 제품을 부르는 말. 이름으로 골랐으면 그 이름, 번호로 넣었으면 왼손과 오른손. 상표가 같으면 등록 이름까지 쓴다. */
  const who = () => {
    if (!named || !last) return HANDS;
    const own = { a: label("a"), b: label("b") }, reg = { a: regName(last.a), b: regName(last.b) };
    const fit = [own, reg].find((x) => x.a && x.b && x.a !== x.b);
    return fit && !fit.a.startsWith("왼손") && !fit.b.startsWith("오른손") ? fit : HANDS;
  };
  const draw = (a, b) => {
    const kind = judge(a, b), vh = el("div", "vh"), box = [vh];
    if (kind === "kin") {
      vh.append(bit("seal"));
    }
    const way = kind === "apart" && !(known(a) && known(b)) ? "maybe" : kind;
    const h = el("h3", "", TITLE[way]); h.tabIndex = -1; vh.append(h);
    const dg = el("div", "digits"); dg.setAttribute("aria-hidden", "true");
    [["ra", a, b], ["rb", b, a]].forEach(([c, me, you]) => { const ol = el("ol", c); [...me.no].forEach((x, i) => ol.append(el("li", x === you.no[i] ? "same" : "diff", x))); dg.append(ol); });
    box.push(dg); if (picked) box.push(el("p", "small", say("byname")));
    if (a.no !== b.no) box.push(el("p", "", `앞에서 ${[...a.no].findIndex((x, i) => x !== b.no[i]) + 1}번째 자리에서 갈라졌습니다.` + (kind === "apart" ? " 한 회사가 번호를 여러 개 갖기도 합니다." : "")));
    const hf = health(a) && health(b) ? "-health" : "";
    const pair = kind === "kin" && kinPair({ a, b });
    if (kind !== "apart") box.push(el("p", "honest", say("honest")), el("p", "small caveat", (pair && pair.care) || say("care")));
    // 바로 아래 할 일: 사이마다 다르다
    const tail = way === "same" || way === "maybe" ? way : way + hf;
    $("#plan").textContent = say("plan-" + tail); $("#how").textContent = say(tail);
    const front = way === "same" ? "" : way === "maybe" ? "firm" : hf ? "health" : "food";
    if ((front === "firm") !== (plan.front === "firm")) $$("[name=like]", price).forEach((x) => { x.checked = false; }); // 묻는 것이 달라지면 앞 답을 거둔다
    plan = { kind: way, front };
    $$(".ask", price).forEach((x) => { x.hidden = x.dataset.ask !== front; });
    $('[name=by][value="일"]', price).parentNode.hidden = !hf;
    then.replaceChildren(...(way === "maybe" ? [["왼손", a, inA], ["오른손", b, inB]].filter(([, r]) => !known(r)).map(([side, , box]) => { const go = el("button", "link", say("retype", { side })); go.type = "button"; go.addEventListener("click", () => { box.focus({ preventScroll: true }); box.select(); box.scrollIntoView({ block: "center" }); }); return go; })
      : way === "cousin" || way === "apart" ? [["왼손", a], ["오른손", b]].filter(([, r]) => names(r.no).length > 1).map(([side, r]) => { const go = el("a", "", say("others", { side })); go.href = `${BASE}/family/${r.no}/`; return go; }) : []));
    if (way === "maybe") { then.append(foodLink()); $("#how").after(then); } else $("#kept").after(then); // 모르는 번호는 번호부터 다시 본다
    then.hidden = !then.children.length;
    const more = [...mine(a, b), ...near(a, b), place(a)];
    if (a.no !== b.no) more.push(place(b));
    if (pair) more.unshift(el("h4", "", "이번 주에도 AI가 둘을 따로 권했나"), record(pair));
    result.replaceChildren(...box); proof.replaceChildren(...more); result.hidden = price.hidden = proof.hidden = false; sheet.hidden = kind !== "kin"; wipePaper();
    return { h, kind };
  };
  /** 뒤로 왔을 때 다시 보이게 이 화면의 기록(history.state)에만 남긴다. 주소에는 적지 않는다. */
  const FIELDS = ["na", "pa", "ca", "nb", "pb", "cb", "by", "like"];
  const remember = () => history.replaceState({ kin: { a: full(last.a), b: full(last.b), named, picked, f: Object.fromEntries(FIELDS.map((n) => [n, F[n].value])) } }, "", location.pathname + (location.hash.startsWith("#a=") ? "" : location.hash));
  const show = (a, b, f) => {
    const { h, kind } = draw(a, b), moved = !last || full(last.a) !== full(a) || full(last.b) !== full(b);
    last = { a, b, kind };
    if (moved || (touched && (needName("a") || needName("b")))) { // 다른 쌍이면 앞 쌍의 이름과 값을 비운다. 앞 11자리뿐이면 번호가 같아도 다른 봉지일 수 있다
      price.reset(); if (health(a) && health(b)) F.by.value = "일"; else if (NOS[a.no]?.ml && NOS[b.no]?.ml) F.by.value = "ml"; amounts(); joined = null;
      if (f) { ["na", "nb"].forEach((n) => { F[n].value = f[n] || ""; }); }
      const p = saved(); // 수첩에 있던 이름과 단위를 채운다
      if (p) { ["a", "b"].forEach((s) => { F["n" + s].value ||= p[side(p, s)].typed; }); F.by.value = p.by; }
      if (f) FIELDS.slice().reverse().forEach((n) => { if (f[n] && (n !== "by" || (PER[f[n]] && (f[n] !== "일" || (health(a) && health(b)))))) F[n].value = f[n]; });
      amounts(); sizes();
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
  const amounts = () => $$(".amount", price).forEach((x) => { x.textContent = COUNT[by()] || by(); });
  /** 라벨이나 상품 정보에서 확인한 용량(ml). 모르면 빈칸으로 둔다. */
  const sizeOf = (s) => (by() === "ml" && last && NOS[last[s].no]?.regs[last[s].tail]?.[2]) || "";
  const sizes = () => { let got = false; for (const s of ["a", "b"]) if (sizeOf(s)) { F["c" + s].value ||= sizeOf(s); got = true; } $("#filled").hidden = !got; };
  const raws = () => Object.fromEntries(["pa", "ca", "pb", "cb"].map((n) => [n, F[n].value]));
  const num = (n) => toNum(F[n].value, n[0] === "c" && by());
  const unit = () => {
    const call = who(), v = tally(raws(), by(), call), out = $("#unit"), was = $("#was"), p = saved();
    which();
    for (const s of ["a", "b"]) $(`.fss .${s} legend span`).textContent = call[s];
    $("#over").textContent = p ? say(![p.a, p.b].some((x) => x.unit) ? "overblank" : [p.a, p.b].some((x) => x.unit && x.day === today()) ? "overday" : "over", { day: [p.a, p.b].filter((x) => x.unit).map((x) => x.day).sort().at(-1) }) : nameless() ? say("needname") : "";
    out.textContent = v.bad ? say(v.bad, { by: by() === "일" ? "며칠 치" : by() }) : v.text; // 한쪽은 g, 한쪽은 개수면 견주지 않는다
    $("#pick").textContent = v.bad ? "" : decide({ ...plan, like: F.like.value, v, who: call, by: by() });
    if (v.bad) return v;
    const rows = !p ? [] : ["a", "b"].map((s) => {
      const x = p[side(p, s)], then = x.day === today() ? x.was : x, now = v[s];
      if (!then?.unit || then.by !== by()) return ""; // 같은 단위로 적었을 때만 견준다
      return `${call[s]}: 지난번(${then.day}) ${PER[by()]} ${won(then.unit, by())}.` + (now ? ` 오늘 ${won(now, by())}, ` + (won(now, by()) === won(then.unit, by()) ? "그대로입니다." : `${gap(now, then.unit, by())} ${now > then.unit ? "올랐습니다" : "내렸습니다"}.`) : "");
    }).filter(Boolean);
    was.replaceChildren(...rows.map((x) => el("span", "", x))); was.hidden = !rows.length;
    return v;
  };
  price.addEventListener("input", (e) => {
    if (e.target.name === "by") { amounts(); ["ca", "cb"].forEach((n) => { F[n].value = ""; }); sizes(); }
    $("#kept").textContent = ""; wipePaper();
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
      const lack = F["p" + s].value.trim() ? !F["c" + s].value.trim() && "c" : F["c" + s].value.trim() && F["c" + s].value.trim() !== String(sizeOf(s)) && "p"; // 미리 채운 용량만 있으면 아직 아무것도 안 넣은 것이다
      if (lack) { $("#kept").textContent = say("half", { side: who()[s], what: lack === "p" ? "값이" : by() === "개" ? "개수가" : `${COUNT[by()] || by()} 칸이` }); F[lack + s].focus(); return; }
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
    const now = { a: one("a"), b: one("b"), said: likeText(plan.front, F.like.value) || old?.said || "", kind: last.kind, by: v.a || v.b || !old ? by() : old.by, day: v.a || v.b || !old ? day : old.day };
    book.pairs = [now, ...book.pairs.filter((p) => !old || idOf(p.a, p.b) !== idOf(old.a, old.b))];
    book.seen ||= WEEK;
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
    send(`${label("a")}, ${label("b")}: ${TITLE[plan.kind]}. ${v.bad ? "" : `${$("#unit").textContent} ${$("#pick").textContent}`}`.trim(), link, $("#kept"));
  });

  form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  form.addEventListener("input", (e) => { touched = true; picked = named = false; live(); hide(); if ($("#err-" + e.target.dataset.side).textContent) err(e.target, null); }); // 번호를 고치면 앞 결과를 거둔다
  $$("[data-ex]").forEach((x) => x.addEventListener("click", () => { picked = named = false; [inA.value, inB.value] = x.dataset.ex.split(" "); live(); run(); }));
  /** 다른 쪽에서 건네받은 번호(# 뒤)나, 뒤로 왔을 때 이 화면에 남겨 둔 것을 다시 편다. */
  const open = () => {
    const h = location.hash.startsWith("#a=") && new URLSearchParams(location.hash.slice(1));
    const go = h ? { a: h.get("a"), b: h.get("b"), named: h.has("na"), f: { na: h.get("na"), nb: h.get("nb") } } : history.state?.kin;
    picked = !!go?.picked; named = !!go?.named;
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
    if (last && !result.hidden && !price.hidden) { const held = result.contains(document.activeElement), { h, kind } = draw(last.a, last.b); last.kind = kind; unit(); if (held) h.focus({ preventScroll: true }); }
  }).catch((why) => {
    $("#regs-told").textContent = say("regs-fail", { why: typeof why === "number" ? say("regs-http", { n: why }) : say(why === "broken" ? "regs-broken" : "regs-net") });
    fail.hidden = false;
  }).finally(() => { again.disabled = false; });
  again.addEventListener("click", () => { again.disabled = true; load(); });
  load();

  /* 상표로 찾아보기 */
  const word = $("#brand");
  if (!word) return;
  const flat = (x) => wide(x).toLowerCase().replace(/[^0-9a-z가-힣]/g, ""), puts = $$("#brand-list .put"), none = $("#brand-none"), told = $("#brand-told"), list = $("#brand-list");
  const sift = () => {
    const w = flat(word.value);
    puts.forEach((x) => { x.parentNode.hidden = ![x.dataset.name, ...(x.dataset.aka || "").split("|")].some((n) => flat(n).includes(w)); }); // 티오피, TOP처럼 달리 적은 이름도 함께 찾는다
    $$("li", list).forEach((x) => { x.hidden = !$("div:not([hidden])", x); });
    const found = puts.some((x) => !x.parentNode.hidden);
    none.hidden = found; none.textContent = found ? "" : MSGS.cosmetics.some((n) => flat(n).includes(w)) ? say("cosmetic") : say("nobrand", { word: word.value.trim() });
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
    if (both) { picked = named = true; run(); } else { word.focus({ preventScroll: true }); $("#byname").scrollIntoView({ block: "start", behavior: CALM ? "auto" : "smooth" }); }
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

/* ── 수첩: 담아 둔 집. 담은 뒤 주가 바뀌어 AI가 권한 제품이 달라졌으면 알린다. 메뉴의 [수첩]에는 아직 보지 않은 달라진 집의 수를 단다 */
const nowPicks = async () => { try { const r = await fetch(`${BASE}/scan/${document.body.dataset.scan}/ai.json`); return r.ok ? await r.json() : null; } catch { return null; } };
const movedOf = (v, now) => { const was = new Set(v.pin.names), is = new Set(v.rows.flatMap((r) => now[r.h] || [])); return { more: [...is].filter((x) => !was.has(x)), less: [...was].filter((x) => !is.has(x)) }; };
async function badge() {
  const a = $$(".nav a").find((x) => x.getAttribute("href").endsWith("/note/")), week = document.body.dataset.upto, old = Finds.read().filter((v) => v.pin && v.pin.week < week && !(v.pin.seen >= week));
  if (!a || !old.length || $("#book")) return; // 수첩을 연 사람은 지금 보고 있다
  const now = await nowPicks(), n = now ? old.filter((v) => { const { more, less } = movedOf(v, now); return more.length || less.length; }).length : 0;
  if (n) { const b = el("b", "badge", String(n)); b.append(el("span", "sr", "곳 달라짐")); a.append(b); }
}
async function finds() {
  const box = $("#finds"), list = Finds.read().filter((v) => v.pin), week = box.dataset.week;
  if (!list.length) { box.replaceChildren(); return; }
  const rows = list.map((v) => {
    const li = el("li", "kept"), a = el("a", "", Finds.title(v)), del = el("button", "link", "빼기"), n = v.pin.names.length, acts = el("p", "row"), open = el("a", "btn ghost", "다시 열기");
    a.href = open.href = Finds.href(v); del.type = "button";
    open.setAttribute("aria-label", `${Finds.full(v)} 다시 열기`); del.setAttribute("aria-label", `${Finds.full(v)} 빼기`);
    del.addEventListener("click", () => { if (Finds.put({ ...v, pin: null })) book(); });
    acts.append(open, del);
    const pay = v.pay && paidOf({ paid: v.pay }), paid = pay ? ["a", "b"].map((s) => { const was = pay.was?.[s]; return el("p", "", `${v.pay["n" + s] || (s === "a" ? "손에 든 제품" : "견준 제품")}: ${PER[pay.by]}\u00a0${won(pay[s], pay.by)}` + (!was ? "" : won(pay[s], pay.by) === won(was, pay.by) ? `, ${pay.was.day}과 같은 값` : `, ${pay.was.day}보다 ${gap(pay[s], was, pay.by)} ${pay[s] > was ? "올랐습니다" : "내렸습니다"}`)); }) : [];
    if (pay) paid.push(el("p", "small", `값은 ${pay.day}에 적음`));
    li.append(a, ...paid, el("p", "small", `${Finds.item(v) ? `${Finds.item(v)}. ` : ""}AI가 권한 제품 ${n}개(${v.pin.week} 주까지의 자료)`), el("p", "small", `${v.pin.day}에 담음`), acts);
    return li;
  }), ul = el("ul");
  ul.append(...rows);
  box.replaceChildren(el("h2", "", "담아 둔 집"), ul);
  if (!list.some((v) => v.pin.week < week)) return;
  const now = await nowPicks();
  if (!now) return;
  list.forEach((v, i) => {
    if (!(v.pin.week < week)) return;
    const { more, less } = movedOf(v, now);
    const p = el("p", more.length || less.length ? "moved" : "small", more.length || less.length ? `${week} 주에 달라졌습니다. ${[more.length && `새로 나온 이름: ${more.join(", ")}`, less.length && `빠진 이름: ${less.join(", ")}`].filter(Boolean).join(". ")}` : `${week} 주에도 그대로입니다.`);
    rows[i].insertBefore(p, rows[i].lastChild);
  });
  Finds.write(Finds.read().map((v) => (v.pin && v.pin.week < week ? { ...v, pin: { ...v.pin, seen: week } } : v))); // 본 것은 메뉴에서 다시 세지 않는다
}

/* ── 수첩에 적은 쌍 */
function book() {
  const box = $("#book"), v = Store.read(), news = since(v), rows = [...changes(v), ...news.rows], kept = Object.entries(v.watch).filter(([s]) => KIN.pairs[s]);
  $("#changes").hidden = !rows.length;
  if (rows.length) {
    const ok = el("button", "ghost", "확인함"); ok.type = "button";
    ok.addEventListener("click", () => { if (seenAll()) book(); });
    $("#changes").replaceChildren(el("b", "", "지난번 이후 달라진 것"), ...(news.note ? [el("p", "small", news.note)] : []), changeList(rows), ok);
  }
  $("#watching").replaceChildren(...(kept.length ? [el("h2", "", "담아 둔 쌍"), ...kept.map(([s, w]) => {
    const p = KIN.pairs[s], m = el("div", "kept"), a = el("a", "", p.name), del = el("button", "link", "빼기");
    a.href = `${BASE}/pair/${encodeURIComponent(s)}/`; del.type = "button"; del.setAttribute("aria-label", `${p.name} 빼기`);
    del.addEventListener("click", () => { const w = Store.read(); delete w.watch[s]; if (Store.write(w)) book(); });
    const paid = paidOf(w), call = p.name.split(", "), go = el("a", "btn ghost", paid ? "오늘 값 넣기" : "값 넣기"); go.href = priceGo(s); go.setAttribute("aria-label", `${p.name} ${go.textContent}`);
    m.append(a);
    if (paid) ["a", "b"].forEach((x, i) => { const now = paid[x], old = paid.was?.[x]; m.append(el("p", "", `${call[i]}: ${PER[paid.by]}\u00a0${won(now, paid.by)}` + (!old ? "" : won(now, paid.by) === won(old, paid.by) ? `, ${paid.was.day}과 같은 값` : `, ${paid.was.day}보다 ${gap(now, old, paid.by)} ${now > old ? "올랐습니다" : "내렸습니다"}`))); });
    if (paid) m.append(el("p", "small", `값은 ${paid.day}에 적음`));
    const acts = el("p", "row"); acts.append(go, del);
    m.append(acts, el("span", "small", `함께 권한 답 지금까지 ${p.both}편, ${WEEK} 주 ${p.now}편`), record(p));
    if (w.said) m.append(el("p", "small", `견준 답: ${w.said}`));
    return m;
  })] : []));
  finds();
  const any = !!(v.pairs.length || kept.length || Finds.read().some((x) => x.pin));
  $("#wipe").hidden = !any && !Finds.read().length;
  $("#demo").hidden = any; document.body.classList.toggle("noted", any);
  if (!v.pairs.length) return;
  box.replaceChildren(...v.pairs.map((p, i) => {
    const m = el("article", "memo entry"), top = el("header");
    top.append(el("h2", "", `${p.a.name}, ${p.b.name}`));
    if (p.kind === "kin") { const s = bit("seal"); s.setAttribute("class", "mini"); top.append(s); }
    m.append(top, el("p", "small", `${KINDS[p.kind] ? `${KINDS[p.kind]}, ` : ""}${p.day}에 적음`), el("p", "small nos-of", p.a.no === p.b.no ? `번호 앞 11자리 ${p.a.no}${p.a.tail && p.b.tail ? `, 번호 끝자리(제품마다 다름) ${p.a.tail}, ${p.b.tail}` : ""}` : `번호 ${full(p.a)}, ${full(p.b)}`));
    const paid = [["a", p.a], ["b", p.b]].filter(([, x]) => x.unit);
    if (paid.length) {
      const t = el("table"), head = el("tr"), rows = el("tbody"), th = el("thead");
      head.append(...["제품", "지난번", "적은 값"].map((x) => el("th", "", x))); th.append(head); t.append(th, rows);
      paid.forEach(([s, x]) => {
        const tr = el("tr"), name = el("th", "", x.name), was = el("td"), now = el("td");
        name.scope = "row"; name.prepend(el("i", "dot " + s));
        if (x.was) was.append(el("span", "", `${PER[x.was.by]} ${won(x.was.unit, x.was.by)}`), el("span", "", x.was.day)); else was.append("없음");
        now.append(el("span", "", PER[x.by]), el("b", "", won(x.unit, x.by)));
        if (x.day !== p.day) now.append(el("span", "", `${x.day}에 적은 값`));
        if (x.was && x.was.by === x.by && won(x.unit, x.by) !== won(x.was.unit, x.by)) now.append(el("span", x.unit > x.was.unit ? "up" : "down", `${gap(x.unit, x.was.unit, x.by)} ${x.unit > x.was.unit ? "올랐습니다" : "내렸습니다"}`)); // 같은 단위로 적었을 때만
        tr.append(name, was, now); rows.append(tr);
      });
      m.append(t);
    }
    if (p.said) m.append(el("p", "small", `견준 답: ${p.said}`));
    const kin = kinPair(p);
    if (kin) m.append(record(kin));
    for (const no of new Set([p.a.no, p.b.no])) {
      if (!NOS[no]?.members.length) continue;
      const kin = el("details", "src"), ul = el("ul"); // 이름은 바로 보이고, 제품마다의 링크는 펼쳐서
      NOS[no].members.forEach((y) => { const li = el("li"); li.append(brandLink(y)); ul.append(li); });
      kin.append(el("summary", "", `${p.a.no === p.b.no ? "이 번호" : no}에 올라 있는 AI 추천 제품 ${NOS[no].members.length}개`), el("p", "small", names(no).join(", ")), ul); m.append(kin);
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
badge();
if ($("#book")) {
  book();
  $("#wipe-ask").addEventListener("click", () => { $("#wipe-sure").hidden = false; $("#wipe-no").focus(); });
  $("#wipe-no").addEventListener("click", () => { $("#wipe-sure").hidden = true; $("#wipe-ask").focus(); });
  $("#wipe-yes").addEventListener("click", () => { try { localStorage.removeItem(KEY); localStorage.removeItem(FINDS); } catch { /* 막혀 있으면 지울 것도 없다 */ } location.reload(); });
  $("#book-share").addEventListener("click", (e) => send(Store.read().pairs.slice(0, 10).map((p) => `${p.a.name}, ${p.b.name}: ${KINDS[p.kind]}`).join("\n"), `${location.origin}${BASE}/check/`, e.target));
}

/* ── 다시 온 사람: 첫 화면 맨 위 한 줄에서, 마지막으로 본 측정 주와 이번 주를 견줘 달라진 것과 지난 값을 알린다. 맞대기 단추가 화면 밖으로 밀리지 않게 자세한 것은 접어 둔다 */
if ($("#again")) {
  const v = Store.read(), box = $("#again");
  /** 가장 최근에 값을 적은 둘. 맞대기 화면에서 수첩에 적은 쌍과, 쌍을 담으며 값을 넣은 것을 함께 본다. */
  const latest = (v) => {
    const kept = Object.entries(v.watch).filter(([s]) => KIN.pairs[s]).map(([s, w]) => [s, paidOf(w)]).filter(([, x]) => x).map(([s, x]) => {
      const n = KIN.pairs[s].name.split(", "), one = (k, i) => ({ name: n[i], unit: x[k], by: x.by, day: x.day, was: x.was && { unit: x.was[k], by: x.by, day: x.was.day } });
      return { a: one("a", 0), b: one("b", 1), day: x.day, go: priceGo(s) };
    });
    return [...v.pairs.slice(0, 1), ...kept].sort((x, y) => (x.day < y.day ? 1 : x.day > y.day ? -1 : 0))[0];
  };
  const paint = (v) => {
    const news = since(v), rows = [...changes(v), ...news.rows], p = latest(v), fresh = v.seen && v.seen < WEEK, back = v.last && v.last < today();
    const mine = Object.keys(v.watch).filter((s) => KIN.pairs[s] && !rows.some((x) => x.slug === s));
    box.hidden = !(rows.length || p || fresh || back); document.body.classList.toggle("been", !box.hidden); box.replaceChildren();
    if (box.hidden) return;
    const more = el("details"), a = el("a", "", "수첩 열기"), now = p?.day === today();
    a.href = BASE + "/note/";
    const moved = p && [p.a, p.b].find((x) => x.was && x.was.by === x.by && won(x.unit, x.by) !== won(x.was.unit, x.by)); // 지난번보다 오르내린 것
    const diff = moved && `지난번보다 ${gap(moved.unit, moved.was.unit, moved.by)} ${moved.unit > moved.was.unit ? "올랐습니다" : "내렸습니다"}`;
    const line = el("summary"); more.append(line); line.append(el("span", "", rows.length ? `지난번 뒤 달라진 것 ${rows.length}가지` : fresh ? "새 측정 주가 들어왔습니다" : diff ? diff : p ? (p.a.unit || p.b.unit ? (now ? "오늘 적은 값" : `지난번에 적은 값(${p.day})`) : "지난번에 맞댄 둘") : "지난번에 오신 뒤 새 측정 주는 없습니다"));
    if (news.note) more.append(el("p", "small", news.note + (rows.length ? "" : " 새로 나오거나 빠진 쌍이 없습니다.")));
    if (rows.length) more.append(changeList(rows));
    mine.forEach((s) => { const q = KIN.pairs[s], line = el("p", "", `${q.name}: ${q.state} `); line.append(askLinks(q.qs)); more.append(line); });
    if (!fresh && today() <= KIN.next) more.append(el("p", "small", `지금 자료는 ${WEEK} 주 것입니다. 다음 측정 주는 ${KIN.next}이고, 새 답을 받으면 다시 셉니다.`));
    if (p) {
      const said = [p.a, p.b].map((x) => x.name + (x.unit ? `: ${PER[x.by]} ${won(x.unit, x.by)}` : "")).join(", ");
      more.append(el("p", "", `${now ? "오늘" : `지난번(${p.day})`} ${p.a.unit || p.b.unit ? "적은 값" : "맞댄 둘"}. ${said}${diff ? `. ${moved.name}: ${diff}` : ""}`));
    }
    const foot = el("p", "links"); foot.append(a);
    if (rows.length || fresh) { const ok = el("button", "link", "확인함"); ok.type = "button"; ok.addEventListener("click", () => { if (seenAll()) { paint(Store.read()); (box.hidden ? $(".meet") : $("summary", box)).focus({ preventScroll: true }); } }); foot.append(ok); }
    more.append(foot); box.append(more);
    if (p) { const go = el("a", "btn", "오늘 값 넣기"); go.href = p.go || toCheck(p); box.append(go); }
  };
  paint(v);
  Store.write({ ...v, seen: v.seen || WEEK, last: today() }, true); // 다음에 오면 이 주와 견준다. 본 주(seen)는 [확인함]을 눌러야 넘어간다. 못 적어도 화면은 그대로다
}

/* ── 놀이: 엎어 둔 것을 번갈아 뒤집다가 상표는 다른데 번호 앞 11자리가 같은 둘이 나오면 끝난다. 사이를 정하는 규칙은 맞대기와 같은 judge다. 이름과 기록은 이 기기에만 남는다 */
const PLAY_KEY = "kin:play", ME = ["나", "상대"], ORDER = ["첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째"];
/** 놀이의 형제: 상표가 다르고 번호가 같은 둘. */
const kinCups = (x, y) => x.brand !== y.brand && judge(x, y) === "kin";
/** 씨앗 하나로 늘 같은 차례를 내는 섞기. 같은 주소를 받은 친구에게도 같은 자리에 놓인다. */
function shuffled(list, seed) {
  let t = seed >>> 0;
  const next = () => { t = (t + 0x6D2B79F5) | 0; let r = Math.imul(t ^ (t >>> 15), 1 | t); r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r; return ((r ^ (r >>> 14)) >>> 0) / 4294967296; };
  const out = [...list];
  for (let i = out.length - 1; i > 0; i--) { const k = Math.floor(next() * (i + 1)); [out[i], out[k]] = [out[k], out[i]]; }
  return out;
}
/** 받침에 맞는 조사. */
const tail = (w, a, b) => { const c = w.replace(/[^가-힣A-Za-z0-9]/g, "").slice(-1), n = c.charCodeAt(0) - 0xAC00; return w + ((n >= 0 && n < 11172 ? n % 28 : /[013678lmnr]/i.test(c)) ? a : b); };
function Play() {
  const P = JSON.parse($("#play").textContent), stage = $("#playing"), cups = $("#cups"), clash = $("#clash"), digits = $("#lock11"), card = $("#card"), react = $("#react"), turnLine = $("#turn"), told = $("#told"), party = $("#party");
  const LOST = "이 브라우저는 저장이 막혀 있어 기록이 남지 않습니다. 놀이는 그대로 됩니다.";
  const deckOf = (k) => P.decks.find((x) => x.field === k), boardOf = (k, w) => deckOf(k)?.boards.find((b) => b.week === w);
  const cleanNames = (x) => (Array.isArray(x) ? x : []).filter((n) => typeof n === "string" && n.trim()).map((n) => n.replace(/,/g, " ").trim().slice(0, 8)).slice(0, 6);
  /** 저장된 것이나 주소로 받은 것이 놓을 수 있는 놀이인지. 아니면 null. */
  const goodNow = (x) => {
    const b = x && typeof x === "object" && boardOf(x.k, x.w);
    if (!b || !Number.isInteger(x.s) || x.s < 0 || !Array.isArray(x.f) || !x.f.every((i) => Number.isInteger(i) && i >= 0 && i < b.cards.length)) return null;
    return { k: x.k, w: x.w, s: x.s, n: cleanNames(x.n), f: [...new Set(x.f)], got: !!x.got };
  };
  const read = () => {
    try {
      const v = JSON.parse(localStorage.getItem(PLAY_KEY) || "{}");
      return { names: cleanNames(v?.names), log: (Array.isArray(v?.log) ? v.log : []).filter((x) => x && boardOf(x.k, x.w) && typeof x.who === "string" && x.at > 1), now: goodNow(v?.now), held: goodNow(v?.held) };
    } catch { return { names: [], log: [], now: null, held: null }; }
  };
  const kept = (ok) => {
    $("#log-kept").hidden = !ok; $("#log-lost")?.remove();
    if (!ok) { const p = el("span", "", "이 브라우저는 저장이 막혀 있어 기록이 이 기기에 남지 않습니다. 놀이는 그대로 됩니다."); p.id = "log-lost"; $("#log-kept").after(p); }
    return ok;
  };
  const write = (v) => { try { localStorage.setItem(PLAY_KEY, JSON.stringify(v)); return kept(true); } catch { return kept(false); } };
  let g = null, wait = 0;
  const decks = $(".decks", stage), tools = $(".tools", stage), extras = [decks, tools, told, party]; // 끝 화면에서는 [한 판 더] 바로 아래로 옮긴다
  const at = (i) => P.cards[g.row[i].card], mine = () => g.open.length % g.seats.length, theirs = () => g.solo && mine() === 1;
  const seedNow = () => Math.floor(Math.random() * 1e6);
  /** 그림 한 장을 베낀다. 같은 그림이 둘이어도 안쪽 이름(id)이 겹치지 않게 바꾼다. */
  let copies = 0;
  const drawing = (from) => { const n = from.content.firstElementChild.cloneNode(true), c = ++copies; n.innerHTML = n.innerHTML.replace(/( id="|url\(#)([\w-]+)/g, `$1$2-${c}`); return n; };
  const face = (i) => drawing($(`template[data-look="${at(i).look}"]`));
  const save = () => { if (g.guest || g.forgot) return; const v = read(); v.now = g.done || !g.open.length ? null : { k: g.deck.field, w: g.week, s: g.seed, n: g.solo ? [] : g.seats, f: g.open, got: g.got }; write(v); };
  /** 하던 놀이를 옆에 치워 둔다. [하던 놀이로 돌아가기]로 다시 꺼낸다. */
  const putAside = () => { const v = read(); if (v.now && !(v.held && v.now.got)) v.held = v.now; if (v.now) { v.now = null; write(v); } };
  const heldRow = () => { $("#held").hidden = !read().held; };
  const buys = (who) => (who === "나" ? "내가 삽니다" : `${tail(who, "이", "가")} 삽니다`);

  function turnRow() {
    const who = g.seats[mine()], pack = tail(g.deck.pack, "을", "를");
    turnLine.replaceChildren(el("b", "", !g.solo ? `${who} 차례입니다. ${pack} 하나 고르세요.` : theirs() ? "상대가 고르는 중입니다." : `내 차례입니다. ${pack} 하나 고르세요.`));
    if (g.solo && !g.open.length) turnLine.replaceChildren("혼자 하면 상대 차례는 저절로 뒤집힙니다.");
    $$("#seats li").forEach((x, i) => x.toggleAttribute("data-on", i === mine()));
  }
  /** 뒤집은 것이 앞에 나온 것들과 어떤 사이인지 한 줄. */
  const word = (c, before) => {
    const pack = g.deck.pack;
    if (!before.length) return `첫 ${pack}입니다. 다음 것부터 번호를 견줍니다.`;
    if (before.some((o) => o.no === c.no)) return `${c.brand}끼리는 번호가 같아도 형제로 치지 않습니다.`; // 상표가 다르면 여기까지 오지 않고 끝난다
    if (before.some((o) => o.label === c.label)) return "이름은 같은데 번호가 다릅니다. 여러 업소에 등록된 제품입니다.";
    const near = before.find((o) => o.brand !== c.brand && judge(o, c) === "cousin");
    if (near) return `${tail(near.label, "과", "와")} 사촌입니다. 회사는 같고 등록된 곳이 다릅니다.`;
    return before.every((o) => o.brand === c.brand) ? `아직 ${c.brand}만 나왔습니다. 다른 상표가 나와야 형제가 됩니다.` : "아직 형제가 아닙니다. 앞에 나온 것들과 번호가 다릅니다.";
  };
  /** 카드 한 장. 목록에 있는 카드를 베끼고, AI의 문장은 고른 측정 주까지 나온 것으로 바꾼다. */
  const cardOf = (i) => {
    const { card: id, last, say } = g.row[i], c = P.cards[id], s = c.says[say], box = el("div", "turned");
    box.setAttribute("data-gr", ""); box.append(...$("#card-" + id).cloneNode(true).childNodes);
    $("h3", box).replaceWith(el("h2", "", c.label)); $("blockquote", box).textContent = `“${s.text}”`;
    $("blockquote+p>span", box).replaceWith(el("span", "", `${s.ai}, ${s.week} 주.${last !== g.week ? ` ${g.week} 주까지는 ${last} 주에 마지막으로 권했습니다.` : s.week !== last ? ` ${last} 주에도 권했습니다.` : ""}`));
    $("[data-note]", box)?.remove();
    if (s.note) { const n = el("p", "small", s.note); n.setAttribute("data-note", ""); $("blockquote+p", box).after(n); }
    return box;
  };
  const open = (i, quick) => {
    const b = $$(".cup", cups)[i], c = at(i), up = el("span", "up"); up.append(face(i)); $(".flip", b).append(up);
    b.classList.add("open"); if (quick) b.classList.add("still"); b.disabled = true; b.setAttribute("aria-label", `${c.label}, ${c.no}`);
    $(".tagline", b).replaceChildren(el("b", "", c.brand.split(" ")[0]), el("span", "num", "…" + c.no.slice(-4)));
  };
  function flip(i, quick) {
    if (!g || g.done || g.open.includes(i) || !g.row[i]) return;
    const c = at(i), hit = g.open.find((k) => kinCups(at(k), c)), who = g.seats[mine()], before = g.open.map(at);
    open(i, quick); g.open.push(i);
    if (hit != null) { finish(hit, i, who, quick); return; }
    if (!quick) { react.textContent = word(c, before); card.replaceChildren(cardOf(i)); next(); }
  }
  const lock = (on) => $$(".cup:not(.open)", cups).forEach((x) => { x.disabled = on; });
  function next() {
    save(); turnRow(); $("#hand").hidden = $("#mix").hidden = !g.open.length; clearTimeout(wait); lock(theirs());
    if (theirs() && party.hidden) wait = setTimeout(() => { // 이름을 적는 동안에는 뒤집지 않는다
      const focus = document.activeElement, ours = focus === document.body || cups.contains(focus);
      flip(shuffled(g.row.map((_, i) => i).filter((i) => !g.open.includes(i)), g.seed + g.open.length)[0]);
      if (!g.done && ours) $(".cup:not(.open)", cups)?.focus({ preventScroll: true });
    }, CALM ? 700 : 1300);
  }
  function finish(a, b, who, quick) {
    const n = g.open.length, run = g;
    g.done = true; clearTimeout(wait); lock(true); save();
    [a, b].forEach((i) => $$(".cup", cups)[i].classList.add("kin"));
    if (!quick) { react.textContent = `형제입니다. ${tail(at(a).label, "과", "와")} 번호가 같습니다.`; const v = read(); v.log = [{ k: g.deck.field, w: g.week, at: n, who, day: today() }, ...v.log].slice(0, 60); write(v); logRows(); }
    if (quick || CALM) ending(a, b, who, n, true); else wait = setTimeout(() => { if (run === g) ending(a, b, who, n); }, 520); // 마지막 장이 다 돌아선 다음
  }
  /** 만난 둘이 놓여 있던 자리에서 튀어나와 맞대지고 도장이 찍힌다. */
  function ending(a, b, who, n, still) {
    const two = [at(a), at(b)], from = [a, b].map((i) => $$(".cup .flip", cups)[i].getBoundingClientRect()), run = g;
    const line = g.guest && g.solo ? (who === "나" ? "오늘은 보낸 사람이 삽니다" : "보낸 사람은 오늘 안 삽니다") : `오늘은 ${buys(who)}`, pack = g.deck.pack;
    const other = two.some((c) => c.other), look = `${pack}마다 번호가 다를 수 있으니 뒷면을 보세요.`; // 같은 이름이 다른 번호로도 올라 있으면 손에 든 것은 형제가 아닐 수 있다
    const packs = [a, b].map((i, k) => { const x = el("div", "hit " + "ab"[k]); x.append(face(i)); return x; });
    clash.replaceChildren(...packs, bit("seal"));
    const rows = two.map((c) => { const p = el("p", "who"), dot = el("i", "dot"), o = el("ol"); dot.style.background = c.tone; p.append(dot, c.label); o.append(...[...c.no].map((d) => el("li", "", d))); o.setAttribute("aria-hidden", "true"); return [p, o]; });
    digits.replaceChildren(...rows[0], rows[1][1], rows[1][0], el("span", "sr", `두 번호의 앞 11자리: ${two[0].no}`));
    $("#who").textContent = line;
    $("#met").textContent = other ? `둘 다 ${two[0].maker}에 번호 앞 11자리가 같은 등록이 있습니다. ${look}` : `둘 다 ${two[0].maker}에 올라 있습니다.`;
    $("#met-week").replaceChildren(...el("p", "", `${g.week} 주, ${n}번째 ${g.deck.pack}에서 만남`).childNodes);
    const [x, y] = two.map((c) => c.member), pair = P.pairs[`${x} ${y} ${two[0].no}`] || P.pairs[`${y} ${x} ${two[0].no}`], to = $("#to-pair");
    to.href = pair || `${BASE}/check/#${new URLSearchParams({ a: `${two[0].no}-${two[0].tail}`, b: `${two[1].no}-${two[1].tail}` })}`;
    react.textContent = told.textContent = ""; $("#play-on").hidden = true; $("#sent").textContent = ""; $("#paper").hidden = true;
    cups.hidden = true; clash.hidden = digits.hidden = $("#end").hidden = false; stage.classList.add("over"); card.replaceChildren(cardOf(a), cardOf(b)); $("#next").append(...extras); $("#hand").hidden = $("#mix").hidden = true;
    stage.scrollIntoView({ block: "start", behavior: "instant" });
    const landed = () => { if (run !== g) return; clash.classList.add("landed"); $("#who").focus({ preventScroll: true }); try { if (!CALM && !still) navigator.vibrate?.(18); } catch { /* 떨림이 없어도 된다 */ } };
    if (still || CALM || !packs[0].animate) landed();
    else {
      packs.forEach((p, k) => { const r = p.getBoundingClientRect(), f = from[k], size = f.width / r.width; p.animate([{ transform: `translate(${f.left - r.left}px,${f.top - r.top}px) scale(${size})` }, { transform: `translate(${k ? 14 : -14}px,-10px) scale(1.06)`, offset: .7 }, { transform: "none" }], { duration: 380, easing: "cubic-bezier(.3,.1,.2,1)" }); });
      setTimeout(landed, 380);
    }
    /* 보낼 그림은 미리 그려 둔다. 누른 뒤에 그리면 휴대폰이 보내기 창을 막는다 */
    g.paper = null;
    const quote = (i) => { const s = at(i).says[g.row[i].say]; return { name: at(i).label, text: s.text, src: `${s.ai}, ${s.week} 주`, tone: at(i).tone }; };
    const x2 = { head: line, key: two[0].no, what: "번호 앞 11자리", maker: two[0].maker, care: `GenRank ${g.week} 주까지의 답과 등록 기록으로 견줬습니다. ${other ? look : "실제 제조원은 제품 뒷면에서 확인하세요."}`, a: quote(a), b: quote(b) };
    g.text = `${line}. ${tail(two[0].label, "과", "와")} ${tail(two[1].label, "은", "는")} 상표는 다른데 번호 앞 11자리가 ${other ? `같은 등록이 있습니다. ${look}` : "같습니다."} 출처: GenRank.com`;
    g.name = `${two[0].label}, ${two[1].label}`;
    (async () => { try { await document.fonts.load("800 72px Title", line); } catch { /* 제목 글꼴이 없으면 기기 글꼴로 그린다 */ } drawPaper(x2).toBlob((blob) => { if (blob) run.paper = new File([blob], "형제확인서.png", { type: "image/png" }); }, "image/png"); })();
  }
  $("#send").addEventListener("click", async () => {
    const out = $("#sent"), url = link(true), file = g.paper, fig = $("#paper");
    if (file && navigator.canShare?.({ files: [file], text: g.text })) {
      try { await navigator.share({ files: [file], text: `${g.text}\n${url}` }); return; } catch (e) { if (e.name === "AbortError") return; }
    }
    await send(g.text, url, out);
    if (!file) return;
    const img = $("img", fig) || new Image(); // 그림을 바로 보내지 못하는 브라우저에는 저장할 그림을 보인다
    if (img.src) URL.revokeObjectURL(img.src);
    img.width = 1080; img.height = 1440; img.alt = `형제 확인서. ${$("#who").textContent}. ${g.name}. 출처: GenRank.com`; img.src = $(".save", fig).href = URL.createObjectURL(file);
    if (!img.parentNode) fig.prepend(img);
    fig.hidden = false;
  });
  /** 이 놀이의 주소. 이름과 뒤집은 차례는 # 뒤에 두어 서버로 가지 않는다. r은 끝난 결과라는 표시다. */
  const link = (over) => `${location.origin}${BASE}/play/#${new URLSearchParams({ k: g.deck.field, w: g.week, s: g.seed, ...(!g.solo && { n: g.seats.join(",") }), ...(g.open.length && { f: g.open.join(".") }), ...(over && { r: 1 }) })}`;
  /** 카드를 엎어 놓는다. done은 이미 뒤집은 차례, how는 받은 것(got)인지 결과만 보는 것(guest)인지. */
  function deal(field, week, seed, names, done = [], how = {}) {
    const deck = deckOf(field) || P.decks[0], b = deck.boards.find((x) => x.week === week) || deck.boards[0], pack = deck.pack;
    clearTimeout(wait);
    g = { deck, week: b.week, seed, solo: names.length < 2, seats: names.length < 2 ? ME : names, row: shuffled(b.cards, seed), open: [], done: false, got: !!how.got, guest: !!how.guest };
    if (!g.guest && location.hash) history.replaceState(null, "", location.pathname); // 새로 고치면 하던 놀이가 이어지게
    const focus = document.activeElement;
    if ($("#next").contains(tools)) { $(".rule", stage).append(decks); card.after(tools, told, party); if (extras.some((x) => x.contains(focus))) focus.focus({ preventScroll: true }); }
    stage.classList.remove("over"); clash.classList.remove("landed"); clash.replaceChildren(); clash.hidden = digits.hidden = $("#end").hidden = true; cups.hidden = $("#play-on").hidden = false;
    card.replaceChildren(); told.textContent = ""; party.hidden = true; $("#party-open").setAttribute("aria-expanded", "false"); $("#alone").hidden = g.solo;
    $$("[data-deck]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.deck === deck.field))); $$("[data-rows]").forEach((x) => { x.hidden = x.dataset.rows !== deck.field; });
    $("#kinds").textContent = b.kinds; $("#many").textContent = `번호마다 하나씩 ${pack} ${b.n}개`; $("#when").replaceChildren(...el("p", "", `${b.week} 주에 ${b.named}가지${b.before ? `, 앞선 주에 ${b.before}가지` : ""}`).childNodes); $("#drew").textContent = deck.note; $("#ask").href = deck.ask;
    cups.replaceChildren(...g.row.map((_, i) => { const li = el("li"), x = el("button", "cup"), f = el("span", "flip"), down = el("span", "down"); x.type = "button"; x.setAttribute("aria-label", `엎어진 ${pack} ${i + 1}번`); down.append(drawing($(`template[data-shut="${deck.field}"]`))); f.append(down); x.append(f, el("span", "tagline", `${i + 1}번`)); x.addEventListener("click", () => { if (!theirs()) flip(i); }); li.append(x); return li; }));
    const row = $("#seats"); row.hidden = g.solo; row.replaceChildren(...g.seats.map((n) => el("li", "", n)));
    react.textContent = `${tail(pack, "을", "를")} 하나 누르면 시작합니다.`;
    for (const i of done) flip(i, true);
    heldRow();
    if (g.done) return;
    if (g.open.length) { const i = g.open.at(-1); react.textContent = word(at(i), g.open.slice(0, -1).map(at)); card.replaceChildren(cardOf(i)); }
    next();
  }
  /** 새로 엎어 놓고 그 자리로 간다. */
  const again = (field, week, names = g.solo ? [] : g.seats) => { deal(field, week, seedNow(), names); stage.scrollIntoView({ block: "start" }); $(".cup", cups).focus({ preventScroll: true }); };
  /** 주마다 내 기록 한 줄: 몇 번 했고 지난번에 누가 샀는지. */
  function logRows() {
    const { log } = read();
    $$("[data-rows]").forEach((box) => $$("[data-week]", box).forEach((li) => { const x = log.filter((y) => y.k === box.dataset.rows && y.w === li.dataset.week); $(".mine", li).textContent = x.length ? `${x.length}번 했습니다. 지난번에는 ${x[0].at}번째에 만나 ${x[0].who === "나" ? "내가" : tail(x[0].who, "이", "가")} 샀습니다.` : ""; }));
    $("#log-wipe").hidden = !log.length && !read().names.length;
  }
  const cells = $$("[name=who]", party);
  $("#party-open").addEventListener("click", (e) => {
    party.hidden = !party.hidden; e.currentTarget.setAttribute("aria-expanded", String(!party.hidden));
    if (party.hidden) { if (!g.done) next(); return; }
    clearTimeout(wait); read().names.forEach((n, i) => { cells[i].value ||= n; cells[i].hidden = false; }); $("#more-who").hidden = cells.every((x) => !x.hidden); cells[0].focus();
  });
  $("#more-who").addEventListener("click", (e) => { const x = cells.find((y) => y.hidden); if (x) { x.hidden = false; x.focus(); } e.currentTarget.hidden = cells.every((y) => !y.hidden); });
  party.addEventListener("submit", (e) => {
    e.preventDefault();
    const names = cells.filter((x) => !x.hidden).map((x) => cleanNames([x.value])[0] || ORDER[cells.indexOf(x)]), v = read();
    v.names = names; write(v); again(g.deck.field, g.week, names); logRows();
  });
  $("#alone").addEventListener("click", () => again(g.deck.field, g.week, []));
  $("#once").addEventListener("click", () => again(g.deck.field, g.week, g.guest ? [] : undefined));
  $("#mix").addEventListener("click", () => again(g.deck.field, g.week));
  $("#held").addEventListener("click", () => { const v = read(), h = v.held; v.held = null; write(v); if (h) deal(h.k, h.w, h.s, h.n, h.f, { got: h.got }); stage.scrollIntoView({ block: "start" }); });
  $("#hand").addEventListener("click", () => send(`내가 뒤집던 ${g.deck.name}, 이어서 뒤집어 보세요. 상표는 다른데 번호 앞 11자리가 같은 둘을 찾은 사람이 커피를 삽니다.`, link(false), told));
  $$("[data-deck]").forEach((x) => x.addEventListener("click", () => { if (x.dataset.deck === g.deck.field && !g.done) return; const over = g.done; putAside(); deal(x.dataset.deck, "", seedNow(), g.solo || g.guest ? [] : g.seats); if (over) stage.scrollIntoView({ block: "start" }); }));
  $$("[data-play]").forEach((x) => x.addEventListener("click", () => { putAside(); again(x.closest("[data-rows]").dataset.rows, x.dataset.play); }));
  $("#log-wipe").addEventListener("click", () => { // 기록, 이름, 하던 놀이까지 모두 지운다. 지금 화면의 것도 다시 적지 않는다
    try { localStorage.removeItem(PLAY_KEY); } catch { /* 막혀 있으면 지울 것도 없다 */ }
    g.forgot = true; cells.forEach((x, i) => { x.value = ""; x.hidden = i > 1; }); logRows(); heldRow();
  });
  /** 받은 주소(# 뒤), 하던 놀이, 새 놀이 차례로 연다. */
  const start = () => {
    const h = location.hash.startsWith("#k=") && new URLSearchParams(location.hash.slice(1));
    if (h) {
      const x = goodNow({ k: h.get("k"), w: h.get("w"), s: /^\d{1,9}$/.test(h.get("s") || "") ? +h.get("s") : -1, n: (h.get("n") || "").split(","), f: h.get("f") ? h.get("f").split(".").map((n) => (/^\d{1,2}$/.test(n) ? +n : -1)) : [] });
      putAside();
      if (!x) { deal(h.get("k"), "", seedNow(), []); told.textContent = "주소에 적힌 놀이를 찾지 못해 새로 놓았습니다."; return; }
      deal(x.k, x.w, x.s, x.n, x.f, { got: true, guest: h.get("r") === "1" });
      if (!g.done && g.guest) { g.guest = false; history.replaceState(null, "", location.pathname); save(); } // 결과라고 적혔지만 아직 끝나지 않은 것
      if (!g.done) told.textContent = g.open.length ? "받은 놀이를 이어서 합니다." : "받은 놀이입니다. 보낸 사람과 같은 자리에 놓였습니다.";
      return;
    }
    const { now } = read();
    if (now) { deal(now.k, now.w, now.s, now.n, now.f, { got: now.got }); if (!g.done) told.textContent = "하던 놀이를 이어서 합니다."; } else deal(P.decks[0].field, "", seedNow(), []);
  };
  start(); logRows();
  try { localStorage.setItem(PLAY_KEY + ":try", "1"); localStorage.removeItem(PLAY_KEY + ":try"); } catch { kept(false); told.textContent = LOST; }
  addEventListener("hashchange", () => { if (location.hash.startsWith("#k=")) start(); });
}
if ($("#play")) Play();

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
/* 접힌 주를 가리키는 주소(새 소식의 링크)로 오면 그 주를 편다 */
if (location.hash.startsWith("#w-")) { const t = document.getElementById(location.hash.slice(1)), box = t?.closest("details"); if (box) { box.open = true; t.scrollIntoView(); } }
/* 머리의 이번 주 줄은 바깥을 누르거나 Esc를 누르면 접힌다 */
{
  const bar = $(".weekbar");
  if (bar) { addEventListener("click", (e) => { if (bar.open && (!bar.contains(e.target) || e.target.closest('a[href^="#"]'))) bar.open = false; }); addEventListener("keydown", (e) => { if (e.key === "Escape" && bar.open) { bar.open = false; $("summary", bar).focus(); } }); }
}

/* ── 상태 띠와 오프라인 */
/* 새 주는 일요일에 나오고 이 사이트는 월·화에 받는다. 열흘이 넘도록 새 주가 없으면 받지 못한 것이다 */
{ const days = (Date.now() - Date.parse(WEEK)) / 864e5; if (days >= 10) tell("old-week", true, Math.floor(days / 7)); }
const net = () => { tell("offline", !navigator.onLine); };
addEventListener("online", net); addEventListener("offline", net); net();
if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register(BASE + "/sw.js").catch(() => { /* 못 켜도 화면은 그대로 된다 */ });
/* 인터넷이 느려 보관본이 나온 쪽이면 그렇다고 알린다. 서비스 워커에게 물어본다 */
if (navigator.serviceWorker?.controller && navigator.onLine) {
  navigator.serviceWorker.addEventListener("message", (e) => { if (e.data === "kept") tell("kept-copy"); });
  navigator.serviceWorker.startMessages();
  navigator.serviceWorker.controller.postMessage(location.pathname);
}

/* ── 업소 쪽의 [지금 할 일]. 비추기 결과의 것은 scan.js가 결과를 그릴 때 켠다 */
if (document.body.classList.contains("house")) $$(".price-now").forEach((form) => priceNow(form));
