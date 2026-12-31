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

## Install

Stet typesets with the TeX Live on your computer, with your packages, fonts and latexmk configuration.

| | |
|---|---|
| **[Windows](#windows)** | one command in PowerShell |
| **[macOS](#macos)** | two commands in the terminal |
| **[Linux](#linux)** | two commands in the terminal |
| [Docker](#docker) | for a server, or for documents you do not trust |

### Windows

1. **Install [TeX Live](https://tug.org/texlive/windows.html)**, if you do not have it. The full installation takes an
   hour or more. Stet is tested with TeX Live only; MiKTeX and CTeX are not supported yet.
2. **Install Stet.** Open *PowerShell* from the Start menu, paste this line and press Enter:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://github.com/0xha0/Stet/releases/latest/download/install.ps1 | iex"
   ```

   It installs Stet for you alone, without administrator rights, and [uv](https://docs.astral.sh/uv/) if you do not have
   it ([the script](install.ps1)).
3. **Open *Stet* from the Start menu.** A window with the log appears, and the page opens in your browser. Stet runs until
   you close that window.

Neither Docker nor WSL is needed. Run your agent on Windows too: a path such as `C:\Users\you\my-paper` then means the
same to the agent and to Stet.

<details>
<summary>If something does not work</summary>

| | |
|---|---|
| `latexmk was not found` | TeX Live is missing, or was installed while Stet was running. Close Stet and open it again. |
| `pdfinfo was not found` | Your TeX Live is not a full installation. Run `tlmgr install wintools`. |
| `stet` is not recognized | Open a new PowerShell window. |
| Your papers and your agent are in WSL | Install Stet inside WSL as on [Linux](#linux). The page opens in the browser of Windows all the same. |

</details>

### macOS

Needs [Homebrew](https://brew.sh) and [MacTeX](https://tug.org/mactex/).

```bash
brew install uv poppler
uv tool install "stet @ https://github.com/0xha0/Stet/releases/latest/download/stet.tar.gz"
```

Then start it, which also opens the page:

```bash
stet serve --open
```

If the shell does not find `stet`, run `uv tool update-shell` and open a new terminal.

### Linux

Needs a TeX Live with `latexmk`, [uv](https://docs.astral.sh/uv/getting-started/installation/), and poppler
(`apt install poppler-utils` or `dnf install poppler-utils`).

```bash
uv tool install "stet @ https://github.com/0xha0/Stet/releases/latest/download/stet.tar.gz"
stet serve --open
```

### Update or remove

Close Stet first. On Windows, run the command of step 2 again. On macOS and Linux:

```bash
uv tool install --force --refresh-package stet "stet @ https://github.com/0xha0/Stet/releases/latest/download/stet.tar.gz"
```

`uv tool uninstall stet` removes it; on Windows also delete *Stet* from the Start menu. The reviews stay beside your
documents, in the folder `.review` of each.

### Docker

The images are for Linux containers, and a document has to have the same path on the host and in the container. That works
on Linux and macOS; on Windows, take [the way above](#windows).

| You have | Use | Image |
|---|---|---|
| Docker only, or a server | [the full image](#the-full-image), which brings TeX Live along | 9.7 GB |
| Linux with TeX Live, and Docker | [the light image](#the-light-image) with your TeX Live mounted | 0.6 GB |

#### The full image

```bash
git clone https://github.com/0xha0/Stet.git && cd Stet
cp .env.example .env                             # set STET_DOCS
docker compose up -d --build
```

#### The light image

The container has everything but TeX, and reads the TeX Live of the host.

```bash
git clone https://github.com/0xha0/Stet.git && cd Stet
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
  run. On a Mac, install Stet [without Docker](#macos).
- It has to be a TeX Live from [tug.org](https://tug.org/texlive/), in one folder. The packages of a distribution
  (`apt install texlive`) are spread over the system and cannot be mounted; install Stet [without Docker](#linux) or
  take the full image.
- The folder is mounted read-only. Fonts installed elsewhere on the host are not visible in the container.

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
   [example paper](https://github.com/0xha0/Stet/releases/latest/download/cache-paper.zip) and unpack it.
   The agent looks at how you mark changes and asks whether it understood your macros correctly.
3. **Read and answer** in the page:

   | You say | The agent |
   |---|---|
   | **Confirm** | is done; the issue is closed |
   | **Change** | edits the text as you wrote, and typesets again |
   | **Discuss** | answers without touching the text |
   | one of its **options** | carries it out |
   | **Hold** | leaves it until you come back |

   Then press **Hand over** below the issues, and the agent goes on with the whole round. Switch to **Live** for small
   corrections: every reply then reaches it at once. This works while the agent's session is open, with an agent that a
   background command can wake, such as Claude Code. With others, the page has a message for you to copy.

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
