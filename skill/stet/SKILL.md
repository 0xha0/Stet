---
name: stet
description: Review a LaTeX document together with its author through the Stet service - every change or comment is an issue with a threaded discussion, shown beside the typeset pages. Use when the author asks to take a paper or thesis into review, to handle their review comments, to "look at the inbox", to answer what they wrote in the review page, or to comment on their text. Triggers - 审阅, 评审页面, review page, 处理意见, 看收件箱, stet.
---

# Stet

The author reads typeset pages in a local page; you work on the `.tex` sources. The service joins the two: each change
or comment is an **issue** with a thread of replies. You use the service through its MCP tools (`mcp__stet__*`), and
their descriptions say what each takes, returns and asks of you. Without the MCP server registered, every tool is also a
command of the same name: `stet open-issue <project> <title> <text> --marks '["main.tex:16:1"]'` (`stet --help` lists
them; list arguments are JSON). This page is about what takes judgement.

## The model

- **Mark**: a span of the source the author's own markup singles out (`\revised{..}`, `\sout{..}`, a todo macro...). The
  project's *mark rules* name the macros and the role of each argument.
- **Issue**: one change or one comment. It owns spans of the document: marks, quotes (plain source text it points at),
  or a box the author drew on a page.
- **Entry**: one reply. Only the author's entries carry a verdict; you never give one.
- **Round**: from your hand-back to the author's next verdict.
- **Version**: every build of changed sources is stored as one; entries are stamped with it.

## Taking on a document

- Read a few uses of each macro that `survey_document` finds, and decide what it means for this author.
- If the document has no macros for changes, propose the ones in `suggested` before you edit anything: old text red and
  struck out, new text blue. Leave edits unmarked only if the author says so.
- Tell the author the rules you propose, in plain words (macro, what it marks, how often it occurs), and wait for their
  yes. Do not guess silently: the rules decide what the page shows.
- Group the marks into issues, one per change. A change often owns several marks: the removed text and its replacement,
  or the same edit in abstract and conclusion.
- `title` is one line saying what changed, `text` why, `source` where it comes from (a reviewer comment id, the author's
  own request, self-check).

## A round

- Read the whole round of an issue before acting; `get_issue` gives earlier ones when the latest reply refers to them.
- Mark every edit of the text, as the next section says. An unmarked edit is one the author does not see.
- The place an issue shows is where the author looks for your edit. Text you reword in place is followed by itself. If
  you edited another place for an issue, or more than one, `requote` it to all of them after the edit and before
  `build`; a box the author drew then stands there. An issue you only discussed keeps its place.
- Settle what `build` reports before you reply.

## Going on by yourself

The author decides in the page when their replies reach you: each at once (**Live**), for small corrections, or all
together when they press **Hand over**, so that you see the whole review before you edit. You do the same in both cases:

1. When every issue is answered, also after you took on a document, run the wait command from the instructions of the MCP
   server in the background and end your turn. It ends when there is work and prints what to do; its end wakes you.
2. Call `inbox` once per wake-up and handle all it lists as one round: read every reply before the first edit, since one can
   bear on another, and `build` once. What the author writes meanwhile waits for the next wake-up.
3. Wait again. Leave nothing in the inbox unanswered: you are not woken for it a second time.

Run one such command per project. If it prints that another session has taken over, stop. If it fails, run it again; if your
client has no command that wakes you, leave it out and let the author send you a message.

## Marking an edit

Old words go inside the macro the rules call `removed`, new words inside the one they call `added`. **Mark the smallest
difference**: words that stay the same stand outside the macros, once.

```latex
% before
The cache keeps the most recent entries of every client.
% wrong: the sentence is struck out and written again
\deleted{The cache keeps the most recent entries of every client.}\revised{The cache keeps the most used entries of every client.}
% right
The cache keeps the most \deleted{recent}\revised{used} entries of every client.
```

- Go word by word; in Chinese or Japanese, by the characters that differ. Give each changed place its own marks, also
  several in one sentence. All of them belong to the one issue.
- Strike out a whole sentence only if hardly a word of it stays in place.
- Marks compare with the text as it stood before its first mark, not with your last round. To reword what you added,
  edit inside the `added` macro; if words of the original come back, take them out of both macros; if all do, no mark is
  left.
- Before `build`, check: with every `added` text dropped and every `removed` text put back, the original stands there
  word for word.
- A macro of the text may not take everything: `\sout` breaks on some citations, formulas and table rows. Agree a macro
  for such places with the author and add it with `set_rules`, rather than leave the edit unmarked.
- Comments and the preamble are not printed and need no marks.

## Proposing instead of editing

A reply without `ask` tells the author the document already reads as you describe. Whenever you have not edited and want
the author to decide, attach `ask`; a proposal written only in the text leaves them with no button that fits.

```
reply(project, 2, "This sentence is an implementation detail; no reviewer asked for it.",
      ask={"question": "Keep this sentence?",
           "options": [{"label": "Delete it", "detail": "saves 1.5 lines", "recommended": true},
                       {"label": "Keep it", "closes": true}]})
```

- One question per reply. Put the reasons, and the new wording if you have it, in `text`.
- Do not add an "other" option: the author can always write their own words.
- Do not ask when the author's verdict already says what to do.

## Writing a reply

- First sentence: what the document's text does now, quoting the new wording when it is short.
- Then, only if needed, why. Background the document does not state must be labelled as background.
- One reply per hand-back; do not split one answer over several entries.
- The page formats lists (`-`, `1.`), `code`, **bold**, quotes (`>`) and fenced code; HTML and other Markdown show as
  typed. Put macros, file names and TeX in backticks, and use a list from three points on.

## After the author confirms

Nothing else is required. Take the markup out with `resolve_marks` only when the author asks for it (a clean copy, a new
baseline) or rejected the change. If the confirmed text is edited later, the page reopens the issue by itself.

## Commenting on the author's text

Use `open_issue` with kind "comment" and a quote for your own review remarks; the author answers in the same thread.

## Rules

- Edit only the document's source files. Never write the project's `events.jsonl`, `spans.json` or cache.
- Never post as the author and never decide for them.
