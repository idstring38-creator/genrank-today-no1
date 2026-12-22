#!/usr/bin/env python3
"""data/puzzles.json -> 정적 사이트(app/) 생성

「오늘의 1위」는 서버 없이 동작하는 정적 사이트입니다.
이 스크립트가 페이지마다 첫 HTML에 내용을 넣은 정적 HTML, 공유 그림(og:image),
sitemap.xml, robots.txt 를 만듭니다.

  python3 scripts/build_site.py
  python3 scripts/build_site.py --site-url https://<user>.github.io/<repo>/   # 배포 주소가 정해지면

주의: 개인정보(이름·연락처·소속·상호) 없이, GenRank.com 데이터만으로 만듭니다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.parse
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
DATA_PATH = os.path.join(REPO_DIR, "data", "puzzles.json")
CONFIG_PATH = os.path.join(SCRIPT_DIR, "site_config.json")
OG_DIR = os.path.join(REPO_DIR, "assets", "og")

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]
FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def jdump(obj) -> str:
    """<script> 안에 안전하게 넣기 위한 JSON."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def date_ko(date_str: str) -> str:
    d = dt.date.fromisoformat(date_str)
    return f"{d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})"


def long_date_ko(date_str: str) -> str:
    d = dt.date.fromisoformat(date_str)
    return f"{d.year}년 {d.month}월 {d.day}일 {WEEKDAYS[d.weekday()]}요일"


def fmt_score(x) -> str:
    if x is None:
        return "-"
    return f"{x:,.1f}"


# --------------------------------------------------------------------------- #
# Site model
# --------------------------------------------------------------------------- #

class Site:
    def __init__(self, site_url: str = ""):
        self.data = json.load(open(DATA_PATH, encoding="utf-8"))
        self.config = json.load(open(CONFIG_PATH, encoding="utf-8"))
        self.meta = self.data["meta"]
        self.puzzles = self.data["puzzles"]
        self.site_url = (site_url or self.config.get("site_url") or "").strip()
        if self.site_url and not self.site_url.endswith("/"):
            self.site_url += "/"
        self.by_slug = {p["slug"]: p for p in self.puzzles}
        self.by_date = {p["date"]: p for p in self.puzzles}
        self.by_entity_slug = {p["answer"]["slug"]: p for p in self.puzzles}
        self.by_category = {}
        for p in self.puzzles:
            self.by_category.setdefault(p["category"]["key"], []).append(p)
        self.entity_index = self.meta.get("entity_index", [])
        self.week_label = self.meta.get("week_label", "")
        self.week_start = self.meta.get("week_start", "")
        self.generated = (self.meta.get("generated_at") or "")[:10]
        self.built_at = self.meta.get("built_at", "")
        self.disclaimer = self.meta.get("disclaimer", "")
        self.attribution = self.meta.get("attribution", "출처: GenRank.com")

    # ----- URLs -----
    def abs_url(self, rel: str) -> str:
        return self.site_url + rel.lstrip("/")

    def page_rel(self, *parts: str) -> str:
        return "/".join(p.strip("/") for p in parts) + "/"

    # ----- shared chrome -----
    def head(self, *, title: str, description: str, rel_url: str, og_image: str, root: str,
             extra_head: str = "", robots: str = "index,follow") -> str:
        canonical = self.abs_url(rel_url) if self.site_url else "./"
        og_img_url = self.abs_url(og_image) if self.site_url else (root + og_image)
        og_url = f'\n<meta property="og:url" content="{esc(self.abs_url(rel_url))}">' if self.site_url else ""
        ld = ""
        if rel_url == "/":
            ld_obj = {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": self.config["site_name"],
                "alternateName": self.config["tagline"],
                "url": self.abs_url("/") if self.site_url else "./",
                "inLanguage": "ko",
                "description": description,
            }
            ld = f'\n<script type="application/ld+json">{jdump(ld_obj)}</script>'
        return f"""<!doctype html>
<html lang="ko" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(self.config['site_name'])}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{esc(og_img_url)}">{og_url}
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_img_url)}">
<meta name="theme-color" content="#F4EEDD">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=Noto+Serif+KR:wght@500;700;900&display=swap">
<link rel="stylesheet" href="{root}assets/style.css">
<meta name="generator" content="build_site.py">{extra_head}{ld}
</head>"""

    def masthead(self, root: str, active: str, date_line: str) -> str:
        def nav(cls=""):
            return ""
        items = [
            ("today", f"{root}index.html", "오늘의 문제"),
            ("archive", f"{root}archive/index.html", "아카이브"),
            ("practice", f"{root}practice/index.html", "연습"),
            ("about", f"{root}about/index.html", "소개"),
        ]
        nav_html = "\n".join(
            f'      <a href="{href}"{" aria-current=\"page\"" if key == active else ""}>{esc(label)}</a>'
            for key, href, label in items
        )
        return f"""<a class="skip-link" href="#main">본문으로 건너뛰기</a>
<div class="paper">
  <header class="masthead">
    <div class="masthead-bar">
      <span class="masthead-kicker">GENRANK 데일리</span>
      <span class="masthead-date">{esc(date_line)}</span>
    </div>
    <div class="masthead-title-row">
      <a class="masthead-title" href="{root}index.html" aria-label="오늘의 1위 — 홈">
        <span class="seal" aria-hidden="true">1</span>
        <span class="title-text">오늘의 1위</span>
      </a>
      <div class="masthead-stats" id="header-stats" aria-live="polite"></div>
    </div>
    <nav class="nav" aria-label="주요 메뉴">
{nav_html}
      <a class="nav-ext" href="{esc(self.config['source_url'])}" target="_blank" rel="noopener">GenRank.com <span aria-hidden="true">↗</span></a>
    </nav>
  </header>"""

    def footer(self, root: str) -> str:
        return f"""  <footer class="site-footer">
    <p class="footer-source"><strong>출처: <a href="{esc(self.config['source_url'])}" target="_blank" rel="noopener">{esc(self.config['source_name'])}</a></strong></p>
    <p class="disclaimer">{esc(self.disclaimer)}</p>
    <p class="footer-meta">{esc(self.week_label)} · 방법론 v{esc(self.meta.get('methodology_version', ''))} · 데이터: GenRank.com API v2 · 정적 스냅샷 {esc(self.generated)}</p>
    <nav class="footer-nav" aria-label="바닥글 메뉴">
      <a href="{root}index.html">오늘의 문제</a>
      <a href="{root}archive/index.html">아카이브</a>
      <a href="{root}practice/index.html">연습</a>
      <a href="{root}about/index.html">소개와 출처</a>
      <a href="{esc(self.config['source_url'])}" target="_blank" rel="noopener">GenRank.com</a>
      <a href="{esc(self.config['api_docs_url'])}" target="_blank" rel="noopener">GenRank API v2 문서</a>
    </nav>
  </footer>
</div>"""

    def page(self, *, title: str, description: str, rel_url: str, og_image: str, root: str,
             active: str, date_line: str, main_html: str, page_data: dict | None = None,
             extra_head: str = "", robots: str = "index,follow", body_class: str = "") -> str:
        data_script = ""
        if page_data is not None:
            data_script = f'\n<script>window.__PAGE__ = {jdump(page_data)};</script>'
        return f"""{self.head(title=title, description=description, rel_url=rel_url, og_image=og_image, root=root, extra_head=extra_head, robots=robots)}
<body class="page {esc(body_class)}">
{self.masthead(root, active, date_line)}
<main id="main">
{main_html}
</main>
{self.footer(root)}{data_script}
<script src="{root}assets/app.js" defer></script>
</body>
</html>
"""

    def write(self, rel: str, content: str):
        path = os.path.join(REPO_DIR, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)


# --------------------------------------------------------------------------- #
# Game shell (SSR; app.js가 이어받아 동작)
# --------------------------------------------------------------------------- #

def puzzle_head_html(p: dict, week_label: str, *, practice: bool = False) -> str:
    kicker = (
        '<span class="puzzle-no">연습 문제</span>'
        if practice
        else f'<span class="puzzle-no">제 {p["no"]} 호</span><span class="puzzle-date">{esc(p["date_label"])}</span>'
    )
    return f"""      <p class="puzzle-kicker">{kicker}</p>
      <p class="puzzle-cat"><span class="k">카테고리</span> {esc(p["category"]["path_text"])}</p>
      <h1 class="question" id="puzzle-question">{esc(p["question"]["text"])}</h1>
      <p class="puzzle-meta">{esc(week_label)} · AI 6곳 · <a href="{esc(p["question"]["url"])}" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a></p>"""


HINT_TAGS = ["힌트 1 · 초성", "힌트 2 · AI 의견 일치도", "힌트 3 · 언급률·카테고리", "힌트 4 · AI 6곳 답변 패턴"]
HINT_LOCKED = ["첫 오답 뒤 열려요", "두 번째 오답 뒤 열려요", "세 번째 오답 뒤 열려요", "네 번째 오답 뒤 열려요"]


def hints_html() -> str:
    out = []
    for i, (tag, lock) in enumerate(zip(HINT_TAGS, HINT_LOCKED), 1):
        out.append(
            f'      <div class="hint is-locked" data-hint="{i}"><span class="hint-tag">{esc(tag)}</span><p class="hint-body">{esc(lock)}</p></div>'
        )
    return "\n".join(out)


def attempts_html() -> str:
    rows = []
    for i in range(1, 6):
        rows.append(
            f'        <li class="attempt is-empty" data-n="{i}"><span class="attempt-n">{i}</span><span class="attempt-main"><span class="attempt-text">아직 입력하지 않았어요</span><span class="attempt-feedback"></span></span><span class="attempt-badge"></span></li>'
        )
    return "\n".join(rows)


def game_section_html(p: dict, meta: dict, root: str, mode: str) -> str:
    week_label = meta.get("week_label", "")
    return f"""<section class="game" id="game" data-no="{p['no']}" data-date="{esc(p['date'])}" data-slug="{esc(p['slug'])}" data-mode="{esc(mode)}">
  <header class="puzzle-head" id="puzzle-head">
{puzzle_head_html(p, week_label, practice=(mode == 'practice'))}
  </header>

  <div class="game-body" id="game-body">
    <div class="attempts-wrap">
      <div class="attempts-head"><span>도전 기록</span><span id="attempts-left">남은 기회 5번</span></div>
      <ol class="attempts" id="attempts" aria-label="도전 기록">
{attempts_html()}
      </ol>
    </div>

    <div class="hints" id="hints" aria-live="polite">
{hints_html()}
    </div>

    <form class="guess-form" id="guess-form" autocomplete="off" novalidate>
      <label class="guess-label" for="guess-input">정답이라고 생각하는 이름</label>
      <div class="guess-row">
        <input class="guess-input" id="guess-input" name="guess" type="text" inputmode="text" enterkeyhint="done" maxlength="40" placeholder="예: 스타벅스" aria-describedby="form-note" aria-autocomplete="list" aria-controls="suggest-list" spellcheck="false">
        <button class="btn-primary" id="guess-submit" type="submit">확인</button>
      </div>
      <ul class="suggest" id="suggest-list" role="listbox" aria-label="이름 제안" hidden></ul>
      <p class="form-note" id="form-note" role="status" aria-live="polite"></p>
    </form>

    <div class="game-actions" id="game-actions">
      <a class="link-quiet" href="{root}practice/index.html">연습 모드로 풀기</a>
      <span aria-hidden="true">·</span>
      <a class="link-quiet" href="{root}archive/index.html">지난 문제 보기</a>
      <span aria-hidden="true">·</span>
      <a class="link-quiet" id="explain-link" href="{root}q/{esc(p['slug'])}/index.html">정답·해설 페이지</a>
    </div>
  </div>

  <section class="result" id="result" hidden aria-live="polite"></section>

  <section class="ended" id="ended" hidden>
    <h2>오늘의 새 문제가 아직 없어요</h2>
    <p>이 게임의 문제는 12월 22일부터 30일 동안 하루에 하나씩 열립니다. 지난 문제는 <a href="{root}archive/index.html">아카이브</a>에서, 무작위 문제는 <a href="{root}practice/index.html">연습 모드</a>에서 풀 수 있어요.</p>
  </section>
</section>"""


# --------------------------------------------------------------------------- #
# Result / detail blocks (서버 렌더: q 페이지·정적 해설용. app.js가 같은 구조를 만든다)
# --------------------------------------------------------------------------- #

def models_section_html(p: dict) -> str:
    rows = []
    for m in p["models"]:
        if m.get("status") != "ok":
            rows.append(f"""        <li class="model-row">
          <div class="model-head"><span class="model-name">{esc(m['name'])}</span><span class="model-weight">가중치 {esc(m['weight_pct'])}%</span><span class="badge badge-other">응답 없음</span></div>
          <p class="model-pick">이번 주 응답이 비어 있습니다.</p>
        </li>""")
            continue
        pick = m.get("pick") or {}
        badge = '<span class="badge badge-correct">정답</span>' if pick.get("is_answer") else '<span class="badge badge-other">다른 답</span>'
        top_txt = " · ".join(f"{x['rank']}. {x['name']}" for x in m.get("top_entities", []))
        cites = " · ".join(f'<a href="{esc(c["url"])}" target="_blank" rel="noopener nofollow">{esc(c["domain"])}</a>' for c in m.get("citations", []))
        rows.append(f"""        <li class="model-row">
          <div class="model-head"><span class="model-name">{esc(m['name'])}</span><span class="model-weight">{esc(m.get('provider', ''))} · 가중치 {esc(m['weight_pct'])}%</span>{badge}</div>
          <p class="model-pick">1위 지목 <strong>{esc(pick.get('name', '-'))}</strong></p>
          <p class="model-top">답변에 나온 이름: {esc(top_txt)}</p>
          <p class="model-excerpt">{esc(m.get('excerpt', ''))}</p>
          <p class="model-cites">인용 출처: {cites or '없음'}</p>
        </li>""")
    return "\n".join(rows)


def twist_section_html(p: dict, meta: dict, root: str) -> str:
    cat = p["category"]
    top1 = next((x for x in cat["top"] if x["rank"] == 1), None)
    ws = p["winner_stats"]
    cr = p["category_rank"]
    ans = p["answer"]
    if cr.get("rank"):
        cat_rank_line = f"'{esc(ans['display_name'])}'의 카테고리 순위는 {cr['rank']}위({fmt_score(cr['score'])}점) · 전체 {cr['total']:,}개 중"
    else:
        cat_rank_line = f"'{esc(ans['display_name'])}'는 카테고리 100위 밖"
    compare = f"""      <dl class="compare">
        <div>
          <dt>이 질문의 1위</dt>
          <dd>{esc(ans['display_name'])}</dd>
          <dd class="sub">4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급 · 가중 언급률 {ws['weighted_pct']}%</dd>
        </div>
        <div>
          <dt>{esc(cat['name'])} 카테고리 4주 종합 1위</dt>
          <dd>{esc(top1['name']) if top1 else '-'} {fmt_score(top1['score']) if top1 else ''}점</dd>
          <dd class="sub">{cat_rank_line}</dd>
        </div>
      </dl>"""
    links = f"""      <p class="twist-links">
        <a href="{esc(p['links']['question'])}" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a> ·
        <a href="{esc(p['links']['category'])}" target="_blank" rel="noopener">GenRank {esc(cat['name'])} 카테고리 순위 ↗</a> ·
        <a href="{esc(p['links']['entity'])}" target="_blank" rel="noopener">GenRank {esc(ans['display_name'])} 페이지 ↗</a><br>
        이 사이트: <a href="{root}c/{esc(cat['key'])}/index.html">{esc(cat['name'])} 카테고리 해설</a> ·
        <a href="{root}e/{esc(ans['slug'])}/index.html">{esc(ans['display_name'])} 브랜드 해설</a> ·
        <a href="{root}q/{esc(p['slug'])}/index.html">질문 해설</a>
      </p>"""
    return f"""    <p class="twist-label">{esc(p['twist']['label'])}</p>
    <h3 class="twist-title">{esc(p['twist']['title'])}</h3>
    <p class="twist-body">{esc(p['twist']['body'])}</p>
{compare}
{links}"""


def citations_section_html(p: dict) -> str:
    rows = []
    for c in p["citations"][:6]:
        models = ", ".join(c.get("models", []))
        rows.append(
            f'        <li><a class="citation-domain" href="{esc(c["url"])}" target="_blank" rel="noopener nofollow">{esc(c["domain"])}</a> <span class="citation-title">{esc(c.get("title", ""))}</span><br><span class="citation-meta">{esc(models)} 인용</span></li>'
        )
    return "\n".join(rows) if rows else '        <li>이번 주 답변에 외부 인용 출처가 없습니다.</li>'


def detail_sections_html(p: dict, meta: dict, root: str) -> str:
    return f"""  <section class="reveal-section">
    <h3><span class="sec-no">1</span> AI 6곳은 이렇게 답했습니다</h3>
    <p class="sec-lede">{esc(p['agreement']['summary'])} 가중치는 GenRank.com이 각 AI 서비스에 적용하는 비중입니다.</p>
    <ol class="model-list">
{models_section_html(p)}
    </ol>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">2</span> 질문 1위 vs 카테고리 4주 종합 1위</h3>
{twist_section_html(p, meta, root)}
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">3</span> AI 답변이 인용한 출처</h3>
    <ul class="citation-list">
{citations_section_html(p)}
    </ul>
  </section>

  <p class="result-footnote">{esc(meta.get('week_label', ''))} · 방법론 v{esc(meta.get('methodology_version', ''))} · 가중 언급률은 AI 서비스 가중치로 계산한 4주 언급 비율 · {esc(meta.get('weighted_note', ''))}</p>
  <p class="result-disclaimer">{esc(meta.get('disclaimer', ''))} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>"""


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #

def build_home(site: Site, today: dt.date):
    p = site.by_date.get(today.isoformat()) or site.puzzles[0]
    root = ""
    meta = site.meta
    mode = "daily"
    game = game_section_html(p, meta, root, mode)
    intro = f"""<div class="home-intro">
  <p class="home-lede">AI 6곳이 뽑은 <strong>오늘의 1위</strong>를 5번 안에 맞혀 보세요. 매일 아침 새 문제, 하루 한 판.</p>
  <p class="home-sub">질문 하나에 AI 6곳이 실제로 한 답을 모아, 4주 동안 가장 많이 1위로 불린 이름을 맞히는 1분 게임입니다. 맞힌 뒤에야 왜 그 이름이 1위인지 보입니다.</p>
</div>"""
    main = intro + "\n" + game
    title = "오늘의 1위 — AI 6곳이 뽑은 오늘의 1위를 맞혀 보세요 | GenRank 데일리"
    desc = f"매일 아침, GenRank.com에 측정된 AI 6곳의 답변에서 '오늘의 1위'를 5번 안에 맞히는 1분 추측 게임. 오늘의 문제: {p['question']['text']} 출처: GenRank.com"
    page_data = {
        "type": "daily",
        "date": today.isoformat(),
        "root": root,
        "puzzle": p,
        "meta": {k: meta[k] for k in ("title", "tagline", "week_label", "week_start", "methodology_version", "disclaimer", "weighted_note", "attribution", "source_url", "source_name", "total_puzzles", "start_date", "end_date")},
        "entityIndex": site.entity_index,
    }
    html_text = site.page(
        title=title, description=desc, rel_url="/", og_image="assets/og/home.png", root=root,
        active="today", date_line=f"{long_date_ko(today.isoformat())} · 제 {p['no']} 호", main_html=main,
        page_data=page_data, body_class="page-home",
    )
    site.write("index.html", html_text)


def build_date_pages(site: Site):
    meta = site.meta
    for p in site.puzzles:
        root = "../../"
        q = p["question"]
        title = f"{q['text']} — {p['date_label']} 오늘의 1위 | GenRank 데일리"
        desc = f"{p['date_label']}의 오늘의 1위: {q['text']} AI 6곳 중 {p['agreement']['top1_answer']}곳이 '{p['answer']['display_name']}'를 1위로 지목하고, 4주 언급 1위도 '{p['answer']['display_name']}'입니다. 5번 안에 맞혀 보세요. 출처: GenRank.com" if p["agreement"]["top1_answer"] else f"{p['date_label']}의 오늘의 1위: {q['text']} 4주 언급 1위 이름을 5번 안에 맞혀 보세요. 출처: GenRank.com"
        main = f"""<section class="date-ribbon">
  <p>제 {p['no']} 호 · {esc(p['date_label'])} · <a href="{root}index.html">오늘의 문제로</a> · <a href="{root}archive/index.html">아카이브</a></p>
</section>
{game_section_html(p, meta, root, 'archive')}"""
        page_data = {
            "type": "archive",
            "date": p["date"],
            "root": root,
            "puzzle": p,
            "meta": {k: meta[k] for k in ("title", "tagline", "week_label", "week_start", "methodology_version", "disclaimer", "weighted_note", "attribution", "source_url", "source_name", "total_puzzles", "start_date", "end_date")},
            "entityIndex": site.entity_index,
        }
        html_text = site.page(
            title=title, description=desc, rel_url=f"d/{p['date']}/", og_image=f"assets/og/q-{p['no']:02d}.png", root=root,
            active="archive", date_line=f"{long_date_ko(p['date'])} · 제 {p['no']} 호", main_html=main,
            page_data=page_data, body_class="page-date",
        )
        site.write(f"d/{p['date']}/index.html", html_text)


def build_question_pages(site: Site):
    meta = site.meta
    root = "../../"
    for p in site.puzzles:
        q = p["question"]
        ans = p["answer"]
        ws = p["winner_stats"]
        title = f"{q['text']} — GenRank 질문 1위는 '{ans['display_name']}' | 오늘의 1위"
        desc = f"{q['text']} GenRank.com 4주 언급 1위는 '{ans['display_name']}'(AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급). AI 6곳의 실제 답변·인용 출처·카테고리 4주 종합 1위와의 차이. 제 {p['no']} 호({p['date_label']})."
        main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › <a href="{root}archive/index.html">아카이브</a> › 질문 해설</p>
  <p class="eyebrow">질문 해설 · 제 {p['no']} 호 · {esc(p['date_label'])}</p>
  <h1>{esc(q['text'])}</h1>
  <p class="lede">GenRank.com 질문 페이지에서 이 질문의 1위는 <strong>{esc(ans['display_name'])}</strong>입니다. {esc(p['agreement']['summary'])} 아래는 AI 6곳의 실제 답변과 인용 출처, 카테고리 4주 종합 1위와의 차이입니다.</p>
  <p class="q-actions"><a class="btn-secondary" href="{root}d/{p['date']}/index.html">이 질문을 게임으로 풀기</a> <a class="link-quiet" href="{root}c/{esc(p['category']['key'])}/index.html">{esc(p['category']['name'])} 카테고리</a> · <a class="link-quiet" href="{root}e/{esc(ans['slug'])}/index.html">{esc(ans['display_name'])} 브랜드</a></p>

  <div class="answer-box">
    <p class="answer-box-kicker">이 질문의 1위</p>
    <p class="answer-box-name">{esc(ans['display_name'])}</p>
    <p class="answer-box-meta">4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급 · 가중 언급률 {ws['weighted_pct']}% · 이번 주 AI 6곳 중 {p['agreement']['top1_answer']}곳이 1위로 지목</p>
  </div>

{detail_sections_html(p, meta, root)}

  <p class="result-next"><a href="{root}archive/index.html">다른 질문 해설 보기</a> · <a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{esc(q['url'])}" target="_blank" rel="noopener">GenRank.com에서 원문 보기 ↗</a></p>
</article>"""
        html_text = site.page(
            title=title, description=desc, rel_url=f"q/{q['slug']}/", og_image=f"assets/og/q-{p['no']:02d}.png", root=root,
            active="archive", date_line=f"질문 해설 · 제 {p['no']} 호", main_html=main, body_class="page-question",
        )
        site.write(f"q/{q['slug']}/index.html", html_text)


def build_category_pages(site: Site):
    meta = site.meta
    root = "../../"
    for key, plist in site.by_category.items():
        p0 = plist[0]
        cat = p0["category"]
        title = f"{cat['name']} — 4주 종합 1위와 질문별 1위 | 오늘의 1위"
        top1 = cat["top"][0] if cat["top"] else None
        desc = f"GenRank.com '{cat['name']}' 카테고리 4주 종합 1위는 {top1['name'] if top1 else '-'}({fmt_score(top1['score']) if top1 else ''}점). 이 카테고리의 질문별 1위와 AI 6곳 답변을 게임으로 풀어 보세요. {meta.get('week_label', '')} 기준."
        path_html = " › ".join(esc(x["name"]) for x in cat["path"])
        rows = []
        ans_slugs = {p["answer"]["id"] for p in plist}
        for row in cat["top"]:
            is_site = row["id"] in ans_slugs
            name_html = (
                f'<a href="{root}e/{esc(row["slug"])}/index.html">{esc(row["name"])}</a>'
                if is_site
                else f'<a href="{esc(row["url"])}" target="_blank" rel="noopener">{esc(row["name"])} ↗</a>'
            )
            tag = ' <span class="tag tag-seal">질문 1위</span>' if row["is_answer"] else ""
            rows.append(
                f'        <li><span class="rank-num">{row["rank"]}</span><span class="rank-name">{name_html}{tag}</span><span class="rank-score score">{fmt_score(row["score"])}점</span></li>'
            )
        puzzle_rows = []
        for p in plist:
            puzzle_rows.append(
                f'        <li><span class="rank-num">{p["no"]}</span><span class="rank-name"><a href="{root}d/{p["date"]}/index.html">{esc(p["question"]["text"])}</a><br><span class="list-sub">{esc(p["date_label"])} · 제 {p["no"]} 호 · 질문 1위 <a href="{root}q/{esc(p["slug"])}/index.html">{esc(p["answer"]["display_name"])}</a> · <a href="{root}e/{esc(p["answer"]["slug"])}/index.html">브랜드 해설</a></span></span><span class="rank-score">{esc(p["agreement"]["label"])}</span></li>'
            )
        main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › <a href="{root}archive/index.html">아카이브</a> › 카테고리</p>
  <p class="eyebrow">카테고리 해설 · {esc(meta.get('week_label', ''))}</p>
  <p class="cat-path">{path_html}</p>
  <h1>{esc(cat['name'])}</h1>
  <p class="lede">GenRank.com '{esc(cat['name'])}' 카테고리의 4주 종합 순위입니다. 전체 {cat['total_brands']:,}개 이름 가운데 상위 10개를 싣고, 이 사이트에서 문제로 다룬 질문별 1위를 함께 보여 줍니다.</p>

  <section class="reveal-section">
    <h3><span class="sec-no">1</span> 카테고리 4주 종합 순위 상위 10</h3>
    <ol class="rank-list">
{chr(10).join(rows)}
    </ol>
    <p class="twist-links"><a href="{esc(cat['url'])}" target="_blank" rel="noopener">GenRank.com에서 {esc(cat['name'])} 순위 전체 보기 ↗</a> · <a href="{esc(cat['week_url'])}" target="_blank" rel="noopener">이 측정 주 순위 ↗</a></p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">2</span> 이 카테고리의 질문으로 만든 문제</h3>
    <ol class="rank-list">
{chr(10).join(puzzle_rows)}
    </ol>
  </section>

  <p class="result-footnote">{esc(meta.get('week_label', ''))} · 방법론 v{esc(meta.get('methodology_version', ''))} · 점수는 GenRank.com 카테고리 랭킹의 점수입니다.</p>
  <p class="result-disclaimer">{esc(meta.get('disclaimer', ''))} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>
  <p class="result-next"><a href="{root}archive/index.html">전체 질문 보기</a> · <a href="{root}index.html">오늘의 문제 풀기</a></p>
</article>"""
        html_text = site.page(
            title=title, description=desc, rel_url=f"c/{key}/", og_image=f"assets/og/c-{p0['no']:02d}.png", root=root,
            active="archive", date_line=f"카테고리 해설 · 제 {p0['no']} 호", main_html=main, body_class="page-category",
        )
        site.write(f"c/{key}/index.html", html_text)


def build_entity_pages(site: Site):
    meta = site.meta
    root = "../../"
    for slug, p in site.by_entity_slug.items():
        ans = p["answer"]
        ws = p["winner_stats"]
        q = p["question"]
        cr = p["category_rank"]
        title = f"{ans['display_name']} — GenRank 질문 1위·카테고리 순위 | 오늘의 1위"
        desc = f"'{q['text']}' 질문에서 GenRank.com 1위로 집계된 {ans['display_name']}. 4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급, 이번 주 AI 6곳 중 {p['agreement']['top1_answer']}곳이 1위로 지목. {p['category']['name']} 카테고리 {cr['rank'] if cr.get('rank') else '-'}위."
        alias_txt = ", ".join(a for a in ans.get("aliases", []) if a != ans["display_name"])[:200]
        picks = " / ".join(
            f"{m['name']} → {m['pick']['name']}" for m in p["models"] if m.get("status") == "ok" and m.get("pick")
        )
        main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › <a href="{root}archive/index.html">아카이브</a> › 브랜드 해설</p>
  <p class="eyebrow">브랜드 해설 · 제 {p['no']} 호 · {esc(p['date_label'])}</p>
  <h1>{esc(ans['display_name'])}</h1>
  <p class="lede"><strong>{esc(ans['display_name'])}</strong> — GenRank.com 질문 '<a href="{root}q/{esc(q['slug'])}/index.html">{esc(q['text'])}</a>'에서 1위로 집계된 이름입니다. 4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개가 이 이름을 언급했습니다(가중 언급률 {ws['weighted_pct']}%).</p>
  <p class="q-actions"><a class="btn-secondary" href="{root}d/{p['date']}/index.html">이 문제 풀기</a> <a class="link-quiet" href="{root}c/{esc(p['category']['key'])}/index.html">{esc(p['category']['name'])} 카테고리</a> · <a class="link-quiet" href="{esc(ans['url'])}" target="_blank" rel="noopener">GenRank.com {esc(ans['display_name'])} 페이지 ↗</a></p>

  <section class="reveal-section">
    <h3><span class="sec-no">1</span> 이 이름이 1위가 된 질문</h3>
    <div class="answer-box">
      <p class="answer-box-kicker">질문</p>
      <p class="answer-box-name answer-box-q"><a href="{root}d/{p['date']}/index.html">{esc(q['text'])}</a></p>
      <p class="answer-box-meta">{esc(p['category']['path_text'])} · {esc(meta.get('week_label', ''))} · {esc(p['agreement']['summary'])}</p>
    </div>
    <p class="list-sub">GenRank 등재 이름: {esc(ans['name'])}{' · 다른 이름: ' + esc(alias_txt) if alias_txt else ''}</p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">2</span> 카테고리 4주 종합 순위에서</h3>
    <dl class="compare compare-single">
      <div>
        <dt>{esc(p['category']['name'])} 카테고리 순위</dt>
        <dd>{str(cr['rank']) + '위' if cr.get('rank') else '100위 밖'} <span class="score-inline">{fmt_score(cr['score']) if cr.get('score') is not None else ''}{'점' if cr.get('score') is not None else ''}</span></dd>
        <dd class="sub">전체 {cr['total']:,}개 중 · 카테고리 4주 종합 1위: {esc(p['category']['top'][0]['name']) if p['category']['top'] else '-'}({fmt_score(p['category']['top'][0]['score']) if p['category']['top'] else ''}점)</dd>
      </div>
    </dl>
    <p class="twist-body">{esc(p['twist']['body'])}</p>
    <p class="twist-links"><a href="{root}c/{esc(p['category']['key'])}/index.html">{esc(p['category']['name'])} 카테고리 해설</a> · <a href="{esc(p['category']['url'])}" target="_blank" rel="noopener">GenRank.com 카테고리 순위 ↗</a></p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">3</span> AI 6곳의 이번 주 1위 지목</h3>
    <p class="sec-lede">{esc(picks)}</p>
    <p class="twist-links"><a href="{root}q/{esc(q['slug'])}/index.html">질문 해설에서 AI 답변 원문과 인용 출처 보기</a></p>
  </section>

  <p class="result-footnote">{esc(meta.get('week_label', ''))} · 방법론 v{esc(meta.get('methodology_version', ''))} · {esc(meta.get('weighted_note', ''))}</p>
  <p class="result-disclaimer">{esc(meta.get('disclaimer', ''))} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>
  <p class="result-next"><a href="{root}archive/index.html">전체 질문 보기</a> · <a href="{root}index.html">오늘의 문제 풀기</a></p>
</article>"""
        html_text = site.page(
            title=title, description=desc, rel_url=f"e/{slug}/", og_image=f"assets/og/e-{p['no']:02d}.png", root=root,
            active="archive", date_line=f"브랜드 해설 · 제 {p['no']} 호", main_html=main, body_class="page-entity",
        )
        site.write(f"e/{slug}/index.html", html_text)


def build_archive(site: Site):
    root = "../"
    meta = site.meta
    rows = []
    for p in sorted(site.puzzles, key=lambda x: x["date"], reverse=True):
        rows.append(f"""        <li class="archive-row">
          <span class="archive-no">제 {p['no']} 호</span>
          <span class="archive-main"><a href="{root}d/{p['date']}/index.html">{esc(p['question']['text'])}</a>
            <span class="list-sub">{esc(p['date_label'])} · {esc(p['category']['path_text'])} · <a href="{root}q/{esc(p['slug'])}/index.html">해설</a></span></span>
          <span class="archive-status" data-date="{esc(p['date'])}">안 풀었어요</span>
        </li>""")
    main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › 아카이브</p>
  <p class="eyebrow">아카이브 · {len(site.puzzles)}일치</p>
  <h1>지난 문제 {len(site.puzzles)}일치</h1>
  <p class="lede">{esc(site.puzzles[0]['date_label'])}부터 {esc(site.puzzles[-1]['date_label'])}까지, 매일 하나씩 공개된 '오늘의 1위' 문제입니다. 최신 문제가 위에 있습니다. 날짜를 눌러 그날의 문제를 풀거나, <a href="{root}q/{esc(site.puzzles[0]['slug'])}/index.html">질문 해설</a>에서 정답과 AI 6곳의 답변을 볼 수 있어요.</p>
  <ol class="archive-list">
{chr(10).join(rows)}
  </ol>
  <p class="result-next"><a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{root}practice/index.html">연습 모드</a></p>
</article>"""
    page_data = {"type": "archive-list", "root": root}
    html_text = site.page(
        title=f"아카이브 — 지난 문제 {len(site.puzzles)}일치 | 오늘의 1위", description=f"AI 6곳이 뽑은 '오늘의 1위' 지난 문제 {len(site.puzzles)}일치를 날짜별로 다시 풀어 보세요. 질문별 AI 답변·인용 출처·GenRank 링크 포함.",
        rel_url="archive/", og_image="assets/og/archive.png", root=root, active="archive", date_line=f"지난 문제 {len(site.puzzles)}일치", main_html=main, page_data=page_data, body_class="page-archive",
    )
    site.write("archive/index.html", html_text)


def build_practice(site: Site):
    root = "../"
    meta = site.meta
    p = site.puzzles[min(7, len(site.puzzles) - 1)]
    main = f"""<section class="date-ribbon"><p>연습 모드 · 무작위 문제 · <a href="{root}index.html">오늘의 문제로</a> · <a href="{root}archive/index.html">아카이브</a></p></section>
{game_section_html(p, meta, root, 'practice')}
<p class="practice-note" id="practice-note"></p>
<p class="q-actions"><button class="btn-secondary" id="practice-next" type="button">다른 문제 풀기</button></p>"""
    page_data = {"type": "practice", "date": None, "root": root, "puzzle": p,
                 "meta": {k: meta[k] for k in ("title", "tagline", "week_label", "week_start", "methodology_version", "disclaimer", "weighted_note", "attribution", "source_url", "source_name", "total_puzzles", "start_date", "end_date")},
                 "entityIndex": site.entity_index}
    html_text = site.page(
        title="연습 모드 — 무작위 문제로 오늘의 1위 연습 | GenRank 데일리", description="AI 6곳이 뽑은 '오늘의 1위'를 연습 문제로 무작위로 풀어 보세요. 오늘의 기록에는 반영되지 않고, 힌트·정답·AI 답변 해설은 그대로 보입니다.",
        rel_url="practice/", og_image="assets/og/practice.png", root=root, active="practice", date_line="연습 모드 · 무작위 문제", main_html=main, page_data=page_data, body_class="page-practice",
    )
    site.write("practice/index.html", html_text)


def build_about(site: Site):
    root = "../"
    meta = site.meta
    model_rows = "".join(
        f"<li><strong>{esc(m['name'])}</strong> <span class=\"list-sub\">{esc(m['provider'])} · 가중치 {m['weight_pct']}%</span></li>"
        for m in meta.get("models", [])
    )
    main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › 소개</p>
  <p class="eyebrow">소개 · 규칙 · 데이터 출처</p>
  <h1>오늘의 1위는 무엇인가요</h1>
  <p class="lede">매일 아침 GenRank.com에 공개된 질문 하나를 골라, AI 6곳의 답변에서 '4주 동안 가장 많이 1위로 불린 이름'을 5번 안에 맞히는 1분 추측 게임입니다.</p>

  <section class="reveal-section">
    <h3><span class="sec-no">1</span> 누가, 언제, 왜 여나요</h3>
    <p>출근길 지하철에서 한 판, 점심시간에 동료와 "오늘 거 맞혔어?" 하고 견줄 때 여는 짧은 게임입니다. 설명을 읽지 않아도 첫 화면의 질문과 입력칸만으로 바로 시작할 수 있고, 매일 자정(한국 시간)에 새 문제가 열립니다. 맞힌 날이 이어지면 연속 일수가 쌓입니다.</p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">2</span> 규칙과 점수</h3>
    <ul class="rule-list">
      <li>기회는 <strong>5번</strong>. 이름을 입력하면 정답 여부와 이 질문에서 몇 위였는지 알려 줍니다.</li>
      <li>오답이 나올 때마다 힌트가 하나씩 열립니다: ① 초성·글자 수 ② AI 6곳의 1위 지목 일치도 ③ 카테고리와 4주 가중 언급률 ④ AI 6곳의 이번 주 답변 패턴.</li>
      <li>점수는 1번에 맞히면 1,000점, 이후 200점씩 줄어 5번에 맞히면 200점입니다. 모든 기록은 이 브라우저에만 저장되며 서버로 보내지 않습니다.</li>
      <li>정답을 맞히면 AI 6곳의 실제 답변, 인용 출처, 카테고리 4주 종합 1위와의 차이, GenRank.com 원문 링크가 열립니다.</li>
    </ul>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">3</span> 데이터: GenRank.com API v2로 이렇게 만들었습니다</h3>
    <p>화면의 질문·AI 답변·인용 출처·순위는 모두 <a href="{esc(meta['source_url'])}" target="_blank" rel="noopener">GenRank.com</a>의 <strong>API v2</strong> 응답에서 나옵니다. 빌드 스크립트(<code>scripts/fetch_data.py</code>)가 정해진 주기에 응답을 받아 <code>data/raw/</code>에 그대로 저장하고, 그 응답으로 <code>data/puzzles.json</code>을 만듭니다. 사이트는 서버 없이 동작하는 정적 사이트(GitHub Pages)입니다.</p>
    <p class="list-sub">쓴 API 경로:</p>
    <ul class="api-list">
      <li><code>GET /categories?language=ko</code> · <code>GET /categories/{{key}}/questions</code> · <code>GET /categories/{{key}}/rankings</code> — 카테고리 구조와 4주 종합 순위</li>
      <li><code>GET /questions/{{slug}}/results?language=ko</code> — 질문 원문, AI 6곳의 실제 답변과 1위 지목, 인용 출처, 4주 셀(언급 횟수·평균 순위)</li>
      <li><code>GET /entities/{{id}}?language=ko</code> — 브랜드 별칭</li>
      <li><code>GET /models?language=ko</code> · <code>GET /runs?language=ko</code> — 측정 패널·가중치와 측정 주</li>
    </ul>
    <p class="list-sub">측정 패널 {len(meta.get('models', []))}곳(가중치):</p>
    <ul class="model-weight-list">{model_rows}</ul>
    <p class="list-sub">측정 주: {esc(meta.get('week_label', ''))} · 방법론 v{esc(meta.get('methodology_version', ''))} · 응답 생성 {esc((meta.get('generated_at') or '')[:10])} · 정적 스냅샷 {esc((meta.get('built_at') or '')[:10])}. 새 측정 주가 나오면 스크립트를 다시 실행하고 사이트를 다시 빌드합니다.</p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">4</span> AI 추천 순위에 대한 안내</h3>
    <p class="disclaimer-strong">{esc(meta.get('disclaimer', ''))} AI가 추천한 순위를 제품의 품질이나 판매 순위처럼 말하지 않습니다. GenRank.com은 "어떤 브랜드도 돈을 내고 순위에 오르거나 순위를 바꿀 수 없다"고 밝히고 있습니다.</p>
    <p class="list-sub">{esc(meta.get('weighted_note', ''))} 1위 이름은 GenRank.com 질문 페이지에 표시되는 1위를 빌드 시점에 확인해 고정했습니다. 질문 하나의 점수는 답변 최대 24개를 바탕으로 하므로, 카테고리 4주 종합 순위와 다를 수 있습니다.</p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">5</span> 출처와 라이선스</h3>
    <p>데이터 출처: <a href="{esc(meta['source_url'])}" target="_blank" rel="noopener">GenRank.com</a>. GenRank.com Data 이용약관 3조에 따라 출처를 밝히고, 지수를 그대로 다시 배포하거나 변형된 데이터를 GenRank.com의 결과로 제시하지 않습니다. 이 게임은 질문·답변 데이터의 일부를 게임 형식으로 보여 주는 2차 창작물이며, GenRank.com의 보증이나 제휴를 뜻하지 않습니다.</p>
    <p class="list-sub">글꼴: Noto Serif KR, IBM Plex Sans KR (SIL Open Font License). 아이콘·그림은 이 사이트를 위해 직접 만든 것입니다.</p>
  </section>

  <section class="reveal-section">
    <h3><span class="sec-no">6</span> 내 기록</h3>
    <p class="list-sub">계정·쿠키·분석 도구가 없습니다. 게임 기록은 이 브라우저의 저장소(localStorage)에만 남습니다.</p>
    <div class="stats-box" id="stats-box">아직 기록이 없습니다.</div>
    <p><button class="btn-secondary" id="reset-stats" type="button">이 브라우저의 기록 지우기</button> <span class="share-note" id="reset-note" role="status"></span></p>
  </section>

  <p class="result-next"><a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{root}archive/index.html">아카이브</a> · <a href="{esc(meta['api_docs_url'])}" target="_blank" rel="noopener">GenRank API v2 문서 ↗</a></p>
</article>"""
    page_data = {"type": "about", "root": root}
    html_text = site.page(
        title="소개 — 오늘의 1위는 무엇이고 어떤 데이터를 쓰나요 | GenRank 데일리", description="AI 6곳의 답변에서 '오늘의 1위'를 5번 안에 맞히는 1분 게임. 규칙, 점수, GenRank.com API v2 데이터 사용법, 측정 주, AI 추천 순위 안내, 출처와 라이선스를 정리했습니다.",
        rel_url="about/", og_image="assets/og/about.png", root=root, active="about", date_line="소개 · 규칙 · 데이터 출처", main_html=main, page_data=page_data, body_class="page-about",
    )
    site.write("about/index.html", html_text)


def build_404(site: Site):
    # GitHub Pages의 404.html은 임의의 깊이에서 열릴 수 있으므로, 배포 주소가 있으면 그 경로 기준으로 링크한다.
    root = (urllib.parse.urlparse(site.site_url).path or "/") if site.site_url else "./"
    if not root.endswith("/"):
        root += "/"
    main = f"""<article class="article">
  <p class="eyebrow">404</p>
  <h1>이 주소에는 문제가 없어요</h1>
  <p class="lede">주소를 다시 확인하거나, 오늘의 문제부터 시작해 보세요.</p>
  <p class="result-next"><a href="{root}index.html">오늘의 문제</a> · <a href="{root}archive/index.html">아카이브</a> · <a href="{root}about/index.html">소개</a></p>
</article>"""
    html_text = site.page(
        title="찾을 수 없습니다 — 오늘의 1위", description="요청한 페이지를 찾을 수 없습니다. 오늘의 1위 홈이나 아카이브에서 문제를 다시 찾아보세요.",
        rel_url="404.html", og_image="assets/og/home.png", root=root, active="", date_line="404", main_html=main, robots="noindex,follow", body_class="page-404",
    )
    site.write("404.html", html_text)


def build_static_files(site: Site):
    site.write(".nojekyll", "")
    lines = ["User-agent: *", "Allow: /", ""]
    if site.site_url:
        lines.append(f"Sitemap: {site.abs_url('sitemap.xml')}")
    site.write("robots.txt", "\n".join(lines) + "\n")
    if site.site_url:
        urls = ["/", "archive/", "practice/", "about/"]
        urls += [f"d/{p['date']}/" for p in site.puzzles]
        urls += [f"q/{p['slug']}/" for p in site.puzzles]
        urls += [f"c/{k}/" for k in site.by_category]
        urls += [f"e/{k}/" for k in site.by_entity_slug]
        today = dt.date.today().isoformat()
        body = "\n".join(
            f"  <url><loc>{esc(site.abs_url(urllib.parse.quote(u, safe='/')))}</loc><lastmod>{today}</lastmod></url>" for u in urls
        )
        site.write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n')


# --------------------------------------------------------------------------- #
# OG images (Pillow)
# --------------------------------------------------------------------------- #

def make_og_images(site: Site) -> int:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:  # pragma: no cover
        print(f"! Pillow를 불러오지 못해 og:image 생성을 건너뜁니다: {exc}", file=sys.stderr)
        return 0
    if not (os.path.exists(FONT_SERIF) and os.path.exists(FONT_SANS)):
        print("! 한글 글꼴을 찾지 못해 og:image 생성을 건너뜁니다.", file=sys.stderr)
        return 0
    os.makedirs(OG_DIR, exist_ok=True)
    W, H = 1200, 630
    PAPER = (244, 238, 221)
    INK = (23, 20, 15)
    INK2 = (79, 71, 56)
    RULE = (197, 184, 147)
    SEAL = (176, 55, 29)

    def font(path, size):
        return ImageFont.truetype(path, size)

    def wrap(draw, text, fnt, max_w):
        words = text.split()
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if draw.textlength(trial, font=fnt) <= max_w or not cur:
                if draw.textlength(trial, font=fnt) > max_w and not cur:
                    # 글자 단위로 자름
                    part = ""
                    for ch in w:
                        if draw.textlength(part + ch, font=fnt) > max_w and part:
                            lines.append(part)
                            part = ch
                        else:
                            part += ch
                    cur = part
                else:
                    cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def make(name, kicker, title, sub, right_tag):
        img = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(img)
        f_kick = font(FONT_SANS, 27)
        f_tag = font(FONT_SANS, 25)
        f_sub = font(FONT_SANS, 28)
        f_foot = font(FONT_SANS, 30)
        f_foot_r = font(FONT_SANS, 24)
        # top
        d.text((70, 50), kicker, font=f_kick, fill=INK2)
        tw = d.textlength(right_tag, font=f_tag)
        d.text((W - 70 - tw, 52), right_tag, font=f_tag, fill=INK2)
        d.line([(70, 104), (W - 70, 104)], fill=INK, width=3)
        # seal
        d.rectangle([W - 70 - 78, 136, W - 70, 214], fill=SEAL)
        f_seal = font(FONT_SERIF, 38)
        sw = d.textlength("1위", font=f_seal)
        d.text((W - 70 - 39 - sw / 2, 154), "1위", font=f_seal, fill=(255, 248, 234))
        # title (fit)
        max_w = W - 140 - 110  # seal 자리 비움
        size = 70
        while size >= 40:
            f_title = font(FONT_SERIF, size)
            lines = wrap(d, title, f_title, max_w)
            if len(lines) <= 3 and all(d.textlength(l, font=f_title) <= max_w for l in lines):
                break
            size -= 4
        y = 150
        line_h = int(size * 1.32)
        for line in lines[:3]:
            d.text((70, y), line, font=f_title, fill=INK, stroke_width=1, stroke_fill=INK)
            y += line_h
        # sub
        sub_lines = wrap(d, sub, f_sub, W - 140)
        sy = max(y + 14, H - 190)
        for line in sub_lines[:2]:
            d.text((70, sy), line, font=f_sub, fill=INK2)
            sy += 38
        # bottom
        d.line([(70, H - 108), (W - 70, H - 108)], fill=RULE, width=2)
        d.text((70, H - 82), "출처: GenRank.com", font=f_foot, fill=INK, stroke_width=1, stroke_fill=INK)
        rtxt = "genrank.com/ko-kr"
        d.text((W - 70 - d.textlength(rtxt, font=f_foot_r), H - 78), rtxt, font=f_foot_r, fill=INK2)
        img.save(os.path.join(OG_DIR, name), "PNG", optimize=True)

    count = 0
    # home
    p0 = site.puzzles[0]
    make("home.png", "오늘의 1위 · GENRANK 데일리", p0["question"]["text"],
         f"{date_ko(p0['date'])} · AI 6곳이 뽑은 오늘의 1위를 5번 안에", f"제 {p0['no']} 호")
    count += 1
    for p in site.puzzles:
        make(f"q-{p['no']:02d}.png", "오늘의 1위 · 질문 해설", p["question"]["text"],
             f"{p['date_label']} · AI 6곳의 실제 답변과 인용 출처", f"제 {p['no']} 호")
        make(f"c-{p['no']:02d}.png", "오늘의 1위 · 카테고리 해설", f"{p['category']['name']} 카테고리 4주 종합 1위",
             f"1위 {p['category']['top'][0]['name']} {fmt_score(p['category']['top'][0]['score'])}점 · {site.week_label}", f"제 {p['no']} 호")
        make(f"e-{p['no']:02d}.png", "오늘의 1위 · 브랜드 해설", p["answer"]["display_name"],
             f"'{p['question']['text']}' 질문 1위 · 4주 언급 {p['winner_stats']['mentions']}/{p['winner_stats']['trials']}", f"제 {p['no']} 호")
        count += 3
    make("archive.png", "오늘의 1위 · 아카이브", f"지난 문제 {len(site.puzzles)}일치", "날짜별로 다시 풀어 보기", "아카이브")
    make("about.png", "오늘의 1위 · 소개", "매일 아침, AI 6곳의 오늘의 1위", "규칙 · 데이터 출처 · GenRank.com API v2", "소개")
    make("practice.png", "오늘의 1위 · 연습 모드", "무작위 문제로 연습하기", "오늘의 기록에는 반영되지 않아요", "연습")
    count += 3
    return count


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description="data/puzzles.json -> 정적 사이트")
    ap.add_argument("--site-url", default="", help="배포 주소(예: https://user.github.io/repo/). 비우면 상대 경로로 만든다")
    ap.add_argument("--today", default="", help="기준 날짜(YYYY-MM-DD). 기본값: 한국 시간 오늘")
    ap.add_argument("--skip-og", action="store_true", help="og:image 생성을 건너뜀")
    args = ap.parse_args()

    kst_today = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)
    today = dt.date.fromisoformat(args.today) if args.today else kst_today.date()
    site = Site(site_url=args.site_url)
    build_home(site, today)
    build_date_pages(site)
    build_question_pages(site)
    build_category_pages(site)
    build_entity_pages(site)
    build_archive(site)
    build_practice(site)
    build_about(site)
    build_404(site)
    build_static_files(site)
    og_count = 0 if args.skip_og else make_og_images(site)
    print(f"✓ 정적 사이트 생성 완료: 홈 + 날짜 {len(site.puzzles)} + 질문 {len(site.puzzles)} + 카테고리 {len(site.by_category)} + 브랜드 {len(site.by_entity_slug)} + 아카이브/연습/소개/404")
    print(f"  기준일 {today.isoformat()} · site_url={'설정됨 (' + site.site_url + ')' if site.site_url else '비어 있음(canonical/og:image 상대 경로, sitemap 생략)'} · og:image {og_count}장")


if __name__ == "__main__":
    main()
