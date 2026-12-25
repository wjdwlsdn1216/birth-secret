# 출생의 비밀
두 봉지를 끌어 맞대면 '형제' 도장이 찍히고, 봉지끼리 "…형?" 하고 묻습니다. 양손에 두 제품을 들고 하나를 고르기 직전에 여는 휴대폰 화면입니다. 출처: [GenRank.com](https://www.genrank.com)

2026-10-25 주에 Microsoft Copilot은 한 답에서 두 코인육수를 "성분·국산 비중·맛 균형 최고" 279원, "프리미엄이지만 비싼 편" 534원으로 소개했습니다. 식품안전나라에서 찾아보니 두 제품의 등록 번호 앞 11자리가 같았습니다. 숨긴 것이 아니라 포장 뒷면에 적히는 번호입니다. 다만 AI의 답만 읽어서는 알 수 없습니다. 어떤 둘을 맞댈지, AI가 어떻게 소개했는지는 GenRank의 AI 답에서 가져옵니다.

코인육수를 추천한 AI 답 66편 가운데 12편은 같은 번호로 올라 있는 두 제품을 나란히 권했습니다. 같은 곳이라고 말한 답은 0편입니다. 생수에서는 104편 가운데 7편이 같은 수원지나 공장 이야기를 꺼냈습니다. 코인육수는 같은 이름도 봉지에 따라 번호가 다를 수 있습니다. 같은 곳에서 만들었다고 같은 제품은 아닙니다. 그래서 도장에서 끝내지 않고 고르는 법을 잇습니다.

1. 원재료명 앞쪽 다섯 가지를 견줍니다. 2. 하나에 얼마인지 셉니다. 3. 수첩에 적어 둡니다.

마트에서 봉지 일곱 개를 뒤집어 보다가, 한 봉지에 번호가 둘(F1, F2) 찍힌 것을 알았습니다. 같은 회사의 두 업소 번호입니다. 첫 쌍의 연두도 같은 맛이 F1에는 '비법육수링', F2에는 '연두링'으로 올라 있습니다. 그래서 도장 아래에서 소비기한 옆 글자를 골라 내 봉지를 다시 판정합니다. 첫 쌍의 두 봉지는 실물을 보지 못해 등록 기록으로 견줬습니다.

내 손에 든 둘은 `/check/`에 번호를 넣습니다. 결과는 형제, 사촌(회사만 같음), 다른 곳으로 갈리고 저마다 할 일이 나옵니다. 두 번호가 똑같으면 같은 제품이라고 알려 줍니다.

다시 여는 때는 셋입니다.
- 장 볼 때: 같은 둘을 맞대고 새 값을 넣으면 지난번 값과 오르내린 만큼이 보입니다.
- 새 측정 주가 나왔을 때: AI가 그 주에 함께 권한 형제가 첫 화면에 새로 나옵니다.
- 담아 둔 쌍이 달라졌을 때: 첫 화면 맨 위에 "달라진 것"이 뜨고, 누르면 몇 편에서 몇 편이 됐는지 나옵니다.

[맞대기 전](docs/screens/first-360.png) · [도장이 찍힌 뒤](docs/screens/met-360.png) · [내 둘 맞대기](docs/screens/check-390.png) · [다시 열었을 때](docs/screens/again-390.png)

GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작 · 배포 주소: https://wjdwlsdn1216.github.io/birth-secret/ · 저장소: https://github.com/wjdwlsdn1216/birth-secret · 시연 영상: https://youtu.be/cKjrguz9X-Y
## 실행 방법
```
python scripts/build_site.py      # 키 없이 저장소의 자료로 site/에 53쪽을 만든다(없는 주소와 오프라인 안내 2쪽은 따로)(Python 3.12 이상, 설치할 패키지 없음)
python scripts/serve.py           # http://127.0.0.1:8765/
```
## 쓴 GenRank API 경로 (`https://www.genrank.com/api/v2`, 받는 곳 [`fetch_genrank.py:114`](scripts/fetch_genrank.py#L114) main)
- `GET /runs` → 측정 주 목록. 새 주가 나왔는지 보고, 화면 아래의 "최근 측정 주"가 된다
- `GET /questions/{slug}/results?week=…` → 질문 11개의 AI 답 원문 326편과 답마다 뽑힌 추천 항목(entities). 첫 화면의 말풍선, 번호를 넣으면 나오는 AI의 소개 문장([`app.js:201`](src/app.js#L201) saysFor. 뒤 번호까지 맞는 제품의 문장만 붙인다), 두 제품이 한 답에 함께 나왔는지([`build_data.py:50`](scripts/build_data.py#L50) hits), 만든 곳이 같다는 말을 했는지([`build_data.py:24`](scripts/build_data.py#L24) SAID)가 여기서 나온다. 인용문은 원문에 글자 그대로 있어야 빌드가 된다
- 원문 보기는 `www.genrank.com/ko-kr/q/{slug}`와 이름별 쪽 `www.genrank.com/ko-kr/e/{slug}`로 이어진다. slug는 API 답에 온 값 그대로 쓴다([`site_core.py:88`](scripts/site_core.py#L88) gr_q_url, [`site_core.py:97`](scripts/site_core.py#L97) gr_entity)
## 함께 쓴 자료
- 식품안전나라 등록 기록: 제품마다 업소, 번호, 확인한 날, 출처 주소를 [data/makers.json](data/makers.json)에 적었다. 첫 화면 쌍과 코인육수 세 상표는 조회 화면에 나온 줄을 [data/foods/records.json](data/foods/records.json)에 그대로 남겼다. 건강기능식품은 공공데이터포털 15056760(`HtfsInfoService03/getHtfsList01`)으로 다시 맞댄다([`fetch_htfs.py:108`](scripts/fetch_htfs.py#L108) compare)
- 실물 포장 7가지: 2026-12-24 마트에서 직접 촬영. 읽은 번호와 등록 기록의 대조표는 `/market/`
## 주소 (쪽마다 HTML 파일 하나, 만드는 곳 [`build_site.py:24`](scripts/build_site.py#L24) main)
- 쌍 10개 `/pair/{두 제품}/`: https://wjdwlsdn1216.github.io/birth-secret/pair/샘표-연두-해통령/ · `/pair/해통령-시크릿코인/` · `/pair/농심-라이필-더마콜라겐-뉴트리-에버콜라겐/` ([`site_pages.py:545`](scripts/site_pages.py#L545) build_pair)
- 분야 5개 `/f/{분야}/`: https://wjdwlsdn1216.github.io/birth-secret/f/코인육수/ · `/f/콜라겐/` · `/f/선크림/` ([`site_pages.py:513`](scripts/site_pages.py#L513) build_field)
- 질문 11개 `/q/{slug}/`: https://wjdwlsdn1216.github.io/birth-secret/q/food-condiments-transactional-seasoning-dashi/ · `/q/beauty-inner-best-general/` ([`site_pages.py:590`](scripts/site_pages.py#L590) build_question)
- 만든 곳 20개 `/family/{번호}/`: https://wjdwlsdn1216.github.io/birth-secret/family/20180596498/ · `/family/한국콜마/` ([`site_pages.py:610`](scripts/site_pages.py#L610) build_family)
- 그 밖에 https://wjdwlsdn1216.github.io/birth-secret/check/ 내 손에 든 둘 맞대기, `/note/` 수첩, `/where/` 번호 위치, `/market/` 직접 찍은 7가지, `/found/` 찾은 것, `/about/` 방법과 한계. `sitemap.xml`에 52개 주소, `robots.txt`(배포 빌드 때 `SITE_URL`로 만든다)
## 제목과 설명, 공유 그림
쪽마다 [`site_core.py:124`](scripts/site_core.py#L124) page이 title, description, canonical, og:*를 쓰고, 그림은 [site_og.py](scripts/site_og.py)가 그린다.
- `/`: title "출생의 비밀: AI가 따로 권한 두 제품, 뒷면 번호를 맞대 보니 형제" / description "양손에 든 두 봉지, 고르기 직전에 뒷면 번호를 맞대 봅니다. 코인육수를 추천한 AI 답 66편 중 12편이 같은 번호로 올라 있는 두 제품을 서로 다른 선택지로 권했고, 같다고 말한 답은 0편입니다."
- `/pair/샘표-연두-해통령/`: title "샘표 연두와 해통령, 번호 앞 11자리가 같습니다 | 출생의 비밀" / description "샘표 연두와 해통령: 번호 앞 11자리가 20180596498로 같습니다. AI가 둘을 한 답에서 함께 권한 것은 5편, 같다고 말한 답은 0편. 등록 이름과 출처, 포장마다 다를 수 있는 까닭까지."
## 휴대폰 화면 (한 줄 바탕, 640px에서 나눔. 색과 글자 크기는 [style.css](src/style.css) 맨 위 한곳)
민원 서류 모양입니다. 바닥 `#d9e5dc`, 종이 `#ffffff`, 글자 `#17211d`, 왼쪽 제품 `#1d3f72`, 오른쪽 제품 `#f0b51e`, 도장 `#c3142d`(맞물렸을 때와 큰 단추). 글자는 첫 제목 26~40px, 제목 21~25px, 본문 17px, 보조 14px, 주별 막대의 날짜만 13px. 글자를 200%로 키워도 옆으로 넘치지 않습니다. 단추와 입력 칸 48px 이상. 두 포장을 손가락으로 끌면 뒤집히며 번호가 드러나고, 두 줄이 맞물리면 도장이 찍힙니다. 단추와 키보드로도 되고, 움직임 줄이기 설정이면 움직이지 않습니다.
```css
.js .pack.a .turn { transform: translateX(calc(var(--p) * 7px)) rotateY(calc(var(--p) * 180deg)); }
.js .digits .rb { transform: translateY(calc((1 - var(--p)) * 9px)); }
.met .digits ol, html:not(.js) .digits ol { border-color: var(--seal); background: #fff1f0; }
```
| 폭(px), `python scripts/capture.py`로 55쪽씩 잼 | 320 | 360 | 375 | 390 | 412 | 768 | 1280 |
|---|--:|--:|--:|--:|--:|--:|--:|
| 옆으로 넘친 길이 | 0px | 0px | 0px | 0px | 0px | 0px | 0px |
| 가장 낮은 단추 | 48px | 48px | 48px | 48px | 48px | 48px | 48px |
| 가장 작은 글자 | 13px | 13px | 13px | 13px | 13px | 13px | 13px |
| 겹침·잘림·오류가 있는 쪽 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
## 안 될 때 화면에 보이는 문구 (문구는 첫 HTML에 있음, [`site_pages.py:248`](scripts/site_pages.py#L248) checker. 번호 읽기 [`app.js:174`](src/app.js#L174) parse)
- 짧음 "11자리가 안 됩니다. 지금 7자리입니다. 뒷면 번호를 앞에서부터 그대로 넣으세요." · 바코드 "바코드 숫자(880…)로 보입니다. …" · 번호 둘 "번호가 두 개 들어왔습니다. 소비기한 옆 글자와 같은 쪽을 골라 주세요."(두 번호가 단추로 나옴) · 한쪽은 g, 한쪽은 개수 "단위가 섞였습니다. …"(계산하지 않음)
- 앞 11자리만 넣고 수첩에 적으면 "이 칸에 이름을 넣어 주세요. 앞 11자리만으로는 어느 제품인지 가릴 수 없습니다." · 적어 둔 쌍이면 적기 전에 "수첩에 있는 쌍입니다. 새 값을 적으면 …에 적은 값은 지난번 값으로 남습니다." · 값만 넣고 개수를 비우면 "아직 적지 않았습니다. 왼손 개수가 비어 있습니다. …"
- 자료에 없는 번호 "아직 자료에 없는 번호입니다. 틀린 번호라는 뜻은 아닙니다." + [식품안전나라에서 찾기] · 저장 막힘과 오프라인은 화면 위 띠 · 스크립트 꺼짐 "눈으로 보셔도 됩니다. 앞 11자리가 모두 같으면 같은 곳에 올라 있는 제품입니다."
```js
if (/^88\d{11}$/.test(d)) return { err: "barcode", d };
if (d.length < 11) return { err: "short", n: d.length, d };
catch { const w = $("#store-warning"); w.textContent = w.dataset.fail; w.hidden = false; w.scrollIntoView({ block: "nearest" }); return false; }
```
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
1. **서로 다른 선택지인데 번호 앞자리가 같았습니다.** "가성비 좋은 코인육수 추천해 줘" 답 66편(2026-10-25~12-20, 9주, AI 9종) 중 12편이 같은 번호로 올라 있는 두 제품을 서로 다른 선택지로 권했습니다(봉지에 따라 번호가 다를 수 있는 이름 포함). 줄 이름만 다르고 맛 이름이 같은 등록까지 보면, 두 제품 모두 번호가 하나뿐인 답은 0편입니다. 만든 곳이 같다고 말한 답은 0편입니다. 콜라겐은 26편 중 5편, 선크림은 회사 이름까지만 견줘 104편 중 10편입니다.
2. **한 답 안에서 한쪽은 균형 최고, 한쪽은 비싼 편이었습니다.** 2026-10-25 주 Microsoft Copilot의 답에서 279원 "성분·국산 비중·맛 균형 최고"와 534원 "프리미엄이지만 비싼 편"이 같은 번호로 시작합니다. AI는 연두에는 중량 4g을 적고 해통령의 무게는 적지 않아, 알 크기가 다르면 값 차이도 달라집니다.
3. **생수에서는 AI가 같은 수원지 이야기를 꺼냈습니다.** 104편 중 7편입니다. 답에 나온 낱말로 센 값입니다. 우리가 센 다섯 분야에서는 생수에서만 나왔습니다.

같은 곳에서 만들었다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다. AI가 이름을 꺼낸 횟수는 품질이나 판매 순위가 아닙니다.

## 세는 법과 한계
- 형제: 상표가 다르고 번호 앞 11자리가 같은 두 제품. 화장품은 번호가 없어 화장품제조업자 이름까지만 봅니다.
- 앞 11자리가 업소를 가리킨다는 것은 조회 결과와 실물에서 본 것입니다. 그렇게 적은 공식 문서는 찾지 못했습니다.
- 건강기능식품은 상표가 아니라 제품으로 가립니다([htfs.py](scripts/htfs.py)). 상표만 말한 답은 형제로 세지 않습니다.
- 코인육수는 제품 이름까지 말한 답을 셉니다. 맛까지 말하지 않은 답이 많고, 같은 이름이 두 곳에 올라 있기도 해서 "내 봉지의 번호를 보라"고 적었습니다.
- 다른 글을 옮긴 자료뿐인 쌍은 숫자에 넣지 않고 "아직 확인 중"으로 따로 둡니다.

## 자료 다시 만들기와 검사
```
python scripts/fetch_genrank.py                       # GENRANK_API_KEY. 받은 원문은 data/genrank/results/ (저장소에 올리지 않음)
python scripts/fetch_htfs.py --key-file 키파일경로    # 또는 DATAGOKR_KEY. data/htfs/products.json, compare.json
python scripts/build_data.py && python scripts/build_site.py
python -m unittest discover -s tests
python scripts/check_site.py                          # 화면 글 ↔ data ↔ 따로 센 값, 인용문 ↔ 원문, 링크, 금지한 말
python scripts/walkthrough.py 폴더                    # 실제 터치, 키보드, 오류 상태 (Playwright 필요)
```
만든 방법과 다시 만드는 순서, 한계는 [docs/개발.md](docs/개발.md)에 더 적었습니다. 손으로 고치는 파일은 [data/makers.json](data/makers.json)(만든 곳과 근거)과 [data/htfs/queries.json](data/htfs/queries.json)뿐입니다. [data/verified.json](data/verified.json)은 다른 방법으로 따로 센 값이고, 검사가 화면 숫자와 맞댑니다.
