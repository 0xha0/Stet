import signal
import socket
import struct
import webbrowser

import anyio
import pytest
from mcp.server.mcpserver.exceptions import ToolError
from starlette.testclient import TestClient

from conftest import built, drawn_box, edit, free_port, needs_tex
from stet import build as builder
from stet import config, pdf, server, service, store
from stet import log as service_log
from stet.errors import Refused
from stet.util import write_json

HERE = "http://127.0.0.1:6281"
NOTHING = {"live": False, "unsent": 0, "coming": 0, "working": 0, "listening": False}  # is handed over


@pytest.fixture
def client():
    return TestClient(server.app(), base_url=HERE)


def test_home_of_an_empty_service_names_the_folder_for_documents(monkeypatch):
    monkeypatch.setenv("STET_DOCS", "/papers")
    assert server.overview() == {"documents": [], "agent_seen": None, "root": "/papers"}


def test_an_agent_that_connects_is_remembered_and_told_the_address_it_called():
    hello = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "a", "version": "1"}},
    }
    assert server.overview()["agent_seen"] is None
    # the session manager runs once per app; the module's is made anew by app()
    with TestClient(server.app(), base_url="http://localhost:7000") as client:
        answer = client.post("/mcp", json=hello, headers={"Accept": "application/json, text/event-stream"})
    assert "http://localhost:7000/p/<project>/" in answer.text
    assert server.overview()["agent_seen"]


def test_a_browser_can_install_the_pages_as_an_app(client, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "PAGES", tmp_path)
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "manifest.json").write_text('{"name": "Stet"}', encoding="utf-8")
    assert client.get("/app/manifest.json").json() == {"name": "Stet"}
    assert [client.get(f"/app/{name}").status_code for name in ("none.png", "..%2Findex.html")] == [404, 404]


@pytest.mark.parametrize(
    "ask, reason",
    [
        ({"question": "q", "options": []}, "2 to 4 options"),
        ({"question": "q", "options": ["A", "B"]}, "options of ask are a list"),
        ({}, "options of ask are a list"),
    ],
)
def test_an_agent_reads_why_a_tool_refused(paper, ask, reason):
    config.register(paper)
    n = service.open_issue(paper, "agent", "t", "why")
    call = {"project": paper.slug, "issue": n, "text": "t", "ask": ask}
    with pytest.raises(ToolError, match=reason):
        anyio.run(server.mcp.call_tool, "reply", call)


@needs_tex
def test_home_shows_the_first_page_of_a_document(paper, client):
    config.register(paper)
    assert server.overview()["documents"][0]["built_at"] is None
    service.build(paper)
    document = server.overview()["documents"][0]
    assert (document["version"], document["user"]) == (1, 0)
    image = f"/p/{paper.slug}/pages/{document['cover']}"
    assert client.get(image).content == client.get(f"{image}?v={document['pdf_sha']}").content != b""
    assert [client.get(f"{image}?v={v}").status_code for v in ("0" * 40, "..")] == [404, 404]


@needs_tex
def test_a_page_is_served_sharper_on_request(paper, client):
    config.register(paper)
    service.build(paper)
    data = built(paper)
    folder, name = pdf.rendered(paper, data["pdf_sha"]), data["pages"][0]
    image = f"/p/{paper.slug}/pages/{name}?v={data['pdf_sha']}"

    def width(answer) -> int:
        return struct.unpack(">I", answer.content[16:20])[0]

    assert [width(client.get(image + more)) for more in ("", "&dpi=300", "&dpi=450")] == [1275, 2550, 3825]
    assert [client.get(f"{image}&dpi={dpi}").status_code for dpi in ("150", "9600", "x", "")] == [400] * 4
    missing = image.replace(name, "p-99.png"), image.replace(name, f"sharp-300-{name}")
    assert [client.get(f"{path}&dpi=300").status_code for path in missing] == [404, 404]
    assert [p.name for p in folder.glob("p-*.png")] == data["pages"] and not list(folder.glob("new-*"))
    kept = folder / f"sharp-300-{name}"
    kept.write_bytes(b"kept")
    assert client.get(f"{image}&dpi=300").content == b"kept"
    # a poster of size A0 is not rendered in 450 dpi
    write_json(paper.cache / "data.json", data | {"page_w": 2384, "page_h": 3370})
    assert client.get(f"/p/{paper.slug}/view").json()["dpi"] == [150, 300]
    assert client.get(f"{image}&dpi=450").status_code == 400
    write_json(paper.cache / "data.json", data)
    (folder / "review.pdf").unlink()
    (folder / f"sharp-450-{name}").unlink()
    assert client.get(f"{image}&dpi=450").status_code == 500


@needs_tex
def test_what_the_page_sends_and_asks_for_reaches_the_document(paper, client):
    """The conversation itself is in test_contract.py."""
    base = f"/p/{config.register(paper)}"
    assert client.get(f"{base}/meta").json() == {"built_at": None, "stale": False, "events": 0, "handover": NOTHING}
    assert client.post(f"{base}/build", json={}).status_code == 200
    rect = built(paper)["unassigned"][0]["rects"][0]
    drawn = {"page": rect["p"], "x": rect["x"], "y": rect["y"], "w": rect["w"], "h": rect["h"]}
    n = client.post(f"{base}/note", json=drawn).json()["n"]
    box = drawn_box(paper, n)
    assert drawn.items() <= box.items() and box["text"] and box["file"] == "main.tex"
    assert client.get(f"{base}/meta").json() == {
        "built_at": built(paper)["built_at"],
        "stale": False,
        "events": 1,
        "handover": NOTHING,
    }

    edit(paper, "The paper ends here", "The paper stops here")
    assert client.get(f"{base}/meta").json()["stale"] is True
    client.post(f"{base}/build", json={})
    changed = client.get(f"{base}/diff?a=1&b=2").json()["diff"]
    assert "-The paper ends here" in changed and "+The paper stops here" in changed
    assert client.get(f"{base}/diff?a=1&b=2&file=other.tex").json()["diff"] == ""

    assert client.post(f"{base}/withdraw", json={"n": n}).status_code == 200
    assert store.issues(paper) == {}


@needs_tex
def test_a_verdict_and_a_box_belong_to_the_build_the_author_sees(paper, client):
    config.register(paper)
    base = f"/p/{paper.slug}"
    (mark, *_) = service.build(paper)["unassigned"]
    n = service.open_issue(paper, "agent", "t", "x", marks=[mark["key"]])
    service.build(paper)
    seen = client.get(f"{base}/view").json()
    (issue,) = seen["issues"]
    edit(paper, "This sentence was", "These sentences were")
    service.build(paper)
    shown = {"version": seen["version"], "rev": issue["rev"]}
    assert client.post(f"{base}/post", json={"n": n, "decision": "ok", **shown}).is_success
    (now,) = client.get(f"{base}/view").json()["issues"]
    assert (now["changed"], now["turn"]) == (True, "user")  # they accepted a text that is gone
    box = {"page": 1, **{key: issue["rects"][0][key] for key in ("x", "y", "w", "h")}}
    drawn = client.post(f"{base}/note", json={**box, "pdf": seen["pdf_sha"]}).json()["n"]
    assert drawn_box(paper, drawn)["text"].startswith("This sentence was")
    refused = client.post(f"{base}/note", json={**box, "pdf": "0" * 40})
    assert refused.status_code == 400 and "the pages have changed" in refused.json()["error"]
    gone = client.post(f"{base}/note", json={**box, "page": 9, "pdf": seen["pdf_sha"]})  # a page only the old one had
    assert gone.status_code == 400 and "the pages have changed" in gone.json()["error"]


def test_an_agent_is_told_when_a_build_is_missing(paper):
    assert service.inbox(paper) == []
    n = store.open_issue(paper, "user", "comment", "t")
    write_json(paper.cache / "data.json", {"version": 1, "pages": []})  # by a Stet with another layout of the cache
    for ask in (lambda: service.inbox(paper), lambda: service.get_issue(paper, n)):
        with pytest.raises(Refused, match="has to be built first"):
            ask()
    assert service.view(paper)["built"] is False


def test_the_page_changes_the_language_of_the_replies(client):
    assert client.post("/api/language", json={"language": "zh"}).json() == {"language": "zh"}
    assert config.settings()["language"] == "zh"


BOX = {"page": 1, "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1}


@pytest.mark.parametrize(
    "path, body, reason",
    [
        ("retract", {"n": 99}, "no issue #99"),
        ("withdraw", {"n": 99}, "no issue #99"),
        ("post", {"n": 99, "decision": "ok"}, "no issue #99"),
        ("post", {"decision": "ok"}, "n must be a whole number"),
        ("post", {"n": None}, "n must be a whole number"),
        ("post", {"n": 1.9, "decision": "ok"}, "n must be a whole number"),
        ("post", {"n": 1, "text": {"a": 1}}, "text must be a text"),
        ("draft", {"n": [1], "text": ""}, "n must be a whole number"),
        ("note", BOX | {"x": "inf"}, "x must be a number from 0 to 1"),
        ("note", BOX | {"h": 1e308}, "h must be a number from 0 to 1"),
        ("note", BOX | {"w": 0}, "the box is empty"),
        ("note", BOX, "the document has not been built yet"),
        ("post", [], "the body must be a JSON object"),
    ],
)
def test_a_refused_request_is_told_why(paper, client, path, body, reason):
    config.register(paper)
    answer = client.post(f"/p/{paper.slug}/{path}", json=body)
    assert (answer.status_code, answer.json()) == (400, {"error": reason})


def test_a_body_that_is_not_json_is_refused(paper, client):
    config.register(paper)
    for body in (b"{", b"[" * 100_000, b"\xff"):
        answer = client.post(f"/p/{paper.slug}/post", content=body)
        assert (answer.status_code, answer.json()) == (400, {"error": "the body does not hold JSON"})


@pytest.mark.parametrize("fault", [KeyError("pdf_sha"), ValueError("SECRET SENTENCE"), OSError(28, "No space left")])
def test_a_fault_is_a_json_500_and_only_the_log_says_more(paper, client, monkeypatch, caplog, fault):
    config.register(paper)

    def broken(*args):
        raise fault

    monkeypatch.setattr(service, "view", broken)
    answer = client.get(f"/p/{paper.slug}/view")
    assert (answer.status_code, answer.json()) == (500, {"error": server.FAULT})
    written = "\n".join(service_log.Discreet().format(record) for record in caplog.records)
    assert "in broken" in written and type(fault).__name__ in written
    assert "SECRET" not in written


def test_the_log_of_a_fault_leaves_out_what_may_quote_the_document():
    sentence = "SECRET SENTENCE"
    try:
        try:
            int(sentence)
        except ValueError as exc:
            raise FileNotFoundError(2, "No such file", "main.tex") from exc
    except FileNotFoundError as exc:
        written = service_log.Discreet().formatException((type(exc), exc, exc.__traceback__))
    assert "main.tex" in written and "ValueError" in written and written.count("test_server.py") == 2
    assert "SECRET" not in written


def test_a_fault_in_a_tool_is_logged_and_told_without_its_text(paper, monkeypatch, caplog):
    monkeypatch.setattr(service, "status", lambda project: int("SECRET"))
    config.register(paper)
    with pytest.raises(ToolError, match=server.FAULT):
        anyio.run(server.mcp.call_tool, "status", {"project": paper.slug})
    assert any(record.exc_info for record in caplog.records if record.name == "stet.server")


@pytest.mark.parametrize(
    "file, damaged, said",
    [
        ("project.toml", "root = 5", "project.toml is damaged"),
        ("project.toml", "root = ", "project.toml is damaged"),
        ("project.toml", 'root = "main.tex"\nmark = 3', "project.toml is damaged"),
        ("project.toml", "", "project.toml is damaged"),
        ("events.jsonl", '{"type": "open"\n', "events.jsonl is damaged: line 1"),
        ("cache/data.json", "{", "data.json is damaged"),
    ],
)
def test_a_damaged_document_names_its_file_and_leaves_the_others_on_the_home_page(
    paper, thesis, client, file, damaged, said
):
    config.register(paper)
    config.register(thesis)
    (paper.dir / file).parent.mkdir(exist_ok=True)
    (paper.dir / file).write_text(damaged, encoding="utf-8")
    first, second = client.get("/api/home").json()["documents"]
    assert said in first["error"] and "error" not in second
    answer = client.get(f"/p/{paper.slug}/view")
    assert answer.status_code == 400 and said in answer.json()["error"]


def test_a_web_site_cannot_write_through_the_browser(paper, client):
    config.register(paper)
    n = store.open_issue(paper, "agent", "change", "t")
    confirm = {"url": f"/p/{paper.slug}/post", "json": {"n": n, "decision": "ok"}}
    for origin in ("https://example.org", "http://127.0.0.1.example.org:6281", "null"):
        # text/plain is what a page of another site can send without asking first
        headers = {"Origin": origin, "Content-Type": "text/plain"}
        assert client.post(**confirm, headers=headers).status_code == 403
    assert store.issues(paper)[n]["entries"] == []
    for origin in (HERE, "http://localhost:5173"):  # the page itself, and one served by a development server
        assert client.post(**confirm, headers={"Origin": origin}).status_code == 200
    assert client.post(**confirm).status_code == 200  # a program that is not a browser names no origin
    assert len(store.issues(paper)[n]["entries"]) == 3


@pytest.mark.parametrize(
    "path", ["/", "/assets/index.js", "/strings.js", "/api/home", "/p/paper/", "/p/paper/view", "/mcp"]
)
def test_every_address_answers_only_to_the_names_of_this_machine(client, path):
    assert client.get(path, headers={"Host": "rebound.example.org:6281"}).status_code == 421
    if path != "/mcp":
        for host in ("127.0.0.1:6281", "localhost:5173", "[::1]:6281"):
            assert client.get(path, headers={"Host": host}).status_code not in (403, 421)


@pytest.mark.parametrize("path", ["/", "/app/icon.svg", "/api/home", "/p/none/view", "/mcp"])
def test_no_other_site_can_show_the_pages_or_load_their_images(client, path):
    headers = client.get(path).headers
    assert headers["Content-Security-Policy"] == "frame-ancestors 'none'" and headers["X-Frame-Options"] == "DENY"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin" and headers["X-Content-Type-Options"] == "nosniff"


def test_pages_come_from_the_built_front_end(client, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "PAGES", tmp_path)
    assert client.get("/").status_code == 503 and "npm run build" in client.get("/p/paper/").text
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>", encoding="utf-8")
    (tmp_path / "assets" / "index-abc.js").write_text("1", encoding="utf-8")
    assert client.get("/").text == client.get("/p/paper/").text == "<html>"
    script = client.get("/assets/index-abc.js")
    assert (
        script.headers["content-type"].startswith("text/javascript") and "immutable" in script.headers["cache-control"]
    )
    assert client.get("/assets/other.js").status_code == client.get("/assets/%2e%2e%2findex.html").status_code == 404


def test_an_address_without_a_document_is_not_found(client):
    answer = client.get("/p/nope/view")
    assert answer.status_code == 404 and "no review project" in answer.json()["error"]
    assert client.get("/p/~nobody123/view").status_code == client.get("/p/nope/pages/p-1.png").status_code == 404


def test_a_drawn_box_is_listed_in_its_column():
    def issue(n, k, lo, hi, y):
        return {"n": n, "page": 1, "rects": [{"p": 1, "k": k, "lo": lo, "hi": hi, "y": y}]}

    left, right, box = (0.08, 0.49), (0.51, 0.92), (0.1, 0.52)
    issues = [issue(1, "added", *left, 0.2), issue(2, "added", *left, 0.8), issue(3, "added", *right, 0.1)]
    issues += [issue(4, "box", *box, 0.5), issue(5, "box", 0.93, 0.99, 0.5), {"n": 6, "page": 0, "rects": []}]
    assert [i["n"] for i in service._in_reading_order(issues)] == [1, 4, 2, 3, 5, 6]


def test_numbers_stand_beside_their_column_and_not_on_one_another():
    def placed(*rects):
        keys = ("p", "lo", "hi", "y")
        return {"badges": [], "rects": [{"h": 0.01, **dict(zip(keys, rect, strict=True))} for rect in rects]}

    left, right = (0.1, 0.48), (0.52, 0.9)
    places = [placed((1, *left, 0.2), (1, *left, 0.3), (2, *right, 0.5)), placed((1, *left, 0.205)), placed()]
    places += [placed((1, *left, 0.6)), placed((1, *right, 0.2))]
    builder.place_badges(places, 600, 800)
    x = [[round(badge["x"] * 600) for badge in place["badges"]] for place in places]
    assert x == [[60 - 9, 540 + 9], [60 - 9 - 15], [], [60 - 9], [540 + 9]]
    assert [badge["p"] for badge in places[0]["badges"]] == [1, 2]


def test_opening_stet_again_shows_the_page_of_the_running_service(monkeypatch):
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    with socket.socket() as running:
        running.bind(("127.0.0.1", 0))
        running.listen()
        port = running.getsockname()[1]
        server.serve(port=port, browse=True)
    assert opened == [f"http://127.0.0.1:{port}/"]


def test_the_page_opens_once_the_service_listens(monkeypatch):
    port = free_port()
    opened = []

    def show(page):
        opened.append((page, server.answers(port)))
        signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(webbrowser, "open", show)
    monkeypatch.setattr(server, "stop_tools", lambda: None)
    monkeypatch.setattr(service_log, "start", lambda: None)
    server.serve(port=port, browse=True)
    assert opened == [(f"http://127.0.0.1:{port}/", True)]
