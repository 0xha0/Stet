import subprocess
import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

import pytest

from stet import config, locales, service, store
from stet.errors import Refused
from stet.shapes import Actor


def turn(project, n=1, rev=""):
    return store.issues(project, {n: rev})[n]["turn"]


def test_rounds_and_turns_follow_the_replies(paper):
    n = store.open_issue(paper, "agent", "change", "a title", source="R1")
    assert turn(paper) == "user"
    store.post(paper, n, "agent", "why")
    store.post(paper, n, "user", "not yet", decision="fix", rev="r1")
    assert turn(paper) == "agent"
    store.post(paper, n, "agent", "edited")
    store.post(paper, n, "agent", "and one more thing")
    issue = store.issues(paper)[n]
    assert (issue["turn"], issue["rounds"], [e["round"] for e in issue["entries"]]) == ("user", 2, [1, 1, 2, 2])
    store.post(paper, n, "user", "", decision="ok", rev="r2")
    assert turn(paper, rev="r2") == "closed"


def test_confirmed_text_that_changes_reopens(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "user", "", decision="ok", rev="aaa")
    reopened = store.issues(paper, {n: "bbb"})[n]
    assert (reopened["turn"], reopened["changed"]) == ("user", True)
    assert store.issues(paper, {n: store.LOST})[n]["changed"] is True
    store.post(paper, n, "user", "wording", decision="fix", rev="aaa")
    assert store.issues(paper, {n: "bbb"})[n]["changed"] is False


def test_hold_parks_and_talk_hands_over(paper):
    n = store.open_issue(paper, "user", "comment", "t")
    store.post(paper, n, "user", "", decision="hold")
    assert turn(paper) == "hold"
    store.post(paper, n, "user", "what does this mean?", decision="talk")
    assert turn(paper) == "agent"


def test_words_written_with_a_confirmation_reach_the_agent(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "agent", "edited", version=1)
    store.post(paper, n, "user", "fine, but mark it for the revision", decision="ok", version=1, rev="r1")
    assert turn(paper, rev="r2") == "agent"  # still the agent's move once its edit is built
    store.post(paper, n, "agent", "marked", version=2)
    assert turn(paper, rev="r2") == "user"
    store.post(paper, n, "user", "good, thanks", decision="ok", version=2, rev="r2")
    store.post(paper, n, "agent", "nothing to do", version=2)
    assert turn(paper, rev="r2") == "closed"  # an answer that changed nothing needs no second look
    assert store.issues(paper, {n: "r3"})[n]["changed"] is True
    store.post(paper, n, "user", "one more thing", decision="fix", version=2, rev="r2")
    entries = store.issues(paper)[n]["entries"]
    assert [e["reopens"] for e in entries] == [False] * 5 + [True] and turn(paper) == "agent"


ASK = {"question": "Keep it?", "options": [{"label": "Keep", "closes": True}, {"label": "Delete", "recommended": True}]}


def test_the_author_picks_one_of_the_options_the_agent_offers(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "agent", "a detail", ask=ASK, version=1)
    ask = store.issues(paper)[n]["ask"]
    assert ask and turn(paper) == "user" and [o["label"] for o in ask["options"]] == ["Delete", "Keep"]
    for decision, pick in [("pick", "Rewrite"), ("pick", ""), ("ok", "")]:
        with pytest.raises(Refused):
            store.post(paper, n, "user", "", decision=decision, pick=pick)
    store.post(paper, n, "user", "", decision="hold")
    assert (turn(paper), store.issues(paper)[n]["ask"]) == ("hold", ask)
    store.post(paper, n, "user", "", decision="pick", pick="Delete", version=1)
    issue = store.issues(paper)[n]
    assert (issue["turn"], issue["ask"], issue["entries"][-1]["pick"]["label"]) == ("agent", None, "Delete")
    store.retract(paper, n)
    assert store.issues(paper)[n]["ask"] == ask
    store.post(paper, n, "user", "", decision="pick", pick="Delete", version=1)
    store.post(paper, n, "agent", "deleted", version=2)
    assert turn(paper) == "user"


def test_an_option_that_closes_leaves_nothing_to_do_unless_the_author_adds_something(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "agent", "a detail", ask=ASK)
    store.post(paper, n, "user", "", decision="pick", pick="Keep")
    assert turn(paper) == "closed"
    store.post(paper, n, "agent", "on second thought", ask=ASK)
    assert turn(paper) == "user"
    store.post(paper, n, "user", "but shorten it", decision="pick", pick="Keep")
    assert turn(paper) == "agent"


def test_a_question_needs_distinct_options(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    one, two = {"label": "a"}, {"label": "b"}
    for question, options in [("", [one, two]), ("q", [one]), ("q", [one, one]), ("q", [one, {"detail": "no label"}])]:
        with pytest.raises(Refused):
            store.post(paper, n, "agent", "t", ask={"question": question, "options": options})
    with pytest.raises(Refused):
        store.make_ask({"question": "q", "options": [o | {"recommended": True} for o in (one, two)]})
    with pytest.raises(Refused):
        store.post(paper, n, "user", "t", decision="talk", ask=ASK)


def test_only_the_author_decides_and_replies_need_content(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    said: list[tuple[Actor, str, str | None]] = [
        ("agent", "done", "ok"),
        ("user", "  ", None),
        ("user", "", "fix"),
        ("user", "", "talk"),
    ]
    for actor, text, decision in said:
        with pytest.raises(Refused):
            store.post(paper, n, actor, text, decision=decision)
    with pytest.raises(Refused):
        store.post(paper, 99, "user", "x")
    with pytest.raises(Refused):
        store.open_issue(paper, "agent", "remark", "t")
    assert store.issues(paper)[n]["entries"] == []


def test_issue_numbers_count_up_and_drafts_persist(paper):
    assert [store.open_issue(paper, "agent", "change", t) for t in "abc"] == [1, 2, 3]
    store.append_event(paper, {"type": "withdraw", "actor": "user", "issue": 3})
    assert sorted(store.issues(paper)) == [1, 2] and store.open_issue(paper, "agent", "change", "d") == 4
    store.save_draft(paper, 2, "half a thought")
    assert store.read_drafts(paper) == {"2": "half a thought"}
    store.save_draft(paper, 2, "")
    assert store.read_drafts(paper) == {}


def test_the_project_lock_can_be_taken_again_by_its_holder(paper):
    with store.locked(paper), store.locked(paper):
        assert store.open_issue(paper, "agent", "change", "t") == 1


def test_the_project_lock_keeps_other_threads_out_until_its_holder_is_done(paper):
    inside = []

    def change(_):
        with store.locked(paper):
            with store.locked(paper):
                inside.append(1)
            time.sleep(0.005)  # the inner block has ended, the outer one still holds the project
            inside.append(-1)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(change, range(16)))
    assert inside == [1, -1] * 16


def test_a_build_lock_leaves_the_project_free_for_changes(paper):
    with store.building(paper), ThreadPoolExecutor(1) as pool:
        assert pool.submit(store.open_issue, paper, "agent", "change", "t").result(timeout=5) == 1


def test_drafts_saved_at_the_same_time_are_all_kept(paper):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: store.save_draft(paper, n, f"draft {n}"), range(1, 41)))
    assert store.read_drafts(paper) == {str(n): f"draft {n}" for n in range(1, 41)}


def test_the_author_can_take_back_the_latest_reply(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "agent", "why")
    store.post(paper, n, "user", "shorten it", decision="fix")
    store.post(paper, n, "user", "", decision="ok")
    assert turn(paper) == "closed"
    assert store.retract(paper, n) == "" and turn(paper) == "agent"
    assert store.retract(paper, n) == "shorten it" and turn(paper) == "user"
    with pytest.raises(Refused):  # what is left was written by the agent
        store.retract(paper, n)
    assert [e["type"] for e in store.read_events(paper)] == ["open", "post", "post", "post", "retract", "retract"]


def test_a_reply_that_was_answered_stays(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.post(paper, n, "user", "shorten it", decision="fix")
    store.post(paper, n, "agent", "done")
    with pytest.raises(Refused):
        store.retract(paper, n)


def test_a_line_cut_off_at_the_end_of_the_log_is_left_out_and_replaced(paper):
    store.open_issue(paper, "user", "comment", "first")
    log = paper.dir / "events.jsonl"
    whole = log.read_bytes()
    log.write_bytes(whole + '{"seq": 2, "type": "open", "title": "第'.encode()[:-1])
    assert len(store.read_events(paper)) == 1
    assert store.open_issue(paper, "user", "comment", "second") == 2
    assert log.read_bytes().startswith(whole)
    assert [issue["title"] for issue in store.issues(paper).values()] == ["first", "second"]


def test_settings_changed_at_the_same_time_are_all_kept(paper):
    with ThreadPoolExecutor(8) as pool:
        jobs: list[Future[Any]] = [pool.submit(config.change_settings, **{f"k{i}": i}) for i in range(40)]
        jobs += [
            pool.submit(locales.choose, "zh"),
            pool.submit(config.trust, paper),
            pool.submit(config.register, paper),
        ]
        for job in jobs:
            job.result()
    assert config.settings() == {f"k{i}": i for i in range(40)} | {"language": "zh", "trusted": [str(paper.dir)]}


def test_any_line_separator_can_stand_in_a_reply(paper):
    n = store.open_issue(paper, "agent", "change", "A\u2028title\u0085with separators")
    store.post(paper, n, "agent", "one\u2028two\u2029three")
    assert store.issues(paper)[n]["entries"][0]["text"] == "one\u2028two\u2029three"


HOLDS = """import sys
from stet.config import load_project
from stet import store
with store.locked(load_project(sys.argv[1])):
    print("held", flush=True)
    sys.stdin.read()
"""


def test_the_project_lock_keeps_other_programs_out(paper):
    """The commands and the service change the same files."""
    pipe = subprocess.PIPE
    with subprocess.Popen([sys.executable, "-c", HOLDS, str(paper.dir)], stdin=pipe, stdout=pipe) as other:
        assert other.stdout and other.stdout.readline().strip() == b"held"
        with ThreadPoolExecutor(1) as pool:
            opened = pool.submit(store.open_issue, paper, "agent", "change", "t")
            with pytest.raises(TimeoutError):
                opened.result(timeout=0.3)
            other.communicate()
            assert opened.result(timeout=10) == 1


def test_a_reply_of_the_agent_leaves_the_authors_draft(paper):
    n = store.open_issue(paper, "agent", "change", "t")
    store.save_draft(paper, n, "half a sen")
    service.post(paper, n, "agent", "why")
    assert store.read_drafts(paper) == {str(n): "half a sen"}
    service.post(paper, n, "user", "half a sentence", "fix")
    assert store.read_drafts(paper) == {}
