"""One local process: the review page over HTTP and the agent's tools over MCP."""

from __future__ import annotations

import contextlib
import functools
import json
import logging
import mimetypes
import os
import re
import socket
import sys
import threading
import webbrowser
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import FrameType, FunctionType
from typing import Any

import anyio
import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import ClientDisconnect, Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import build as builder
from . import config, handover, locales, pdf, service, store
from . import log as service_log
from .config import DEFAULT_HOST, DEFAULT_PORT, resolve_project
from .errors import BuildError, NoProject, Refused
from .shapes import DrawnBox, Overview
from .tools import TOOLS
from .util import stop_tools

INSTRUCTIONS = """Review of LaTeX documents between their author and you. Each change or comment is an issue: a thread
of replies, which the author reads and answers in the page, not in this chat. Their answer carries a verdict that says
what to do next.
A round: `inbox`, edit the document's own .tex files, `build`, settle what it reports, then `reply` to every issue you
handled. A reply describes an edit already made; to propose one and let the author decide, reply with `ask`.
Then wait for more: run `curl -s --retry 99999 --retry-delay 2 --retry-all-errors {address}p/<project>/wait` as a
background command that wakes you when it ends, and end your turn. What it prints says what to do. Skip this if no
command can wake you.
Mark every edit of the text with the macros of the mark rules, or the author cannot see it: old words in the `removed`
one, new words in the `added` one. Mark the smallest difference: words that stay the same stand outside the macros, so
one changed word marks one word, never its sentence.
To take on a document: `survey_document`, look at how the author marks changes, agree the mark rules with the author,
`init_project`, `build`, then `open_issue` for the marks it lists as unassigned, one issue per change, and `build`
again. If the document has no such macros, propose the ones that `survey_document` suggests before your first edit;
leave edits unmarked only if the author wants that. Then give the author the page address: {address}p/<project>/
Write titles, replies and options in the language that the results name as `write_in`: the author chose it in the page.
Words you propose for the document stay in the document's language."""
WAITED = {  # what an agent that waited is told
    "due": "The author has replied in {project}. Call `inbox` once, handle all it lists, then wait again.\n",
    "replaced": "A newer command waits for {project} in place of this one. If you did not start it, another session "
    "works on the document: leave it alone and do not wait again.\n",
}
STATUS = {NoProject: 404, BuildError: 422}  # of an answer that refuses; any other refusal is a 400
FAULT = "Something went wrong inside Stet; its log says what."
PDF_HASH = re.compile(r"[0-9a-f]{40}")
log = logging.getLogger(__name__)


def for_agent(tool: FunctionType) -> Callable[..., Any]:
    """The tool with its refusals worded for the agent; what a fault says stays in the log."""

    @functools.wraps(tool)
    def run(*args: Any, **kwargs: Any) -> Any:
        try:
            return tool(*args, **kwargs)
        except Refused as exc:
            log.info("%s refused: %s", tool.__name__, type(exc).__name__)
            raise ToolError(str(exc)) from exc
        except Exception as exc:
            log.exception("%s failed", tool.__name__)
            raise ToolError(FAULT) from exc

    return run


mcp = MCPServer("stet", instructions=INSTRUCTIONS, log_level=None)  # log.py sets up the log
for _tool in TOOLS:
    mcp.tool()(for_agent(_tool))
PAGES = Path(__file__).parent / "web" / "dist"  # built from frontend/
NO_PAGES = "The pages are not built yet. In the folder frontend/ of Stet run: npm ci && npm run build\n"
FOR_EVER = {"Cache-Control": "max-age=31536000, immutable"}
MEDIA_TYPES = mimetypes.MimeTypes()  # those of Python: on Windows a program can have changed the system's
RENDERS = anyio.CapacityLimiter(3)  # sharper pages rendered at the same time


async def meet_agent(ctx: Any, call_next: Callable[[Any], Awaitable[Any]]) -> Any:
    """Note that an agent called, and name the pages in its instructions by the address it called."""
    config.saw_agent(store.now())
    result = await call_next(ctx)
    if isinstance(result, dict) and "instructions" in result:
        result["instructions"] = result["instructions"].replace("{address}", str(ctx.request.base_url))
    return result


mcp.middleware.append(meet_agent)


async def arguments(request: Request) -> dict[str, Any]:
    """The query of a request that reads, the body of one that changes something."""
    if request.method != "POST":
        return dict(request.query_params)
    try:
        args = json.loads(await request.body() or b"{}")
    except (ValueError, RecursionError) as exc:
        raise Refused("the body does not hold JSON") from exc
    if not isinstance(args, dict):
        raise Refused("the body must be a JSON object")
    return args


def number(args: dict[str, Any], name: str, default: int | None = None) -> int:
    value = args.get(name, default)
    if isinstance(value, str) and re.fullmatch(r"\d{1,9}", value):
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool):
        raise Refused(f"{name} must be a whole number")
    return value


def text(args: dict[str, Any], name: str) -> str:
    value = args.get(name, "")
    if not isinstance(value, str):
        raise Refused(f"{name} must be a text")
    return value


def flag(args: dict[str, Any], name: str) -> bool:
    value = args.get(name)
    if not isinstance(value, bool):
        raise Refused(f"{name} must be true or false")
    return value


def box(args: dict[str, Any]) -> DrawnBox:
    """A box on a page, in fractions of the page from its top left."""
    x, y, w, h = (_fraction(args, name) for name in ("x", "y", "w", "h"))
    if not w or not h:
        raise Refused("the box is empty")
    return {"page": number(args, "page"), "x": x, "y": y, "w": w, "h": h}


def pdf_hash(args: dict[str, Any]) -> str:
    """The PDF whose pages the page shows, or "" if it does not say."""
    value = text(args, "pdf")
    if value and not PDF_HASH.fullmatch(value):
        raise Refused("pdf must be the hash of a PDF")
    return value


def _fraction(args: dict[str, Any], name: str) -> float:
    value = args.get(name)
    if not isinstance(value, int | float) or isinstance(value, bool) or not 0 <= value <= 1:
        raise Refused(f"{name} must be a number from 0 to 1")
    return float(value)


def route(path: str, method: str = "GET"):
    """Serve a blocking function as JSON: it gets the project named in the path (if any) and the arguments."""

    def register(fn):
        async def handler(request: Request) -> Response:
            project = resolve_project(request.path_params["slug"]) if "slug" in request.path_params else None
            args = await arguments(request)
            return JSONResponse(await anyio.to_thread.run_sync(functools.partial(fn, project, args)))

        mcp.custom_route(path, methods=[method])(handler)
        return fn

    return register


def shell() -> Response:
    """The document both pages share; its script draws the one that the address names."""
    path = PAGES / "index.html"
    if not path.is_file():
        return Response(NO_PAGES, status_code=503, media_type="text/plain")
    return Response(path.read_text(encoding="utf-8"), media_type="text/html", headers={"Cache-Control": "no-store"})


def built_file(folder: str, name: str, headers: dict[str, str]) -> Response:
    path = PAGES / folder / name
    if not path.is_file():
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(path, headers=headers, media_type=MEDIA_TYPES.guess_type(name)[0])


@mcp.custom_route("/assets/{name}", methods=["GET"])
async def asset(request: Request) -> Response:
    return built_file("assets", request.path_params["name"], FOR_EVER)  # the name changes with the content


@mcp.custom_route("/app/{name}", methods=["GET"])
async def app_file(request: Request) -> Response:
    """The icons and the manifest, by which a browser installs the pages as an app."""
    return built_file("app", request.path_params["name"], {"Cache-Control": "no-cache"})


@mcp.custom_route("/strings.js", methods=["GET"])
async def strings(request: Request) -> Response:
    lang = locales.of_page(request.headers.get("accept-language", ""))
    names = {code: messages["language.name"] for code, messages in locales.MESSAGES.items()}
    parts = {"LANG": lang, "LANGUAGES": names, "STRINGS": locales.MESSAGES[lang]}
    text = "".join(f"const {name} = {json.dumps(value, ensure_ascii=False)};\n" for name, value in parts.items())
    return Response(text, media_type="text/javascript", headers={"Cache-Control": "no-store"})


@mcp.custom_route("/", methods=["GET"])
async def home(request: Request) -> Response:
    return shell()


@mcp.custom_route("/p/{slug}", methods=["GET"])
async def page_redirect(request: Request) -> Response:
    return RedirectResponse(f"/p/{request.path_params['slug']}/")


@mcp.custom_route("/p/{slug}/", methods=["GET"])
async def page(request: Request) -> Response:
    return shell()


@mcp.custom_route("/p/{slug}/pages/{name}", methods=["GET"])
async def page_image(request: Request) -> Response:
    """One page of the PDF named by its hash in `v`, or of the one shown now; in a sharper resolution if `dpi` asks
    for one, rendered when it is first asked for."""
    name, dpi = request.path_params["name"], request.query_params.get("dpi")
    project = resolve_project(request.path_params["slug"])
    data = builder.read_data(project)
    sha = request.query_params.get("v") or (data["pdf_sha"] if data else "")
    path = pdf.rendered(project, sha) / name if PDF_HASH.fullmatch(sha) else None
    if not (data and path and re.fullmatch(r"p-\d+\.png", name) and path.is_file()):
        return JSONResponse({"error": "not found"}, status_code=404)
    if dpi is not None:
        choices = pdf.sharper(data)
        if dpi not in map(str, choices):
            raise Refused(f"dpi must be one of {choices}")
        path = await anyio.to_thread.run_sync(pdf.sharper_page, path, int(dpi), limiter=RENDERS)
    return FileResponse(path, media_type="image/png", headers=FOR_EVER)


@mcp.custom_route("/p/{slug}/wait", methods=["GET"])
async def wait(request: Request) -> Response:
    """Answered once the agent has something to do. A 503 makes curl ask again."""
    slug = request.path_params["slug"]
    outcome = await handover.agents.wait(resolve_project(slug), request.is_disconnected)
    if outcome not in WAITED:
        return Response(status_code=503)
    return Response(WAITED[outcome].format(project=slug), media_type="text/plain")


def overview() -> Overview:
    """What the home page shows: the documents, when an agent last called, and the folder documents must be under
    (empty if any will do)."""
    return {
        "documents": service.documents(covers=True),
        "agent_seen": config.agent_seen(),
        "root": os.environ.get("STET_DOCS", ""),
    }


route("/api/home")(lambda project, args: overview())
route("/api/language", "POST")(lambda project, args: {"language": locales.choose(text(args, "language"))})
route("/p/{slug}/view")(lambda project, args: service.view(project))
route("/p/{slug}/meta")(lambda project, args: {**service.meta(project), "handover": handover.state(project)})
route("/p/{slug}/diff")(
    lambda project, args: {
        "diff": service.diff_versions(
            project, number(args, "a"), number(args, "b"), text(args, "file"), number(args, "issue", 0)
        )
    }
)
route("/p/{slug}/build", "POST")(lambda project, args: service.build(project))
route("/p/{slug}/post", "POST")(
    lambda project, args: service.post(
        project,
        number(args, "n"),
        "user",
        text(args, "text"),
        args.get("decision"),
        pick=text(args, "pick"),
        seen=(number(args, "version"), text(args, "rev")) if "version" in args else None,
    )
)
route("/p/{slug}/draft", "POST")(
    lambda project, args: store.save_draft(project, number(args, "n"), text(args, "text")) or {"saved": True}
)
route("/p/{slug}/note", "POST")(lambda project, args: {"n": service.note(project, box(args), pdf_hash(args))})
route("/p/{slug}/retract", "POST")(lambda project, args: service.retract(project, number(args, "n")) or {"ok": True})
route("/p/{slug}/withdraw", "POST")(lambda project, args: service.withdraw(project, number(args, "n")) or {"ok": True})


route("/p/{slug}/live", "POST")(
    lambda project, args: handover.go_live(project, flag(args, "on")) or handover.state(project)
)
route("/p/{slug}/handover", "POST")(lambda project, args: handover.send(project) or handover.state(project))


# The service answers only requests addressed to this machine, whatever address the process listens on: in a
# container it listens on every interface and is reached through a port published on the host's loopback. A web site
# open in the author's browser can neither write here (its origin is refused) nor read under a name of its own that
# it points at this machine (that host is refused). Pages of other local ports are trusted, as local programs are.
LOCAL_ONLY = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"],
)


# No other page may show one of the service in a frame, where a click could be led astray, or load its images.
KEPT_TO_ITSELF = [
    (b"content-security-policy", b"frame-ancestors 'none'"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"x-content-type-options", b"nosniff"),
]


class LocalOnly:
    """Put the check of the MCP endpoint in front of every address of the service, and KEPT_TO_ITSELF on its answers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app, self.security = app, TransportSecurityMiddleware(LOCAL_ONLY)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def guarded(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", ()), *KEPT_TO_ITSELF]
            await send(message)

        refusal = await self.security.validate_request(Request(scope)) if scope["type"] == "http" else None
        await (refusal or self.app)(scope, receive, guarded)


class Answers:
    """Turn what an operation raises into an answer: a refusal says why, a fault only that there was one."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        begun = False

        async def watched(message: Message) -> None:
            nonlocal begun
            begun = True
            await send(message)

        asked = f"{scope.get('method', scope['type'])} {scope.get('path', '')}"
        try:
            return await self.app(scope, receive, watched)
        except ClientDisconnect:
            return
        except Refused as exc:
            answer = JSONResponse({"error": str(exc)}, status_code=STATUS.get(type(exc), 400))
            log.info("%s refused: %s", asked, type(exc).__name__)
        except Exception:
            if scope["type"] != "http" or begun:
                raise
            answer = JSONResponse({"error": FAULT}, status_code=500)
            log.exception("%s failed", asked)
        await answer(scope, receive, send)


def app() -> Starlette:
    """The page and the MCP endpoint. Without sessions a connected agent keeps working when the service restarts."""
    app = mcp.streamable_http_app(stateless_http=True, transport_security=LOCAL_ONLY)
    app.add_middleware(Answers)
    app.add_middleware(LocalOnly)
    return app


class Service(uvicorn.Server):
    """The server ends once every request is answered, so neither a build nor an agent that waits must keep it."""

    shows = ""  # a page to open in the browser once the server listens

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if self.started and self.shows:
            threading.Thread(target=webbrowser.open, args=(self.shows,), daemon=True).start()

    def handle_exit(self, sig: int, frame: FrameType | None) -> None:
        stop_tools()
        super().handle_exit(sig, frame)


def answers(port: int) -> bool:
    """Whether a service listens on this port already."""
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, browse: bool = False) -> None:
    """Run the service until it is stopped. `browse`: open its page, also that of one that runs already."""
    page = f"http://127.0.0.1:{port}/"
    if browse and answers(port):
        webbrowser.open(page)
        return
    print(f"Stet: listening on {host}:{port}; page at {page}  MCP at /mcp", flush=True)
    service_log.start()
    service = Service(uvicorn.Config(app(), host=host, port=port, log_config=None))
    service.shows = page if browse else ""
    with contextlib.suppress(KeyboardInterrupt):
        service.run()
    if not service.started:
        sys.exit(1)
