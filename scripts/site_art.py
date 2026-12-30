"""직접 그린 SVG: 포장(컵, 종이팩, 봉지, 상자)의 앞뒤, 붉은 도장, 선 아이콘, 사진 위의 붉은 테, 번호가 있는 곳 그림. 남의 그림이나 상표 그림은 쓰지 않는다."""
import json
from itertools import count

from site_core import SRC, e

LETTERS = json.loads((SRC / "letters.json").read_text(encoding="utf-8"))
INK, CREAM, WHITE, SEAL = "#1F1B16", "#F7F2E6", "#FFFEFB", "#B8232F"
# 왼쪽(a)은 구운 멸치의 청록, 오른쪽(b)은 육수 봉투의 황토: 바탕, 어두운 쪽, 접힌 곳, 글자
TONE = {"a": ("#3F5C5A", "#32494A", "#263A3B", "#FBFAF6"), "b": ("#D6B27A", "#C39B5F", "#8C6A35", INK)}
# 놀이에서는 상표마다 색이 갈린다. 위의 두 색에, 매대에서 고른 간장, 쑥, 흙벽돌, 쪽, 보리, 팥의 빛을 더했다. 홀수째는 왼쪽 그림, 짝수째는 오른쪽 그림을 쓴다
TONE |= {"c": ("#5B4636", "#483628", "#33251A", "#FBFAF6"), "d": ("#A9B08A", "#8F9770", "#626A45", INK), "e": ("#B9744E", "#9E5E3B", "#6F3F25", "#FFFEFB"), "f": ("#B7C4C8", "#98A9AE", "#647A80", INK), "g": ("#6C7341", "#565C32", "#3D4222", "#FBFAF6"), "h": ("#EADFC6", "#D3C4A2", "#9A8760", INK), "n": ("#DDD3BF", "#C9BDA6", "#9C917F", INK)}
TONES = "abcdefgh"
_id = count(1)

# ── 아이콘 한 벌: 24칸, 선 1.75, 둥근 끝, 채우지 않는다
ICON = {
    "match": '<path d="M3.5 5.5h6v13h-6zM14.5 5.5h6v13h-6z"/><path d="M3.5 8.5h6M14.5 8.5h6M9.5 12h5M9.5 15h5"/>',
    "note": '<path d="M6.5 3.5h11a1.5 1.5 0 0 1 1.5 1.5v14a1.5 1.5 0 0 1-1.5 1.5h-11z"/><path d="M4 7.5h4M4 12h4M4 16.5h4M11.5 8.5h4.5M11.5 12h4.5"/>',
    "where": '<path d="M19.5 10V5A1.5 1.5 0 0 0 18 3.5H6A1.5 1.5 0 0 0 4.5 5v14A1.5 1.5 0 0 0 6 20.5h5"/><path d="M8 7.5h8M8 11h3.5"/><circle cx="15.5" cy="15" r="3.5"/><path d="m18 17.5 3 3"/>',
    "found": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5M7.8 10.7l2 2 3.5-4"/>',
    "ingredient": '<path d="M4 12.5h16a8 8 0 0 1-5 7.5H9a8 8 0 0 1-5-7.5z"/><path d="M8 9.5c-1.2-1.8 1.2-2.7 0-5M12 9.5c-1.2-1.8 1.2-2.7 0-5M16 9.5c-1.2-1.8 1.2-2.7 0-5"/>',
    "scan": '<path d="M3.5 8V5A1.5 1.5 0 0 1 5 3.5h3M16 3.5h3A1.5 1.5 0 0 1 20.5 5v3M20.5 16v3a1.5 1.5 0 0 1-1.5 1.5h-3M8 20.5H5A1.5 1.5 0 0 1 3.5 19v-3"/><path d="M7 9.5v5M10.3 9.5v5M13.7 9.5v5M17 9.5v5"/>',
    "price": '<path d="M4 11.5V5.5A1.5 1.5 0 0 1 5.5 4h6l8.5 8.5a1.5 1.5 0 0 1 0 2L14.5 20a1.5 1.5 0 0 1-2 0z"/><circle cx="8.3" cy="8.3" r="1.3"/><path d="m11.5 14.5 3-3"/>',
    "calendar": '<path d="M5 5.5h14A1.5 1.5 0 0 1 20.5 7v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V7A1.5 1.5 0 0 1 5 5.5zM3.5 10h17M8 3.5v4M16 3.5v4"/><path d="M8 14h3M8 17h6"/>',
    "share": '<path d="M12 14.5v-11M8 7l4-3.5L16 7"/><path d="M8 10.5H6A1.5 1.5 0 0 0 4.5 12v7A1.5 1.5 0 0 0 6 20.5h12a1.5 1.5 0 0 0 1.5-1.5v-7a1.5 1.5 0 0 0-1.5-1.5h-2"/>',
    "go": '<path d="M4.5 12h15M13.5 6l6 6-6 6"/>',
    "back": '<path d="M14.5 5.5 8 12l6.5 6.5"/>',
    "out": '<path d="M8 16 17 7M9.5 6.5h8v8"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    # 분야: 컵커피, 단백질 음료 팩, 코인육수, 콜라겐 스틱, 유산균 통, 선크림 튜브, 생수병
    "coin": '<ellipse cx="12" cy="9" rx="8" ry="4.5"/><path d="M4 9v5c0 2.5 3.6 4.5 8 4.5s8-2 8-4.5V9"/><ellipse cx="12" cy="9" rx="2.6" ry="1.3"/>',
    "stick": '<path d="M5.5 4.5h4v15h-4zM14.5 4.5h4v15h-4z"/><path d="M5.5 7.5h4M14.5 7.5h4M5.5 17h4M14.5 17h4"/>',
    "capsule": '<path d="M8 3.5h8v3H8zM7 6.5h10a1.5 1.5 0 0 1 1.5 1.5v11a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 19V8A1.5 1.5 0 0 1 7 6.5z"/><path d="M5.5 11h13M5.5 16.5h13"/>',
    "tube": '<path d="M5.5 3.5h13l-2 13.5h-9zM8.5 17h7v3.5h-7z"/><path d="M6 6.5h12"/>',
    "cup": '<path d="M7 3.5h10l1 4H6zM6.8 7.5h10.4l-1.4 13H8.2z"/><path d="M7.3 12h9.4M7.8 16.5h8.4"/>',
    "carton": '<path d="M6.5 6.5h11v14h-11zM9.5 3.5h5v3h-5z"/><path d="M6.5 10.5h11M6.5 16.5h11"/>',
    "bottle": '<path d="M10 3.5h4V6l2.5 3v10a1.5 1.5 0 0 1-1.5 1.5H9A1.5 1.5 0 0 1 7.5 19V9L10 6z"/><path d="M7.5 11.5h9M7.5 16h9"/>',
}


def ic(name, cls=""):
    return f'<svg class="ic{" " + cls if cls else ""}" viewBox="0 0 24 24" aria-hidden="true">{ICON[name]}</svg>'


def dot(side):
    """왼쪽(청록), 오른쪽(황토)을 알리는 작은 네모."""
    return f'<i class="dot {side}"></i>'


# ── 컵, 종이팩, 봉지, 상자. 200x262 칸
BODY = "M13 11 Q100 7 187 11 L188.5 42 C185 49 185 55 187.5 62 C193 118 194 188 188 243 Q186 249 178 250 Q100 258 22 250 Q14 249 12 243 C6 188 7 118 12.5 62 C15 55 15 49 11.5 42 Z"
RIB = "".join(f"M{x} 13.5V35" for x in range(20, 184, 6))
SHADOW = f'<ellipse cx="100" cy="252" rx="88" ry="5" fill="{INK}" opacity=".16"/>'
FISH = '<g transform="{}"><path d="M0 0C10-9 34-10 52-2l12-7-3 10 5 8-14-4C34 12 10 9 0 0z" fill="#8FA3A6"/><path d="M4-1C16-7 34-7 50-1 34 1 16 2 4-1z" fill="#5F7679"/><circle cx="8" cy="-.5" r="1.6" fill="#1F1B16"/><path d="M15-4c2 3 2 5 0 8" stroke="#F4EEE1" stroke-width="1.3" fill="none"/><path d="M24 4l5-7M31 5l5-8M38 4l4-7" stroke="#B5703C" stroke-width="2" fill="none"/></g>'
STICK = '<g transform="{}"><path d="M0 0h20v70H0z" fill="{}"/><path d="M0 0h20v9H0zM0 61h20v9H0z" fill="{}"/><path d="M3 2v5M7 2v5M11 2v5M15 2v5M3 63v5M7 63v5M11 63v5M15 63v5" stroke="#FFFEFB" stroke-width="1" opacity=".6"/><path d="M10 24q6 8 0 13q-6-5 0-13z" fill="#FFFEFB" opacity=".9"/></g>'
CAP = '<g transform="{}"><rect x="0" y="0" width="38" height="16" rx="8" fill="#FFFEFB" stroke="#4B4137" stroke-width="1.5"/><path d="M19 0h11a8 8 0 0 1 0 16H19z" fill="{}"/><path d="M8 4h9" stroke="#CFC5B2" stroke-width="2" stroke-linecap="round"/></g>'

BEAN = '<g transform="{}"><ellipse rx="19" ry="13" fill="#6B4630"/><path d="M-17-2C-7-8 5 7 17 1" stroke="#3A251A" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M-10-7q6-3 12-2" stroke="#9A7051" stroke-width="2" fill="none" stroke-linecap="round"/></g>'
CUP = "M27 47H173L157 243Q156 251 147 251H53Q44 251 43 243Z"  # 아래로 좁아지는 컵 몸통


def lid(side):
    """컵 뚜껑."""
    base, dark, deep, _ = TONE[side]
    return f'<path d="M37 15Q38 9 45 9H155Q162 9 163 15L167 34H33Z" fill="{dark}"/><path d="M21 34H179Q183 34 183 38V45Q183 49 179 49H21Q17 49 17 45V38Q17 34 21 34Z" fill="{deep}"/><path d="M44 16H156" stroke="#fff" stroke-width="2.5" opacity=".25" stroke-linecap="round"/><path d="M24 41H176" stroke="#fff" stroke-width="1.6" opacity=".2"/><ellipse cx="135" cy="21" rx="10" ry="3" fill="{deep}"/>'


def shut(shape):
    """엎어 둔 컵, 봉지, 팩. 상표도 이름도 아직 보이지 않게, 색을 빼고 그린다."""
    i = next(_id)
    if shape == "cup":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{CUP}"/></clipPath></defs>{SHADOW}<g transform="rotate(180 100 131)"><g clip-path="url(#p{i})"><path d="{CUP}" fill="#FFFEFB"/><path d="M0 120H200V176H0Z" fill="#E7E0D1"/><path d="M156 40 143 262H200V40Z" fill="#8A7E6A" opacity=".16"/></g><path d="{CUP}" fill="none" stroke="{INK}" stroke-width="2" opacity=".5"/><path d="M37 15Q38 9 45 9H155Q162 9 163 15L167 34H33Z" fill="#C9BDA6"/><path d="M21 34H179Q183 34 183 38V45Q183 49 179 49H21Q17 49 17 45V38Q17 34 21 34Z" fill="#9C917F"/></g></svg>"""
    if shape == "carton":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch">{SHADOW}{carton_top("n")}<path d="M28 42H158V252H28Z" fill="{WHITE}"/><path d="M28 118H158V176H28Z" fill="#E7E0D1"/><path d="M28 42H158V252H28Z" fill="none" stroke="{INK}" stroke-width="2" opacity=".5"/></svg>"""
    return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{BODY}"/></clipPath></defs>{SHADOW}<g clip-path="url(#p{i})"><path d="{BODY}" fill="{WHITE}"/><path d="M0 0H200V37H0Z" fill="#C9BDA6"/><path d="M0 47H200M0 51.5H200" stroke="#CFC5B2" stroke-width="1.5"/><path d="M0 112H200V170H0Z" fill="#E7E0D1"/><path d="M183 37C177 90 183 160 178 262H200V37Z" fill="#8A7E6A" opacity=".16"/></g><path d="{BODY}" fill="none" stroke="{INK}" stroke-width="2" opacity=".5"/><circle cx="100" cy="24" r="6" fill="#F1ECE0"/></svg>"""


def carton_top(side):
    """종이팩 윗면과 돌려 여는 뚜껑."""
    base, dark, deep, _ = TONE[side]
    return f'<path d="M82 6H118V22H82Z" fill="{deep}"/><path d="M88 8V20M94 8V20M100 8V20M106 8V20M112 8V20" stroke="#fff" stroke-width="1.4" opacity=".28"/><path d="M28 42 42 20H172L158 42Z" fill="{dark}"/><path d="M158 42 172 20V236L158 252Z" fill="{deep}"/>'


def art(shape, side):
    """포장 앞면 아래쪽의 재료 그림. 실제 상표 그림이 아니라 분야를 알리는 그림이다."""
    base, dark, deep, _ = TONE[side]
    side = "ab"[TONES.index(side) % 2]
    if shape == "coin" and side == "a":  # 구운 멸치 두 마리와 고리 모양 육수
        return FISH.format("translate(43 171) rotate(-16)") + FISH.format("translate(52 196) rotate(-6)") + '<path d="M116 190v9c0 9 12 15 26 15s26-6 26-15v-9z" fill="#A9743F"/><ellipse cx="142" cy="190" rx="26" ry="15" fill="#D9AE74"/><ellipse cx="142" cy="190" rx="9.5" ry="5" fill="#7A5230"/><path d="M121 186c5-6 13-8 21-8" stroke="#F0D3A4" stroke-width="2.5" fill="none" stroke-linecap="round"/><g fill="#8A5A30"><circle cx="156" cy="184" r="1.3"/><circle cx="159" cy="193" r="1.3"/><circle cx="128" cy="195" r="1.3"/><circle cx="140" cy="200" r="1.3"/></g>'
    if shape == "coin":  # 김 오르는 냄비와 동그란 육수 한 알
        return '<path d="M76 163c-5-8 5-11 0-19M94 163c-5-8 5-11 0-19M112 163c-5-8 5-11 0-19" stroke="#A98C5C" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M44 176h-9a5 5 0 0 0 0 11h10M144 176h9a5 5 0 0 1 0 11h-10" fill="none" stroke="#4B4137" stroke-width="4"/><path d="M43 172h102l-6 34q-2 9-11 9H60q-9 0-11-9z" fill="#4B4137"/><path d="M57 180l4 26" stroke="#7A6C5C" stroke-width="3.5" stroke-linecap="round"/><ellipse cx="94" cy="172" rx="51" ry="9.5" fill="#6A5D4E"/><ellipse cx="94" cy="172.5" rx="45" ry="6.8" fill="#D99B4A"/><ellipse cx="80" cy="171.5" rx="9" ry="2.2" fill="#F1C988"/><path d="M132 206v6c0 5 9 9 19 9s19-4 19-9v-6z" fill="#B07C3F"/><ellipse cx="151" cy="206" rx="19" ry="9" fill="#E2BC83"/><path d="M144 206l5 3 9-6" stroke="#8A5A30" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    if shape == "stick":  # 낱개 봉지 세 개
        return "".join(STICK.format(t, c, dark) for t, c in (("translate(44 158) rotate(-10)", base), ("translate(86 150)", dark), ("translate(120 154) rotate(10)", base)))
    if shape == "capsule":  # 통과 캡슐
        return f'<path d="M50 158h42v9H50z" fill="{dark}"/><path d="M47 167h48q6 0 6 7v44q0 5-6 5H47q-6 0-6-5v-44q0-7 6-7z" fill="{base}"/><path d="M41 182h60v24H41z" fill="{CREAM}"/><path d="M50 190h42M50 197h28" stroke="{deep}" stroke-width="2.5" stroke-linecap="round"/>' + CAP.format("translate(112 198) rotate(-14)", base) + CAP.format("translate(118 172) rotate(16)", dark)
    if shape == "tube":  # 튜브와 해
        rays = "".join(f'<path d="M0-19v-7" transform="rotate({r})"/>' for r in range(0, 360, 45))
        return f'<path d="M50 150h44l-6 58H56z" fill="{base}"/><path d="M50 150h44l-1 7H51z" fill="{dark}"/><path d="M57 208h30v15H57z" fill="{dark}"/><path d="M61 170h22M62 178h14" stroke="{CREAM}" stroke-width="3" stroke-linecap="round"/><g transform="translate(136 184)" stroke="#D99B4A" stroke-width="3.5" stroke-linecap="round"><circle r="12" fill="#F1C988" stroke="#D99B4A" stroke-width="2.5"/>{rays}</g>'
    if shape == "cup" and side == "a":  # 볶은 커피콩 셋과 얼음 둘
        return '<g stroke="#8FA9AC" stroke-width="2" stroke-linejoin="round"><path d="M72 152l17-5 5 17-17 5z" fill="#E4EEEE"/><path d="M103 149l18 3-3 18-18-3z" fill="#F4F8F7"/><path d="M77 154l6-2M108 153l6 1" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/></g>' + "".join(BEAN.format(t) for t in ("translate(77 191) rotate(-24)", "translate(121 189) rotate(22)", "translate(99 210) rotate(-4)"))
    if shape == "cup":  # 코코아 조각과 우유갑
        return '<path d="M61 176l34-9 12 34-34 10z" fill="#6B4630"/><path d="M73 173l12 34M85 170l11 34M67 194l36-11" stroke="#4A2F20" stroke-width="2"/><path d="M61 176l34-9" stroke="#8F6447" stroke-width="2.5"/><g stroke="#8C6A35" stroke-width="2" stroke-linejoin="round"><path d="M112 170h29v40h-29z" fill="#FFFEFB"/><path d="M112 170l6-13h17l6 13z" fill="#F3E5CA"/><path d="M117 150h19v7h-19z" fill="#FFFEFB"/></g><path d="M113 188h27v13h-27z" fill="#8FA9AC"/>'
    if shape == "carton" and side == "a":  # 우유 방울과 바닐라 꽃
        petals = "".join(f'<path d="M0-3Q-11-15 0-25 11-15 0-3z" transform="rotate({r})"/>' for r in range(0, 360, 72))
        return f'<g transform="translate(77 188)" fill="#FFFEFB" stroke="{base}" stroke-width="2">{petals}<circle r="4.5" fill="#D99B4A" stroke="none"/></g><path d="M124 162q15 21 15 31a15 15 0 0 1-30 0q0-10 15-31z" fill="{base}"/><path d="M116 194q1 7 7 8" stroke="{CREAM}" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
    if shape == "carton":  # 곡물 이삭과 낟알
        ears = "".join(f'<path d="M0 {y}q-13-3-13-14 12 1 13 14zM0 {y}q13-3 13-14-12 1-13 14z"/>' for y in (-2, 11, 24))
        return f'<g transform="translate(78 180) rotate(-9)"><path d="M0-22V42" stroke="{deep}" stroke-width="2.4" fill="none"/><g fill="{base}" stroke="{deep}" stroke-width="1.3">{ears}<path d="M0-14q-7-7 0-17 7 10 0 17z"/></g></g><g fill="{dark}" stroke="{deep}" stroke-width="1.2"><ellipse cx="117" cy="196" rx="9" ry="5" transform="rotate(-20 117 196)"/><ellipse cx="134" cy="206" rx="9" ry="5" transform="rotate(14 134 206)"/><ellipse cx="113" cy="212" rx="9" ry="5"/><ellipse cx="131" cy="187" rx="9" ry="5" transform="rotate(32 131 187)"/></g>'
    raise KeyError(shape)


def em(text):
    """글의 폭(글자 크기의 몇 배인지). 한글 1, 숫자와 로마자 .57, 빈칸 .27."""
    return sum(1 if ord(c) > 0x2E80 else .27 if c == " " else .36 if c in "().,·" else .57 for c in text) * .955


def rows(text, room):
    """낱말 단위로 줄을 나눈다. 한 낱말이 너무 길면 글자에서 나눈다."""
    out = [""]
    for w in text.split():
        if out[-1] and em(out[-1] + " " + w) > room:
            out.append("")
        out[-1] = (out[-1] + " " + w).strip()
        while em(out[-1]) > room:
            cut = next(i for i in range(len(out[-1]), 0, -1) if em(out[-1][:i]) <= room)
            out[-1:] = [out[-1][:cut], out[-1][cut:]]
    return out


def fit(text, width, sizes, most):
    """줄 수가 most를 넘지 않는 가장 큰 글자 크기와 그때의 줄."""
    for s in sorted(sizes, key=lambda s: (any(em(w) > width / s for w in text.split()), -s)):  # 낱말이 가운데서 잘리지 않는 크기부터
        got = rows(text, width / s)
        if len(got) <= most:
            break
    return s, got[:most]


def front(shape, side, brand, name):
    base, dark, deep, ink = TONE[side]
    x = {"cup": 42, "carton": 38}.get(shape, 24)
    size, lines = fit(name, 118 if x > 24 else 152, (20, 18, 16, 14.5), 2 if brand else 3)
    text = f'<text x="{x}" y="75" font-size="14" font-weight="600" opacity=".92">{e(brand)}</text>' if brand else ""
    y = 99 if brand else 90 if len(lines) < 3 else 76
    text += "".join(f'<text x="{x}" y="{y + i * (size + 2):g}" font-size="{size}" font-weight="800">{e(t)}</text>' for i, t in enumerate(lines))
    i = next(_id)
    if shape == "cup":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{CUP}"/></clipPath></defs>{SHADOW}
<g clip-path="url(#p{i})"><path d="{CUP}" fill="{base}"/><path d="M0 134Q100 146 200 134V229Q100 239 0 229Z" fill="{CREAM}"/><path d="M0 134Q100 146 200 134M0 229Q100 239 200 229" stroke="{deep}" stroke-width="2" fill="none"/>{art(shape, side)}
<path d="M156 40 143 262H200V40Z" fill="{deep}" opacity=".2"/><path d="M33 50 49 246H54L38 50Z" fill="#fff" opacity=".28"/></g>{lid(side)}<g fill="{ink}">{text}</g></svg>"""
    if shape == "carton":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch">{SHADOW}{carton_top(side)}
<path d="M28 42H158V252H28Z" fill="{base}"/><path d="M28 140H158V236H28Z" fill="{CREAM}"/><path d="M28 140H158M28 236H158" stroke="{deep}" stroke-width="2"/><g transform="translate(-8 -2)">{art(shape, side)}</g>
<path d="M32 48v86" stroke="#fff" stroke-width="3" opacity=".22"/><g fill="{ink}">{text}</g></svg>"""
    if shape == "coin":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{BODY}"/></clipPath></defs>{SHADOW}
<g clip-path="url(#p{i})"><path d="{BODY}" fill="{base}"/><path d="M0 0H200V37H0Z" fill="{dark}"/><path d="{RIB}" stroke="{deep}" stroke-width="1.4" opacity=".55"/><path d="M0 47H200M0 51.5H200" stroke="{deep}" stroke-width="1.6" opacity=".7"/>
<path d="M0 132H200V228Q100 210 0 228Z" fill="{CREAM}"/><path d="M0 132H200" stroke="{deep}" stroke-width="2"/>{art(shape, side)}
<path d="M0 230Q100 212 200 230V262H0Z" fill="{base}"/><path d="M0 230Q100 212 200 230" stroke="{deep}" stroke-width="1.8" fill="none"/><path d="M0 230Q50 221 74 220 L30 262H0Z" fill="{dark}" opacity=".7"/>
<path d="M180 37C174 90 180 160 175 262H200V37Z" fill="{deep}" opacity=".26"/><path d="M188 37C184 100 189 180 184 262H200V37Z" fill="{deep}" opacity=".3"/><path d="M12 58C17 100 11 170 17 236L24 238C18 170 22 100 17 58Z" fill="#fff" opacity=".34"/><path d="M29 60C31 76 29 92 30 104L33 104C33 92 34 76 32 60Z" fill="#fff" opacity=".22"/></g>
<circle cx="100" cy="24" r="6" fill="#F1ECE0"/><path d="M94.6 22a6 6 0 0 1 10.8 0" stroke="{deep}" stroke-width="1.6" fill="none"/><g fill="{ink}">{text}</g></svg>"""
    return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch">{SHADOW}
<path d="M12 22 28 8H190V240L176 252H12Z" fill="{deep}"/><path d="M12 22 28 8H190L176 22Z" fill="{dark}"/><path d="M12 22H176V252H12Z" fill="{base}"/><path d="M12 40H176" stroke="{deep}" stroke-width="1.4" opacity=".6"/><path d="M78 22v9q0 5 5 5h22q5 0 5-5v-9" fill="{dark}" stroke="{deep}" stroke-width="1.2"/>
<path d="M12 140H176V234H12Z" fill="{CREAM}"/><path d="M12 140H176M12 234H176" stroke="{deep}" stroke-width="2"/><g transform="translate(-6 2)">{art(shape, side)}</g>
<path d="M16 46v88" stroke="#fff" stroke-width="3" opacity=".22"/><g fill="{ink}">{text}</g></svg>"""


def back(shape, side, name, maker, labels=("등록 이름", "제조업소")):
    """흰 뒷면의 작은 글씨 표: 등록 이름과 제조업소."""
    base, dark, deep, _ = TONE[side]
    left, right = {"coin": (20, 180), "cup": (41, 159), "carton": (34, 152)}.get(shape, (22, 168))
    room = right - left - 14
    size, lines = fit(name, min(room, 142), (17, 15.5, 14), 3) if room > 130 else fit(name, room, (17, 15.5, 14, 13), 4 if em(name) > 20 else 3)
    msize, who = fit(maker, min(room, 142), (15.5, 14, 13), 2)
    y = 73
    t = f'<text x="{left + 8}" y="{y}" class="k">{labels[0]}</text>'
    for x in lines:
        y += size + 3
        t += f'<text x="{left + 8}" y="{y:g}" class="v" font-size="{size}">{e(x)}</text>'
    mid = y + 10
    y = mid + 16
    t += f'<text x="{left + 8}" y="{y:g}" class="k">{labels[1]}</text>'
    for x in who:
        y += msize + 3
        t += f'<text x="{left + 8}" y="{y:g}" class="v" font-size="{msize}">{e(x)}</text>'
    table = f'<g class="bt"><path d="M{left} 57H{right}V{y + 10:g}H{left}ZM{left} {mid:g}H{right}" fill="none" stroke="{INK}" stroke-width="1.3"/>{t}</g>'
    if shape == "cup":
        i = next(_id)
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{CUP}"/></clipPath></defs>{SHADOW}<g clip-path="url(#p{i})"><path d="{CUP}" fill="{WHITE}"/><path d="M0 229Q100 239 200 229V262H0Z" fill="{base}"/><path d="M156 40 143 262H200V40Z" fill="#8A7E6A" opacity=".14"/></g><path d="{CUP}" fill="none" stroke="{INK}" stroke-width="1.2" opacity=".35"/>{lid(side)}{table}</svg>"""
    if shape == "carton":
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch">{SHADOW}{carton_top(side)}<path d="M28 42H158V252H28Z" fill="{WHITE}"/><path d="M28 236H158V252H28Z" fill="{base}"/><path d="M28 42H158V252H28Z" fill="none" stroke="{INK}" stroke-width="1.2" opacity=".35"/>{table}</svg>"""
    if shape == "coin":
        i = next(_id)
        return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch"><defs><clipPath id="p{i}"><path d="{BODY}"/></clipPath></defs>{SHADOW}<g clip-path="url(#p{i})"><path d="{BODY}" fill="{WHITE}"/><path d="M0 0H200V37H0Z" fill="{base}"/><path d="{RIB}" stroke="{deep}" stroke-width="1.4" opacity=".5"/><path d="M0 47H200M0 51.5H200" stroke="#CFC5B2" stroke-width="1.5"/><path d="M0 230Q100 212 200 230V262H0Z" fill="{base}"/><path d="M183 37C177 90 183 160 178 262H200V37Z" fill="#8A7E6A" opacity=".16"/></g><path d="{BODY}" fill="none" stroke="{INK}" stroke-width="1.2" opacity=".35"/><circle cx="100" cy="24" r="6" fill="#F1ECE0"/>{table}</svg>"""
    return f"""<svg viewBox="0 0 200 262" aria-hidden="true" class="pouch">{SHADOW}<path d="M12 22 28 8H190V240L176 252H12Z" fill="{dark}"/><path d="M12 22 28 8H190L176 22Z" fill="{base}"/><path d="M12 22H176V252H12Z" fill="{WHITE}"/><path d="M12 22H176V44H12ZM12 232H176V252H12Z" fill="{base}"/><path d="M12 22H176V252H12Z" fill="none" stroke="{INK}" stroke-width="1.2" opacity=".35"/>{table}</svg>"""


def seal(cls="seal", word="seal"):
    """번호가 맞물리면 찍히는 붉은 도장. word가 born이면 /scan/의 '등록' 도장. 글자는 윤곽선이라 어느 기기에서나 같다."""
    return f'<svg class="{cls}" viewBox="0 0 120 120" aria-hidden="true"><path fill="var(--slip,none)" stroke="currentColor" stroke-width="5.5" stroke-linejoin="round" d="M9 11 60 8l51 3 2 49-3 51-50 2-51-3-2-50z"/><path fill="none" stroke="currentColor" stroke-width="1.6" d="M17 18l43-2 43 2 1 42-2 43-42 1-43-2-1-42z"/><path fill="currentColor" d="{LETTERS[word]}"/><g stroke="var(--nick,#FBFAF6)" stroke-width="1.5" stroke-linecap="round" opacity=".85"><path d="M30 9l7 1M104 92l6 3M12 88l3 9M70 111l9-1M44 52l3 4M88 71l5 2M61 14l2 6M27 74l5-1"/></g></svg>'


def wordmark():
    """이름. 맞물린 두 봉지를 줄인 붉은 네모와 글자 윤곽선. site/assets/wordmark.svg로 나간다."""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{LETTERS["mark_box"]}"><rect x="1.5" y="4.5" width="22" height="22" fill="none" stroke="{SEAL}" stroke-width="2.6"/><path d="M8 10.5v10M17 10.5v10M8 15.5h9" stroke="{SEAL}" stroke-width="2.6" fill="none"/><path fill="{INK}" d="{LETTERS["mark"]}"/></svg>\n'


def ring(box):
    """사진 위에 손으로 두른 붉은 테. box는 사진에 대한 왼쪽, 위, 너비, 높이(%)."""
    x, y, w, h = box
    return f'<svg class="ring" style="left:{x:g}%;top:{y:g}%;width:{w:g}%;height:{h:g}%" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true"><path pathLength="1" d="M6 7C28 1 78 0 94 6c6 6 5 23-1 28-18 5-68 6-87 1C0 30 0 13 7 6c5-3 14-4 22-4"/></svg>'


def where_svg(kind):
    """사진을 찍지 못한 두 분야의 번호 위치 그림. kind: health, cosmetic"""
    lines = {"health": [("제품명", "먹는 콜라겐", ""), ("원료명", "콜라겐펩타이드", ""), ("제조원", "만든 회사 이름", ""), ("품목제조신고번호", "20040020008", "3254")],
             "cosmetic": [("용량", "50 ml", ""), ("화장품제조업자", "만든 회사", ""), ("책임판매업자", "파는 회사", ""), ("사용기한", "용기 표시", "")]}[kind]
    hot = 1 if kind == "cosmetic" else 3
    label = {"health": "건강기능식품 상자 뒷면 그림. 품목제조신고번호 줄에서 앞 11자리에 붉은 테", "cosmetic": "화장품 상자 뒷면 그림. 화장품제조업자 줄의 회사 이름에 붉은 테"}[kind]
    out = []
    for i, (k, v, tail) in enumerate(lines):
        y = 88 + i * 40
        out.append(f'<path d="M34 {y + 14}H306" class="thin"/><text x="42" y="{y}"{" class=long" if len(k) > 7 else ""}>{k}</text><text x="164" y="{y}" class="v">{v}</text>')
        if tail:
            out.append(f'<text x="266" y="{y}" class="tail">{tail}</text>')
        if i == hot:
            w = 102 if tail else 90
            out.append(f'<path d="M160 {y - 19}c30-4 {w - 34}-4 {w} 0 5 6 4 20 0 26-32 4-{w - 32} 4-{w} 0-5-6-5-20 1-27" class="mark-red"/>')
    return f'<svg class="where" viewBox="0 0 340 262" role="img" aria-label="{label}"><path d="M20 28 36 12H332V238L320 250H20Z" class="side"/><path d="M20 28H320V250H20Z" class="bag"/><path d="M34 60H306V222H34Z" class="box"/><path d="M152 60V222" class="thin"/>{"".join(out)}</svg>'
