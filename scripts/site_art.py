"""직접 그린 SVG: 포장 네 가지, 붉은 도장, 번호가 있는 곳 그림. 남의 그림이나 상표 그림은 쓰지 않는다."""
from site_core import e

ZIG = lambda x, y, n, step=7: "".join(f" l{step} {-8 if i % 2 == 0 else 8}" for i in range(n))
# 포장 윤곽(앞뒤가 같다)과 그 안의 그림. 160x200 칸
SHAPES = {
    "coin": (f"M10 14{ZIG(10, 14, 20)} V190 Q80 198 10 190 Z",
             '<g fill="none" stroke="currentColor" stroke-width="3"><ellipse cx="54" cy="160" rx="22" ry="11"/><path d="M32 160v8c0 7 10 11 22 11s22-4 22-11v-8"/><ellipse cx="106" cy="154" rx="22" ry="11"/><path d="M84 154v8c0 7 10 11 22 11s22-4 22-11v-8"/></g>'),
    "stick": ("M18 6 H142 V194 H18 Z M18 22 H142 M18 180 H142",
              '<g fill="none" stroke="currentColor" stroke-width="3"><path d="M44 132h14v40H44zM73 132h14v40H73zM102 132h14v40h-14z"/><path d="M44 140h14M73 140h14M102 140h14"/></g>'),
    "capsule": ("M46 6 H114 V30 H124 Q140 34 140 52 V194 H20 V52 Q20 34 36 30 H46 Z M46 18 H114",
                '<g fill="none" stroke="currentColor" stroke-width="3"><rect x="36" y="150" width="42" height="18" rx="9" transform="rotate(-18 57 159)"/><path d="M53 153l6 17"/><rect x="84" y="148" width="42" height="18" rx="9" transform="rotate(14 105 157)"/><path d="M107 148l-5 18"/></g>'),
    "tube": ("M16 6 H144 L132 162 H28 Z M52 162 H108 V194 H52 Z",
             '<g fill="none" stroke="currentColor" stroke-width="3"><circle cx="80" cy="136" r="9"/><path d="M80 119v-5M80 158v-5M63 136h-5M102 136h-5M68 124l-4-4M96 152l-4-4M92 124l4-4M64 152l4-4"/></g>'),
}


def pack(shape, side):
    """포장 한 면. side: front(색칠한 앞면), back(흰 뒷면)."""
    line, inner = SHAPES[shape]
    if side == "back" and shape != "coin":
        line = "M8 8 H152 V192 H8 Z"  # 통과 튜브는 뒷면에 붙은 표시 쪽지를 보인다. 글자가 윤곽에 걸리지 않게
    return f'<svg class="shape" viewBox="0 0 160 200" aria-hidden="true" preserveAspectRatio="none"><path d="{line}"/>{inner if side == "front" else ""}</svg>'


def seal(text="형제"):
    """번호가 맞물리면 찍히는 붉은 도장."""
    return f'<svg class="seal" viewBox="0 0 120 120" aria-hidden="true"><path d="M9 12 L58 8 L111 11 L113 60 L110 111 L61 113 L10 110 L7 59 Z" fill="none" stroke="currentColor" stroke-width="7"/><text x="60" y="78" text-anchor="middle" font-size="48" font-weight="900" fill="currentColor">{e(text)}</text></svg>'


def where_svg(kind):
    """뒷면 어디에 번호가 있는지. kind: food, health, cosmetic"""
    rows = {"food": [("식품유형", "복합조미식품", ""), ("원재료명", "멸치, 다시마 …", ""), ("제조업소", "○○식품(주)", ""), ("품목보고번호", "20180596498", "48")],
            "health": [("제품명", "○○ 콜라겐", ""), ("원료명", "저분자 …", ""), ("제조원", "주식회사 ○○", ""), ("품목제조신고번호", "20040020008", "3254")],
            "cosmetic": [("용량", "50 ml", ""), ("화장품제조업자", "○○콜마㈜", ""), ("책임판매업자", "㈜○○", ""), ("사용기한", "용기 표시", "")]}[kind]
    hot = 1 if kind == "cosmetic" else 3
    label = {"food": "식품 봉지 뒷면 그림. 표의 품목보고번호 줄에서 앞 11자리에 붉은 테두리", "health": "건강기능식품 통 뒷면 그림. 품목제조신고번호 줄에서 앞 11자리에 붉은 테두리", "cosmetic": "화장품 상자 뒷면 그림. 화장품제조업자 줄에 붉은 테두리"}[kind]
    out = []
    for i, (k, v, tail) in enumerate(rows):
        y = 92 + i * 40
        out.append(f'<path d="M34 {y + 14}H306" class="thin"/><text x="{36 if len(k) > 7 else 40}" y="{y}"{" class=long" if len(k) > 7 else ""}>{k}</text><text x="160" y="{y}" class="v">{v}</text>')
        if tail:
            out.append(f'<text x="266" y="{y}" class="tail">{tail}</text>')
        if i == hot:
            w = 100 if tail else 88
            out.append(f'<path d="M154 {y - 19} l{w} -2 2 27 -{w + 1} 2 Z" class="mark-red"/>')
            out.append(f'<text x="{154 if tail else 250}" y="{y + 32 if tail else y}" class="r">{"앞 11자리만" if tail else "이 이름"}</text>')
    top = f"M20 22{ZIG(20, 22, 30, 10)} V276 H20 Z" if kind == "food" else "M20 14 H320 V276 H20 Z"
    return f'<svg class="where" viewBox="0 0 340 290" role="img" aria-label="{label}"><path d="{top}" class="bag"/><path d="M34 62H306V226H34Z" class="box"/><text x="40" y="50" class="t">{"뒷면 작은 글씨 표" if kind != "cosmetic" else "상자 옆면 작은 글씨"}</text>{"".join(out)}</svg>'
