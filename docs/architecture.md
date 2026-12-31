# How Stet works

One process serves the pages and the agent's MCP tools. It keeps everything in plain files beside the document and has
no database. The agent reads and edits the document's files itself; Stet typesets them, tells where every change is
printed, and keeps the conversation.

## Words

| | |
|---|---|
| mark rule | how this author marks text: a macro and the role of each brace argument (`added`, `removed`, `note`, `skip`); written once per document, in `project.toml` |
| mark | one call of such a macro in the sources, found again at every build |
| span | text of the document that belongs to an issue: a mark, or a quote (plain source text, found by its words, or, once they were edited, followed to what the edit put in their place) |
| issue | one change or one comment; owns spans, or, when no source text could be told for it, a box the author drew on a page; has a thread |
| entry | one reply; the author's entry carries a verdict: `ok`, `pick`, `fix`, `talk`, `hold` |
| ask | a question the agent attaches to a reply when it proposes an edit instead of making it; its options are buttons in the page, and `pick` is the author's choice |
| closed | the author accepted the text (`ok`, or an option that `closes`) and wrote nothing more; whatever they write goes to the agent first, whose answer closes the issue if no new version came of it |
| handing over | the author passes the replies that wait on to the agent, all together, or, *live*, each at once |
| round | from the agent's hand-back to the author's next verdict |
| retraction | the author takes back their latest reply while nothing has followed it; the log keeps both |
| version | a stored snapshot of the sources for every build that found them changed |

## Files

```
<project dir>/            default: <document>/.review
  project.toml            source, root file, engine, mark rules
  events.jsonl            append-only log: issues opened, replies, verdicts
  spans.json              which text belongs to which issue (file, macro or none, text)
  drafts.json             the author's unsent replies
  handover.json           whether the review is live; the last reply handed over, and the last one the agent has read
  snapshots/              versions of the sources
  cache/                  instrumented copy; `renders/<PDF hash>/` holds the PDF and its page images (ignored by git)
```

`~/.stet` (or `$STET_HOME`) holds what belongs to the service: `registry.json` lists the projects it shows,
`settings.json` the chosen language and the documents whose `latexmkrc` may run, and `agent.json` when an agent last
called.

## Modules

| `src/stet/` | |
|---|---|
| `server` | HTTP: pages, JSON for the pages, MCP; refuses requests from elsewhere |
| `tools`, `cli` | the agent's operations; each is an MCP tool and a command of the same name |
| `service` | what the pages, the tools and the commands all do to a project |
| `handover` | when the agent hears of the author's replies |
| `store` | the log, the spans and the drafts; derives the issues |
| `matching` | which mark is which after an edit, and so whose issue it belongs to |
| `passages` | where a quote stands after an edit: what changed between two versions of a file, and where a passage went |
| `build` | one build: versions, where every issue stands on the pages |
| `shapes` | the form of everything stored as JSON or answered: issues, entries, rectangles, builds; the types of the pages are made from it |
| `marks` | a mark, whatever the format writes it with |
| `formats/` | everything that is particular to one kind of document |
| `pdf` | page images and the text in a part of a page |
| `project`, `config` | one project; the lists of the service |
| `system` | what Windows does its own way: locks, links, and ending a program with all it started |
| `errors`, `log` | refusals; the log |

## Waking the agent

MCP has no way for a service to start work in an idle session. So the agent leaves a command running in the background
that asks `/p/<project>/wait`, and its client wakes it when the command ends. The request is answered once replies were
handed over or, in a live review, once there is one that the agent has not read. `inbox` marks everything up to then as
read. After four minutes, and when the service stops, the answer is a 503, at which curl asks again.

One agent waits for a project at a time. A second one takes the place of the first, which is told to leave the document
alone. Whether one waits is known only to the running service and is not stored.

## When something fails

- An operation that will not do what it was asked raises `Refused` and says why, in words for whoever asked. The page gets
  the reason with a 400 (404 for an unknown project, 422 for a document that cannot be typeset), the agent gets it as the
  error of its tool, a command prints it and ends with 1.
- Any other exception is a fault of Stet. The page and the agent learn only that there was one (a JSON 500); its stack is
  in the log.
- What comes from outside is checked where it comes in: requests in `server`, the project's files where they are read.
- The log goes to the standard error output. It has the builds, the refusals by their kind, and the faults, never text of a
  document. `log.Discreet` therefore leaves out the message of an exception that could quote one.

## A build

1. The format reads the root file and every file it inputs, and finds the marks.
2. The sources are stored as a new version if they changed.
3. Each mark gets its issue: by its text, then by nearly the same text, then by its place between matched neighbours;
   what is left is reported to the agent.
4. The format typesets a copy and tells where each mark and quote is printed.
5. The pages are rendered. The page switches to the new build in one step; a failed build leaves the old one.

Replies, verdicts and drafts are accepted while a build runs. An issue opened meanwhile gets its place with the next
build. The pages show images of 150 DPI; sharper ones (300, 450) are rendered when somebody zooms in, and kept. An image
has 150 million pixels at most: a poster of size A0 stops at 300 DPI.

**For LaTeX**, step 4 writes a position probe before and after every mark and quote and runs latexmk. A probe records the
sheet it lands on, its own position and the left edge of the box its line is set in, so columns, mirrored margins and
minipages need no knowledge of the document class. Boxes the author draws lead back to the source through SyncTeX.

The copy holds a file of its own for everything in the document's folder, so that a program TeX runs cannot reach the
author's files through a link. Hidden files and folders (`.git`, `.venv`) are left out, and a file is copied again only
when it changed.

## Formats

A format is a class with seven methods, described in `src/stet/formats/base.py`: read the sources, find the marks, typeset
a copy, and lead from a place on a page back to the source. The rest of Stet knows no TeX.

To add one:

1. Write a `Format` in `src/stet/formats/<name>/`. `tests/test_formats.py` has a complete one in under 80 lines, for plain text.
2. List it in `FORMATS` in `src/stet/formats/__init__.py`. The suffix of a document's main file selects it.
3. Add what it needs to the images and to the README.

What the interface expects, and where it would have to grow:

| | |
|---|---|
| Typst, Markdown | Text sources that become a PDF: they fit as it is. The work is in finding out where a mark was printed. |
| Word | A `.docx` is not text. `read` could give its paragraphs and `marks` its tracked changes, but `service.resolve_marks` writes text files, so writing would have to become a method of the format. |
| HTML without pages | Typesetting would not end in a PDF: see the next section. |

## Viewers

The left side of the review page is a viewer. A format names its viewer, the service passes the name on, and
`frontend/src/review/viewers.ts` has the component for it. `frontend/src/review/viewer.ts` says what a viewer gets and
what it reports: an issue was chosen, the pointer is over one, the author drew a box.

There is one viewer, `pages`, for page images made from a PDF. It fits every format that can be printed to a PDF, and
that includes Word and HTML documents. A viewer for flowing text would also need places of another kind: an issue's place
is now a list of rectangles on numbered pages, in the build (`Typeset`), in the answers of the service (`Rect`) and in
the boxes that the author draws.

## Languages

Every word of the pages, including the prompts they offer to copy, comes from `src/stet/web/locales/<code>.json`.
To add a language, add a file with the same keys; a message that counts has one form per plural category. A page opens
in the browser's language until the author chooses one. The agent reads the choice as `write_in` in the results of
`inbox`, `build` and `survey_document`, and writes its titles, replies and options in it. What was written before stays
as it was, and the reasons a tool gives for refusing are in English.

## Commands

Every MCP tool is also a command, for use without the MCP server (`stet --help`): required arguments by position, the
others as options, lists as JSON. Three more are for the user: `stet serve`, `stet register <project dir>` to list an
existing project, and `stet trust <project>` to let a document run its own `latexmkrc`.

## Limits

- Marks around floats or whole environments are placed by their first and last line only.
- The build recipe (latexmk arguments, files left out of the copy) is fixed, not part of `project.toml`.
- A box is tied to the text under it and goes where that goes. One over a figure or a formula alone, or over words that
  stand twice beside the same line of the source, keeps its place on the page until the agent names the text it is about
  (`requote`).
