// 매장 지하처럼 전파가 약한 곳에서도 맞대기가 열리게 한다. 새 것을 먼저 받되, 2.5초 안에 답이 없거나 끊겨 있으면 보관본을 쓴다. 보관본도 없으면 10초 뒤에 안내 쪽을 준다.
const BASE = "__BASE__", KEEP = "kin-__BUILD__", WAIT = 2500, GIVE_UP = 10000;
const CORE = ["/", "/check/", "/play/", "/note/", "/where/", "/offline.html", "/assets/style.css", "/assets/app.js", "/assets/regs.json", "/assets/title.woff2", "/assets/wordmark.svg", "/assets/icon.svg", "__PHOTOS__"].map((p) => BASE + p);
self.addEventListener("install", (e) => e.waitUntil(caches.open(KEEP).then((c) => c.addAll(CORE.map((p) => new Request(p, { cache: "reload" })))).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("kin-") && k !== KEEP).map((k) => caches.delete(k)))).then(() => self.clients.claim())));

let late = 0; // 마지막으로 기다리다 만 때. 한 번 늦었으면 20초 동안은 그 쪽의 모양과 스크립트까지 또 기다리지 않는다
const shownOld = new Set(); // 보관본으로 보여 준 쪽
const after = (ms, value) => new Promise((r) => setTimeout(() => r(value), ms));

async function answer(req, path, net) {
  const kept = await caches.match(path), page = req.mode === "navigate";
  if (kept) {
    const slow = Date.now() - late < 20000 && !page;
    const got = await Promise.race([net.then((r) => (r.status >= 500 ? kept : r), () => kept), after(slow ? 0 : WAIT, "late")]);
    if (got === "late") late = Date.now();
    if (page) { if (got === "late" || got === kept) shownOld.add(path); else shownOld.delete(path); }
    return got === "late" ? kept : got;
  }
  if (!page) return net.catch(() => Response.error()); // 그림 자리에 글을 주지 않는다
  const got = await Promise.race([net.catch(() => null), after(GIVE_UP, null)]);
  if (got) return got;
  const note = await caches.match(BASE + "/offline.html");
  return note ? new Response(note.body, { status: 503, headers: note.headers }) : Response.error();
}
self.addEventListener("message", (e) => { if (shownOld.has(e.data)) e.source.postMessage("kept"); });
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  const net = fetch(e.request).then(async (r) => {
    if (r.ok) { const copy = r.clone(); await caches.open(KEEP).then((c) => c.put(u.pathname, copy)).catch(() => { /* 자리가 없어도 화면은 연다 */ }); }
    return r;
  });
  e.waitUntil(net.catch(() => { /* 끊김은 answer가 다룬다 */ })); // 보관본을 보인 뒤에도 새 것은 마저 받아 둔다
  e.respondWith(answer(e.request, u.pathname, net));
});
