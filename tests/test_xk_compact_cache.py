"""全離線選課查詢與快取；用實際 CLI parser，攔住登入、HTTP 和本機設定。"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import xk_cache as cache
    import zju


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("測試不可登入、連網或讀取本機設定")

    monkeypatch.setattr(requests.Session, "send", forbidden)
    monkeypatch.setattr(zju, "load_config", forbidden)
    monkeypatch.setattr(zju.Zju, "__init__", forbidden)
    monkeypatch.setattr(zju.Chalaoshi, "_load", forbidden)
    monkeypatch.setenv("ZJU_OUT", ".")


BOILERPLATE = dict(queryModel={"currentPage": 1}, userModel={"nested": "extra"}, localeKey="zh",
                   completeAnswer=True, listnav=[], pageable=True, rangeable=True, jgpxzd="", tabname="t",
                   totalResult=8, unknown="extra")
COURSE = dict(kcdm="K1", kcmc="电路", kcxx="1~1.5~2", kkxy="电气工程学院", xkkh="pool")
SECTION = dict(xkkh="S1", jsxm="李四", vsksj="春 周一第1,2节", skdd="玉泉", rs="5/60")
TABLE = """<table><tr><td class='course_name'> 李四 </td>
  <td> 4.38 <span class="sd">&plusmn; 0.62</span></td><td> 50+ </td></tr>
  <tr><td class="course_name">A&amp;B</td><td>4.1</td><td>3</td></tr>
  <tr><td class="course_name">无</td><td>N/A</td><td>0</td></tr></table>"""


@pytest.fixture
def db(monkeypatch):
    zb = zju.Zdbk.__new__(zju.Zdbk)
    zb.z = None
    zb._ctx = {"xnxq": "(2026-2027-2)-", "xn": "2026-2027", "xq": "2", "ylxs": ""}
    monkeypatch.setattr(zju, "Zdbk", lambda: zb)
    return zb


def run_xk(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["zju", "zdbk", "xk", *args])
    zju.main()
    return capsys.readouterr()


@pytest.mark.parametrize("action", ["search", "sections", "selected"])
def test_compact_cli(db, monkeypatch, capsys, action):
    db.xk_search = lambda *args: [{**COURSE, **BOILERPLATE}]
    db.xk_sections = lambda *args: [{**SECTION, **BOILERPLATE}]
    db.xk_selected = lambda: [{**COURSE, **SECTION, **BOILERPLATE, "xkzy": 0}]
    teachers = [{"name": "李四", "course_gpa": {"gpa": 4.38}}]
    monkeypatch.setattr(zju.Chalaoshi, "teachers", lambda *args: teachers)
    args = [action] if action == "selected" else [action, "电路"]
    full = run_xk(monkeypatch, capsys, *args, "--json")
    assert json.loads(full.out)[0]["queryModel"] == BOILERPLATE["queryModel"]
    compact = run_xk(monkeypatch, capsys, *args, "--json", "--compact")
    expected = dict(COURSE)
    if action == "selected":
        expected.update(SECTION, teachers=teachers, xkzy=0)
    if action == "sections":
        expected["sections"] = [{**SECTION, "teachers": teachers}]
    assert json.loads(compact.out) == [expected]
    assert len(compact.out.splitlines()) == 1
    text = run_xk(monkeypatch, capsys, *args, "--compact").out
    assert len(text.splitlines()) == 1 and "电路" in text and "1.5" in text
    if action != "search":
        assert "S1" in text and "李四" in text and "4.38" in text


def test_search_truncation_and_all(db, monkeypatch, capsys):
    rows = [{"kcdm": str(i)} for i in range(51)]
    pages = []

    def post(path, module, data):
        assert data["cx_ylcx"] == "1" and data["cxtjList[0].cxlb"] == "kkxy"
        start, end = int(data["kspage"]), int(data["jspage"])
        pages.append((start, end))
        return rows[start-1:end]

    db.post_json = post
    args = ("search", "电气", "--field", "kkxy", "--available", "--json")
    first = run_xk(monkeypatch, capsys, *args)
    assert "--all" in first.err and json.loads(first.out) == rows[:50]
    result = run_xk(monkeypatch, capsys, *args, "--all", "--compact")
    assert not result.err and json.loads(result.out) == rows
    assert pages == [(1, 50), (1, 50), (51, 100)]


def test_repeated_page_preserves_cache(db, tmp_path):
    out = tmp_path / "cache.json"
    out.write_text("[]")
    db.post_json = lambda *args: [{"kcdm": i} for i in range(50)]
    with pytest.raises(SystemExit, match="2"):
        cache.main(["dump", "--out", str(out), "--colleges", "电气"])
    assert out.read_text() == "[]"


def test_html_gpa():
    assert zju.parse_course_gpa(TABLE) == {"李四": {"gpa": 4.38, "sd": 0.62, "n": "50+"},
                                            "A&B": {"gpa": 4.1, "sd": None, "n": "3"}}


@pytest.mark.parametrize("explicit", [True, False])
def test_dump_proxy_and_nested_sections(db, monkeypatch, tmp_path, explicit):
    calls = []
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.delenv("https_proxy", raising=False)
    monkeypatch.setenv("HTTP_PROXY", "http://env.test")
    proxy = "http://explicit.test" if explicit else "http://env.test"

    def get(session, url, **kw):
        assert session.proxies["https"] == proxy and not session.trust_env
        calls.append(url)
        r = requests.Response()
        r.status_code = 200
        if url == "https://chalaoshi.de/static/json/search.json":
            r._content = json.dumps({"teachers": [{"name": "李四", "id": 1, "rate": 9.1}]}).encode()
        else:
            assert url == "https://api.chalaoshi.de/gpa" and kw["params"] == {"course": "电路"}
            r._content = TABLE.encode()
        return r

    def post(path, module, data):
        assert data["cxtjList[0].cxlb"] == "kkxy"
        if "DdkcList" in path:
            return [{**COURSE, **BOILERPLATE}]
        assert "JxbList" in path and data["xkkh"] == "pool"
        return [{**SECTION, **BOILERPLATE}, {**SECTION, "xkkh": "S2"}]

    db.post_json = post
    monkeypatch.setattr(requests.Session, "get", get)
    out = tmp_path / "cache.json"
    args = ["dump", "--out", str(out), "--colleges", "电气,电气工程", "--include-chalaoshi"]
    cache.main(args + (["--proxy", proxy] if explicit else []))
    assert len(calls) == 2
    course, = json.loads(out.read_text())
    assert "userModel" not in course
    s1, s2 = course["sections"]
    assert "tabname" not in s1 and s1["teachers"] == s2["teachers"]
    assert s1["teachers"][0]["rate"] == "9.1"
    assert s1["teachers"][0]["course_gpa"]["gpa"] == 4.38


def test_dump_without_chalaoshi_roundtrip(db, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(requests.Session, "__init__", lambda self: pytest.fail("不應查詢查老師"))
    db.xk_search_all = lambda keyword, field: [COURSE]
    db.xk_sections = lambda *args: [SECTION]
    path = str(tmp_path / "nested" / "cache.json")
    cache.main(["dump", "--out", path, "--colleges", "电气"])
    args = ["filter", "--cache", path]
    cache.main(args)
    assert "|电路|1.5|李四|春 周一第1,2节|玉泉|5/60|S1|" in capsys.readouterr().out
    cache.main(args + ["--min-gpa", "0"])
    assert "电路" not in capsys.readouterr().out


def test_schedule_multiple_terms_and_parities():
    slots = cache.parse_slots("春夏 周一第1,2节(单周)<br>夏 星期四第10-12节（双周）")
    assert slots == {(term, 1, p, "单") for term in "春夏" for p in (1, 2)} | {
        ("夏", 4, p, "双") for p in (10, 11, 12)}
    assert slots & cache.parse_slots("春 周一第2,3节") == {("春", 1, 2, "单")}
    for other in ("春 周四第11节", "春夏 周一第1,2节双周", "夏 周一第11,12节", "夏 周二第1,2节"):
        assert not slots & cache.parse_slots(other)
    assert cache.row_slots({"xxq": "春", "sksj": "周三(双周)第3、5节"}) == {("春", 3, 3, "双"), ("春", 3, 5, "双")}
    assert cache.parse_slots("春<br>周三第3、5节双周") == cache.parse_slots("周三第3、5节(春，双周)")
    assert cache.parse_slots("春 周二第3节 夏 单周 周二第4节") == {
        ("春", 2, 3, "单"), ("春", 2, 3, "双"), ("夏", 2, 4, "单")}


def test_unknown_selected_time_is_not_treated_as_free(tmp_path, capsys):
    selected = tmp_path / "selected.json"
    selected.write_text(json.dumps([{"sksj": "待定"}]))
    with pytest.raises(SystemExit, match="2"):
        cache.main(["filter", "--cache", str(tmp_path / "cache.json"), "--against-selected", str(selected)])
    assert "無法判斷已選課程時段" in capsys.readouterr().err


def test_offline_filter(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(requests.Session, "__init__", lambda self: pytest.fail("filter 建立了連線"))
    selected, courses = tmp_path / "selected.json", tmp_path / "cache.json"
    selected.write_text(json.dumps([{"sksj": "春 周一第1,2节(单周)"}]))

    def course(name, gpa=4.9, when="夏 周一第1,2节", **extra):
        teachers = [{"name": "李四", "course_gpa": {"gpa": gpa}}] if gpa is not None else []
        return {**COURSE, "kcmc": name, "sections": [{**SECTION, "teachers": teachers, "vsksj": when, **extra}]}

    courses.write_text(json.dumps([
        course("同节异季", 4.2), course("同节异周", 4.48, "春 周一第1,2节(双周)"),
        course("冲堂", 4.9, "春夏 周一第2,3节"), course("未知", None), course("过低", 4.19),
        course("学分", xf="2"), course("地点", skdd="紫金港"), course("学院", kkxy="其他学院"),
        course("物联网导论"), course("智联网"), course("未排课", when="待定"),
    ]))
    args = ["filter", "--cache", str(courses), "--against-selected", str(selected), "--min-gpa", "4.2",
            "--credits", "1.5", "--campus", "玉泉", "--college", "电气", "--exclude", "物联网,智联网"]
    cache.main(args)
    output = capsys.readouterr()
    assert "略過 1" in output.err
    rows = output.out.splitlines()[2:]
    assert len(rows) == 2 and rows[0].startswith("|同节异周|") and rows[1].startswith("|同节异季|")
    cache.main(args + ["--limit", "1"])
    assert capsys.readouterr().out.splitlines()[2:] == rows[:1]
