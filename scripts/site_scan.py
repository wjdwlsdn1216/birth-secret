"""뒷면 번호로 찾는 쪽 /scan/과, 그 쪽이 받는 작은 조각을 만든다. 자료는 data/scan/ 묶음(build_scan.py)과 가족 자료(data/siblings.json)에서 온다. 둘을 합치는 규칙은 scan_join.py에 있다.

조각 (site/scan/{판}/ 아래. 서버 없이 주소만으로 받는다. 판은 조각 내용의 sha256 앞 10자리라, 자료가 바뀌면 주소도 바뀌어 옛 조각과 새 조각이 섞이지 않는다)
- i.json        : 색인. 등록 업소번호 전부(앞 번호와의 차이를 36진수로), 업소 조각과 이름 조각이 어디서 시작하는지, 식품 유형 이름
- h/{차례}.json : 업소 조각. 업소번호 → n 이름, a 위치(시도와 시군구), c 등록 제품 수, t 등록된 뒷번호의 범위(1-30,32 꼴), i 제품 일부, o와 w 가장 오래된 등록과 가장 최근 등록 [이름, 해],
                  m AI가 권한 제품(n 이름, s [slug, 이름]…, r [등록 제품명, 뒷번호, 가족 자료의 제품인데 이 등록은 이름으로만 이었으면 1]…, q [질문, AI, 인용, 주]…, c 가족 자료의 [답 수, 첫 주, 마지막 주]), q 질문 글, g 상표가 둘 이상일 때 찾은 것(b 상표들, t 그 제품을 권한 답 수, y 그 가운데 업소 이름을 적은 답 수, c 업소의 핵심 이름), f 이 사이트에 번호 쪽이 있으면 1
- n/{차례}.json : 이름 조각. 업소번호 → {뒷번호: "유형 차례:제품명"}. 등록 제품 전부가 들어 있다. 큰 업소는 여러 조각에 나뉜다
- k.json        : 식품 유형 → AI가 권한 제품이 있는 업소. AI가 권한 제품이 없는 업소를 봤을 때만 받는다
- ai.json       : AI가 권한 제품이 있는 업소 → 그 이름들. 수첩이 담아 둔 집의 달라진 것을 볼 때만 받는다
- b/{끝 3자리}.json : 바코드 → 묶음의 줄 그대로. 바코드를 읽었을 때만 받는다

나누는 법: 업소번호 차례로 세워 두고 정한 크기(HOME_MAX, NAME_MAX)가 찰 때마다 자른다. 색인에 조각마다 첫 업소가 적혀 있어 어느 조각인지 바로 안다.
받는 차례: 색인 → 앞 11자리가 색인에 있으면 그 업소 조각 → 뒷번호가 범위 안에 있으면 그 이름 조각. 읽은 숫자가 틀리면 색인에서 걸러져 아무것도 더 받지 않는다.
한 번 찾을 때(번호 둘인 포장까지) 받는 양은 압축하기 전으로 세어 300KB를 넘지 않는다(ONCE, check_site.py가 잰다).
"""
import bisect
import gzip
import hashlib
import json
import shutil

import scan_join as join
from site_art import ic, seal
from site_core import GR, NAME, OUT, ROOT, SRC, cell, e, gr_entity, gr_q_url, home_url, load, out_text, page, scan_facts, section, url

DATA, SHOTS, VENDOR = ROOT / "data" / "scan", ROOT / "static" / "scan", SRC / "vendor" / "tesseract"
HOME_MAX, NAME_MAX, ONCE = 28_000, 28_000, 300_000
ENGINE = ("tesseract.min.js", "worker.min.js", "tesseract-core-simd-lstm.wasm.js", "tesseract-core-lstm.wasm.js", "eng.traineddata.gz")  # 읽는 도구. 받은 그대로인지 SHA256SUMS와 견준다(README '번호를 읽는 도구')
SAMPLES = {  # 보기 제품: 사진, 번호가 있는 자리(가운데 x, y와 번호 줄의 너비, 사진의 화소), 미리 읽어 둔 번호, 단추에 적을 말. 도구가 정말 이 번호로 읽는지는 walk_scan.py가 본다
    "teabag": ((496, 814, 445), ["19800347002603"], "포장이 없으면 티백 사진으로 해 보기"),
    "yeonduring": ((640, 147, 620), ["2018059649858", "2022085736419"], "번호가 둘 적힌 봉지로 해 보기"),
}

read, homes = join.read, join.homes
LIQUID = r"음료|주스|탄산|액상|커피|두유|우유|유산균|발효유|생수|샘물|주류|맥주|소주|탁주|약주|와인|과실주|간장|식초|기름|유$"  # 100ml 값으로 셀 식품 유형. 나머지는 100g. scan.js도 이것을 받아 쓴다
VERSION = ""  # 이번에 만든 조각의 판. pieces()가 채운다
tight = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def base36(n):
    out = ""
    while n:
        n, k = divmod(n, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[k] + out
    return out or "0"


def ranges(tails):
    """뒷번호들을 범위로 줄인다. 1,2,3,7 → 1-3,7. 0으로 시작하는 것은 글자 그대로 둔다."""
    nums, out, i = sorted(int(t) for t in tails if t[0] != "0"), [], 0
    while i < len(nums):
        k = i
        while k + 1 < len(nums) and nums[k + 1] == nums[k] + 1:
            k += 1
        out.append(str(nums[i]) if i == k else f"{nums[i]}-{nums[k]}")
        i = k + 1
    return ",".join(out + sorted(t for t in tails if t[0] == "0"))


def every_name(numbers):
    """업소마다 [(뒷번호, 유형 차례, 제품명)]. 앞 11자리가 업소번호와 다른 등록은 번호로 찾아갈 길이 없어 뺀다."""
    lines = gzip.decompress((DATA / "names.txt.gz").read_bytes()).decode("utf-8").splitlines()
    for (h, tails), line in zip(numbers.items(), lines):
        kind, row = "", []
        for t, x in zip(tails.split(","), line.split("\t")):
            k, name = x.split(":", 1)
            kind = k or kind
            if t[0] != "=":
                row.append((t, kind, name))
        yield h, row


def slim(x):
    """scan_join이 모은 제품 하나를 조각에 넣을 꼴로."""
    return {"n": x["names"][0][1], "s": x["names"], "r": [[name, tail] + ([1] if x["kin"] and tail in x["named"] else []) for tail, name in x["regs"].items()], "q": x["q"]} | ({"c": x["kin"]} if x["kin"] else {})


def asks_of(x):
    return {q[0]: join.question(q[0]) for y in x for q in y["q"]}


def pieces():
    """조각을 모두 쓰고, 내용으로 판 이름을 정해 그 폴더에 둔다."""
    global VERSION
    folder, all_homes, numbers, items, rec = OUT / "scan" / "new", homes(), read("numbers.json"), join.items(), join.recommended()
    for d in ("h", "n", "b"):
        (folder / d).mkdir(parents=True, exist_ok=True)
    put = lambda name, x: (folder / name).write_text(x, encoding="utf-8", newline="\n")
    family = {k for k, f in load()["families"].items() if f["number"]}

    def pack(rows, limit, where):
        """(이름표, 글) 줄들을 크기가 찰 때마다 한 파일로. 파일마다 첫 이름표를 돌려준다. 같은 이름표가 이어지면 다음 파일로 넘어간다."""
        first, box, size = [], [], 0
        for key, text in rows:
            n = len(text.encode("utf-8")) + 1
            if box and size + n > limit:
                put(f"{where}/{len(first) - 1}.json", "{" + ",".join(box) + "}")
                box, size = [], 0
            if not box:
                first.append(key)
            box.append(text)
            size += n
        put(f"{where}/{len(first) - 1}.json", "{" + ",".join(box) + "}")
        return first

    def home_rows():
        for h, v in all_homes.items():  # 제품은 AI가 권한 것이 있는 업소는 24개, 나머지는 12개만 싣는다. 이름은 이름 조각에 다 있다
            m = rec.get(h, [])
            one = {"n": v["name"], "a": v["area"], "c": v["n"], "t": ranges([t for t in numbers[h].split(",") if t[0] != "="])}
            shown = [[" ".join(i[0].split()), i[1][11:], i[2], i[4]] for i in v["items"] if i[1].startswith(h)][:12 if not m else 24]
            one |= {k: [" ".join(v[x][0].split()), v[x][1][:4]] for k, x in (("o", "old"), ("w", "new")) if x in v and v["n"] > 1}
            one |= {"i": shown} | ({"m": [slim(x) for x in m], "q": asks_of(m)} if m else {}) | ({"f": 1} if h in family else {})
            find = join.finding(h) if m else None
            one |= {"g": {"b": find["brands"], "t": find["told"], "y": find["named"], "c": find["call"], "q": find["q"]}} if find else {}
            yield h, f'"{h}":{tight(one)}'

    def name_rows():
        for h, row in every_name(numbers):
            row.sort(key=lambda x: (len(x[0]), x[0]))
            box, size, start = [], 0, 0
            for t, k, name in row:
                x = f"{tight(t)}:{tight(k + ':' + name)}"
                if size + len(x.encode("utf-8")) > NAME_MAX - 40:
                    yield f"{h}-{row[start][0]}", f'"{h}":{{{",".join(box)}}}'
                    start, box, size = start + len(box), [], 0
                box.append(x)
                size += len(x.encode("utf-8")) + 1
            if box:
                yield f"{h}-{row[start][0]}", f'"{h}":{{{",".join(box)}}}'
    first_h, first_n = pack(home_rows(), HOME_MAX, "h"), pack(name_rows(), NAME_MAX, "n")
    ids = list(all_homes)
    gaps = ",".join(base36(int(b) - int(a)) for a, b in zip(["0"] + ids, ids))
    starts = [bisect.bisect_left(ids, h) for h in first_h]
    parts = [f"{bisect.bisect_left(ids, x[:11])}-{x[12:]}" for x in first_n]
    put("i.json", tight({"d": gaps, "h": starts, "n": ",".join(parts), "k": items["kinds"]}))
    kin = {}
    row = {no: k for h in rec for _, no, k, *_ in all_homes[h]["items"]}
    for h, got in rec.items():
        for x in got:
            k = next((row[h + tail] for tail in x["regs"] if h + tail in row), None)
            if k is not None:
                kin.setdefault(k, {}).setdefault(h, [all_homes[h]["name"], []])[1].append(x["names"][0][1])
    put("k.json", tight({k: sorted(([h, *x] for h, x in v.items()), key=lambda x: (-len(x[2]), x[0])) for k, v in sorted(kin.items())}))
    put("ai.json", tight({h: [x["names"][0][1] for x in got] for h, got in rec.items()}))
    bars = {}
    for d in "0123456789":
        for b, row in read(f"barcodes/{d}.json").items():
            bars.setdefault(b[-3:], {})[b] = row
    for t, v in bars.items():
        put(f"b/{t}.json", tight(v))
    stamp = hashlib.sha256()
    for f in sorted(folder.rglob("*.json")):
        stamp.update(f.relative_to(folder).as_posix().encode() + hashlib.sha256(f.read_bytes()).digest())
    VERSION = stamp.hexdigest()[:10]
    folder.rename(folder.with_name(VERSION))


def made():
    """만들어 둔 조각의 폴더. 판은 하나뿐이다."""
    return next(p for p in (OUT / "scan").iterdir() if p.is_dir())


def engine():
    """읽는 도구를 옮긴다. 파일이 받은 그대로가 아니면 멈춘다."""
    folder = OUT / "vendor" / "tesseract"
    folder.mkdir(parents=True)
    want = dict(line.split("  ")[::-1] for line in (VENDOR / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
    for name in ENGINE:
        raw = (VENDOR / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != want[name]:
            raise SystemExit(f"읽는 도구 {name}가 받은 것과 다름")
        (folder / name).write_bytes(raw)
    for name in ("LICENSE", "LICENSE-core"):
        shutil.copy(VENDOR / name, folder / f"{name}.txt")
    for f in VENDOR.glob("*.LICENSE.txt"):  # 도구 파일의 머리글이 가리키는 라이선스 글
        shutil.copy(f, folder / f.name)


def upto():
    """비추기 결과에 실린 답 가운데 가장 최근 주. 이름으로 맞춘 자료와 가족 자료는 따로 새로워지므로 늦은 쪽을 고른다."""
    return max(scan_facts()["totals"]["week"], load()["latest_week"])


def settings():
    """scan.js가 쓰는 값. 화면에 글로 나오지 않는다."""
    size = lambda *names: sum((VENDOR / n).stat().st_size for n in names)
    t = scan_facts()["totals"]
    far = [k for k, f in load()["families"].items() if f["number"] and k not in homes()]  # 이 기록에는 없고 가족 쪽에는 있는 건강기능식품의 번호
    return {"gr": GR, "week": t["week"], "upto": upto(), "answers": t["answers"], "ver": VERSION, "health": far, "liquid": LIQUID, "engine": {"core": size("tesseract-core-lstm.wasm.js"), "simd": size("tesseract-core-simd-lstm.wasm.js"), "eng": size("eng.traineddata.gz")},
            "samples": {k: {"src": url(f"scan/{k}.webp"), "at": at, "nos": nos} for k, (at, nos, _) in SAMPLES.items()}}


def label():
    """켜기 전의 화면: 뒷면 표에서 번호 줄에 틀이 맞은 그림. 번호 자리는 모양만 그린다."""
    bar = lambda x, y, w: f'<path d="M{x} {y}h{w}"/>'
    lines = "".join(bar(x, y, w) for x, y, w in ((44, 40, 70), (140, 40, 150), (44, 128, 60), (128, 128, 178), (44, 152, 262), (44, 176, 240), (44, 200, 90), (150, 200, 120)))
    digits = "".join(f'<rect x="{138 + i * 12.6:g}" y="73" width="8" height="18" rx="2"/>' for i in range(13))
    return f'<svg class="tag-draw" viewBox="0 0 350 232" aria-hidden="true"><path class="sheet-back" d="M14 6h322v220H14z"/><g class="rows"><path d="M28 20h294v192H28zM28 60h294M28 106h294M126 20v86"/></g><g class="words">{lines}{bar(44, 82, 66)}</g><g class="nums">{digits}</g><path class="grip" d="M20 72V62h14M330 72V62h-14M20 94v10h14M330 94v10h-14"/></svg>'


def tops():
    """AI가 권한 제품이 많이 모인 업소 몇 곳."""
    out = []
    for i, x in enumerate(scan_facts()["top"]):
        first = x["items"][0]
        out.append(f"""<li data-gr><h3><a href="#no={x['no']}">{e(x['name'])}</a></h3><p class="small">{e(x['area']) + ", " if x['area'] else ""}등록 제품 {cell(f"scan.top.{i}.n")}개</p>
<p>AI가 권한 제품 <b>{cell(f"scan.top.{i}.ai")}개</b>: {e(", ".join(y["name"] for y in x["items"]))}</p><p class="src">{gr_entity(first["slug"], first["name"])}</p><p class="links"><a href="{home_url(x['no'])}">이 집의 제품과 AI의 말 모두 보기</a></p></li>""")
    return "".join(out)


def build_scan():
    import site_home  # 저쪽이 이 파일을 먼저 읽는다
    d = scan_facts()["totals"]
    pieces()
    engine()
    for name in SAMPLES:
        shutil.copy(SHOTS / f"{name}.webp", OUT / "scan" / f"{name}.webp")
    shutil.copy(SHOTS / "qr.svg", OUT / "scan" / "qr.svg")
    for name in ("scan.js", "scan.css"):
        shutil.copy(SRC / name, OUT / "assets" / name)
    total = lambda k: cell(f"scan.totals.{k}")
    q = scan_facts()["top"][0]["ask"]
    first, second = list(SAMPLES)
    body = f"""<section class="first scanning"><div class="wrap"><div class="tool">
<div class="intro"><h1>뒷면 번호만 비추면 <br>만든 집이 나옵니다</h1><p>그 집에 등록된 다른 제품과, 그 가운데 AI가 권한 제품까지.</p></div>
<div class="scope" id="scope" data-state="idle"><div class="view" id="view" role="group" aria-label="번호를 비추는 자리">{label()}<video id="cam" playsinline muted hidden></video><canvas id="still" hidden></canvas><div class="aim" id="aim" hidden><b>품목보고번호 줄을 이 틀에</b></div><div class="load" id="load" hidden><i></i></div></div>
<p class="now" id="now">뒷면 표에서 ‘품목보고번호’ 줄을 찾으세요.</p><p class="sr" id="heard" role="status"></p><div class="help" id="help" role="alert" hidden></div>
<div class="keys" id="keys-idle"><button type="button" class="go" id="shoot" disabled>{ic("scan")}번호 비추기</button><button type="button" class="ghost" id="pick" disabled>사진으로</button><button type="button" class="ghost" id="type" disabled>번호 넣기</button><button type="button" class="ghost wide-key" id="try" data-sample="{first}" disabled>{SAMPLES[first][2]}</button></div>
<div class="keys" id="keys-live" hidden><button type="button" class="ghost" id="torch" aria-pressed="false" hidden>손전등 켜기</button><button type="button" class="ghost" id="zoom" aria-pressed="false" hidden>두 배로 보기</button><button type="button" class="ghost" id="small" hidden>틀 작게</button><button type="button" class="ghost" id="large" hidden>틀 크게</button><button type="button" class="ghost" id="stop">그만두기</button></div>
<input type="file" id="file" accept="image/*" hidden aria-label="뒷면 사진 고르기">
<form id="hand" hidden novalidate><label for="no">품목보고번호</label><input id="no" inputmode="numeric" autocomplete="off" maxlength="120" placeholder="19…, 20…" aria-describedby="no-told"><p class="small" id="no-told" role="status">앞 11자리만 넣어도 만든 집과 한 지붕의 제품이 나옵니다. 끝까지 넣으면 손에 든 제품이 맞는지도 확인합니다.</p><p class="acts"><button type="submit" class="go">출생 기록 찾기</button></p></form></div>
<p class="tool-size">번호 읽는 도구(약 7MB)는 처음 한 번만 받습니다.</p>
<p class="links under-tool"><a href="{url("where/")}">번호가 어디 있나요?</a></p>
<p class="small safe">카메라 영상과 사진은 이 기기 안에서만 읽습니다. 저장하거나 보내지 않습니다.</p>
<noscript><p class="banner">스크립트가 꺼져 있어 번호를 찾지 못합니다. 아래에 AI 답에서 찾은 집이 있습니다.</p></noscript></div>
<aside class="phone"><img src="{url('scan/qr.svg')}" alt="휴대폰으로 이 쪽을 여는 QR 코드" width="148" height="148"><p><b>휴대폰으로 여세요</b>카메라로 이 네모를 비추면 같은 쪽이 열립니다. 제품을 든 자리에서 바로 비출 수 있습니다.</p></aside></div></section>
<section class="record-wrap" id="record" hidden></section>
<section class="kept-wrap" id="mine" hidden></section>
{site_home.sample()}
{section(f'''<div class="flow" data-gr><h2>AI 답에서 <br>찾은 집</h2><p>{d["week"]} 주에 AI에게 먹을거리를 물은 질문 {total("questions")}개의 답 {total("answers")}편에서 권한 이름 {total("items")}개를 등록 제품 이름과 견줬습니다. 이름이 맞는 것은 {total("linked")}개, 그 제품이 등록된 업소는 <b>{total("homes_ai")}곳</b>입니다. {total("homes_ai_2")}곳에는 AI가 권한 제품이 둘 이상 모여 있습니다.</p>
<p class="src"><a class="gr" href="{gr_q_url(q["slug"])}">{out_text(q["text"])}</a></p></div><h3 class="gap">AI가 권한 제품이 가장 많이 모인 업소</h3><ul class="tops">{tops()}</ul><p class="acts all-homes"><a class="btn ghost" href="{home_url()}">AI가 권한 제품이 있는 집 모두 보기</a></p><p class="small">번호를 확인한 가족 자료와, 이름을 맞춰 본 자료를 합쳤습니다. 모인 수는 품질이나 판매 순위가 아닙니다. 상표가 달라도, 등록 기록에는 같은 업소입니다. 맛과 배합은 저마다 다릅니다.</p>''', "band", "tops")}
{section(f'''<div class="flow text"><h2>번호가 말해 주는 것</h2><ul class="dash"><li>식품 뒷면의 품목보고번호는 앞 11자리가 업소, 나머지가 제품을 가리킵니다. 등록 업소 {total("registry_homes")}곳, 제품 {total("registry")}개의 번호와 맞댑니다({d["fetched"]} 받음).</li><li>같은 번호가 두 번 이상 똑같이 읽혀야 제품을 보입니다. 끝이 가려진 번호일 수 있으면 세 번 이상 읽습니다. 앞 11자리만 거듭 맞거나 뒷번호가 빛에 날아갔으면 업소까지만 보입니다. 그래도 잘못 읽을 수 있으니, 결과의 번호를 포장과 견줘 보세요.</li><li>AI 답과 제품은 이름을 맞춰 이었습니다. 맞춘 등록 제품명을 함께 적습니다. 상표 이름만 말한 답과, 업소 세 곳을 넘게 걸친 이름은 잇지 않았습니다. 두세 곳에 걸친 이름 {cell("scan.wide")}개는 업소마다 보입니다.</li><li>건강기능식품과 화장품, 술과 생수의 일부는 이 기록에 없습니다. 건강기능식품은 <a href="{url("check/")}">번호 맞대기</a>에서 봅니다.</li><li>위치는 바코드 기록에 주소가 있는 업소만 적습니다. 주소가 여러 곳이면 함께 적습니다.</li></ul>
<p class="acts"><button type="button" class="ghost" data-sample="{second}" disabled>{SAMPLES[second][2]}</button></p></div>''', "", "how")}
<template id="now-box">{site_home.now_box([], "ml", 3)}</template><template id="stamp">{seal("seal", "born")}</template><script type="application/json" id="scan-set">{tight(settings()).replace("</", "<" + chr(92) + "/")}</script>"""
    page("scan/", f"뒷면 번호만 비추면 만든 집이 나옵니다 | {NAME}", f"식품 뒷면의 품목보고번호를 휴대폰으로 비추면 어느 집에서 만들었는지, 한 지붕에 등록된 다른 제품은 무엇인지, 그 가운데 AI가 권한 제품이 나옵니다. {d['week']} 주 AI 답 {d['answers']:,}편과 등록 업소 {d['registry_homes']:,}곳을 이었습니다.", body, og="og/scan.png", cls="scan", scripts=("scan.js",), styles=("scan.css",), week=d["week"], checked=f"{d['fetched']} 받음")
