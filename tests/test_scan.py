import time

import pytest

from conftest import edit
from stet import tools
from stet.build import scan_project
from stet.config import create_project, engine_of, load_project, make_rules, register, registry, resolve_project
from stet.errors import Refused
from stet.formats import for_file
from stet.formats.tex.scan import literal, pieces, read, scan_marks, source_span, survey, whole_parts, whole_words
from stet.marks import resolve, splice
from stet.passages import find
from stet.shapes import Span

RULES = make_rules(
    [
        {"macro": "revised", "args": ["added"]},
        {"macro": "deleted", "args": ["removed"]},
        {"macro": "replaced", "args": ["added", "removed"]},
        {"macro": "todo", "args": ["note"]},
    ],
    for_file("main.tex"),
)


def texts(marks, source):
    return [(m.macro, m.text(source)) for m in marks]


def test_marks_are_found_with_nested_braces_and_escapes():
    src = r"a \revised{x \textbf{y} 50\% \{z\}} b \deleted{old}"
    assert texts(scan_marks(src, RULES), src) == [("revised", r"x \textbf{y} 50\% \{z\}"), ("deleted", "old")]


def test_comments_and_definitions_are_skipped():
    lines = [r"\newcommand{\revised}[1]{\textcolor{blue}{#1}}", r"\def\deleted#1{}", r"% \revised{no}"]
    src = "\n".join([*lines, r"keep \revised{yes} 5\% \revised{also} \\revised{not a call}"])
    assert texts(scan_marks(src, RULES), src) == [("revised", "yes"), ("revised", "also")]


@pytest.mark.parametrize(
    "unread",
    [
        r"\begin{verbatim} \revised{no} \end{verbatim}",
        "\\begin{lstlisting}[language=TeX]\n\\revised{no} % and so on\n\\end{lstlisting}",
        r"\verb|\revised{no}| \verb*+\revised{no}+ \lstinline[language=TeX]{\revised} \mintinline{tex}|\revised{no}|",
        r"\iffalse \ifx a b \revised{no} \fi a \iff b \revised{no} \fi",
        r"\iffalse \ifstrict a \else b \fi \ifnumbered c \fi \ifdefault d \fi \revised{no} \fi",
        r"\iffalse \verb|}| \revised{no} \fi",
        r"\iffalse \revised{no} \else",
        "a line break \\\\% \\revised{no}\n",
        r"\NewDocumentCommand{\revised}{O{blue} m}{\textcolor{#1}{#2}}",
        r"\newrobustcmd*{\revised}[1]{\textcolor{blue}{#1}} \gdef\revised#1{#1} \newcommandx\revised[1]{#1}",
    ],
)
def test_what_tex_does_not_typeset_holds_no_marks(unread):
    src = unread + r" \revised{yes}"
    assert texts(scan_marks(src, RULES), src) == [("revised", "yes")]


def test_a_comment_may_stand_between_two_arguments():
    src = "\\replaced{new}% the shorter one\n  {old}"
    (mark,) = scan_marks(src, RULES)
    assert (mark.text(src, "added"), mark.text(src, "removed")) == ("new", "old")


def test_longer_macro_names_and_missing_arguments_do_not_match():
    assert scan_marks(r"\revisedtext{a} \revised and \replaced{only one}", RULES) == []


def test_two_argument_rule_and_optional_argument():
    src = r"\replaced[later]{new words}{old words} \todo{check}"
    first, second = scan_marks(src, RULES)
    assert (first.role, second.role) == ("mixed", "note")
    assert (first.text(src, "added"), first.text(src, "removed")) == ("new words", "old words")
    assert resolve(src, [first, second], "added") == "new words"
    assert splice(src, [first], "removed") == r"old words \todo{check}"


def test_lines_cover_a_multi_line_mark():
    (mark,) = scan_marks("one\n\\revised{two\nthree}\nfour", RULES)
    assert (mark.line, mark.end_line) == (2, 3)


def test_bad_rules_and_engines_are_rejected(tmp_path):
    with pytest.raises(Refused, match="unknown role"):
        make_rules([{"macro": "x", "args": ["blue"]}], for_file("main.tex"))
    with pytest.raises(Refused, match="unknown engine"):
        engine_of(for_file("main.tex"), "tex")
    (tmp_path / "main.doc").touch()
    with pytest.raises(Refused, match="cannot read 'main.doc'"):
        create_project(str(tmp_path), "main.doc", "", "", [])


def test_project_files_follow_inputs(paper, thesis):
    assert list(read(paper)) == ["main.tex", "sections/method.tex"]
    assert list(read(thesis)) == ["main.tex", "chapters/one.tex", "chapters/two.tex"]
    edit(thesis, "\\input{./chapters/two}", "\\input ./chapters/two")
    assert "chapters/two.tex" in read(thesis)
    _, marks = scan_project(paper)
    assert [m.key for m in marks][:2] == ["main.tex:12:0", "main.tex:16:1"]
    assert sum(m.file == "sections/method.tex" for m in marks) == 3


def test_project_file_round_trip_and_registry(thesis):
    loaded = load_project(thesis.dir)
    assert (loaded.source, loaded.engine, loaded.title) == (thesis.source, "xelatex", "thesis")
    assert [(r.macro, r.args) for r in loaded.rules] == [(r.macro, r.args) for r in thesis.rules]
    assert register(thesis) == "thesis-src" and registry() == {"thesis-src": str(thesis.dir)}
    assert resolve_project("thesis-src").dir == resolve_project(str(thesis.dir)).dir == thesis.dir
    with pytest.raises(Refused, match="no review project"):
        resolve_project("nothing")


def test_each_document_has_one_project_and_a_name_of_its_own(tmp_path):
    slugs = []
    for folder in ("a/paper", "b/paper", "c/paper"):
        source = tmp_path / folder
        source.mkdir(parents=True)
        (source / "main.tex").write_text("text", encoding="utf-8")
        slugs.append(create_project(str(source), "main.tex", "T", "", []))
    assert slugs == ["paper", "paper-2", "paper-3"]
    assert resolve_project("paper-2").source == (tmp_path / "b/paper").resolve()
    file = tmp_path / "a/paper/.review/project.toml"
    before = file.read_text(encoding="utf-8")
    with pytest.raises(Refused, match="already holds a review project"):
        create_project(str(tmp_path / "a/paper"), "main.tex", "Another", "", [])
    assert file.read_text(encoding="utf-8") == before


def test_a_quote_is_the_occurrence_nearest_to_where_it_was():
    text = "same words\n\n\n\nsame\nwords\n\n\n\n\n\nsame\n\nwords\nsame words"
    row: Span = {"issue": 1, "file": "main.tex", "macro": None, "text": "same words"}
    starts = [find(text, {**row, "line": line}, None)[1][0] for line in (1, 4, 11, 40)]
    last = text.rindex("same words")
    assert starts == [0, text.index("same\nwords"), last, last]  # a blank line parts two paragraphs
    assert find(text, {**row, "text": "other words"}, None)[0].get("gone")


def test_a_long_quote_whose_end_was_changed_is_found_missing_at_once():
    words = " ".join(f"word{i}" for i in range(400))
    row: Span = {"issue": 1, "file": "main.tex", "macro": None, "text": f"{words} then"}
    began = time.monotonic()
    assert find(f"{words} now", row, None)[0].get("gone")
    assert time.monotonic() - began < 2


@pytest.mark.parametrize(
    "src",
    [
        r"\let\ifdraft\iffalse \ifdraft a \fi \revised{yes}",
        r"\let\draft=\iffalse \revised{yes} \draft a \fi",
        r"\newcommand{\hide}{\iffalse} \revised{yes} \hide a \fi",
        r"\iffalse \ifblank{a}{b}{c} \ifdefempty\x{a}{b} \ifnumequal{1}{2}{a}{b} \fi \revised{yes}",
        "\\iffalse a % \\ifx\n \\{ \\fi \\revised{yes}",
        r"\iffalse that never ends \revised{yes}",
        r"\newcommand{\code}{\lstinline[language=C]} \revised{yes}",
    ],
)
def test_a_mark_after_what_only_looks_unread_is_read(src):
    assert texts(scan_marks(src, RULES), src) == [("revised", "yes")]


def test_blocks_that_never_end_are_read_in_time():
    src = r"\iffalse \ifx " * 4000 + r"\revised{yes}"
    began = time.monotonic()
    assert len(scan_marks(src, RULES)) == 1
    assert time.monotonic() - began < 1


def test_survey_lists_markup_macros_with_use_counts(paper):
    found = {m["macro"]: m["uses"] for m in survey(paper)["candidate_macros"]}
    assert found == {"deleted": 2, "revised": 4, "accepted": 1}


def test_the_markup_suggested_to_an_author_is_markup_that_stet_reads(paper):
    suggested = survey(paper)["suggested"]
    rules = make_rules(suggested["rules"], for_file("main.tex"))
    marks = scan_marks(r"A \deleted{old}\revised{new} word", rules)
    assert [mark.role for mark in marks] == ["removed", "added"]
    (paper.source / "main.tex").write_text(suggested["preamble"], encoding="utf-8")
    assert {macro["macro"] for macro in survey(paper)["candidate_macros"]} == {"deleted", "revised"}


def test_survey_knows_the_other_ways_to_define_a_macro(paper):
    root = paper.source / "main.tex"
    root.write_text(
        r"""\NewDocumentCommand{\new}{O{blue} m}{\textcolor{#1}{#2}} \def\old#1{\sout{#1}}
\providecommand{\swap}[2]{\textcolor{red}{#1#2}} \renewrobustcmd\say[1]{\todo{#1}}
\new{a} \old{b} \swap{c}{d}""",
        encoding="utf-8",
    )
    found = {macro["macro"]: (macro["args"], macro["uses"]) for macro in survey(paper)["candidate_macros"]}
    assert found == {"new": (2, 1), "old": (1, 1), "swap": (2, 1), "say": (1, 0)}


def found(text: str, line: int, printed: str) -> str:
    span = source_span(text, line, printed)
    return text[slice(*span[0])] if span else ""


def test_printed_text_is_found_in_the_source():
    text = (
        "Before it.\n\nThe multi-hop archive \\cite{key} reaches $x = y$ at a \\revised{fraction of the cost} in"
        " every\nsetting we tried. After it.\n\nThe next paragraph.\n第一章的主要结论\n是这样得到的。\n"
    )
    assert found(text, 3, "The multi-hop ar- chive [3] reaches x = y at") == (
        "The multi-hop archive \\cite{key} reaches $x = y$ at"
    )
    assert found(text, 3, "tion of the cost in every set") == "\\revised{fraction of the cost} in every\nsetting"
    assert found(text, 3, "setting we tried. After it. The next") == "setting we tried. After it.\n\nThe next"
    assert found(text, 8, "主要结论 是这样得到") == "主要结论\n是这样得到"
    assert source_span(text, 3, "words that stand nowhere") is source_span("", 0, "anything") is None
    assert source_span(text, 3, "") is None


def test_words_that_stand_more_than_once_are_taken_beside_the_line():
    text = (
        "Results\n" + "A line in between that says nothing.\n" * 8 + "Results\n" + "One more line.\n" * 5 + "Results\n"
    )
    span = source_span(text, 10, "Results")
    assert span and span[0][0] == text.index("Results", 10)


def test_a_boxed_span_ends_at_whole_groups_unless_they_reach_far():
    long = "Some words \\revised{and a change that goes on and on, far beyond the line that was boxed} end."
    assert found(long, 1, "Some words and a change that") == "Some words \\revised{and a change that"
    math = "The value $\\alpha + beta$ is given in \\Secref{sec:one} and used later."
    assert found(math, 1, "beta is given in Sec") == "$\\alpha + beta$ is given in \\Secref{sec:one}"


def parts(text):
    return [text[start:end] for start, end in pieces(text, 0, len(text), whole_parts(text, literal(text)))]


def test_a_span_is_probed_piece_by_piece():
    assert parts("Some words \\revised{and a change that") == ["Some words", "and a change that"]
    assert parts("the end} of it.\n\n  Next, 50\\% \\& more. % a note\n") == [
        "the end",
        "of it.",
        "Next, 50\\% \\& more.",
    ]
    listed = (
        "\\section{Aims}\\label{s:a}\n\\begin{itemize}\n \\item One \\textbf{thing}.\n \\item[b] Two.\n\\end{itemize}"
    )
    assert parts(listed) == ["Aims", "One \\textbf{thing}.", "Two."]
    table = """\\begin{tabular}{@{}l p{3cm}@{}}
      \\toprule Case & What \\\\[2pt] \\midrule
      \\multicolumn{2}{c}{both of them} \\\\ \\cmidrule(lr){1-2}
      $a & b$ & 42\\% \\\\ \\bottomrule
    \\end{tabular}"""
    assert parts(table)[:3] == ["Case", "What", "both of them"] and parts(table)[-1] == "42\\%"
    assert parts("\\centering\\vspace{2pt}\\label{x}") == []


@pytest.mark.parametrize(
    ("text", "are"),
    [
        ("See \\url{http://a.org/?x=1&y=%20} for it.", ["See \\url{http://a.org/?x=1&y=%20} for it."]),
        ("Run \\verb|make && {| to build.", ["Run \\verb|make && {| to build."]),
        ("So\n\\begin{align}\n a &= b \\\\\n c &= d\n\\end{align}\nholds.",) * 2,
        ("\\resizebox{\\textwidth}{!}{%\n\\begin{tabular}{l}One\\\\ \\Xhline{2pt} Two\\end{tabular}}", ["One", "Two"]),
        ("\\textcolor{red}{First.\n\nSecond.}", ["First.", "Second."]),
        ("\\begin{tabular*}{\\textwidth}{@{\\extracolsep{\\fill}}lc} One & Two \\end{tabular*}", ["One", "Two"]),
        ("\\item<1-> First point", ["First point"]),
        ("The end.\n\n\\bibliographystyle{plain}\n\\bibliography{refs}", ["The end.", "\\bibliography{refs}"]),
        ("\\textcolor{red}%\n{Some words}", ["\\textcolor{red}%\n{Some words}"]),
        (
            "\\title{On Graphs}\n\\markboth{A journal}%\n{Someone \\textit{et al.}}\n\\maketitle",
            ["On Graphs", "Someone \\textit{et al.}"],
        ),
    ],
)
def test_no_probe_stands_where_tex_cannot_take_it(text, are):
    assert parts(text) == (are if isinstance(are, list) else [are])


def test_a_quote_that_ends_between_the_arguments_of_a_command_is_not_cut_there():
    text = "\\textcolor{red}%\n{Some words} and more"
    whole = whole_parts(text, literal(text))
    for quote in ("\\textcolor{red}", "\\textcolor{red}%"):
        assert [text[a:b] for a, b in pieces(text, 0, len(quote), whole)] == ["\\textcolor{red}%\n{Some words}"]
    start = text.index("{Some")
    assert [text[a:b] for a, b in pieces(text, start, len(text), whole)] == ["Some words", "and more"]


def test_words_that_stand_twice_beside_the_line_are_not_guessed():
    text = "We train the model. Then the model is tested on the dataset.\n\nIn the end the model wins.\n"
    assert source_span(text, 1, "the model") is None
    assert source_span(text, 3, "the model") is not None


def test_a_folder_without_the_document_is_not_an_empty_document(tmp_path):
    with pytest.raises(Refused, match="not found under"):
        tools.survey_document(str(tmp_path))


def test_a_mark_rule_with_one_role_as_a_text_is_explained(tmp_path):
    with pytest.raises(Refused, match="args is a list"):
        make_rules([{"macro": "x", "args": "added"}], for_file("main.tex"))


def test_the_title_of_a_box_has_whole_words():
    quote = "marks land at different places. \\deleted{The old claim}"
    assert whole_words("arks land at different places. The old cla", quote) == "land at different places. The old"
    assert whole_words("ocal sear", "the local search") == "the local search"
