"""Command line: `serve` runs the service; every agent tool is also a command, for use without MCP."""

from __future__ import annotations

import argparse
import inspect
import io
import json
import sys
import typing
from types import FunctionType

from . import config
from .config import DEFAULT_HOST, DEFAULT_PORT
from .errors import Refused
from .tools import TOOLS


def _add_tool(commands: argparse._SubParsersAction, tool: FunctionType) -> None:
    """A command for one tool: required parameters by position, the others as options; lists are given as JSON."""
    help_text = (inspect.getdoc(tool) or "").split(". ")[0]
    parser = commands.add_parser(tool.__name__.replace("_", "-"), help=help_text)
    hints = typing.get_type_hints(tool)
    for name, param in inspect.signature(tool).parameters.items():
        kind = hints[name] if hints[name] in (str, int) else json.loads
        if param.default is inspect.Parameter.empty:
            parser.add_argument(name, type=kind)
        else:
            parser.add_argument(f"--{name.replace('_', '-')}", dest=name, type=kind, default=param.default)
    parser.set_defaults(tool=tool)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # on Windows a pipe would get the encoding of the system's language
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="stet", description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    serve_args = commands.add_parser("serve", help="run the page and the MCP service")
    serve_args.add_argument("--host", default=DEFAULT_HOST, help="address to listen on; 0.0.0.0 inside a container")
    serve_args.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve_args.add_argument("--open", action="store_true", help="open the page in the browser")
    commands.add_parser("register", help="add an existing project directory to the service").add_argument("project_dir")
    trust_help = "let the build of a document run the document's own latexmkrc"
    commands.add_parser("trust", help=trust_help).add_argument("project")
    for tool in TOOLS:
        _add_tool(commands, tool)
    args = vars(parser.parse_args(argv))
    cmd, tool = args.pop("cmd"), args.pop("tool", None)
    try:
        if cmd == "serve":
            from .server import serve  # the MCP stack is only needed here

            serve(args["host"], args["port"], args["open"])
            return 0
        if cmd == "trust":
            config.trust(config.resolve_project(args["project"]))
            return 0
        out = tool(**args) if tool else {"project": config.register(config.load_project(args["project_dir"]))}
    except Refused as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
