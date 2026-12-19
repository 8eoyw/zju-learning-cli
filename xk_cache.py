#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["requests"]
# ///
"""選課快取。dump 只查詢；filter 只讀本機 JSON，不需要教務帳號。

uv run xk_cache.py dump --out courses.json --colleges 电气工程学院 --include-chalaoshi
zju zdbk xk selected --compact --json > selected.json
uv run xk_cache.py filter --cache courses.json --credits 1.5 --campus 玉泉 --against-selected selected.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import unicodedata
from contextlib import nullcontext
from pathlib import Path

import requests

import zju
from zju import ZjuError, zdbk_text

ENGINEERING = ("机械工程学院", "材料科学与工程学院", "能源工程学院", "电气工程学院", "建筑工程学院",
               "化学工程与生物工程学院", "光电科学与工程学院", "信息与电子工程学院", "控制科学与工程学院",
               "计算机科学与技术学院", "生物医学工程与仪器科学学院", "软件学院", "航空航天学院", "海洋学院")


def keywords(values):
    return [s.strip() for v in values for s in re.split("[,，]", v) if s.strip()]


class CacheChalaoshi(zju.Chalaoshi):
    """沿用選課 CLI 的同名教師比對，但不讀寫登入環境的索引或傳送 CAS cookie。"""

    def __init__(self, session: requests.Session, proxy: str | None):
        super().__init__(None)
        self.session = session
        session.trust_env = False
        proxy = proxy or next((os.environ[k] for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")
                               if os.environ.get(k)), None)
        if proxy:
            session.proxies.update(http=proxy, https=proxy)

    def fetch(self, url, **kwargs):
        try:
            r = self.session.get(url, timeout=(5, 20), **kwargs)
            r.raise_for_status()
            r.encoding = "utf-8"
            return r
        except requests.RequestException as e:
            raise ZjuError(f"查老師請求失敗：{type(e).__name__}") from e

    def _load(self):
        data = self.fetch(f"{zju.CHALAOSHI}/static/json/search.json").json()
        return {"teachers": data["teachers"], "colleges": {str(c["id"]): c["name"] for c in data.get("colleges", [])}}

    def course_gpa(self, course):
        if course not in self._gpa:
            r = self.fetch("https://api.chalaoshi.de/gpa", params={"course": course})
            self._gpa[course] = zju.parse_course_gpa(r.text)
        return self._gpa[course]


def dump(a):
    zb = zju.Zdbk()
    courses, seen = [], set()
    with (requests.Session() if a.include_chalaoshi else nullcontext()) as session:
        ch = CacheChalaoshi(session, a.proxy) if a.include_chalaoshi else None
        if ch:
            ch.index()
        for college in keywords(a.colleges or ENGINEERING):
            rows = zb.xk_search_all(college, "kkxy")
            zju.log(f"{college}：{len(rows)} 門")
            for course in rows:
                key = (course.get("kcdm"), course.get("xkkh"))
                if key in seen:
                    continue
                seen.add(key)
                sections = zb.xk_sections(course, college, "kkxy")
                if ch:
                    for s in sections:
                        s["teachers"] = ch.teachers(s, zdbk_text(course.get("kcmc")), zdbk_text(course.get("kkxy")))
                courses.append(zju.xk_compact({**course, "sections": sections}))

    # 完成所有分頁與教學班後才替換舊快取；格式與 sections --compact --json 一致。
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as folder:
        tmp = Path(folder) / "courses.json"
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(courses, f, ensure_ascii=False, separators=(",", ":"))
        tmp.replace(a.out)
    zju.log(f"已儲存 {len(courses)} 門課、{sum(len(c['sections']) for c in courses)} 個教學班：{a.out}")


# 一個時段 = (季, 星期 1..7, 節次, 單/雙)。每周展成兩筆，集合交集即衝堂。
Slot = tuple[str, int, int, str]
SEASONS = set("春夏秋冬")
WEEKDAY = r"(?:(?:星期|周|礼拜)(?P<day>[一二三四五六日天1-7])|(?P<short>[一二三四五六日天]))"
PERIODS = r"\d{1,2}(?:[-~至]\d{1,2})?(?:[,、]\d{1,2}(?:[-~至]\d{1,2})?)*"
MEETING = re.compile(WEEKDAY + r"[:(【]*(?:[单双每]周?[)】]?)?第?(?P<periods>" + PERIODS + r")")


def parse_slots(schedule: str, term: str = "") -> set[Slot]:
    """例：春夏 周三第3,4节(单周)<br>夏 周五第7-9节。沒標季別時沿用課程學期。"""
    text = unicodedata.normalize("NFKC", zju.html_to_text(schedule))
    text = text.translate(str.maketrans("週單雙節禮～—–", "周单双节礼~--"))
    seasons = set(term) & SEASONS or SEASONS
    result = set()
    for line in re.split(r"[;\n|]+", text):
        line = re.sub(r"\s+", "", line)
        matches = list(MEETING.finditer(line))
        if not matches:
            seasons = set(line) & SEASONS or seasons
            continue
        end = 0
        for i, m in enumerate(matches):
            prefix = line[end:m.start()]
            seasons = set(prefix) & SEASONS or seasons
            day = m["day"] or m["short"]
            weekday = int(day) if day.isdigit() else "一二三四五六日".index(day.replace("天", "日")) + 1
            # 下一個季別屬下一段，避免把「夏單周」套到前一堂。
            stop = matches[i + 1].start() if i + 1 < len(matches) else len(line)
            tail = line[m.end():stop]
            if i + 1 < len(matches):
                tail = re.split(r"[春夏秋冬]", tail, maxsplit=1)[0]
            elif len(matches) == 1 and not set(prefix) & SEASONS:
                seasons = set(tail) & SEASONS or seasons
            end = m.end() + len(tail)
            weeks = set(prefix + m[0] + tail) & {"单", "双"} or {"单", "双"}
            for part in re.split("[,、]", m["periods"]):
                bounds = re.split("[-~至]", part)
                for period in range(int(bounds[0]), int(bounds[-1]) + 1):
                    result.update((s, weekday, period, w) for s in seasons for w in weeks)
    return result


def row_slots(row):
    term = zdbk_text(row.get("vxxq"))
    if not set(term) & SEASONS:
        term = zdbk_text(row.get("xxq"))
    return parse_slots(row.get("vsksj") or "", term) or parse_slots(row.get("sksj") or "", term)


def read_rows(path: Path):
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ZjuError(f"{path}：需要 JSON 列表")
    return rows


def markdown(*cells):
    print("|" + "|".join(str(c).replace("|", r"\|").replace("\n", " ") for c in cells) + "|")


def filter_courses(a):
    busy = set()
    if a.against_selected:
        for row in read_rows(a.against_selected):
            slots = row_slots(row)
            if not slots:
                raise ZjuError(f"無法判斷已選課程時段：{zdbk_text(row.get('kcmc'))}")
            busy.update(slots)
    excluded, colleges = keywords([a.exclude]), keywords([a.college])
    results = []
    unknown = 0
    for course in read_rows(a.cache):
        for section in course["sections"]:
            r = {**course, **section}
            name, college = zdbk_text(r.get("kcmc")), zdbk_text(r.get("kkxy"))
            if any(x in name for x in excluded) or (colleges and not any(x in college for x in colleges)):
                continue
            credits = zju.xk_credit(r)
            if a.credits is not None:
                try:
                    if float(credits) != a.credits:
                        continue
                except ValueError:
                    continue
            if a.campus and not any(a.campus in zdbk_text(r.get(k)) for k in ("skdd", "xxq", "vxxq")):
                continue
            if busy:
                slots = row_slots(r)
                if not slots:
                    unknown += 1
                    continue
                if busy & slots:
                    continue

            # 多教師班依最高的已知均績排序，逐一列出各自的均績，並非全班平均。
            teachers, scores = [], []
            for teacher in r.get("teachers", []):
                label = teacher["name"]
                g = teacher.get("course_gpa")
                if g and g.get("gpa") is not None:
                    score = float(g["gpa"])
                    scores.append(score)
                    label += f" {score:g}"
                teachers.append(label)
            best = max(scores, default=None)
            if a.min_gpa is not None and (best is None or best < a.min_gpa):
                continue
            results.append((best if best is not None else -1,
                            (name, credits, "、".join(teachers) or zdbk_text(r.get("jsxm")),
                             zdbk_text(r.get("vsksj") or r.get("sksj")), zdbk_text(r.get("skdd")),
                             zdbk_text(r.get("rs")), zdbk_text(r.get("xkkh")))))
    if unknown:
        zju.log(f"警告：略過 {unknown} 個無法判斷時段的教學班")
    results.sort(key=lambda item: item[0], reverse=True)
    markdown("課程", "學分", "教師 GPA", "時間", "地點", "餘/容", "教學班")
    markdown(*(["---"] * 7))
    for _, cells in results[:a.limit]:
        markdown(*cells)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    d = sub.add_parser("dump", help="抓取教務課程和教學班")
    d.add_argument("--out", type=Path, required=True)
    d.add_argument("--colleges", nargs="+", help="開課學院關鍵字，空格或逗號分隔，預設工科學院")
    d.add_argument("--include-chalaoshi", action="store_true", help="另查教師評分及各課均績")
    d.add_argument("--proxy", help="查老師代理，預設 HTTPS_PROXY 或 HTTP_PROXY")
    d.set_defaults(fn=dump)
    f = sub.add_parser("filter", help="離線篩選並依教師均績由高到低排列")
    f.add_argument("--cache", type=Path, required=True)
    f.add_argument("--credits", type=float)
    f.add_argument("--min-gpa", type=float, help="至少一位教師達標")
    f.add_argument("--campus")
    f.add_argument("--exclude", default="", help="排除課名關鍵字，逗號分隔")
    f.add_argument("--college", default="", help="開課學院關鍵字，逗號分隔")
    f.add_argument("--against-selected", type=Path, help="xk selected --json 輸出；排除衝堂及時段不明的班")
    f.add_argument("--limit", type=int, default=30)
    f.set_defaults(fn=filter_courses)
    a = parser.parse_args(argv)
    if getattr(a, "limit", 0) < 0:
        parser.error("--limit 不可為負數")
    try:
        a.fn(a)
    except (OSError, ValueError, KeyError, TypeError, ZjuError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
