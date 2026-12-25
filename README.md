# 출생의 비밀
**AI가 따로 권한 맥심 T.O.P 컵과 서울우유 커피타운, 등록 기록에는 같은 업소입니다.**

AI에게 편의점 컵커피를 물었더니 한 답에서 두 컵을 따로 권했습니다. 두 제품의 등록 번호를 맞대 보니 앞 11자리가 똑같았습니다. 상표는 다르지만, 식품안전나라 등록 기록에는 같은 업소인 (주)서울에프엔비 횡성지점이 올라 있습니다. 확인한 T.O.P 라벨의 판매원 줄에는 서울우유협동조합도 적혀 있었습니다. 사촌이 아니라 형제입니다. 2026년 12월 26일에 본 등록 기록과 온라인몰 상품 정보 기준입니다. T.O.P는 2026년 8월 포장이 바뀌기 전 라벨을 확인했습니다. 실물 컵과 팩은 보지 않았습니다. 실제 제조원은 제품 뒷면에서 확인하세요. 맛과 배합은 저마다 다릅니다.

편의점이나 마트에서 비슷한 두 개를 들고 망설일 때 여는 휴대폰 화면입니다. 끌어 맞대면 번호가 맞물리고 '형제' 도장이 찍힙니다. 그다음 무엇을 보고 고를지까지 이어집니다. 출처: [GenRank.com](https://www.genrank.com)

배포 주소: https://wjdwlsdn1216.github.io/birth-secret/ · 저장소: https://github.com/wjdwlsdn1216/birth-secret · 시연 영상: https://youtu.be/YW3dmVf60bI · GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작

## 휴대폰 화면
| 첫 화면 | 맞댄 뒤 도장 | 결과 뒤 할 일 |
|---|---|---|
| <img src="docs/screens/first-390.png" width="240" alt="390px 첫 화면. 맥심 T.O.P와 서울우유 커피타운 두 컵, 뒷면 맞대기 단추, 단서"> | <img src="docs/screens/stamp-390.png" width="240" alt="번호 11칸이 맞물리고 형제 도장이 찍힌 화면"> | <img src="docs/screens/todo-390.png" width="240" alt="원재료를 견준 답과 두 값을 넣어 100ml에 얼마인지, 어느 쪽이 싼지 나온 화면"> |

| 내 둘 맞대기 `/check/` | 수첩 `/note/` | 지난번 뒤 달라진 것 |
|---|---|---|
| <img src="docs/screens/check-390.png" width="240" alt="두 제품을 맞대 형제로 나온 결과와 단서, 값 칸"> | <img src="docs/screens/note-390.png" width="240" alt="수첩에 적힌 두 컵의 값과 주별 기록"> | <img src="docs/screens/again-390.png" width="240" alt="다시 열었을 때 맨 위에 나오는, 실제로 달라진 쌍의 묶음과 지난번에 적은 값, 오늘 값 넣기 단추"> |

390px 휴대폰 폭에서 실제로 눌러 가며 찍었습니다(`python scripts/capture.py --screens`). 값은 시연하려고 넣은 것입니다. 320~1440px 여덟 폭과 글자 200%에서 옆으로 넘치는 쪽은 없습니다([docs/개발.md](docs/개발.md)). [넓은 화면](docs/screens/first-1280.png) · [넓은 화면에서 맞댄 뒤](docs/screens/stamp-1280.png)

## 찾은 것
- **컵커피:** AI 답 66편 가운데 13편이 같은 번호로 등록된, 상표가 다른 커피를 함께 권했습니다(9주, AI 9종). 등록 업소가 같다고 말한 답은 0편입니다. 이 66편 가운데 여기 나온 상표의 제조사나 유통사를 말한 답은 4편 있었습니다.
- **단백질 음료:** 매일 셀렉스와 남양 테이크핏 맥스를 따로 권한 답이 65편 가운데 8편입니다(66편을 받았고 한 편은 빈 답). 둘은 같은 번호로 올라 있습니다. 테이크핏 맥스의 다른 번호에는 오리온 닥터유 프로, 일동후디스 하이뮨 액티브, 빙그레 더단백 커피가 함께 올라 있고, 이 넷 가운데 둘 이상을 권한 답이 20편입니다. 테이크핏 맥스는 두 곳에 등록된 제품이라 내 팩의 번호를 봐야 합니다.
- **코인육수:** 한 답이 한 알 279원과 534원으로 소개한 샘표 연두와 해통령도 번호 앞 11자리가 같았습니다(Microsoft Copilot, 측정 주 2026-10-25). 답 66편 가운데 12편이 이런 둘을 권했습니다(봉지에 따라 번호가 다를 수 있는 이름 포함).

## 써 보는 순서
1. 첫 화면에서 컵을 끌거나 [뒷면 맞대기]를 누릅니다. 번호 열한 칸이 맞물리고 도장이 찍힙니다.
2. 도장 아래 할 일을 합니다: 원재료명이 비슷한지 누르고 두 값을 넣으면 100ml에 얼마인지, 어느 쪽이 얼마 싼지, 무엇을 고르면 되는지 나옵니다. 확인한 용량은 미리 채워 두었습니다. [이 쌍 담아 두기]로 남깁니다.
3. [/check/](https://wjdwlsdn1216.github.io/birth-secret/check/)에 내가 든 두 제품의 이름이나 번호를 넣으면 형제, 사촌, 다른 곳으로 갈립니다. 번호를 찾기 전이면 제품 이름만 둘 골라도 됩니다. "티오피"나 "TOP"처럼 흔히 쓰는 이름으로도 찾습니다.

## 실행 방법
```
python scripts/build_site.py      # 키 없이 저장소의 자료로 site/에 88쪽을 만든다 (Python 3.12 이상, 설치할 패키지 없음)
python scripts/serve.py           # http://127.0.0.1:8765/
```

## 쓴 GenRank API 경로 (`https://www.genrank.com/api/v2`, 받는 곳 [`fetch_genrank.py:114`](scripts/fetch_genrank.py#L114) main)
- `GET /questions/{slug}/results?week=…` → 질문 13개의 AI 답 원문 457편과 답마다 뽑힌 추천 항목(entities). 함께 권한 편수가 적힌 쌍은 이 추천 항목에서 한 답에 함께 나온 둘을 세어 찾습니다([`build_data.py:59`](scripts/build_data.py#L59) hits). 컵커피와 단백질 음료는 이름만으로 맛을 알 수 없어, 답 원문을 읽고 가린 [data/judged.json](data/judged.json)으로 셉니다([`build_data.py:80`](scripts/build_data.py#L80) read_judged). 화면에 인용한 AI의 말과 값도 이 원문에서 오고, 글자 그대로 없으면 검사가 멈춥니다([`check_site.py:315`](scripts/check_site.py#L315) check_quotes).
- `GET /runs` → 측정 주 목록. 새 주가 나왔는지 봅니다.
- 등록 번호는 GenRank가 아니라 식품안전나라, 식약처 API, 실물 포장에서 왔습니다. 두 제품이 주고받는 대사는 손으로 썼습니다.

## 자료 옆의 GenRank.com 링크
- AI가 한 말과 편수 옆: 그 답의 질문 쪽 `www.genrank.com/ko-kr/q/{slug}`. 예: "GenRank.com에서 이 질문 보기". 질문이 여럿이면 질문 글을 그대로 적습니다 ([`site_core.py:113`](scripts/site_core.py#L113) gr_q)
- 상표 이름 옆: 그 상표 쪽 `/ko-kr/e/{slug}`. 예: "GenRank.com에서 해통령 보기" ([`site_core.py:122`](scripts/site_core.py#L122) gr_entity)
- 분야와 질문 쪽: 카테고리 쪽 `/ko-kr/c/{key}`도 답니다([`site_core.py:127`](scripts/site_core.py#L127) gr_category).
- 번호를 넣은 결과와 수첩에도 같은 링크가 붙습니다([`app.js:91`](src/app.js#L91) askLink, [`app.js:99`](src/app.js#L99) brandLink). GenRank에서 온 수와 인용 1,671곳 가운데 하나라도 링크가 없으면 배포를 멈춥니다([`check_site.py:119`](scripts/check_site.py#L119) check_links).

## 주소 (쪽마다 HTML 파일 하나)
- 쌍 27개: https://wjdwlsdn1216.github.io/birth-secret/pair/맥심-T-O-P-서울우유-커피타운/ · https://wjdwlsdn1216.github.io/birth-secret/pair/매일-셀렉스-프로핏-남양-테이크핏-맥스/ · https://wjdwlsdn1216.github.io/birth-secret/pair/샘표-연두-해통령/ · 분야 7개: https://wjdwlsdn1216.github.io/birth-secret/f/컵커피/
- 질문 13개: https://wjdwlsdn1216.github.io/birth-secret/q/food-coffee-best-rtd-coffee/ · 만든 곳 33개: https://wjdwlsdn1216.github.io/birth-secret/family/20080395120/
- `/check/` 내 둘 맞대기, `/note/` 수첩, `/where/` 번호 위치, `/market/` 직접 찍은 7가지, `/found/` 찾은 것, `/week/` 주마다 달라진 것, `/about/` 방법과 한계. `sitemap.xml`에 87개 주소, `robots.txt`는 배포 빌드 때 만듭니다.

## 쪽마다 제목, 설명, 공유 그림 ([`site_core.py:171`](scripts/site_core.py#L171) page)
- `/`: title "출생의 비밀: AI가 따로 권한 커피 두 컵, 등록 기록에는 같은 업소" / description "맥심 T.O.P 컵과 서울우유 커피타운, 뒷면 번호를 맞대면 형제인지 나옵니다. 컵커피를 물은 AI 답 66편 가운데 13편이 같은 번호로 등록된, 상표가 다른 커피를 함께 권했고, 등록 업소가 같다고 말한 답은 0편입니다." / og:image `/og/home.png`
- `/pair/맥심-T-O-P-서울우유-커피타운/`: title "맥심 T.O.P와 서울우유 커피타운, 번호 앞 11자리가 같습니다 | 출생의 비밀" / description "맥심 T.O.P와 서울우유 커피타운: 번호 앞 11자리가 20080395120으로 같습니다. AI가 둘을 한 답에서 함께 권한 것은 2편, 같다고 말한 답은 0편. 등록 이름과 출처까지." / og:image `/og/pair/맥심-T-O-P-서울우유-커피타운.png`

## 안 될 때 화면에 보이는 문구
- 자료에 없는 번호: "아직 자료에 없는 번호입니다. 틀린 번호라는 뜻은 아닙니다. 한 자리만 달라도 다른 곳으로 나오니 번호를 한 번 더 봐 주세요. …" + [식품안전나라에서 찾기]
- 자료에 없는 상표: "‘○○’는 아직 자료에 없는 상표입니다. 영어로 적었으면 한글로도 한 번 적어 보세요. AI 답에 안 나왔거나, 나왔어도 만든 곳을 확인하지 못한 제품입니다. 뒷면 번호 앞 11자리를 아래 칸에 넣으면 그대로 맞댈 수 있습니다." 화장품이면: "화장품은 번호가 없어 여기서 맞대지 못합니다. 상자의 ‘화장품제조업자’ 줄을 견주세요."
- 자료 요청 실패: "건강기능식품 제품 이름을 불러오지 못했습니다(응답 404). 번호 맞대기와 값 견주기는 그대로 됩니다. 제품 이름만 덜 나옵니다." + [다시 불러오기]. 괄호 안은 "응답 500", "자료가 깨져 있음", "인터넷 연결이 안 되거나 답이 늦음"으로 바뀝니다.
- 주간 갱신에서 GenRank API가 실패: 배포하지 않아 앞 주 자료가 그대로 남습니다. 최근 측정 주에서 열흘이 지나면 화면 맨 위에 "자료가 1주 전 것입니다. 새 측정을 받지 못해 … 측정 주의 자료를 그대로 보입니다. 맞대기와 수첩은 그대로 됩니다."
- 짧은 번호: "11자리가 안 됩니다. 지금 7자리입니다. 뒷면 번호를 앞에서부터 그대로 넣으세요." · 바코드: "바코드 숫자(880…)로 보입니다. …" · 번호 둘: "번호가 두 개 들어왔습니다. 소비기한 옆 글자와 같은 쪽을 골라 주세요." · 영문 O: "숫자 0 자리에 글자 O가 섞인 것 같습니다. …" · g와 개수: "단위가 섞였습니다. …"
- 저장 막힘, 오프라인, 받아 둔 화면은 맨 위 띠로 알립니다. 스크립트가 꺼져도 첫 쌍의 결과가 보입니다. 문구는 첫 HTML에 있습니다([`site_pages.py:512`](scripts/site_pages.py#L512) checker). 위 상태를 모두 실제로 일으켜 보는 시험이 [walkthrough.py](scripts/walkthrough.py)에 있습니다.

## 다시 여는 때
- 첫 화면 맨 위에 "이번 주 새 소식 9쌍, 2026-12-20 주"처럼 이번 측정 주의 날짜가 나오고, 펴면 달라진 쌍이 나옵니다([`site_pages.py:665`](scripts/site_pages.py#L665) week_bar). [/week/](https://wjdwlsdn1216.github.io/birth-secret/week/)의 "이번 주의 형제" 한 쌍은 주마다 바뀝니다. 지난주에 건 쌍은 쉽니다([`site_pages.py:641`](scripts/site_pages.py#L641) star).
- 새 측정 주는 7일마다 나오고, 이 사이트는 월요일에 받아 이번 주의 형제, 달라진 쌍, 모든 편수를 다시 셉니다. [매주 월요일 달력에 넣기](https://wjdwlsdn1216.github.io/birth-secret/week.ics)와 [새 소식 주소](https://wjdwlsdn1216.github.io/birth-secret/feed.xml)가 있습니다([`site_feed.py:48`](scripts/site_feed.py#L48) calendar, [`site_feed.py:27`](scripts/site_feed.py#L27) feed). 지난 주들은 [/week/](https://wjdwlsdn1216.github.io/birth-secret/week/)에 있습니다.
- 첫 화면에서 값을 넣고 담은 쌍도, `/check/`에서 수첩에 적은 둘도 다음에 오면 첫 화면 맨 위와 수첩에 지난 값과 [오늘 값 넣기]가 나옵니다. 누르면 용량이 채워진 값 칸으로 바로 가고, 새 값을 넣으면 "지난번보다 30원 내렸습니다"처럼 오르내린 만큼이 나옵니다. 담아 둔 쌍의 편수가 바뀌어도 거기서 알립니다.
- 다시 오면 같은 자리에 "지난번 뒤 달라진 것 5가지"처럼 새로 함께 권한 쌍과 빠진 쌍이 묶여 나옵니다. 두 주 모두 함께 나오지 않은 쌍은 세지 않습니다. 마지막으로 본 측정 주와 이번 주를 저장된 주별 자료로 견준 것이고, 그 주의 자료가 없으면 없다고 적습니다([`app.js:120`](src/app.js#L120) since). 첫 화면의 "이번 주에도 AI는 둘을 따로 권했을까요?"에는 형제 쌍마다 주별 기록이 있고(가장 자주 함께 나온 쌍부터, 나머지는 접어 둠), 세지 않은 주는 줄로 남깁니다([`site_pages.py:472`](scripts/site_pages.py#L472) roll).
- 맞댄 결과는 '형제 확인서' 그림 한 장으로 보내거나 저장합니다. 두 이름, 번호 앞 11자리, AI가 한 말, 측정 주, 확인한 날과 단서, 출처가 들어가고 그림은 기기 안에서 그립니다([`app.js:161`](src/app.js#L161) drawPaper).

## 화면의 모양
마트 매대에서 가져왔습니다. 밝은 종이 바탕에 매대를 놓고, 그 위에 직접 그린 컵, 팩, 봉지와 직접 찍은 사진을 세웁니다. 메뉴는 휴대폰에서 엄지가 닿는 아래에, 900px부터는 위에 있습니다. 적은 값은 모두 [style.css](src/style.css)의 값이고, 다르면 검사가 멈춥니다([`check_site.py:183`](scripts/check_site.py#L183) check_design).
- **색:** 밝은 종이 #FBFAF6에 먹 #1F1B16. 포장과 사진이 서는 매대만 #F1ECE0입니다. 붉은 #B8232F는 도장, 맞물린 번호, 사진 위의 테, 누를 단추, 만든 곳을 확인한 이름에만 씁니다. ([`style.css:5`](src/style.css#L5))
- **포장:** 컵, 종이팩, 봉지, 상자를 직접 그렸습니다. 왼쪽은 청록 #3F5C5A, 오른쪽은 황토 #D6B27A. 끌면 뒤집혀 뒷면이 나오고, 번호 11칸이 하나씩 맞물린 뒤 도장이 8도 기울어 찍힙니다. ([`style.css:5`](src/style.css#L5), [`style.css:78`](src/style.css#L78))
- **글자:** 본문 17px, 줄 간격 1.65배. 제목은 명조로 휴대폰에서 28~34px, 넓은 화면에서 44px입니다. 두 상표 이름이 들어가는 긴 제목만 조금 작게 둡니다. ([`style.css:6`](src/style.css#L6), [`style.css:10`](src/style.css#L10), [`style.css:22`](src/style.css#L22), [`style.css:235`](src/style.css#L235))
- **누르는 자리:** 단추, 메뉴, 글 속 링크까지 모두 높이 48px 이상이고 서로 겹치지 않습니다. 맞대기 단추는 60px입니다. ([`style.css:90`](src/style.css#L90), [`style.css:36`](src/style.css#L36))
- **배치:** 휴대폰은 메뉴가 엄지가 닿는 아래에 있고, 넓은 화면은 왼쪽에 포장, 오른쪽에 글을 둡니다. 글자를 두 배로 키워도 넘치지 않습니다. ([`style.css:55`](src/style.css#L55), [`style.css:234`](src/style.css#L234))

폭마다 잰 크기와 누르는 자리 높이는 [docs/개발.md](docs/개발.md)에 있습니다.

## 무엇이 어디서 오나
| 화면에 보이는 것 | 나온 곳 | 코드 |
|---|---|---|
| 어떤 둘을 맞댈지, 함께 권한 편수, 주마다 달라진 것 | GenRank API 응답의 추천 항목(entities)에서 계산 | [`build_data.py:59`](scripts/build_data.py#L59) hits, [`build_data.py:184`](scripts/build_data.py#L184) weekly |
| 컵커피와 단백질 음료에서 AI가 말한 제품 | 답 원문을 읽고 손으로 가림. 적어 둔 글이 원문에 없거나 등록 뒤 번호가 비면 빌드가 멈춤 | [data/judged.json](data/judged.json) |
| 두 제품의 소개 문장, AI 이름, 측정 주 | GenRank API 응답의 답 원문. 글자 그대로 없으면 검사가 멈춤 | [`check_site.py:315`](scripts/check_site.py#L315) check_quotes |
| 상표와 질문 목록, GenRank.com 주소 | GenRank API 응답의 이름과 slug | [`site_core.py:122`](scripts/site_core.py#L122) gr_entity |
| 건강기능식품의 번호와 업소 | 식약처 건강기능식품정보 API 응답(제품 542개). 응답에 없는 번호가 있으면 빌드가 멈춤 | [`build_data.py:222`](scripts/build_data.py#L222) health_numbers |
| 식품의 번호, 화장품제조업자 | 손으로 찾아 적음(조회 화면, 상품고시, 온라인몰 상품 정보, 실물 포장). 근거 주소와 날짜도 함께 | [data/makers.json](data/makers.json) |
| AI가 말한 이름과 등록 제품 잇기, 보여 줄 문장 고르기, 두 제품의 대사 | 손으로 적음 | [data/makers.json](data/makers.json) |

결과 아래 "무엇을 보고 형제라고 하나요"를 펴면 "이 쌍은 GenRank API로 받은 답 66편 가운데 2편에서 함께 나왔습니다"처럼 쌍마다 센 수가 나옵니다([`site_pages.py:288`](scripts/site_pages.py#L288) stage).

## 함께 쓴 자료
- 식품안전나라 등록 기록: 제품마다 업소, 번호, 확인한 날, 출처 주소를 [data/makers.json](data/makers.json)에 적었다. 컵커피, 단백질 음료, 코인육수 세 상표는 조회 화면에 나온 줄을 [data/foods/records.json](data/foods/records.json)에 그대로 남겼다. 건강기능식품은 공공데이터포털 15056760(`HtfsInfoService03/getHtfsList01`)으로 다시 맞댄다([`fetch_htfs.py:108`](scripts/fetch_htfs.py#L108) compare)
- 온라인몰 상품 정보: 롯데마트 제타의 맥심 T.O.P 마일드 컵 라벨 그림(2026년 8월 포장이 바뀌기 전)과 커피타운 딥브라운 모카 상품 정보(2026-12-26). T.O.P 라벨에서는 제조원 (주)서울에프엔비, 유통전문판매원 동서식품(주), 판매원 서울우유협동조합 줄을 읽었다. 커피타운에서 본 것은 "생산자 및 소재지"의 (주)서울에프엔비뿐이고, 판매원 줄은 보지 못했다. 주소는 [data/makers.json](data/makers.json)의 listing
- AI가 말한 컵커피와 단백질 음료: 답 원문을 읽고 어느 등록 제품인지 손으로 가려 [data/judged.json](data/judged.json)에 적었다(2026-12-26). 제품마다 본문의 글과 등록 뒤 번호가 있고, 등록 줄을 찾지 못한 답은 까닭을 적고 세지 않는다
- 실물 포장 7가지: 2026-12-24 마트에서 직접 촬영. 읽은 번호와 등록 기록의 대조표는 `/market/`
- 제목 글꼴: Noto Serif KR(SIL Open Font License 1.1, [static/fonts/OFL.txt](static/fonts/OFL.txt)). 제목에 쓰는 글자만 담아 사이트 안에 둔다([make_font.py](scripts/make_font.py)). 없는 글자는 기기 글꼴로 나온다. 컵, 팩, 봉지, 도장, 아이콘은 직접 그린 SVG다

## 저장·갱신·키
- 맞댄 번호와 값은 그 브라우저에만 남고(수첩은 localStorage, 뒤로 가기는 history.state) 주소의 ? 뒤에 적지 않아 서버로 가지 않습니다. 보내기로 만든 주소도 번호를 # 뒤에 둡니다. 수첩에서 전체 지우기가 됩니다.
- 한 번 연 화면은 인터넷이 끊겨도 열립니다. 2.5초 안에 답이 없으면 받아 둔 것을 먼저 보이고 그렇다고 알립니다. 연 적 없는 쪽은 10초를 기다린 뒤 "이 쪽은 받아 두지 않았습니다"라고 알립니다([sw.js](src/sw.js)).
- [deploy.yml](.github/workflows/deploy.yml)은 main에 올릴 때마다 저장소의 자료로 시험, 빌드, 검사, 배포를 합니다. 키가 필요 없습니다. 저장소 Settings → Pages의 Source를 "GitHub Actions"로 두어야 합니다.
- [weekly.yml](.github/workflows/weekly.yml)이 매주 월·화 아침 새 주와 등록 제품을 받아 다시 세고, 검사하고, 배포하도록 써 두었습니다(아직 실제로 돌린 적은 없음). 답이 줄거나 검사에 걸리면 배포하지 않습니다. 저장소의 Actions Secrets 세 가지를 씁니다.
  - `GENRANK_API_KEY`: 새 측정 주의 AI 답을 받습니다. 없으면 주간 갱신을 건너뜁니다. 실패로 끝나지 않고, 사이트는 그대로입니다.
  - `DATAGOKR_KEY`: 건강기능식품 등록 제품을 다시 받아 번호를 맞댑니다. 없으면 이 단계만 건너뛰고 저장소의 `data/htfs/`를 씁니다.
  - `FOODSAFETY_KEY`: 일반식품 번호를 식품안전나라 API로 다시 맞댑니다. 없으면 이 단계만 건너뜁니다.
- 키는 환경 변수(`GENRANK_API_KEY`, `DATAGOKR_KEY`, `FOODSAFETY_KEY`)나 `--key-file`로만 읽고([`fetch_genrank.py:24`](scripts/fetch_genrank.py#L24) KEY, [`fetch_htfs.py:32`](scripts/fetch_htfs.py#L32) read_key) 오류 글에서는 `***`로 가립니다. 방문자의 브라우저는 API를 부르지 않습니다.

## 자료에서 찾은 것 (`/found/`)
1. **컵커피.** "편의점 컵커피 중에 맛있는 거 추천해 줘" 답 66편(2026-10-25~12-20, 9주, AI 9종) 중 13편이 같은 번호로 등록된, 상표가 다른 커피를 함께 권했습니다. 스타벅스 컵커피가 든 쌍을 빼면 6편, 두 제품 모두 이 번호 한 곳에만 등록된 답은 2편입니다. 어느 등록인지 가리지 못한 9편은 세지 않았습니다.
2. **단백질 음료.** 답 65편(66편을 받았고 한 편은 빈 답) 중 24편이 같은 번호로 등록된, 상표가 다른 제품을 함께 권했습니다. 매일 셀렉스 × 남양 테이크핏 맥스가 8편, 테이크핏 맥스의 다른 번호에 함께 올라 있는 네 상표가 20편입니다(두 번호에 모두 든 답이 있어 더하면 24편을 넘습니다).
3. **코인육수.** 답 66편 중 12편이 같은 번호로 올라 있는 두 제품을 서로 다른 선택지로 권했습니다. 12편 모두, 봉지에 따라 번호가 다를 수 있는 이름이 하나는 끼어 있습니다. 만든 곳이 같다고 말한 답은 0편입니다. 콜라겐은 26편 중 5편, 선크림은 회사 이름까지만 견줘 104편 중 10편입니다.
4. **한 답 안에서 한쪽은 "성분·국산 비중·맛 균형 최고", 한쪽은 비싼 편이었습니다.** 2026-10-25 주 Microsoft Copilot의 답에서 279원으로 소개한 것과 534원으로 소개한 것이 같은 번호로 시작합니다. AI는 연두에는 중량 4g을 적고 해통령의 무게는 적지 않아, 알 크기가 다르면 값 차이도 달라집니다.
5. **생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다.** 104편 중 7편입니다. 답에 나온 낱말로 센 값입니다. 우리가 센 일곱 분야에서는 생수에서만 나왔습니다.

같은 곳에 올라 있다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다. AI가 이름을 꺼낸 횟수는 품질이나 판매 순위가 아닙니다.

## 세는 법과 한계
- 형제: 상표가 다르고 번호 앞 11자리가 같은 두 제품. 화장품은 번호가 없어 화장품제조업자 이름까지만 봅니다.
- 앞 11자리가 업소를 가리킨다는 것은 조회 결과와 실물에서 본 것입니다. 그렇게 적은 공식 문서는 찾지 못했습니다.
- 컵커피와 단백질 음료는 2026-12-20 주까지 답을 읽고 제품을 가렸습니다. 그 뒤 주는 추천 항목의 이름에 맛까지 또렷한 답만 셉니다.
- 건강기능식품은 상표가 아니라 제품으로 가립니다([htfs.py](scripts/htfs.py)). 상표만 말한 답은 형제로 세지 않습니다.
- 코인육수는 제품 이름까지 말한 답을 셉니다. 맛까지 말하지 않은 답이 많고, 같은 이름이 두 곳에 올라 있기도 해서 "내 봉지의 번호를 보라"고 적었습니다.
- 다른 글을 옮긴 자료뿐인 쌍은 숫자에 넣지 않고 "아직 확인 중"으로 따로 둡니다.

## 자료 다시 만들기와 검사
```
python scripts/fetch_genrank.py                       # GENRANK_API_KEY. 받은 원문은 data/genrank/results/ (저장소에 올리지 않음)
python scripts/fetch_htfs.py --key-file 키파일경로    # 또는 DATAGOKR_KEY. data/htfs/products.json, compare.json
python scripts/build_data.py && python scripts/build_site.py
python -m unittest discover -s tests
python scripts/check_site.py                          # 화면 글 ↔ data ↔ 따로 센 값, 인용문 ↔ 원문, 자료 옆 링크, 주별 다시 세기, 화면 모양, 금지한 말
python scripts/walkthrough.py 폴더                    # 실제 터치, 키보드, 오류 상태 (Playwright 필요)
```
만든 방법과 다시 만드는 순서, 한계는 [docs/개발.md](docs/개발.md)에 더 적었습니다. 손으로 고치는 파일은 [data/makers.json](data/makers.json)(만든 곳과 근거), [data/judged.json](data/judged.json)(AI가 말한 제품 가리기), [data/htfs/queries.json](data/htfs/queries.json)뿐입니다. [data/verified.json](data/verified.json)은 다른 방법으로 따로 센 값이고, 검사가 화면 숫자와 맞댑니다.
