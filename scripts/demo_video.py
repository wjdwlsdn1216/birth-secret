"""시연 영상을 처음부터 끝까지 다시 만든다. 저장소의 지금 코드로 만든 사이트를 휴대폰 폭으로 눌러 가며 한 장씩 찍고, 큰 자막과 목소리를 붙인다.

쓰는 법: python scripts/demo_video.py               # video/출생의비밀_시연_v6.mp4 (1920×1080, 초당 30장)
         python scripts/demo_video.py --live        # 저장소 대신 배포된 사이트를 찍는다
         python scripts/demo_video.py --fps 15 --out 폴더   # 빨리 훑어보기
         python scripts/demo_video.py --frames 폴더 # 장면마다 여러 장씩 뽑아 눈으로 확인
         python scripts/demo_video.py --check 영상.mp4      # 빈 화면 검사만 다시

필요한 것: playwright(Chromium), numpy, imageio-ffmpeg, edge-tts, 이 컴퓨터의 Noto Sans KR(없으면 맑은 고딕).
  python -m pip install playwright numpy imageio-ffmpeg edge-tts
edge-tts는 아래 SCENES의 읽을 말을 외부 음성 서비스로 보낸다. 개인정보나 키를 적지 않는다.

녹화가 아니라 한 장씩 찍는다. 화면 속 시계(타이머, 움직임, 부드러운 넘기기)를 한 장만큼씩 손으로 넘기고 그때마다 찍으므로,
컴퓨터가 느려도 움직임이 끊기지 않고 쪽을 옮기는 사이의 빈 화면이 들어가지 않는다. 다 만든 뒤 모든 장을 다시 풀어 확인한다.

말을 고치려면 SCENES만 고친다. {n}처럼 중괄호로 적은 숫자는 화면에서 읽고, 저장소의 자료와 다르면 멈춘다.
GenRank.com은 자동으로 여는 브라우저를 막아(403) 그 쪽 화면은 찍지 않는다. 링크는 실제로 누르고 나가는 주소가 맞는지 본 뒤,
GenRank API로 받아 둔 같은 답(data/genrank)의 문장을 옆에 보인다.
"""
import argparse
import asyncio
import base64
import hashlib
import html
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LIVE = "https://wjdwlsdn1216.github.io/birth-secret/"
SITE = LIVE
MADE = None  # 저장소의 지금 코드로 만든 사이트의 폴더. 있으면 그 파일을 LIVE 주소로 내준다(확인서 그림에 주소가 찍힌다)
NAME = "출생의비밀_시연_v6"
VOICE, RATE = "ko-KR-InJoonNeural", "+10%"
GAP = 0.32  # 한 문장이 끝나고 다음 문장까지 쉬는 시간(초)
QUICK = {"ask": 0.12, "meet": 0.08, "lock": 0.05}  # 도장이 일찍 찍히도록 앞 세 문장은 덜 쉰다
TAIL = 1.6  # 마지막 문장 뒤에 머무는 시간(초)
REST = 0.5  # 한 장면 안에서 문장 사이에 쉬는 가장 긴 시간(초)
SR = 48000

FIRST_DAY, NEXT_DAY = "2026-12-19", "2026-12-26"  # 꾸민 지난 방문 날과 영상 속 오늘
FIRST_WEEK = "2026-12-13"  # 지난 방문 때의 측정 주
PRICE = {"pa": 2960, "ca": 300, "pb": 2400, "cb": 250}  # 시연하려고 넣는 값(원)과, 화면이 채워 두는 용량(ml)
SEED, PICKS = 105, (0, 2)  # 놀이를 섞는 씨앗과 내가 누르는 두 자리. 셋째로 뒤집은 것에서 형제가 만난다
ASK = "https://www.genrank.com/ko-kr/q/food-coffee-best-rtd-coffee"  # 눌렀을 때 열려야 하는 주소
ANSWER = "data/genrank/results/food-coffee-best-rtd-coffee/2026-12-06.json"  # 첫 쌍이 나온 답

# (이름, 읽을 말, 화면 오른쪽 자막). 자막의 class: k 작은 머리말, t 큰 글, s 설명, x 작은 설명. hold는 정한 때에 나온다.
# 읽을 말에는 숫자와 영문을 소리 나는 대로 적는다. {n_say}는 '예순여섯'처럼 바꾼 숫자다.
SCENES = [
    ("ask", "편의점 냉장고 앞, 두 컵을 들었습니다. 둘이 형제라고요?",
     "<p class=k>편의점 냉장고 앞</p><p class='t mid'>맥심 T.O.P와<br>서울우유<br>커피타운,<br>둘이 형제라고요?</p><p class=s>AI가 한 답에서<br>따로 권한 두 컵</p>"),
    ("meet", "끌어서 뒷면을 맞댑니다.", "<p class=k>뒷면 맞대기</p><p class=t>끌어서<br>뒷면을<br>맞댑니다</p>"),
    ("lock", "번호 앞 열한 자리가 똑같습니다.", "<p class=k>뒷면 맞대기</p><p class=t>번호 앞<br>11자리가<br>똑같습니다</p>"),
    ("stamp", "형제입니다. 등록 기록에는 같은 업소입니다.",
     "<p class=k>뒷면 맞대기</p><p class='t huge'>형제입니다</p><p class='s hold' id=same>등록 기록에는<br>같은 업소입니다</p><p class=x>(주)서울에프엔비 횡성지점</p>"),
    ("talk", "내 컵 뒷면에, 서울우유라고 적혀 있던데. 형?",
     "<p class='bub a'>내 컵 뒷면에<br>‘서울우유’라고<br>적혀 있던데.</p><p class='bub b hold' id=hyung>…형?</p>"),
    ("honest", "같은 곳에 올라 있다고, 같은 제품은 아닙니다.",
     "<p class=k>도장 다음</p><p class=t>같은 곳에<br>올라 있다고<br>같은 제품은<br>아닙니다</p><p class=care>2026년 12월 26일에 본 등록 기록과<br>온라인몰 상품 정보 기준입니다.<br>실제 제조원은 제품 뒷면에서 확인하세요.</p>"),
    ("thirteen", "컵커피 에이아이 답 {n_say} 편 가운데 {sib_say} 편이, 같은 번호로 등록된, 상표가 다른 커피를 함께 권했습니다.",
     "<p class=k>찾은 것</p><p class=t>컵커피 AI 답<br>{n}편 가운데 <em>{sib}편</em></p><div class=slips>{slips}</div>"
     "<p class=s>같은 번호로 등록된, 상표가 다른 커피를<br>함께 권한 답</p><p class=x>{weeks}주 동안 AI {ais}종의 답. 권한 횟수는 품질이나 판매 순위가 아닙니다.</p>"),
    ("zero", "등록 업소가 같다고 말한 답은, 영 편입니다.", "<p class=k>찾은 것</p><p class=t>등록 업소가<br>같다고 말한 답은</p><p class='t huge num'>{said}편</p>"),
    ("source", "에이아이가 한 말은, 링크를 눌러 젠랭크 원문에서 봅니다.",
     "<p class=k>원문 링크</p><p class='t mid'>AI가 한 말은 원문에서</p><p class='s url hold' id=u1>www.genrank.com/ko-kr/q/<br>food-coffee-best-rtd-coffee</p><div class='tag hold' id=u2><b>{question}</b><q>{quote_b}</q><q>{quote_a}</q></div>"
     "<p class='x hold' id=u3>Google AI Overviews, 측정 주 2026-12-06.<br>GenRank API로 받은 답에서 옮긴 두 문장입니다.</p>"),
    ("price", "값을 넣으면, 백 밀리리터에 얼마인지 나옵니다. 이 값이면 {cheap} 쪽이 {gap_say} 원 쌉니다.",
     "<p class=k>도장 바로 아래</p><p class=t>100ml에<br>얼마인지</p><p class=made>넣는 값은 시연하려고 정한 것입니다</p><div class='two hold' id=per><p><strong>{ua}<small>원</small></strong><i class='dot a'></i>맥심 T.O.P</p><p><strong>{ub}<small>원</small></strong><i class='dot b'></i>서울우유 커피타운</p></div><p class='s hold' id=less><b>{cheap} 쪽이 {gap}원 쌉니다</b></p>"),
    ("keep", "이 쌍을 담아 두고, 형제 확인서도 한 장 만듭니다.",
     "<div class=half><p class=k>담기와 보내기</p><p class=t>담아 두고<br>확인서<br>한 장</p><p class=x>놀이용이고<br>실제 증명서가 아닙니다.</p></div><div class=sheet id=sheet></div>"),
    ("again", "다음에 다시 열면, 지난번 뒤 달라진 것과 그때 적은 값이 맨 위에 있습니다.",
     "<p class=k>다시 온 날</p><p class=t>지난번 뒤<br>달라진 것<br><em>{rows}가지</em></p><p class='s hold' id=past>그때 적은 값, 100ml에<br>맥심 T.O.P {ua}원<br>서울우유 커피타운 {ub}원</p><p class=made>지난 방문과 값은 시연하려고 꾸민 것입니다</p>"),
    ("check", "내 손의 둘은 이름만 넣어도 됩니다. 티오피. 번호를 넣어도 됩니다.",
     "<p class=k>내가 든 둘 맞대기</p><p class=t>이름만<br>넣어도<br>됩니다</p><p class='typed hold' id=typed>티오피</p><p class='s hold' id=bynum>뒷면의 번호 앞 11자리를<br>넣어도 됩니다</p>"),
    ("more", "코인육수는 {cn_say} 편 가운데 {csib_say} 편이 형제를 함께 권했습니다.",
     "<p class=k>다른 분야도</p><div class=tag><b>코인육수</b><strong>{csib}<small>편 / AI 답 {cn}편</small></strong><span>샘표 연두 × 해통령</span></div><p class=x>형제를 한 답에서 함께 권한 편수입니다.<br>적은 두 이름은 화면에서 맞댄 쌍입니다.<br>단백질 음료는 {pn}편 가운데 {psib}편입니다.</p>"),
    ("play", "커피 살 사람도 정합니다. 번갈아 뒤집다가, 형제를 찾은 사람이 삽니다.",
     "<p class=k>커피 내기 한 판</p><p class='t mid'>커피 살 사람도<br>정합니다</p><p class='s hold' id=turns>번갈아 뒤집다가<br>형제를 찾은 사람이 삽니다</p>"),
    ("buy", "형제입니다. 오늘은, 내가 삽니다.",
     "<p class=k>커피 내기 한 판</p><p class='t huge'>오늘은<br>내가<br>삽니다</p><p class=s>{kin_a} × {kin_b}<br>번호 앞 11자리가 같은 등록</p><p class=x>봉지마다 번호가 다를 수 있으니 뒷면을 보세요.</p>"),
    ("end", "사기 전에, 뒷면을 맞대 보세요. 출생의 비밀.",
     "<img class=logo src='{site}assets/wordmark.svg'><p class='t'>사기 전에<br>뒷면을<br>맞대 보세요</p><p class='s url'>wjdwlsdn1216.github.io<br>/birth-secret</p><p class='s src'>출처: GenRank.com</p>"),
]
BANNED = ["AI 기반", "한눈에", "인사이트", "스마트한", "틀렸", "틀린", "속였", "속이", "최고", "1위", "경쟁", "다른 회사", "같은 공장", "만든다", "만들었다"]
# 자막에 옮긴 말이 쪽에 그대로 있는지 본다(태그를 떼고 견준다)
ON_PAGE = {
    "": ["맥심 T.O.P와 서울우유 커피타운, 둘이 형제라고요?", "AI가 한 답에서 따로 권한 두 컵", "Google AI Overviews 2026-12-06 주", "번호 앞 11자리", "(주)서울에프엔비 횡성지점",
         "내 컵 뒷면에 ‘서울우유’라고 적혀 있던데.", "…형?", "형제입니다. 등록 기록에는 같은 업소입니다", "2026년 12월 26일에 본 등록 기록과 온라인몰 상품 정보 기준입니다", "실제 제조원은 제품 뒷면에서 확인하세요",
         "100ml에 얼마인지 셉니다", "이 쌍 담아 두기", "형제 확인서 만들기", "GenRank.com에서 이 질문 보기", "출처: GenRank.com", "커피 살 사람 정하기", "커피 내기 한 판"],
    "play/": ["형제가 만나면 산다", "번갈아 뒤집다가 형제를 찾은 사람이 커피를 삽니다", "번호 앞 11자리가 같으면 형제입니다"],
    "check/": ["제품 이름을 둘 고르면 바로 맞댑니다", "같은 곳에 올라 있다고 같은 제품은 아닙니다"],
    "found/": ["같은 번호로 등록된, 상표가 다른 커피를 함께 권했습니다", "등록 업소가 같다고 말한 답은", "네모 하나가 AI 답 한 편, 붉은 네모가 형제를 함께 권한 답입니다"],
    "assets/app.js": ["지난번 뒤 달라진 것", "놀이용이고 실제 증명서가 아닙니다", "마다 번호가 다를 수 있으니 뒷면을 보세요.", "번호 앞 11자리가 같은 등록"],
}

W, H = 390, 844  # 휴대폰 화면
S = 1000 / H     # 휴대폰 화면을 영상에서 1000칸 높이로
TOP, BASE_Y = 36, 1048  # 휴대폰 화면의 위, 매대 선의 위
BENCH = 820      # 매대 칸의 너비

STAGE = r"""<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Title;src:url(assets/title.woff2) format("woff2");font-weight:800}
*{box-sizing:border-box;margin:0;padding:0}
.big,#fridge,#mark,#dot,#box,#side{pointer-events:none}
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
#fridge{position:absolute;left:44px;top:44px;width:1092px;height:1004px;border:14px solid #C9CFCB;border-bottom:0;border-radius:26px 26px 0 0;background:linear-gradient(#EAF1F0,#DCE7E5);overflow:clip}#fridge i{position:absolute;left:0;right:0;height:12px;background:#B9C4C1}#fridge b{position:absolute;bottom:0;width:96px;border-radius:10px 10px 4px 4px;opacity:.5}#fridge u{position:absolute;right:22px;top:330px;width:16px;height:330px;border-radius:8px;background:#A9B5B2}
#side{position:absolute;top:0;height:1048px}
.page{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;gap:30px;padding:70px 0 90px}
#brand{position:absolute;right:72px;top:52px;height:42px}#from{position:absolute;bottom:64px;font-size:26px;color:#625A4E}
.k{font-size:32px;font-weight:700;color:#B8232F;line-height:1.3}.k::before{content:"";display:inline-block;width:44px;height:4px;background:#B8232F;margin-right:16px;vertical-align:10px}
.t{font:800 88px/1.27 Title,"Noto Serif KR",serif;letter-spacing:-.035em}.t em{font-style:normal;color:#B8232F}.huge{font-size:120px;color:#B8232F}.num{font-size:200px;line-height:1.1}
.t.mid{font-size:68px}.s{font-size:38px;line-height:1.5;font-weight:500}.x{font-size:28px;line-height:1.5;color:#625A4E}
.tight .t{font-size:80px}.tight .t.mid{font-size:74px}.tight .huge{font-size:112px}
.bub{font-size:58px;font-weight:700;line-height:1.4;padding:34px 44px;border-radius:26px;background:#DEE6E3;border-bottom-left-radius:4px}.bub.b{align-self:flex-end;background:#F2E5CA;border-radius:26px 26px 4px 26px;font-size:84px}
.care{font-size:32px;line-height:1.55;font-weight:600;border-left:6px solid #B8232F;padding:6px 0 6px 28px}.typed{font-size:64px;font-weight:700;border:4px solid #1F1B16;border-radius:12px;background:#FFFEFB;padding:14px 40px;min-width:420px}
.dot{display:inline-block;width:22px;height:22px;border-radius:5px;margin-right:12px;vertical-align:-1px}.dot.a{background:#3F5C5A}.dot.b{background:#D6B27A}
.tag{width:850px;background:#FFFEFB;border:2px solid #DAD1C0;border-radius:8px;padding:24px 34px 28px;display:grid;grid-template-columns:auto 1fr;align-items:baseline;gap:2px 28px}
.tag b{grid-column:1/-1;font-size:32px}.tag strong,.two strong{font-size:104px;line-height:1.15;font-weight:800;letter-spacing:-.03em}.tag small,.two small{font-size:34px;font-weight:600;margin-left:6px;color:#625A4E;letter-spacing:0}
.tag span{grid-column:1/-1;font-size:33px;font-weight:600}.tag q{grid-column:1/-1;font-size:33px;padding-top:12px;font-weight:600;line-height:1.4;quotes:"“" "”"}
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
<div id="fridge"></div><div class="big" id="ba"></div><div class="big" id="bb"></div></div><div id="mark"></div>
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
/** 첫 쌍의 컵과 도장 그림을 사이트에서 베껴 둔다. 끝 장면에서는 휴대폰에 다른 쌍이 떠 있다. */
let cups = null;
function copy(which) { if (!cups) { const d = phone(front).document; cups = { seal: d.querySelector(".packs .seal").outerHTML }; for (const s of ["a", "b"]) for (const w of ["front", "back"]) cups[s + w] = d.querySelector(`.packs .${s} .face.${w} svg`).outerHTML; }
  ["a", "b"].forEach((s) => { $("#b" + s).innerHTML = cups[s + which]; }); $("#mark").innerHTML = cups.seal; }
function openShot() { // 냉장고 앞에 큰 컵 두 개가 선다
  copy("front"); P = 1180; cam.up = 1120; $("#p0").style.visibility = "hidden";
  const c = ["#8FA9A5", "#C9B48E", "#A9B9C6", "#C7A59A", "#9FB59A", "#B7A9C0", "#C2BE9A"];
  $("#fridge").innerHTML = [[0, 210], [210, 215]].map(([y, h]) => c.map((x, i) => `<b style="left:${34 + i * 144}px;top:${y + 60 + (i * 37) % 40}px;height:${h - 60 - (i * 37) % 40}px;bottom:auto;background:${c[(i * 3 + y) % 7]}"></b>`).join("") + `<i style="top:${y + h}px"></i>`).join("") + "<u></u>";
  [["#ba", 128, -30], ["#bb", 602, 30]].forEach(([s, x, from], i) => { const n = $(s); n.style.opacity = 1; tween(.7, (k) => place(n, x + from * (1 - k), 1056 - 591 + 40 * (1 - k), 451, (i ? 1 : -1) * (1.5 + 3 * (1 - k))), .06 * i, "out"); });
}
function lean() { // 두 컵이 서로 갸웃한다
  [["#ba", 128, 1], ["#bb", 602, -1]].forEach(([s, x, d]) => { const n = $(s); tween(.75, (k) => { const q = Math.sin(k * Math.PI); place(n, x + 8 * d * q, 465, 451, d * (-1.5 + 4 * q)); }, 0, "line"); });
}
function shrink() { // 큰 컵이 휴대폰 속 컵 자리로 들어간다
  bench(1120, .8); tween(.8, (k) => { cam.up = 1120 * (1 - k); }); tween(.45, (k) => { $("#fridge").style.opacity = 1 - k; }, 0, "line");
  const d = phone(front).document, own = d.querySelector(".packs"); own.style.visibility = "hidden"; tween(0, () => { own.style.visibility = ""; }, .8);
  const at = ["a", "b"].map((s) => { const r = d.querySelector(`.packs .${s} .turn`).getBoundingClientRect(); return { x: 560 - 195 * SC + r.left * SC, y: 36 + r.top * SC, w: d.querySelector(`.packs .${s}`).offsetWidth * SC }; });
  [["#ba", 128, -1.5], ["#bb", 602, 1.5]].forEach(([s, x, r], i) => { const n = $(s); tween(.8, (k) => { place(n, mix(x, at[i].x + (i ? 4 : 0), k), mix(465, at[i].y + (i ? 0 : 4), k), mix(451, at[i].w, k), r); if (k === 1) tween(.12, (q) => { n.style.opacity = 1 - q; }, 0, "line"); }); });
}
function endShot() { // 맞댄 컵과 도장으로 끝난다
  bench(1180, .9); tween(.7, (k) => { cam.up = 1120 * k; });
  copy("back"); tween(.3, (k) => { $("#brand").style.opacity = $("#from").style.opacity = 1 - k; }, 0, "line");
  [["#ba", 128, -700], ["#bb", 602, 700]].forEach(([s, x, from], i) => { const n = $(s); n.style.opacity = 1; place(n, x + from, 465, 451); tween(.9, (k) => place(n, x + from * (1 - k), 465, 451, (i ? 1 : -1) * 1.5), .35, "out"); });
}
/** 휴대폰 화면의 (x, y)가 영상의 어디인지. */
const onStage = (x, y) => { const r = $("#p" + front).getBoundingClientRect(), s = r.width / 390; return [r.left + x * s, r.top + y * s]; };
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


def build(tmp):
    """저장소의 지금 코드와 자료를 임시 폴더에 옮겨, 배포할 때와 같은 하위 경로로 사이트를 만든다. 저장소의 site/는 건드리지 않는다."""
    for x in ("scripts", "src", "static", "data"):
        shutil.copytree(ROOT / x, tmp / x, ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run([sys.executable, str(tmp / "scripts" / "build_site.py")], check=True, capture_output=True, env={**os.environ, "BASE": "/birth-secret", "SITE_URL": LIVE.rstrip("/"), "PYTHONIOENCODING": "utf-8"})
    return tmp / "site"


def local(path):
    """만든 사이트에서 그 주소의 파일을 찾는다."""
    f = MADE / unquote(path.split("?")[0].split("#")[0])
    return f / "index.html" if f.is_dir() else f


def get(path):
    if MADE:
        return local(path).read_text(encoding="utf-8")
    with urllib.request.urlopen(SITE + path, timeout=30) as r:
        return r.read().decode("utf-8")


def facts():
    """자막에 쓸 숫자와 말을 쪽에서 읽고, 저장소의 자료(data/)와 하나하나 맞댄다."""
    pages = {p: get(p) for p in ON_PAGE}
    flat = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r"<br ?/?>|</span><span class=\"ln\">", " ", h)))
    for p, words in ON_PAGE.items():
        text = flat(pages[p])
        gone = [w for w in words if w not in text and w.replace(" ", "") not in text.replace(" ", "")]
        if gone:
            raise SystemExit(f"쪽({p or '첫 화면'})에 없는 말입니다. SCENES를 고치세요: {gone}")
    home = pages[""]
    keys = {"n": "fields.coffee.n", "sib": "fields.coffee.sib", "said": "fields.coffee.said", "weeks": "fields.coffee.week_count", "ais": "fields.coffee.ais", "pn": "fields.protein.n", "psib": "fields.protein.sib", "cn": "fields.coin.n", "csib": "fields.coin.sib"}
    v = {k: int(re.search(rf'data-f="{re.escape(f)}">(\d+)<', pages["found/"]).group(1)) for k, f in keys.items()}
    verified = json.loads((ROOT / "data" / "verified.json").read_text(encoding="utf-8"))["values"]
    data = json.loads((ROOT / "data" / "siblings.json").read_text(encoding="utf-8"))
    for k, f in keys.items():
        want = data
        for step in f.split("."):
            want = want[int(step)] if isinstance(want, list) else want[step]
        if v[k] != want or v[k] != verified.get(f, v[k]):
            raise SystemExit(f"화면과 저장소의 자료가 다릅니다: {f} 화면 {v[k]}, siblings.json {want}, verified.json {verified.get(f)}")
    # 시연용 값으로 나올 100ml당 값. 찍을 때 화면이 낸 답과 다시 맞댄다
    a, b = (PRICE["p" + s] / PRICE["c" + s] * 100 for s in "ab")
    v["ua"], v["ub"], v["gap"] = round(a), round(b), round(abs(a - b))
    v["cheap"] = "맥심 T.O.P" if a < b else "서울우유 커피타운"
    # 화면의 인용과 GenRank API로 받아 둔 답을 맞댄다
    raw = json.loads((ROOT / ANSWER).read_text(encoding="utf-8"))
    text = json.dumps(raw, ensure_ascii=False)
    v["question"] = raw["question"]["text"]
    for k in "ab":
        v["quote_" + k] = json.loads(html.unescape(re.search(r'data-paper="([^"]+)"', home).group(1)))[k]["text"]
        if v["quote_" + k] not in text:
            raise SystemExit(f"화면의 인용이 받아 둔 GenRank 답에 없습니다: {v['quote_' + k]}")
    return v


def make_cues(v):
    words = {**v, **{k + "_say": native(v[k]) for k in ("n", "sib", "pn", "psib", "cn", "csib")}, "gap_say": sino(v["gap"]), "site": SITE,
             "slips": "".join(f"<i{' class=on' if i < v['sib'] else ''}></i>" for i in range(v["n"]))}
    cues = []
    for name, say, page in SCENES:
        c = {"name": name, "say": say.format(**words), "html": re.sub(r"\{(\w+)\}", lambda m: str(words.get(m[1], m[0])), page)}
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
    """사이트를 눌러 가며 한 장씩 찍어 소리 없는 영상을 만든다. 문장마다 시작한 때와, 장마다 휴대폰의 자리를 돌려준다."""
    from playwright.sync_api import sync_playwright
    errors, seats, sounds = [], [], []
    enc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-bf", "2", "-g", str(fps * 2),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", str(silent)], stdin=subprocess.PIPE)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--lang=ko-KR"])
        ctx = br.new_context(viewport={"width": 1920, "height": 1080}, locale="ko-KR", timezone_id="Asia/Seoul", has_touch=True, service_workers="block")
        left = []  # 링크를 눌러 밖으로 나간 주소

        def outside(r):
            if r.request.is_navigation_request():
                left.append(r.request.url)
                r.fulfill(status=204)  # 주소만 확인하고 화면은 그대로 둔다
            else:
                r.abort()
        ctx.route(lambda u: not u.startswith((SITE, "data:", "blob:")), outside)
        if MADE:
            def ours(r):
                f = local(r.request.url[len(SITE):])
                kind = {".js": "text/javascript", ".woff2": "font/woff2", ".webp": "image/webp"}.get(f.suffix) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                r.fulfill(body=f.read_bytes(), content_type=kind + ("; charset=utf-8" if kind.startswith("text/") else "")) if f.is_file() else r.fulfill(status=404)
            ctx.route(lambda u: u.startswith(SITE), ours)
        ctx.route("**/__stage", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=STAGE))
        ctx.add_init_script(CLOCK)
        ctx.add_init_script(f"if (location.pathname.endsWith('/play/')) Math.random = () => {(SEED + 0.5) / 1e6}")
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
            js("d => { window.__day = d }", day + "T15:00:00+09:00")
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
                if over > 0.25 and c["name"] != "buy":
                    print(f"  '{c['name']}': 화면이 목소리보다 {over:.1f}초 깁니다")
                until(c["len"] + gap)

        def sfx(kind, delay=0.0):
            sounds.append((now[0] + delay, kind))

        try:
            def drag(sel, dx, dur):
                """손가락 점으로 sel을 dx만큼 끈다. 사이트가 받는 것은 실제 마우스 움직임이다."""
                x, y = spot(sel)
                js("([x, y]) => dot(x, y)", [x, y])
                go(0.36)
                page.mouse.move(*js("([x, y]) => onStage(x, y)", [x, y]))
                page.mouse.down()
                steps = max(4, round(dur * fps))
                for i in range(1, steps + 1):
                    k = i / steps
                    at = x + dx * (k * k * (3 - 2 * k))
                    js("([x, y]) => { $('#dot').style.left = x + 'px'; $('#dot').style.top = y + 'px'; wake = true; }", [at, y])
                    page.mouse.move(*js("([x, y]) => onStage(x, y)", [at, y]))
                    if shown().evaluate("!!document.querySelector('.stage.met')"):
                        break
                    go(1 / fps)
                page.mouse.up()
                ready(shown())
                js("lift(.1)")
                if not shown().evaluate("!!document.querySelector('.stage.met')"):
                    raise RuntimeError("끌었는데 맞대지지 않았습니다")

            def put(sel, text, dur=0.3):
                """칸을 누르고 한 글자씩 넣는다."""
                tap(sel, quick=True)
                for i in range(1, len(text) + 1):
                    shown().locator(sel).first.evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); }", text[:i])
                    js("wake = true")
                    go(dur / len(text))

            def at(f, sel, top):
                f.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", top_of(f, sel) - top)

            # 냉장고 앞: 큰 컵 둘이 서고, 휴대폰 속 컵이 된다
            load("")
            js("front = 1")
            f0 = shown()
            js("document.fonts.load('800 80px Title', '형제').then(() => document.fonts.ready)")
            js("openShot()")
            cue("ask", tight=True)
            until(word("둘이"))
            js("lean()")
            until(by["ask"]["len"] - 0.75)
            js("shrink()")

            # 끌어 맞대기: 번호 열한 칸이 말에 맞춰 맞물리고, '형제'에 도장이 떨어진다
            cue("meet")
            drag(".pack.a .turn", 175, by["meet"]["len"] - 0.55)
            met = now[0]
            js("look(195, 335, 1.85, .7)")
            until(by["meet"]["len"] + QUICK["meet"])
            cue("lock", tight=True)
            # 끌어서 맞대면 도장은 1.35초에 떨어진다. '형제입니다'를 말하는 때에 맞춰 시계의 빠르기를 고른다
            gone = now[0] - met
            slow = (1.35 - gone) / (by["lock"]["len"] + QUICK["lock"] + 0.02)
            js("r => { rate = r }", slow)
            for i in range(11):
                sfx("tick", max(0, (0.15 + i * 0.07 + 0.2 - gone) / slow))
            cue("stamp", tight=True)
            js("rate = 1")
            sfx("thud", 0.17)
            stamped = now[0] + 0.17
            go(0.17)
            js("tween(.32, (k) => { cam.k = 1 + .05 * Math.sin(k * Math.PI); }, 0, 'line')")
            go(0.35)
            glide(".lock .who", 200, 0.7)  # 사이트가 결과로 넘기는 것을 받아, 도장과 번호와 두 컵의 말이 한 화면에 들게 멈춘다
            js("look(195, 275, 1.75, .8)")
            until(word("등록") - 0.1)
            js("reveal('#same')")

            # 두 컵이 주고받는 말
            cue("talk")
            js("look(195, 350, 1.95, .8)")
            until(word("형") - 0.1)
            js("reveal('#hyung')")

            # 단서
            cue("honest")
            js("bench(820, .7)")
            js("look(195, 400, 1.6, .8)")
            glide(".verdict > .caveat", 330, 1.0)
            go(1.0)
            js("r => box(r)", shown().locator(".verdict > .caveat").evaluate("e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"))
            until(by["honest"]["len"])
            js("unbox()")

            # 찾은 것
            f = load("found/")
            at(f, ".band .slips", 90)
            cue("thirteen")
            js("look(195, 330, 1.35, .55)")
            js("flip(1)")
            js("page.querySelectorAll('.slips i').forEach((x, i) => { x.style.opacity = 0; tween(.25, (k) => { x.style.opacity = k; }, .5 + i * .03); })")
            js("page.querySelectorAll('.slips .on').forEach((x, i) => { x.style.background = '#E7E0D1'; tween(.2, (k) => { x.style.background = k === 1 ? '#B8232F' : '#E7E0D1'; }, %f + i * .06); })" % (word(native_word(by["thirteen"], "편", 1)) - 0.2))
            cue("zero")
            glide(".band .flow p b:has([data-f='fields.coffee.said'])", 420, 0.8)
            js("look(195, 420, 1.6, .8)")

            # 원문 링크를 실제로 누른다
            cue("source")
            glide(".band .flow a.gr", 420, 0.6)
            until(word("링크") - 0.2)
            tap(".band .flow a.gr")
            for _ in range(50):
                if left:
                    break
                page.wait_for_timeout(100)
            if left != [ASK]:
                raise RuntimeError(f"링크가 다른 곳으로 갑니다: {left}")
            js("reveal('#u1')")
            js("reveal('#u2', .25)")
            js("reveal('#u3', .5)")

            # 도장 바로 아래에서 값 넣기
            at(f0, ".buy .cost", 230)
            cue("price")
            js("look(195, 400, 1.45, .55)")
            js("flip(-1)")
            go(0.6)
            for n in ("pa", "pb"):
                put(f".buy [data-n={n}]", str(PRICE[n]))
            for n in ("ca", "cb"):
                if f0.locator(f".buy [data-n={n}]").input_value() != str(PRICE[n]):
                    raise RuntimeError(f"화면이 채워 둔 용량이 다릅니다: {n}")
            want = "100ml에 맥심 T.O.P {ua}원, 서울우유 커피타운 {ub}원. {cheap} 쪽이 {gap}원 쌉니다.".format(**facts_v)
            got = f0.locator(".buy .unit").inner_text().strip()
            if got != want:
                raise RuntimeError(f"화면의 답이 자막과 다릅니다: {got}")
            glide(".buy .cost", 60, 0.7)
            js("reveal('#per')")
            until(word(facts_v["cheap"][:2]) - 0.1)
            js("reveal('#less')")

            # 담고, 확인서를 만든다. 오른쪽의 큰 그림은 화면에서 만든 바로 그 그림이다
            cue("keep")
            glide(".buy .watch", 330, 0.4)
            go(0.35)
            tap(".buy .watch", quick=True)
            if "수첩에 담았습니다" not in f0.locator(".buy .kept").inner_text():
                raise RuntimeError("담기지 않았습니다")
            until(word("형제") - 0.35)
            glide(".verdict .make", 330, 0.4)
            go(0.42)
            tap(".verdict .make", quick=True)
            f0.wait_for_selector(".verdict .sheet figure img")
            js("""async (src) => { const i = new Image(); i.src = src; await i.decode(); $("#sheet").append(i); rise($("#sheet"), .1); }""",
               f0.evaluate("async () => { const b = await (await fetch(document.querySelector('.verdict .sheet figure img').src)).blob(); return new Promise(r => { const x = new FileReader(); x.onload = () => r(x.result); x.readAsDataURL(b); }); }"))
            ready(f0)
            go(0.1)
            glide(".verdict .sheet figure", 130, 0.7)

            # 다시 온 날. 방금 담은 기록의 날짜와 주를 한 주 앞으로 돌려, 한 주 뒤에 다시 연 것처럼 한다
            f0.evaluate("""([week, day]) => { const v = JSON.parse(localStorage.getItem('kin:book')); v.seen = week; v.last = day;
              for (const s in v.watch) { v.watch[s].week = week; v.watch[s].paid.day = day; } localStorage.setItem('kin:book', JSON.stringify(v)); }""", [FIRST_WEEK, FIRST_DAY])
            f = load("")
            head = f.locator("#again summary").first.inner_text()
            cue("again", rows=re.search(r"달라진 것 (\d+)가지", head).group(1))
            js("look(195, 330, 1.3, .55)")
            js("flip(1)")
            go(0.7)
            tap("#again > details > summary", quick=True)
            past = shown().locator("#again").inner_text()
            for w in (f"지난번({FIRST_DAY}) 적은 값", f"100ml에 {facts_v['ua']}원", f"100ml에 {facts_v['ub']}원"):
                if w not in past:
                    raise RuntimeError(f"다시 온 화면에 없습니다: {w}")
            until(word("그때") - 0.2)
            js("reveal('#past')")
            shown().evaluate("""y => __glide(y, 900)""", shown().evaluate("""() => [...document.querySelectorAll('#again p')].find((x) => x.textContent.startsWith('지난번(')).getBoundingClientRect().top + scrollY - 330"""))
            go(0.95)
            js("r => box(r)", shown().evaluate("""() => { const r = [...document.querySelectorAll('#again p')].find((x) => x.textContent.startsWith('지난번(')).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"""))
            until(by["again"]["len"])
            js("unbox()")
            shown().evaluate("localStorage.clear()")

            # 내 손의 둘. 이름을 넣어 고른다
            load("check/")
            cue("check")
            js("look(195, 330, 1.35, .5)")
            js("flip(1)")
            until(word("티오피") - 0.75)
            js("reveal('#typed', .3)")
            put("#brand", "티오피", 0.45)
            go(0.15)
            glide("#brand-list a.put:visible", 460, 0.3)
            go(0.32)
            tap("#brand-list a.put:visible", quick=True)
            go(0.35)
            js("reveal('#bynum')")
            put("#brand", "커피타운", 0.3)
            glide("#brand-list a.put:visible", 460, 0.3)
            go(0.32)
            tap("#brand-list a.put:visible", quick=True)
            go(1.0)

            # 코인육수 쌍
            shown().evaluate("localStorage.clear()")
            f = load("")
            f.evaluate("() => { sessionStorage.clear(); document.querySelectorAll('#chips a')[2].click(); }")
            ready(f)
            f.evaluate("__tick(1500)")
            f.evaluate("scrollTo({ top: 0, behavior: 'instant' })")
            cue("more")
            js("look(195, 330, 1.35, .5)")
            js("flip(1)")
            go(0.5)
            tap(".meet", quick=True)
            js("rate = 1.3")
            until(by["more"]["len"])
            js("rate = 1")

            # 놀이. 첫 화면의 단추를 눌러 들어가고, 섞는 씨앗만 고정해 처음 여는 사람과 같은 화면에서 늘 같은 둘이 만난다
            f = load("")
            f.evaluate("localStorage.clear()")
            at(f, ".thisweek", 560)
            cue("play")
            js("look(195, 470, 1.3, .5)")
            js("flip(1)")
            go(0.6)
            f.evaluate("() => addEventListener('click', (e) => { const a = e.target.closest('a'); if (a) { window.__went = a.href; e.preventDefault(); } }, true)")
            tap(".thisweek .btn", quick=True)
            if f.evaluate("window.__went") != SITE + "play/":
                raise RuntimeError(f"놀이 단추가 다른 곳으로 갑니다: {f.evaluate('window.__went')}")
            f = load("play/")
            if f.locator(".nav a").count() != 5 or f.locator("#told").inner_text().strip():
                raise RuntimeError("놀이의 첫 화면이 아닙니다")
            js("look(195, 330, 1.3, .5)")
            js("flip(1)")
            go(0.6)
            until(word("번갈아") - 0.3)
            js("reveal('#turns')")
            tap(f"#cups li:nth-child({PICKS[0] + 1}) .cup", quick=True)
            go(1.9)  # 상대 차례는 1.3초 뒤에 저절로 뒤집힌다
            if f.locator("#cups .cup.open").count() != 2:
                raise RuntimeError("상대가 뒤집지 않았습니다")
            until(by["play"]["len"] - 0.75)
            pair = dict(zip(("kin_a", "kin_b"), f.evaluate("""(picks) => { const P = JSON.parse(document.querySelector('#play').textContent), b = P.decks[0].boards[0], r = shuffled(b.cards, %d).map((x) => P.cards[x.card]); return picks.map((i) => r[i].label); }""" % SEED, list(PICKS))))
            tap(f"#cups li:nth-child({PICKS[1] + 1}) .cup", quick=True)
            until(by["play"]["len"] + GAP)
            cue("buy", **pair)
            js("look(195, 340, 1.3, .6)")
            for _ in range(60):
                if f.locator("#clash.landed").count():
                    break
                go(1 / fps)
            sfx("thud")
            if f.locator("#who").inner_text().strip() != "오늘은 내가 삽니다" or f.locator("#card .turned h2").all_inner_texts() != list(pair.values()):
                raise RuntimeError("산 사람이 자막과 다릅니다")
            until(by["buy"]["len"] + 0.9)  # 도장과 산 사람을 읽을 틈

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
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--live", action="store_true", help="저장소 대신 배포된 사이트를 찍는다")
    ap.add_argument("--frames", type=Path, help="장면마다 세 장씩 뽑아 둘 폴더")
    ap.add_argument("--voice", action="store_true", help="목소리만 만들어 길이를 본다")
    ap.add_argument("--check", type=Path, help="이 영상의 빈 화면만 검사한다")
    args = ap.parse_args()
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    if args.check:
        return int(report(blanks(ff, args.check), args.fps))
    global MADE
    keep = tempfile.TemporaryDirectory(prefix="birth-secret-site-", ignore_cleanup_errors=True)
    if not args.live:
        MADE = build(Path(keep.name))
    values = facts()
    cues = make_cues(values)
    voices(cues, ff)
    print("숫자와 말이 화면, data/와 같습니다. 음성 서비스가 읽은 낱말도 적은 말과 같습니다.")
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
    if not 58 <= total <= 75:
        print(f"길이가 58~75초를 벗어났습니다({total:.1f}초). SCENES의 말을 고치세요.")
        bad = True
    if stamped > 9.5:
        print("도장이 9.5초를 넘겨 찍힙니다.")
        bad = True
    if abs(video - audio) > 0.15:
        print("화면과 소리의 길이가 다릅니다.")
        bad = True
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
