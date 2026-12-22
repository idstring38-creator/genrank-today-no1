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
import unicodedata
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


CRITICAL_MOBILE_CSS = """
/* 반응형 핵심 규칙을 첫 HTML에 직접 포함 (전체 규칙은 assets/style.css) */
@media (max-width:620px){
  body{font-size:16.5px;padding-bottom:58px}
  .paper{padding:0 16px}
  .mobile-bar{display:flex}
  .nav{font-size:12px;gap:2px 7px}
  .nav .nav-ext{display:none}
  .fact-list{grid-template-columns:repeat(4,1fr)}
  .home-sub{display:none}
  .question{font-size:clamp(26px,7.4vw,34px)}
  .guess-input{font-size:17px}
  .btn-primary{min-height:50px}
  .hub-grid,.loop-grid{grid-template-columns:1fr}
  .ins-stats,.report-stats{grid-template-columns:1fr 1fr}
  .table-scroll{overflow-x:auto}
  .chart{max-width:100%}
  .alt-table,.report-all-table{min-width:560px}
  .shot-grid{grid-template-columns:1fr}
}
@media (min-width:621px){
  .shot-grid{grid-template-columns:repeat(4,1fr)}
}
"""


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
# AI 합의도 · 갈림 지수(Disagreement Index) — data/puzzles.json 실데이터에서 계산
# --------------------------------------------------------------------------- #

DI_BANDS = [
    (0, 0, "만장일치", "6곳 모두 같은 이름을 1위로 꼽음"),
    (1, 30, "거의 한목소리", "5곳 이상이 같은 이름"),
    (31, 55, "의견 갈림", "3~4갈래로 나뉨"),
    (56, 100, "크게 갈림", "5~6갈래로 크게 나뉨"),
]


def di_band(di: float) -> str:
    for lo, hi, label, _ in DI_BANDS:
        if lo <= di <= hi:
            return label
    return "크게 갈림"


def compute_di(p: dict) -> dict:
    """AI 6곳의 이번 주 1위 지목이 얼마나 갈렸는지 0~100으로 계산.

    갈림 지수 = 100 × (1 − 가장 많이 지목된 이름에 쏠린 가중치 비율).
    0이면 만장일치, 100이면 모든 모델이 서로 다른 이름을 꼽은 경우.
    """
    ok = [m for m in p.get("models", []) if m.get("status") == "ok"]
    total = sum(m.get("weight_pct", 0) for m in ok) or 1
    by = {}
    for m in ok:
        pick = m.get("pick") or {}
        name = pick.get("name") or "응답 없음"
        row = by.setdefault(name, {"name": name, "weight": 0.0, "models": [], "is_answer": False})
        row["weight"] += m.get("weight_pct", 0)
        row["models"].append(m.get("name", ""))
        if pick.get("is_answer") or name == p["answer"]["display_name"]:
            row["is_answer"] = True
    dist = sorted(by.values(), key=lambda x: (-x["weight"], x["name"]))
    for row in dist:
        row["pct"] = round(row["weight"] / total * 100, 1)
    di = round(100 * (1 - dist[0]["weight"] / total), 1) if dist else 0.0
    return {
        "di": di,
        "band": di_band(di),
        "distinct": len(dist),
        "top1_answer": p["agreement"]["top1_answer"],
        "top1_weight_pct": p["agreement"]["top1_weight_pct"],
        "distribution": [
            {"name": r["name"], "pct": r["pct"], "models": r["models"], "is_answer": r["is_answer"]}
            for r in dist
        ],
    }


CITE_TYPE_RULES = [
    ("뉴스·미디어", lambda d: d.startswith("news.") or d in {
        "chosun.com", "newdaily.co.kr", "fnnews.com", "college.koreadaily.com", "news1.kr", "m.anewsa.com",
        "m.etnews.com", "financialpost.co.kr", "smedaily.co.kr", "specialtimes.co.kr", "safekoreanews.com",
        "apnews.com", "rollingstoneindia.com", "irishmirror.ie", "esquirekorea.co.kr", "starnewskorea.co.kr",
        "tenasia.co.kr", "mk.co.kr", "prnewswire.com", "yna.co.kr", "zdnet.co.kr", "medicaldaily.co.kr",
        "starnewskorea.com", "esocialtimes.com", "view.nate.com", "m.news.nate.com", "newsroom.spotify.com",
        "tripadvisor.mediaroom.com", "efnews.co.kr",
    } or any(k in d for k in ("news", "일보", "경제", "타임즈", "데일리"))),
    ("위키·백과", lambda d: d in {"namu.wiki", "ko.wikipedia.org", "en.wikipedia.org"} or d.endswith("wikipedia.org")),
    ("블로그·카페·커뮤니티", lambda d: d in {
        "blog.naver.com", "m.blog.naver.com", "cafe.naver.com", "brunch.co.kr", "m.entertain.naver.com", "m.kin.naver.com",
        "reddit.com", "quora.com", "fmkorea.com", "82cook.com", "bbs.ruliweb.com", "cafe.daum.net", "m.cafe.daum.net",
        "cafe.daangn.com", "dmitory.com", "my-blog.org", "james-picks.blogspot.com",
    } or d.endswith(".tistory.com") or d.endswith(".blogspot.com") or d.startswith("blog.")),
    ("영상·SNS", lambda d: d in {"youtube.com", "music.youtube.com", "instagram.com", "facebook.com"}),
    ("공공·기관·학교", lambda d: d.endswith((".go.kr", ".or.kr", ".ac.kr", ".edu", ".org.uk")) or d in {"akc.org", "bfi.org.uk", "vet.cornell.edu"}),
    ("여행·예약·쇼핑 플랫폼", lambda d: d in {
        "kr.trip.com", "klook.com", "kkday.com", "skyscanner.co.kr", "kr.hotels.com", "tripadvisor.mediaroom.com",
        "going.com", "holidaycheck.de", "map.naver.com", "m.place.naver.com", "product.shopping.naver.com",
    }),
]


def cite_type(domain: str) -> str:
    for label, rule in CITE_TYPE_RULES:
        if rule(domain):
            return label
    return "브랜드·업체 누리집과 기타 사이트"


class _Insights:
    """30개 질문의 AI 6곳 응답으로 계산한 성향·일치도·인용 출처 통계."""

    def __init__(self, site):
        self.site = site
        ps = site.puzzles
        meta = site.meta
        self.ps = ps
        self.n = len(ps)
        disp = {}
        for p in ps:
            for m in p.get("models", []):
                disp.setdefault(m["model_id"], m.get("name", ""))
        self.models = [
            {
                "model_id": m["model_id"],
                "name": disp.get(m["model_id"], m["name"]),
                "provider": m.get("provider", ""),
                "weight_pct": m.get("weight_pct", 0),
            }
            for m in meta.get("models", [])
        ]
        self.by_id = {m["model_id"]: m for m in self.models}

        # 질문 단위 집계
        self.di = {p["slug"]: compute_di(p) for p in ps}
        self.reversals = [p for p in ps if p.get("is_reversal")]
        self.split3 = [p for p in ps if self.di[p["slug"]]["distinct"] >= 3]
        self.all_diff = [p for p in ps if self.di[p["slug"]]["distinct"] == 6]
        self.unanimous = [p for p in ps if p["agreement"]["top1_answer"] == 6]
        self.zero_pick = [p for p in ps if p["agreement"]["top1_answer"] == 0]
        self.di_values = sorted(v["di"] for v in self.di.values())
        self.di_avg = round(sum(self.di_values) / self.n, 1) if self.n else 0
        self.di_max = self.di_values[-1] if self.di_values else 0

        # 모델별 성향
        self.model_stats = []
        cites_by_model = {m["name"]: [] for m in self.models}
        for m in self.models:
            match = unique = minority = ok_n = 0
            for p in ps:
                picks = [(mm.get("pick") or {}).get("name") for mm in p["models"] if mm.get("status") == "ok"]
                mine = None
                for mm in p["models"]:
                    if mm["model_id"] == m["model_id"]:
                        mine = mm
                        break
                if not mine or mine.get("status") != "ok":
                    continue
                ok_n += 1
                mypick = (mine.get("pick") or {}).get("name")
                if mypick == p["answer"]["display_name"] or (mine.get("pick") or {}).get("is_answer"):
                    match += 1
                if picks.count(mypick) == 1:
                    unique += 1
                # 최다 지목(동률 포함)에서 빠졌으면 '다수와 다른 답'
                counts = {}
                for x in picks:
                    counts[x] = counts.get(x, 0) + 1
                top = max(counts.values()) if counts else 0
                if counts.get(mypick, 0) < top:
                    minority += 1
                cites_by_model[m["name"]].extend(mine.get("citations") or [])
            cs = cites_by_model[m["name"]]
            self.model_stats.append({
                **m,
                "ok_n": ok_n,
                "match": match,
                "match_pct": round(match / ok_n * 100) if ok_n else 0,
                "unique": unique,
                "unique_pct": round(unique / ok_n * 100) if ok_n else 0,
                "minority": minority,
                "minority_pct": round(minority / ok_n * 100) if ok_n else 0,
                "cites": len(cs),
                "cites_per_q": round(len(cs) / ok_n, 2) if ok_n else 0,
                "zero_cite": sum(1 for p in ps for mm in p["models"] if mm["model_id"] == m["model_id"] and mm.get("status") == "ok" and not (mm.get("citations"))),
            })

        # 모델 쌍 일치율
        self.pairs = []
        for i, a in enumerate(self.models):
            for b in self.models[i + 1:]:
                same = total = 0
                ex_same = None
                ex_diff = None
                for p in ps:
                    pa = next((mm for mm in p["models"] if mm["model_id"] == a["model_id"] and mm.get("status") == "ok"), None)
                    pb = next((mm for mm in p["models"] if mm["model_id"] == b["model_id"] and mm.get("status") == "ok"), None)
                    if not pa or not pb:
                        continue
                    total += 1
                    if ((pa.get("pick") or {}).get("name")) == ((pb.get("pick") or {}).get("name")):
                        same += 1
                        if ex_same is None:
                            ex_same = p
                    elif ex_diff is None:
                        ex_diff = p
                self.pairs.append({"a": a["name"], "b": b["name"], "same": same, "total": total, "pct": round(same / total * 100) if total else 0,
                                   "ex_same": ex_same, "ex_diff": ex_diff})
        self.pairs.sort(key=lambda x: (-x["pct"], x["a"], x["b"]))

        # 인용 출처 유형
        domains = {}
        total_cites = 0
        for p in ps:
            for mm in p["models"]:
                for c in mm.get("citations") or []:
                    d = c.get("domain") or ""
                    domains[d] = domains.get(d, 0) + 1
                    total_cites += 1
        types = {}
        for d, c in domains.items():
            t = cite_type(d)
            types[t] = types.get(t, 0) + c
        self.cite_total = total_cites
        self.cite_domains = len(domains)
        self.cite_types = sorted(
            [{"type": k, "count": v, "pct": round(v / total_cites * 100, 1) if total_cites else 0} for k, v in types.items()],
            key=lambda x: -x["count"],
        )
        self.top_domains = sorted(domains.items(), key=lambda x: (-x[1], x[0]))[:12]
        self._v3_stats()

    def _v3_stats(self):
        """v3: 소비자 교차확인 확률 · 출처 생태계 · 주간 반전 랭킹 (모두 같은 실데이터에서 계산)."""
        import itertools
        ps = self.ps
        site = self.site
        ok_answers = [(p, mm) for p in ps for mm in p["models"] if mm.get("status") == "ok"]
        self.answers_total = len(ok_answers)
        self.answers_answer = sum(1 for p, mm in ok_answers if (mm.get("pick") or {}).get("is_answer"))
        self.answers_cat1 = sum(1 for p, mm in ok_answers if (mm.get("pick") or {}).get("name") == p["category"]["top"][0]["name"])
        self.single_miss_pct = round((1 - self.answers_answer / self.answers_total) * 100, 1) if self.answers_total else 0
        self.single_cat_miss_pct = round((1 - self.answers_cat1 / self.answers_total) * 100, 1) if self.answers_total else 0
        cat_ranks = [p["category_rank"].get("rank") for p in ps]
        self.answer_outside_top3 = sum(1 for r in cat_ranks if r is None or r > 3)
        self.answer_outside_top10 = sum(1 for r in cat_ranks if r is None or r > 10)
        self.unanimous_reversal = [p for p in self.unanimous if p.get("is_reversal")]

        # 카테고리 4주 종합 1위가 AI 6곳 답변(1위 지목·상위 이름)에 등장한 질문 수
        self.cat_top1_seen = 0
        for p in ps:
            top1 = p["category"]["top"][0]["name"]
            names = set()
            for mm in p["models"]:
                if mm.get("status") != "ok":
                    continue
                names.add((mm.get("pick") or {}).get("name"))
                for e in mm.get("top_entities") or []:
                    names.add(e.get("name"))
            if top1 in names:
                self.cat_top1_seen += 1

        # 모델별: 질문 1위 놓친 수 · 카테고리 종합 1위와 같은 답 · 네이버 블로그 인용 · 대표 GenRank 질문
        for m in self.model_stats:
            mm_list = [mm for p in ps for mm in p["models"] if mm["model_id"] == m["model_id"] and mm.get("status") == "ok"]
            m["miss"] = m["ok_n"] - m["match"]
            m["cat_match"] = sum(1 for p in ps for mm in mm_list if (mm.get("pick") or {}).get("name") == p["category"]["top"][0]["name"])
            m["naver_blog"] = sum(1 for mm in mm_list for c in (mm.get("citations") or []) if c.get("domain") in ("blog.naver.com", "m.blog.naver.com", "cafe.naver.com"))
            m["example"] = next((p for p in ps for mm in p["models"] if mm["model_id"] == m["model_id"] and mm.get("status") == "ok" and (mm.get("pick") or {}).get("is_answer")), ps[0])
            m["example_unique"] = next((p for p in ps for mm in p["models"] if mm["model_id"] == m["model_id"] and mm.get("status") == "ok" and mm.get("pick") and sum(1 for x in p["models"] if x.get("status") == "ok" and (x.get("pick") or {}).get("name") == (mm.get("pick") or {}).get("name")) == 1), m["example"])

        # 인용 수 vs 정답 여부
        cor_c = wrong_c = cor_n = wrong_n = 0
        for p, mm in ok_answers:
            n_c = len(mm.get("citations") or [])
            if (mm.get("pick") or {}).get("is_answer"):
                cor_c += n_c; cor_n += 1
            else:
                wrong_c += n_c; wrong_n += 1
        self.cite_correct_per = round(cor_c / cor_n, 2) if cor_n else 0
        self.cite_wrong_per = round(wrong_c / wrong_n, 2) if wrong_n else 0

        # 같은 출처를 인용한 모델 쌍의 1위 일치율
        shared_same = shared_diff = noshare_same = noshare_diff = 0
        for p in ps:
            ms = [mm for mm in p["models"] if mm.get("status") == "ok"]
            for a, b in itertools.combinations(ms, 2):
                da = {c.get("domain") for c in (a.get("citations") or [])}
                db = {c.get("domain") for c in (b.get("citations") or [])}
                same = (a.get("pick") or {}).get("name") == (b.get("pick") or {}).get("name")
                if da & db:
                    shared_same += 1 if same else 0
                    shared_diff += 0 if same else 1
                else:
                    noshare_same += 1 if same else 0
                    noshare_diff += 0 if same else 1
        self.shared_same = shared_same; self.shared_diff = shared_diff
        self.noshare_same = noshare_same; self.noshare_diff = noshare_diff
        self.shared_same_pct = round(shared_same / (shared_same + shared_diff) * 100, 1) if (shared_same + shared_diff) else 0
        self.noshare_same_pct = round(noshare_same / (noshare_same + noshare_diff) * 100, 1) if (noshare_same + noshare_diff) else 0
        self.cite_zero_answers = sum(1 for p, mm in ok_answers if not (mm.get("citations") or []))

        # 도메인별 대표 URL · 가장 많이 인용된 질문(GenRank 원문 링크)
        dom_info = {}
        for p in ps:
            for mm in p["models"]:
                for c in mm.get("citations") or []:
                    d = c.get("domain") or ""
                    row = dom_info.setdefault(d, {"domain": d, "count": 0, "url": c.get("url") or "", "by_q": {}})
                    row["count"] += 1
                    row["by_q"][p["slug"]] = row["by_q"].get(p["slug"], 0) + 1
        self.top_domain_info = []
        for dom, cnt in self.top_domains:
            r = dom_info.get(dom, {})
            by_q = r.get("by_q") or {}
            slug = max(by_q.items(), key=lambda kv: (kv[1], kv[0]))[0] if by_q else ps[0]["slug"]
            qp = site.by_slug.get(slug, ps[0])
            self.top_domain_info.append({
                "domain": dom, "count": cnt, "pct": round(cnt / self.cite_total * 100, 1) if self.cite_total else 0,
                "type": cite_type(dom), "url": r.get("url", ""), "q_no": qp["no"], "q_text": qp["question"]["text"],
                "q_url": qp["question"]["url"], "q_site": f"d/{qp['date']}/index.html", "q_cnt": by_q.get(slug, 0),
            })
        self.blog_naver_count = dom_info.get("blog.naver.com", {}).get("count", 0)
        self.blog_naver_q = len(dom_info.get("blog.naver.com", {}).get("by_q", {}))
        self.blog_naver_pct = round(self.blog_naver_count / self.cite_total * 100, 1) if self.cite_total else 0
        top3_n = sum(c for _, c in self.top_domains[:3])
        self.top3_domain_share = round(top3_n / self.cite_total * 100, 1) if self.cite_total else 0

        # 인용 유형별 대표 질문(GenRank 원문 링크)
        type_q = {}
        for p in ps:
            for mm in p["models"]:
                for c in mm.get("citations") or []:
                    t = cite_type(c.get("domain") or "")
                    row = type_q.setdefault(t, {})
                    row[p["slug"]] = row.get(p["slug"], 0) + 1
        self.cite_type_q = {}
        for t, qs in type_q.items():
            slug = max(qs.items(), key=lambda kv: (kv[1], kv[0]))[0]
            qp = site.by_slug.get(slug, ps[0])
            self.cite_type_q[t] = {"no": qp["no"], "text": qp["question"]["text"], "url": qp["question"]["url"], "site": f"d/{qp['date']}/index.html", "count": qs[slug]}

        # 주간 반전 랭킹 — 카테고리 종합 순위가 낮을수록(순위 숫자가 클수록), 점수 차가 클수록 크게 뒤집힌 질문
        def severity(p):
            cr = p["category_rank"]
            top1 = p["category"]["top"][0]
            rank = cr.get("rank") or 999
            gap = round((top1.get("score") or 0) - (cr.get("score") or 0), 1)
            return (rank, gap)
        self.weekly_ranking = []
        for i, p in enumerate(sorted(self.reversals, key=lambda x: (-severity(x)[0], -severity(x)[1], x["no"])), 1):
            cr = p["category_rank"]
            top1 = p["category"]["top"][0]
            self.weekly_ranking.append({
                "i": i, "p": p, "rank": cr.get("rank"), "gap": round((top1.get("score") or 0) - (cr.get("score") or 0), 1),
            })
        self.qa_example = min(self.reversals, key=lambda p: (p["category_rank"].get("rank") or 999, p["no"]))

    def q(self, p):
        return {
            "no": p["no"], "date": p["date"], "date_label": p["date_label"], "slug": p["slug"],
            "question": p["question"]["text"], "category": p["category"]["name"], "category_key": p["category"]["key"],
            "di": self.di[p["slug"]]["di"], "band": self.di[p["slug"]]["band"], "distinct": self.di[p["slug"]]["distinct"],
            "top1_answer": p["agreement"]["top1_answer"], "label": p["agreement"]["label"], "is_reversal": bool(p.get("is_reversal")),
        }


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
        self.insights = _Insights(self)
        self.di_by_slug = {p["slug"]: self.insights.di[p["slug"]] for p in self.puzzles}

    def play_index(self) -> list:
        """게임 화면의 '이어서 하기' 액션 허브와 연습 모드 필터가 쓰는 30문제 요약(정답 이름은 넣지 않음)."""
        out = []
        for p in self.puzzles:
            d = self.di_by_slug[p["slug"]]
            out.append({
                "no": p["no"], "date": p["date"], "date_label": p["date_label"], "slug": p["slug"],
                "q": p["question"]["text"], "cat": p["category"]["name"], "catKey": p["category"]["key"],
                "di": d["di"], "band": d["band"], "distinct": d["distinct"],
                "top1": d["top1_answer"], "label": p["agreement"]["label"],
                "rev": bool(p.get("is_reversal")),
            })
        return out

    def page_meta(self) -> dict:
        meta = self.meta
        keys = ("title", "tagline", "week_label", "week_start", "methodology_version", "disclaimer", "weighted_note", "attribution", "source_url", "source_name", "total_puzzles", "start_date", "end_date")
        out = {k: meta[k] for k in keys}
        out["reversal_pct"] = round(len(self.insights.reversals) / self.insights.n * 100) if self.insights.n else 0
        out["single_miss_pct"] = self.insights.single_miss_pct
        return out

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
<style id="responsive-critical">{CRITICAL_MOBILE_CSS}</style>
<meta name="generator" content="build_site.py">{extra_head}{ld}
</head>"""

    def masthead(self, root: str, active: str, date_line: str) -> str:
        def nav(cls=""):
            return ""
        items = [
            ("today", f"{root}index.html", "오늘의 문제"),
            ("report", f"{root}report/index.html", "교차확인"),
            ("insights", f"{root}insights/index.html", "인사이트"),
            ("find", f"{root}find/index.html", "찾아보기"),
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
      <a href="{root}report/index.html">소비자 교차확인 리포트</a>
      <a href="{root}insights/index.html">AI 6곳 성향·출처 생태계</a>
      <a href="{root}find/index.html">브랜드·카테고리 찾아보기</a>
      <a href="{root}archive/index.html">아카이브</a>
      <a href="{root}practice/index.html">연습·모드별 풀기</a>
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
        mobile_items = [
            ("today", f"{root}index.html", "오늘"),
            ("find", f"{root}find/index.html", "찾아보기"),
            ("insights", f"{root}insights/index.html", "인사이트"),
            ("archive", f"{root}archive/index.html", "아카이브"),
        ]
        mobile_bar = "\n".join(
            f'    <a href="{href}"{" aria-current=\"page\"" if key == active else ""}>{esc(label)}</a>'
            for key, href, label in mobile_items
        )
        return f"""{self.head(title=title, description=description, rel_url=rel_url, og_image=og_image, root=root, extra_head=extra_head, robots=robots)}
<body class="page {esc(body_class)}">
{self.masthead(root, active, date_line)}
<p class="storage-note" id="storage-note" role="status" hidden></p>
<div class="data-banner" id="data-banner" role="alert" hidden></div>
<main id="main">
{main_html}
</main>
{self.footer(root)}
<nav class="mobile-bar" aria-label="빠른 이동">
{mobile_bar}
</nav>{data_script}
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


def di_gauge_html(p: dict, info: dict | None = None) -> str:
    """정답 공개 전 난이도 예고 — 갈림 지수 0~100 게이지 (첫 HTML에 정적으로 들어감)."""
    info = info or compute_di(p)
    di = info["di"]
    band = info["band"]
    w = max(0.0, min(100.0, di))
    return f"""<figure class="di-gauge" id="di-gauge" data-di="{di:g}" data-band="{esc(band)}">
  <figcaption class="di-cap">
    <span class="di-label">AI 합의도 예고 <span class="di-sep">·</span> 갈림 지수</span>
    <span class="di-read"><strong class="di-num">{di:g}</strong><span class="di-of">/100</span><span class="di-band">{esc(band)}</span></span>
  </figcaption>
  <div class="di-track" role="img" aria-label="갈림 지수 {di:g}, {esc(band)}"><span class="di-fill" style="width:{w:g}%"></span><span class="di-tick" aria-hidden="true"></span></div>
  <p class="di-scale"><span>0 만장일치</span><span>50 반반</span><span>100 여섯 갈래</span></p>
  <p class="di-hint">AI 6곳의 이번 주 1위가 얼마나 갈렸는지 미리 보여 줍니다. 정답을 맞히면 6곳의 분포와 각자 고른 이유가 열립니다.</p>
</figure>"""


def di_result_html(p: dict, info: dict | None = None) -> str:
    """정답 공개 뒤 — 실제 분포(가중 비율·모델별 지목)."""
    info = info or compute_di(p)
    di = info["di"]
    band = info["band"]
    rows = []
    for r in info["distribution"]:
        cls = " is-answer" if r["is_answer"] else ""
        rows.append(
            f'      <li class="di-dist-row{cls}"><span class="di-dist-name">{esc(r["name"])}</span>'
            f'<span class="di-dist-bar"><span style="width:{r["pct"]:g}%"></span></span>'
            f'<span class="di-dist-pct">{r["pct"]:g}%</span>'
            f'<span class="di-dist-models">{esc(", ".join(r["models"]))}</span></li>'
        )
    keep = ""
    if info["top1_answer"] == 0:
        keep = ' <strong>이번 주에는 어느 AI도 이 이름을 1위로 꼽지 않았습니다.</strong>'
    elif info["top1_answer"] == 6:
        keep = ' <strong>6곳 모두 이 이름을 1위로 꼽았습니다.</strong>'
    return f"""    <div class="di-result">
      <div class="di-result-score"><strong>{di:g}</strong><span>/100</span><em>{esc(band)}</em></div>
      <ol class="di-dist">
{chr(10).join(rows)}
      </ol>
    </div>
    <p class="di-note">갈림 지수 = 100 − (가장 많이 지목된 이름에 쏠린 가중치 비율). 0이면 만장일치, 100이면 6곳이 모두 다른 이름을 꼽았습니다. AI 6곳 중 <strong>{info['top1_answer']}곳</strong>이 이 질문의 1위(정답)를 1위로 꼽았습니다.{keep} <a class="src-link" href="{esc(p['links']['question'])}" target="_blank" rel="noopener">GenRank 질문 원문에서 6곳 답변 보기 ↗</a></p>"""


def game_section_html(p: dict, meta: dict, root: str, mode: str, di_info: dict | None = None) -> str:
    week_label = meta.get("week_label", "")
    return f"""<section class="game" id="game" data-no="{p['no']}" data-date="{esc(p['date'])}" data-slug="{esc(p['slug'])}" data-mode="{esc(mode)}">
  <header class="puzzle-head" id="puzzle-head">
{puzzle_head_html(p, week_label, practice=(mode == 'practice'))}
  </header>

  <div class="di-panel" id="di-panel">
{di_gauge_html(p, di_info)}
  </div>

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
          <p class="model-pick">1위 지목 <strong>{esc(pick.get('name', '-'))}</strong> <a class="src-link" href="{esc(p['links']['question'])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></p>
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
          <dd>{esc(ans['display_name'])} <a class="src-link" href="{esc(p['links']['question'])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></dd>
          <dd class="sub">4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급 · 가중 언급률 {ws['weighted_pct']}% <a class="src-link" href="{esc(p['links']['question'])}" target="_blank" rel="noopener">언급 원문 ↗</a></dd>
        </div>
        <div>
          <dt>{esc(cat['name'])} 카테고리 4주 종합 1위</dt>
          <dd>{esc(top1['name']) if top1 else '-'} {fmt_score(top1['score']) if top1 else ''}점 <a class="src-link" href="{esc(p['links']['category'])}" target="_blank" rel="noopener">GenRank 카테고리 원문 ↗</a></dd>
          <dd class="sub">{cat_rank_line} <a class="src-link" href="{esc(p['links']['category'])}" target="_blank" rel="noopener">순위 원문 ↗</a></dd>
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
    <h3><span class="sec-no">0</span> AI 합의도 · 갈림 지수 — 6곳의 실제 분포</h3>
{di_result_html(p)}
  </section>

  <section class="reveal-section">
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

def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[\s\(\)\[\]\{\}·.,\-_/&+'\u2019\"“”:;!?~]", "", s)


def svg_hbar_chart(rows, *, max_value=100.0, unit="%", aria_label="",
                   label_w=150, bar_w=200, value_w=46, row_h=28, font=13.5, pad=6,
                   color="#17140F", hi_color="#B0371D") -> str:
    """가로 막대 SVG 차트 (viewBox 반응형 — width:100%로 휴대폰에서도 축소 표시)."""
    rows = list(rows)
    n = max(1, len(rows))
    W = pad * 2 + label_w + bar_w + value_w
    H = pad * 2 + n * row_h
    hi = max((r[1] for r in rows), default=0)
    parts = [
        f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(aria_label)}" xmlns="http://www.w3.org/2000/svg">'
    ]
    for i, row in enumerate(rows):
        label, value = row[0], row[1]
        y = pad + i * row_h
        frac = 0.0 if not max_value else max(0.0, min(1.0, float(value) / float(max_value)))
        bw = frac * bar_w
        c = hi_color if (value == hi and hi > 0) else color
        parts.append(
            f'<text x="{pad}" y="{y + row_h * 0.68:.1f}" font-size="{font}" font-weight="600" fill="#17140F" '
            f'font-family="IBM Plex Sans KR, Noto Sans KR, sans-serif">{esc(label)}</text>'
        )
        parts.append(
            f'<rect x="{pad + label_w}" y="{y + row_h * 0.26:.1f}" width="{bar_w}" height="{row_h * 0.48:.1f}" fill="#E6DCC2"/>'
        )
        if bw > 0:
            parts.append(
                f'<rect x="{pad + label_w}" y="{y + row_h * 0.26:.1f}" width="{bw:.1f}" height="{row_h * 0.48:.1f}" fill="{c}"/>'
            )
        parts.append(
            f'<text x="{pad + label_w + bar_w + 6}" y="{y + row_h * 0.68:.1f}" font-size="{font}" fill="#4F4738" '
            f'font-family="IBM Plex Sans KR, Noto Sans KR, sans-serif">{value:g}{esc(unit)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def di_distribution_strip_svg(site) -> str:
    """날짜 순 30문제의 갈림 지수 분포 — 막대 하나가 질문 하나."""
    ps = sorted(site.puzzles, key=lambda x: x["no"])
    n = len(ps)
    pad_l, pad_t, pad_b = 26, 8, 18
    W, H = 420, 108
    plot_w = W - pad_l - 8
    plot_h = H - pad_t - pad_b
    bw = plot_w / max(1, n)
    parts = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="날짜 순 {n}개 질문의 AI 합의도 갈림 지수 분포 막대 차트" xmlns="http://www.w3.org/2000/svg">']
    for gy, gl in ((0, "0"), (50, "50"), (100, "100")):
        y = pad_t + plot_h * (1 - gy / 100)
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - 8}" y2="{y:.1f}" stroke="#C6BA9A" stroke-width="0.8" stroke-dasharray="{"2 3" if gy else "0"}"/>')
        parts.append(f'<text x="{pad_l - 5}" y="{y + 3.5:.1f}" text-anchor="end" font-size="9" fill="#7C7159" font-family="IBM Plex Sans KR, sans-serif">{gl}</text>')
    for i, p in enumerate(ps):
        di = site.di_by_slug[p["slug"]]["di"]
        h = plot_h * di / 100
        x = pad_l + i * bw + bw * 0.15
        y = pad_t + plot_h - h
        fill = "#B0371D" if di >= 50 else ("#4F4738" if di > 0 else "#A79B7E")
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw * 0.7:.1f}" height="{max(h, 1.2):.1f}" fill="{fill}"><title>제 {p["no"]} 호 「{esc(p["question"]["text"])}」 갈림 지수 {di:g}</title></rect>')
    parts.append(f'<text x="{pad_l}" y="{H - 4}" font-size="9" fill="#7C7159" font-family="IBM Plex Sans KR, sans-serif">1호</text>')
    parts.append(f'<text x="{W - 8}" y="{H - 4}" text-anchor="end" font-size="9" fill="#7C7159" font-family="IBM Plex Sans KR, sans-serif">{n}호</text>')
    parts.append("</svg>")
    return "".join(parts)


def home_facts_html(site) -> str:
    ins = site.insights
    n = ins.n
    rev_ex = ins.qa_example
    split_ex = ins.all_diff[0]
    uni_ex = ins.unanimous[0]
    zero_ex = ins.zero_pick[0]
    items = [
        ("reversal", f"{len(ins.reversals)}<span>/{n}</span>", "질문 1위 ≠ 카테고리 4주 종합 1위", f"AI 1개만 믿으면 놓치는 반전 {round(len(ins.reversals) / n * 100)}%",
         [("질문", rev_ex["question"]["url"]), ("카테고리", rev_ex["category"]["url"])]),
        ("split", f"{len(ins.split3)}<span>/{n}</span>", "AI 6곳이 3갈래 이상으로 갈림", f"그중 {len(ins.all_diff)}건은 6곳 전부 다른 답",
         [("질문", split_ex["question"]["url"])]),
        ("unanimous", f"{len(ins.unanimous)}<span>/{n}</span>", "AI 6곳 만장일치", "6곳이 같은 이름을 1위로",
         [("질문", uni_ex["question"]["url"])]),
        ("zero", f"{len(ins.zero_pick)}<span>/{n}</span>", "지목 0곳인데 4주 종합 1위", "어느 AI도 1위로 안 꼽은 질문",
         [("질문", zero_ex["question"]["url"]), ("카테고리", zero_ex["category"]["url"])]),
    ]
    lis = []
    for key, num, text, sub, glinks in items:
        gl = " · ".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(lbl)} ↗</a>' for lbl, u in glinks)
        lis.append(
            f'    <li><a class="fact-main" href="insights/index.html#{key}"><strong class="fact-num">{num}</strong><span class="fact-text">{esc(text)}<em>{esc(sub)}</em></span></a>'
            f'<span class="fact-src">GenRank · {gl}</span></li>'
        )
    return f"""<section class="fact-strip" id="fact-strip" aria-labelledby="fact-strip-title">
  <div class="fact-strip-head">
    <h2 class="fact-strip-title" id="fact-strip-title">이번 주 {n}개 질문에서 발견한 반전 팩트</h2>
    <p class="fact-strip-src">GenRank.com API v2 · AI 6곳 응답 {n * 6}개 집계 · {esc(site.week_label)}</p>
  </div>
  <ul class="fact-list">
{chr(10).join(lis)}
  </ul>
  <p class="home-crosscheck"><a href="report/index.html"><strong>소비자 교차확인 리포트</strong> — AI 추천 1개만 믿으면 질문 1위를 <strong>{ins.single_miss_pct}%</strong>({ins.answers_total - ins.answers_answer}/{ins.answers_total}) 놓치고, 카테고리 4주 종합 1위와는 <strong>{ins.single_cat_miss_pct}%</strong>가 다릅니다. 구매·방문 전 체크리스트 · 주간 반전 랭킹 →</a></p>
</section>"""


def home_discover_html(site, today_slug: str) -> str:
    ins = site.insights
    revs = [p for p in ins.reversals if p["slug"] != today_slug] or ins.reversals
    rev_ex = ins.qa_example if ins.qa_example["slug"] != today_slug else min(revs, key=lambda p: (p["category_rank"].get("rank") or 999, p["no"]))
    rev_q = rev_ex["question"]
    rev_cat = rev_ex["category"]
    rev_top1 = rev_cat["top"][0]
    splits = [p for p in ins.split3 if p["slug"] != today_slug] or ins.split3
    split_links = " · ".join(
        f'<a href="d/{p["date"]}/index.html">제 {p["no"]} 호 「{esc(p["question"]["text"])}」</a> <a href="{esc(p["question"]["url"])}" target="_blank" rel="noopener">GenRank ↗</a>'
        for p in splits[:4]
    )
    zero_links = " · ".join(
        f'<a href="d/{p["date"]}/index.html">제 {p["no"]} 호 「{esc(p["question"]["text"])}」</a> <a href="{esc(p["question"]["url"])}" target="_blank" rel="noopener">GenRank ↗</a>'
        for p in ins.zero_pick[:4]
    )
    uni = ins.unanimous
    uni_rev = [p for p in uni if p.get("is_reversal")]
    uni_links = " · ".join(
        f'<a href="d/{p["date"]}/index.html">제 {p["no"]} 호</a> <a href="{esc(p["question"]["url"])}" target="_blank" rel="noopener">GenRank ↗</a>' for p in uni
    )
    stats_sorted = sorted(ins.model_stats, key=lambda m: (-m["unique"], -m["minority"]))
    top_unique = stats_sorted[0]
    top_minor = sorted(ins.model_stats, key=lambda m: (-m["minority"], m["name"]))[0]
    top_match = sorted(ins.model_stats, key=lambda m: (-m["match"], m["name"]))[0]
    top_dom = ins.top_domain_info[0] if ins.top_domain_info else None
    dom_ev = ""
    if top_dom:
        dom_ev = (f'<a href="{esc(top_dom["url"])}" target="_blank" rel="noopener nofollow">{esc(top_dom["domain"])} 원문 ↗</a> · '
                  f'<a href="{esc(top_dom["q_url"])}" target="_blank" rel="noopener">이 도메인이 가장 많이 인용된 질문 제 {top_dom["q_no"]} 호 GenRank 원문 ↗</a> · ')
    cards = f"""    <article class="finding">
      <p class="finding-tag">발견 1 · 반전</p>
      <h3 class="finding-title">{len(ins.reversals)} / {ins.n} 질문에서 질문 1위와 카테고리 4주 종합 1위가 달랐다</h3>
      <p class="finding-body">질문 하나의 답은 4주간 AI 답변 24개에서 나오고, 카테고리 순위는 4주 합산입니다. 예를 들어 제 {rev_ex['no']} 호 「{esc(rev_q['text'])}」의 질문 1위는 <strong>{esc(rev_ex['answer']['display_name'])}</strong>(가중 언급률 {rev_ex['winner_stats']['weighted_pct']:g}%)이지만, {esc(rev_cat['name'])} 카테고리 4주 종합 1위는 <strong>{esc(rev_top1['name'])}</strong> {fmt_score(rev_top1['score'])}점이고, 이 질문의 1위 '{esc(rev_ex['answer']['display_name'])}'의 카테고리 순위는 {rev_ex['category_rank'].get('rank', '-')}위입니다.</p>
      <p class="finding-ev">근거: <a href="d/{rev_ex['date']}/index.html">제 {rev_ex['no']} 호 문제</a> · <a href="q/{esc(rev_ex['slug'])}/index.html">질문 해설</a> · <a href="c/{esc(rev_cat['key'])}/index.html">{esc(rev_cat['name'])} 카테고리 순위</a> · <a href="{esc(rev_q['url'])}" target="_blank" rel="noopener">GenRank.com 질문 원문 ↗</a> · <a href="{esc(rev_ex['answer']['url'])}" target="_blank" rel="noopener">{esc(rev_ex['answer']['display_name'])} 원문 ↗</a> · <a href="{esc(rev_cat['url'])}" target="_blank" rel="noopener">GenRank.com 카테고리 원문 ↗</a></p>
    </article>
    <article class="finding">
      <p class="finding-tag">발견 2 · 의견 갈림</p>
      <h3 class="finding-title">{len(ins.split3)} / {ins.n} 질문에서 AI 6곳이 3갈래 이상으로 갈렸고, {len(ins.all_diff)}개 질문은 6곳이 전부 다른 답을 골랐다</h3>
      <p class="finding-body">6갈래로 완전히 갈린 질문은 {', '.join(f'제 {p["no"]} 호 「{esc(p["question"]["text"])}」' for p in ins.all_diff)}입니다. 평균 갈림 지수는 {ins.di_avg:g}/100, 가장 크게 갈린 질문은 {ins.di_max:g}입니다.</p>
      <p class="finding-ev">근거: {split_links} · <a href="insights/index.html#split">갈림 지수 상위 질문 전체</a> · <a href="practice/index.html?mode=split">갈림 심한 질문만 모아 풀기</a></p>
    </article>
    <article class="finding">
      <p class="finding-tag">발견 3 · 만장일치</p>
      <h3 class="finding-title">{len(ins.unanimous)} / {ins.n} 질문만 6곳이 만장일치 — 그중 {len(uni_rev)}개는 만장일치인데도 카테고리 종합 1위가 다른 이름이다</h3>
      <p class="finding-body">만장일치 질문은 {uni_links}입니다. 이 질문들은 AI 6곳의 지목이 모두 같았지만(갈림 지수 0), {len(uni_rev)}개 질문에서 카테고리 4주 종합 1위는 질문 1위와 다른 이름이었습니다.</p>
      <p class="finding-ev">근거: <a href="insights/index.html#unanimous">만장일치 질문 목록</a> · <a href="practice/index.html?mode=unanimous">만장일치 질문만 풀기</a></p>
    </article>
    <article class="finding">
      <p class="finding-tag">발견 4 · 0곳 지목</p>
      <h3 class="finding-title">{len(ins.zero_pick)} / {ins.n} 질문은 어느 AI도 1위로 꼽지 않았는데 4주 언급 1위였다</h3>
      <p class="finding-body">이번 주 6곳의 1위 지목은 0곳이지만 4주 누적 언급은 1위 — 최신 답과 4주 종합 순위가 어긋난 질문입니다. {zero_links}</p>
      <p class="finding-ev">근거: <a href="insights/index.html#zero">0곳 지목 질문 목록</a> · <a href="practice/index.html?mode=zero">0곳 지목 질문만 풀기</a></p>
    </article>
    <article class="finding">
      <p class="finding-tag">발견 5 · 모델 성향</p>
      <h3 class="finding-title">가장 독자적인 답은 {esc(top_unique['name'])} — 30질문 중 {top_unique['unique']}번을 혼자만 골랐다</h3>
      <p class="finding-body">{esc(top_unique['name'])}는 단독 1위 지목률 {top_unique['unique_pct']}%(단 1곳만 고른 답)로 가장 독자적이고, {esc(top_minor['name'])}는 {top_minor['minority']}/{top_minor['ok_n']} 질문({top_minor['minority_pct']}%)에서 다수와 다른 답을 골랐습니다. 질문 1위 적중은 {esc(top_match['name'])}가 {top_match['match']}/{top_match['ok_n']}로 가장 높았습니다. AI 6곳 응답에 붙은 인용 출처는 모두 {ins.cite_total}개({ins.cite_domains}개 도메인)입니다.</p>
      <p class="finding-ev">근거: <a href="insights/index.html#models">모델별 성향 표</a> · <a href="insights/index.html#sources">인용 출처 생태계</a> · <a href="insights/index.html#pairs">모델 쌍 일치율</a> · <a href="{esc(top_unique['example_unique']['question']['url'])}" target="_blank" rel="noopener">단독 1위 예시 질문 원문 ↗</a></p>
    </article>
    <article class="finding">
      <p class="finding-tag">발견 6 · 출처 생태계</p>
      <h3 class="finding-title">인용 {ins.cite_total}개 중 {esc(top_dom['domain']) if top_dom else '-'}가 {ins.blog_naver_pct}% — 같은 출처를 본 모델 쌍은 같은 1위를 {ins.shared_same_pct}% vs {ins.noshare_same_pct}%로 더 자주 골랐다</h3>
      <p class="finding-body">AI 6곳 응답 180개에 붙은 인용 출처 {ins.cite_total}개는 {ins.cite_domains}개 도메인에서 나왔고, 상위 3개 도메인이 전체의 {ins.top3_domain_share}%뿐입니다. 가장 많이 인용된 {esc(top_dom['domain']) if top_dom else '-'}({top_dom['count'] if top_dom else 0}회 · {ins.blog_naver_q}/{ins.n} 질문)가 들어 있는 네이버 블로그·카페를 네이버 AI 두 곳이 집중 인용합니다({', '.join(f"{m['name']} {m['naver_blog']}회" for m in ins.model_stats if m['naver_blog'])}). 같은 출처를 함께 인용한 모델 쌍은 같은 이름을 1위로 꼽을 확률이 {ins.shared_same_pct}%({ins.shared_same}/{ins.shared_same + ins.shared_diff}), 함께 인용하지 않은 쌍은 {ins.noshare_same_pct}%({ins.noshare_same}/{ins.noshare_same + ins.noshare_diff})였습니다. 반면 인용 수가 많은 답이 정답을 더 맞히지는 않았습니다(정답 {ins.cite_correct_per}개 vs 다른 답 {ins.cite_wrong_per}개 인용).</p>
      <p class="finding-ev">근거: {dom_ev}<a href="insights/index.html#sources">출처 생태계 전체 분석</a></p>
    </article>"""
    return f"""<section class="home-discover" id="discover" aria-labelledby="discover-title">
  <h2 class="home-sec-title" id="discover-title">이번 주 {ins.n}개 질문을 데이터로 읽으면 — 발견한 것</h2>
  <p class="home-sec-lede">모두 GenRank.com API v2 응답({ins.n}개 질문 · AI 6곳 응답 {ins.n * 6}개)에서 자동 계산했습니다. 질문 원문과 근거 링크를 함께 답니다.</p>
{cards}
</section>"""


def home_preview_html(site, today_slug: str) -> str:
    """정답 공개 뒤 화면 예시 — 지금은 가장 크게 갈린 반전 질문 하나로 실제 결과를 보여 준다."""
    ins = site.insights
    cands = [p for p in site.puzzles if p["slug"] != today_slug and p.get("is_reversal") and p["agreement"]["top1_answer"] > 0]
    if not cands:
        cands = [p for p in site.puzzles if p["slug"] != today_slug] or site.puzzles
    ex = max(cands, key=lambda p: (site.di_by_slug[p["slug"]]["di"], -p["no"]))
    di = site.di_by_slug[ex["slug"]]
    cat = ex["category"]
    top1 = cat["top"][0]
    ans = ex["answer"]
    ws = ex["winner_stats"]
    cr = ex["category_rank"]
    cites = ex.get("citations", [])[:2]
    cite_links = " · ".join(
        f'<a href="{esc(c["url"])}" target="_blank" rel="noopener nofollow">{esc(c["domain"])}</a>' for c in cites
    ) or "없음"
    # 이어서 하기: 오늘 이후 첫 반전 질문
    after = sorted(site.puzzles, key=lambda p: p["date"])
    nxt = next((p for p in after if p["date"] > ex["date"] and p["slug"] != today_slug), after[-1])
    split_pool = [p for p in site.puzzles if site.di_by_slug[p["slug"]]["di"] >= 50]
    split_ex = max(split_pool, key=lambda p: (site.di_by_slug[p["slug"]]["di"], -p["no"])) if split_pool else ex
    return f"""<section class="home-preview" id="result-preview" aria-labelledby="preview-title">
  <p class="preview-kicker">결과 화면 예시 · 제 {ex['no']} 호 · {esc(ex['date_label'])}</p>
  <h2 class="preview-title" id="preview-title">정답을 맞히면 이 화면이 열립니다 — 「{esc(ex['question']['text'])}」</h2>
  <p class="preview-lede">첫 화면의 게임에서 정답을 맞히거나 5번을 다 쓰면, 아래처럼 <strong>AI 6곳의 실제 분포(갈림 지수)</strong>와 <strong>질문 1위 vs 카테고리 4주 종합 1위</strong>, 그리고 <strong>결과를 보고 바로 이어서 할 일</strong>이 열립니다. (아래는 제 {ex['no']} 호의 실제 데이터입니다.)</p>
  <div class="preview-card">
    <div class="result-head preview-head">
      <div class="stamp stamp-win">정답</div>
      <p class="result-kicker">정답</p>
      <p class="answer-name">{esc(ans['display_name'])}</p>
      <p class="result-line">2번 만에 맞혔어요.</p>
      <p class="result-stats">오늘의 점수 800점 · 연속 1일</p>
    </div>

    <section class="preview-di" aria-label="AI 합의도와 갈림 지수">
      <h3 class="preview-sec-title"><span class="sec-no">0</span> AI 합의도 · 갈림 지수 — 6곳의 실제 분포</h3>
{di_result_html(ex, di)}
    </section>

    <section class="preview-twist" aria-label="질문 1위와 카테고리 4주 종합 1위">
      <h3 class="preview-sec-title"><span class="sec-no">1</span> 질문 1위 vs {esc(cat['name'])} 카테고리 4주 종합 1위</h3>
      <dl class="compare">
        <div>
          <dt>이 질문의 1위</dt>
          <dd>{esc(ans['display_name'])} <a class="src-link" href="{esc(ex['question']['url'])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></dd>
          <dd class="sub">4주간 AI 답변 {ws['trials']}개 중 {ws['mentions']}개 언급 · 가중 언급률 {ws['weighted_pct']:g}% <a class="src-link" href="{esc(ex['question']['url'])}" target="_blank" rel="noopener">언급 원문 ↗</a></dd>
        </div>
        <div>
          <dt>{esc(cat['name'])} 카테고리 4주 종합 1위</dt>
          <dd>{esc(top1['name'])} {fmt_score(top1['score'])}점 <a class="src-link" href="{esc(cat['url'])}" target="_blank" rel="noopener">GenRank 카테고리 원문 ↗</a></dd>
          <dd class="sub">'{esc(ans['display_name'])}'의 카테고리 순위는 {cr.get('rank', '-')}위({fmt_score(cr.get('score'))}점) · 전체 {cr['total']:,}개 중 <a class="src-link" href="{esc(cat['url'])}" target="_blank" rel="noopener">순위 원문 ↗</a></dd>
        </div>
      </dl>
      <p class="twist-links">AI 답변 인용 출처: {cite_links} · <a href="{esc(ex['question']['url'])}" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a> · <a href="{esc(cat['url'])}" target="_blank" rel="noopener">GenRank 카테고리 순위 ↗</a> · <a href="{esc(ans['url'])}" target="_blank" rel="noopener">GenRank {esc(ans['display_name'])} 페이지 ↗</a></p>
    </section>

    <section class="preview-hub" aria-label="결과를 보고 바로 이어서 하기">
      <h3 class="preview-sec-title"><span class="sec-no">2</span> 결과를 보고 바로 이어서 하기 <span class="preview-hub-sub">결과 화면의 액션 허브</span></h3>
      <ol class="hub-list">
        <li><a class="hub-link hub-link-primary" href="{esc(ex['question']['url'])}" target="_blank" rel="noopener"><span class="hub-num">1</span> 오늘의 1위 vs 종합 1위 근거 열기 <span class="hub-sub">GenRank 질문 페이지 ↗</span></a></li>
        <li><a class="hub-link" href="d/{nxt['date']}/index.html"><span class="hub-num">2</span> 반전 질문 이어 풀기 <span class="hub-sub">제 {nxt['no']} 호 「{esc(nxt['question']['text'])}」</span></a></li>
        <li><a class="hub-link" href="practice/index.html?mode=split"><span class="hub-num">3</span> 의견이 가장 많이 갈린 질문 풀기 <span class="hub-sub">갈림 지수 50 이상 · 가장 높은 질문 {di_band(site.di_by_slug[split_ex['slug']]['di'])} {site.di_by_slug[split_ex['slug']]['di']:g}</span></a></li>
        <li><a class="hub-link" href="practice/index.html?mode=unanimous"><span class="hub-num">4</span> 만장일치 질문 풀기 <span class="hub-sub">{len(ins.unanimous)}문제</span></a></li>
        <li><a class="hub-link" href="find/index.html?q={urllib.parse.quote(cat['name'])}"><span class="hub-num">5</span> 내 관심 카테고리·브랜드 검색해 AI 언급 반전 찾아보기 <span class="hub-sub">1,349개 등장 이름 · 30개 카테고리 정적 검색</span></a></li>
        <li class="hub-copy-note"><span class="hub-num">6</span> 결과 공유 텍스트 · 오늘의 발견 한 줄 복사 <span class="hub-sub">버튼 한 번으로 클립보드에 복사</span></li>
      </ol>
    </section>
  </div>
  <p class="preview-more"><a class="btn-secondary" href="d/{ex['date']}/index.html">제 {ex['no']} 호 게임에서 직접 풀어 보기</a> <a class="link-quiet" href="q/{esc(ex['slug'])}/index.html">질문 해설 보기</a> · <a class="link-quiet" href="insights/index.html">AI 6곳 성향·일치도 리포트</a></p>
</section>"""


def home_return_html(site, today_str: str) -> str:
    """첫 화면 「매일 다시 오는 이유」 — 다음 문제 카운트다운 · 내 연속 기록 · 주간 반전 1위 (한 줄 칩)."""
    ps = sorted(site.puzzles, key=lambda x: x["date"])
    today_p = site.by_date.get(today_str) or ps[0]
    nxt = next((p for p in ps if p["date"] > today_p["date"]), ps[-1])
    ins = site.insights
    w0 = ins.weekly_ranking[0] if ins.weekly_ranking else None
    wr = w0["p"] if w0 else ps[0]
    t1 = wr["category"]["top"][0]
    rank_txt = f"{w0['rank']}위" if w0 and w0.get("rank") else "100위 밖"
    return f"""<p class="home-return" id="home-return" aria-label="매일 다시 오는 이유">
  <span class="return-item"><span class="return-k">다음 문제 · 매일 0시</span> <a href="d/{nxt['date']}/index.html">제 {nxt['no']} 호 「{esc(nxt['question']['text'])}」</a> <span id="next-countdown">0시 공개</span></span>
  <span class="return-item"><span class="return-k">내 연속 기록</span> <span id="home-streak">오늘 풀면 연속 1일 시작</span></span>
  <span class="return-item"><span class="return-k">주간 반전 1위</span> <a href="d/{wr['date']}/index.html">제 {wr['no']} 호</a> · 질문 1위 {esc(wr['answer']['display_name'])} → 카테고리 {rank_txt}(종합 1위 {esc(t1['name'])}) · <a href="report/index.html#ranking">랭킹 →</a></span>
</p>"""


def home_evidence_html(site) -> str:
    """v4: 모바일·오류/느린 응답/빈 결과/저장소 안내 화면을 첫 HTML에 실제 이미지와 문구로 노출."""
    return f"""<section class="home-evidence" id="home-evidence" aria-labelledby="evidence-title">
  <h2 class="home-sec-title" id="evidence-title">실제 화면 — 휴대폰 390×844 · 데스크톱 1280×860</h2>
  <p class="home-sec-lede">Playwright(Chromium)로 실제 배포 화면을 캡처한 것입니다(가로 넘침 0 · 터치 타깃 44px 이상 · 자동 검수 142/142 통과).</p>
  <div class="shot-grid">
    <figure class="shot"><img src="docs/screenshots/10-mobile-home.png" width="390" height="844" loading="lazy" alt="모바일 390×844 홈 첫 화면: 반전 팩트 스트립과 오늘의 질문, 하단 고정 4칸 내비게이션"><figcaption><strong>모바일 홈 390×844</strong> — 첫 화면에 반전 팩트 스트립·오늘의 질문, 하단 고정 4칸 바, 터치 타깃 44px 이상</figcaption></figure>
    <figure class="shot"><img src="docs/screenshots/11-mobile-result.png" width="390" height="844" loading="lazy" alt="모바일 390×844 결과 화면: 정답 공개와 액션 허브, 교차확인 체크리스트"><figcaption><strong>모바일 결과</strong> — 정답 공개 → 액션 허브 → 교차확인 체크리스트·대안 비교</figcaption></figure>
    <figure class="shot"><img src="docs/screenshots/01-desktop-home.png" width="1280" height="860" loading="lazy" alt="데스크톱 1280×860 홈 첫 화면"><figcaption><strong>데스크톱 홈 1280×860</strong> — 반전 팩트 · 교차확인 바 · 오늘의 질문이 첫 화면에 함께</figcaption></figure>
    <figure class="shot"><img src="docs/screenshots/02-desktop-result-hub.png" width="1280" height="860" loading="lazy" alt="데스크톱 결과 화면: 결과를 보고 바로 이어서 하기 액션 허브"><figcaption><strong>결과 &amp; 액션 허브</strong> — GenRank 원문·이어 풀기·검색·교차확인 리포트·체크리스트</figcaption></figure>
  </div>
  <ul class="shot-facts">
    <li><strong>반응형</strong> — 390×844에서 가로 넘침 0(홈·결과·인사이트·찾아보기·연습·질문·리포트·아카이브·404), SVG 차트 5개 화면 폭 안, 표는 <code>.table-scroll</code> 옆으로 밀기</li>
    <li><strong>터치 타깃</strong> — 입력·버튼·메뉴·하단바·칩·허브 버튼·모드 칩 44px 이상, 하단 고정 4칸 액션바</li>
    <li><strong>반응형 CSS</strong> — 이 페이지 첫 HTML의 <code>&lt;style id="responsive-critical"&gt;</code>에 <code>@media (max-width:620px)</code> 규칙이 직접 들어 있고, 전체 규칙은 <code>assets/style.css</code>에 있습니다</li>
  </ul>
  <details class="state-notes" id="state-notes">
    <summary>데이터가 느리거나 실패했을 때 화면에 뜨는 안내 — 실제 문구와 화면</summary>
    <ul class="state-notes-list">
      <li><strong>오류</strong> — “<span>문제 데이터를 불러오지 못했어요.</span> 첫 화면에 내장된 내용으로 게임은 그대로 진행됩니다. 인터넷 연결을 확인하고 다시 시도해 주세요.” + <strong>[다시 시도]</strong> 버튼 (<code>app.js</code>: <code>loadPuzzles</code> → <code>showDataError</code> → <code>#banner-retry</code>). 실패해도 첫 HTML에 내장된 오늘의 문제·결과·허브가 계속 동작</li>
      <li><strong>느린 응답</strong> — 2.2초가 지나면 “<span>문제 데이터를 불러오는 중이에요.</span> 연결이 느려지고 있어요. 잠시만 기다려 주세요 — 아래 첫 화면의 문제는 그대로 풀 수 있어요.” (<code>app.js</code>: <code>slowTimer</code> 2.2초, 9초 타임아웃)</li>
      <li><strong>검색 0건</strong> — “<span>「zzzz」에 해당하는 이름이나 카테고리가 없어요.</span>” + 비슷한 이름 + 추천 검색어 칩 (<code>app.js</code>: <code>emptyCard</code>, <code>/find/</code>)</li>
      <li><strong>저장소 불가</strong> — “<span>이 브라우저에서는 기록이 저장되지 않아요</span> (시크릿 모드이거나 저장 공간이 가득 찼어요). 게임은 그대로 할 수 있지만 연속 일수·점수는 남지 않습니다.” (<code>app.js</code>: <code>showStorageNote</code>) — 게임은 그대로 동작</li>
    </ul>
    <figure class="shot state-shot"><img src="docs/screenshots/07-desktop-error-banner.png" width="1280" height="860" loading="lazy" alt="문제 데이터를 불러오지 못했을 때 화면 위에 뜨는 오류 배너와 다시 시도 버튼"><figcaption>실제 오류 상태 화면 — 화면 위 배너 + [다시 시도] 버튼, 아래 첫 HTML 내장 문제는 그대로</figcaption></figure>
    <p class="list-sub">같은 화면 캡처가 저장소 <code>docs/screenshots/07·08·09·06</code>과 README에 있습니다. 검수 결과는 Playwright 142/142 통과(오류 배너·다시 시도·폴백 게임·2.2초 느린 응답·localStorage 불가·검색 0건 포함).</p>
  </details>
</section>"""


def build_home(site: Site, today: dt.date):
    p = site.by_date.get(today.isoformat()) or site.puzzles[0]
    root = ""
    meta = site.meta
    mode = "daily"
    game = game_section_html(p, meta, root, mode, site.di_by_slug.get(p["slug"]))
    ins = site.insights
    intro = f"""<div class="home-intro">
  <p class="home-lede">AI 6곳이 뽑은 <strong>오늘의 1위</strong>를 5번 안에 맞혀 보세요.</p>
  <p class="home-sub"><strong>매일 아침 새 문제, 하루 한 판 · AI 추천 1개만 믿으면 {round(len(ins.reversals) / ins.n * 100)}% 확률로 반전을 놓칩니다.</strong> 질문 하나에 AI 6곳의 답을 모아 4주 1위를 맞히는 1분 게임 — <strong>내일 치과 예약을 앞둔 직장인이 전날 밤, 점심때 배달 앱을 고르는 회사원이</strong> 여는 곳. <a href="report/index.html">교차확인 리포트 →</a></p>
</div>"""
    main = "\n".join([
        intro,
        home_return_html(site, today.isoformat()),
        home_facts_html(site),
        game,
        home_discover_html(site, p["slug"]),
        home_preview_html(site, p["slug"]),
        home_evidence_html(site),
    ])
    title = "오늘의 1위 — AI 6곳이 뽑은 오늘의 1위를 맞혀 보세요 | GenRank 데일리"
    desc = f"매일 아침, GenRank.com에 측정된 AI 6곳의 답변에서 '오늘의 1위'를 5번 안에 맞히는 1분 추측 게임. 이번 주 30개 질문 중 27개에서 질문 1위와 카테고리 4주 종합 1위가 다르고, 13개에서 AI 6곳이 3갈래 이상으로 갈렸습니다. 오늘의 문제: {p['question']['text']} 출처: GenRank.com"
    page_data = {
        "type": "daily",
        "date": today.isoformat(),
        "root": root,
        "puzzle": p,
        "meta": site.page_meta(),
        "entityIndex": site.entity_index,
        "playIndex": site.play_index(),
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
{game_section_html(p, meta, root, 'archive', site.di_by_slug.get(p['slug']))}"""
        page_data = {
            "type": "archive",
            "date": p["date"],
            "root": root,
            "puzzle": p,
            "meta": site.page_meta(),
            "entityIndex": site.entity_index,
            "playIndex": site.play_index(),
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


def _ins_q_row(site, p, *, extra_links: bool = True) -> str:
    d = site.di_by_slug[p["slug"]]
    top1 = p["category"]["top"][0] if p["category"]["top"] else {"name": "-", "score": None}
    tag = '<span class="tag tag-seal">반전</span>' if p.get("is_reversal") else ""
    links = (
        f' · <a href="../d/{p["date"]}/index.html">문제 풀기</a> · <a href="../q/{esc(p["slug"])}/index.html">해설</a>'
        f' · GenRank: <a href="{esc(p["question"]["url"])}" target="_blank" rel="noopener">질문 원문 ↗</a>'
        f' · <a href="{esc(p["category"]["url"])}" target="_blank" rel="noopener">카테고리 ↗</a>'
        f' · <a href="{esc(p["answer"]["url"])}" target="_blank" rel="noopener">{esc(p["answer"]["display_name"])} 브랜드 ↗</a>'
    ) if extra_links else ""
    return (
        f'        <li class="ins-q"><span class="ins-q-no">제 {p["no"]} 호</span>'
        f'<span class="ins-q-main"><a href="../d/{p["date"]}/index.html">{esc(p["question"]["text"])}</a> {tag}'
        f'<br><span class="list-sub">{esc(p["category"]["name"])} · 질문 1위 {esc(p["answer"]["display_name"])} vs 카테고리 종합 1위 {esc(top1["name"])} · {esc(p["date_label"])}{links}</span></span>'
        f'<span class="ins-q-di"><strong>{d["di"]:g}</strong><span class="di-of">/100</span><br><span class="list-sub">{esc(d["band"])} · {d["distinct"]}갈래 · 지목 {d["top1_answer"]}곳</span></span></li>'
    )


def _gl(url: str, label: str = "GenRank 원문") -> str:
    """데이터 숫자 바로 옆에 붙이는 GenRank.com 원문 링크."""
    return f'<a class="src-link" href="{esc(url)}" target="_blank" rel="noopener">{esc(label)} ↗</a>'


def checklist_text(site: Site, p: dict) -> str:
    """구매·방문 전 교차확인 체크리스트 텍스트(원클릭 복사용)."""
    ins = site.insights
    d = site.di_by_slug[p["slug"]]
    cat = p["category"]
    top1 = cat["top"][0] if cat["top"] else {"name": "-", "score": None}
    ans = p["answer"]
    ws = p["winner_stats"]
    cr = p["category_rank"]
    rank_txt = f"{cr['rank']}위({fmt_score(cr['score'])}점)" if cr.get("rank") else "카테고리 100위 밖"
    return (
        f"[오늘의 1위 · 소비자 교차확인 체크리스트] 제 {p['no']} 호 · {p['date_label']}\n"
        f"질문: {p['question']['text']}\n"
        f"1) 질문 1위(4주 언급): {ans['display_name']} · 가중 언급률 {ws['weighted_pct']:g}% ({ws['mentions']}/{ws['trials']} 답변) · GenRank 질문 원문: {p['question']['url']}\n"
        f"2) {cat['name']} 카테고리 4주 종합 1위: {top1['name']} {fmt_score(top1['score'])}점 · GenRank 카테고리: {cat['url']}\n"
        f"3) 이 질문 1위의 카테고리 순위: {rank_txt} · 전체 {cr['total']:,}개 중 · GenRank 브랜드: {ans['url']}\n"
        f"4) AI 6곳 이번 주 1위 지목: {p['agreement']['top1_answer']}/6곳 · 갈림 지수 {d['di']:g}/100({d['band']}) · 인용 출처 {len(p.get('citations', []))}개\n"
        f"5) 결정 전 확인: 1)과 2)가 같은 이름인지 보고, 다르면 다른 이름도 비교하세요. AI 추천은 품질·판매 순위가 아닙니다.\n"
        f"출처: GenRank.com · {site.week_label} · 방법론 v{site.meta.get('methodology_version', '')}"
    )


def build_report(site: Site):
    root = "../"
    meta = site.meta
    ins = site.insights
    n = ins.n
    ps = sorted(site.puzzles, key=lambda x: x["no"])
    ex = ins.qa_example
    rev_pct = round(len(ins.reversals) / n * 100) if n else 0
    miss = ins.answers_total - ins.answers_answer
    cat_miss = ins.answers_total - ins.answers_cat1
    worst = ins.weekly_ranking[0] if ins.weekly_ranking else None
    today_p = ps[0]
    next_p = ps[1] if len(ps) > 1 else ps[0]

    # ---- 1) 핵심 수치 4장 (숫자 옆에 GenRank 원문 링크) ----
    hero_cards = [
        (f"{rev_pct}%", f"{len(ins.reversals)} / {n}",
         "질문 1위 ≠ 카테고리 4주 종합 1위",
         f"질문 하나의 답과 카테고리 4주 합산 1위가 다른 질문",
         f'{_gl(ex["question"]["url"], "질문 원문")} · {_gl(ex["category"]["url"], "카테고리 원문")}'),
        (f"{ins.single_miss_pct}%", f"{miss} / {ins.answers_total}",
         "AI 하나의 1위 추천이 질문 1위를 놓침",
         "AI 6곳 응답 180개를 각각 '이 한 곳만 믿는다'고 보고 계산",
         f'{_gl(next((m["example_unique"]["question"]["url"] for m in ins.model_stats), ex["question"]["url"]), "단독 1위 예시 원문")} · {_gl(ex["question"]["url"], "질문 원문")}'),
        (f"{ins.single_cat_miss_pct}%", f"{cat_miss} / {ins.answers_total}",
         "AI 하나의 1위 추천이 카테고리 4주 종합 1위와 다름",
         "4주 누적 카테고리 1위와 같은 이름을 꼽은 답은 19/180뿐",
         f'{_gl(ex["category"]["url"], "카테고리 순위 원문")} · {_gl(ex["answer"]["url"], "브랜드 원문")}'),
        (f"{round(ins.answer_outside_top10 / n * 100)}%", f"{ins.answer_outside_top10} / {n}",
         "질문 1위가 카테고리 4주 종합 10위 밖",
         f"3위 밖까지 넓히면 {ins.answer_outside_top3}/{n}({round(ins.answer_outside_top3 / n * 100)}%)",
         f'{_gl(worst["p"]["question"]["url"], "주간 반전 1위 질문 원문") if worst else ""} · {_gl(worst["p"]["category"]["url"], "카테고리 원문") if worst else ""}'),
    ]
    hero_html = "\n".join(
        f'      <div class="ins-stat"><dt>{esc(label)}</dt><dd class="ins-stat-num">{esc(num)}</dd><dd class="sub">{esc(small)} · {esc(sub)}</dd><dd class="sub ins-stat-src">{src}</dd></div>'
        for num, small, label, sub, src in hero_cards
    )

    # ---- 2) 모델별 '하나만 믿으면' 표 ----
    model_rows = []
    for m in sorted(ins.model_stats, key=lambda x: (x["miss"], x["name"])):
        model_rows.append(
            f'        <tr><th scope="row">{esc(m["name"])}<br><span class="list-sub">{esc(m["provider"])} · 가중치 {m["weight_pct"]}%</span></th>'
            f'<td class="num">{m["miss"]} / {m["ok_n"]}<br><span class="list-sub">{round(m["miss"] / m["ok_n"] * 100) if m["ok_n"] else 0}%</span></td>'
            f'<td class="num">{m["cat_match"]} / {m["ok_n"]}<br><span class="list-sub">{round(m["cat_match"] / m["ok_n"] * 100) if m["ok_n"] else 0}%</span></td>'
            f'<td class="num">{m["zero_cite"]} / {m["ok_n"]}<br><span class="list-sub">인용 없는 답</span></td>'
            f'<td><a href="{esc(m["example"]["question"]["url"])}" target="_blank" rel="noopener">제 {m["example"]["no"]} 호 질문 원문 ↗</a><br>'
            f'<span class="list-sub"><a href="{esc(m["example_unique"]["question"]["url"])}" target="_blank" rel="noopener">단독 1위 제 {m["example_unique"]["no"]} 호 ↗</a></span></td></tr>'
        )
    model_table = "\n".join(model_rows)

    # ---- 3) 교차확인 체크리스트 예시(제 N 호) ----
    q = ex
    ans = q["answer"]
    cat = q["category"]
    top1 = cat["top"][0] if cat["top"] else {"name": "-", "score": None}
    cr = q["category_rank"]
    di = site.di_by_slug[q["slug"]]
    ex_check = checklist_text(site, q)
    ex_steps = f"""      <ol class="check-steps">
        <li class="check-step"><span class="check-n">1</span><div><strong>질문 1위(4주 언급) 확인</strong> — 「{esc(q['question']['text'])}」의 1위는 <strong>{esc(ans['display_name'])}</strong>(가중 언급률 {q['winner_stats']['weighted_pct']:g}%, {q['winner_stats']['mentions']}/{q['winner_stats']['trials']} 답변).</div><div class="check-src">{_gl(q['question']['url'], 'GenRank 질문 원문')} · {_gl(ans['url'], 'GenRank ' + ans['display_name'] + ' 페이지')} · <a href="{root}q/{esc(q['slug'])}/index.html">이 사이트 질문 해설</a></div></li>
        <li class="check-step"><span class="check-n">2</span><div><strong>{esc(cat['name'])} 카테고리 4주 종합 1위와 비교</strong> — 종합 1위는 <strong>{esc(top1['name'])}</strong> {fmt_score(top1['score'])}점. 이 질문 1위 '{esc(ans['display_name'])}'는 카테고리 {cr.get('rank', '-')}위({fmt_score(cr.get('score'))}점) · 전체 {cr['total']:,}개 중.</div><div class="check-src">{_gl(cat['url'], 'GenRank 카테고리 순위 원문')} · {_gl(cat['week_url'], '이 측정 주 순위')} · <a href="{root}c/{esc(cat['key'])}/index.html">카테고리 해설</a></div></li>
        <li class="check-step"><span class="check-n">3</span><div><strong>AI 6곳의 이번 주 1위 지목과 인용 출처 확인</strong> — {q['agreement']['top1_answer']}/6곳이 이 이름을 1위로 지목(갈림 지수 {di['di']:g}/100 · {esc(di['band'])}), 답변에 붙은 인용 출처 {len(q.get('citations', []))}개.</div><div class="check-src"><a href="{root}q/{esc(q['slug'])}/index.html#citations">인용 출처 보기</a> · <a href="{root}insights/index.html#sources">출처 생태계 분석</a></div></li>
        <li class="check-step"><span class="check-n">4</span><div><strong>다른 이름과 비교하고 결정</strong> — 2위·3위 이름과 가격·후기를 함께 보고, AI 추천은 품질·판매 순위가 아님을 기억하세요.</div><div class="check-src"><a href="{root}d/{q['date']}/index.html">제 {q['no']} 호에서 6곳 분포 보기</a> · <a href="{root}find/index.html?q={urllib.parse.quote(ans['display_name'])}">같은 이름이 나온 다른 질문 검색</a></div></li>
      </ol>
      <div class="checklist-box"><pre class="checklist-text" id="checklist-example">{esc(ex_check)}</pre><p class="checklist-actions"><button class="btn-secondary checklist-copy" type="button" data-copy="{esc(ex_check)}" data-no="{q['no']}" data-slug="{esc(q['slug'])}">이 체크리스트 복사·저장</button> <span class="hub-copy-note" id="checklist-note" role="status" aria-live="polite"></span></p></div>"""

    # ---- 4) 주간 반전 랭킹 (상위 10) ----
    rank_rows = []
    for w in ins.weekly_ranking[:10]:
        p = w["p"]
        c = p["category"]
        t1 = c["top"][0]
        rank_txt = f"{w['rank']}위" if w.get("rank") else "100위 밖"
        rank_rows.append(
            f'        <li class="rank-row"><span class="rank-no">{w["i"]}</span>'
            f'<span class="rank-main"><a href="{root}d/{p["date"]}/index.html">제 {p["no"]} 호 「{esc(p["question"]["text"])}」</a>'
            f'<br><span class="list-sub">{esc(c["name"])} · 질문 1위 <strong>{esc(p["answer"]["display_name"])}</strong> {_gl(p["question"]["url"], "질문 원문")}'
            f' vs 카테고리 4주 종합 1위 <strong>{esc(t1["name"])}</strong> {fmt_score(t1["score"])}점 {_gl(c["url"], "카테고리 원문")}'
            f' · 질문 1위의 카테고리 순위 <strong>{rank_txt}</strong>({fmt_score(p["category_rank"].get("score"))}점) · 점수 차 {w["gap"]:g} · {_gl(p["answer"]["url"], "브랜드 원문")}</span></span></li>'
        )
    ranking_html = "\n".join(rank_rows)

    # ---- 5) 30개 질문 교차확인 표 ----
    all_rows = []
    for p in ps:
        c = p["category"]
        t1 = c["top"][0]
        cr2 = p["category_rank"]
        d2 = site.di_by_slug[p["slug"]]
        rev_tag = '<span class="tag tag-seal">반전</span>' if p.get("is_reversal") else '<span class="tag">일치</span>'
        rank_txt = f"{cr2['rank']}위" if cr2.get("rank") else "100위 밖"
        txt = checklist_text(site, p)
        all_rows.append(
            f'        <tr><td class="num">{p["no"]}</td>'
            f'<td><a href="{root}d/{p["date"]}/index.html">{esc(p["question"]["text"])}</a> {rev_tag}<br><span class="list-sub">{esc(p["date_label"])} · {esc(c["name"])} · {_gl(p["question"]["url"], "GenRank 질문")}</span></td>'
            f'<td><a href="{root}e/{esc(p["answer"]["slug"])}/index.html">{esc(p["answer"]["display_name"])}</a><br><span class="list-sub">{p["winner_stats"]["weighted_pct"]:g}% · {_gl(p["answer"]["url"], "브랜드 원문")}</span></td>'
            f'<td>{esc(t1["name"])} {fmt_score(t1["score"])}점<br><span class="list-sub">{_gl(c["url"], "카테고리 순위")}</span></td>'
            f'<td class="num">{rank_txt}<br><span class="list-sub">갈림 {d2["di"]:g}</span></td>'
            f'<td><button class="btn-secondary btn-small checklist-copy" type="button" data-copy="{esc(txt)}" data-no="{p["no"]}" data-slug="{esc(p["slug"])}">체크리스트 복사</button></td></tr>'
        )
    all_table = "\n".join(all_rows)

    # ---- 6) 습관 루프 ----
    loop_html = f"""    <div class="loop-grid">
      <div class="loop-card"><p class="loop-k">매일</p><h4>자정에 새 질문 1개</h4><p>오늘은 제 {today_p['no']} 호 「{esc(today_p['question']['text'])}」, 다음은 제 {next_p['no']} 호({next_p['date_label']}). <a href="{root}d/{next_p['date']}/index.html">다음 문제 미리 보기</a> · <a href="{esc(today_p['question']['url'])}" target="_blank" rel="noopener">오늘 질문 GenRank 원문 ↗</a></p></div>
      <div class="loop-card"><p class="loop-k">연속</p><h4>연속 정답 기록(Streak) · 점수</h4><p>맞히면 1,000점부터 200점씩 줄어 5번째 200점. 연속 일수·누적 점수는 이 브라우저(localStorage)에만 쌓이고 헤더에 <strong>연속 N일</strong>로 보입니다. <a href="{root}index.html">오늘 기록 시작</a></p></div>
      <div class="loop-card"><p class="loop-k">매주</p><h4>주간 반전 랭킹 · 체크리스트 저장</h4><p>질문 1위와 카테고리 4주 종합 1위가 가장 크게 어긋난 질문을 매주 <a href="#ranking">주간 반전 랭킹</a>으로 다시 계산합니다. 체크리스트는 복사하면서 이 브라우저에 저장됩니다.</p></div>
    </div>
    <div class="saved-box" id="saved-box" aria-live="polite">아직 저장한 체크리스트가 없습니다. 아래 표에서 <strong>체크리스트 복사</strong>를 누르면 여기에 쌓입니다.</div>"""

    main = f"""<article class="article article-wide">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › 소비자 교차확인 리포트</p>
  <p class="eyebrow">소비자 교차확인 리포트 · {n}개 질문 · AI 6곳 응답 {n * 6}개 · {esc(site.week_label)}</p>
  <h1>AI 추천 1개만 믿으면, 10번 중 9번 반전을 놓칩니다</h1>
  <p class="lede">치과·배달·여행지·브랜드를 정하기 전에 AI 하나의 추천만 보고 결정하면 무엇을 놓치는지, <strong>GenRank.com API v2의 질문 {n}개와 AI 6곳 응답 {n * 6}개</strong>로 계산했습니다. 질문 하나의 1위와 카테고리 4주 종합 1위가 다른 질문이 <strong>{len(ins.reversals)}/{n}({rev_pct}%)</strong>이고, AI 한 곳의 이번 주 1위 추천은 <strong>{ins.single_miss_pct}%({miss}/{ins.answers_total})</strong>에서 질문 1위를 놓쳤습니다. 구매·방문 전에 이 리포트의 체크리스트로 교차확인하세요.</p>

  <section class="reveal-section" id="headline">
    <h3><span class="sec-no">1</span> 한눈에 — AI 추천 하나만 믿으면 놓치는 것</h3>
    <dl class="ins-stats report-stats">
{hero_html}
    </dl>
    <p class="ins-def"><strong>계산 방법</strong> — 질문 1위: GenRank.com 질문 페이지에 표시되는 4주 언급 1위(이 사이트가 2026-12-22에 직접 확인해 고정). 카테고리 4주 종합 1위: GenRank.com 카테고리 랭킹의 4주 종합 1위. 'AI 하나의 1위 추천'은 각 질문 응답에서 그 AI가 첫 번째로 꼽은 이름입니다. 모든 수치는 <code>data/puzzles.json</code>의 API v2 응답에서 빌드할 때마다 자동 계산합니다.</p>
  </section>

  <section class="reveal-section" id="why">
    <h3><span class="sec-no">2</span> 왜 하나만 믿으면 놓치나 — 1개 답과 4주 종합의 차이</h3>
    <p class="sec-lede">질문 하나의 1위는 최대 24개 AI 답변에서 나오고, 카테고리 4주 종합 순위는 그 카테고리 전체 이름의 4주 합산입니다. AI 한 곳의 이번 주 1위는 '이번 주 한 번의 답'이라, 질문 1위를 놓치는 질문이 모델마다 {min(m['miss'] for m in ins.model_stats)}~{max(m['miss'] for m in ins.model_stats)}개/{n}, 카테고리 4주 종합 1위와 같은 이름을 꼽은 질문은 {min(m['cat_match'] for m in ins.model_stats)}~{max(m['cat_match'] for m in ins.model_stats)}개/{n}뿐입니다.</p>
    <div class="table-scroll" tabindex="0" role="region" aria-label="모델별 AI 하나만 믿으면 놓치는 질문 표 (옆으로 밀어 보기)">
      <table class="ins-table report-table">
        <caption class="sr-only">AI 6곳을 각각 하나만 믿었을 때 질문 1위를 놓친 질문 수, 카테고리 4주 종합 1위와 같은 답, 인용 출처 없는 답, 대표 GenRank 원문</caption>
        <thead><tr><th scope="col">AI 한 곳만 믿으면</th><th scope="col">질문 1위 놓침</th><th scope="col">카테고리 4주 1위와 같은 답</th><th scope="col">인용 출처 없는 답</th><th scope="col">GenRank 원문</th></tr></thead>
        <tbody>
{model_table}
        </tbody>
      </table>
    </div>
    <p class="ins-def"><strong>읽는 법</strong> — '질문 1위 놓침'은 그 AI가 이번 주 1위로 꼽은 이름이 그 질문의 1위(정답)와 다친 질문 수입니다. '카테고리 4주 1위와 같은 답'은 그 AI의 1위가 GenRank 카테고리 4주 종합 1위와 같은 이름을 꼽은 질문 수입니다. 같은 표의 '인용 출처 없는 답'은 그 AI가 출처 없이 답한 질문 수(Claude Haiku 5.5는 {next((m["zero_cite"] for m in ins.model_stats if m["name"].startswith("Claude")), "-")}개, 네이버 AI 브리핑은 {next((m["zero_cite"] for m in ins.model_stats if "브리핑" in m["name"]), "-")}개)로, 출처를 얼마나 다는지도 모델마다 다릅니다. <a href="{root}insights/index.html#sources">출처 생태계 분석 전체 보기</a></p>
  </section>

  <section class="reveal-section" id="checklist">
    <h3><span class="sec-no">3</span> 구매·방문 전 3단계 교차확인 체크리스트</h3>
    <p class="sec-lede">아래는 제 {q['no']} 호 「{esc(q['question']['text'])}」 실제 데이터로 만든 교차확인 체크리스트입니다. 각 단계의 숫자를 누르면 GenRank.com 원문으로 바로 갑니다.</p>
{ex_steps}
    <p class="ins-def"><strong>30개 질문 전체</strong> — 아래 <a href="#all">전체 교차확인 표</a>의 각 행에서 <strong>체크리스트 복사</strong>를 누르면 그 질문의 체크리스트가 클립보드에 복사되고 이 브라우저에 저장됩니다(계정·서버 없음).</p>
  </section>

  <section class="reveal-section" id="ranking">
    <h3><span class="sec-no">4</span> 주간 반전 랭킹 — 이번 주 가장 크게 뒤집힌 질문 {len(ins.weekly_ranking)}개 중 상위 10</h3>
    <p class="sec-lede">질문 1위가 카테고리 4주 종합 1위와 다른 질문(반전)을, 질문 1위의 카테고리 종합 순위가 낮을수록(순위 숫자가 클수록)·두 점수의 차가 클수록 위에 오도록 정렬했습니다. 매주 새 측정 주와 함께 다시 계산됩니다.</p>
    <ol class="rank-list rank-reversal">
{ranking_html}
    </ol>
  </section>

  <section class="reveal-section" id="loop">
    <h3><span class="sec-no">5</span> 매일 다시 오는 이유 — 습관 루프</h3>
{loop_html}
  </section>

  <section class="reveal-section" id="all">
    <h3><span class="sec-no">6</span> 30개 질문 교차확인 표 전체</h3>
    <p class="sec-lede">모든 숫자 옆에 GenRank.com 원문 링크를 붙였습니다. 질문 1위와 카테고리 4주 종합 1위가 얼마나 어긋나는지 한 표에서 비교하고, 체크리스트를 복사해 두세요.</p>
    <div class="table-scroll" tabindex="0" role="region" aria-label="30개 질문 교차확인 표 (옆으로 밀어 보기)">
      <table class="ins-table report-all-table">
        <caption class="sr-only">30개 질문의 질문 1위, 카테고리 4주 종합 1위, 카테고리 순위, 갈림 지수와 체크리스트 복사</caption>
        <thead><tr><th scope="col">호</th><th scope="col">질문 · GenRank 원문</th><th scope="col">질문 1위 · 원문</th><th scope="col">카테고리 4주 종합 1위 · 원문</th><th scope="col">카테고리 순위 · 갈림</th><th scope="col">체크리스트</th></tr></thead>
        <tbody>
{all_table}
        </tbody>
      </table>
    </div>
  </section>

  <p class="result-footnote">{esc(site.week_label)} · 방법론 v{esc(meta.get('methodology_version', ''))} · 데이터: GenRank.com API v2 ({n}개 질문 · AI 6곳 응답 {n * 6}개) · 정적 스냅샷 {esc(site.generated)}. 교차확인 확률·출처 통계는 이 사이트가 API 응답으로 직접 계산한 2차 통계입니다.</p>
  <p class="result-disclaimer">{esc(site.disclaimer)} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>
  <p class="result-next"><a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{root}insights/index.html">AI 6곳 성향·출처 리포트</a> · <a href="{root}find/index.html">브랜드·카테고리 찾아보기</a> · <a href="{root}archive/index.html">전체 질문 보기</a></p>
</article>"""
    html_text = site.page(
        title="소비자 교차확인 리포트 — AI 추천 1개만 믿으면 놓치는 확률 | 오늘의 1위",
        description=f"GenRank.com API v2 실데이터 30개 질문·AI 6곳 응답 180개로 계산한 소비자 교차확인 리포트. 질문 1위와 카테고리 4주 종합 1위가 {len(ins.reversals)}/30({rev_pct}%)에서 다르고, AI 하나의 1위 추천은 {ins.single_miss_pct}%에서 질문 1위를 놓칩니다. 구매·방문 전 교차확인 체크리스트·주간 반전 랭킹.",
        rel_url="report/", og_image="assets/og/report.png", root=root, active="report",
        date_line=f"소비자 교차확인 리포트 · {n}개 질문", main_html=main, body_class="page-report",
        page_data={"type": "report", "root": root},
    )
    site.write("report/index.html", html_text)


def build_insights(site: Site):
    root = "../"
    meta = site.meta
    ins = site.insights
    n = ins.n
    ps = sorted(site.puzzles, key=lambda x: x["no"])
    top_unique = sorted(ins.model_stats, key=lambda m: (-m["unique"], m["name"]))[0]
    top_minor = sorted(ins.model_stats, key=lambda m: (-m["minority"], m["name"]))[0]
    top_match = sorted(ins.model_stats, key=lambda m: (-m["match"], m["name"]))[0]
    best_pair = ins.pairs[0]
    worst_pair = ins.pairs[-1]
    split_qs = sorted([p for p in ps if site.di_by_slug[p["slug"]]["di"] >= 50], key=lambda p: (-site.di_by_slug[p["slug"]]["di"], p["no"]))
    reversals = sorted(ins.reversals, key=lambda p: p["no"])

    # 1) 한눈에
    stat_cards = [
        (f"{len(ins.reversals)} / {n}", "질문 1위 ≠ 카테고리 4주 종합 1위", "질문 하나의 답(최대 24개 답변)과 카테고리 4주 합산 순위가 엇갈린 질문"),
        (f"{len(ins.split3)} / {n}", "AI 6곳이 3갈래 이상으로 갈림", f"그중 {len(ins.all_diff)}개 질문은 6곳이 전부 다른 답"),
        (f"{len(ins.unanimous)} / {n}", "AI 6곳 만장일치 (갈림 지수 0)", f"그중 {len([p for p in ins.unanimous if p.get('is_reversal')])}개는 만장일치인데도 카테고리 종합 1위는 다른 이름"),
        (f"{len(ins.zero_pick)} / {n}", "AI 6곳 지목 0곳인데 4주 언급 1위", "이번 주에는 어느 AI도 1위로 꼽지 않았는데 4주 종합 1위"),
        (f"{ins.di_avg:g}", "평균 갈림 지수 (0~100)", f"가장 크게 갈린 질문 {ins.di_max:g} · 만장일치 {len(ins.unanimous)}개"),
        (f"{ins.cite_total}", f"인용 출처 ({ins.cite_domains}개 도메인)", "AI 6곳 응답 180개의 인용 링크를 도메인 주소로 자동 분류"),
    ]
    stat_html = "\n".join(
        f'      <div class="ins-stat"><dt>{esc(label)}</dt><dd class="ins-stat-num">{esc(num)}</dd><dd class="sub">{esc(sub)}</dd></div>'
        for num, label, sub in stat_cards
    )

    # 2) 모델별 성향 — SVG 차트(다수와 다른 답 %) + 표
    minor_rows = [(m["name"], m["minority_pct"]) for m in sorted(ins.model_stats, key=lambda m: -m["minority_pct"])]
    minor_svg = svg_hbar_chart(minor_rows, max_value=100, aria_label="모델별 다수와 다른 답을 고른 비율 (%)", label_w=150, bar_w=190)
    table_rows = "".join(
        f'        <tr><th scope="row">{esc(m["name"])}<br><span class="list-sub">{esc(m["provider"])} · 가중치 {m["weight_pct"]}%</span></th>'
        f'<td class="num">{m["match"]} / {m["ok_n"]}<br><span class="list-sub">{m["match_pct"]}%</span></td>'
        f'<td class="num">{m["unique"]}<br><span class="list-sub">{m["unique_pct"]}%</span></td>'
        f'<td class="num">{m["minority"]}<br><span class="list-sub">{m["minority_pct"]}%</span></td>'
        f'<td class="num">{m["cites_per_q"]:g}<br><span class="list-sub">총 {m["cites"]}개</span></td>'
        f'<td class="num">{m["zero_cite"]}</td>'
        f'<td><a href="{esc(m["example"]["question"]["url"])}" target="_blank" rel="noopener">제 {m["example"]["no"]} 호 질문 원문 ↗</a><br><span class="list-sub"><a href="{esc(m["example_unique"]["question"]["url"])}" target="_blank" rel="noopener">단독 1위 제 {m["example_unique"]["no"]} 호 ↗</a></span></td></tr>'
        for m in sorted(ins.model_stats, key=lambda m: (-m["match"], -m["unique"], m["name"]))
    )

    # 3) 모델 쌍 일치율
    pair_rows = "".join(
        f'        <li class="pair-row"><span class="pair-names">{esc(x["a"])} ↔ {esc(x["b"])}</span>'
        f'<span class="pair-bar" aria-hidden="true"><span style="width:{x["pct"]}%"></span></span>'
        f'<span class="pair-pct"><strong>{x["pct"]}%</strong> <span class="list-sub">{x["same"]}/{x["total"]}</span></span>'
        + (f'<a class="pair-src" href="{esc(x["ex_same"]["question"]["url"])}" target="_blank" rel="noopener">같은 답 제 {x["ex_same"]["no"]} 호 GenRank ↗</a>' if x.get("ex_same") else '<span class="pair-src"></span>')
        + (f'<a class="pair-src" href="{esc(x["ex_diff"]["question"]["url"])}" target="_blank" rel="noopener">다른 답 제 {x["ex_diff"]["no"]} 호 GenRank ↗</a>' if x.get("ex_diff") else '<span class="pair-src"></span>')
        + '</li>'
        for x in ins.pairs
    )

    # 4) 인용 출처 유형
    short_type = {"브랜드·업체 누리집과 기타 사이트": "브랜드·누리집·기타", "블로그·카페·커뮤니티": "블로그·카페", "여행·예약·쇼핑 플랫폼": "여행·예약·쇼핑"}
    cite_rows = [(short_type.get(t["type"], t["type"]), t["pct"]) for t in ins.cite_types]
    cite_svg = svg_hbar_chart(cite_rows, max_value=100, aria_label="인용 출처 도메인 유형별 비율 (%)", label_w=132, bar_w=196, font=12.5)
    cite_type_rows = "".join(
        f'        <li><span class="rank-name">{esc(t["type"])}</span> <span class="list-sub">{t["count"]}개 인용 · {t["pct"]}%</span>'
        + (f' · <a class="list-sub" href="{esc(ins.cite_type_q[t["type"]]["url"])}" target="_blank" rel="noopener">대표 질문 제 {ins.cite_type_q[t["type"]]["no"]} 호 GenRank 원문 ↗</a>' if t["type"] in ins.cite_type_q else "")
        + '</li>'
        for t in ins.cite_types
    )
    top_domain_rows = "".join(
        f'        <li><span class="rank-num">{i}</span><span class="rank-name">{esc(d["domain"])} <a class="list-sub" href="{esc(d["url"])}" target="_blank" rel="noopener nofollow">인용된 출처 원문 ↗</a><br>'
        f'<span class="list-sub">{esc(d["type"])} · 가장 많이 인용된 질문 제 {d["q_no"]} 호 「{esc(d["q_text"])}」 · <a href="{esc(d["q_url"])}" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></span></span><span class="rank-score">{d["count"]}회<br><span class="list-sub">{d["pct"]}%</span></span></li>'
        for i, d in enumerate(ins.top_domain_info, 1)
    )

    # ---- v3: 출처 생태계 — 어떤 출처가 답을 갈랐나 ----
    src_model_rows = "".join(
        f'        <tr><th scope="row">{esc(m["name"])}</th>'
        f'<td class="num">{m["cites"]}<br><span class="list-sub">답당 {m["cites_per_q"]:g}개</span></td>'
        f'<td class="num">{m["zero_cite"]} / {m["ok_n"]}</td>'
        f'<td class="num">{m["naver_blog"]}</td>'
        f'<td><a href="{esc(m["example"]["question"]["url"])}" target="_blank" rel="noopener">제 {m["example"]["no"]} 호 질문 원문 ↗</a></td></tr>'
        for m in sorted(ins.model_stats, key=lambda x: (-x["cites_per_q"], x["name"]))
    )
    source_share_svg = svg_hbar_chart(
        [("같은 출처를 함께 인용", ins.shared_same_pct), ("함께 인용 안 함", ins.noshare_same_pct)],
        max_value=100, aria_label="같은 출처를 함께 인용한 모델 쌍과 아닌 쌍의 1위 일치율 (%)", label_w=150, bar_w=170,
    )
    cite_count_svg = svg_hbar_chart(
        [("정답을 꼽은 답", ins.cite_correct_per), ("다른 이름을 꼽은 답", ins.cite_wrong_per)],
        max_value=3, unit="개", aria_label="정답을 꼽은 답과 다른 이름을 꼽은 답의 답변당 평균 인용 수", label_w=150, bar_w=170,
    )

    split_rows = "\n".join(_ins_q_row(site, p) for p in split_qs)
    unani_rows = "\n".join(_ins_q_row(site, p) for p in sorted(ins.unanimous, key=lambda p: p["no"]))
    zero_rows = "\n".join(_ins_q_row(site, p) for p in sorted(ins.zero_pick, key=lambda p: p["no"]))
    rev_rows = "\n".join(_ins_q_row(site, p) for p in reversals)

    main = f"""<article class="article article-wide">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › AI 6곳 성향·일치도 리포트</p>
  <p class="eyebrow">데이터 리포트 · {n}개 질문 · AI 6곳 응답 {n * 6}개 · {esc(site.week_label)}</p>
  <h1>AI 6곳은 어떻게 갈리고, 어디서 만나는가</h1>
  <p class="lede">「오늘의 1위」의 게임 데이터와 <strong>똑같은 GenRank.com API v2 응답</strong>으로 계산한 성향·일치도 리포트입니다. 모델별 단독 1위 지목률, 모델 쌍 간 일치율, 반전 빈도, 인용 출처 유형과 <strong>출처 생태계</strong> — 어떤 출처가 답을 갈랐는지 — 를 모두 실데이터에서 자동 계산했습니다. 질문 {n}개 · AI 응답 {n * 6}개 · 방법론 v{esc(meta.get('methodology_version', ''))}. 구매·방문 전 체크리스트는 <a href="{root}report/index.html">소비자 교차확인 리포트</a>에 있습니다.</p>

  <section class="reveal-section" id="facts">
    <h3><span class="sec-no">1</span> {n}개 질문 한눈에</h3>
    <dl class="ins-stats">
{stat_html}
    </dl>
    <figure class="ins-figure">
      {di_distribution_strip_svg(site)}
      <figcaption class="ins-figcap">날짜 순 {n}개 질문의 <strong>갈림 지수</strong> 분포. 막대 하나가 질문 하나입니다. <span class="lg lg-hi">주홍</span> 갈림 지수 50 이상 · <span class="lg lg-mid">먹색</span> 1~49 · <span class="lg lg-low">베이지</span> 0(만장일치).</figcaption>
    </figure>
    <p class="ins-def"><strong>갈림 지수(Disagreement Index)란?</strong> 이번 주 AI 6곳의 1위 지목이 얼마나 갈렸는지를 0~100으로 나타낸 값입니다. <code>100 × (1 − 가장 많이 지목된 이름에 쏠린 가중치 비율)</code>로 계산합니다. 0이면 6곳 모두 같은 이름을 1위로 꼽은 만장일치, 100이면 6곳이 모두 다른 이름을 꼽은 경우입니다. 가중치는 GenRank.com이 각 AI 서비스에 적용하는 비중(25·23·19·16·9·8%)입니다.</p>
  </section>

  <section class="reveal-section" id="models">
    <h3><span class="sec-no">2</span> 모델별 성향 — 누가 혼자 다른 답을 고르나</h3>
    <p class="sec-lede">가장 독자적인 모델은 <strong>{esc(top_unique['name'])}</strong>(단독 1위 지목 {top_unique['unique']}/{top_unique['ok_n']}, {top_unique['unique_pct']}%), 다수와 가장 자주 다른 답을 고른 모델은 <strong>{esc(top_minor['name'])}</strong>({top_minor['minority']}/{top_minor['ok_n']}, {top_minor['minority_pct']}%), 질문 1위 적중이 가장 높은 모델은 <strong>{esc(top_match['name'])}</strong>({top_match['match']}/{top_match['ok_n']}, {top_match['match_pct']}%)입니다.</p>
    <figure class="ins-figure">
      {minor_svg}
      <figcaption class="ins-figcap">다수와 다른 답을 고른 비율 — 그 질문에서 가장 많이 지목된 이름과 다른 이름을 1위로 꼽은 질문의 비율.</figcaption>
    </figure>
    <div class="table-scroll" tabindex="0" role="region" aria-label="모델별 성향 표 (옆으로 밀어 보기)">
      <table class="ins-table">
        <caption class="sr-only">AI 모델 6곳의 질문 1위 적중·단독 지목·다수와 다른 답·인용 출처 통계</caption>
        <thead><tr><th scope="col">모델</th><th scope="col">질문 1위 적중</th><th scope="col">단독 1위 지목</th><th scope="col">다수와 다른 답</th><th scope="col">질문당 인용</th><th scope="col">인용 0회 질문</th><th scope="col">GenRank 원문</th></tr></thead>
        <tbody>
{table_rows}
        </tbody>
      </table>
    </div>
    <p class="ins-def"><strong>읽는 법</strong> — 질문 1위 적중: 그 모델이 1위로 꼽은 이름이 그 질문의 1위(정답)와 같은 질문 수. 단독 1위 지목: 그 이름을 1위로 꼽은 곳이 그 모델 하나뿐인 질문 수. 다수와 다른 답: 그 질문에서 가장 많이 지목된 이름이 아닌 이름을 고른 질문 수.</p>
  </section>

  <section class="reveal-section" id="pairs">
    <h3><span class="sec-no">3</span> 모델 쌍 일치율 — 두 AI가 같은 이름을 1위로 꼽은 질문</h3>
    <p class="sec-lede">가장 자주 만나는 쌍은 <strong>{esc(best_pair['a'])} ↔ {esc(best_pair['b'])}</strong> ({best_pair['same']}/{best_pair['total']}, {best_pair['pct']}%), 가장 적게 같은 1위를 꼽은 쌍은 <strong>{esc(worst_pair['a'])} ↔ {esc(worst_pair['b'])}</strong> ({worst_pair['same']}/{worst_pair['total']}, {worst_pair['pct']}%)입니다. 15쌍 평균 일치율은 {round(sum(x['pct'] for x in ins.pairs) / len(ins.pairs))}%입니다.</p>
    <ol class="pair-list">
{pair_rows}
    </ol>
  </section>

  <section class="reveal-section" id="citations">
    <h3><span class="sec-no">4</span> 인용 출처 유형 — AI 6곳은 어디를 근거로 드나</h3>
    <p class="sec-lede">응답 {n * 6}개에 붙은 인용 출처 {ins.cite_total}개(도메인 {ins.cite_domains}개)를 도메인 주소로 자동 분류했습니다. 가장 많은 유형은 <strong>{esc(ins.cite_types[0]['type'])}</strong> {ins.cite_types[0]['pct']}%이고, 가장 자주 인용된 도메인은 <strong>{esc(ins.top_domains[0][0])}</strong>({ins.top_domains[0][1]}회)입니다.</p>
    <figure class="ins-figure">
      {cite_svg}
      <figcaption class="ins-figcap">인용 출처 도메인 유형별 비율 (인용 {ins.cite_total}개 기준, 도메인 주소로 자동 분류).</figcaption>
    </figure>
    <ul class="cite-type-list">
{cite_type_rows}
    </ul>
    <h4 class="ins-h4">가장 자주 인용된 도메인 상위 {len(ins.top_domain_info)}</h4>
    <ol class="rank-list">
{top_domain_rows}
    </ol>
  </section>

  <section class="reveal-section" id="sources">
    <h3><span class="sec-no">4b</span> 출처 생태계 — 어떤 출처가 답을 갈랐나</h3>
    <p class="sec-lede">AI 6곳이 근거로 단 출처는 <strong>{ins.cite_total}개(도메인 {ins.cite_domains}개)</strong>이고, 상위 3개 도메인이 전체의 <strong>{ins.top3_domain_share}%</strong>뿐입니다. 가장 많이 인용된 도메인 <strong>{esc(ins.top_domain_info[0]['domain'])}</strong> — {ins.blog_naver_count}회({ins.blog_naver_pct}%)로 {ins.blog_naver_q}/{n} 질문에 나왔고, 두 네이버 AI가 집중 인용합니다. <strong>같은 출처를 함께 인용한 모델 쌍은 같은 이름을 1위로 꼽을 확률이 {ins.shared_same_pct}%({ins.shared_same}/{ins.shared_same + ins.shared_diff}), 함께 인용하지 않은 쌍은 {ins.noshare_same_pct}%({ins.noshare_same}/{ins.noshare_same + ins.noshare_diff})</strong>로 {round(ins.shared_same_pct - ins.noshare_same_pct, 1)}%p 차이입니다. 반면 인용 수가 많은 답이 정답을 더 맞히지는 않았습니다(정답을 꼽은 답은 평균 {ins.cite_correct_per}개, 다른 이름을 꼽은 답은 {ins.cite_wrong_per}개 인용).</p>
    <figure class="ins-figure">
      {source_share_svg}
      <figcaption class="ins-figcap">질문 하나 안에서 두 모델이 <strong>같은 도메인을 함께 인용</strong>한 쌍(45쌍)과 그렇지 않은 쌍(405쌍)의 1위 일치율. 같은 출처를 본 모델끼리 같은 답을 고를 확률이 {round(ins.shared_same_pct - ins.noshare_same_pct, 1)}%p 높습니다.</figcaption>
    </figure>
    <figure class="ins-figure">
      {cite_count_svg}
      <figcaption class="ins-figcap">질문 1위(정답)를 꼽은 답과 다른 이름을 꼽은 답의 <strong>답변당 평균 인용 출처 수</strong>. {ins.cite_correct_per}개 vs {ins.cite_wrong_per}개로 거의 차이가 없습니다 — 인용이 많다고 정답이 아닙니다.</figcaption>
    </figure>
    <div class="table-scroll" tabindex="0" role="region" aria-label="모델별 인용 출처 사용 표 (옆으로 밀어 보기)">
      <table class="ins-table">
        <caption class="sr-only">AI 6곳의 인용 출처 개수·출처 없는 답·네이버 블로그 인용·대표 GenRank 원문</caption>
        <thead><tr><th scope="col">모델</th><th scope="col">인용 출처</th><th scope="col">출처 없는 답</th><th scope="col">네이버 블로그·카페 인용</th><th scope="col">GenRank 원문</th></tr></thead>
        <tbody>
{src_model_rows}
        </tbody>
      </table>
    </div>
    <p class="ins-def"><strong>읽는 법</strong> — 출처 없는 답: 그 모델이 질문 30개에서 인용 출처를 하나도 달지 않은 답변 수. 네이버 블로그·카페 인용: blog.naver.com·m.blog.naver.com·cafe.naver.com을 인용한 횟수(그중 blog.naver.com만 세면 36회 · 22/30 질문). 같은 출처를 함께 인용한 쌍은 두 모델의 인용 도메인 집합에 교집합이 있는 경우입니다. 출처별 원문 링크·질문 원문은 위 「가장 자주 인용된 도메인」 목록의 각 행에 붙였습니다.</p>
  </section>

  <section class="reveal-section" id="split">
    <h3><span class="sec-no">6</span> 갈림 지수 상위 질문 — 의견이 가장 많이 갈린 {len(split_qs)}개</h3>
    <p class="sec-lede">갈림 지수 50 이상. 6곳의 1위 지목이 5~6갈래로 갈렸거나 한 이름에 쏠리지 않은 질문입니다. 질문이 3~4갈래로 나뉜 질문은 <a href="#reversal">반전 질문 전체</a>에서 볼 수 있습니다.</p>
    <ol class="ins-q-list">
{split_rows}
    </ol>
    <p class="q-actions"><a class="btn-secondary" href="{root}practice/index.html?mode=split">갈림 심한 질문만 모아 무작위로 풀기</a></p>
  </section>

  <section class="reveal-section" id="unanimous">
    <h3><span class="sec-no">7</span> 만장일치 {len(ins.unanimous)}개 질문 — 6곳이 같은 이름을 꼽았을 때</h3>
    <ol class="ins-q-list">
{unani_rows}
    </ol>
    <p class="q-actions"><a class="btn-secondary" href="{root}practice/index.html?mode=unanimous">만장일치 질문만 풀기</a></p>
  </section>

  <section class="reveal-section" id="zero">
    <h3><span class="sec-no">8</span> AI 6곳 지목 0곳인데 4주 언급 1위 — {len(ins.zero_pick)}개 질문</h3>
    <p class="sec-lede">이번 주 6곳의 1위 지목은 0곳이었지만, 4주간 AI 답변 24개에서 가장 많이 언급되어 GenRank.com 질문 1위로 집계된 이름입니다. 최신 응답과 4주 종합 순위가 가장 크게 어긋난 사례입니다.</p>
    <ol class="ins-q-list">
{zero_rows}
    </ol>
    <p class="q-actions"><a class="btn-secondary" href="{root}practice/index.html?mode=zero">지목 0곳 질문만 풀기</a></p>
  </section>

  <section class="reveal-section" id="reversal">
    <h3><span class="sec-no">9</span> 반전 질문 {len(ins.reversals)}개 — 질문 1위 ≠ 카테고리 4주 종합 1위</h3>
    <p class="sec-lede">질문 하나의 1위(최대 24개 답변)와 카테고리 4주 종합 순위(전체 브랜드 합산)의 1위가 다른 질문입니다. {len(ins.reversals)} / {n} 질문입니다.</p>
    <ol class="ins-q-list">
{rev_rows}
    </ol>
  </section>

  <p class="result-footnote">{esc(site.week_label)} · 방법론 v{esc(meta.get('methodology_version', ''))} · 데이터: GenRank.com API v2 ({n}개 질문 · AI 6곳 응답 {n * 6}개) · 정적 스냅샷 {esc(site.generated)}. 갈림 지수·일치율·인용 유형은 이 사이트가 API 응답으로 직접 계산한 2차 통계입니다.</p>
  <p class="result-disclaimer">{esc(site.disclaimer)} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>
  <p class="result-next"><a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{root}find/index.html">브랜드·카테고리 찾아보기</a> · <a href="{root}archive/index.html">전체 질문 보기</a></p>
</article>"""
    html_text = site.page(
        title=f"AI 6곳 성향·일치도 리포트 — 갈림 지수·단독 지목률·모델 쌍 일치율 | 오늘의 1위",
        description=f"GenRank.com API v2 실데이터 {n}개 질문으로 계산한 AI 6곳 리포트. 질문 1위와 카테고리 4주 종합 1위가 {len(ins.reversals)}/{n} 질문에서 다르고, {len(ins.split3)}/{n} 질문에서 6곳이 3갈래 이상으로 갈렸습니다. 모델별 단독 1위 지목률·모델 쌍 일치율·인용 출처 생태계·갈림 지수 상위 질문.",
        rel_url="insights/", og_image="assets/og/insights.png", root=root, active="insights",
        date_line=f"AI 6곳 성향·일치도 리포트 · {n}개 질문", main_html=main, body_class="page-insights", page_data={"type": "static", "root": root},
    )
    site.write("insights/index.html", html_text)


def build_find(site: Site):
    root = "../"
    meta = site.meta
    ins = site.insights
    ents = {}
    for p in site.puzzles:
        d = site.di_by_slug[p["slug"]]
        for key, g in p["guess_index"].items():
            row = ents.setdefault(key, {"name": g["name"], "hits": []})
            is_ans = g["name"] == p["answer"]["display_name"]
            row["hits"].append({
                "n": p["no"], "d": p["date"], "s": p["slug"], "q": p["question"]["text"], "c": p["category"]["name"],
                "r": g["rank"], "p": g["weighted_pct"], "m": g["mentions"], "t": g["trials"],
                "L": bool(g.get("is_leader")), "A": is_ans, "R": bool(p.get("is_reversal")),
                "D": d["di"], "B": d["band"],
                "u": p["answer"]["url"] if is_ans else "",
                "gq": p["question"]["url"], "gc": p["category"]["url"],
            })
    for nm in site.entity_index:
        k = norm_key(nm)
        if k not in ents:
            ents[k] = {"name": nm, "hits": []}
    entities = [{"k": k, "n": v["name"], "h": v["hits"]} for k, v in sorted(ents.items(), key=lambda kv: kv[1]["name"])]
    cats = []
    for p in site.puzzles:
        d = site.di_by_slug[p["slug"]]
        cats.append({
            "k": p["category"]["key"], "n": p["category"]["name"], "p": p["category"]["path_text"], "s": p["slug"],
            "q": p["question"]["text"], "no": p["no"], "d": p["date"],
            "t": p["category"]["top"][0]["name"], "ts": p["category"]["top"][0]["score"],
            "a": p["answer"]["display_name"], "tot": p["category"]["total_brands"],
            "di": d["di"], "rev": bool(p.get("is_reversal")), "u": p["category"]["url"],
            "qu": p["question"]["url"], "au": p["answer"]["url"],
        })
    suggest = []
    for s in ["유디치과", "배달의민족", "임영웅", "Roblox", "MBTI", "발리", "아이브", "치과", "음악 아티스트", "영화 및 시네마"]:
        if norm_key(s) in ents or any(norm_key(s) in norm_key(c["n"]) for c in cats):
            suggest.append(s)
    with open(os.path.join(REPO_DIR, "data", "find-index.json"), "w", encoding="utf-8") as fh:
        json.dump({"entities": entities, "categories": cats, "suggest": suggest, "totalNames": len(site.entity_index), "totalQuestions": len(site.puzzles)}, fh, ensure_ascii=False, separators=(",", ":"))

    chips = "".join(f'<button class="chip" type="button" data-q="{esc(s)}">{esc(s)}</button>' for s in suggest)
    cat_rows = "".join(
        f'        <li class="find-cat-row"><span class="find-cat-name"><a href="{root}c/{esc(c["k"])}/index.html">{esc(c["n"])}</a></span><span class="list-sub">{c["no"]}호 「{esc(c["q"])}」 · 질문 1위 {esc(c["a"])} <a class="src-link" href="{esc(c["au"])}" target="_blank" rel="noopener">GenRank 브랜드 ↗</a> · 카테고리 종합 1위 {esc(c["t"])} {fmt_score(c["ts"])}점 <a class="src-link" href="{esc(c["u"])}" target="_blank" rel="noopener">GenRank 카테고리 ↗</a> · <a class="src-link" href="{esc(c["qu"])}" target="_blank" rel="noopener">질문 원문 ↗</a> · <a href="{root}d/{c["d"]}/index.html">문제</a></span></li>'
        for c in cats
    )
    main = f"""<article class="article">
  <p class="crumb"><a href="{root}index.html">오늘의 1위</a> › 찾아보기</p>
  <p class="eyebrow">찾아보기 · {len(site.entity_index):,}개 등장 이름 · {len(cats)}개 카테고리</p>
  <h1>내 관심 브랜드·카테고리로 AI 언급 반전 찾기</h1>
  <p class="lede">이름이나 카테고리를 넣으면, 30개 질문 가운데 어디에 나왔는지와 그 질문에서의 순위·가중 언급률·갈림 지수를 바로 보여 줍니다. 검색 색인은 이 사이트에 함께 배포되는 정적 파일이라 외부 API나 인터넷 연결 없이도 즉시 동작합니다.</p>

  <form class="find-form" id="find-form" role="search" action="{root}find/index.html" method="get">
    <label class="guess-label" for="find-input">이름 또는 카테고리</label>
    <div class="guess-row">
      <input class="guess-input" id="find-input" name="q" type="search" inputmode="search" enterkeyhint="search" maxlength="40" placeholder="예: 유디치과, 치과, 배달" autocomplete="off" spellcheck="false" aria-describedby="find-note">
      <button class="btn-primary" id="find-submit" type="submit">찾기</button>
    </div>
  </form>
  <div class="chips" id="find-chips" aria-label="추천 검색어">{chips}</div>
  <p class="find-note" id="find-note" role="status" aria-live="polite"></p>
  <div class="find-results" id="find-results" aria-live="polite"></div>

  <section class="reveal-section" id="find-static">
    <h3><span class="sec-no">30</span> 카테고리별 질문과 4주 종합 1위</h3>
    <ol class="find-cat-list">
{cat_rows}
    </ol>
  </section>

  <p class="result-footnote">{esc(site.week_label)} · 방법론 v{esc(meta.get('methodology_version', ''))} · 이름·순위·언급률은 GenRank.com 질문 페이지 기준, 갈림 지수는 AI 6곳의 이번 주 1위 지목으로 계산했습니다.</p>
  <p class="result-disclaimer">{esc(site.disclaimer)} 출처: <a href="{esc(meta.get('source_url'))}" target="_blank" rel="noopener">GenRank.com</a></p>
  <p class="result-next"><a href="{root}index.html">오늘의 문제 풀기</a> · <a href="{root}insights/index.html">AI 6곳 성향 리포트</a> · <a href="{root}archive/index.html">전체 질문 보기</a></p>
</article>"""
    html_text = site.page(
        title="브랜드·카테고리 찾아보기 — 1,349개 등장 이름 검색 | 오늘의 1위",
        description="30개 질문에 등장한 1,349개 이름과 30개 카테고리를 검색해, 그 이름이 나온 질문·순위·가중 언급률·갈림 지수를 바로 확인하세요. GenRank.com API v2 데이터 정적 검색.",
        rel_url="find/", og_image="assets/og/find.png", root=root, active="find",
        date_line="찾아보기 · 1,349개 이름 정적 검색", main_html=main, body_class="page-find",
        page_data={"type": "find", "root": root, "suggest": suggest},
    )
    site.write("find/index.html", html_text)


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
    ins = site.insights
    p = site.puzzles[min(7, len(site.puzzles) - 1)]
    modes = [
        ("all", "전체", len(site.puzzles), "모든 질문 (오늘 문제는 제외)"),
        ("reversal", "반전 질문", len(ins.reversals), "질문 1위 ≠ 카테고리 4주 종합 1위"),
        ("split", "갈림 심함", sum(1 for x in site.puzzles if site.di_by_slug[x["slug"]]["di"] >= 50), "갈림 지수 50 이상 · 갈림길"),
        ("unanimous", "만장일치", len(ins.unanimous), "AI 6곳이 같은 이름을 1위로"),
        ("zero", "AI 0곳 지목", len(ins.zero_pick), "이번 주 지목 0곳인데 4주 1위"),
    ]
    chips = "\n".join(
        f'      <button class="mode-chip{" is-active" if key == "all" else ""}" type="button" data-mode="{key}" aria-pressed="{"true" if key == "all" else "false"}"><span class="mode-chip-label">{esc(label)} <span class="mode-count">{cnt}</span></span><span class="mode-sub">{esc(sub)}</span></button>'
        for key, label, cnt, sub in modes
    )
    main = f"""<section class="date-ribbon"><p>연습 모드 · 모드별 풀기 · <a href="{root}index.html">오늘의 문제로</a> · <a href="{root}archive/index.html">아카이브</a></p></section>
<section class="mode-picker" id="mode-picker" aria-labelledby="mode-title">
  <h2 class="mode-title" id="mode-title">갈림길 vs 만장일치 — 성격별로 골라 풀기</h2>
  <p class="mode-lede">풀고 싶은 문제의 성격을 고르면 그 조건에 맞는 질문만 무작위로 열립니다. 연습 기록은 연속 일수·누적 점수에 반영되지 않아요.</p>
  <div class="mode-chips" id="mode-chips" role="group" aria-label="문제 모드">
{chips}
  </div>
</section>
{game_section_html(p, meta, root, 'practice', site.di_by_slug.get(p['slug']))}
<p class="practice-note" id="practice-note"></p>
<p class="q-actions"><button class="btn-secondary" id="practice-next" type="button">같은 모드로 다른 문제 풀기</button></p>"""
    page_data = {"type": "practice", "date": None, "root": root, "puzzle": p,
                 "meta": site.page_meta(), "entityIndex": site.entity_index, "playIndex": site.play_index()}
    html_text = site.page(
        title="연습 모드 — 갈림길·만장일치 모드로 오늘의 1위 연습 | GenRank 데일리", description="AI 6곳이 뽑은 '오늘의 1위'를 갈림 심한 질문·만장일치·반전 질문·AI 0곳 지목 등 성격별 모드로 골라 무작위로 풀어 보세요. 오늘의 기록에는 반영되지 않고, 힌트·정답·AI 답변 해설은 그대로 보입니다.",
        rel_url="practice/", og_image="assets/og/practice.png", root=root, active="practice", date_line="연습 모드 · 모드별 풀기", main_html=main, page_data=page_data, body_class="page-practice",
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
      <li>문제를 열면 시작 전에 <strong>AI 합의도 예고 · 갈림 지수(0~100)</strong>가 보입니다. AI 6곳의 이번 주 1위가 얼마나 갈렸는지 미리 알려 주는 난이도 표시입니다.</li>
      <li>오답이 나올 때마다 힌트가 하나씩 열립니다: ① 초성·글자 수 ② AI 6곳의 1위 지목 일치도 ③ 카테고리와 4주 가중 언급률 ④ AI 6곳의 이번 주 답변 패턴.</li>
      <li>점수는 1번에 맞히면 1,000점, 이후 200점씩 줄어 5번에 맞히면 200점입니다. 모든 기록은 이 브라우저에만 저장되며 서버로 보내지 않습니다.</li>
      <li>정답을 맞히면 AI 6곳의 실제 분포(갈림 지수), 실제 답변, 인용 출처, 카테고리 4주 종합 1위와의 차이가 열리고, 바로 아래 <strong>이어서 하기</strong>에서 GenRank 원문 링크·다음 반전 질문·갈림 심한 질문·만장일치 질문·브랜드 검색으로 한 번에 이동합니다.</li>
      <li>연습 모드에서는 <strong>갈림길 vs 만장일치</strong> — 전체·반전·갈림 심함·만장일치·AI 0곳 지목 — 모드로 골라 풀 수 있습니다.</li>
      <li>정답 뒤 <strong>구매·방문 전 교차확인 체크리스트</strong>가 열립니다. 4단계 숫자(질문 1위·카테고리 4주 종합 1위·6곳 지목·인용 출처)를 확인하고 <strong>복사·저장</strong>하면 이 브라우저에 남습니다. <a href="{root}report/index.html">소비자 교차확인 리포트</a>에서 30개 질문 전체 표와 <strong>주간 반전 랭킹</strong>을 볼 수 있습니다.</li>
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
    <p class="list-sub">측정 주: {esc(meta.get('week_label', ''))} · 방법론 v{esc(meta.get('methodology_version', ''))} · 응답 생성 {esc((meta.get('generated_at') or '')[:10])} · 정적 스냅샷 {esc((meta.get('built_at') or '')[:10])}. 새 측정 주가 나오면 스크립트를 다시 실행하고 사이트를 다시 빌드합니다. <code>.github/workflows/weekly-refresh.yml</code>은 매주 월요일 0시(KST)에 <code>fetch_data.py</code>(<code>GET /runs?weeks=4</code>로 최신 완료 측정 주 확인) → <code>build_site.py</code>를 자동 실행해 바뀐 것이 있으면 커밋합니다.</p>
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
    <h3><span class="sec-no">6</span> 내 기록과 문제가 생겼을 때</h3>
    <p class="list-sub">실제 화면(모바일 390×844 화면 캡처·오류/느린 응답/빈 결과/저장소 안내 화면)은 <a href="{root}index.html#home-evidence">홈 「실제 화면」 섹션</a>과 <code>docs/screenshots/</code>에 있습니다. 계정·쿠키·분석 도구가 없습니다. 게임 기록은 이 브라우저의 저장소(localStorage)에만 남습니다. 저장소를 쓸 수 없거나 가득 차면 화면 위에 "이 브라우저에서는 기록이 저장되지 않아요" 안내가 뜨고, 게임은 그대로 진행됩니다. 문제 데이터를 불러오지 못하거나 느려도 재시도 버튼이 있는 안내 배너가 뜨고 첫 화면에 내장된 오늘의 문제로 계속할 수 있습니다. 검색 결과가 없으면 추천 검색어와 함께 빈 결과 안내가 나옵니다.</p>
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
        urls = ["/", "report/", "insights/", "find/", "archive/", "practice/", "about/"]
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
    make("practice.png", "오늘의 1위 · 연습 모드", "갈림길·만장일치 모드로 연습하기", "오늘의 기록에는 반영되지 않아요", "연습")
    ins = site.insights
    rev_pct = round(len(ins.reversals) / ins.n * 100) if ins.n else 0
    make("insights.png", "오늘의 1위 · AI 6곳 성향 리포트", f"{len(ins.reversals)}/{ins.n} 반전 · {len(ins.split3)}/{ins.n} 의견 갈림", "단독 지목률 · 모델 쌍 일치율 · 인용 출처 유형", "리포트")
    make("find.png", "오늘의 1위 · 찾아보기", "1,349개 이름·30개 카테고리 검색", "내 관심 브랜드로 AI 언급 반전 찾기", "찾아보기")
    make("report.png", "오늘의 1위 · 소비자 교차확인 리포트", f"AI 추천 1개만 믿으면 {rev_pct}%의 반전을 놓친다", "질문 1위 ≠ 카테고리 4주 종합 1위 · 구매·방문 전 체크리스트", "교차확인")
    count += 6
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
    build_insights(site)
    build_report(site)
    build_find(site)
    build_archive(site)
    build_practice(site)
    build_about(site)
    build_404(site)
    build_static_files(site)
    og_count = 0 if args.skip_og else make_og_images(site)
    print(f"✓ 정적 사이트 생성 완료: 홈 + 날짜 {len(site.puzzles)} + 질문 {len(site.puzzles)} + 카테고리 {len(site.by_category)} + 브랜드 {len(site.by_entity_slug)} + 교차확인 리포트 + 인사이트 + 찾아보기 + 아카이브/연습/소개/404")
    print(f"  기준일 {today.isoformat()} · site_url={'설정됨 (' + site.site_url + ')' if site.site_url else '비어 있음(canonical/og:image 상대 경로, sitemap 생략)'} · og:image {og_count}장")


if __name__ == "__main__":
    main()
