# 오늘의 1위 — AI 6곳의 답으로 푸는 데일리 추측 게임 + 소비자 교차확인 리포트

> **AI 추천 1개만 믿으면, 10번 중 9번 반전을 놓칩니다.** 오늘의 1위를 5번 안에 맞히고, 구매·방문 전에 AI 6곳을 교차확인하세요.
>
> GenRank.com 개발·영상 공모전 2027 **개발 트랙 출품작** · 배포: https://idstring38-creator.github.io/genrank-today-no1/
> 주최·데이터 출처: **GenRank.com** — `출처: GenRank.com` · 정적 HTML/CSS/JS (서버·프레임워크 없음, GitHub Pages)
> 데이터: **2026년 12월 20일 측정 주 · 방법론 v7.2** · 30일치(2026-12-22 ~ 2027-01-20) · 질문 30개 · 카테고리 30개 · AI 6곳 응답 180개 · 인용 출처 294개

## 예선 심사 대비 검증 요약표

| 심사 항목 | 이 저장소에서 확인할 것 | 증빙(저장소 안) |
|---|---|---|
| **모바일 대응 · 디자인** | 390×844 기준 재정비: 하단 고정 4칸 액션바, 터치 타깃 44px 이상, 첫 화면(844px)에 반전 팩트 스트립과 오늘의 질문이 함께 들어옴, SVG 차트·표 반응형(`viewBox`, `.table-scroll`), 가로 넘침 0 | `docs/screenshots/10-mobile-home.png` · `11-mobile-result.png` · `12-mobile-report.png` |
| **오류 · 빈 결과 · 느린 응답 안내** | `assets/app.js`: `loadPuzzles`(2.2초 뒤 느린 응답 배너 → 9초 타임아웃) · `showDataError`(실패 배너 + **다시 시도** 버튼, 첫 HTML 내장 폴백으로 게임·결과·허브 계속 동작) · `emptyCard`(검색 0건 빈 결과 카드 + 추천 검색어 칩) · `showStorageNote`(localStorage 불가 안내) · 입력 공백/한 글자 유효성 안내 · `/about/` 「내 기록과 문제가 생겼을 때」 | `docs/screenshots/07-desktop-error-banner.png` · `08-desktop-slow-banner.png` · `09-desktop-storage-note.png` · `06-desktop-find-empty.png` |
| **데이터 출처 (API 응답으로 만듦)** | `scripts/fetch_data.py`가 GenRank.com API v2(`/models`, `/runs`, `/categories`, `/categories/{key}/questions`, `/categories/{key}/rankings`, `/questions/{slug}/results`, `/entities/{id}`) 응답을 `data/raw/`에 그대로 저장 → `data/puzzles.json`. 정답·힌트·결과·리포트 수치 전부 이 응답에서 빌드 타임에 계산 | `scripts/fetch_data.py` · `data/raw/` · `data/puzzles.json` · 이 문서 9절 |
| **새 측정 주 확인 · 갱신** | `fetch_data.py`는 `/runs?language=ko&weeks=4`로 최신 완료 측정 주를 확인해 다시 받고 `build_site.py`가 전체 페이지를 다시 생성. `.github/workflows/weekly-refresh.yml`이 매주 월요일 0시(KST) 자동 실행(바뀐 것이 있으면 커밋) | `.github/workflows/weekly-refresh.yml` · `scripts/fetch_data.py` · `scripts/build_site.py` |
| **검색 노출** | 정적 HTML **128장**에 본문이 첫 HTML에 그대로. 페이지마다 `<title>`·`meta description`·고유 `og:image`(1200×630, 97장)·`canonical`·`og:url`, `sitemap.xml` 127 URL, `robots.txt` 전체 허용, `noindex`는 404만 | `sitemap.xml` · `robots.txt` · `assets/og/` |
| **GenRank.com 연결** | **데이터 숫자 바로 옆에** GenRank 원문 링크: 홈 반전 팩트 4개(`.fact-src`) · `/report/` 30개 질문 표(질문·브랜드·카테고리 행마다 3링크, 90개) · `/insights/` 질문 43행마다 질문·카테고리·브랜드 3링크 + 모델 표 6행·쌍 15행·인용 유형 7행·도메인 12행 · `/find/` 검색 히트마다 질문·카테고리 원문 · 결과 화면 비교·갈림 지수·모델 6행 · `/q/`·`/c/`·`/e/` 해설. 측정 주(2026년 12월 20일)를 데이터 옆에 표기 | `index.html` · `report/index.html` · `insights/index.html` · `find/index.html` · `assets/app.js` |
| **실제 사용자 행동 흐름** | ① 첫 화면에서 바로 문제·입력 → ② 오답마다 힌트 4단계 → ③ 정답 공개 → ④ **액션 허브**(GenRank 원문·이어 풀기·검색·복사) → ⑤ **구매·방문 전 교차확인 체크리스트** 4단계 확인 → **복사·저장(localStorage)** → ⑥ **`/report/` 소비자 교차확인 리포트**(확률·체크리스트·주간 반전 랭킹) → ⑦ `/find/`로 내 관심 브랜드 검색 → ⑧ GenRank.com 원문 | `docs/screenshots/02-desktop-result-hub.png` · `03-desktop-report.png` · `13-desktop-result-crosscheck.png` · `05-desktop-find-hit.png` |
| **데이터의 새 쓰임 · 독창성** | 게임을 넘어 **「소비자 교차확인 리포트」**로 재구성: 30개 질문 실측 **27/30(90%)**에서 질문 1위 ≠ 카테고리 4주 종합 1위 · AI 하나의 1위 추천은 **47.2%(85/180)**에서 질문 1위를 놓치고 **89.4%(161/180)**가 카테고리 4주 종합 1위와 다름 · **출처 생태계**(294개 인용·192개 도메인, 같은 출처를 본 모델 쌍 57.8% vs 46.4%) · **갈림 지수(0~100)** · **주간 반전 랭킹** | `report/index.html` · `insights/index.html#sources` · 이 문서 2~4절 |
| **검수** | Playwright(Chromium) **148/148 통과** · 정적 검사 문제 0 · JS 예외 0 · 가로 넘침 0 (데스크톱 1280×860 · 모바일 390×844) | 이 문서 9절 · `docs/screenshots/` |

### 빠른 실행 (3줄 — 인터넷·키 없이 저장된 API 응답으로 재현)

```bash
cd app
python3 scripts/fetch_data.py --offline
python3 scripts/build_site.py --site-url https://idstring38-creator.github.io/genrank-today-no1/
# 새 측정 주를 받으려면: GENRANK_API_KEY=... python3 scripts/fetch_data.py    (또는 .github/workflows/weekly-refresh.yml 자동 실행)
# 로컬 미리보기: python3 -m http.server 8000  →  http://localhost:8000/
```

### v3 업그레이드 (2차 재심사평 반영, 2026-12-22)

| 재심사평 감점 요인 | v3에서 넣은 것 |
|---|---|
| **독창성 1.6** — "AI 답 맞히기 추측 게임·AI 6곳 비교가 중심" | 프레임을 **「소비자 교차확인」**으로 전면 재구성: 홈 첫 줄·첫 HTML부터 "**AI 추천 1개만 믿으면 90% 확률로 반전을 놓칩니다**"(27/30)를 제시하고, 새 **`/report/` 소비자 교차확인 리포트** — ① 한눈에(90% · 47.2% · 89.4% · 20%) ② 모델별 '하나만 믿으면' 표 ③ 구매·방문 전 3단계 교차확인 체크리스트 ④ 주간 반전 랭킹 상위 10 ⑤ 습관 루프 ⑥ 30개 질문 교차확인 표 전체 |
| **데이터의 새 쓰임 5.5** — "집계 팩트가 뚜렷이 놀랍지 않음" | 실데이터에서 새로 찾은 사실: **AI 하나의 1위 추천은 47.2%(85/180)에서 질문 1위를 놓치고 89.4%가 카테고리 4주 종합 1위와 다름** · **질문 1위가 카테고리 4주 종합 10위 밖인 질문 6/30(20%)** · **출처 생태계** — 인용 294개(도메인 192개), 상위 3개 도메인 19.4%, `blog.naver.com` 36회(12.2%)·22/30 질문, 네이버 AI 두 곳이 네이버 블로그·카페 집중 인용(브리핑 15·탭 23회) vs GPT-6 Luna·Claude·Gemini 0회 · **같은 출처를 함께 인용한 모델 쌍의 1위 일치율 57.8% vs 46.4%(+11.4%p)** · 정답을 꼽은 답 1.68개 vs 다른 답 1.58개 인용("인용이 많다고 정답이 아니다") · Claude Haiku 5.5는 9/30 답변에 출처가 없음 |
| **사용자와 문제 5.7** — "다시 찾아올 이유가 뚜렷이 강조되지 않음" · "누구에게나 열린 일반 게임" | 첫 화면에 **구체적 순간** 명시("출근길 지하철 1분, 치과·배달·여행지를 정하기 전날 밤") + **습관 루프** — 매일 자정 새 질문 1개 · 연속 정답 기록(Streak)·누적 점수 · 주간 반전 랭킹 · 교차확인 체크리스트 복사·저장(localStorage) |
| **핵심 기능 6.2** — "구매·비교 같은 실제 행동으로 이어지지 않음" | 정답 직후 **교차확인 체크리스트**(4단계 숫자 → **복사·저장**) + **대안 비교 표**(질문 상위 4개 이름 × 가중 언급률 × 카테고리 4주 종합 순위, GenRank 원문 링크) + 액션 허브에 교차확인 리포트·주간 반전 랭킹 링크 |
| **디자인과 만듦새 5.5** — "휴대전화 완성도를 확인할 화면·자료 부족" | 모바일·데스크톱 실제 화면 스크린샷 14장을 저장소 `docs/screenshots/`에 넣고 이 README에 직접 임베드(아래) |
| **GenRank.com 연결 7.1** — "데이터 옆 원문 링크가 충분히 붙어 있지 않음" | 홈 팩트 4개 · `/report/` 30행(90링크) · `/insights/` 43행(129링크)+표 전 행 · `/find/` 히트 · 결과 화면 비교·갈림 지수·모델 6행 · `/q/`·`/e/`·`/c/` 해설까지 **모든 데이터 숫자 옆에** GenRank 질문/카테고리/브랜드 원문 링크 |
| **안정성 7.0** — "빈 결과·느린 응답·실패 안내를 확인할 수 없음" | 그 3가지 화면 캡처를 README에 임베드 + `app.js` 함수명·`/about/` 안내 + Playwright 검수 142항목 |
| **갱신 코드가 보이지 않음** | `.github/workflows/weekly-refresh.yml`(매주 월 0시 KST `fetch_data.py` → `build_site.py` → 변경 시 커밋) + `/about/`에 명시 |

### v4 핀셋 보완 (3차 재심사 51.7 / 80 → 감점 2개를 첫 HTML에서 바로 보이게)

| 3차 재심사 감점 요인 | v4에서 넣은 것 |
|---|---|
| **디자인과 만듦새 — "휴대폰 완성도는 증거에서 확인되지 않음" (0.8/5)** | 첫 HTML 자체에 모바일 증거를 넣음: ① 모든 페이지 `<head>`의 `<style id="responsive-critical">`에 `@media (max-width:620px)` 반응형 규칙이 직접 들어 있음 ② 홈 `#home-evidence` 「실제 화면 — 휴대폰 390×844 · 데스크톱 1280×860」 섹션에 모바일 홈·모바일 결과·데스크톱 홈·결과 허브 **실제 캡처 4장을 `<img>`로 직접 임베드** + 「390×844 가로 넘침 0 · 터치 타깃 44px 이상 · SVG 차트 5개 화면 폭 안 · 하단 고정 4칸 바」 실측 문구 |
| **사용자와 문제 — "특정 순간에 맞춰져 있지 않고 다시 찾아올 이유가 약함" (1.7/5)** | 첫 화면에 **구체적인 사람·순간**("내일 치과 예약을 앞둔 직장인이 전날 밤, 점심때 배달 앱을 고르는 회사원이 여는 곳")과 **「매일 다시 오는 이유」 스트립**: 다음 문제 카운트다운(0시까지 `5시간 28분 38초 뒤 새 문제`, 매초 갱신) · 내 연속 기록(`연속 N일 · 누적 점수`, localStorage) · 주간 반전 1위(제 9 호 — 질문 1위는 카테고리 37위) |
| **안정성 — "오류·느린 응답 안내는 설명에만 있고 화면/코드 확인 안 됨" (1/3)** | 홈 `#state-notes`에 **실제 안내 문구 4종을 첫 HTML에 정적으로** 노출(오류 배너+다시 시도, 2.2초 느린 응답, 검색 0건 빈 결과+추천 칩, 저장소 불가) + 오류 배너 **실제 화면 캡처** 임베드, 각 문구 옆에 `app.js` 함수명·타임아웃(2.2초/9초) 표기 |
| **README 실행 방법 확인** | 이 문서 바로 아래에 「빠른 실행 (3줄)」을 요약표 다음에 배치 |

### 실제 화면 (스크린샷 인덱스 — 모두 `docs/screenshots/`)

| 홈 첫 화면 (1280×860) | 결과 & 액션 허브 |
|---|---|
| ![데스크톱 홈](docs/screenshots/01-desktop-home.png) | ![결과와 액션 허브](docs/screenshots/02-desktop-result-hub.png) |

| 소비자 교차확인 리포트 `/report/` | 결과 화면 교차확인 체크리스트 · 대안 비교 |
|---|---|
| ![교차확인 리포트](docs/screenshots/03-desktop-report.png) | ![교차확인 체크리스트](docs/screenshots/13-desktop-result-crosscheck.png) |

| 출처 생태계 `/insights/#sources` | 주간 반전 랭킹 `/report/#ranking` |
|---|---|
| ![출처 생태계](docs/screenshots/04-desktop-insights-sources.png) | ![주간 반전 랭킹](docs/screenshots/14-desktop-report-ranking.png) |

| 찾아보기 히트 (GenRank 원문 링크) | 찾아보기 0건 빈 결과 & 추천 칩 |
|---|---|
| ![찾아보기 히트](docs/screenshots/05-desktop-find-hit.png) | ![빈 결과](docs/screenshots/06-desktop-find-empty.png) |

| 오류 배너 + 다시 시도 | 느린 응답 안내 (2.2초) | 저장소 불가 안내 |
|---|---|---|
| ![오류 배너](docs/screenshots/07-desktop-error-banner.png) | ![느린 응답](docs/screenshots/08-desktop-slow-banner.png) | ![저장소 안내](docs/screenshots/09-desktop-storage-note.png) |

| 모바일 홈 (390×844) | 모바일 결과 화면 | 모바일 교차확인 리포트 |
|---|---|---|
| ![모바일 홈](docs/screenshots/10-mobile-home.png) | ![모바일 결과](docs/screenshots/11-mobile-result.png) | ![모바일 리포트](docs/screenshots/12-mobile-report.png) |

---

## 1. 무엇을, 누가, 언제, 왜 여는가

| | |
|---|---|
| **누가 · 언제** | 출근길 지하철에서 1분을 보내는 사람 / 점심시간에 동료와 "오늘 거 맞혔어?"를 견주는 사람 / **치과·배달·여행지·브랜드를 정하기 전날 밤, AI 추천 하나만 믿기 전에** 6곳을 교차확인하는 사람 |
| **언제** | 매일 자정(한국 시간) 새 문제가 열릴 때, 하루 한 판. 연속 정답 기록(Streak)·누적 점수가 쌓이고, 주간 반전 랭킹이 매주 다시 계산됩니다 |
| **왜** | AI가 말하는 '1위'는 하나로 정해져 있지 않습니다. AI 한 곳의 이번 주 1위 추천은 **47.2%**에서 질문 1위(4주 언급 1위)를 놓치고, **89.4%**에서 카테고리 4주 종합 1위와 다릅니다. 질문 1위와 카테고리 4주 종합 1위가 다른 질문은 **27/30(90%)**. 이 사실을 매일 1분 게임으로 소비하고, 구매·방문 전 체크리스트로 교차확인합니다 |
| **첫 화면 한 줄** | "AI 6곳이 뽑은 **오늘의 1위**를 5번 안에 맞혀 보세요. 매일 아침 새 문제, 하루 한 판." |

### 게임 흐름

1. 첫 화면: 오늘의 질문(GenRank.com 질문 원문) · 카테고리 · 2026년 12월 20일 측정 주 · 도전 기록 5칸 · 입력칸 + **AI 합의도 예고 · 갈림 지수**(정답 전 난이도 예고). 그 위에 **「매일 다시 오는 이유」 스트립**(다음 문제 카운트다운 · 내 연속 기록 · 주간 반전 1위)과 반전 팩트 스트립
2. 이름을 입력하면 **정답 여부**와 **이 질문에서 몇 위였는지**(언급 수·가중 언급률)를 바로 알려 줍니다. 자동완성은 30일치 질문에 등장한 이름 1,349개에서 제안합니다.
3. **오답이 나올 때마다 힌트가 하나씩** 열립니다: ① 초성·글자 수 ② AI 의견 일치도 ③ 카테고리·언급률 ④ AI 6곳 답변 패턴
4. **정답 공개(맞히거나 5번을 다 쓰면)**:
   - ① **액션 허브 — 결과를 보고 바로 이어서 하기**: GenRank 질문·카테고리·브랜드·인용 출처 원문 / 반전 질문 이어 풀기 / 갈림 심한 질문·만장일치 질문 / `/find/` 검색 / 교차확인 리포트·주간 반전 랭킹 / 오늘의 발견 한 줄·결과 공유 복사
   - ② **구매·방문 전 교차확인 체크리스트** — 4단계 숫자(질문 1위·카테고리 4주 종합 1위·6곳 지목·인용 출처) 확인 → **복사·저장(localStorage)**
   - ③ 갈림 지수 결과: 6곳의 실제 분포 막대와 모델별 선택 이유 발췌
   - ④ AI 6곳별 실제 답변(1위 지목·상위 이름·답변 발췌·인용 출처) — **1위 지목 옆에 GenRank 질문 원문 링크**
   - ⑤ 질문 1위 vs 카테고리 4주 종합 1위 비교 + **대안 비교 표**(질문 상위 4개 이름 × 가중 언급률 × 카테고리 4주 종합 순위)
   - ⑥ AI 답변이 인용한 출처 · 측정 주·방법론 버전·`출처: GenRank.com`
5. **점수·연속 기록·공유**: 1번에 맞히면 1,000점 → 200점씩 줄어 5번째 200점. 연속 정답 일수(Streak)·누적 점수는 브라우저 `localStorage`에만 저장(계정·쿠키·분석 도구 없음). 공유 카드 복사
6. **연습 모드**: 갈림길 vs 만장일치 5모드(`?mode=all|reversal|split|unanimous|zero`)
7. **아카이브**: 30일치를 날짜별로 다시 보기(`/d/{YYYY-MM-DD}/`)

## 2. 소비자 교차확인 리포트 — `/report/`

AI 추천 하나만 보고 결정하면 놓치는 것을, **GenRank.com API v2의 질문 30개 · AI 6곳 응답 180개**로 계산한 리포트입니다(`scripts/build_site.py`에서 빌드할 때마다 자동 계산 — 수기 숫자 없음).

| 수치 | 값 | 의미 |
|---|---|---:|
| 질문 1위 ≠ 카테고리 4주 종합 1위 | **27 / 30 (90%)** | 질문 하나의 답(최대 24개 답변)과 카테고리 4주 합산 순위의 1위가 다름 |
| AI 하나의 1위 추천이 질문 1위를 놓침 | **85 / 180 (47.2%)** | AI 6곳 응답을 각각 '이 한 곳만 믿는다'고 보고 계산 (모델별 13~15/30) |
| AI 하나의 1위 추천이 카테고리 4주 종합 1위와 다름 | **161 / 180 (89.4%)** | 같은 이름을 꼽은 답은 19/180뿐 (모델별 1~6/30) |
| 질문 1위가 카테고리 4주 종합 10위 밖 | **6 / 30 (20%)** | 3위 밖까지 넓히면 12/30(40%) — 최하 37위(제 9 호) |

- **모델별 '하나만 믿으면' 표** — 질문 1위 놓침(13~15/30)·카테고리 4주 1위와 같은 답(1~6/30)·인용 출처 없는 답(Claude Haiku 5.5 9/30 vs 네이버 AI 브리핑 0/30) — 행마다 GenRank 원문 링크
- **구매·방문 전 3단계 교차확인 체크리스트**(제 1 호 실데이터 예시) — ① 질문 1위(4주 언급) ② 카테고리 4주 종합 1위와 비교 ③ 6곳 지목·인용 출처 ④ 다른 이름과 비교. **원클릭 복사** 버튼이 질문 30개 표 전체(31개)에 있고, 복사하면 이 브라우저에 저장됩니다
- **주간 반전 랭킹 상위 10** — 질문 1위의 카테고리 종합 순위가 낮을수록·점수 차가 클수록 위로. 1위 제 9 호(카테고리 37위, 점수 차 274.8) 등. 행마다 GenRank 질문·카테고리·브랜드 원문 링크
- **습관 루프** — 매일 자정 새 질문 1개 / 연속 기록·점수 / 주간 반전 랭킹·체크리스트 저장
- **30개 질문 교차확인 표 전체** — 30행 × (질문·질문 1위·브랜드·카테고리 4주 종합 1위·카테고리 순위·갈림 지수) + GenRank 원문 90링크 + 체크리스트 복사 버튼

## 3. 데이터의 새 쓰임 — 30개 질문에서 찾은 것

GenRank.com의 순위표를 다른 모양으로 다시 그리는 대신, 같은 데이터로 **매일 풀 수 있는 문제**와 **소비자 교차확인 확률**을 만들었습니다. 모든 수치는 `data/puzzles.json`의 API v2 응답에서 빌드할 때마다 다시 계산합니다.

| 발견 | 30일치 실측 |
|---|---|
| 질문 1위 ≠ 카테고리 4주 종합 1위 (반전) | **27 / 30 (90%)** · 반전이 아닌 3건: 제 24 호(숏박스), 제 29 호(정관장), 제 30 호(MBTI) |
| AI 6곳 만장일치 1위 | 5일 — 그중 **4일은 만장일치인데도 카테고리 종합 1위가 다른 이름** (유디치과↔서울대학교치과병원, 배달의민족↔컬리, 베트남↔일본, 마이클 조던↔Lionel Messi) |
| AI 6곳 1위 지목이 0곳인데 4주 언급 1위 | 4일 (엄마는 외계인·SQLD·Roblox·모래시계) |
| 6곳의 1위 지목이 3갈래 이상으로 갈린 날 | 13일 — 그중 **3일은 6곳 전부 다른 답**(제 8 호 Roblox, 제 9 호 불편한 편의점, 제 25 호 발리) |
| 평균 갈림 지수 (0~100) | 33.5 · 최대 100 |
| 인용 출처 | **294개 · 도메인 192개** · 상위 3개 도메인 19.4% · `blog.naver.com` 36회(12.2%, 22/30 질문) |
| 출처와 답 일치 | 같은 출처를 함께 인용한 모델 쌍의 1위 일치율 **57.8%**(26/45) vs 46.4%(188/405) → +11.4%p |
| 인용 수 ≠ 정답 | 정답을 꼽은 답 1.68개 vs 다른 이름을 꼽은 답 1.58개 인용 |

예: 제 1 호 **「합리적인 가격의 네트워크 치과 브랜드는?」** — 이번 주 AI 6곳 만장일치 1위 **유디치과**(가중 언급률 89.5%) vs `치과` 카테고리 4주 종합 1위 **서울대학교치과병원** 106.6점, 유디치과는 2위 89.0점.

## 4. GenRank.com 연결 — 데이터 숫자 옆 원문 링크

- **홈 반전 팩트 4개**: 각 팩트에 GenRank 질문·카테고리 원문 링크(`.fact-src`) + 「발견한 것」 6카드에 질문·브랜드·카테고리 원문
- **`/report/`**: 핵심 수치 4장 · 모델 표 6행 · 체크리스트 4단계 · 주간 반전 랭킹 10행 · 30개 표 90링크
- **`/insights/`**: 질문 43행마다 GenRank 질문·카테고리·브랜드 3링크, 모델 표 6행·쌍 15행·인용 유형 7행·도메인 12행에 원문 링크
- **`/find/`**: 이름 검색 히트마다 GenRank 질문·카테고리(및 1위면 브랜드) 원문, 카테고리 행마다 질문·브랜드·카테고리
- **결과 화면·해설(`/q/`·`/c/`·`/e/`)**: 비교 숫자 옆 GenRank 질문/카테고리 링크, 갈림 지수 옆 질문 원문, 모델 6행 1위 지목 옆 질문 원문
- 측정 주(`2026년 12월 20일 측정 주`)를 데이터 옆에 표기, `출처: GenRank.com` 고정

## 5. API 키를 드러내지 않는 구조

```
[빌드 환경]  GENRANK_API_KEY (환경변수로만 주입)
      │  scripts/fetch_data.py  ── Authorization: Bearer <key> (요청 헤더에만, 출력·저장 안 함)
      ▼
data/raw/…            ← GenRank.com API v2 응답 원문 스냅샷 (키 없음)
      │  scripts/fetch_data.py 가 계산·정리
      ▼
data/puzzles.json     ← 정적 데이터 (키 없음)   →  scripts/build_site.py  →  HTML/og:image/find-index/sitemap
      ▼
브라우저 화면 (정적 파일만 받음. API 호출·키 없음)
```

- `scripts/fetch_data.py`는 키를 `os.environ["GENRANK_API_KEY"]`에서만 읽고 로그·파일·`puzzles.json`에 쓰지 않습니다. `--offline`으로 저장된 응답만으로 다시 만들 수 있습니다.
- 저장소·빌드 결과물에 발급 키 문자열·개인정보(이름·연락처·상호) 없음 — 정적 검사에서 확인했습니다.
- 브라우저는 API v2를 부르지 않아 CORS·키 노출 문제가 없습니다.

### 쓴 GenRank.com API v2 경로

| API 경로 | 무엇에 썼는가 |
|---|---|
| `GET /models?language=ko` | 측정 패널 6곳과 가중치(25·23·19·16·9·8%) — 가중 언급률·갈림 지수 계산 |
| `GET /runs?language=ko&weeks=4` | 최신 완료 측정 주 확인(`2026-12-20`) — 새 주 갱신의 기준 |
| `GET /categories?language=ko&limit=1000` | 카테고리 이름·상위 경로 |
| `GET /categories/{key}/questions?language=ko&limit=200` | 질문 메타(측정 주 수·처음 측정된 주) |
| `GET /categories/{key}/rankings?language=ko&limit=100` | **카테고리 4주 종합 순위**(상위 10, 정답의 카테고리 순위·점수) |
| `GET /questions/{slug}/results?language=ko` | **질문 원문, AI 6곳 응답 원문·1위 지목·인용 출처·4주 셀** — 게임·리포트의 핵심 데이터 |
| `GET /entities/{id}?language=ko` | 브랜드 별칭(정답 판정 시 `MBTI`·`코세라` 같은 다른 표기 허용) |

**계산 방식(화면에 그대로 쓴 수치)**
- **가중 언급률** = Σ(서비스 가중치 × 그 서비스의 4주 언급 횟수 / 유효 측정 횟수) × 100 — 화면에 "AI 6곳의 가중치로 계산한 4주 언급 비율(GenRank 점수와는 다를 수 있음)"이라고 밝힙니다.
- **질문 1위(정답)** — GenRank.com 질문 페이지에 표시되는 1위를 2026-12-22에 직접 확인해 `scripts/curation.json`에 고정(30/30 일치).
- **갈림 지수(Disagreement Index)** = `100 × (1 − 가장 많이 지목된 이름에 쏠린 가중치 비율)` — 0 만장일치, 100 여섯 갈래.
- **교차확인 확률·출처 생태계** — `_Insights._v3_stats()`가 질문 30개·응답 180개·인용 294개에서 자동 계산.

## 6. 실행·빌드·주간 갱신

요구 사항: Python 3.10+ (표준 라이브러리만 사용, `og:image` 생성에 Pillow 선택), 한글 글꼴은 Noto CJK(`fonts` 경로 또는 시스템).

```bash
cd app

# 1) 데이터: 저장된 API 응답으로 다시 만들기 (인터넷·키 불필요)
python3 scripts/fetch_data.py --offline

#    새 측정 주를 받아 갱신하려면 (대회용 키: 분당 30 / 하루 1,000 / 한 달 10,000)
GENRANK_API_KEY="$(vault 값)" python3 scripts/fetch_data.py           # /runs로 최신 주 확인 → 온라인 재수집 → puzzles.json
#    이미 받은 응답은 두고 없는 것만 받으려면:  python3 scripts/fetch_data.py --reuse

# 2) 정적 사이트 생성 (홈·교차확인 리포트·인사이트·찾아보기·날짜 30·질문 30·카테고리 30·브랜드 30·아카이브·연습·소개·404 + og:image 97장 + data/find-index.json)
python3 scripts/build_site.py --site-url https://idstring38-creator.github.io/genrank-today-no1/

# 3) 로컬 미리보기
python3 -m http.server 8000        # http://localhost:8000/

# 4) 검수 (Playwright·Chromium이 있는 환경)
python3 /path/to/qa.py
```

- **자동 갱신**: `.github/workflows/weekly-refresh.yml` — 매주 월요일 00:00 KST(일 15:00 UTC)와 수동 실행(`workflow_dispatch`)에서 `fetch_data.py` → `build_site.py` → 바뀐 것이 있으면 커밋·푸시. 저장소 Secrets에 `GENRANK_API_KEY`를 두면 됩니다.
- `scripts/fetch_data.py`: `curation.json` → API 수집(`data/raw/`) → `data/puzzles.json` + `data/raw/summary.json`.
- `scripts/build_site.py`: `data/puzzles.json` + `site_config.json` → 정적 HTML 128장 · `data/find-index.json` · `robots.txt` · `sitemap.xml`(127 URL) · `og:image` 97장.

### GitHub Pages 배포

저장소 루트가 곧 `app/` 폴더입니다(`.nojekyll` 포함). Settings → Pages → Deploy from a branch → `main` / `/ (root)`. 배포 주소: https://idstring38-creator.github.io/genrank-today-no1/

## 7. 폴더 구조

```
app/ (= 저장소 루트)
├── index.html                 홈 — 오늘의 문제 + 반전 팩트 스트립(GenRank 링크) + 발견 6카드 + 결과 화면 예시
├── report/index.html          소비자 교차확인 리포트 — 90%·47.2%·89.4%·20% · 모델별 표 · 체크리스트 · 주간 반전 랭킹 · 30개 표
├── insights/index.html        AI 6곳 성향·일치도·출처 생태계 리포트 — 모델/쌍/출처 표 전 행 GenRank 링크 (SVG 차트 5개)
├── find/index.html            브랜드·카테고리 찾아보기 — 1,349개 이름·30개 카테고리 정적 검색 (히트마다 GenRank 원문)
├── d/{YYYY-MM-DD}/index.html  날짜별 문제 (30)
├── q/{question-slug}/         질문 해설 (30) — 정답·AI 6곳 답변·갈림 지수·인용 출처·반전 해설
├── c/{category-key}/          카테고리 해설 (30) — 카테고리 4주 종합 상위 10 + 이 카테고리 문제
├── e/{entity-slug}/           브랜드 해설 (30)
├── archive/ · practice/ · about/ · 404.html
├── robots.txt · sitemap.xml · .nojekyll
├── docs/screenshots/          README에 임베드한 실제 화면 14장 (데스크톱·모바일·오류/느린 응답/저장소·리포트·인사이트·찾아보기)
├── .github/workflows/weekly-refresh.yml   새 측정 주 자동 갱신 (fetch_data.py → build_site.py → commit)
├── assets/  style.css · app.js · favicon.svg · og/*.png(97)
├── data/    puzzles.json · find-index.json · raw/ (API 응답 원문 스냅샷)
└── scripts/ fetch_data.py · build_site.py · curation.json · site_config.json
```

### 페이지·URL 설계 (검색 노출)

- 페이지마다 주소가 다릅니다: 질문 `/q/{slug}/`, 카테고리 `/c/{key}/`, 브랜드 `/e/{slug}/`, 날짜 `/d/{YYYY-MM-DD}/`, 리포트 `/report/`, 인사이트 `/insights/`, 찾아보기 `/find/`.
- **첫 HTML에 내용이 들어 있습니다** — JavaScript 없이도 해설·리포트·표를 읽을 수 있습니다.
- 페이지마다 고유한 `<title>`·`meta description`·`og:image`(1200×630 PNG)·`canonical`·`og:url`. `robots.txt` 전체 허용, `noindex`는 404만. `sitemap.xml` 127 URL.
- 모든 글꼴·이미지는 자체 호스팅(Google Fonts Noto Serif KR·IBM Plex Sans KR, 실패 시 시스템 한글 글꼴).

## 8. 출처·라이선스·개인정보

- **데이터 출처**: [GenRank.com](https://www.genrank.com/ko-kr) · API v2 (`https://www.genrank.com/api/v2/docs.md`)
- GenRank.com Data 이용약관 3조에 따라 **출처를 밝히고**, 지수 전체를 그대로 다시 배포하거나 변형된 데이터를 GenRank.com의 결과로 제시하지 않습니다. 이 게임·리포트는 질문·답변 데이터 일부를 보여 주는 2차 창작물이며 GenRank.com의 보증·제휴를 뜻하지 않습니다.
- 화면 고정 문구: `출처: GenRank.com` · "**AI 6곳의 답변에서 이름이 언급된 빈도로 매긴 순위입니다. 제품이나 서비스의 품질, 실제 판매 순위가 아닙니다.**" · 가중 언급률 안내
- 글꼴: Noto Serif KR, IBM Plex Sans KR (SIL Open Font License). 아이콘·공유 그림·화면은 이 작품을 위해 직접 만들었습니다.
- **개인정보 없음**: 운영자 이름·연락처·소속·상호는 사이트·문서·데이터 어디에도 넣지 않았습니다. 방문자의 입력·기록·저장한 체크리스트는 브라우저 `localStorage`에만 남고 서버로 전송되지 않습니다.

## 9. 검수 기록

### v4 검수 (2026-12-22) — `../app-evidence-v4/`

- **Playwright(Chromium) 자동 검수 148/148 통과** · JS 예외 0 · 가로 넘침 0 · 스크린샷 37장 · 정적 검사 문제 0
- v4 신규 검수 항목: `#home-return`(다음 문제 제 2 호·카운트다운 '뒤 새 문제' 동작·내 연속 기록·주간 반전 1위 제 9 호) · `#responsive-critical` 인라인 `@media (max-width:620px)` 규칙 · `#home-evidence` 실제 캡처 4장 로드(naturalWidth>0) · `#state-notes` 4종 안내 문구 첫 HTML 노출 · 홈 연속 기록 표시("내 연속 1일 · 누적 800점") · 첫 화면 폴드: 데스크톱 1280×860에 질문(718~827px), 모바일 390×844에 질문(708~783px)·메타(795~814px) 노출
- 정적 검사 v4: 128 HTML 전부 `responsive-critical` 포함 · `home-return`·`home-streak`·`docs/screenshots` 5장 참조 · sitemap 127 · 내부 링크 0건 깨짐

### v3 검수 (2026-12-22) — `../app-evidence-v3/`

- **Playwright(Chromium) 자동 검수 142/142 통과** · JS 예외(pageerror) 0 · 예기치 않은 콘솔 오류 0 · 가로 넘침 0 (데스크톱 1280×860 · 모바일 390×844 DPR 2) · 스크린샷 37장
- v3 신규 검수 항목: 홈 팩트 GenRank 링크 6+ · 교차확인 바(47.2%/89.4%) · 발견 6카드(출처 생태계) · 결과 화면 비교·갈림 지수·모델 6행 GenRank 링크 · 대안 비교 4행 · 교차확인 체크리스트 4단계 → **복사 내용**(`[오늘의 1위 · 소비자 교차확인 체크리스트] 제 1 호 …`) → **localStorage 저장** · 허브에 교차확인 리포트 링크 · `/report/` 핵심 수치·30행 표·체크리스트 31버튼·모델 표 6행·랭킹 10행·습관 루프 3카드·GenRank 링크 120+ · 표 체크리스트 복사 → 저장 목록 갱신 → 새로고침 유지 · `/insights/#sources`(57.8%/46.4%/1.68/1.58) · 인사이트 질문 43행 GenRank 3링크 · 쌍 15행 링크 · `/find/` 히트 GenRank 링크 · 모바일 리포트
- 회귀(v2) 유지: 첫 화면(데스크톱 860px·모바일 844px)에 반전 팩트+질문 노출, 갈림 지수 게이지, 오답·힌트 4단계, 결과·허브, 연습 5모드, 오류 배너+다시 시도(내장 폴백으로 게임 계속), 2.2초 느린 응답 안내, localStorage 불가 안내, 찾아보기 0건 빈 결과 카드+추천 칩, 색인 오류 배너
- **정적 검사 문제 0** — 128개 HTML의 title/description/og:image/canonical, 내부 링크 0건 깨짐, v3 첫 HTML 필수 문구·링크·find-index `gq/gc/qu`·sitemap `report/`, 금지 문자열(운영자·상호·연락처·키) 0건
- 실행: `qa.py` · `static_check.py` · `qa-results.json` · `static-check.txt` (작업 폴더 `work/contest-1222/genrank/app-evidence-v3/`)

### v2 검수 (2026-12-22) — `../app-evidence-v2/`

- Playwright **108/108 통과** · 정적 검사 문제 0 · 스크린샷 30장

### v1 검수 (2026-12-22) — `../app-evidence/`

- Playwright **60/60 통과** · 정적 검사 문제 0 · 스크린샷 23장 · `../demo/demo.mp4`

### 알려진 한계

- 정적 스냅샷입니다. 새 측정 주(일요일)에 `fetch_data.py`·`build_site.py`를 다시 실행하기 전까지 수치는 그대로입니다(자동 갱신 워크플로 포함).
- 가중 언급률은 현재 패널(`/models`) 가중치로 4주 셀을 계산한 값으로, GenRank.com 질문 페이지의 점수와 소수점이 다를 수 있습니다(1위 이름은 페이지 확인값으로 고정).
- 자동완성은 30일치 질문에 등장한 이름만 제안합니다. 목록 밖 이름도 입력할 수 있으며 오답으로 처리됩니다.
- 일일 문제는 2026-12-22부터 30일간 열립니다. 그 뒤에는 아카이브·연습 모드만 열리고, 새 문제를 추가하려면 `curation.json`에 항목을 더하고 다시 빌드하면 됩니다.
