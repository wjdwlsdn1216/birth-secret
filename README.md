# 출생의 비밀
**279원과 534원, 둘은 무슨 사이일까요?**

AI에게 가성비 좋은 코인육수를 물었더니 한 알 279원짜리와 534원짜리를 따로 권했습니다. 두 제품의 등록 번호를 맞대 보니 앞 11자리가 똑같았습니다. 같은 곳에 올라 있는 형제였습니다.

마트에서 양손에 비슷한 두 봉지를 들고 망설일 때 여는 휴대폰 화면입니다. 끌어 맞대면 번호가 맞물리고 '형제' 도장이 찍힙니다. 그다음 무엇을 보고 고를지까지 이어집니다.
출처: [GenRank.com](https://www.genrank.com)

배포 주소: https://wjdwlsdn1216.github.io/birth-secret/ · 저장소: https://github.com/wjdwlsdn1216/birth-secret · 시연 영상: https://youtu.be/cKjrguz9X-Y · GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작

## 찾은 것
- "가성비 좋은 코인육수 추천해 줘"에 AI는 9주 동안 한 주도 빠짐없이 번호 앞 11자리가 같은 두 제품을 서로 다른 선택지로 권했습니다. 답 66편 가운데 12편, AI 9종 가운데 4종입니다(봉지에 따라 번호가 다를 수 있는 이름 포함). 같은 곳이라고 말한 답은 0편입니다.
- 한 답은 둘을 한 알 279원 "성분·국산 비중·맛 균형 최고"와 534원 "프리미엄이지만 비싼 편"으로 소개했습니다(Microsoft Copilot, 측정 주 2026-10-25). 번호는 포장 뒷면에 적혀 있지만, AI의 답만 읽어서는 알 수 없습니다.
- 같은 곳에서 만들었다고 같은 제품은 아닙니다. 원료와 배합, 등급은 브랜드마다 다를 수 있습니다. 그래서 도장 아래에 고르는 법을 잇습니다.

## 써 보는 순서
1. 첫 화면에서 봉지를 끌거나 [뒷면 맞대기]를 누릅니다. 번호 열한 칸이 맞물리고 도장이 찍힙니다.
2. 도장 아래 할 일을 합니다: 원재료명 앞쪽 다섯 가지 견주기, 하나에 얼마인지 세기, 수첩에 적기.
3. [/check/](https://wjdwlsdn1216.github.io/birth-secret/check/)에 내가 든 두 제품의 이름이나 번호를 넣으면 형제, 사촌, 다른 곳으로 갈립니다. 번호를 찾기 전이면 제품 이름만 둘 골라도 됩니다.

## 실행 방법
```
python scripts/build_site.py      # 키 없이 저장소의 자료로 site/에 54쪽을 만든다 (Python 3.12 이상, 설치할 패키지 없음)
python scripts/serve.py           # http://127.0.0.1:8765/
```

## 쓴 GenRank API 경로 (`https://www.genrank.com/api/v2`, 받는 곳 [`fetch_genrank.py:114`](scripts/fetch_genrank.py#L114) main)
- `GET /questions/{slug}/results?week=…` → 질문 11개의 AI 답 원문 326편과 답마다 뽑힌 추천 항목(entities). 함께 권한 편수가 적힌 쌍은 이 추천 항목에서 한 답에 함께 나온 둘을 세어 찾습니다([`build_data.py:52`](scripts/build_data.py#L52) hits). 화면에 인용한 AI의 말과 값도 이 원문에서 오고, 글자 그대로 없으면 검사가 멈춥니다([`check_site.py:300`](scripts/check_site.py#L300) check_quotes).
- `GET /runs` → 측정 주 목록. 새 주가 나왔는지 봅니다.
- 등록 번호는 GenRank가 아니라 식품안전나라, 식약처 API, 실물 포장에서 왔습니다. 봉지끼리 주고받는 대사는 손으로 썼습니다.

## 자료 옆의 GenRank.com 링크
- AI가 한 말과 편수 옆: 그 답의 질문 쪽 `www.genrank.com/ko-kr/q/{slug}`. 예: "GenRank.com에서 이 질문 보기". 질문이 여럿이면 질문 글을 그대로 적습니다 ([`site_core.py:108`](scripts/site_core.py#L108) gr_q)
- 상표 이름 옆: 그 상표 쪽 `/ko-kr/e/{slug}`. 예: "GenRank.com에서 해통령 보기" ([`site_core.py:117`](scripts/site_core.py#L117) gr_entity)
- 분야와 질문 쪽: 카테고리 쪽 `/ko-kr/c/{key}`도 답니다([`site_core.py:122`](scripts/site_core.py#L122) gr_category).
- 번호를 넣은 결과와 수첩에도 같은 링크가 붙습니다([`app.js:56`](src/app.js#L56) askLink, [`app.js:64`](src/app.js#L64) brandLink). GenRank에서 온 수와 인용 809곳 가운데 하나라도 링크가 없으면 배포를 멈춥니다([`check_site.py:119`](scripts/check_site.py#L119) check_links).

## 주소 (쪽마다 HTML 파일 하나)
- 쌍 10개: https://wjdwlsdn1216.github.io/birth-secret/pair/샘표-연두-해통령/ · 분야 5개: https://wjdwlsdn1216.github.io/birth-secret/f/코인육수/
- 질문 11개: https://wjdwlsdn1216.github.io/birth-secret/q/food-condiments-transactional-seasoning-dashi/ · 만든 곳 20개: https://wjdwlsdn1216.github.io/birth-secret/family/20180596498/
- `/check/` 내 둘 맞대기, `/note/` 수첩, `/where/` 번호 위치, `/market/` 직접 찍은 7가지, `/found/` 찾은 것, `/week/` 주마다 달라진 것, `/about/` 방법과 한계. `sitemap.xml`에 53개 주소, `robots.txt`는 배포 빌드 때 만듭니다.

## 쪽마다 제목, 설명, 공유 그림 ([`site_core.py:166`](scripts/site_core.py#L166) page)
- `/`: title "출생의 비밀: AI가 따로 권한 두 제품, 뒷면 번호를 맞대 보니 형제" / description "마트에서 든 두 봉지, 뒷면 번호를 맞대면 형제인지 나옵니다. 코인육수를 추천한 AI 답 66편 가운데 12편이 번호 앞자리가 같은 두 제품을 서로 다른 선택지로 권했고, 같은 곳이라고 말한 답은 0편입니다." / og:image `/og/home.png`
- `/pair/샘표-연두-해통령/`: title "샘표 연두와 해통령, 번호 앞 11자리가 같습니다 | 출생의 비밀" / description "샘표 연두와 해통령: 번호 앞 11자리가 20180596498로 같습니다. AI가 둘을 한 답에서 함께 권한 것은 5편, 같다고 말한 답은 0편. 등록 이름과 출처, 포장마다 다를 수 있는 까닭까지." / og:image `/og/pair/샘표-연두-해통령.png`

## 안 될 때 화면에 보이는 문구
- 자료에 없는 번호: "아직 자료에 없는 번호입니다. 틀린 번호라는 뜻은 아닙니다. 두 번호를 맞대는 것은 그대로 됩니다. 한 자리만 달라도 다른 곳으로 나오니 번호를 한 번 더 봐 주세요." + [식품안전나라에서 찾기]
- 자료에 없는 상표: "‘○○’는 아직 자료에 없는 상표입니다. AI 답에 안 나왔거나, 나왔어도 만든 곳을 확인하지 못한 제품입니다. 뒷면 번호 앞 11자리를 아래 칸에 넣으면 그대로 맞댈 수 있습니다."
- 자료 요청 실패: "건강기능식품 제품 이름을 불러오지 못했습니다(응답 404). 번호 맞대기와 값 견주기는 그대로 됩니다. 제품 이름만 덜 나옵니다." + [다시 불러오기]. 괄호 안은 "응답 500", "자료가 깨져 있음", "인터넷 연결이 안 되거나 답이 늦음"으로 바뀝니다.
- 주간 갱신에서 GenRank API가 실패: 배포하지 않아 앞 주 자료가 그대로 남습니다. 최근 측정 주에서 열흘이 지나면 화면 맨 위에 "자료가 1주 전 것입니다. 새 측정을 받지 못해 … 측정 주의 자료를 그대로 보입니다. 맞대기와 수첩은 그대로 됩니다."
- 짧은 번호: "11자리가 안 됩니다. 지금 7자리입니다. 뒷면 번호를 앞에서부터 그대로 넣으세요." · 바코드: "바코드 숫자(880…)로 보입니다. …" · 번호 둘: "번호가 두 개 들어왔습니다. 소비기한 옆 글자와 같은 쪽을 골라 주세요." · g와 개수: "단위가 섞였습니다. …"
- 저장 막힘, 오프라인, 받아 둔 화면은 맨 위 띠로 알립니다. 스크립트가 꺼져도 첫 쌍의 결과가 보입니다. 문구는 첫 HTML에 있습니다([`site_pages.py:382`](scripts/site_pages.py#L382) checker). 위 상태를 모두 실제로 일으켜 보는 시험이 [walkthrough.py](scripts/walkthrough.py)에 있습니다.

## 다시 여는 때
- 첫 화면 맨 위에 "이번 주 새 소식 2026-12-20 주"처럼 이번 측정 주의 날짜가 나오고, 펴면 달라진 쌍이 나옵니다([`site_pages.py:517`](scripts/site_pages.py#L517) week_bar). [/week/](https://wjdwlsdn1216.github.io/birth-secret/week/)의 "이번 주의 형제" 한 쌍은 주마다 바뀝니다. 지난주에 건 쌍은 쉽니다([`site_pages.py:493`](scripts/site_pages.py#L493) star).
- 새 측정 주는 7일마다 나오고, 이 사이트는 월요일에 받아 이번 주의 형제, 달라진 쌍, 모든 편수를 다시 셉니다. [매주 월요일 달력에 넣기](https://wjdwlsdn1216.github.io/birth-secret/week.ics)와 [새 소식 주소](https://wjdwlsdn1216.github.io/birth-secret/feed.xml)가 있습니다([`site_feed.py:48`](scripts/site_feed.py#L48) calendar, [`site_feed.py:27`](scripts/site_feed.py#L27) feed). 지난 주들은 [/week/](https://wjdwlsdn1216.github.io/birth-secret/week/)에 있습니다.
- 수첩에 값을 적어 두면 첫 화면 맨 위에 "지난번보다 30원 내렸습니다"처럼 오르내린 만큼이 나옵니다. 담아 둔 쌍의 편수가 바뀌어도 거기서 알립니다.
- 맞댄 결과는 '형제 확인서' 그림 한 장으로 보내거나 저장합니다. 두 이름, 번호 앞 11자리, AI가 한 말, 측정 주, 출처가 들어가고 그림은 기기 안에서 그립니다([`app.js:88`](src/app.js#L88) drawPaper).

## 화면의 모양
마트 매대에서 가져왔습니다. 밝은 종이 바탕에 매대를 놓고, 그 위에 봉지와 직접 찍은 사진을 세웁니다. 메뉴는 휴대폰에서 엄지가 닿는 아래에, 900px부터는 위에 있습니다. 적은 값은 모두 [style.css](src/style.css)의 값이고, 다르면 검사가 멈춥니다([`check_site.py:172`](scripts/check_site.py#L172) check_design).
- **색:** 밝은 종이 #FBFAF6에 먹 #1F1B16. 봉지와 사진이 서는 매대만 #F1ECE0입니다. 붉은 #B8232F는 도장, 맞물린 번호, 사진 위의 테, 누를 단추, 만든 곳을 확인한 이름에만 씁니다. ([`style.css:5`](src/style.css#L5))
- **봉지:** 왼쪽은 구운 멸치의 청록 #3F5C5A, 오른쪽은 육수 봉투의 황토 #D6B27A. 끌면 뒤집혀 뒷면이 나오고, 번호 11칸이 하나씩 맞물린 뒤 도장이 8도 기울어 찍힙니다. ([`style.css:5`](src/style.css#L5), [`style.css:78`](src/style.css#L78))
- **글자:** 본문 17px, 줄 간격 1.65배. 제목은 명조로 휴대폰에서 28~34px, 넓은 화면에서 44px입니다. ([`style.css:6`](src/style.css#L6), [`style.css:10`](src/style.css#L10), [`style.css:22`](src/style.css#L22), [`style.css:228`](src/style.css#L228))
- **누르는 자리:** 단추, 메뉴, 글 속 링크까지 모두 높이 48px 이상이고 서로 겹치지 않습니다. 맞대기 단추는 60px입니다. ([`style.css:36`](src/style.css#L36), [`style.css:90`](src/style.css#L90))
- **배치:** 휴대폰은 메뉴가 엄지가 닿는 아래에 있고, 넓은 화면은 왼쪽에 봉지, 오른쪽에 글을 둡니다. 글자를 두 배로 키워도 넘치지 않습니다. ([`style.css:55`](src/style.css#L55), [`style.css:227`](src/style.css#L227))

폭마다 잰 크기와 누르는 자리 높이는 [docs/개발.md](docs/개발.md)에 있습니다.

| 맞대기 전 | 도장이 찍힌 뒤 | 직접 찍은 사진 | 번호 위치 |
|---|---|---|---|
| <img src="docs/screens/first-390.png" width="195" alt="390px 첫 화면. 두 봉지, 279원과 534원, 뒷면 맞대기 단추"> | <img src="docs/screens/met-390.png" width="195" alt="번호 11칸이 맞물리고 형제 도장이 찍힌 화면"> | <img src="docs/screens/photos-390.png" width="195" alt="마트에서 찍은 봉지들이 매대에 놓인 화면"> | <img src="docs/screens/where-390.png" width="195" alt="실물 뒷면 사진의 번호에 붉은 테를 두른 화면"> |

![1280px에서 맞댄 뒤. 왼쪽에 봉지와 번호, 오른쪽에 결과와 할 일](docs/screens/met-1280.png)

그 밖에 [360px 맞대기 전](docs/screens/first-360.png) · [360px 맞댄 뒤](docs/screens/met-360.png) · [내 둘 맞대기](docs/screens/check-390.png) · [다시 열었을 때](docs/screens/again-390.png) · [넓은 화면](docs/screens/first-1280.png) · [형제 확인서](docs/screens/paper.png)

## 무엇이 어디서 오나
| 화면에 보이는 것 | 나온 곳 | 코드 |
|---|---|---|
| 어떤 둘을 맞댈지, 함께 권한 편수, 주마다 달라진 것 | GenRank API 응답의 추천 항목(entities)에서 계산 | [`build_data.py:52`](scripts/build_data.py#L52) hits, [`build_data.py:123`](scripts/build_data.py#L123) weekly |
| 두 봉지의 소개 문장, AI 이름, 측정 주 | GenRank API 응답의 답 원문. 글자 그대로 없으면 검사가 멈춤 | [`check_site.py:300`](scripts/check_site.py#L300) check_quotes |
| 상표와 질문 목록, GenRank.com 주소 | GenRank API 응답의 이름과 slug | [`site_core.py:117`](scripts/site_core.py#L117) gr_entity |
| 건강기능식품의 번호와 업소 | 식약처 건강기능식품정보 API 응답(제품 542개). 응답에 없는 번호가 있으면 빌드가 멈춤 | [`build_data.py:161`](scripts/build_data.py#L161) health_numbers |
| 식품의 번호, 화장품제조업자 | 손으로 찾아 적음(조회 화면, 상품고시, 실물 포장). 근거 주소와 날짜도 함께 | [data/makers.json](data/makers.json) |
| AI가 말한 이름과 등록 제품 잇기, 보여 줄 문장 고르기, 봉지의 대사 | 손으로 적음 | [data/makers.json](data/makers.json) |

결과 아래 "무엇을 보고 형제라고 하나요"를 펴면 "이 쌍은 GenRank API로 받은 답 66편 가운데 5편에서 함께 나왔습니다"처럼 쌍마다 센 수가 나옵니다([`site_pages.py:198`](scripts/site_pages.py#L198) stage).

## 함께 쓴 자료
- 식품안전나라 등록 기록: 제품마다 업소, 번호, 확인한 날, 출처 주소를 [data/makers.json](data/makers.json)에 적었다. 첫 화면 쌍과 코인육수 세 상표는 조회 화면에 나온 줄을 [data/foods/records.json](data/foods/records.json)에 그대로 남겼다. 건강기능식품은 공공데이터포털 15056760(`HtfsInfoService03/getHtfsList01`)으로 다시 맞댄다([`fetch_htfs.py:108`](scripts/fetch_htfs.py#L108) compare)
- 실물 포장 7가지: 2026-12-24 마트에서 직접 촬영. 읽은 번호와 등록 기록의 대조표는 `/market/`
- 제목 글꼴: Noto Serif KR(SIL Open Font License 1.1, [static/fonts/OFL.txt](static/fonts/OFL.txt)). 제목에 쓰는 글자만 담아 사이트 안에 둔다([make_font.py](scripts/make_font.py)). 없는 글자는 기기 글꼴로 나온다. 봉지, 도장, 아이콘은 직접 그린 SVG다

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
1. **서로 다른 선택지인데 번호 앞자리가 같았습니다.** "가성비 좋은 코인육수 추천해 줘" 답 66편(2026-10-25~12-20, 9주, AI 9종) 중 12편이 같은 번호로 올라 있는 두 제품을 서로 다른 선택지로 권했습니다(봉지에 따라 번호가 다를 수 있는 이름 포함). 12편 모두, 봉지에 따라 번호가 다를 수 있는 이름이 하나는 끼어 있습니다. 그래서 내 봉지의 번호를 보라고 적었습니다. 만든 곳이 같다고 말한 답은 0편입니다. 콜라겐은 26편 중 5편, 선크림은 회사 이름까지만 견줘 104편 중 10편입니다.
2. **한 답 안에서 한쪽은 "성분·국산 비중·맛 균형 최고", 한쪽은 비싼 편이었습니다.** 2026-10-25 주 Microsoft Copilot의 답에서 279원으로 소개한 것과 534원으로 소개한 것이 같은 번호로 시작합니다. AI는 연두에는 중량 4g을 적고 해통령의 무게는 적지 않아, 알 크기가 다르면 값 차이도 달라집니다.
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
python scripts/check_site.py                          # 화면 글 ↔ data ↔ 따로 센 값, 인용문 ↔ 원문, 자료 옆 링크, 주별 다시 세기, 화면 모양, 금지한 말
python scripts/walkthrough.py 폴더                    # 실제 터치, 키보드, 오류 상태 (Playwright 필요)
```
만든 방법과 다시 만드는 순서, 한계는 [docs/개발.md](docs/개발.md)에 더 적었습니다. 손으로 고치는 파일은 [data/makers.json](data/makers.json)(만든 곳과 근거)과 [data/htfs/queries.json](data/htfs/queries.json)뿐입니다. [data/verified.json](data/verified.json)은 다른 방법으로 따로 센 값이고, 검사가 화면 숫자와 맞댑니다.
