<div align="center">

<img src="frontend/public/app/icon.svg" width="88" alt="">

# Stet

**Review a LaTeX paper together with your coding agent, on the typeset page.**

You read the PDF and answer. The agent edits the source and answers back.<br>
Every change is an issue with a thread, beside the text it is about.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/review-dark.webp">
  <img src="docs/images/review-light.webp" width="960" alt="A typeset paper on the left with numbered changes; on the right the thread of change 4, where the agent asks a question with three answers to choose from">
</picture>

</div>

In proofreading, *stet* ("let it stand") under a row of dots keeps the text as it is. Here it is what you say to a change
you accept. The letters also stand for **S**hared **T**eX **E**diting **T**hreads.

## What it does

- **Shows changes where they are printed.** Stet reads the macros you already mark text with, such as `\revised{..}` or
  `\sout{..}`, and highlights each one on the page. There is nothing to install in the document.
- **Keeps one thread per change.** Confirm it, ask for another edit, ask a question, or put it on hold. When a decision is
  yours, the agent offers options as buttons.
- **Lets you comment anywhere.** Drag a box on a page: the comment is tied to the source text below it and moves with it.
- **Remembers every version** that was built, and shows what changed since you last looked.
- **Works with any agent that speaks [MCP](https://modelcontextprotocol.io)**, such as Claude Code or Codex. Everything
  runs on your machine, without an account.

Your files are typeset in a copy. Stet itself changes a document in one case only: when you accept or reject a change
and the agent takes its markup out.

## Quick start

Pick the way that fits your machine:

| You have | Use | Image |
|---|---|---|
| macOS or Linux with TeX Live | [your own TeX Live, no container](#with-your-own-tex-live) | no image |
| Linux with TeX Live, and Docker | [the light image](#the-light-image) with your TeX Live mounted | 0.6 GB |
| Docker only, or a server | [the full image](#the-full-image), which brings TeX Live along | 9.7 GB |

In all three cases the page is then at **<http://localhost:6281>**.

### With your own TeX Live

Needs [uv](https://docs.astral.sh/uv/), Node.js 22.12 or later, poppler, and a TeX Live or MacTeX with `latexmk`.

```bash
brew install uv node poppler        # macOS; on Linux take them from your distribution
git clone https://github.com/0xha0/stet.git && cd stet
(cd frontend && npm ci && npm run build)
uv run stet serve
```

Stet finds `latexmk` on your `PATH` and in `/Library/TeX/texbin`. Documents are typeset with
your packages, your fonts and your own latexmk configuration.

### The light image

The container has everything but TeX, and reads the TeX Live of the host.

```bash
git clone https://github.com/0xha0/stet.git && cd stet
cp .env.example .env
```

Set these lines in `.env`:

```bash
STET_DOCS=/home/you/papers                       # the folder that holds your documents
COMPOSE_FILE=compose.yaml:compose.light.yaml
STET_TEXLIVE=/usr/local/texlive/2026             # the folder that holds `bin` and `texmf-dist`
```

```bash
docker compose up -d --build
```

- **For Linux hosts only.** The TeX Live of a Mac or of Windows holds programs for that system, which a container cannot
  run. On a Mac, take the first way.
- It has to be a TeX Live from [tug.org](https://tug.org/texlive/), in one folder. The packages of a distribution
  (`apt install texlive`) are spread over the system and cannot be mounted; take the first way or the full image.
- The folder is mounted read-only. Fonts installed elsewhere on the host are not visible in the container.

### The full image

```bash
git clone https://github.com/0xha0/stet.git && cd stet
cp .env.example .env                             # set STET_DOCS
docker compose up -d --build
```

<details>
<summary>Settings and updates of both images</summary>

| In `.env` | |
|---|---|
| `STET_DOCS` | Mounted at the same path in the container, so that a path means the same to you, to the agent and to Stet. Only documents in this folder can be reviewed. |
| `STET_STATE` | Where the list of documents is kept. Default: `~/.stet` |
| `STET_PORT` | Default: 6281. Open to this machine only |
| `TZ` | Time zone of the times in the threads |

After an update, run `docker compose up -d --build` again. Connected agents and open pages go on working. The log is in
`docker compose logs -f`. A document that asks for fonts of the host needs them added to the image.

</details>

## Start a review

1. **Connect your agent.** Open <http://localhost:6281> and copy the text of step 1 to your agent, or do it by hand:

   ```bash
   claude mcp add --transport http -s user stet http://localhost:6281/mcp    # Claude Code
   codex mcp add stet --url http://localhost:6281/mcp                        # Codex
   ```

2. **Tell it which document to review.** Step 2 on the same page writes the request for you. To try Stet first, take the
   paper in [`examples/cache-paper`](examples/cache-paper). The agent looks at how you mark changes and asks whether it
   understood your macros correctly.
3. **Read and answer** in the page:

   | You say | The agent |
   |---|---|
   | **Confirm** | is done; the issue is closed |
   | **Change** | edits the text as you wrote, and typesets again |
   | **Discuss** | answers without touching the text |
   | one of its **options** | carries it out |
   | **Hold** | leaves it until you come back |

   Then tell the agent that you are done with this round.

An agent that supports skills can also use [`skill/stet`](skill/stet/SKILL.md), which describes its side of the work.

## Safety

- **Do not put `stet serve` on a network.** It has no sign-in. It listens on your own machine only and turns down requests
  from other web pages, but whoever reaches the port can read and edit your documents.
- **Documents from other people:** Stet does not run a `latexmkrc` that comes with a document, stops a build after ten
  minutes, and changes nothing outside its own copy. TeX can still *read* any file that you can and print it into the PDF.
  Use the full image for documents you do not trust. If you trust one and it needs its `latexmkrc`: `stet trust <document>`.

Found a hole? See [SECURITY.md](SECURITY.md).

## What it does not do yet

- Several people reviewing one document. This is planned as a separate package with invitations and sign-in; the
  local version stays without accounts.
- Formats other than LaTeX. TeX is [one module](docs/architecture.md#formats) behind an interface that others can fill.
- Find changes from a git diff instead of markup, or typeset again by itself when the source changes.
- Follow `\import` and similar wrappers; it follows `\input`, `\include` and `\subfile`.

## More

| | |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How Stet works, what it stores, and how to add a format or a viewer |
| [docs/frontend-structure.md](docs/frontend-structure.md) | The parts of the pages and the rules between them |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setting up, testing, sending changes |

## Licence

[Apache-2.0](LICENSE)
