"""Find the document's .tex files and the marks its author's rules describe."""

from __future__ import annotations

import posixpath
import re
from bisect import bisect_left
from collections.abc import Iterator
from difflib import Match, SequenceMatcher
from pathlib import Path
from typing import Any

from ...errors import Refused
from ...marks import Mark, line_of
from ...passages import occurrences
from ...project import Project, Rule
from ...shapes import Role
from ...util import encoding_of, inside

MACRO_NAME = re.compile(r"[A-Za-z@]+")
INCLUDE = re.compile(r"\\(?:input|include|subfile)\s*\{([^}]+)\}|\\input\s+([^\s{}\\%]+)")
DEFINER = r"""\\(?:(?:new|renew|provide)commandx?|(?:new|renew|provide)robustcmd|DeclareRobustCommandx?
    |(?:New|Renew|Provide|Declare)DocumentCommand|[gex]?def)(?![A-Za-z@])"""
DEFINED = re.compile(rf"(?:{DEFINER}|\\let)\s*\*?\s*\{{?\s*$", re.X)  # stands before the name of a macro
DEFINITION = re.compile(  # of a macro: its name, its arguments, and the brace that opens what it stands for
    rf"""{DEFINER}\s*\*?\s*\{{?\s*\\(?P<name>[A-Za-z@]+)\s*\}}?\s*
    (?: \[(?P<count>\d)\]\s*(?:\[[^\]]*\]\s*)?                     # \newcommand: how many, and a default
      | (?P<hashes>(?:\#\d)+)                                    # \def: each of them
      | \{{(?P<letters>(?:[^{{}}]|\{{[^{{}}]*\}})*)\}}\s*(?=\{{)    # \NewDocumentCommand: a letter for each
    )?\{{""",
    re.X,
)
TOKEN = re.compile(r"%[^\n]*|\\([A-Za-z@]+|.)", re.S)  # a comment, or a control sequence
BLANK = re.compile(r"(?:\s|%[^\n]*(?:\n|$))*")
SPACES = re.compile(r"[ \t]*")
BRACE = re.compile(r"\\.|%[^\n]*|([{}])", re.S)  # what is escaped or in a comment is matched, but is no brace
LISTING = re.compile(r"\{((?:[BL]?[Vv]erbatim|lstlisting|minted|comment|filecontents)\*?)\}")  # after \begin
INLINE = re.compile(r"\*?(?:\[[^\]]*\])?(?:\{([^{}]*)\}|([^\sA-Za-z}]))")  # after \verb and its like
ASSIGNED = re.compile(r"\s*\\[A-Za-z@]+\s*=?\s*\\[A-Za-z@]+")  # after \let
IN_CONDITION = re.compile(r"%[^\n]*|\\([A-Za-z@]+|.)|([{}])", re.S)  # a comment, a control sequence, or a brace
BRANCHES_IN_BRACES = r"""(?:def|cs)(?:macro|param|prefix|protected|ltxprotect|empty|void|equal|string|strequal|counter
    |length|dimen)|(?:cs)?(?:un)?def|ltxcounter|str(?:equal|empty)|blank|(?:num|dim)(?:comp|equal|greater|less)|numodd
    |boolexp[er]|bool|toggle|inlist(?:cs)?|patchable|rmnum|thenelse|thispageodd"""  # tests of etoolbox and ifthen
OPENS = re.compile(rf"if(?!(?:f|{BRANCHES_IN_BRACES})$)", re.X)  # a condition that ends at a \fi
GROUP = re.compile(r"\{[^{}]*\}")
COMMAND_END = re.compile(r"\\[A-Za-z@]+\*?$")
ARGUMENTS_END = re.compile(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\]|\{[^{}]*\})*\s*$")  # a command with some of its arguments
ADDRESS = re.compile(r"\s*\{[^{}]*\}")  # after \url: % and & are letters in it
FORMULA = re.compile(
    r"""\\begin\{((?:equation|align(?:at)?|flalign|gather|multline|eqnarray|(?:display)?math|IEEEeqnarray)\*?)\}
    .*?\\end\{\1\} | (?<!\\)\\\[.*?\\\]""",
    re.S | re.X,
)
BETWEEN_PIECES = re.compile(  # what no running text holds: it stands between paragraphs, items, cells and the like
    r"""\\\\\*?(?:\[[^\]]*\])? | (?P<letter>\\[^A-Za-z@]) | %[^\n]* | \n[ \t]*(?=\n) | &
    | \\(?:begin|end)\{[^{}]*\}(?:<[^<>\n]*>)?(?:\[[^\]]*\]|\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})*
    | \\(?:item|bibitem)(?![A-Za-z])(?:<[^<>\n]*>)?(?:\[[^\]]*\])?
    | \\(?:part|chapter|(?:sub)*(?:section|paragraph)|caption|title|author|date
        |multicolumn\{[^{}]*\}\{(?:[^{}]|\{[^{}]*\})*\}
        |multirow(?:\[[^\]]*\])?\{[^{}]*\}(?:\[[^\]]*\])?\{[^{}]*\})\*?\s*(?:\[[^\]]*\])?\s*\{
    | \\(?:(?:h?h|Xh|hdash|cdash)?line|(?:top|mid|bottom)rule|c(?:line|midrule)|addlinespace|specialrule
        |end(?:first)?head|end(?:last)?foot|rowcolor|label|vspace|vskip|(?:big|med|small)skip|(?:clear|new)page|par|centering|raggedright|noindent
        |mark(?:both|right)|(?:this)?pagestyle|(?:set|addto)(?:length|counter)
        |input|include|bibliographystyle|maketitle|tableofcontents)(?![A-Za-z@])\*?
        (?:\([^)]*\)|\[[^\]]*\]|\{[^{}]*\})*""",
    re.X,
)
ARGUMENT_BEFORE = re.compile(  # a command, or an argument of one, and behind it
    r"(?:\}|\\[A-Za-z@]+\*?)[ \t]*(?:%[^\n]*\n[ \t]*)*$"
)
ARGUMENT_AHEAD = re.compile(r"(?:[ \t]*%[^\n]*\n)*[ \t]*\{")  # one more argument
SPAN_LINES = 20  # source_span looks this many lines around the line it is given,
SPAN_RUN = 6  # counts only runs of this many equal letters,
SPAN_GAP = 80  # joins runs at most this many letters further apart in the source than in print,
SPAN_COVER = 0.7  # and must find this share of the printed letters;
SPAN_LENGTH = 4  # it looks at least so many letters ahead for each printed one,
SPAN_GROWTH = 1.5  # and widens a span to whole brace groups up to this factor
MARKUP_HINTS = ("color", "sout", "uline", "uwave", "xout", "hl{", "st{", "todo", "marginpar", "added", "deleted")
MARKUP_PACKAGES = {"changes", "todonotes", "ulem", "soul", "easyReview", "trackchanges"}
RAW_COMMANDS = ("textcolor", "color", "sout", "added", "deleted", "replaced", "todo", "hl")


def macro_name(written: str) -> str:
    name = written.lstrip("\\")
    if not MACRO_NAME.fullmatch(name):
        raise Refused(f"mark rule: {name!r} is not a macro name")
    return name


def strip_comments(text: str) -> str:
    return re.sub(r"(\\.)|%[^\n]*", lambda m: m[1] or "", text, flags=re.S)


def prose(passage: str) -> str:
    """A passage without its comments and the names of files it reads."""
    return INCLUDE.sub("", strip_comments(passage))


def literal(text: str) -> list[tuple[int, int]]:
    """The parts of a source that TeX does not typeset as running text, in order: comments, listings, \\verb, addresses,
    and what stands behind \\iffalse. A macro there is not called."""
    spans, at = [], 0
    ends = _branch_ends(text) if "\\iffalse" in text else {}
    while token := TOKEN.search(text, at):
        at, name = token.end(), token[1]
        if name is None:
            end = at + 1  # with the end of its line
        elif name == "let":
            at = _end(ASSIGNED, text, at)
            continue
        elif name == "begin" and (listing := LISTING.match(text, at)):
            end = text.find(f"\\end{{{listing[1]}}}", at)
        elif name in ("verb", "lstinline", "mintinline"):
            end = _inline_end(text, at, name)
        elif name in ("url", "href", "path", "nolinkurl") and (address := ADDRESS.match(text, at)):
            end = address.end()
        elif name == "iffalse":
            end = ends.get(at, 0)
        else:
            continue
        if end > 0:  # what never ends is not what it looks like
            at = min(end, len(text))
            spans.append((token.start(), at))
    return spans


def _inline_end(text: str, at: int, name: str) -> int:
    opened = INLINE.match(text, at)
    if name == "mintinline" and opened:  # the language comes first
        opened = INLINE.match(text, opened.end())
    if not opened:
        return at
    return text.find(opened[2], opened.end()) + 1 if opened[2] else opened.end()


def _branch_ends(text: str) -> dict[int, int]:
    """Where the first branch of each condition ends, by the place behind its \\if. A condition that does not end within
    the braces around it is left out: its \\if is only a part of what a macro stands for."""
    ends: dict[int, int] = {}
    opened: list[tuple[int, int]] = []  # the place behind the \\if, and how many braces were open there
    depth = 0
    for m in IN_CONDITION.finditer(text):
        name, brace = m[1] or "", m[2]
        if brace == "{":
            depth += 1
        elif brace:
            depth = max(0, depth - 1)
            while opened and opened[-1][1] > depth:
                opened.pop()
        elif OPENS.match(name):
            opened.append((m.end(), depth))
        elif opened and name in ("fi", "else"):
            ends.setdefault(opened[-1][0], m.start())
            if name == "fi":
                opened.pop()
    return ends


def read(project: Project) -> dict[str, str]:
    """Text of the root file and of every file it inputs, in reading order, by its path relative to the source root.
    Files outside that folder are left out: they are not the document's, and a copy of them would have no place of its
    own."""
    texts: dict[str, str] = {}

    def visit(rel: str) -> None:
        rel = posixpath.normpath(rel)
        path = project.source / rel
        if rel in texts or not inside(rel) or not path.is_file():
            return
        texts[rel] = path.read_text(encoding=encoding_of(path.read_bytes()))
        for braced, bare in INCLUDE.findall(strip_comments(texts[rel])):
            target = Path((braced or bare).strip())
            if target.suffix != ".tex":
                target = target.with_name(target.name + ".tex")
            visit(target.as_posix())

    visit(project.root)
    return texts


def _end(pattern: re.Pattern[str], text: str, at: int) -> int:
    """Where a pattern that may be empty ends if it is read at `at`."""
    found = pattern.match(text, at)
    return found.end() if found else at


def _group(text: str, i: int, open_ch: str, close_ch: str) -> int:
    """Offset just past the group that opens at i; -1 if it never closes."""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "%":
            i = text.find("\n", i)
            if i < 0:
                return -1
            continue
        depth += (c == open_ch) - (c == close_ch)
        i += 1
        if depth == 0:
            return i
    return -1


def _arguments(text: str, j: int, rule: Rule) -> tuple[int, list[tuple[Role, int, int]]] | None:
    """End of a call's arguments and the content span of each brace argument; None if they are not all there."""
    k = _end(SPACES, text, j)
    if text.startswith("[", k):  # an optional argument is passed over
        close = _group(text, k, "[", "]")
        j = close if close > 0 else j
    segs: list[tuple[Role, int, int]] = []
    for role in rule.args:
        k = _end(BLANK, text, j)
        close = _group(text, k, "{", "}") if text.startswith("{", k) else -1
        if close < 0:
            return None
        segs.append((role, k + 1, close - 1))
        j = close
    return j, segs


def scan_marks(text: str, rules: list[Rule], file: str = "") -> list[Mark]:
    """Every call of a rule's macro outside comments, listings and macro definitions, in source order."""
    by_name = {rule.macro: rule for rule in rules}
    newlines = [m.start() for m in re.finditer("\n", text)]
    unread = dict(literal(text))
    marks, i = [], 0
    while token := TOKEN.search(text, i):
        i = unread.get(token.start(), token.end())
        rule = by_name.get(token.group(1) or "")
        if rule is None:
            continue
        defined = DEFINED.search(text, max(0, token.start() - 40), token.start())
        found = None if defined else _arguments(text, i, rule)
        if found is None:
            continue
        i, segs = found
        line, end_line = bisect_left(newlines, token.start()) + 1, bisect_left(newlines, i) + 1
        marks.append(Mark(file, rule.macro, rule.label, token.start(), i, line, end_line, segs))
    return marks


SUGGESTED = {  # to an author whose document has no markup of its own
    "preamble": "\n".join(
        [
            r"\usepackage{xcolor}",
            r"\usepackage[normalem]{ulem}",
            r"\newcommand{\deleted}[1]{\textcolor{red}{\sout{#1}}}",
            r"\newcommand{\revised}[1]{\textcolor{blue}{#1}}",
        ]
    ),
    "rules": [{"macro": "deleted", "args": ["removed"]}, {"macro": "revised", "args": ["added"]}],
}


def survey(project: Project) -> dict[str, Any]:
    """What an agent needs to propose mark rules: defined macros that look like markup, and their use counts."""
    texts = read(project)
    body = "\n".join(strip_comments(t) for t in texts.values())

    def uses(name: str) -> int:
        return len(re.findall(rf"\\{name}(?![A-Za-z@])", body))

    found = []
    for m in DEFINITION.finditer(body):
        end = _group(body, m.end() - 1, "{", "}")
        definition = body[m.end() : end - 1] if end > 0 else ""
        letters = re.sub(r"\{[^{}]*\}|[^A-Za-z]", "", m["letters"] or "")
        if any(hint in definition.lower() for hint in MARKUP_HINTS):
            found.append(
                {
                    "macro": m["name"],
                    "args": int(m["count"] or 0) or (m["hashes"] or "").count("#") or len(letters),
                    "definition": definition[:200],
                    "uses": uses(m["name"]) - 1,
                }
            )
    packages = {
        p.strip() for group in re.findall(r"\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}", body) for p in group.split(",")
    }
    return {
        "files": list(texts),
        "candidate_macros": found,
        "markup_packages": sorted(packages & MARKUP_PACKAGES),
        "raw_command_counts": {name: n for name in RAW_COMMANDS if (n := uses(name))},
        "suggested": SUGGESTED,
    }


def source_span(text: str, line: int, printed: str) -> tuple[tuple[int, int], str] | None:
    """The place of the source that was typeset as `printed`, and the printed text in whole words; None if it cannot be
    told, as when the same words stand twice beside the line. It is looked for around `line`, then, as the text may have
    changed since it was typeset, in the whole file. The two are compared by their letters and digits alone, so hyphens,
    line breaks, formulas and commands in between do not matter. The span ends at whole words, and at whole brace groups
    unless they reach much further."""
    ends = [0, *(m.end() for m in re.finditer("\n", text)), len(text)]

    def begin(i: int) -> int:
        return ends[max(0, min(i, len(ends) - 1))]

    def around(lines: int) -> tuple[int, int]:
        ahead = min(len(text), begin(line - 1) + SPAN_LENGTH * len(printed))
        return begin(line - 1 - lines), max(begin(line + lines), ahead)

    runs = [run for lines in (1, SPAN_LINES) if (run := _printed_run(text, *around(lines), printed))]
    run = max(runs, key=lambda run: run[2], default=None) or _printed_run(text, 0, len(text), printed)
    if run is None:
        return None
    places = occurrences(text, text[run[0] : run[1]])
    apart = [abs(line_of(text, start) - line) for start, _ in places]
    if apart.count(min(apart)) > 1:
        return None
    start, end = _whole_span(text, *places[apart.index(min(apart))], printed)
    return (start, end), whole_words(printed, text[start:end])


def _whole_span(text: str, start: int, end: int, printed: str) -> tuple[int, int]:
    start, end = _whole_words(text, start, end)
    if text[end : end + 1] == printed.rstrip()[-1:] and text[end : end + 1] in ".,;:!?。，；：！？":
        end += 1
    start, end = _whole_formulas(text, start, end)
    if COMMAND_END.search(text[start:end]) and (m := GROUP.match(text, end)):
        end = m.end()  # the span stopped between a command and its argument
    wide = _whole_groups(text, start, end)
    return wide if wide[1] - wide[0] <= SPAN_GROWTH * (end - start) else (start, end)


def _printed_run(text: str, lo: int, hi: int, printed: str) -> tuple[int, int, int] | None:
    """From the first to the last letter of text[lo:hi] that was printed: the longest run of letters the two share, and
    the runs beside it as far as they stand as close as in print, and how many letters they share. None if that is too
    little of what was printed."""
    at = [i for i in range(lo, hi) if text[i].isalnum()]
    letters = "".join(c for c in printed if c.isalnum())
    size = max(1, min(SPAN_RUN, len(letters)))

    def runs(of: str) -> list[str]:
        return [of[i : i + size] for i in range(len(of) - size + 1)]

    # compared by the shortest runs that count, which is much faster than letter by letter
    same = SequenceMatcher(None, runs(letters), runs("".join(text[i] for i in at)), autojunk=False)
    blocks = [Match(b.a, b.b, b.size + size - 1) for b in same.get_matching_blocks() if b.size]
    if not blocks:
        return None
    first = last = blocks.index(max(blocks, key=lambda b: b.size))
    while first and _near(blocks[first - 1], blocks[first]):
        first -= 1
    while last + 1 < len(blocks) and _near(blocks[last], blocks[last + 1]):
        last += 1
    shared = len({i for b in blocks[first : last + 1] for i in range(b.a, b.a + b.size)})
    if shared < SPAN_COVER * len(letters):
        return None
    return at[blocks[first].b], at[blocks[last].b + blocks[last].size - 1] + 1, shared


def _near(a: Match, b: Match) -> bool:
    """Whether two runs stand about as far apart in the source as in print."""
    return (b.b - a.b) - (b.a - a.a) <= SPAN_GAP


def _in_word(text: str, i: int) -> bool:
    """Whether position i cuts a word of an alphabetic script (Chinese has no word breaks to respect)."""
    return text[i - 1].isascii() and text[i - 1].isalnum() and text[i].isascii() and text[i].isalnum()


def _whole_words(text: str, start: int, end: int) -> tuple[int, int]:
    while start > 0 and _in_word(text, start):
        start -= 1
    while end < len(text) and _in_word(text, end):
        end += 1
    return start, end


def _whole_formulas(text: str, start: int, end: int) -> tuple[int, int]:
    """Widen a span whose end or start lies inside $..$ to the whole formula."""
    paragraph = max(text.rfind("\n\n", 0, start), 0)
    dollars = [m.start() for m in re.finditer(r"(?<!\\)\$", text[paragraph:])]
    for left, right in zip(dollars[::2], dollars[1::2], strict=False):
        left, right = paragraph + left, paragraph + right + 1
        if left < start < right:
            start = left
        if left < end < right:
            end = right
    return start, end


def _braces(text: str, start: int, end: int) -> Iterator[re.Match]:
    return (m for m in BRACE.finditer(text, start, end) if m[1])


def unmatched_braces(text: str, start: int, end: int) -> tuple[list[re.Match], list[re.Match]]:
    """The closing and the opening braces of text[start:end] whose partner is outside it."""
    closing, opening = [], []
    for m in _braces(text, start, end):
        if m.group() == "{":
            opening.append(m)
        elif opening:
            opening.pop()
        else:
            closing.append(m)
    return closing, opening


def whole_parts(text: str, unread: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The parts of a source that `pieces` does not cut: its literal ones, `unread`, and displayed formulas."""
    return unread + [(m.start() - 1, m.end()) for m in FORMULA.finditer(text)]  # not even where they begin


def pieces(text: str, start: int, end: int, whole: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The parts of a span that are typeset as one run of text each, so that a probe can stand on both sides of them:
    paragraphs, items, headings, cells of a table. None of them cuts a brace group. `whole`: see `whole_parts`."""
    comment = next((a for a, b in whole if a < end <= b and text[a] == "%"), end)
    end = _past_arguments(text, max(start, comment))
    near = [(a, b) for a, b in whole if a < end and b > start]
    cuts = [
        m.span()
        for m in BETWEEN_PIECES.finditer(text, start, end)
        if not m["letter"]
        and not any(a < m.start() < b for a, b in near)
        and not (m.group().startswith("%") and _argument(text, m.start()))
    ]
    out, at = [], start
    for cut, after in [*cuts, (end, end)]:
        argument = _argument(text, at)  # its command is not part of the piece: the piece begins inside
        out += _whole_pieces(text, argument.end() if argument and argument.end() < cut else at, cut, near)
        at = max(at, after)
    return out


def _argument(text: str, at: int) -> re.Match[str] | None:
    """What leads into the next argument of a command, if `at` lies between it and the command: a probe there would be
    taken for the argument."""
    return ARGUMENT_AHEAD.match(text, at) if ARGUMENT_BEFORE.search(text, max(0, at - 200), at) else None


def _past_arguments(text: str, at: int) -> int:
    """`at`, or the end of the last argument if it lies between the arguments of a command."""
    while argument := _argument(text, at):
        depth = 1
        for m in _braces(text, argument.end(), len(text)):
            depth += 1 if m.group() == "{" else -1
            if not depth:
                break
        if depth:
            break
        at = m.end()
    return at


def _whole_pieces(text: str, start: int, end: int, whole: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The parts of a run of text between the braces whose partner is outside it, without the space at their ends."""
    closing, opening = unmatched_braces(text, start, end)
    braces = [m.span() for m in [*closing, *opening] if not any(a < m.start() < b for a, b in whole)]
    out, at = [], start
    for lo, hi in [*braces, (end, end)]:  # this is their order
        part = text[at:lo]
        if hi > lo and text[lo] == "{" and (command := ARGUMENTS_END.search(part)):
            part = part[: command.start()]
        words = part.strip()
        if re.search(r"[^\s{}~]", re.sub(r"\\[A-Za-z@]+\*?", "", words)):
            first = at + part.index(words)
            out.append((first, first + len(words)))
        at = hi
    return out


def _whole_groups(text: str, start: int, end: int) -> tuple[int, int]:
    """Widen a span until it holds every brace group it cuts, with the command the group belongs to."""
    closing, opening = unmatched_braces(text, start, end)
    missing = len(opening)
    for m in _braces(text, end, len(text)) if missing else ():
        missing += 1 if m.group() == "{" else -1
        end = m.end()
        if not missing:
            break
    outside = unmatched_braces(text, 0, start)[1] if closing else []
    if closing and len(outside) >= len(closing):
        start = outside[-len(closing)].start()
    if text[start : start + 1] == "{" and (m := COMMAND_END.search(text[:start])):
        start = m.start()
    return start, end


def whole_words(printed: str, source: str) -> str:
    """The boxed text without the halves of words the box cut: read from its source where that is plain text."""
    if not re.search(r"[\\$~%]", source):
        return " ".join(source.split())
    words = printed.split()
    if len(words) > 2 and not re.search(rf"(?<!\w){re.escape(words[0])}", source):
        words = words[1:]
    if len(words) > 2 and not re.search(rf"{re.escape(words[-1])}(?!\w)", source):
        words = words[:-1]
    return " ".join(words)
