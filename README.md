# 오늘의 1위 — GenRank 데일리 추측 게임

> **AI 6곳이 뽑은 '오늘의 1위'를 5번 안에 맞혀 보세요.**
> 매일 아침 새 문제, 하루 한 판. 맞힌 뒤에야 왜 그 이름이 1위인지(6곳의 실제 답변·인용 출처·카테고리 4주 종합 1위와의 차이)가 열립니다.

- GenRank.com 개발·영상 공모전 2027 **개발 트랙 출품작**
- 주최·데이터 출처: **GenRank.com** — `출처: GenRank.com`
- 사이트: 정적 HTML/CSS/JS (서버·프레임워크·빌드 도구 없음, GitHub Pages 그대로 배포 가능)
- 현재 데이터: **2026년 12월 20일 측정 주 · 방법론 v7.2** · **30일치**(2026-12-22 ~ 2027-01-20) · 카테고리 30개 · 질문 30개

---

## 1. 무엇을, 누가, 언제, 왜 여는가

| | |
|---|---|
| **누가** | 출근길 지하철에서 1분을 보내는 사람, 점심시간에 동료와 "오늘 거 맞혔어?"를 견주는 사람 |
| **언제** | 매일 자정(한국 시간) 새 문제가 열릴 때, 하루 한 판 |
| **왜** | AI가 말하는 '1위'는 하나로 정해져 있지 않습니다. 질문 하나의 답, 이번 주 6곳의 1위 지목, 카테고리 4주 종합 1위가 서로 엇갈립니다. 이 사실을 **추측 게임**으로 매일 소비합니다 |
| **첫 화면 한 줄** | "AI 6곳이 뽑은 **오늘의 1위**를 5번 안에 맞혀 보세요. 매일 아침 새 문제, 하루 한 판." |

### 게임 흐름

1. 첫 화면: 오늘의 질문(GenRank.com 질문 원문) · 카테고리 · 2026년 12월 20일 측정 주 · 도전 기록 5칸 · 입력칸
2. 이름을 입력하면 **정답 여부**와 **이 질문에서 몇 위였는지**(언급 수·가중 언급률)를 바로 알려 줍니다. 자동완성은 30일치 질문에 등장한 이름 1,349개에서 제안합니다.
3. **오답이 나올 때마다 힌트가 하나씩** 열립니다.
   - 힌트 1 · **초성 힌트** — 한글은 초성(예: `ㅇㄷㅊㄱ · 4글자`), 영문은 첫 글자 마스킹(예: `C····· · 영문 6글자`)
   - 힌트 2 · **AI 의견 일치도** — 이번 주 6곳 중 몇 곳이 이 이름을 1위로 꼽았는지, 6곳의 1위 지목이 몇 갈래인지
   - 힌트 3 · **카테고리·언급률** — 카테고리 경로, 4주간 AI 답변 24개 중 몇 개가 언급했는지(가중 언급률), 2위 이름의 초성과 차이, 카테고리 4주 종합 1위가 같은지 다른지
   - 힌트 4 · **AI 6곳의 답변 패턴** — 어느 서비스가 정답을 1위로 꼽았고 어느 서비스가 어떤 다른 이름을 꼽았는지
4. **정답 공개(맞히거나 5번을 다 쓰면)**:
   - ① AI 6곳별 실제 답변(1위 지목·상위 이름·답변 발췌·인용 출처)
   - ② **질문 1위 vs 카테고리 4주 종합 1위** 비교와 반전 해설(예: 1호 — 6곳 만장일치 1위는 유디치과지만 치과 카테고리 4주 종합 1위는 서울대학교치과병원 106.6점, 유디치과는 2위 89.0점)
   - ③ AI 답변이 인용한 출처 링크
   - ④ 측정 주·방법론 버전·`출처: GenRank.com`과 **GenRank.com 질문/카테고리/브랜드 페이지 링크**, 이 사이트의 해설 페이지 링크
5. **점수·연속 기록·공유**
   - 점수: 1번에 맞히면 1,000점, 이후 200점씩 줄어 5번에 맞히면 200점
   - 연속 정답 일수(스트릭)·누적 점수·최고 스트릭은 브라우저 `localStorage`에만 저장(계정·쿠키·분석 도구 없음)
   - 공유 카드: `오늘의 1위 · 12월 22일 (화)` / `3/5 🟨🟨🟩⬜⬜` / `🔥 연속 1일 · 600점` / 링크 — 버튼 한 번으로 클립보드 복사
6. **연습 모드** — 무작위 문제로 계속 풀기(연속 일수·누적 점수 미반영)
7. **아카이브** — 30일치를 날짜별로 다시 보기(`/d/{YYYY-MM-DD}/`), 날짜 페이지 전환, 안 푼 문제/맞힌 문제 표시

---

## 2. 왜 '데이터의 새 쓰임'인가 — 이 게임에서만 보이는 것

GenRank.com의 순위표를 다른 모양으로 다시 그리는 대신, 같은 데이터로 **매일 풀 수 있는 문제**를 만들었습니다. 게임의 정답·힌트·해설은 전부 API 응답으로만 계산합니다.

30일치에서 확인된 실제 발견(모두 API 응답으로 계산·표시):

| 발견 | 30일치 분포 |
|---|---|
| **질문 1위 ≠ 카테고리 4주 종합 1위** (질문 하나의 답과 카테고리 4주 합산 순위가 엇갈림) | 27 / 30일 |
| **AI 6곳 만장일치 1위** (이번 주 6곳 모두 같은 이름을 1위로 지목) | 5일 |
| **AI 6곳의 1위 지목이 0곳** — 이번 주에는 어느 서비스도 이 이름을 첫째로 꼽지 않았는데 4주 언급 1위인 날 | 4일 (예: SQLD, Roblox, 모래시계) |
| **6곳의 1위 지목이 3갈래 이상으로 갈린 날** | 13일 |
| **1위 지목이 6갈래로 모두 달랐던 날** | 3일 (Roblox, 불편한 편의점, 발리) |

예를 들어 1호 **「합리적인 가격의 네트워크 치과 브랜드는?」**은 이렇게 읽힙니다.

- 이번 주 AI 6곳 모두 1위로 **유디치과**를 꼽았습니다(가중 100%).
- 4주간 AI 답변 24개 중 20개가 유디치과를 언급했습니다(가중 언급률 89.5%).
- 그런데 GenRank.com `치과` 카테고리 4주 종합 1위는 **서울대학교치과병원(106.6점)**, 유디치과는 **2위(89.0점)**입니다.
- 비슷하게 3호 **임영웅**(질문 1위) vs **방탄소년단**(음악 카테고리 1위), 8호 **Roblox**(6곳의 1위 지목은 모두 달랐지만 4주 언급 1위) 같은 문제가 매일 이어집니다.

---

## 3. GenRank.com API v2를 어떻게 썼는가

모든 데이터는 `https://www.genrank.com/api/v2` (한국어 지수 `language=ko`)에서 받았습니다. **브라우저는 API를 직접 호출하지 않습니다**(키도 필요 없음). 빌드 타임에만 서버에서 수집·캐시합니다.

| API 경로 | 무엇에 썼는가 |
|---|---|
| `GET /models?language=ko` | 측정 패널 6곳과 가중치(가중 언급률 계산, 화면 표시) |
| `GET /runs?language=ko&weeks=4` | 최신 완료 측정 주 확인(`2026-12-20`) |
| `GET /categories?language=ko&limit=1000` | 카테고리 이름·상위 경로(예: 서비스 › 의료 서비스 › 치과) |
| `GET /categories/{key}/questions?language=ko&limit=200` | 질문 메타(측정 주 수·처음 측정된 주) |
| `GET /categories/{key}/rankings?language=ko&limit=100` | **카테고리 4주 종합 순위**(상위 10, 정답의 카테고리 순위·점수) |
| `GET /questions/{slug}/results?language=ko` | **질문 원문, AI 6곳 응답 원문·1위 지목·인용 출처, 4주 셀(언급·평균 순위)** — 게임의 핵심 데이터 |
| `GET /entities/{id}?language=ko` | 브랜드 별칭(정답 판정 시 `MBTI`·`코세라` 같은 다른 표기 허용) |

**계산 방식(화면에 그대로 쓴 수치)**

- **가중 언급률** = Σ(서비스 가중치 × 그 서비스의 4주 언급 횟수 / 유효 측정 횟수) × 100 — API의 `cells_4w`와 `models` 가중치로 계산. 화면에는 "AI 6곳의 가중치로 계산한 4주 언급 비율(GenRank 점수와는 다를 수 있음)"이라고 밝힙니다.
- **질문의 1위(정답)** — GenRank.com 질문 페이지에 표시되는 1위를 2026-12-22에 직접 확인해 `scripts/curation.json`에 고정했습니다(`verified_rank1_name`, `verified_rank1_score`, `verified_question_url`). 내부 계산 순위와 다르면 빌드 로그에 표시됩니다(현재 30/30 일치).
- **이번 주 1위 지목** — 질문 결과의 `responses[].entities`에서 각 서비스가 첫 번째로 꼽은 이름.
- **카테고리 4주 종합 순위** — `categories/{key}/rankings`의 순위·점수(예: 서울대학교치과병원 106.6).

---

## 4. API 키를 드러내지 않는 구조

```
[빌드 환경]  GENRANK_API_KEY (환경변수로만 주입)
      │  scripts/fetch_data.py  ── Authorization: Bearer <key> (요청 헤더에만, 출력·저장 안 함)
      ▼
data/raw/…            ← API 응답 원문 스냅샷 (키 없음)
      │  scripts/fetch_data.py 가 계산·정리
      ▼
data/puzzles.json     ← 정적 데이터 (키 없음)   →  scripts/build_site.py  →  HTML/og:image
      ▼
브라우저 화면 (정적 파일만 받음. API 호출·키 없음)
```

- `scripts/fetch_data.py`는 키를 `os.environ["GENRANK_API_KEY"]`에서만 읽고, 로그·파일·`puzzles.json`에 쓰지 않습니다. 키가 없으면 안내 후 종료하거나 `--offline`으로 저장된 응답만 씁니다.
- 저장소·빌드 결과물에는 발급 키 문자열(접두어 포함)이 어디에도 없습니다 — 정적 검사에서 0건을 확인했습니다.
- GitHub Pages에는 HTML/CSS/JS/JSON/PNG만 올라갑니다. 브라우저에서 API v2를 부르지 않아 CORS·키 노출 문제가 없습니다.

---

## 5. 실행·빌드 방법

요구 사항: Python 3.10+ (표준 라이브러리만 사용, `og:image` 생성에 Pillow 선택), 한글 글꼴은 배포판의 Noto CJK 또는 `fonts` 경로를 씁니다(없으면 og:image만 건너뜀).

```bash
cd app

# 1) 데이터: 저장된 API 응답으로 다시 만들기 (인터넷·키 불필요)
python3 scripts/fetch_data.py --offline

#    새 측정 주를 받아 갱신하려면 (대회용 키: 분당 30 / 하루 1,000 / 한 달 10,000)
GENRANK_API_KEY="$(vault 값)" python3 scripts/fetch_data.py            # 온라인 재수집 + puzzles.json
#    이미 받은 응답은 두고 없는 것만 받으려면:  python3 scripts/fetch_data.py --reuse

# 2) 정적 사이트 생성 (홈·날짜 30·질문 30·카테고리 30·브랜드 30·아카이브·연습·소개·404 + og:image 94장)
python3 scripts/build_site.py
#    배포 주소가 정해지면 canonical·og:image 절대 주소와 sitemap.xml 생성을 위해 한 번 더:
python3 scripts/build_site.py --site-url https://<user>.github.io/<repo>/

# 3) 로컬 미리보기
python3 -m http.server 8000        # http://localhost:8000/

# 4) 검수 (Playwright·Chromium이 있는 환경)
python3 /path/to/qa.py
```

- `scripts/fetch_data.py`: `scripts/curation.json`(30일치 문제·날짜·정답 엔터티·확인 증빙) → API에서 응답 수집(`data/raw/`) → `data/puzzles.json` + `data/raw/summary.json`.
- `scripts/build_site.py`: `data/puzzles.json` + `scripts/site_config.json` → 정적 HTML·`robots.txt`·`sitemap.xml`(사이트 주소가 있을 때)·`og:image`.
- **매주 새 측정 주(일요일)**: `fetch_data.py` → `build_site.py` → 커밋. 사이트는 정적 스냅샷이므로 이 두 명령만 다시 돌리면 전 페이지가 갱신됩니다.

### GitHub Pages 배포

1. 이 폴더를 저장소 루트로 커밋·푸시 (`.nojekyll` 포함)
2. 저장소 **Settings → Pages → Build and deployment: Deploy from a branch → `main` / `/ (root)`**
3. `python3 scripts/build_site.py --site-url https://<user>.github.io/<repo>/` 로 다시 빌드해 커밋하면 canonical·og:image 절대 주소·sitemap까지 채워집니다.
4. 공개 주소 확인: `https://<user>.github.io/<repo>/`

---

## 6. 폴더 구조

```
app/
├── index.html                 홈 — 오늘의 문제 (기준일 문제를 정적 HTML로 미리 렌더)
├── d/{YYYY-MM-DD}/index.html  날짜별 문제 (30) — 오늘 날짜면 일일 모드, 지난 날짜면 연습(통계 미반영)
├── q/{question-slug}/         질문 해설 (30) — 정답·AI 6곳 답변 원문·인용 출처·반전 해설 (검색 노출용 정적 글)
├── c/{category-key}/          카테고리 해설 (30) — 카테고리 4주 종합 상위 10 + 이 카테고리 문제
├── e/{entity-slug}/           브랜드 해설 (30) — 질문 1위 기록, 카테고리 순위, 6곳의 1위 지목
├── archive/index.html         아카이브 (30일치) — 이 브라우저의 풀이 상태 표시
├── practice/index.html        연습 모드 — 무작위 문제
├── about/index.html           소개·규칙·데이터·출처·라이선스·기록 지우기
├── 404.html
├── robots.txt · sitemap.xml · .nojekyll
├── assets/
│   ├── style.css · app.js · favicon.svg
│   └── og/*.png               페이지별 공유 그림 94장 (질문·카테고리·브랜드·홈·아카이브·소개·연습)
├── data/
│   ├── puzzles.json           정적 게임 데이터 (화면은 이것만 읽음)
│   └── raw/                   API 응답 원문 스냅샷 (meta/, questions/, rankings/, entities/, summary.json)
└── scripts/
    ├── fetch_data.py          GenRank API v2 → data/raw → data/puzzles.json
    ├── build_site.py          puzzles.json → 정적 HTML + og:image + robots/sitemap
    ├── curation.json          30일치 큐레이션(날짜·질문 slug·정답 엔터티·GenRank 질문 페이지 확인값)
    └── site_config.json       사이트 이름·URL 템플릿·모델 표시 이름
```

### 페이지·URL 설계 (검색 노출)

- **페이지마다 주소가 다릅니다**: 질문 `/q/{slug}/`, 카테고리 `/c/{key}/`, 브랜드 `/e/{slug}/`, 날짜 `/d/{YYYY-MM-DD}/`.
- **첫 HTML에 내용이 들어 있습니다**: 서버 렌더 링크 없이 정적 HTML로 생성 — 질문 원문, 정답, AI 6곳 답변, 인용 출처, 카테고리 순위가 HTML 소스에 그대로 있습니다. JavaScript가 없어도 해설 페이지를 읽을 수 있습니다.
- **페이지마다 고유한 `<title>`, `meta description`, `og:image`**(1200×630 PNG, 페이지 내용에 맞춰 생성), `canonical`, `og:url`(사이트 주소 설정 시).
- `robots.txt`는 전체 허용(`Allow: /`), `noindex`는 404 페이지에만 있습니다. 사이트 주소를 지정하면 `sitemap.xml`에 124개 페이지를 넣습니다.
- 모든 글꼴·이미지는 자체 호스팅(글꼴은 Google Fonts Noto Serif KR·IBM Plex Sans KR, 실패 시 시스템 한글 글꼴).

---

## 7. 출처·라이선스·주의 문구

- **데이터 출처**: [GenRank.com](https://www.genrank.com/ko-kr) · API v2 (`https://www.genrank.com/api/v2/docs.md`)
- GenRank.com Data 이용약관 3조에 따라 **출처를 밝히고**, 지수 전체를 그대로 다시 배포하거나 변형된 데이터를 GenRank.com의 결과로 제시하지 않습니다. 이 게임은 질문·답변 데이터 일부를 게임 형식으로 보여 주는 2차 창작물이며 GenRank.com의 보증·제휴를 뜻하지 않습니다.
- 화면 고정 문구:
  - `출처: GenRank.com` (모든 페이지 바닥글·결과·해설)
  - "**AI 6곳의 답변에서 이름이 언급된 빈도로 매긴 순위입니다. 제품이나 서비스의 품질, 실제 판매 순위가 아닙니다.**" — AI 추천 순위를 품질·판매 순위처럼 말하지 않습니다.
  - "가중 언급률은 GenRank.com이 공개한 AI 서비스별 가중치로 계산한 4주 언급 비율입니다(GenRank 점수와는 다를 수 있음). 순위와 1위 이름은 GenRank.com 질문 페이지를 기준으로 했습니다."
- 글꼴: Noto Serif KR, IBM Plex Sans KR (SIL Open Font License). 아이콘(`assets/favicon.svg`)·공유 그림·화면은 이 작품을 위해 직접 만들었습니다.
- 개인정보 없음: 운영자 이름·연락처·소속·상호는 사이트·문서·데이터 어디에도 넣지 않았습니다. 방문자의 입력·기록은 브라우저 `localStorage`에만 남고 서버로 전송되지 않습니다.

---

## 8. 검수 기록

- `../app-evidence/qa-results.json` — Playwright(Chromium) 자동 검수 **60/60 통과**
  - 데스크톱 1280×860 · 모바일 390×844(iPhone 크기) 화면 캡처 23장(`../app-evidence/*.png`)
  - 오답 피드백·힌트 4단계·정답/실패 결과·AI 6곳 답변 6행·반전 해설·인용 출처·GenRank 질문/카테고리/브랜드 링크
  - 공유 텍스트 클립보드 복사, 스트릭·점수 저장, 새로고침 복원·중복 집계 방지
  - 날짜 페이지 전환(`/d/2026-12-24/`), 아카이브 30행, 연습 모드 무작위·다른 문제
  - 모바일 가로 넘침 없음, 기록 지우기, 404, 치명적 JS 오류 0·실패 요청 0
- `../app-evidence/static-check.txt` — 정적 검사: 125개 HTML의 title/description/og:image 파일 존재/canonical 확인, 내부 링크 0건 깨짐, 금지 문자열(운영자·상호·연락처·키) 0건
- `../app-evidence/source-verification.md` — 30일치 정답(질문 1위) GenRank.com 질문 페이지 대조표(확인일 2026-12-22, 공식 점수 포함)
- `../demo/demo.mp4` — 30~60초 시연 영상(화면 캡처 슬라이드), `../demo/demo-storyboard.md` — 구성안·업로드 문구

### 알려진 한계

- 정적 스냅샷입니다. 새 측정 주(일요일)에 `fetch_data.py`·`build_site.py`를 다시 실행하기 전까지 수치는 그대로입니다.
- 가중 언급률은 현재 패널(`/models`) 가중치로 4주 셀을 계산한 값으로, GenRank.com 질문 페이지의 점수와 소수점이 다를 수 있습니다(1위 이름은 페이지 확인값으로 고정).
- 자동완성은 30일치 질문에 등장한 이름만 제안합니다. 목록 밖 이름도 입력할 수 있으며 오답으로 처리됩니다.
- 일일 문제는 2026-12-22부터 30일간 열립니다. 그 뒤에는 아카이브·연습 모드만 열리고, 새 문제를 추가하려면 `curation.json`에 항목을 더하고 다시 빌드하면 됩니다.
