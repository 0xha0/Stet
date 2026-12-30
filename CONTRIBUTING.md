# Contributing

Bug reports and changes are welcome. For anything larger than a fix, please open an issue first, so that we agree on what
it should do before you write it.

## Setting up

Needs [uv](https://docs.astral.sh/uv/), Node.js 24.15 or later (or 22.22.2 or later of version 22),
poppler, and TeX Live with `latexmk`. Without TeX or poppler the tests that need them are skipped; on CI they fail.

```bash
uv sync
cd frontend && npm ci && npm run build
```

`uv run stet serve` then runs Stet from the sources.

To work on the pages, run a service with sample documents on another port than the one you review with, and Vite beside it:

```bash
export STET_HOME=/tmp/sample/home
uv run python scripts/make_sample.py /tmp/sample     # documents with issues in every state
uv run stet serve --port 6282
cd frontend && npm run dev                           # hands requests on to port 6282, or to STET_URL
```

## Before you send a change

```bash
uv run ruff check src tests scripts && uv run ruff format --check src tests scripts && uv run ty check
uv run pytest
cd frontend && npm run check && npm test
```

- [docs/architecture.md](docs/architecture.md) says what each module is for, and how to add a format or a viewer.
- The types the pages use are made from `src/stet/shapes.py`, and the service they are tested with is held to what the
  real one answers. After a change of an answer, a request or a rule of the conversation run
  `uv run python scripts/make_contract.py`; the tests say when that is due.
- `ruff check` also refuses a function with more than nine ways through it; name its steps instead.
- `npm run check` tests format, common mistakes (also in the dependencies of React hooks), types, and the rules of
  [docs/frontend-structure.md](docs/frontend-structure.md). [DESIGN.md](DESIGN.md) says how the pages look and
  why.
- `uv run ruff format` and `npm run format` write the format; lines are at most 120 characters.
- A fix comes with a test that fails without it.
- Stet runs on Linux, macOS and Windows, and CI tests Linux and Windows. What Windows does its own way stands in
  `src/stet/system.py`; a path inside a document is written with `/` everywhere.
- Every word of the pages stands in `src/stet/web/locales/`; a new message needs all languages.
- Comments say what the code does now. Commit messages follow
  [Conventional Commits](https://www.conventionalcommits.org).
- Sample texts are invented. Please do not add parts of real papers or reviews.

## Releasing

Set `version` in `pyproject.toml`, run `uv lock`, and push a tag `v<version>`. CI packs Stet with its built pages, installs
it on Windows from `install.ps1`, and publishes the release.

By sending a change you agree that it is published under the [Apache License 2.0](LICENSE).
