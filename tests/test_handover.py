"""How the author's replies reach an agent that waits for them."""

import anyio
import pytest
from starlette.testclient import TestClient

from stet import config, handover, server, service, store


@pytest.fixture(autouse=True)
def _quick(monkeypatch):
    monkeypatch.setattr(handover, "agents", handover.Waiting())
    monkeypatch.setattr(handover, "LOOK", 0.01)
    monkeypatch.setattr(handover, "HELD", 0.2)


@pytest.fixture
def review(paper, monkeypatch):
    """A project with three issues. The document is not typeset: only the conversation counts here."""
    monkeypatch.setattr(service, "_built_issues", lambda project: [])
    for title in "abc":
        service.open_issue(paper, "agent", title, "why")
    return paper


async def _stays() -> bool:
    return False


def wait(project) -> str:
    return anyio.run(handover.agents.wait, project, _stays)


def fix(project, n: int) -> None:
    service.post(project, n, "user", "Shorter.", "fix")


def test_replies_wait_until_the_author_hands_them_over(review):
    fix(review, 1)
    fix(review, 2)
    assert wait(review) == "again"
    handover.send(review)
    assert wait(review) == wait(review) == "due"  # also if the first answer got lost on its way
    service.inbox(review)
    assert wait(review) == "again"
    fix(review, 3)
    assert wait(review) == "again"


def test_live_every_reply_goes_to_the_agent_at_once(review):
    handover.go_live(review, True)
    assert wait(review) == "again"
    fix(review, 1)
    assert wait(review) == "due"
    service.inbox(review)
    assert wait(review) == "again"  # not again for what the agent knows, or it would never rest
    fix(review, 2)
    assert wait(review) == "due"
    handover.go_live(review, False)
    assert wait(review) == "again"


def test_the_author_can_send_the_agent_back_to_what_it_left(review):
    handover.go_live(review, True)
    fix(review, 1)
    service.inbox(review)
    handover.send(review)
    assert wait(review) == "due"


def test_what_needs_no_work_wakes_nobody(review):
    handover.go_live(review, True)
    service.post(review, 1, "user", "", "ok")
    service.post(review, 2, "user", "", "hold")
    handover.send(review)
    assert wait(review) == "again"


def test_a_reply_taken_back_is_no_longer_handed_over(review):
    fix(review, 1)
    handover.send(review)
    store.retract(review, 1)
    fix(review, 2)
    assert wait(review) == "again"


def test_a_reply_ends_the_wait_and_a_second_agent_takes_the_place_of_the_first(review, monkeypatch):
    monkeypatch.setattr(handover, "HELD", 20)
    handover.go_live(review, True)
    told = {}

    async def agent(name: str) -> None:
        told[name] = await handover.agents.wait(review, _stays)

    async def play() -> None:
        with anyio.fail_after(10):
            async with anyio.create_task_group() as group:
                group.start_soon(agent, "first")
                await anyio.sleep(0.05)
                group.start_soon(agent, "second")
                await anyio.sleep(0.05)
                assert told == {"first": "replaced"} and handover.state(review)["listening"]
                fix(review, 1)

    anyio.run(play)
    assert told["second"] == "due"
    service.inbox(review)
    assert not handover.state(review)["listening"]


def test_an_agent_between_two_requests_still_listens_and_one_that_hung_up_does_not(review):
    async def gone() -> bool:
        return True

    assert not handover.state(review)["listening"]
    assert wait(review) == "again" and handover.state(review)["listening"]
    anyio.run(handover.agents.wait, review, gone)
    assert not handover.state(review)["listening"]


def test_the_page_can_tell_where_the_replies_are(review):
    def told() -> tuple:
        state = handover.state(review)
        return state["unsent"], state["coming"], state["working"], state["listening"]

    fix(review, 1)
    assert told() == (1, 0, 0, False)
    handover.send(review)
    fix(review, 2)
    assert told() == (1, 1, 0, False)
    assert wait(review) == "due"
    assert told() == (1, 1, 0, True)  # the agent was woken, and is about to read
    service.inbox(review)
    assert told() == (0, 0, 2, False)
    fix(review, 3)
    assert told() == (1, 0, 2, False)
    handover.go_live(review, True)
    assert told() == (0, 1, 2, False)


def test_what_is_handed_over_while_the_agent_reads_is_not_lost(review, monkeypatch):
    fix(review, 1)

    def meanwhile(project):
        fix(review, 2)
        handover.send(review)
        return []

    monkeypatch.setattr(service, "_built_issues", meanwhile)
    service.inbox(review)
    assert wait(review) == "due"


def test_a_service_that_stops_lets_go_of_the_agents_that_wait(review, monkeypatch):
    monkeypatch.setattr(handover, "HELD", 20)
    monkeypatch.setattr(handover, "stopping", lambda: True)
    assert wait(review) == "again"


def test_the_page_and_the_agent_meet_over_http(review):
    slug = config.register(review)
    fix(review, 1)
    with TestClient(server.app(), base_url="http://127.0.0.1:6281") as client:
        assert client.get(f"/p/{slug}/wait").status_code == 503
        told = client.post(f"/p/{slug}/handover", json={}).json()
        assert told["coming"] == 1 and told == client.get(f"/p/{slug}/meta").json()["handover"]
        assert "Call `inbox`" in client.get(f"/p/{slug}/wait").text
        assert client.post(f"/p/{slug}/live", json={"on": "yes"}).status_code == 400
        assert client.post(f"/p/{slug}/live", json={"on": True}).json()["live"]
        assert client.get("/p/none/wait").status_code == 404
