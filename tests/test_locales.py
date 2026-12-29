import re
import shutil
from importlib import resources, util
from pathlib import Path

import pytest

from stet import config, locales, tools
from stet.errors import Refused

SOURCES = Path(__file__).parent.parent / "frontend" / "src"
CODE = "\n".join(
    path.read_text(encoding="utf-8")
    for path in sorted(SOURCES.rglob("*.ts*"))
    if ".test." not in path.name and path.name not in ("test-setup.ts", "fake-service.ts")
)


def forms(message):
    return [message] if isinstance(message, str) else list(message.values())


def test_every_language_has_every_message_with_the_same_values():
    base = locales.MESSAGES[locales.FALLBACK]
    for messages in locales.MESSAGES.values():
        assert messages.keys() == base.keys()
        for key, message in messages.items():
            wanted = set(re.findall(r"\{\w+\}", forms(base[key])[-1]))
            assert all(set(re.findall(r"\{\w+\}", form)) == wanted for form in forms(message)), key
            assert isinstance(message, str) or "other" in message, key


def test_the_pages_take_every_word_from_the_messages_and_use_them_all():
    """That every key the pages use exists is checked by their types (`Message` in i18n.ts)."""
    assert not re.search(r"[\u4e00-\u9fff]", CODE)
    # a message named by a computed key, such as `verdict.${key}`, is found by its prefix
    prefixes = tuple(re.findall(r"`([a-z.]+\.)\$\{", CODE))
    messages = locales.MESSAGES[locales.FALLBACK]
    assert [k for k in messages if f'"{k}"' not in CODE and not k.startswith((*prefixes, "language."))] == []


def test_a_page_opens_in_the_browsers_language_until_one_is_chosen():
    assert locales.of_page("fr-FR,zh-CN;q=0.9,en;q=0.8") == "zh"
    assert locales.of_page("fr") == locales.of_page("") == locales.FALLBACK
    assert locales.choose("en") == locales.of_page("zh-CN") == "en"
    with pytest.raises(Refused, match="one of"):
        locales.choose("xx")


def test_the_agent_is_told_the_chosen_language(paper):
    config.register(paper)
    assert tools.inbox(paper.slug) == {"write_in": "the language the author writes in", "issues": []}
    locales.choose("zh")
    assert tools.inbox(paper.slug)["write_in"] == "Simplified Chinese"


def test_other_files_beside_the_messages_are_no_languages(tmp_path, monkeypatch):
    folder = tmp_path / "web" / "locales"
    shutil.copytree(Path(locales.__file__).parent / "web" / "locales", folder)
    (folder / ".DS_Store").write_bytes(b"\x00\xff")
    monkeypatch.setattr(resources, "files", lambda _: tmp_path)
    spec = util.spec_from_file_location("stet.locales_again", locales.__file__)
    assert spec and spec.loader
    again = util.module_from_spec(spec)
    spec.loader.exec_module(again)
    assert set(again.MESSAGES) == set(locales.MESSAGES)
