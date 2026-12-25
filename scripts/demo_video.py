"""시연 영상을 처음부터 끝까지 다시 만든다. 배포된 사이트를 휴대폰 폭으로 눌러 가며 한 장씩 찍고, 큰 자막과 목소리를 붙인다.

쓰는 법: python scripts/demo_video.py               # video/출생의비밀_시연_v3.mp4 (1920×1080, 초당 60장, 3분쯤 걸림)
         python scripts/demo_video.py --fps 15 --out 폴더   # 빨리 훑어보기
         python scripts/demo_video.py --frames 폴더 # 장면마다 여러 장씩 뽑아 눈으로 확인
         python scripts/demo_video.py --check 영상.mp4      # 빈 화면 검사만 다시

필요한 것: playwright(Chromium), numpy, imageio-ffmpeg, edge-tts, 이 컴퓨터의 Noto Sans KR(없으면 맑은 고딕).
  python -m pip install playwright numpy imageio-ffmpeg edge-tts
edge-tts는 아래 SCENES의 읽을 말을 외부 음성 서비스로 보낸다. 개인정보나 키를 적지 않는다.

녹화가 아니라 한 장씩 찍는다. 화면 속 시계(타이머, 움직임, 부드러운 넘기기)를 1/60초씩 손으로 넘기고 그때마다 찍으므로,
컴퓨터가 느려도 움직임이 끊기지 않고 쪽을 옮기는 사이의 빈 화면이 들어가지 않는다. 다 만든 뒤 모든 장을 다시 풀어 확인한다.

말을 고치려면 SCENES만 고친다. {n}처럼 중괄호로 적은 숫자는 배포된 화면에서 읽고, 저장소의 자료와 다르면 멈춘다.
"""
import argparse
import asyncio
import base64
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://wjdwlsdn1216.github.io/birth-secret/"
HOST = "https://wjdwlsdn1216.github.io/"
NAME = "출생의비밀_시연_v3"
VOICE, RATE = "ko-KR-InJoonNeural", "+10%"
GAP = 0.32  # 한 문장이 끝나고 다음 문장까지 쉬는 시간(초)
QUICK = {"ask": 0.12, "meet": 0.08, "lock": 0.05}  # 도장이 8초 안에 찍히도록 앞 세 문장은 덜 쉰다
TAIL = 1.6  # 마지막 문장 뒤에 머무는 시간(초)
REST = 0.5  # 한 장면 안에서 문장 사이에 쉬는 가장 긴 시간(초)
SR = 48000

FIRST_DAY, NEXT_DAY = "2026-12-18T15:00:00+09:00", "2026-12-25T15:00:00+09:00"  # 시연용 값을 처음 적은 날과 영상 속 오늘

# (이름, 읽을 말, 화면 오른쪽 자막). 자막의 class: k 작은 머리말, t 큰 글, s 설명, x 작은 설명. hold는 정한 때에 나온다.
# 읽을 말에는 숫자와 영문을 소리 나는 대로 적는다. {n_say}는 '예순여섯'처럼 바꾼 숫자다.
SCENES = [
    ("ask", "{a_say} 원과 {b_say} 원, 둘은 무슨 사이일까요?",
     "<p class=t>{a}원과<br>{b}원,<br>둘은 무슨<br>사이일까요?</p><p class=s>AI가 한 답에서<br>따로 권한 두 코인육수</p>"),
    ("meet", "뒷면을 맞대 봅니다.", "<p class=k>뒷면 맞대기</p><p class=t>뒷면을<br>맞대 봅니다</p>"),
    ("lock", "번호 앞 열한 자리가 똑같습니다.", "<p class=k>뒷면 맞대기</p><p class=t>번호 앞<br>11자리가<br>똑같습니다</p>"),
    ("stamp", "형제입니다. {a_say} 원과 {b_say} 원, 같은 곳에 올라 있습니다.",
     "<p class=k>뒷면 맞대기</p><p class='t huge'>형제입니다</p><p class='s hold' id=same>{a}원과 {b}원,<br>같은 곳에 올라 있습니다</p><p class=x>실물이 아니라 등록 기록으로<br>견줬습니다.</p>"),
    ("said", "에이아이는 한 답에서, 이 둘을 따로 소개했습니다.",
     "<p class=k>AI의 답</p><div class=tag><b><i class='dot a'></i>샘표 연두</b><strong>{a}<small>원/알</small></strong><q>성분·국산 비중·맛 균형 최고</q></div>"
     "<div class=tag><b><i class='dot b'></i>해통령</b><strong>{b}<small>원/알</small></strong><q>프리미엄이지만 비싼 편</q></div>"
     "<p class=x>Microsoft Copilot, 측정 주 2026-10-25. 값은 AI가 답에 적은 것입니다.</p>"),
    ("twelve", "{weeks_say} 주 내내, 에이아이는 형제를 따로 권했습니다. 답 {n_say} 편 가운데 {sib_say} 편.",
     "<p class=k>찾은 것</p><p class=t>코인육수 AI 답<br>{n}편 가운데 <em>{sib}편</em></p><div class=slips>{slips}</div>"
     "<p class=s>붉은 네모가 형제를 함께 권한 답입니다</p><p class=x>{weeks}주 동안 AI {ais}종의 답. 봉지에 따라 번호가 다를 수 있는 이름 포함.</p>"),
    ("zero", "같은 곳이라고 말한 답은, 영 편입니다.", "<p class=k>찾은 것</p><p class=t>같은 곳이라고<br>말한 답은</p><p class='t huge num'>{said}편</p>"),
    ("honest", "같은 곳에서 만들었다고, 같은 제품은 아닙니다.",
     "<p class=k>도장 다음</p><p class=t>같은 곳에서<br>만들었다고<br>같은 제품은<br>아닙니다</p><p class=s>원료와 배합, 등급은 브랜드마다 다를 수 있습니다</p>"),
    ("todo", "그래서 원재료를 견주고, 하나에 얼마인지 세고, 수첩에 적습니다.",
     "<p class=k>도장 다음</p><p class=t>이제<br>이렇게 고르세요</p><ol class=todo><li class=hold id=d1>{ic1}<span>원재료명 앞쪽 다섯 가지</span></li>"
     "<li class=hold id=d2>{ic2}<span>하나에 얼마인지</span></li><li class=hold id=d3>{ic3}<span>수첩에 적어 두기</span></li></ol>"),
    ("paper", "결과는, 형제 확인서 한 장으로 보냅니다.",
     "<div class=half><p class=k>결과 보내기</p><p class=t>형제<br>확인서<br>한 장</p><p class=x>놀이용이며<br>실제 증명서가 아닙니다.</p></div><div class=sheet id=sheet></div>"),
    ("photo", "마트에서 찍은 봉지도 눌러 봅니다. 이 봉지는 에프 투, 해통령 육수명장과는 사촌입니다.",
     "<div class=half><p class=k>직접 찍은 봉지</p><p class=t>이 봉지는<br>F2<br><em class=hold id=cousin>사촌입니다</em></p><p class='s hold' id=firm>회사는 같고<br>올라 있는 곳이<br>다릅니다</p><p class=x>2026-12-24 직접 촬영</p></div><img class=stand src='{site}photos/yondu-hanu.webp'>"),
    ("check", "내가 든 둘도, 이름만 고르면 바로 맞댑니다. 형제, 사촌, 아니면 다른 곳.",
     "<p class=k>내 둘 맞대기</p><p class=t>내가 든 둘도<br>이름만 고르면<br>맞댑니다</p><dl class=kinds><div class=hold id=k1><dt class=red>형제</dt><dd>번호 앞 11자리가 같음</dd></div>"
     "<div class=hold id=k2><dt>사촌</dt><dd>회사는 같고 올라 있는 곳이 다름</dd></div><div class=hold id=k3><dt>다른 곳</dt><dd>번호로는 다른 곳</dd></div></dl>"),
    ("again", "값은 수첩에 적어 두고, 다음 장날 견줍니다. 새 소식은 매주 다시 봅니다.",
     "<p class=k>다시 여는 때</p><p class=t>장날에는 수첩,<br>매주 새 소식</p><p class=made id=made>수첩의 봉지 이름과 값은 시연하려고 넣은 것입니다</p><div class='two hold' id=wk><p><strong>{now}<small>쌍</small></strong>이번 주의 형제</p><p><strong>{diff}<small>쌍</small></strong>앞 주와 달라진 것</p></div><p class='x hold' id=wd>{latest} 측정 주</p>"),
    ("source", "에이아이의 답은, 젠랭크에서 받았습니다.",
     "<p class=k>자료</p><p class=t>AI가 한 말 옆에<br>GenRank.com 링크</p><p class='s src'>출처: GenRank.com</p>"),
    ("end", "사기 전에, 뒷면을 맞대 보세요. 출생의 비밀.",
     "<img class=logo src='{site}assets/wordmark.svg'><p class='t'>사기 전에<br>뒷면을<br>맞대 보세요</p><p class='s url'>wjdwlsdn1216.github.io<br>/birth-secret</p>"),
]
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "틀렸", "틀린", "속였", "속이", "최고의", "1위"]
# 자막에 옮긴 말이 배포된 쪽에 그대로 있는지 본다(태그를 떼고 견준다)
ON_PAGE = {
    "": ["279원과 534원, 둘은 무슨 사이일까요?", "AI가 한 답에서 따로 권한 두 코인육수입니다", "성분·국산 비중· 맛 균형 최고", "프리미엄이지만 비싼 편", "Microsoft Copilot, 측정 주 2026-10-25", "값은 AI가 답에 적은 것입니다",
         "형제입니다. 279원과 534원, 같은 곳에 올라 있습니다", "번호 앞 11자리", "원재료명 앞쪽 다섯 가지를 견줍니다", "하나에 얼마인지 셉니다", "수첩에 적어 둡니다", "이제 이렇게 고르세요",
         "같은 곳에서 만들었다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다", "붉은 네모가 형제를 함께 권한 답입니다", "봉지에 따라 번호가 다를 수 있는 이름 포함", "9주 내내 형제를 따로 권했습니다",
         "이 봉지는 F2, 해통령 육수명장과는 사촌입니다", "2026-12-24 직접 촬영", "이번 주 새 소식", "놀이용이며 실제 증명서가 아닙니다", "출처: GenRank.com", "GenRank.com에서 이 질문 보기"],
    "check/": ["제품 이름을 둘 고르면 바로 맞댑니다", "형제 확인서 만들기"],
    "note/": ["다음 장날 새 값을 적으면 지난번보다 올랐는지"],
    "found/": ["코인육수"],
    "week/": ["매주 월요일 달력에 넣기"],
    "assets/app.js": ["번호로는 다른 곳"],
}

W, H = 390, 844  # 휴대폰 화면
S = 1000 / H     # 휴대폰 화면을 영상에서 1000칸 높이로
TOP, BASE_Y = 36, 1048  # 휴대폰 화면의 위, 매대 선의 위
BENCH = 820      # 매대 칸의 너비

STAGE = r"""<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Title;src:url(assets/title.woff2) format("woff2");font-weight:800}
*{box-sizing:border-box;margin:0;padding:0}
.big,.cost,#mark,#dot,#box,#side{pointer-events:none}
html,body{width:1920px;height:1080px;overflow:clip;background:#FBFAF6;color:#1F1B16;font-family:"Pretendard","Noto Sans KR","Malgun Gothic",sans-serif;word-break:keep-all}
ol,dl{list-style:none}img,svg{display:block}
#bench{position:absolute;left:0;top:0;height:1048px;background:#F1ECE0;overflow:clip}
#plank{position:absolute;left:0;right:0;top:1048px;height:32px;background:#1F1B16;z-index:5}
#cam{position:absolute;left:0;top:0;width:390px;height:844px;transform-origin:0 0}
#ring{position:absolute;inset:0;border-radius:30px;z-index:3;pointer-events:none;box-shadow:inset 0 0 0 1px #1F1B16,0 0 0 10.2px #1F1B16,0 16px 40px 8px #1f1b1633}
#screen{position:absolute;inset:0;border-radius:30px;overflow:clip;background:#FBFAF6}
iframe{position:absolute;left:0;top:0;width:390px;height:844px;border:0}
#box{position:absolute;z-index:2;border:2.5px solid #B8232F;border-radius:7px;opacity:0}
#dot{position:absolute;z-index:2;width:46px;height:46px;margin:-23px;border-radius:50%;background:#1f1b1640;border:2.5px solid #fff;box-shadow:0 0 0 1.5px #1f1b1680;opacity:0}
.big{position:absolute;transform-origin:0 0;left:0;top:0;width:200px}.big svg{width:200px;height:262px;overflow:visible}.big text{font-family:"Pretendard","Noto Sans KR","Malgun Gothic",sans-serif;letter-spacing:-.03em}
.bt .k{font-size:13.5px;fill:#625A4E}.bt .v{font-weight:700;fill:#1F1B16}
#mark{position:absolute;z-index:6;left:0;top:0;width:200px;transform-origin:50% 50%;opacity:0;color:#B8232F;--slip:#FBFAF6;--nick:#FBFAF6}#mark svg{width:200px;height:auto;overflow:visible}
.cost{position:absolute;top:210px;width:451px;text-align:center;font:800 150px/1 Title,"Noto Serif KR",serif;letter-spacing:-.04em;opacity:0}.cost small{font-size:64px}
#side{position:absolute;top:0;height:1048px}
.page{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;gap:30px;padding:70px 0 90px}
#brand{position:absolute;right:72px;top:52px;height:42px}#from{position:absolute;bottom:64px;font-size:26px;color:#625A4E}
.k{font-size:32px;font-weight:700;color:#B8232F;line-height:1.3}.k::before{content:"";display:inline-block;width:44px;height:4px;background:#B8232F;margin-right:16px;vertical-align:10px}
.t{font:800 88px/1.27 Title,"Noto Serif KR",serif;letter-spacing:-.035em}.t em{font-style:normal;color:#B8232F}.huge{font-size:120px;color:#B8232F}.num{font-size:200px;line-height:1.1}
.s{font-size:38px;line-height:1.5;font-weight:500}.x{font-size:28px;line-height:1.5;color:#625A4E}
.tight .t{font-size:80px}.tight .huge{font-size:112px}
.dot{display:inline-block;width:22px;height:22px;border-radius:5px;margin-right:12px;vertical-align:-1px}.dot.a{background:#3F5C5A}.dot.b{background:#D6B27A}
.tag{width:850px;background:#FFFEFB;border:2px solid #DAD1C0;border-radius:8px;padding:24px 34px 28px;display:grid;grid-template-columns:auto 1fr;align-items:baseline;gap:2px 28px}
.tag b{grid-column:1/-1;font-size:32px}.tag strong,.two strong{font-size:104px;line-height:1.15;font-weight:800;letter-spacing:-.03em}.tag small,.two small{font-size:34px;font-weight:600;margin-left:6px;color:#625A4E;letter-spacing:0}
.tag q{font-size:33px;white-space:nowrap;font-weight:600;line-height:1.4;quotes:"“" "”"}
.slips{display:grid;grid-template-columns:repeat(22,34px);gap:6px}.slips i{height:44px;border-radius:3px;background:#E7E0D1}.slips i.on{background:#B8232F}
.todo{width:760px;border-top:3px solid #1F1B16}.todo li{display:flex;align-items:center;gap:32px;padding:24px 0;border-bottom:2px solid #DAD1C0;font-size:40px;font-weight:700;line-height:1.35}
.todo svg{width:76px;height:76px;fill:none;stroke:#B8232F;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;flex:none}
.pic{width:760px}.pic .ph{display:block;position:relative}.pic img{width:100%;height:auto;border-radius:8px}.ring{position:absolute;overflow:visible;max-width:none}.ring path{fill:none;stroke:#B8232F;stroke-width:7;vector-effect:non-scaling-stroke;stroke-linecap:round}
.half{display:flex;flex-direction:column;gap:30px;width:430px}.stand{position:absolute;right:-24px;bottom:0;height:760px;width:auto;filter:drop-shadow(0 6px 8px #1f1b1640)}
.kinds{width:800px;border-top:3px solid #1F1B16}.kinds div{display:grid;grid-template-columns:200px 1fr;align-items:center;padding:20px 0;border-bottom:2px solid #DAD1C0}.kinds dt{font:800 46px/1.3 Title,"Noto Serif KR",serif}.kinds .red{color:#B8232F}.kinds dd{font-size:34px;font-weight:500}
.sheet{position:absolute;right:16px;top:178px;width:560px;transform:rotate(2deg)}.sheet img{width:560px;height:700px;box-shadow:0 10px 34px #1f1b1640}
.made{font-size:28px;font-weight:600;border:2px solid #1F1B16;border-radius:6px;padding:8px 18px}
.two{display:flex;gap:70px}.two p{font-size:34px;font-weight:600}.two strong{display:block;color:#B8232F;font-size:150px}
.src{font-size:52px;font-weight:700}.logo{height:104px;width:auto;margin-bottom:10px}.url{font-weight:700;font-size:44px;line-height:1.4}
</style>
<div id="bench"><div id="cam"><div id="ring"></div><div id="screen"><iframe name="p0" id="p0"></iframe><iframe name="p1" id="p1"></iframe><div id="dot"></div><div id="box"></div></div></div>
<div class="cost" id="ca" style="left:128px"></div><div class="cost" id="cb" style="left:602px"></div><div class="big" id="ba"></div><div class="big" id="bb"></div></div><div id="mark"></div>
<div id="side"></div><img id="brand" src="assets/wordmark.svg"><p id="from">출처: GenRank.com</p><div id="plank"></div>
<script>
const $ = (s) => document.querySelector(s), SC = 1000 / 844, HOME = { x: 195, y: (520 - 36) / SC, z: 1 };
const E = { io: (k) => (k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2), out: (k) => 1 - (1 - k) ** 3, hit: (k) => k * k, line: (k) => k };
let T = 0, tw = [], P = 820, front = 0, rate = 1, page = null, wake = true;
const cam = { ...HOME, up: 0, k: 1 };
const phone = (i) => $("#p" + i).contentWindow;
/** 지금부터 delay초 뒤에 dur초 동안 fn(0→1)을 부른다. */
const tween = (dur, fn, delay = 0, e = "io") => { tw.push({ t0: T + delay, dur, fn, e: E[e] }); wake = true; };
const mix = (a, b, k) => a + (b - a) * k;
function layout() {
  $("#bench").style.width = P + "px"; Object.assign($("#side").style, { left: P + 72 + "px", width: 1920 - P - 144 + "px" });
  $("#from").style.left = P + 72 + "px";
  const s = SC * cam.z * cam.k;
  $("#cam").style.transform = `translate(${P / 2 - cam.x * s}px,${520 - cam.y * s + cam.up}px) scale(${s})`;
}
const bench = (w, dur) => { const a = P; tween(dur, (k) => { P = mix(a, w, k); }); };
/** 휴대폰 화면의 (x, y)를 가운데 두고 z배로 당긴다. */
const look = (x, y, z, dur, delay = 0) => { let a; tween(dur, (k) => { a ??= { ...cam }; cam.x = mix(a.x, x, k); cam.y = mix(a.y, y, k); cam.z = a.z * (z / a.z) ** k; }, delay); };
const back = (dur, delay = 0) => look(HOME.x, HOME.y, 1, dur, delay);
const rise = (n, delay = 0) => { n.style.opacity = 0; tween(.45, (k) => { n.style.opacity = k; n.style.translate = `0 ${26 * (1 - k)}px`; }, delay, "out"); };
/** 오른쪽 자막을 바꾼다. 앞 자막은 먼저 사라지고 새 자막이 줄마다 조금씩 늦게 올라온다. */
async function say(html, tight) {
  const old = page, n = document.createElement("div"); n.className = "page" + (tight ? " tight" : ""); n.innerHTML = html;
  if (old) tween(.18, (k) => { old.style.opacity = 1 - k; if (k === 1) old.remove(); }, 0, "line");
  $("#side").append(n); page = n;
  await Promise.all([...n.querySelectorAll("img")].map((x) => x.decode()));
  let i = 0; n.querySelectorAll(".page>*:not(.half),.half>*").forEach((x) => { if (x.matches(".hold")) x.style.opacity = 0; else rise(x, (old ? .16 : 0) + .07 * i++); });
  n.querySelectorAll(".hold").forEach((x) => { x.style.opacity = 0; });
}
const reveal = (sel, delay = 0) => rise($(sel), delay);
const dot = (x, y) => { const d = $("#dot"), seen = +d.style.opacity > .5, a = seen ? [parseFloat(d.style.left), parseFloat(d.style.top)] : [x + 26, y + 40];
  tween(.32, (k) => { d.style.left = mix(a[0], x, k) + "px"; d.style.top = mix(a[1], y, k) + "px"; if (!seen) d.style.opacity = k; }); };
const press = () => tween(.24, (k) => { $("#dot").style.scale = 1 - .3 * Math.sin(k * Math.PI); }, 0, "line");
const lift = (delay = 0) => tween(.2, (k) => { $("#dot").style.opacity = 1 - k; }, delay, "line");
/** 화면 속 한 곳에 붉은 테를 두른다. */
const box = ([l, t, r, b]) => tween(.35, (k) => { const g = 1 + 12 * (1 - k); Object.assign($("#box").style, { left: l - g - 4 + "px", top: t - g + "px", width: r - l + 2 * g + 8 + "px", height: b - t + 2 * g + "px", opacity: k }); }, 0, "out");
const unbox = () => tween(.2, (k) => { $("#box").style.opacity = 1 - k; }, 0, "line");
/** 받아 둔 다른 쪽 화면으로 넘긴다. dir 1이면 오른쪽에서, -1이면 왼쪽에서 들어온다. */
const flip = (dir) => { const a = $("#p" + front), b = $("#p" + (1 - front)); b.style.zIndex = 1; a.style.zIndex = 0; b.style.visibility = 'visible'; front = 1 - front;
  tween(.55, (k) => { a.style.transform = `translateX(${-390 * k * dir}px)`; b.style.transform = `translateX(${390 * (1 - k) * dir}px)`; if (k === 1) a.style.visibility = 'hidden'; }); };
const place = (n, x, y, w, r = 0) => { n.style.transform = `translate(${x}px,${y}px) scale(${w / 200}) rotate(${r}deg)`; };
/** 봉지와 도장 그림을 사이트에서 베껴 온다. */
function copy(which) { const d = phone(front).document; ["a", "b"].forEach((s) => { $("#b" + s).innerHTML = d.querySelector(`.packs .${s} .face.${which} svg`).outerHTML; }); $("#mark").innerHTML = d.querySelector(".packs .seal").outerHTML; }
function openShot(a, b) { // 큰 봉지 두 개가 매대에 서고, 그 위에 값이 붙는다
  copy("front"); P = 1180; cam.up = 1120; $("#p0").style.visibility = "hidden";
  [["#ca", a], ["#cb", b]].forEach(([s, v], i) => { const n = $(s); n.innerHTML = v + "<small>원</small>"; tween(.4, (k) => { n.style.opacity = k; n.style.translate = `0 ${40 * (1 - k)}px`; }, .15 + 1.05 * i, "out"); });
  [["#ba", 128, -30], ["#bb", 602, 30]].forEach(([s, x, from], i) => { const n = $(s); n.style.opacity = 1; tween(.7, (k) => place(n, x + from * (1 - k), 1056 - 591 + 40 * (1 - k), 451, (i ? 1 : -1) * (1.5 + 3 * (1 - k))), .06 * i, "out"); });
}
function lean() { // 두 봉지가 서로 갸웃한다
  [["#ba", 128, 1], ["#bb", 602, -1]].forEach(([s, x, d]) => { const n = $(s); tween(.75, (k) => { const q = Math.sin(k * Math.PI); place(n, x + 8 * d * q, 465, 451, d * (-1.5 + 4 * q)); }, 0, "line"); });
}
function shrink() { // 큰 봉지가 휴대폰 속 봉지 자리로 들어간다
  bench(1120, .8); tween(.8, (k) => { cam.up = 1120 * (1 - k); }); tween(.25, (k) => { $("#ca").style.opacity = $("#cb").style.opacity = 1 - k; }, 0, "line");
  const d = phone(front).document, own = d.querySelector(".packs"); own.style.visibility = "hidden"; tween(0, () => { own.style.visibility = ""; }, .8);
  const at = ["a", "b"].map((s) => { const r = d.querySelector(`.packs .${s} .turn`).getBoundingClientRect(); return { x: 560 - 195 * SC + r.left * SC, y: 36 + r.top * SC, w: d.querySelector(`.packs .${s}`).offsetWidth * SC }; });
  [["#ba", 128, -1.5], ["#bb", 602, 1.5]].forEach(([s, x, r], i) => { const n = $(s); tween(.8, (k) => { place(n, mix(x, at[i].x + (i ? 4 : 0), k), mix(465, at[i].y + (i ? 0 : 4), k), mix(451, at[i].w, k), r); if (k === 1) tween(.12, (q) => { n.style.opacity = 1 - q; }, 0, "line"); }); });
}
function endShot() { // 맞댄 봉지와 도장으로 끝난다
  bench(1180, .9); tween(.7, (k) => { cam.up = 1120 * k; });
  ["#ca", "#cb"].forEach((s, i) => rise($(s), 1 + .15 * i));
  copy("back"); tween(.3, (k) => { $("#brand").style.opacity = 1 - k; }, 0, "line");
  [["#ba", 128, -700], ["#bb", 602, 700]].forEach(([s, x, from], i) => { const n = $(s); n.style.opacity = 1; place(n, x + from, 465, 451); tween(.9, (k) => place(n, x + from * (1 - k), 465, 451, (i ? 1 : -1) * 1.5), .35, "out"); });
}
const hit = () => { const m = $("#mark"); tween(.2, (k) => { m.style.opacity = Math.min(1, k * 2); m.style.transform = `translate(490px,858px) rotate(-8deg) scale(${mix(3, 1.05, k)})`; }, 0, "hit"); tween(.3, (k) => { $("#bench").style.translate = `0 ${7 * Math.sin(k * Math.PI * 2) * (1 - k)}px`; }, .2, "line"); };
/** 영상 시계를 t초로 넘긴다. 화면이 바뀔 수 있으면 true. */
function tick(t) {
  const dt = t - T; T = t; let busy = wake; wake = false;
  for (const x of [...tw]) { if (t < x.t0) continue; const k = x.dur ? Math.min(1, (t - x.t0) / x.dur) : 1; x.fn(k === 1 ? 1 : x.e(k)); busy = true; if (k === 1) tw.splice(tw.indexOf(x), 1); }
  layout();
  if (phone(front).__tick?.(dt * 1000 * rate)) busy = true;
  return busy;
}
/** 지금 휴대폰(없으면 매대)이 영상에서 차지하는 자리. 빈 화면 검사에 쓴다. */
const seat = () => { const r = $("#screen").getBoundingClientRect(); return cam.up > 60 ? [0, 0, P, 1048] : [Math.max(0, r.left), Math.max(0, r.top), Math.min(P, r.right), Math.min(1048, r.bottom)].map(Math.round); };
</script>"""

# 휴대폰 화면 속 시계를 손으로 넘긴다. 날짜, 타이머, CSS 움직임, 부드러운 넘기기가 모두 이 시계를 따른다.
CLOCK = r"""(() => { if (window === top || location.protocol === "about:") return;
  let now = 0, id = 0, move = null; const base = Date.parse(top.__day || Date()), jobs = new Map(), begun = new WeakMap(), RealDate = Date, jump = window.scrollTo.bind(window);
  window.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(base + now); } static now() { return base + now; } };
  performance.now = () => now;
  window.setTimeout = (fn, ms = 0, ...a) => { jobs.set(++id, { at: now + (+ms || 0), fn: () => fn(...a) }); return id; };
  window.requestAnimationFrame = (fn) => { jobs.set(++id, { at: now, fn: () => fn(now) }); return id; };
  window.clearTimeout = window.cancelAnimationFrame = (i) => jobs.delete(i);
  window.__glide = (y, ms = 700) => { const end = Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight)); move = { a: scrollY, b: end, t0: now, ms }; };
  const go = (y, how) => (how === "smooth" ? __glide(y) : jump({ top: y, behavior: "instant" }));
  window.scrollBy = (a, b) => (typeof a === "object" ? go(scrollY + (a.top || 0), a.behavior) : go(scrollY + b));
  window.scrollTo = (a, b) => (typeof a === "object" ? go(a.top ?? scrollY, a.behavior) : go(b));
  Element.prototype.scrollIntoView = function (o = {}) { const r = this.getBoundingClientRect(); if (o.block === "nearest" && r.top >= 0 && r.bottom <= innerHeight - 84) return; go(r.top + scrollY - 16, o.behavior); };
  const anims = () => { let busy = false; for (const a of document.getAnimations()) {
    if (!begun.has(a)) { a.pause(); a.currentTime = 0; begun.set(a, now); busy = true; continue; }
    const s = begun.get(a); if (s === null) continue;
    if (now - s >= a.effect.getComputedTiming().endTime) { a.finish(); begun.set(a, null); } else a.currentTime = now - s;
    busy = true; } return busy; };
  window.__arm = anims;
  window.__tick = (dt) => { now += dt; let busy = false;
    for (const [i, j] of [...jobs].sort((x, y) => x[1].at - y[1].at)) if (j.at <= now && jobs.delete(i)) { j.fn(); busy = true; }
    if (move) { const k = Math.min(1, (now - move.t0) / move.ms), e = k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2; jump({ top: move.a + (move.b - move.a) * e, behavior: "instant" }); if (k === 1) move = null; busy = true; }
    return anims() || busy; };
  addEventListener("DOMContentLoaded", () => { const s = document.createElement("style"); s.textContent = "html{scrollbar-width:none}*{caret-color:transparent!important}.nav{transform:translateZ(0)}"; document.head.append(s); });
})()"""


def native(n):
    """세는 말로 읽기: 66 → 예순여섯, 12 → 열두, 0 → 영."""
    tens = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]
    ones = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]
    return "영" if not n else "스무" if n == 20 else tens[n // 10] + ones[n % 10] if n < 100 else sino(n)


def sino(n):
    """값으로 읽기: 279 → 이백칠십구."""
    d, out = "일이삼사오육칠팔구", ""
    for unit, word in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
        k, n = divmod(n, unit)
        if k:
            out += ("" if k == 1 and word else d[k - 1]) + word
    return out


def get(path):
    with urllib.request.urlopen(SITE + path, timeout=30) as r:
        return r.read().decode("utf-8")


def facts():
    """자막에 쓸 숫자와 말을 배포된 쪽에서 읽고, 저장소의 자료(data/)와 하나하나 맞댄다."""
    pages = {p: get(p) for p in ON_PAGE}
    flat = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r"<br ?/?>|</span><span class=\"ln\">", " ", h)))
    for p, words in ON_PAGE.items():
        text = flat(pages[p])
        gone = [w for w in words if w not in text and w.replace(" ", "") not in text.replace(" ", "")]
        if gone:
            raise SystemExit(f"배포된 쪽({p or '첫 화면'})에 없는 말입니다. SCENES를 고치세요: {gone}")
    home = pages[""]
    keys = {"n": "fields.coin.n", "sib": "fields.coin.sib", "said": "fields.coin.said", "weeks": "fields.coin.week_count", "ais": "fields.coin.ais", "now": "now.count", "diff": "weekly.0.changed"}
    v = {k: int(re.search(rf'data-f="{re.escape(f)}">(\d+)<', home + pages["found/"]).group(1)) for k, f in keys.items()}
    verified = json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))["values"]
    data = json.loads((ROOT / "data" / "siblings.json").read_text(encoding="utf-8"))
    for k, f in keys.items():
        want = data
        for step in f.split("."):
            want = want[int(step)] if isinstance(want, list) else want[step]
        if v[k] != want or v[k] != verified.get(f, v[k]):
            raise SystemExit(f"배포된 화면과 저장소의 자료가 다릅니다: {f} 화면 {v[k]}, siblings.json {want}, verified.json {verified.get(f)}")
    price = [int(x) for x in re.findall(r"— (\d+)원/알”", flat(home))[:2]]
    shown = [int(x) for x in re.findall(r'class="won[^"]*">(\d+)<', home)[:2]] or price
    if len(price) != 2 or price != shown:
        raise SystemExit(f"첫 쌍의 값을 읽지 못했습니다: 인용문 {price}, 값 쪽지 {shown}")
    v["a"], v["b"] = price
    v["latest"] = re.search(r'data-week="([\d-]+)"', home).group(1)
    return v


def make_cues(v):
    words = {**v, **{k + "_say": native(v[k]) for k in ("n", "sib", "weeks")}, "a_say": sino(v["a"]), "b_say": sino(v["b"]), "site": SITE,
             "slips": "".join(f"<i{' class=on' if i < v['sib'] else ''}></i>" for i in range(v["n"]))}
    cues = []
    for name, say, html in SCENES:
        c = {"name": name, "say": say.format(**words), "html": re.sub(r"\{(\w+)\}", lambda m: str(words.get(m[1], m[0])), html)}
        plain = re.sub(r"<[^>]+>", " ", c["html"])
        for w in BANNED:
            if w in c["say"] or w in plain:
                raise SystemExit(f"쓰지 않기로 한 말 '{w}'이 '{name}'에 있습니다.")
        cues.append(c)
    return cues


def run(ff, *args):
    r = subprocess.run([ff, "-hide_banner", "-y", *map(str, args)], capture_output=True)
    if r.returncode:
        raise SystemExit("ffmpeg 오류:\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r


def voices(cues, ff):
    """읽을 말을 목소리로 만든다. 앞뒤 빈 소리를 자르고, 낱말마다 시작하는 때를 함께 받아 화면과 맞춘다. 같은 말은 임시 폴더에 남겨 다시 쓴다."""
    import edge_tts
    import numpy as np
    box = Path(tempfile.gettempdir()) / "birth-secret-voice2"
    box.mkdir(exist_ok=True)

    async def speak(text, mp3):
        words, sound = [], b""
        async for x in edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary").stream():
            if x["type"] == "audio":
                sound += x["data"]
            elif x["type"] == "WordBoundary":
                words.append([x["offset"] / 1e7, x["duration"] / 1e7, x["text"]])
        mp3.write_bytes(sound)
        mp3.with_suffix(".json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    for c in cues:
        mp3 = box / (hashlib.sha1(f"{VOICE}{RATE}{c['say']}".encode()).hexdigest() + ".mp3")
        for turn in range(3):
            if mp3.with_suffix(".json").exists():
                break
            try:
                asyncio.run(speak(c["say"], mp3))
            except Exception:
                if turn == 2:
                    raise
                time.sleep(2)
        pcm = np.frombuffer(run(ff, "-i", mp3, "-ar", SR, "-ac", 1, "-f", "s16le", "-").stdout, "<i2").astype(np.float32) / 32768
        step = SR // 100  # 0.01초마다 크기를 잰다
        level = np.sqrt((pcm[: len(pcm) // step * step].reshape(-1, step) ** 2).mean(1))
        loud = np.flatnonzero(level > 0.006)
        a, b = max(0, loud[0] - 3), min(len(level), loud[-1] + 6)
        keep, still, cut = [], 0, []  # 문장 사이의 긴 쉼은 REST초로 줄인다
        for x in range(a, b):
            still = still + 1 if level[x] <= 0.006 else 0
            (cut if still > REST * 100 else keep).append(x)
        c["pcm"], c["len"] = np.concatenate([pcm[x * step:(x + 1) * step] for x in keep]), len(keep) / 100
        quiet, longest, total = 0, 0, 0
        for x in level[keep] <= 0.006:
            quiet = quiet + 1 if x else 0
            longest, total = max(longest, quiet), total + x
        c["quiet"], c["pause"] = total / 100, longest / 100
        c["words"] = [(max(0, t - a / 100 - sum(x < t * 100 for x in cut) / 100), d, w) for t, d, w in json.loads(mp3.with_suffix(".json").read_text(encoding="utf-8"))]
        bare = lambda s: re.sub(r"[\s.,?]", "", s)
        if bare("".join(w for *_, w in c["words"])) != bare(c["say"]):
            raise SystemExit(f"'{c['name']}': 음성 서비스가 읽은 낱말이 적은 말과 다릅니다: {[w for *_, w in c['words']]}")


def film(cues, facts_v, fps, ff, silent):
    """배포된 사이트를 눌러 가며 한 장씩 찍어 소리 없는 영상을 만든다. 문장마다 시작한 때와, 장마다 휴대폰의 자리를 돌려준다."""
    from playwright.sync_api import sync_playwright
    errors, seats, sounds = [], [], []
    enc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-bf", "2", "-g", str(fps * 2),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", str(silent)], stdin=subprocess.PIPE)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--lang=ko-KR"])
        ctx = br.new_context(viewport={"width": 1920, "height": 1080}, locale="ko-KR", timezone_id="Asia/Seoul", has_touch=True, service_workers="block")
        ctx.route(lambda u: not u.startswith((HOST, "data:", "blob:")), lambda r: r.abort())
        ctx.route("**/__stage", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=STAGE))
        ctx.add_init_script(CLOCK)
        page = ctx.new_page()
        page.set_default_timeout(20000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(SITE + "__stage")
        cdp = ctx.new_cdp_session(page)
        js = page.evaluate
        now = [0.0, 0, b""]  # 영상 시계, 찍은 장 수, 마지막 장

        def go(dt):
            """dt초만큼 찍는다. 바뀐 것이 없으면 앞 장을 그대로 쓴다."""
            now[0] += dt
            while now[1] < round(now[0] * fps):
                now[1] += 1
                busy, seat = js("t => [tick(t), seat()]", now[1] / fps)
                if busy or not now[2]:
                    now[2] = base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})["data"])
                seats.append(seat)
                enc.stdin.write(now[2])

        def shown():
            return page.frame(name=f"p{js('front')}")

        def ready(f):
            """그림과 글꼴이 다 풀릴 때까지 기다린다(영상 시계는 멈춰 있다)."""
            f.evaluate("""async () => { await document.fonts.ready; await Promise.all([...document.images].map((x) => { x.loading = 'eager'; x.decoding = 'sync'; return x.decode().catch(() => {}); }));
              if (window.__arm) __arm(); }""")
            js("wake = true")

        def load(path, day=NEXT_DAY):
            """보이지 않는 쪽 화면에 미리 받아 둔다."""
            js("d => { window.__day = d }", day)
            f = page.frame(name=f"p{1 - js('front')}")
            f.goto("about:blank")
            f.goto(SITE + path, wait_until="load")
            ready(f)
            f.evaluate("__tick(1)")
            return f

        def top_of(f, sel):
            return f.locator(sel).first.evaluate("e => e.getBoundingClientRect().top + scrollY")

        def glide(sel, top, dur=0.8):
            f = shown()
            f.evaluate("([y, ms]) => __glide(y, ms)", [top_of(f, sel) - top, dur * 1000])

        def spot(sel):
            return shown().locator(sel).first.evaluate("e => { const r = e.getClientRects()[0]; return [r.left + r.width / 2, r.top + r.height / 2] }")

        def tap(sel, quick=False):
            """손가락 점을 옮겨 실제로 누른다. 0.5초쯤 걸린다."""
            js("([x, y]) => dot(x, y)", spot(sel))
            go(0.24 if quick else 0.36)
            js("press()")
            go(0.1)
            f = shown()
            f.evaluate("() => { window.__hit = false; addEventListener('click', () => { window.__hit = true; }, { once: true, capture: true }); }")
            f.locator(sel).first.tap()
            f.wait_for_function("window.__hit", timeout=5000)
            ready(f)
            js("lift(.16)")

        by = {c["name"]: c for c in cues}
        order, live = [], [None]

        def cue(name, tight=False, **more):
            """앞 문장이 끝날 때까지 찍고, 새 문장과 자막을 시작한다."""
            finish()
            c = live[0] = by[name]
            c["start"] = now[0]
            order.append(name)
            js("([h, t]) => say(h, t)", [re.sub(r"\{(\w+)\}", lambda m: more[m[1]], c["html"]), tight])

        def until(t):
            go(max(0, live[0]["start"] + t - now[0]))

        def word(text, nth=0):
            """이 문장에서 text로 시작하는 낱말을 말하는 때."""
            return [t for t, _, w in live[0]["words"] if w.startswith(text)][nth]

        def finish():
            c = live[0]
            if c:
                gap = QUICK.get(c["name"], GAP)
                over = now[0] - c["start"] - c["len"] - gap
                if over > 0.25:
                    print(f"  '{c['name']}': 화면이 목소리보다 {over:.1f}초 깁니다")
                until(c["len"] + gap)

        def sfx(kind, delay=0.0):
            sounds.append((now[0] + delay, kind))

        try:
            # 279원과 534원: 큰 봉지 둘이 매대에 서고, 휴대폰 속 봉지가 된다
            load("")
            js("front = 1")
            f0 = shown()
            js("document.fonts.load('800 80px Title', '형제').then(() => document.fonts.ready)")
            js("([a, b]) => openShot(a, b)", [facts_v["a"], facts_v["b"]])
            cue("ask")
            until(word("둘은"))
            js("lean()")
            until(by["ask"]["len"] - 0.75)
            js("shrink()")

            # 맞대기: 번호 열한 칸이 말에 맞춰 맞물리고, '형제'에 도장이 떨어진다
            cue("meet")
            tap(".meet", quick=True)
            tapped = now[0]
            js("look(195, 285, 1.7, .6)")
            until(by["meet"]["len"] + QUICK["meet"])
            cue("lock", tight=True)
            js("look(195, 268, 2.25, .8)")
            # 사이트의 움직임에서 도장은 누른 뒤 2.15초에 떨어진다. '형제입니다'를 말하는 때에 맞춰 시계의 빠르기를 고른다
            gone = now[0] - tapped
            slow = (2.15 - gone) / (by["lock"]["len"] + QUICK["lock"] + 0.02)
            js("r => { rate = r }", slow)
            for i in range(11):
                sfx("tick", (0.95 + i * 0.07 + 0.2 - gone) / slow)
            cue("stamp", tight=True)
            js("rate = 1")
            sfx("thud", 0.17)
            stamped = now[0] + 0.17
            go(0.17)
            js("tween(.32, (k) => { cam.k = 1 + .05 * Math.sin(k * Math.PI); }, 0, 'line')")
            until(word("이백") - 0.1)
            js("reveal('#same')")
            js("look(195, 331, 1.86, 3.2)")

            # AI의 답. 휴대폰에는 두 봉지가 주고받는 말이 남아 있다
            cue("said")
            js("bench(820, .7)")
            js("look(195, 385, 1.62, .8)")

            # 찾은 것
            f = load("")
            f.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", top_of(f, ".fact .slips") - 180)
            cue("twelve")
            js("look(195, 380, 1.5, .55)")
            js("flip(1)")
            js("page.querySelectorAll('.slips i').forEach((x, i) => { x.style.opacity = 0; tween(.25, (k) => { x.style.opacity = k; }, .5 + i * .035); })")
            js("page.querySelectorAll('.slips .on').forEach((x, i) => { x.style.background = '#E7E0D1'; tween(.2, (k) => { x.style.background = k === 1 ? '#B8232F' : '#E7E0D1'; }, %f + i * .06); })" % (word(native_word(by["twelve"], "편", 1)) - 0.3))
            cue("zero")
            js("look(195, 430, 1.75, .8)")

            # 도장 다음에 할 일
            f0.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", top_of(f0, ".verdict .honest") - 250)
            cue("honest")
            js("look(195, 330, 1.5, .55)")
            js("flip(-1)")
            go(0.6)
            js("r => box(r)", shown().locator(".verdict .honest").evaluate("e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"))
            until(by["honest"]["len"])
            js("unbox()")
            cue("todo", **{f"ic{i + 1}": f0.locator(".todo .ic").nth(i).evaluate("e => e.outerHTML") for i in range(3)})
            glide(".verdict .todo", 230)
            for i, w in enumerate(("원재료", "하나에", "수첩")):
                until(word(w))
                js("i => reveal('#d' + i)", i + 1)

            # 형제 확인서. 오른쪽의 큰 그림은 화면에서 만든 바로 그 그림이다
            cue("paper")
            glide(".verdict .make", 300, 0.5)
            js("look(195, 380, 1.3, .6)")
            go(0.5)
            tap(".verdict .make", quick=True)
            f0.wait_for_selector(".verdict .sheet figure img")
            js("""async (src) => { const i = new Image(); i.src = src; await i.decode(); $("#sheet").append(i); rise($("#sheet"), .1); }""",
               f0.evaluate("async () => { const b = await (await fetch(document.querySelector('.verdict .sheet figure img').src)).blob(); return new Promise(r => { const x = new FileReader(); x.onload = () => r(x.result); x.readAsDataURL(b); }); }"))
            ready(f0)
            go(0.1)
            glide(".verdict .sheet figure", 130, 0.7)

            # 직접 찍은 봉지
            f = load("")
            f.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", top_of(f, ".shelf") - 260)
            cue("photo", tight=True)
            js("look(195, 400, 1.35, .55)")
            js("flip(1)")
            go(1.0)
            tap(".shelf a")
            go(0.3)
            js("look(195, 270, 1.75, .9)")
            until(word("사촌") - 0.1)
            js("reveal('#cousin')")
            js("reveal('#firm', .2)")

            # 내 둘 맞대기. 이름만 둘 고른다
            f = load("check/")
            cue("check")
            js("look(195, 420, 1.2, .5)")
            js("flip(1)")
            go(0.6)
            f = shown()
            for i, w in enumerate(("청정원 맛선생", "백설 1분링")):
                tap(f"[data-word='{w}']", quick=True)
                go(0.3)
                tap("#brand-list a.put:visible", quick=True)
                go(0.45)
            js("look(195, 270, 1.5, .8)")
            for i, w in enumerate(("형제", "사촌", "다른")):
                until(word(w))
                js("i => reveal('#k' + i)", i + 1)

            # 수첩. 지난번과 오늘 적은 것으로 하려고, 보이지 않는 화면에서 사이트의 단추로 두 번 적어 둔다
            mine = "check/#a=20180596498&b=20180596498&na=%EB%B9%A8%EA%B0%84%20%EB%B4%89%EC%A7%80&nb=%EB%85%B8%EB%9E%80%20%EB%B4%89%EC%A7%80"  # 빨간 봉지, 노란 봉지
            for day, cost in ((FIRST_DAY, ("4000", "4500")), (NEXT_DAY, ("4400", "4200"))):
                f = load(mine, day)
                for name, x in dict(pa=cost[0], ca="20", pb=cost[1], cb="15").items():
                    f.locator(f"#price [name={name}]").fill(x)
                f.locator("#keep").dispatch_event("click")
            f = load("note/")
            f.evaluate("__tick(1500)")
            f.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", top_of(f, ".entry") - 150)
            cue("again")
            js("look(195, 330, 1.4, .55)")
            js("flip(1)")
            go(0.6)
            shown().evaluate("localStorage.clear()")
            load("")
            until(word("새") - 0.35)
            js("tween(.2, (k) => { $('#made').style.opacity = 1 - k; }, 0, 'line')")
            js("look(195, 230, 1.4, .55)")
            js("flip(1)")
            until(word("새") + 0.25)
            js("reveal('#wk')")
            js("reveal('#wd', .1)")
            tap(".weekbar summary", quick=True)

            # 자료 옆의 링크
            cue("source")
            js("look(195, 540, 1.74, .8)")
            go(0.7)
            js("r => box(r)", shown().locator(".stage a.gr").first.evaluate("e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return [r.left, r.top + parseFloat(c.paddingTop), r.right, r.bottom - parseFloat(c.paddingBottom)]; }"))
            until(by["source"]["len"])
            js("unbox()")

            # 끝
            js("back(.4)")
            cue("end")
            js("endShot()")
            until(word("맞대"))
            js("hit()")
            sfx("thud", 0.18)
            finish()
            go(TAIL)
        except Exception:  # 사이트가 바뀌어 누를 곳을 못 찾으면 그때 화면을 남긴다
            lost = Path(tempfile.gettempdir()) / "birth-secret-멈춘화면.png"
            page.screenshot(path=lost)
            print(f"'{order[-1] if order else '처음'}'에서 멈췄습니다. 그때 화면: {lost}")
            raise
        finally:
            enc.stdin.close()
            enc.wait()
        br.close()
    if errors:
        raise SystemExit(f"찍는 동안 화면 오류: {errors[:3]}")
    if order != [c["name"] for c in cues]:
        raise SystemExit("SCENES의 차례와 누르는 차례가 다릅니다.")
    return seats, sounds, now[1] / fps, stamped


def native_word(c, unit, nth):
    """'열두 편'처럼 unit 앞에 온 수의 첫 글자들. 음성 서비스가 나눈 낱말에서 찾는다."""
    words = [w for *_, w in c["words"]]
    at = [i for i, w in enumerate(words) if w.startswith(unit)]
    return words[at[nth] - 1] if len(at) > nth else words[-1]


def mix(cues, sounds, total, path):
    """목소리를 제때에 놓고, 번호가 맞물리는 소리와 도장 소리를 만들어 얹는다."""
    import numpy as np
    out = np.zeros(int(total * SR), np.float32)
    for c in cues:
        i = int(c["start"] * SR)
        out[i:i + len(c["pcm"])] += c["pcm"][:len(out) - i]
    rng = np.random.default_rng(1)
    t = np.arange(int(SR * 0.35)) / SR
    thud = 0.55 * np.sin(2 * np.pi * (62 * t + 5 * (1 - np.exp(-t * 28)))) * np.exp(-t * 15) + 0.16 * rng.standard_normal(len(t)) * np.exp(-t * 90)
    k = np.arange(int(SR * 0.03)) / SR
    tick = 0.05 * np.sin(2 * np.pi * 1700 * k) * np.exp(-k * 220)
    for at, kind in sounds:
        x, i = (thud if kind == "thud" else tick), int(at * SR)
        out[i:i + len(x)] += x[:max(0, len(out) - i)].astype(np.float32)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())


def blanks(ff, mp4, seats=None):
    """다 만든 영상의 모든 장에서 휴대폰 자리의 밝기를 재어 빈 화면과 한 장만 번쩍이는 곳을 찾는다."""
    import numpy as np
    w, h = 480, 270
    p = subprocess.Popen([ff, "-v", "error", "-i", str(mp4), "-map", "0:v", "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    mean, spread, n = [], [], 0
    while len(raw := p.stdout.read(w * h)) == w * h:
        a = np.frombuffer(raw, np.uint8).reshape(h, w).astype(np.float32)
        x0, y0, x1, y1 = [int(v / 4) for v in (seats[min(n, len(seats) - 1)] if seats else (180, 36, 640, 1036))]
        box = a[y0 + 4:y1 - 4, x0 + 4:x1 - 4]
        mean.append(box.mean()), spread.append(box.std())
        n += 1
    m, s = np.array(mean), np.array(spread)
    empty = np.flatnonzero(s < 8)
    jump = [i for i in range(1, n - 1) if abs(m[i] - m[i - 1]) > 6 and abs(m[i + 1] - m[i - 1]) < 3]
    return {"n": n, "empty": empty.tolist(), "flash": jump, "mean": (float(m.min()), float(m.max())), "spread": float(s.min()), "at": int(s.argmin())}


def report(b, fps):
    print(f"빈 화면 검사: {b['n']}장, 빈 장 {len(b['empty'])}, 번쩍인 장 {len(b['flash'])} (휴대폰 자리 평균 밝기 {b['mean'][0]:.0f}~{b['mean'][1]:.0f}, 가장 밋밋한 장의 밝기 차 {b['spread']:.1f}, {b['at'] / fps:.2f}초)")
    for name in ("empty", "flash"):
        if b[name]:
            print(f"  {name}: {[round(i / fps, 2) for i in b[name][:20]]}")
    return bool(b["empty"] or b["flash"])


def length(ff, path, stream):
    text = run(ff, "-i", path, "-map", stream, "-f", "null", "-").stderr.decode("utf-8", "replace")
    h, m, s = re.findall(r"time=(\d+):(\d+):([\d.]+)", text)[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="시연 영상 만들기")
    ap.add_argument("--out", type=Path, default=ROOT / "video")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--frames", type=Path, help="장면마다 세 장씩 뽑아 둘 폴더")
    ap.add_argument("--voice", action="store_true", help="목소리만 만들어 길이를 본다")
    ap.add_argument("--check", type=Path, help="이 영상의 빈 화면만 검사한다")
    args = ap.parse_args()
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    if args.check:
        return int(report(blanks(ff, args.check), args.fps))
    values = facts()
    cues = make_cues(values)
    voices(cues, ff)
    print("숫자와 말이 배포된 화면, data/와 같습니다. 음성 서비스가 읽은 낱말도 적은 말과 같습니다.")
    for c in cues:
        rate = len(re.sub(r"[\s.,?]", "", c["say"])) / (c["len"] - c["quiet"])
        print(f"  {c['name']:7} {c['len']:4.1f}초, 쉼 {c['quiet']:.1f}초(가장 긴 쉼 {c['pause']:.2f}), 1초에 {rate:.1f}자: {c['say']}")
    print(f"목소리 {sum(c['len'] for c in cues):.1f}초, 쉼까지 {sum(c['len'] + QUICK.get(c['name'], GAP) for c in cues) + TAIL:.1f}초")
    if args.voice:
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    mp4 = args.out / f"{NAME}.mp4"
    began = time.time()
    with tempfile.TemporaryDirectory(prefix="birth-secret-", ignore_cleanup_errors=True) as tmp:
        silent, sound = Path(tmp) / "v.mp4", Path(tmp) / "a.wav"
        seats, sounds, total, stamped = film(cues, values, args.fps, ff, silent)
        mix(cues, sounds, total, sound)
        run(ff, "-i", silent, "-i", sound, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-15:TP=-1.5:LRA=9", "-ar", SR, "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", mp4)
    print(f"{time.time() - began:.0f}초 걸려 만들었습니다: {mp4.name}, {mp4.stat().st_size / 1048576:.1f}MB")
    for c in cues:
        print(f"  {int(c['start'] // 60)}:{c['start'] % 60:05.2f} {c['name']}")
    print(f"도장이 찍히는 때 {stamped:.2f}초")
    video, audio = length(ff, mp4, "0:v"), length(ff, mp4, "0:a")
    print(f"화면 {video:.2f}초, 소리 {audio:.2f}초")
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        for i, c in enumerate(cues):
            end = cues[i + 1]["start"] if i + 1 < len(cues) else total
            for j, k in enumerate((0.2, 0.55, 0.95)):
                run(ff, "-ss", f"{c['start'] + (end - c['start']) * k:.2f}", "-i", mp4, "-frames:v", 1, args.frames / f"{i + 1:02d}_{c['name']}_{j}.png")
    bad = report(blanks(ff, mp4, seats), args.fps)
    if not 55 <= total <= 65:
        print(f"길이가 55~65초를 벗어났습니다({total:.1f}초). SCENES의 말을 고치세요.")
        bad = True
    if stamped > 8:
        print("도장이 8초를 넘겨 찍힙니다.")
        bad = True
    if abs(video - audio) > 0.15:
        print("화면과 소리의 길이가 다릅니다.")
        bad = True
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
