#!/usr/bin/env python3
"""GenRank.com API v2 -> data/puzzles.json

「오늘의 1위」의 문제 데이터를 만드는 빌드 타임 스크립트.

- API 키는 환경변수 GENRANK_API_KEY 에서만 읽습니다. 키 값은 파일·로그·빌드 결과물 어디에도 쓰지 않습니다.
- 응답은 data/raw/ 에 그대로 저장하고(캐시), 그 응답으로 data/puzzles.json 을 만듭니다.
- 새 측정 주가 나오면 같은 명령을 다시 실행하면 됩니다(기본값: 온라인 재수집).
- 인터넷 없이 저장된 응답으로만 다시 만들려면:  python3 scripts/fetch_data.py --offline

사용:
  GENRANK_API_KEY=... python3 scripts/fetch_data.py            # 온라인 재수집 + 퍼즐 생성
  GENRANK_API_KEY=... python3 scripts/fetch_data.py --reuse    # 없는 응답만 받아오기
  python3 scripts/fetch_data.py --offline                      # 저장된 응답으로만 생성

GenRank.com Data — 출처: GenRank.com (https://www.genrank.com)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

BASE_URL = "https://www.genrank.com/api/v2"
API_LANGUAGE = "ko"
MIN_REQUEST_INTERVAL = 2.1  # 대회용 키 한도: 분당 30건
CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
RAW_DIR = os.path.join(REPO_DIR, "data", "raw")
OUT_PATH = os.path.join(REPO_DIR, "data", "puzzles.json")
CONFIG_PATH = os.path.join(SCRIPT_DIR, "site_config.json")
CURATION_PATH = os.path.join(SCRIPT_DIR, "curation.json")


# --------------------------------------------------------------------------- #
# HTTP (API 키는 요청 헤더에만 쓰고 절대 출력하지 않는다)
# --------------------------------------------------------------------------- #

class Api:
    def __init__(self, key: str | None, offline: bool, reuse: bool):
        self.key = key
        self.offline = offline
        self.reuse = reuse
        self._last = 0.0
        self.calls = 0
        self.cache_reads = 0
        self.quota_left = None

    def _pace(self):
        gap = time.time() - self._last
        if gap < MIN_REQUEST_INTERVAL:
            time.sleep(MIN_REQUEST_INTERVAL - gap)
        self._last = time.time()

    def get(self, path: str, params: dict | None, cache_rel: str, required: bool = True):
        """GET one API route, cache the JSON body under data/raw/<cache_rel>."""
        cache_path = os.path.join(RAW_DIR, cache_rel)
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        if self.offline or (self.reuse and os.path.exists(cache_path)):
            self.cache_reads += 1
            if os.path.exists(cache_path):
                with open(cache_path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            if self.offline:
                if required:
                    raise SystemExit(f"[offline] 캐시 파일이 없습니다: {cache_rel}")
                return None
        if not self.key:
            raise SystemExit(
                "GENRANK_API_KEY 환경변수가 비어 있습니다. 키를 환경변수로 넘기거나 --offline 으로 캐시를 쓰세요."
            )
        query = ("?" + urllib.parse.urlencode(params)) if params else ""
        url = f"{BASE_URL}{path}{query}"
        headers = {"Authorization": f"Bearer {self.key}", "Accept": "application/json"}
        last_err = None
        for attempt in range(5):
            self._pace()
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=60) as res:
                    body = res.read().decode("utf-8")
                    data = json.loads(body)
                    self.calls += 1
                    q = res.headers.get("X-Quota-Remaining")
                    if q is not None:
                        self.quota_left = q
                    with open(cache_path, "w", encoding="utf-8") as fh:
                        json.dump(data, fh, ensure_ascii=False)
                    return data
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "ignore")
                if exc.code == 429:
                    wait = 15
                    try:
                        wait = int(json.loads(body).get("retry_after_seconds", 15)) + 1
                    except Exception:
                        pass
                    print(f"  · 429 한도 대기 {wait}s ({path})", flush=True)
                    time.sleep(wait)
                    last_err = f"HTTP 429"
                    continue
                last_err = f"HTTP {exc.code}: {body[:180]}"
                if exc.code in (400, 401, 403, 404):
                    break
                time.sleep(3)
            except Exception as exc:  # network error
                last_err = repr(exc)
                time.sleep(3)
        msg = f"API 요청 실패 {path}{query}: {last_err}"
        if required:
            raise SystemExit(msg)
        print("  ! " + msg, file=sys.stderr)
        return None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def norm_name(s: str) -> str:
    """답안 비교용 정규화: 공백·문장부호·대소문자 무시."""
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[\s\(\)\[\]{}·.,\-_/&+'\u2019\"“”:;!?~·]", "", s)
    return s


def normalize_entity_key(name: str) -> str:
    """GenRank 엔터티 페이지 주소용 슬러그(한글 유지)."""
    return urllib.parse.quote(name.strip().replace(" ", "-"), safe="")


def initials_of(name: str) -> str:
    """초성 힌트. 한글 음절은 초성, 영문/숫자 토막은 첫 글자 + '·' 나머지."""
    out = []
    for token in name.split():
        if re.search(r"[가-힣]", token):
            buf = []
            for ch in token:
                code = ord(ch)
                if 0xAC00 <= code <= 0xD7A3:
                    buf.append(CHOSEONG[(code - 0xAC00) // 588])
                elif ch.isdigit():
                    buf.append(ch)
                elif ch.isalpha():
                    buf.append(ch.upper())
            out.append("".join(buf))
        else:
            letters = [c for c in token if c.isalnum()]
            if not letters:
                continue
            if len(letters) == 1:
                out.append(letters[0].upper())
            else:
                out.append(letters[0].upper() + "·" * (len(letters) - 1))
    return " ".join(out)


def count_letters(name: str) -> int:
    return len([c for c in name if c.isalnum()])


def josa(word: str, kind: str) -> str:
    """한국어 조사 선택(받침 유무). 영문·숫자 이름은 읽는 소리를 따지지 않고 무받침으로 둔다."""
    if not word:
        return {"을": "를", "은": "는", "이": "가", "과": "와"}[kind]
    pairs = {"을": ("을", "를"), "은": ("은", "는"), "이": ("이", "가"), "과": ("과", "와")}
    with_b, without_b = pairs[kind]
    last = word[-1]
    if "가" <= last <= "힣":
        return with_b if (ord(last) - 0xAC00) % 28 != 0 else without_b
    if last.isdigit():
        return with_b if last in "013678" else without_b
    return without_b


def genrank_week(week_start: str) -> str:
    """GenRank.com의 주차 표기(예: 2026-12-20 측정 주 → 2026-52). 측정 주의 월요일(week_start+1일)의 ISO 주차를 쓴다."""
    d = dt.date.fromisoformat(week_start) + dt.timedelta(days=1)
    iso = d.isocalendar()
    return f"{iso.year}-{iso.week:02d}"


def ko_weekday(date_str: str) -> str:
    d = dt.date.fromisoformat(date_str)
    return WEEKDAYS_KO[d.weekday()]


def date_label_ko(date_str: str) -> str:
    d = dt.date.fromisoformat(date_str)
    return f"{d.month}월 {d.day}일 ({ko_weekday(date_str)})"


def score_display(score: float) -> str:
    return f"{score:.1f}"


def clean_text(text: str) -> str:
    text = text or ""
    text = text.replace("[강조 표시 시작]", "").replace("[강조 표시 끝]", "")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = text.replace("#", "").replace("|", " · ")
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"-{2,}", "", text)
    text = text.replace("···", "·")
    text = re.sub(r"\s*·(\s*·)+\s*", " · ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^\s*·\s*|\s*·\s*$", "", text)
    return text


def excerpt_of(text: str, limit: int = 220) -> str:
    t = clean_text(text)
    if len(t) <= limit:
        return t
    cut = t[:limit]
    for mark in (". ", "! ", "? ", "다. ", "요. ", "。"):
        idx = cut.rfind(mark)
        if idx >= limit * 0.55:
            return cut[: idx + len(mark)].strip()
    return cut.rstrip() + "…"


def is_genrank_domain(domain: str) -> bool:
    d = (domain or "").lower()
    return d == "genrank.com" or d.endswith(".genrank.com")


# --------------------------------------------------------------------------- #
# Fetch step
# --------------------------------------------------------------------------- #

def fetch_all(api: Api, curation: dict) -> dict:
    """모든 원본 응답을 data/raw/ 아래에 준비한다."""
    models = api.get("/models", {"language": API_LANGUAGE}, "meta/models.json")
    runs = api.get("/runs", {"language": API_LANGUAGE, "weeks": 4}, "meta/runs.json")
    categories = api.get("/categories", {"language": API_LANGUAGE, "limit": 1000}, "meta/categories.json")

    entries = curation["entries"]
    for e in entries:
        slug = e["slug"]
        api.get(f"/questions/{urllib.parse.quote(slug)}/results", {"language": API_LANGUAGE}, f"questions/{slug}.json")
    for e in entries:
        eid = e["answer_entity_id"]
        api.get(f"/entities/{urllib.parse.quote(eid)}", {"language": API_LANGUAGE}, f"entities/{eid}.json")

    # 카테고리별 4주 종합 순위 & 질문 목록(메타데이터)
    cat_keys = sorted({cat_of_question_slug(slug) for slug in (e["slug"] for e in entries)})
    question_meta_path = os.path.join(RAW_DIR, "question_meta.json")
    existing_meta = {}
    if os.path.exists(question_meta_path):
        try:
            existing_meta = json.load(open(question_meta_path, encoding="utf-8"))
        except Exception:
            existing_meta = {}
    wanted = {e["slug"] for e in entries}
    new_meta = {}
    for key in cat_keys:
        api.get(f"/categories/{urllib.parse.quote(key)}/rankings", {"language": API_LANGUAGE, "limit": 100}, f"rankings/{key}.json")
        if api.offline:
            for q in existing_meta.values():
                pass
            continue
        qlist = api.get(f"/categories/{urllib.parse.quote(key)}/questions", {"language": API_LANGUAGE, "limit": 200}, f"question_lists/{key}.json", required=False)
        if qlist:
            for q in qlist.get("questions", []):
                if q.get("slug") in wanted:
                    new_meta[q["slug"]] = {k: q.get(k) for k in ("id", "slug", "text", "intent", "topic", "status", "first_measured_week", "weeks_measured")}
    if api.offline:
        new_meta = {k: v for k, v in existing_meta.items() if k in wanted}
    if len(new_meta) < len(wanted):
        for k, v in existing_meta.items():
            if k in wanted and k not in new_meta:
                new_meta[k] = v
    with open(question_meta_path, "w", encoding="utf-8") as fh:
        json.dump({k: new_meta[k] for k in sorted(new_meta)}, fh, ensure_ascii=False, indent=1)

    return {
        "models": models,
        "runs": runs,
        "categories": categories,
        "question_meta": new_meta,
        "api_calls": api.calls,
        "cache_reads": api.cache_reads,
        "quota_left": api.quota_left,
    }


def cat_of_question_slug(slug: str) -> str:
    """큐레이션 JSON의 cat 누락 시 보정용(질문 원문 캐시에서 카테고리 읽기)."""
    p = os.path.join(RAW_DIR, "questions", f"{slug}.json")
    if os.path.exists(p):
        d = json.load(open(p, encoding="utf-8"))
        cats = d.get("question", {}).get("categories") or []
        if cats:
            return cats[0]
    raise SystemExit(f"질문 원문 캐시에서 카테고리를 찾지 못했습니다: {slug}")


# --------------------------------------------------------------------------- #
# Build puzzles.json
# --------------------------------------------------------------------------- #

def build_puzzles(curation: dict, config: dict, fetched: dict) -> dict:
    models_doc = json.load(open(os.path.join(RAW_DIR, "meta", "models.json"), encoding="utf-8"))
    runs_doc = json.load(open(os.path.join(RAW_DIR, "meta", "runs.json"), encoding="utf-8"))
    categories_doc = json.load(open(os.path.join(RAW_DIR, "meta", "categories.json"), encoding="utf-8"))
    question_meta = fetched.get("question_meta") or {}
    if not question_meta:
        qp = os.path.join(RAW_DIR, "question_meta.json")
        if os.path.exists(qp):
            question_meta = json.load(open(qp, encoding="utf-8"))

    panel = [m for m in models_doc["models"] if not m.get("retired")]
    panel_sorted = sorted(panel, key=lambda m: -m["weight"])
    weights = {m["model_id"]: m["weight"] for m in panel}
    display_names = config.get("model_display_names", {})
    def model_label(m: dict) -> str:
        return display_names.get(m["model_id"], m["name"])

    model_name = {m["model_id"]: model_label(m) for m in panel}

    cats: dict = {c["key"]: c for c in categories_doc["categories"]}

    def cat_path(key: str) -> list[dict]:
        chain = []
        cur = cats.get(key)
        guard = 0
        while cur and guard < 8:
            chain.append({"key": cur["key"], "name": cur["name_ko"]})
            cur = cats.get(cur.get("parent_key")) if cur.get("parent_key") else None
            guard += 1
        return list(reversed(chain))

    # 최신 완료 주
    completed = [r for r in runs_doc.get("runs", []) if r.get("status") == "completed" and r.get("language") in (API_LANGUAGE, None)]
    completed.sort(key=lambda r: r["week_start"], reverse=True)
    week_start = completed[0]["week_start"] if completed else None

    puzzles = []
    entity_index: dict[str, str] = {}
    verification_mismatches = []

    for e in sorted(curation["entries"], key=lambda x: x["date"]):
        slug = e["slug"]
        qdoc = json.load(open(os.path.join(RAW_DIR, "questions", f"{slug}.json"), encoding="utf-8"))
        q = qdoc["question"]
        if not week_start:
            week_start = qdoc.get("week_start")
        ent_rows = qdoc.get("entities", [])
        ent_by_id = {x["id"]: x for x in ent_rows}
        ans_id = e["answer_entity_id"]
        if ans_id not in ent_by_id:
            raise SystemExit(f"[{slug}] 큐레이션한 정답 엔터티가 질문 응답에 없습니다: {ans_id}")
        ans_ent = ent_by_id[ans_id]

        # 엔터티 상세(별칭)
        ent_detail = json.load(open(os.path.join(RAW_DIR, "entities", f"{ans_id}.json"), encoding="utf-8"))
        aliases = [a for a in (ent_detail.get("entity", {}).get("aliases") or [])]
        display_name = e.get("display_answer") or ans_ent["name"]

        # ---- 4주 셀 집계 (현재 패널 6곳만) ----
        agg = defaultdict(lambda: {"mentions": 0, "trials": 0, "incl": 0.0, "comp": 0.0, "w_used": 0.0, "rank_sum": 0.0, "rank_n": 0})
        for c in qdoc.get("cells_4w", {}).get("cells", []):
            mid = c["model_id"]
            if mid not in weights:
                continue
            a = agg[c["entity_id"]]
            w = weights[mid]
            inc = (c["mentions"] / c["trials"]) if c["trials"] else 0.0
            mr = c.get("mean_rank")
            f = max(0.0, 1.0 - 0.1 * (mr - 1.0)) if (mr and c["mentions"] > 0) else 0.0
            a["mentions"] += c["mentions"]
            a["trials"] += c["trials"]
            a["incl"] += w * inc
            a["comp"] += w * inc * f
            a["w_used"] += w
            if mr and c["mentions"] > 0:
                a["rank_sum"] += mr * c["mentions"]
                a["rank_n"] += c["mentions"]
        if ans_id not in agg:
            agg[ans_id]  # ensure key exists

        def sort_key(item):
            eid, a = item
            return (-round(a["comp"], 5), -round(a["incl"], 5), -a["mentions"], a["rank_sum"] / a["rank_n"] if a["rank_n"] else 99, ent_by_id.get(eid, {}).get("name", ""))

        ranked = sorted(agg.items(), key=sort_key)
        mentioned_ids = [eid for eid, a in ranked if a["mentions"] > 0]
        if ranked and ranked[0][0] != ans_id:
            verification_mismatches.append({
                "slug": slug,
                "curated": ans_ent["name"],
                "derived_top": ent_by_id.get(ranked[0][0], {}).get("name"),
                "note": "큐레이션한 정답이 4주 점수 계산 1위와 달라 그대로 진행(GenRank 질문 페이지 확인값 우선)",
            })

        # 가중 언급률 기준 순위(힌트/피드백용)
        by_incl = sorted(
            [(eid, a) for eid, a in agg.items() if a["mentions"] > 0],
            key=lambda kv: (-round(kv[1]["incl"], 5), -round(kv[1]["comp"], 5), -kv[1]["mentions"], ent_by_id.get(kv[0], {}).get("name", "")),
        )
        incl_rank = {eid: i for i, (eid, _) in enumerate(by_incl, 1)}
        ans_agg = agg[ans_id]
        weighted_pct = round(ans_agg["incl"] * 100, 1)
        second = None
        for eid, a in by_incl:
            if eid != ans_id:
                second = (eid, a)
                break
        gap_pct = round((ans_agg["incl"] - second[1]["incl"]) * 100, 1) if second else None
        n_entities = len(by_incl)

        # ---- 이번 주 응답 6곳 ----
        resp_by_model = {r["model_id"]: r for r in qdoc.get("responses", [])}
        top1_counts = defaultdict(int)
        top1_weight = defaultdict(float)
        pick_of = {}
        for m in panel_sorted:
            r = resp_by_model.get(m["model_id"])
            if not r or r.get("status") != "ok":
                pick_of[m["model_id"]] = None
                continue
            ents = sorted([x for x in r.get("entities", []) if x.get("rank")], key=lambda x: x["rank"])
            pick = ents[0] if ents else None
            pick_of[m["model_id"]] = pick
            if pick:
                top1_counts[pick["id"]] += 1
                top1_weight[pick["id"]] += weights[m["model_id"]]
        top1_answer = top1_counts.get(ans_id, 0)
        top1_weight_pct = round(top1_weight.get(ans_id, 0.0) / (sum(weights.values()) or 1) * 100, 1)
        distinct_top1 = len([k for k, v in top1_counts.items() if v > 0])

        def ent_url(x: dict) -> str:
            return config["source_entity_url_template"].format(slug=urllib.parse.quote(x.get("slug") or x["id"]))

        model_rows = []
        other_picks = []
        all_citations = []
        for m in panel_sorted:
            r = resp_by_model.get(m["model_id"])
            row = {
                "model_id": m["model_id"],
                "name": model_label(m),
                "api_name": m["name"],
                "provider": m.get("provider", ""),
                "weight_pct": round(m["weight"] * 100),
                "status": (r or {}).get("status", "missing"),
            }
            if r and r.get("status") == "ok":
                ents = sorted([x for x in r.get("entities", []) if x.get("rank")], key=lambda x: x["rank"])
                pick = ents[0] if ents else None
                row["pick"] = {"name": pick["name"], "slug": pick.get("slug"), "url": ent_url(pick), "is_answer": bool(pick and pick["id"] == ans_id)} if pick else None
                row["top_entities"] = [{"name": x["name"], "rank": x["rank"]} for x in ents[:3]]
                row["excerpt"] = excerpt_of(r.get("response_text", ""))
                cites = []
                seen_dom = set()
                for c in r.get("citations", []):
                    dom = c.get("domain") or ""
                    if is_genrank_domain(dom) or dom in seen_dom:
                        continue
                    seen_dom.add(dom)
                    cites.append({"domain": dom, "url": c.get("url"), "title": c.get("title") or dom})
                    all_citations.append({"domain": dom, "url": c.get("url"), "title": c.get("title") or dom, "model": model_label(m)})
                    if len(cites) >= 2:
                        break
                row["citations"] = cites
                if pick and pick["id"] != ans_id:
                    other_picks.append({"model": model_label(m), "name": pick["name"]})
            model_rows.append(row)

        # 인용 출처 병합(도메인 기준)
        cite_map = {}
        for c in all_citations:
            d = c["domain"]
            if d not in cite_map:
                cite_map[d] = {"domain": d, "url": c["url"], "title": c["title"], "models": [], "count": 0}
            if c["model"] not in cite_map[d]["models"]:
                cite_map[d]["models"].append(c["model"])
            cite_map[d]["count"] += 1
        citations_merged = sorted(cite_map.values(), key=lambda x: (-x["count"], x["domain"]))[:6]

        # ---- 카테고리 ----
        cat_key = (q.get("categories") or [None])[0]
        cat = cats.get(cat_key, {"key": cat_key, "name_ko": cat_key})
        path = cat_path(cat_key)
        path_text = " › ".join(p["name"] for p in path)
        rk_doc = json.load(open(os.path.join(RAW_DIR, "rankings", f"{cat_key}.json"), encoding="utf-8"))
        rk_rows = rk_doc.get("rankings", [])
        rk_by_id = {x["id"]: x for x in rk_rows}
        cat_top = rk_rows[0] if rk_rows else None
        ans_cat_row = rk_by_id.get(ans_id)
        cat_top_url = config["source_category_url_template"].format(key=cat_key)
        cat_week_start = rk_doc.get("week_start", week_start)
        cat_week_no = genrank_week(cat_week_start)
        cat_week_url = config["source_category_week_url_template"].format(week=cat_week_no, key=cat_key)
        cat_url_ok = f"{config['source_url']}/c/{cat_key}"  # 미사용(참고)
        category = {
            "key": cat_key,
            "name": cat["name_ko"],
            "path": path,
            "path_text": path_text,
            "url": cat_top_url,
            "week_url": cat_week_url,
            "week_start": cat_week_start,
            "week_no": cat_week_no,
            "total_brands": rk_doc.get("total", len(rk_rows)),
            "top": [
                {"rank": x["rank"], "id": x["id"], "name": x["name"], "slug": x.get("slug"), "score": round(x["score"], 1), "url": ent_url(x), "is_answer": x["id"] == ans_id}
                for x in rk_rows[:10]
            ],
        }
        is_reversal = bool(cat_top and cat_top["id"] != ans_id)
        category_rank = {
            "rank": ans_cat_row["rank"] if ans_cat_row else None,
            "score": round(ans_cat_row["score"], 1) if ans_cat_row else None,
            "total": rk_doc.get("total", len(rk_rows)),
            "is_leader": bool(cat_top and cat_top["id"] == ans_id),
            "in_top100": ans_cat_row is not None,
        }

        # ---- 힌트 / 반전 해설 ----
        initials = initials_of(display_name)
        letters = count_letters(display_name)
        is_english = not re.search(r"[가-힣]", display_name)
        initial_display = f"{initials} · {'영문 ' if is_english else ''}{letters}글자"
        runner_entity = ent_by_id.get(second[0]) if second else None
        runner_name = runner_entity["name"] if runner_entity else None
        runner_pct = round(second[1]["incl"] * 100, 1) if second else None
        runner_initials = initials_of(runner_name) if runner_name else None
        cat_leader_name = cat_top["name"] if cat_top else None
        cat_leader_score = round(cat_top["score"], 1) if cat_top else None

        if top1_answer == 6:
            agree_label = "만장일치"
            agree_summary = f"이번 주 AI 6곳 모두 이 질문의 1위로 '{display_name}'{josa(display_name, '을')} 꼽았습니다."
            hint_agreement = f"이번 주 AI 6곳 모두 이 이름을 1위로 꼽았습니다(가중 100%). 만장일치입니다."
        elif top1_answer == 0:
            agree_label = "1위 지목 0곳"
            agree_summary = f"이번 주 AI 6곳 중 '{display_name}'{josa(display_name, '을')} 첫 번째로 꼽은 곳은 한 곳도 없었습니다. 6곳의 1위 지목은 {distinct_top1}가지로 갈렸습니다."
            hint_agreement = f"이번 주 AI 6곳 중 이 이름을 1위로 꼽은 곳은 0곳입니다. 6곳의 1위 지목은 {distinct_top1}가지로 갈렸습니다."
        else:
            agree_label = "다수 1위" if top1_answer >= 4 else "의견 갈림"
            agree_summary = f"이번 주 AI 6곳 중 {top1_answer}곳이 '{display_name}'{josa(display_name, '을')} 1위로 꼽았고, {6 - top1_answer}곳은 다른 이름을 꼽았습니다."
            hint_agreement = f"이번 주 AI 6곳 중 {top1_answer}곳이 이 이름을 1위로 꼽았습니다(가중 {top1_weight_pct}%). 6곳의 1위 지목은 모두 {distinct_top1}가지입니다."

        cat_hint = (
            f"카테고리 4주 종합 1위는 다른 이름입니다." if is_reversal else "카테고리 4주 종합 1위와 같은 이름입니다."
        )
        hint_stats = (
            f"카테고리: {path_text}. 4주간 AI 답변 {ans_agg['trials']}개 중 {ans_agg['mentions']}개가 이 이름을 언급(가중 언급률 {weighted_pct}%). "
            f"이 질문에 나온 이름 {n_entities}개 중 1위, 2위 '{runner_initials or runner_name}'와 {gap_pct}%p 차이. {cat_hint}"
        )

        pattern_items = []
        for m in panel_sorted:
            pick = pick_of.get(m["model_id"])
            if pick is None:
                continue
            if pick["id"] == ans_id:
                pattern_items.append(f"{model_label(m)} → 정답")
            else:
                pattern_items.append(f"{model_label(m)} → {pick['name']}")
        hint_pattern = "AI 6곳의 이번 주 1위 지목: " + " / ".join(pattern_items)
        if runner_name:
            hint_pattern += f". 가장 많이 언급된 다른 이름은 {runner_name}."

        # twist
        if is_reversal and top1_answer == 6:
            twist_title = "AI 6곳 만장일치 1위, 그런데 카테고리 종합 1위는 따로"
        elif is_reversal and top1_answer == 0:
            twist_title = "AI 6곳의 1위 지목은 0곳, 그래도 이 질문의 1위"
        elif is_reversal:
            twist_title = "질문 1위와 카테고리 4주 종합 1위가 갈렸다"
        elif top1_answer == 6:
            twist_title = "AI 6곳 만장일치, 카테고리 종합 1위도 같은 이름"
        else:
            twist_title = "질문 1위가 카테고리 4주 종합 1위와 같은 이름"

        agree_detail = ""
        if top1_answer == 6:
            agree_detail = f"이번 주 AI 6곳은 모두 이 질문의 1위로 '{display_name}'{josa(display_name, '을')} 꼽았습니다."
        elif top1_answer == 0:
            agree_detail = f"이번 주 AI 6곳 중 '{display_name}'{josa(display_name, '을')} 1위로 꼽은 곳은 한 곳도 없었고, 1위 지목은 {distinct_top1}가지로 갈렸습니다."
        else:
            agree_detail = f"이번 주 AI 6곳 중 {top1_answer}곳만 '{display_name}'{josa(display_name, '을')} 1위로 꼽았습니다."
        if is_reversal:
            rank_txt = f"{category_rank['rank']}위({score_display(ans_cat_row['score'])}점)" if ans_cat_row else "100위 밖"
            twist_body = (
                f"GenRank 질문 페이지에서 이 질문의 1위는 '{display_name}'입니다(4주간 AI 답변 {ans_agg['trials']}개 중 {ans_agg['mentions']}개 언급). "
                f"{agree_detail} 그런데 '{cat['name_ko']}' 카테고리 4주 종합 1위는 {cat_leader_name}({score_display(cat_leader_score)}점)이고, "
                f"'{display_name}'{josa(display_name, '은')} {rank_txt}입니다. 질문 하나의 답과 카테고리를 4주 합산한 순위는 다를 수 있습니다."
            )
        else:
            rank_txt = f"{category_rank['rank']}위" if category_rank["rank"] else "1위"
            twist_body = (
                f"'{cat['name_ko']}' 카테고리 4주 종합 1위도 '{display_name}'({score_display(cat_leader_score)}점)입니다. "
                f"{agree_detail} 4주간 AI 답변 {ans_agg['trials']}개 중 {ans_agg['mentions']}개가 이 이름을 언급했습니다."
            )
        twist = {
            "type": "reversal" if is_reversal else "same",
            "agreement": "unanimous" if top1_answer == 6 else ("zero" if top1_answer == 0 else ("divided" if distinct_top1 >= 3 else "majority")),
            "label": ("반전 · " if is_reversal else "") + agree_label,
            "title": twist_title,
            "body": twist_body,
        }

        # guess index (정규화 이름 -> 순위/언급)
        guess_index = {}
        for eid, a in by_incl:
            nm = ent_by_id.get(eid, {}).get("name") or eid
            guess_index[norm_name(nm)] = {
                "name": nm,
                "rank": incl_rank.get(eid),
                "weighted_pct": round(a["incl"] * 100, 1),
                "mentions": a["mentions"],
                "trials": a["trials"],
                "is_leader": bool(cat_top and cat_top["id"] == eid),
            }
            entity_index.setdefault(norm_name(nm), nm)
        # 엔터티 별칭도 피드백 인식용으로 추가(정답 엔터티 제외 — 정답 판정은 accept 쪽에서)
        for al in aliases:
            if al and norm_name(al) and norm_name(al) not in guess_index:
                entity_index.setdefault(norm_name(al), al.strip())

        accept = {norm_name(x) for x in [ans_ent["name"], display_name, ans_ent.get("slug") or ""] + aliases if x and norm_name(x)}

        # entity url
        answer_url = config["source_entity_url_template"].format(slug=urllib.parse.quote(ans_ent.get("slug") or ans_ent["id"]))

        q_meta = question_meta.get(slug, {})
        puzzle = {
            "no": e["no"],
            "date": e["date"],
            "date_label": date_label_ko(e["date"]),
            "weekday": ko_weekday(e["date"]),
            "slug": slug,
            "path": f"d/{e['date']}/",
            "question": {
                "slug": slug,
                "text": q["text"],
                "url": config["source_question_url_template"].format(slug=slug),
                "intent": q_meta.get("intent"),
                "weeks_measured": q_meta.get("weeks_measured"),
                "first_measured_week": q_meta.get("first_measured_week"),
            },
            "category": category,
            "answer": {
                "id": ans_id,
                "name": ans_ent["name"],
                "display_name": display_name,
                "slug": ans_ent.get("slug"),
                "url": answer_url,
                "aliases": aliases,
                "accept": sorted(accept),
                "initials": initials,
                "initials_display": initial_display,
                "letters": letters,
                "is_english": is_english,
            },
            "winner_stats": {
                "mentions": ans_agg["mentions"],
                "trials": ans_agg["trials"],
                "weighted_pct": weighted_pct,
                "second_name": runner_name,
                "second_pct": runner_pct,
                "gap_pct": gap_pct,
                "entities_mentioned": n_entities,
            },
            "category_rank": category_rank,
            "is_reversal": is_reversal,
            "models": model_rows,
            "agreement": {
                "top1_answer": top1_answer,
                "top1_weight_pct": top1_weight_pct,
                "distinct_top1": distinct_top1,
                "label": agree_label,
                "summary": agree_summary,
                "other_picks": other_picks,
            },
            "hints": {
                "initial": initial_display,
                "agreement": hint_agreement,
                "stats": hint_stats,
                "pattern": hint_pattern,
            },
            "twist": twist,
            "citations": citations_merged,
            "guess_index": guess_index,
            "links": {
                "question": config["source_question_url_template"].format(slug=slug),
                "category": cat_top_url,
                "category_week": cat_week_url,
                "entity": answer_url,
            },
        }
        puzzles.append(puzzle)

    week_date = dt.date.fromisoformat(week_start) if week_start else None
    week_label = f"{week_date.year}년 {week_date.month}월 {week_date.day}일 측정 주" if week_date else ""
    week_no = genrank_week(week_start) if week_start else ""

    # entity_index 정렬 (이름순)
    index_list = sorted(set(entity_index.values()), key=lambda s: (s.lower(), s))

    used_meta = {
        "week_start": week_start,
        "week_label": week_label,
        "methodology_version": qdoc.get("methodology_version") if puzzles else None,
        "total_puzzles": len(puzzles),
        "start_date": puzzles[0]["date"] if puzzles else curation.get("start_date"),
        "end_date": puzzles[-1]["date"] if puzzles else None,
    }
    # 모든 질문의 method version이 같다고 보고 첫 퍼즐 원문에서 읽는다
    first_q = json.load(open(os.path.join(RAW_DIR, "questions", f"{puzzles[0]['slug']}.json"), encoding="utf-8"))
    used_meta["methodology_version"] = first_q.get("methodology_version")
    used_meta["generated_at"] = (models_doc.get("meta") or {}).get("generated_at") or (runs_doc.get("meta") or {}).get("generated_at")

    out = {
        "meta": {
            "title": config["site_name"],
            "tagline": config["tagline"],
            "source_name": config["source_name"],
            "source_url": config["source_url"],
            "attribution": f"출처: {config['source_name']}",
            "api_docs_url": config["api_docs_url"],
            "week_start": used_meta["week_start"],
            "week_no": week_no,
            "week_label": used_meta["week_label"],
            "methodology_version": used_meta["methodology_version"],
            "generated_at": used_meta.get("generated_at"),
            "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "start_date": used_meta["start_date"],
            "end_date": used_meta["end_date"],
            "total_puzzles": used_meta["total_puzzles"],
            "disclaimer": "AI 6곳의 답변에서 이름이 언급된 빈도로 매긴 순위입니다. 제품이나 서비스의 품질, 실제 판매 순위가 아닙니다.",
            "weighted_note": "가중 언급률은 GenRank.com이 공개한 AI 서비스별 가중치로 계산한 4주 언급 비율입니다(GenRank 점수와는 다를 수 있음). 순위와 1위 이름은 GenRank.com 질문 페이지를 기준으로 했습니다.",
            "models": [
                {"model_id": m["model_id"], "name": m["name"], "provider": m.get("provider", ""), "weight": m["weight"], "weight_pct": round(m["weight"] * 100)}
                for m in panel_sorted
            ],
            "entity_index": index_list,
        },
        "puzzles": puzzles,
    }
    return out, verification_mismatches


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main():
    ap = argparse.ArgumentParser(description="GenRank API v2 -> data/puzzles.json")
    ap.add_argument("--offline", action="store_true", help="저장된 원본 응답(data/raw)만으로 puzzles.json을 만든다")
    ap.add_argument("--reuse", action="store_true", help="이미 받아 둔 응답은 건너뛰고 없는 것만 받는다")
    args = ap.parse_args()

    curation = json.load(open(CURATION_PATH, encoding="utf-8"))
    config = json.load(open(CONFIG_PATH, encoding="utf-8"))
    key = os.environ.get("GENRANK_API_KEY")
    api = Api(key, offline=args.offline, reuse=args.reuse)

    print("· GenRank API v2 데이터 준비" + (" (offline: 캐시 사용)" if args.offline else ""))
    fetched = fetch_all(api, curation)
    print(f"  요청 {api.calls}건 · 캐시 읽기 {api.cache_reads}건 · 남은 일일 한도 {api.quota_left}")

    out, mismatches = build_puzzles(curation, config, fetched)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))

    summary = {
        "source": config["source_name"],
        "source_url": config["source_url"],
        "api_base": BASE_URL,
        "language": API_LANGUAGE,
        "week_start": out["meta"]["week_start"],
        "methodology_version": out["meta"]["methodology_version"],
        "generated_at": out["meta"]["generated_at"],
        "built_at": out["meta"]["built_at"],
        "puzzles": len(out["puzzles"]),
        "api_calls_this_run": api.calls,
        "cache_reads_this_run": api.cache_reads,
        "quota_remaining_day": api.quota_left,
        "curation_verification": [
            {"no": e["no"], "date": e["date"], "slug": e["slug"], "verified_rank1_name": e.get("verified_rank1_name"), "verified_rank1_score": e.get("verified_rank1_score"), "verified_question_url": e.get("verified_question_url"), "verified_at": e.get("verified_at")}
            for e in sorted(curation["entries"], key=lambda x: x["date"])
        ],
        "endpoints": [
            "GET /models?language=ko",
            "GET /runs?language=ko&weeks=4",
            "GET /categories?language=ko&limit=1000",
            "GET /categories/{key}/questions?language=ko&limit=200",
            "GET /categories/{key}/rankings?language=ko&limit=100",
            "GET /questions/{slug}/results?language=ko",
            "GET /entities/{id}?language=ko",
        ],
        "derived_score_mismatches": mismatches,
        "notes": [
            "API 키는 환경변수 GENRANK_API_KEY로만 받고 저장하지 않는다.",
            "data/raw의 응답은 API가 준 그대로이며, data/puzzles.json은 그 응답으로 계산·정리한 것이다.",
            "1위(정답)는 GenRank.com 질문 페이지에 표시되는 1위를 2026-12-22에 직접 확인해 curation.json에 고정했다.",
            "출처: GenRank.com",
        ],
    }
    with open(os.path.join(RAW_DIR, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)

    print(f"✓ data/puzzles.json  ({os.path.getsize(OUT_PATH) / 1024:.0f} KB, {len(out['puzzles'])}일치 · {out['meta']['week_label']} · 방법론 v{out['meta']['methodology_version']})")
    if mismatches:
        print(f"! 파생 점수 1위가 큐레이션 정답과 다른 항목 {len(mismatches)}건(GenRank 질문 페이지 확인값 우선):")
        for m in mismatches:
            print("   -", m["slug"], "curated=", m["curated"], "derived=", m["derived_top"])


if __name__ == "__main__":
    main()
