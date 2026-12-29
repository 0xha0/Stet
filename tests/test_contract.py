"""The files that the pages' types and tests are made from say what the service does today."""

import make_contract
import pytest


@pytest.mark.parametrize(
    "path, content",
    [(make_contract.SHAPES, make_contract.typescript), (make_contract.CONTRACT, make_contract.contract)],
)
def test_the_pages_know_the_service_as_it_is(path, content):
    assert path.read_text(encoding="utf-8") == content(), "run: uv run python scripts/make_contract.py"
