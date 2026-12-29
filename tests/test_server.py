# ABOUTME: Tests for the development server core helpers.
# Covers the rebuild dispatcher, change classification, config plumbing, and the
# Starlette and uvicorn server (HTTP and reload WebSocket on one port).

from __future__ import annotations

import contextlib
import json
import logging
import re
import shutil
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from starlette.routing import Mount, WebSocketRoute
from watchdog.events import (
    DirDeletedEvent,
    DirModifiedEvent,
    DirMovedEvent,
    FileClosedEvent,
    FileClosedNoWriteEvent,
    FileModifiedEvent,
    FileMovedEvent,
    FileOpenedEvent,
)
from watchdog.observers.api import BaseObserver
from websockets.exceptions import ConnectionClosed

from bartleby.cli import main
from bartleby.config import load_config
from bartleby.plugins import PluginError
from bartleby.server import (
    RELOAD_WS_PATH,
    WATCHED_PATHS,
    DevServer,
    ServeBindError,
    _ProjectChangeHandler,
    _ReloadChannel,
    _ReloadInjectingFiles,
    build_app,
    classify_change,
    inject_reload_snippet,
    is_watched,
    reload_snippet,
)
from tests.config_helpers import replace_top_level_keys
from tests.server_helpers import start_running_server, stop_running_server

if TYPE_CHECKING:
    from collections.abc import Callable

    from watchdog.events import FileSystemEvent, FileSystemEventHandler
    from watchdog.observers.api import ObservedWatch

    from bartleby.build import BuildResult, PageError


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Copy the fixture site into a temp dir so server tests can run builds."""
    destination = tmp_path / "project"
    shutil.copytree(Path(__file__).parent / "fixtures" / "site", destination)
    return destination


def test_classify_change_content() -> None:
    """Changes under ``content/`` classify as ``content``."""
    assert classify_change("content/blog/posts/a.md") == "content"


def test_classify_change_config() -> None:
    """A change to ``bartleby.yml`` classifies as ``config``."""
    assert classify_change("bartleby.yml") == "config"


def test_classify_change_template() -> None:
    """Changes under ``templates/`` or ``overrides/`` classify as ``template``."""
    assert classify_change("templates/blog/post.html") == "template"
    assert classify_change("overrides/base.html") == "template"


def test_classify_change_unknown() -> None:
    """Unrecognised paths classify as ``other``."""
    assert classify_change("random/file.txt") == "other"


def test_content_change_runs_a_full_rebuild(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every watched kind of change, content included, runs the full build."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    builds: list[str] = []
    monkeypatch.setattr(server, "build_once", lambda: builds.append("build"))
    for rel_path in ("content/blog/posts/first-post.md", "templates/base.html", "bartleby.yml"):
        server.handle_change(rel_path)
    assert builds == ["build", "build", "build"]


def test_devserver_initial_build(project: Path) -> None:
    """Constructing a DevServer triggers an initial build of the site."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.build_once()
    assert (project / "site" / "index.html").exists()


def test_devserver_rebuilds_on_change(project: Path) -> None:
    """``handle_change`` re-runs the build and updates the rendered HTML."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.build_once()
    index = project / "content" / "index.md"
    index.write_text("---\ntitle: Home\n---\n\nUpdated body marker.\n", encoding="utf-8")
    server.handle_change("content/index.md")
    rendered = (project / "site" / "index.html").read_text()
    assert "Updated body marker." in rendered


def test_devserver_includes_drafts(project: Path) -> None:
    """The dev server build pipeline always includes draft pages."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.build_once()
    assert (project / "site" / "blog" / "posts" / "draft-post" / "index.html").exists()


# --- Step 10: live reload watcher, last-good-build, hook reload --------------


def test_all_spec_watched_paths_trigger_rebuild() -> None:
    """A change under every watched path that no config key moves is recognised as watched.

    These are ``content/``, ``templates/``, ``overrides/``, ``static/``, ``hooks/``,
    ``data/``, ``shortcodes/``, ``partials/``, and ``bartleby.yml``. The authors file, the
    theme's directories, and the site's icon packs come from config.
    """
    samples = [
        "content/index.md",
        "templates/blog/post.html",
        "overrides/base.html",
        "static/css/custom.css",
        "hooks/marker.py",
        "data/menu.yml",
        "shortcodes/note.html",
        "partials/footer.html",
        "bartleby.yml",
    ]
    for rel_path in samples:
        assert is_watched(rel_path), rel_path
    # Every documented root is reflected in the exported watch list.
    assert len(WATCHED_PATHS) == 9


def test_unwatched_path_does_not_trigger_rebuild() -> None:
    """A path outside the watched roots is not watched."""
    assert is_watched("site/index.html") is False
    assert is_watched("README.md") is False


def test_dispatch_change_fires_rebuild_only_for_watched_paths(project: Path) -> None:
    """``dispatch_change`` invokes the rebuild callback only on watched paths."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    fired: list[str] = []
    server.dispatch_change("content/index.md", rebuild=lambda: fired.append("rebuilt"))
    server.dispatch_change("site/index.html", rebuild=lambda: fired.append("rebuilt"))
    assert fired == ["rebuilt"]


def test_rebuild_reregisters_hooks(project: Path) -> None:
    """Editing a hook file takes effect on the next rebuild without a restart."""
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    hook = hooks_dir / "marker.py"
    hook.write_text(
        "def on_post_page(html, **_):\n    return html + '<!--MARK-ONE-->'\n",
        encoding="utf-8",
    )
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    errors = server.rebuild()
    assert errors == []
    rendered = (project / "site" / "index.html").read_text()
    assert "<!--MARK-ONE-->" in rendered

    # Edit the hook; the next rebuild must re-register the changed handler.
    hook.write_text(
        "def on_post_page(html, **_):\n    return html + '<!--MARK-TWO-->'\n",
        encoding="utf-8",
    )
    server.rebuild()
    rendered = (project / "site" / "index.html").read_text()
    assert "<!--MARK-TWO-->" in rendered
    assert "<!--MARK-ONE-->" not in rendered


def test_failed_rebuild_keeps_last_good_build(project: Path) -> None:
    """A failed rebuild leaves the previous good output reachable and returns errors."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    assert server.rebuild() == []
    good_html = (project / "site" / "index.html").read_text()

    # Introduce a page that fails metadata validation (unknown taxonomy term
    # type via a bad author reference), forcing the rebuild to raise.
    broken = project / "content" / "blog" / "posts" / "broken.md"
    broken.write_text(
        "---\ntitle: Broken\ndate: 2026-01-01\nauthors: [does-not-exist]\n---\n\nBody.\n",
        encoding="utf-8",
    )
    errors = server.rebuild()
    assert errors, "a failed rebuild must surface the collected errors"
    # The last good build is still served.
    assert (project / "site" / "index.html").read_text() == good_html


def test_nav_typo_reports_one_error_and_keeps_last_good_build(project: Path) -> None:
    """A rebuild after a ``nav`` typo returns the labeled error and leaves the output alone."""
    config_path = project / "bartleby.yml"
    server = DevServer(config_path, host="127.0.0.1", port=0)
    assert server.rebuild() == []
    good_html = (project / "site" / "index.html").read_text(encoding="utf-8")

    replace_top_level_keys(config_path, "nav:\n  - Home: indx.md\n")
    errors = server.rebuild()

    assert len(errors) == 1
    assert "nav: entry 'Home'" in errors[0].message
    assert "did you mean 'index.md'?" in errors[0].message
    assert (project / "site" / "index.html").read_text(encoding="utf-8") == good_html


@pytest.mark.parametrize("event_class", [FileOpenedEvent, FileClosedEvent, FileClosedNoWriteEvent])
def test_watcher_ignores_events_that_change_nothing(
    tmp_path: Path, event_class: type[FileSystemEvent]
) -> None:
    """Opening or closing a file is not a change.

    Regression guard: watchdog 6 on Linux reports opens and closes, and every
    rebuild reads every file, so forwarding them kept the server rebuilding
    (and every browser tab reloading) forever after the first edit.
    """
    changes: list[str] = []
    handler = _ProjectChangeHandler(tmp_path, changes.append)
    handler.dispatch(event_class(str(tmp_path / "content" / "index.md")))
    assert changes == []


def test_watcher_forwards_a_modified_file(tmp_path: Path) -> None:
    """A write is forwarded as a project-relative path."""
    changes: list[str] = []
    handler = _ProjectChangeHandler(tmp_path, changes.append)
    handler.dispatch(FileModifiedEvent(str(tmp_path / "content" / "index.md")))
    assert changes == ["content/index.md"]


def test_watcher_forwards_the_destination_of_a_move(tmp_path: Path) -> None:
    """Editors that save by renaming a temp file over the original report the original."""
    changes: list[str] = []
    handler = _ProjectChangeHandler(tmp_path, changes.append)
    handler.dispatch(
        FileMovedEvent(
            str(tmp_path / "content" / ".index.md.swp"), str(tmp_path / "content" / "index.md")
        )
    )
    assert "content/index.md" in changes


def test_reload_snippet_injected_only_in_serve_mode(project: Path) -> None:
    """The reload snippet is injected on serve but never in ``bartleby build`` output."""
    page = b"<html><head></head><body><p>Hi</p></body></html>"
    served = inject_reload_snippet(page)
    assert reload_snippet().encode() in served
    assert b"</body>" in served

    # A plain build must not contain the snippet anywhere in its output.
    from bartleby.build import build

    build(project / "bartleby.yml", include_drafts=True)
    rendered = (project / "site" / "index.html").read_text()
    assert RELOAD_WS_PATH not in rendered


def test_events_stream_emits_one_json_object_per_line(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--events`` emits one parseable JSON object per line for change + rebuild."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.rebuild_with_events("content/index.md")
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    events = [json.loads(line) for line in lines]
    assert events[0] == {"type": "change", "path": "content/index.md"}
    assert events[-1] == {"type": "rebuild", "status": "ok", "output_dir": "site/"}


def test_events_stream_emits_error_object_on_failed_rebuild(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failed rebuild emits an ``error`` event with the collected failures."""
    broken = project / "content" / "blog" / "posts" / "broken.md"
    broken.write_text(
        "---\ntitle: Broken\ndate: 2026-01-01\nauthors: [does-not-exist]\n---\n\nBody.\n",
        encoding="utf-8",
    )
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.rebuild_with_events("content/blog/posts/broken.md")
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    events = [json.loads(line) for line in lines]
    error_events = [event for event in events if event["type"] == "error"]
    assert error_events
    assert error_events[0]["errors"]


def test_events_stream_error_for_broken_config_has_one_relative_path_and_the_hint(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken ``bartleby.yml`` reports one relative path prefix and keeps the fix hint."""
    (project / "bartleby.yml").write_text("site: [unclosed\n", encoding="utf-8")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    server.rebuild_with_events("bartleby.yml")
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    error_events = [event for event in map(json.loads, lines) if event["type"] == "error"]
    assert error_events
    (line,) = error_events[0]["errors"]
    assert line.startswith("bartleby.yml: ")
    assert line.count("bartleby.yml") == 1
    assert str(project) not in line
    assert "(fix: " in line


def _fetch(port: int, path: str = "/") -> str:
    """GET ``path`` from the local server on ``port`` and return the decoded body."""
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as response:
        body = response.read()
    assert isinstance(body, bytes)
    return body.decode("utf-8")


def _fetch_or_none(port: int, path: str = "/") -> str | None:
    """GET ``path`` like :func:`_fetch`, but return ``None`` for a 404.

    A request that lands while a rebuild swaps the output directory in gets a 404 by
    decision, so a condition that waits for a rebuild polls through it with this.
    """
    try:
        return _fetch(port, path)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def _run_and_fetch_root(project: Path) -> str:
    """Start ``DevServer.run`` in a worker thread, fetch ``/``, then shut down.

    :param project: The project directory to serve.
    :returns: The decoded response body for a GET to ``/``.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        body = _fetch(port)
    finally:
        stop_running_server(server, worker)
    return body


def test_run_builds_and_serves_pages_over_http(project: Path) -> None:
    """``DevServer.run`` serves from ``site/`` when ``output_dir`` is unset (regression guard)."""
    body = _run_and_fetch_root(project)
    # The built index page was served, not a directory listing.
    assert "Welcome" in body
    # The build the server ran on startup wrote the output tree.
    assert (project / "site" / "index.html").exists()


def test_run_serves_configured_output_dir(project: Path) -> None:
    """With ``output_dir: public`` in bartleby.yml, ``run()`` serves from ``<project>/public/``."""
    config_path = project / "bartleby.yml"
    config_path.write_text(
        config_path.read_text(encoding="utf-8") + "\noutput_dir: public\n",
        encoding="utf-8",
    )
    body = _run_and_fetch_root(project)
    # The built index page was served from public/, not a 404 or a stale/missing site/.
    assert "Welcome" in body
    assert (project / "public" / "index.html").exists()
    assert not (project / "site").exists()


def test_maybe_recompile_theme_prints_hint_when_no_binary_cached(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """With no cached Tailwind binary, the server prints a hint instead of downloading."""
    import bartleby.theme_compile as theme_compile

    empty_cache = tmp_path / "empty-cache"
    empty_cache.mkdir()
    monkeypatch.setattr(theme_compile, "default_cache_dir", lambda: empty_cache)
    # Ensure no tailwindcss leaks in from PATH for a deterministic miss.
    monkeypatch.setattr("shutil.which", lambda _name: None)

    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    assert server.maybe_recompile_theme() == "hint"
    assert "bartleby theme compile" in capsys.readouterr().out


# --- Step 13: wire the watchdog observer into run() -------------------------


def test_run_rebuilds_on_watched_content_change(project: Path) -> None:
    """Editing a watched content file while ``run()`` is active rebuilds the site.

    The new content becomes visible over HTTP within a bounded wait, driven by
    a real watchdog observer rather than a direct call to a rebuild method.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        (project / "content" / "index.md").write_text(
            "---\ntitle: Home\n---\n\nWatcher rebuild marker.\n", encoding="utf-8"
        )
        assert _wait_for(lambda: "Watcher rebuild marker." in (_fetch_or_none(port) or "")), (
            "the content edit never rebuilt"
        )
    finally:
        stop_running_server(server, worker)


def test_run_ignores_changes_outside_watched_paths(project: Path) -> None:
    """A change to an unwatched path does not trigger a rebuild while ``run()`` is active.

    The watcher pipeline is instrumented by wrapping ``server.rebuild`` so the
    test observes the rebuild callback directly rather than sleeping blind
    against ambiguous HTTP content.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    calls: list[list[PageError]] = []
    original_rebuild = server.rebuild

    def counting_rebuild() -> list[PageError]:
        result = original_rebuild()
        calls.append(result)
        return result

    server.rebuild = counting_rebuild  # type: ignore[method-assign]

    worker, port = start_running_server(server)
    try:
        # A file inside the output dir, and a project-root README, are both
        # outside WATCHED_PATHS.
        (project / "site" / "index.html").write_text("tampered", encoding="utf-8")
        (project / "README.md").write_text("not watched\n", encoding="utf-8")
        time.sleep(1.0)
        assert calls == [], "an unwatched path change must not trigger a rebuild"

        # Prove the watcher pipeline is alive: a watched change still fires one.
        (project / "content" / "index.md").write_text(
            "---\ntitle: Home\n---\n\nWatched after all.\n", encoding="utf-8"
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not calls:
            time.sleep(0.05)
        assert calls, "the watcher pipeline appears dead"
    finally:
        stop_running_server(server, worker)


# --- Step 14: serve the reload snippet and the WebSocket channel -----------


def test_run_serves_html_with_reload_snippet(project: Path) -> None:
    """HTML served by ``run()`` carries the live-reload snippet (serve mode only)."""
    body = _run_and_fetch_root(project)
    assert RELOAD_WS_PATH in body


def test_reload_snippet_targets_the_serving_port() -> None:
    """The snippet connects to ``location.host`` on the reload path, with no separate port."""
    snippet = reload_snippet()
    assert "location.host+" in snippet
    assert "location.hostname" not in snippet
    assert RELOAD_WS_PATH in snippet


def test_app_mounts_the_reload_socket_beside_the_site(project: Path) -> None:
    """One app carries both the reload WebSocket route and the static site mount."""
    app = build_app(_ReloadInjectingFiles(directory=project, html=True), _ReloadChannel())
    paths = {route.path for route in app.routes if isinstance(route, WebSocketRoute)}
    assert paths == {RELOAD_WS_PATH}
    assert any(isinstance(route, Mount) and route.path == "" for route in app.routes)


def test_served_html_carries_the_snippet_on_the_serving_port(project: Path) -> None:
    """Served HTML holds the snippet that targets the page's own host and port.

    Regression guard: the snippet once pointed at a separate hub port, so a
    page behind a proxy or forwarded port never reached the reload channel.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        body = _fetch(port)
    finally:
        stop_running_server(server, worker)
    assert reload_snippet() in body


def test_run_serves_static_assets_directory_indexes_and_the_404_page(project: Path) -> None:
    """Assets keep their content type, directories resolve to index.html, misses get 404."""
    (project / "static").mkdir(exist_ok=True)
    (project / "static" / "probe.css").write_text("body{color:red}\n", encoding="utf-8")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/probe.css", timeout=10) as css:
            assert css.headers.get_content_type() == "text/css"
            assert RELOAD_WS_PATH not in css.read().decode("utf-8")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/blog/", timeout=10) as listing:
            assert listing.headers.get_content_type() == "text/html"
        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/no/such/page/", timeout=10)
        assert missing.value.code == 404
    finally:
        stop_running_server(server, worker)


def test_idle_connection_does_not_stall_other_requests(project: Path) -> None:
    """A connection that never sends a request must not block pages for anyone else.

    Browsers (mobile Safari especially) open speculative connections and leave
    them idle; a single-threaded server waits on that socket and every other
    request hangs.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        with (
            socket.create_connection(("127.0.0.1", port), timeout=10),
            urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response,
        ):
            assert response.status == 200
    finally:
        stop_running_server(server, worker)


def test_cli_build_output_is_snippet_free(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby build`` through the real CLI entry point never emits the reload snippet."""
    from bartleby.cli import main

    monkeypatch.chdir(project)
    main(["build"])
    rendered = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert RELOAD_WS_PATH not in rendered


def test_reload_round_trip_on_one_port(project: Path) -> None:
    """A page and the reload socket share a port, and a content edit signals a reload."""
    from websockets.sync.client import connect

    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        assert "Welcome" in _fetch(port)
        with connect(f"ws://127.0.0.1:{port}{RELOAD_WS_PATH}", open_timeout=10) as client:
            (project / "content" / "index.md").write_text(
                "---\ntitle: Home\n---\n\nReload broadcast marker.\n", encoding="utf-8"
            )
            message = client.recv(timeout=10)
            assert message == "reload"
        assert "Reload broadcast marker." in _fetch(port)
    finally:
        stop_running_server(server, worker)


def test_broadcast_survives_concurrent_client_churn(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Broadcasting from the watcher thread while sockets connect and drop never errors.

    The client set belongs to the server's event loop, so a broadcast from
    another thread must hand off to that loop instead of touching the set.
    Hammering connects and drops against repeated broadcasts must leave the
    server alive and answering requests, and no broadcast may fail (a failure
    surfaces as an error log from the broadcast's done-callback).
    """
    from websockets.sync.client import connect

    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    channel = server._channel
    assert channel is not None
    stop = threading.Event()

    def churn_clients() -> None:
        while not stop.is_set():
            with (
                contextlib.suppress(OSError, ConnectionClosed),
                connect(f"ws://127.0.0.1:{port}{RELOAD_WS_PATH}", open_timeout=2),
            ):
                pass

    def broadcast_repeatedly() -> None:
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            channel.broadcast_reload()
        stop.set()

    try:
        churners = [threading.Thread(target=churn_clients) for _ in range(4)]
        for churner in churners:
            churner.start()
        broadcaster = threading.Thread(target=broadcast_repeatedly)
        broadcaster.start()
        broadcaster.join(timeout=10)
        for churner in churners:
            churner.join(timeout=10)
        assert "Welcome" in _fetch(port)
    finally:
        stop_running_server(server, worker)
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]


def test_run_raises_when_the_port_is_in_use(project: Path) -> None:
    """A bound port fails loudly with ``ServeBindError`` instead of serving nothing."""
    with socket.create_server(("127.0.0.1", 0)) as occupied:
        port = occupied.getsockname()[1]
        server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=port)
        with pytest.raises(ServeBindError) as excinfo:
            server.run()
    assert excinfo.value.port == port


def test_run_survives_broken_front_matter_and_rebuilds_on_the_fix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Broken front matter reports an error, keeps the last page, and the next edit rebuilds."""
    from websockets.sync.client import connect

    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0, events=True)
    worker, port = start_running_server(server)
    page = project / "content" / "index.md"
    try:
        good_body = _fetch(port)

        # An unterminated flow sequence is invalid YAML, which raises ContentError.
        page.write_text("---\ntitle: [unclosed\n---\n\nBody.\n", encoding="utf-8")
        deadline = time.monotonic() + 10
        events_seen = ""
        while time.monotonic() < deadline and '"type": "error"' not in events_seen:
            events_seen += capsys.readouterr().out
            time.sleep(0.05)
        assert '"type": "error"' in events_seen, "the broken page never produced an error event"
        assert _fetch(port) == good_body

        # The watcher must still be alive: a valid edit rebuilds and broadcasts a reload.
        with connect(f"ws://127.0.0.1:{port}{RELOAD_WS_PATH}", open_timeout=10) as client:
            page.write_text(
                "---\ntitle: Home\n---\n\nRecovered after broken front matter.\n",
                encoding="utf-8",
            )
            assert client.recv(timeout=10) == "reload"
        assert "Recovered after broken front matter." in _fetch(port)
    finally:
        stop_running_server(server, worker)


def test_run_retains_last_good_build_after_watcher_triggered_failure(project: Path) -> None:
    """A failed watcher-triggered rebuild keeps serving the last good build."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    calls: list[list[PageError]] = []
    original_rebuild = server.rebuild

    def counting_rebuild() -> list[PageError]:
        result = original_rebuild()
        calls.append(result)
        return result

    server.rebuild = counting_rebuild  # type: ignore[method-assign]

    worker, port = start_running_server(server)
    try:
        good_body = _fetch(port)

        # A page that fails metadata validation (unknown author reference)
        # forces the watcher-triggered rebuild to collect errors.
        broken = project / "content" / "blog" / "posts" / "broken.md"
        broken.write_text(
            "---\ntitle: Broken\ndate: 2026-01-01\nauthors: [does-not-exist]\n---\n\nBody.\n",
            encoding="utf-8",
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not calls:
            time.sleep(0.05)
        assert calls, "the watcher never attempted a rebuild for the broken page"
        assert calls[-1], "the rebuild attempt should have collected errors"

        assert _fetch(port) == good_body
    finally:
        stop_running_server(server, worker)


# --- Rebuild reporting, coalescing, theme watching, and output handling ------


def _events_until(capsys: pytest.CaptureFixture[str], marker: str, timeout: float = 10) -> str:
    """Collect stdout until ``marker`` appears in it or ``timeout`` seconds pass."""
    deadline = time.monotonic() + timeout
    seen = ""
    while time.monotonic() < deadline and marker not in seen:
        seen += capsys.readouterr().out
        time.sleep(0.05)
    return seen


def _wait_for(condition: Callable[[], bool], timeout: float = 10) -> bool:
    """Poll ``condition`` until it holds or ``timeout`` seconds pass."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def _count_rebuilds(server: DevServer) -> list[list[PageError]]:
    """Wrap ``server.rebuild`` so a test can count the rebuilds the watcher ran."""
    calls: list[list[PageError]] = []
    original_rebuild = server.rebuild

    def counting_rebuild() -> list[PageError]:
        result = original_rebuild()
        calls.append(result)
        return result

    server.rebuild = counting_rebuild  # type: ignore[method-assign]
    return calls


def test_rebuild_reports_a_hook_syntax_error_as_a_page_error(project: Path) -> None:
    """A hook file that does not compile is one page error naming the file and the type."""
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "broken.py").write_text("def on_post_page(html, **_)\n    return html\n")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)

    errors = server.rebuild()

    assert len(errors) == 1
    assert "SyntaxError" in errors[0].message
    assert errors[0].file_path == "hooks/broken.py"


@pytest.mark.parametrize("quiet", [False, True], ids=["default", "quiet"])
@pytest.mark.parametrize("events", [False, True], ids=["text", "events"])
def test_hook_failure_during_a_rebuild_is_reported_and_serving_continues(
    project: Path, capsys: pytest.CaptureFixture[str], events: bool, quiet: bool
) -> None:
    """The error line and its traceback go to stderr in every mode, and the last build stays."""
    server = DevServer(
        project / "bartleby.yml", host="127.0.0.1", port=0, events=events, quiet=quiet
    )
    worker, port = start_running_server(server)
    try:
        capsys.readouterr()
        hook = project / "hooks" / "seo.py"
        hook.parent.mkdir()
        hook.write_text("def on_env(env, config):\n    raise KeyError('x')\n", encoding="utf-8")
        printed = {"out": "", "err": ""}

        def traceback_printed() -> bool:
            captured = capsys.readouterr()
            printed["out"] += captured.out
            printed["err"] += captured.err
            return "PluginError: hooks/seo.py" in printed["err"]

        assert _wait_for(traceback_printed)
        line = "hooks/seo.py: on_env: KeyError: 'x' (fix: "
        assert (line in printed["out"]) == events
        error_line, _newline, rest = printed["err"].partition("\n")
        assert error_line.startswith(f"error: {line}")
        assert rest.startswith("Traceback (most recent call last):")
        assert "raise KeyError('x')" in rest
        assert "Welcome" in _fetch(port)
    finally:
        stop_running_server(server, worker)


@pytest.mark.parametrize(
    "statement",
    ["import sys; sys.exit(1)", "from bartleby.build import BuildError; raise BuildError([])"],
    ids=["exit", "empty-build-error"],
)
def test_hook_cannot_end_a_rebuild_in_silence(
    project: Path, capsys: pytest.CaptureFixture[str], statement: str
) -> None:
    """The rebuild worker reports the hook and outlives it, so the next edit rebuilds."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0, events=True)
    worker, _port = start_running_server(server)
    try:
        hook = project / "hooks" / "seo.py"
        hook.parent.mkdir()
        hook.write_text(f"def on_config(config):\n    {statement}\n", encoding="utf-8")
        assert "hooks/seo.py: on_config: " in _events_until(capsys, '"type": "error"')
        hook.unlink()
        assert '"type": "rebuild"' in _events_until(capsys, '"type": "rebuild"')
    finally:
        stop_running_server(server, worker)


@pytest.mark.parametrize("quiet", [False, True], ids=["default", "quiet"])
@pytest.mark.parametrize("events", [False, True], ids=["text", "events"])
def test_unlabeled_rebuild_failure_prints_its_traceback(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    events: bool,
    quiet: bool,
) -> None:
    """A bug met during a rebuild is one error line and then the full traceback."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0, quiet=quiet)

    def boom() -> None:
        raise ValueError("boom")

    monkeypatch.setattr(server, "build_once", boom)
    server._rebuild_for(["content/index.md"], events=events)
    line, _newline, rest = capsys.readouterr().err.partition("\n")
    assert line == "error: bartleby.yml: ValueError: boom"
    assert rest.startswith("Traceback (most recent call last):")


def test_failing_on_serve_hook_is_a_plugin_error(project: Path) -> None:
    """The dev server dispatches ``on_serve`` through the same guard as the build."""
    (project / "hooks").mkdir()
    (project / "hooks" / "seo.py").write_text(
        "def on_serve(server, config):\n    raise KeyError('x')\n", encoding="utf-8"
    )
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    with pytest.raises(PluginError, match=r"^hooks/seo\.py: on_serve: KeyError: 'x'"):
        server.dispatch_on_serve(object())


def test_run_survives_a_hook_syntax_error_and_rebuilds_on_the_fix(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hook that fails to import is an ``error`` event, and the fixed hook rebuilds."""
    from websockets.sync.client import connect

    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    hook = hooks_dir / "marker.py"
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0, events=True)
    worker, port = start_running_server(server)
    try:
        hook.write_text("def on_post_page(html, **_)\n    return html\n", encoding="utf-8")
        events_seen = _events_until(capsys, '"type": "error"')
        assert "SyntaxError" in events_seen
        assert "Welcome" in _fetch(port)

        with connect(f"ws://127.0.0.1:{port}{RELOAD_WS_PATH}", open_timeout=10) as client:
            hook.write_text(
                "def on_post_page(html, **_):\n    return html + '<!--HOOK-FIXED-->'\n",
                encoding="utf-8",
            )
            assert client.recv(timeout=10) == "reload"
        assert "<!--HOOK-FIXED-->" in _fetch(port)
    finally:
        stop_running_server(server, worker)


def test_run_survives_a_briefly_missing_config(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A config file that vanishes mid-save is an ``error`` event; its return rebuilds."""
    config_path = project / "bartleby.yml"
    config_text = config_path.read_text(encoding="utf-8")
    server = DevServer(config_path, host="127.0.0.1", port=0, events=True)
    worker, port = start_running_server(server)
    try:
        config_path.unlink()
        events_seen = _events_until(capsys, '"type": "error"')
        assert "bartleby.yml" in events_seen
        assert "Welcome" in _fetch(port)

        config_path.write_text(config_text, encoding="utf-8")
        events_seen = _events_until(capsys, '"type": "rebuild"')
        assert '"type": "rebuild"' in events_seen
    finally:
        stop_running_server(server, worker)


def test_run_prints_rebuild_outcomes_in_text_mode(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without ``--events``, a failed rebuild prints its errors and a good one prints a summary."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, _port = start_running_server(server)
    page = project / "content" / "index.md"
    try:
        page.write_text("---\ntitle: [unclosed\n---\n\nBody.\n", encoding="utf-8")
        deadline = time.monotonic() + 10
        stderr_seen = ""
        while time.monotonic() < deadline and "error: " not in stderr_seen:
            stderr_seen += capsys.readouterr().err
            time.sleep(0.05)
        assert stderr_seen.startswith("error: index.md: ")
        assert "fix:" in stderr_seen

        page.write_text("---\ntitle: Home\n---\n\nFixed again.\n", encoding="utf-8")
        stdout_seen = _events_until(capsys, "Rebuilt ")
        assert "Rebuilt " in stdout_seen
        assert " pages in " in stdout_seen
        assert " ms" in stdout_seen
    finally:
        stop_running_server(server, worker)


def test_quiet_server_prints_only_errors(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``quiet`` drops the startup, ``Rebuilt``, and output directory lines; errors still print."""
    config_path = project / "bartleby.yml"
    server = DevServer(config_path, host="127.0.0.1", port=0, quiet=True)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    page = project / "content" / "index.md"
    try:
        page.write_text("---\ntitle: Home\n---\n\nEdited.\n", encoding="utf-8")
        assert _wait_for(lambda: len(calls) == 1)
        config = config_path.read_text(encoding="utf-8")
        config_path.write_text(f"{config}\noutput_dir: public\n", encoding="utf-8")
        assert _wait_for(lambda: len(calls) == 2)
        page.write_text("---\ntitle: [unclosed\n---\n\nBody.\n", encoding="utf-8")
        assert _wait_for(lambda: len(calls) == 3)
    finally:
        stop_running_server(server, worker)
    assert [bool(errors) for errors in calls] == [False, False, True]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: index.md: ")
    assert len(captured.err.splitlines()) == 1


@pytest.mark.parametrize(
    "flags",
    [
        ["--events"],
        ["--output", "json"],
        ["--quiet", "--output", "json"],
        ["--quiet", "--events"],
    ],
    ids=" ".join,
)
def test_serve_command_prints_one_json_object_per_line(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
) -> None:
    """``--output json`` and ``--events`` print the same stream, whatever ``--quiet`` says."""
    servers: list[DevServer] = []

    class RecordedServer(DevServer):
        def run(self, *, ready: Callable[[int], None] | None = None) -> None:
            servers.append(self)
            super().run(ready=ready)

    monkeypatch.setattr("bartleby.server.DevServer", RecordedServer)
    argv = ["serve", "--config", str(project / "bartleby.yml"), "--port", "0", *flags]
    worker = threading.Thread(target=main, args=(argv,), daemon=True)
    worker.start()
    page = project / "content" / "index.md"
    try:
        seen = _events_until(capsys, '"type": "ready"')
        page.write_text("---\ntitle: Home\n---\n\nEdited.\n", encoding="utf-8")
        seen += _events_until(capsys, '"type": "rebuild"')
        page.write_text("---\ntitle: [unclosed\n---\n\nBody.\n", encoding="utf-8")
        seen += _events_until(capsys, '"type": "error"')
    finally:
        stop_running_server(servers[0], worker)
    events = [json.loads(line) for line in seen.splitlines()]
    assert [event["type"] for event in events] == ["ready", "change", "rebuild", "change", "error"]
    assert set(events[0]) == {"type", "url", "pages", "static_files", "output_dir", "stop_hint"}


def test_rebuild_with_warnings_prints_one_summary_line(
    project: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    """A rebuild's warnings stay log lines; stdout holds the ``Rebuilt`` line alone."""
    (project / "content" / "index.md").write_text("[x](gone.md)\n", encoding="utf-8")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    with caplog.at_level("WARNING", logger="bartleby"):
        assert server._rebuild_for(["content/index.md"], events=False) == []
    captured = capsys.readouterr()
    assert re.fullmatch(r"Rebuilt \d+ pages in \d+ ms\n", captured.out)
    assert captured.err == ""
    assert "gone.md" in caplog.text


def test_served_html_that_is_not_utf8_still_gets_the_snippet(project: Path) -> None:
    """A Latin-1 page is served as its bytes with the snippet, not a 500."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        (project / "site" / "latin.html").write_bytes(b"<html><body>caf\xe9</body></html>")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/latin.html", timeout=10) as page:
            assert page.status == 200
            body = page.read()
        assert b"caf\xe9" in body
        assert reload_snippet().encode() in body
    finally:
        stop_running_server(server, worker)


def test_html_removed_between_stat_and_read_is_a_404(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A page that vanishes mid-swap after StaticFiles found it is a 404, not a 500."""
    real_read_bytes = Path.read_bytes

    def vanish_then_read(path: Path) -> bytes:
        if path.name == "index.html":
            path.unlink(missing_ok=True)
        return real_read_bytes(path)

    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        monkeypatch.setattr(Path, "read_bytes", vanish_then_read)
        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10)
        assert missing.value.code == 404
    finally:
        monkeypatch.undo()
        stop_running_server(server, worker)


def _ipv6_loopback_available() -> bool:
    try:
        with socket.socket(socket.AF_INET6) as probe:
            probe.bind(("::1", 0))
    except OSError:
        return False
    return True


@pytest.mark.skipif(not _ipv6_loopback_available(), reason="no IPv6 loopback on this host")
def test_run_binds_an_ipv6_host_and_prints_it_in_brackets(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--host ::1`` binds an IPv6 socket and the printed URL is ``http://[::1]:PORT/``."""
    server = DevServer(project / "bartleby.yml", host="::1", port=0, events=True)
    worker, port = start_running_server(server)
    try:
        ready = json.loads(_events_until(capsys, '"type": "ready"').splitlines()[0])
        assert ready["url"] == f"http://[::1]:{port}/"
        with urllib.request.urlopen(f"http://[::1]:{port}/", timeout=10) as response:
            assert "Welcome" in response.read().decode("utf-8")
    finally:
        stop_running_server(server, worker)


def test_a_burst_of_writes_rebuilds_once(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Five writes inside the quiet window are one rebuild and one ``rebuild`` event."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0, events=True)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        page = project / "content" / "index.md"
        for index in range(5):
            page.write_text(f"---\ntitle: Home\n---\n\nBurst {index}.\n", encoding="utf-8")
        assert _wait_for(lambda: bool(calls)), "the burst never rebuilt"
        time.sleep(server.quiet_window * 5 + 1.0)
        assert len(calls) == 1, f"a burst of writes ran {len(calls)} rebuilds"
        events = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line]
        assert [event["type"] for event in events].count("rebuild") == 1
        assert [event["path"] for event in events if event["type"] == "change"] == [
            "content/index.md"
        ]
    finally:
        stop_running_server(server, worker)


def _write_path_theme(theme_dir: Path) -> Path:
    """Create a theme that extends scrivener with its own footer partial; return the partial."""
    partial = theme_dir / "templates" / "partials" / "footer.html"
    partial.parent.mkdir(parents=True)
    (theme_dir / "theme.yml").write_text("name: own\nextends: scrivener\n", encoding="utf-8")
    partial.write_text("<footer>own footer</footer>\n", encoding="utf-8")
    return partial


@pytest.mark.parametrize("location", ["inside", "outside"])
def test_run_rebuilds_when_a_path_theme_template_changes(
    project: Path, tmp_path: Path, location: str
) -> None:
    """Editing a template of a ``theme.path`` theme, in or out of the project, rebuilds."""
    theme_dir = project / "themes" / "own" if location == "inside" else tmp_path / "own-theme"
    partial = _write_path_theme(theme_dir)
    config_path = project / "bartleby.yml"
    theme_path = "themes/own" if location == "inside" else str(theme_dir)
    config_path.write_text(
        config_path.read_text(encoding="utf-8") + f"\ntheme:\n  path: {theme_path!r}\n",
        encoding="utf-8",
    )
    server = DevServer(config_path, host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    try:
        assert "own footer" in _fetch(port)
        partial.write_text("<footer>edited footer</footer>\n", encoding="utf-8")
        assert _wait_for(lambda: "edited footer" in (_fetch_or_none(port) or "")), (
            "the theme edit never rebuilt"
        )
    finally:
        stop_running_server(server, worker)


def test_theme_files_classify_as_template_or_static_changes() -> None:
    """A theme's files are template changes, except its ``static/`` tree, which is static."""
    theme_dirs = ("themes/own/", "/elsewhere/own-theme/")
    assert classify_change("themes/own/templates/page.html", theme_dirs) == "template"
    assert classify_change("themes/own/theme.yml", theme_dirs) == "template"
    assert classify_change("themes/own/static/css/main.css", theme_dirs) == "static"
    assert classify_change("/elsewhere/own-theme/templates/page.html", theme_dirs) == "template"
    assert classify_change("static/css/custom.css") == "static"
    assert classify_change("theme/page.html") == "other"


# --- Watches the config names: the authors file and the site's icon packs -----


def _append_config(project: Path, block: str) -> Path:
    """Add top-level keys to the project's ``bartleby.yml`` and return its path."""
    config_path = project / "bartleby.yml"
    text = config_path.read_text(encoding="utf-8")
    config_path.write_text(f"{text}\n{block}", encoding="utf-8")
    return config_path


def _config_watches(config_path: Path) -> tuple[str, ...]:
    """The watch entries a server records for the config at ``config_path``."""
    server = DevServer(config_path, host="127.0.0.1", port=0)
    server.watch_config_paths(load_config(config_path))
    return server.config_entries


def _icon_pack(directory: Path) -> Path:
    """Create a pack directory holding one icon and return the icon's path."""
    directory.mkdir(parents=True)
    icon = directory / "logo.svg"
    icon.write_text('<svg viewBox="0 0 16 16"><path d="M0 0h1"/></svg>\n', encoding="utf-8")
    return icon


def _packs_block(directory: str) -> str:
    """The ``markwright`` section that names ``directory`` as the ``brand`` pack."""
    return f"markwright:\n  icons:\n    packs:\n      brand: {directory!r}\n"


def test_default_authors_file_is_watched_as_config(project: Path) -> None:
    """With no ``authors_file`` key, ``.authors.yml`` is a watched config file."""
    entries = _config_watches(project / "bartleby.yml")
    assert is_watched(".authors.yml", entries)
    assert classify_change(".authors.yml", entries) == "config"


@pytest.mark.parametrize("spelling", ["people.yml", "./people.yml", "data/../people.yml"])
def test_configured_authors_file_replaces_the_default_watch(project: Path, spelling: str) -> None:
    """``authors_file`` moves the watch, however the path is spelled."""
    entries = _config_watches(_append_config(project, f"authors_file: {spelling}\n"))
    assert is_watched("people.yml", entries)
    assert classify_change("people.yml", entries) == "config"
    assert not is_watched(".authors.yml", entries)
    assert not is_watched("people.yml.bak", entries)


def test_authors_file_in_a_watched_directory_is_still_config(project: Path) -> None:
    """An authors file inside a theme or ``data/`` directory classifies as config."""
    entries = _config_watches(_append_config(project, "authors_file: data/people.yml\n"))
    assert classify_change("data/people.yml", entries) == "config"
    assert classify_change("own/people.yml", ("own/people.yml", "own/")) == "config"


def test_symlinked_authors_file_is_watched_at_both_ends(project: Path, tmp_path: Path) -> None:
    """Replacing the link and editing the file it points at are both changes."""
    target = tmp_path / "shared" / "people.yml"
    target.parent.mkdir()
    target.write_text("authors: {}\n", encoding="utf-8")
    (project / "people.yml").symlink_to(target)
    entries = _config_watches(_append_config(project, "authors_file: people.yml\n"))
    assert is_watched("people.yml", entries)
    assert is_watched(target.resolve().as_posix(), entries)


def test_only_the_site_icon_packs_are_watched(project: Path) -> None:
    """A site pack gets one entry, and the bundled packs get none."""
    config_path = project / "bartleby.yml"
    assert _config_watches(config_path) == (".authors.yml",)
    _icon_pack(project / "icons" / "brand")
    _append_config(project, _packs_block("icons/brand"))
    assert _config_watches(config_path) == (".authors.yml", "icons/brand/")


@pytest.mark.parametrize("directory", [".", "..", "public", "public/icons"])
def test_icon_pack_directory_that_holds_the_build_is_not_watched(
    project: Path, directory: str
) -> None:
    """A pack directory a build writes into would start a rebuild after every rebuild."""
    (project / "public" / "icons").mkdir(parents=True)
    block = f"output_dir: public\n{_packs_block(directory)}"
    assert _config_watches(_append_config(project, block)) == (".authors.yml",)


def test_output_icons_are_not_watched_through_a_symlinked_project(
    project: Path, tmp_path: Path
) -> None:
    """The output is recognised when ``--config`` reaches the project through a symlink."""
    (project / "site" / "icons").mkdir(parents=True)
    _append_config(project, _packs_block("site/icons"))
    (tmp_path / "link").symlink_to(project)
    assert _config_watches(tmp_path / "link" / "bartleby.yml") == (".authors.yml",)


def test_authors_file_in_the_output_is_not_watched(project: Path) -> None:
    """A build replaces the output, so an authors file in it would start another build."""
    block = "output_dir: public\nauthors_file: public/people.yml\n"
    assert _config_watches(_append_config(project, block)) == ()


def test_moving_a_parent_of_a_watched_path_is_a_change(project: Path) -> None:
    """The system reports only the directory that moved, which may hold a watched path."""
    _icon_pack(project / "assets" / "icons")
    block = f"authors_file: people/a.yml\n{_packs_block('assets/icons')}"
    entries = _config_watches(_append_config(project, block))
    assert is_watched("assets", entries)
    assert is_watched("people", entries)
    assert not is_watched("asset", entries)
    assert not is_watched("assets/other", entries)


@pytest.mark.parametrize("parent", ["assets", "people"])
def test_run_rebuilds_when_a_parent_of_a_watched_path_moves_out(
    project: Path, tmp_path: Path, parent: str
) -> None:
    """Moving the directory above an icon pack or the authors file out of the project rebuilds."""
    _icon_pack(project / "assets" / "icons")
    (project / "people").mkdir()
    shutil.copy(project / ".authors.yml", project / "people" / "a.yml")
    block = f"authors_file: people/a.yml\n{_packs_block('assets/icons')}"
    server = DevServer(_append_config(project, block), host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        (project / parent).rename(tmp_path / "gone")
        assert _wait_for(lambda: bool(calls)), "moving the parent never rebuilt"
    finally:
        stop_running_server(server, worker)


def _recreate(directory: Path) -> None:
    """Delete a pack directory and create it again under the same name."""
    shutil.rmtree(directory)
    _icon_pack(directory)


def _recreate_parent(directory: Path) -> None:
    """Delete the directory above a pack and create both again."""
    shutil.rmtree(directory.parent)
    _icon_pack(directory)


def _swap_by_rename(directory: Path) -> None:
    """Rename a pack directory away and another one into its place."""
    replacement = directory.with_name("replacement")
    _icon_pack(replacement)
    directory.rename(directory.with_name("old"))
    replacement.rename(directory)


@pytest.mark.parametrize("replace", [_recreate, _recreate_parent, _swap_by_rename])
def test_run_follows_a_replaced_icon_directory(
    project: Path, tmp_path: Path, replace: Callable[[Path], None]
) -> None:
    """An outside pack directory that is replaced rebuilds, and so does the next edit in it."""
    directory = tmp_path / "shared" / "brand"
    icon = _icon_pack(directory)
    config_path = _append_config(project, _packs_block(str(directory)))
    server = DevServer(config_path, host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        replace(directory)
        assert _wait_for(lambda: bool(calls) and calls[-1] == []), "the replacement never rebuilt"
        time.sleep(server.quiet_window * 5 + 1.0)
        rebuilds = len(calls)
        icon.write_text(icon.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        assert _wait_for(lambda: len(calls) > rebuilds), "the new directory is not watched"
    finally:
        stop_running_server(server, worker)


@pytest.mark.parametrize("location", ["inside", "outside"])
def test_run_follows_a_relinked_icon_directory(
    project: Path, tmp_path: Path, location: str
) -> None:
    """Pointing a pack's symlink at another directory rebuilds and moves the watch there."""
    first, second = tmp_path / "v1", tmp_path / "v2"
    _icon_pack(first)
    icon = _icon_pack(second)
    link = (project if location == "inside" else tmp_path) / "brand"
    link.symlink_to(first)
    server = DevServer(_append_config(project, _packs_block(str(link))), host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        link.unlink()
        link.symlink_to(second)
        assert _wait_for(lambda: bool(calls) and calls[-1] == []), "the relink never rebuilt"
        time.sleep(server.quiet_window * 5 + 1.0)
        rebuilds = len(calls)
        icon.write_text(icon.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        assert _wait_for(lambda: len(calls) > rebuilds), "the new target is not watched"
    finally:
        stop_running_server(server, worker)


def test_stopping_during_a_rebuild_that_drops_a_watch_is_clean(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rebuild in flight at shutdown may still change the watches, so they outlive it."""
    failures: list[threading.ExceptHookArgs] = []
    monkeypatch.setattr(threading, "excepthook", failures.append)
    config_path = project / "bartleby.yml"
    plain = config_path.read_text(encoding="utf-8")
    icon = _icon_pack(tmp_path / "brand")
    _append_config(project, _packs_block(str(icon.parent)))
    server = DevServer(config_path, host="127.0.0.1", port=0)
    building = threading.Event()
    worker, _port = start_running_server(server)
    build_once = server.build_once

    def slow_build() -> BuildResult:
        building.set()
        time.sleep(1.0)
        return build_once()

    monkeypatch.setattr(server, "build_once", slow_build)
    config_path.write_text(plain, encoding="utf-8")
    assert building.wait(timeout=10), "the config edit never rebuilt"
    stop_running_server(server, worker)
    assert failures == []


def test_run_does_not_loop_on_an_icon_directory_inside_the_output(project: Path) -> None:
    """A pack named by its copy in the output starts no rebuild after a rebuild."""
    _icon_pack(project / "static" / "icons")
    _icon_pack(project / "site" / "icons")
    server = DevServer(
        _append_config(project, _packs_block("site/icons")), host="127.0.0.1", port=0
    )
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        (project / "content" / "index.md").touch()
        assert _wait_for(lambda: bool(calls))
        time.sleep(3.0)
        assert calls == [[]]
    finally:
        stop_running_server(server, worker)


@pytest.mark.parametrize("location", ["inside", "outside"])
def test_run_rebuilds_when_a_site_icon_changes(
    project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], location: str
) -> None:
    """An SVG edit in a site pack, in or out of the project, is one rebuild."""
    icon = _icon_pack((project if location == "inside" else tmp_path) / "icons" / "brand")
    directory = "icons/brand" if location == "inside" else str(icon.parent)
    server = DevServer(
        _append_config(project, _packs_block(directory)), host="127.0.0.1", port=0, events=True
    )
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        icon.write_text('<svg viewBox="0 0 16 16"><path d="M1 1h1"/></svg>\n', encoding="utf-8")
        events_seen = _events_until(capsys, '"type": "rebuild"')
        changed = [json.loads(line) for line in events_seen.splitlines() if '"change"' in line]
        expected = "icons/brand/logo.svg" if location == "inside" else icon.resolve().as_posix()
        assert [event["path"] for event in changed] == [expected]
        time.sleep(server.quiet_window * 5 + 0.5)
        assert calls == [[]]
    finally:
        stop_running_server(server, worker)


def test_run_rebuilds_when_an_authors_file_outside_the_project_changes(
    project: Path, tmp_path: Path
) -> None:
    """An authors file outside the project gets a watch of its own; its neighbors do not count."""
    people = tmp_path / "shared" / "people.yml"
    people.parent.mkdir()
    shutil.copy(project / ".authors.yml", people)
    config_path = _append_config(project, "authors_file: ../shared/people.yml\n")
    server = DevServer(config_path, host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        (people.parent / "notes.txt").write_text("not watched\n", encoding="utf-8")
        time.sleep(server.quiet_window * 5 + 0.5)
        assert calls == []
        people.write_text(people.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        assert _wait_for(lambda: calls == [[]]), "the authors file edit never rebuilt"
    finally:
        stop_running_server(server, worker)


def test_run_rebuilds_when_a_missing_authors_directory_appears(
    project: Path, tmp_path: Path
) -> None:
    """An authors file whose directory does not exist yet is picked up once both exist."""
    authors = (project / ".authors.yml").read_text(encoding="utf-8")
    shutil.rmtree(project / "content")
    (project / "content").mkdir()
    (project / "content" / "index.md").write_text("Home.\n", encoding="utf-8")
    config_path = _append_config(project, "authors_file: ../later/people.yml\n")
    server = DevServer(config_path, host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        people = tmp_path / "later" / "people.yml"
        people.parent.mkdir()
        assert _wait_for(lambda: calls == [[]]), "the new directory never rebuilt"
        people.write_text(authors, encoding="utf-8")
        assert _wait_for(lambda: len(calls) == 2), "the new authors file never rebuilt"
    finally:
        stop_running_server(server, worker)


def test_run_warns_once_about_a_directory_it_cannot_watch(
    project: Path,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A watch the system refuses is one warning with a fix, rebuilds included."""
    directory = tmp_path / "brand"
    _icon_pack(directory)
    schedule = BaseObserver.schedule

    def refuse_the_pack(
        observer: BaseObserver,
        handler: FileSystemEventHandler,
        path: str,
        *,
        recursive: bool = False,
    ) -> ObservedWatch:
        if path == str(directory):
            raise PermissionError(13, "Permission denied")
        return schedule(observer, handler, path, recursive=recursive)

    monkeypatch.setattr(BaseObserver, "schedule", refuse_the_pack)
    config_path = _append_config(project, _packs_block(str(directory)))
    server = DevServer(config_path, host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    with caplog.at_level(logging.WARNING, logger="bartleby.server"):
        worker, _port = start_running_server(server)
        try:
            config_path.touch()
            assert _wait_for(lambda: calls == [[]])
        finally:
            stop_running_server(server, worker)
    refused = [
        record.getMessage() for record in caplog.records if record.name == "bartleby.server"
    ]
    assert len(refused) == 1
    assert refused[0].startswith(f"{directory}: cannot watch")
    assert "(fix: " in refused[0]


def test_run_moves_the_config_watches_when_the_config_changes(
    project: Path, tmp_path: Path
) -> None:
    """A new ``authors_file`` and pack directory are watched after the next rebuild."""
    first_icon = _icon_pack(tmp_path / "first")
    second_icon = _icon_pack(tmp_path / "second")
    shutil.copy(project / ".authors.yml", project / "people.yml")
    config_path = project / "bartleby.yml"
    plain = config_path.read_text(encoding="utf-8")
    _append_config(project, _packs_block(str(first_icon.parent)))
    server = DevServer(config_path, host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        config_path.write_text(
            f"{plain}\nauthors_file: people.yml\n{_packs_block(str(second_icon.parent))}",
            encoding="utf-8",
        )
        moved = ("people.yml", f"{second_icon.parent.resolve().as_posix()}/")
        assert _wait_for(lambda: server.config_entries == moved)

        rebuilds = len(calls)
        first_icon.touch()
        (project / ".authors.yml").touch()
        time.sleep(server.quiet_window * 5 + 0.5)
        assert len(calls) == rebuilds, "a path the config no longer names still rebuilt"

        second_icon.touch()
        assert _wait_for(lambda: len(calls) == rebuilds + 1), "the second pack is not watched"
        (project / "people.yml").touch()
        assert _wait_for(lambda: len(calls) == rebuilds + 2), "people.yml is not watched"
    finally:
        stop_running_server(server, worker)


def test_run_watches_a_broken_authors_file_the_config_just_named(project: Path) -> None:
    """When the file ``authors_file`` moves to fails the rebuild, fixing that file rebuilds."""
    people = project / "people.yml"
    people.write_text("authors: [broken\n", encoding="utf-8")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        _append_config(project, "authors_file: people.yml\n")
        assert _wait_for(lambda: bool(calls) and bool(calls[-1])), "the broken file never failed"
        shutil.copy(project / ".authors.yml", people)
        assert _wait_for(lambda: calls[-1] == []), "fixing the authors file never rebuilt"
    finally:
        stop_running_server(server, worker)


def test_run_watches_a_broken_theme_the_config_just_named(project: Path) -> None:
    """Fixing the ``theme.yml`` that failed the rebuild rebuilds, a new authors file included."""
    manifest = project / "mine" / "theme.yml"
    manifest.parent.mkdir()
    manifest.write_text("name: [broken\n", encoding="utf-8")
    shutil.copy(project / ".authors.yml", project / "people.yml")
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        _append_config(project, "theme: {path: mine}\nauthors_file: people.yml\n")
        assert _wait_for(lambda: bool(calls) and bool(calls[-1])), "the theme never failed"
        assert is_watched("people.yml", server.config_entries)
        manifest.write_text("name: mine\nextends: scrivener\n", encoding="utf-8")
        assert _wait_for(lambda: calls[-1] == []), "fixing theme.yml never rebuilt"
    finally:
        stop_running_server(server, worker)


def test_run_watches_the_broken_parent_of_a_theme(project: Path) -> None:
    """When a theme's ``extends`` sibling is what is broken, fixing the sibling rebuilds."""
    for name, manifest in {"mine": "name: mine\nextends: house\n", "house": "name: [\n"}.items():
        (project / name).mkdir()
        (project / name / "theme.yml").write_text(manifest, encoding="utf-8")
    entries = _config_watches(_append_config(project, "theme: {path: mine}\n"))
    assert is_watched("mine/theme.yml", entries)
    assert is_watched("house/theme.yml", entries)


def test_run_follows_an_output_dir_change(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Changing ``output_dir`` while serving moves both the rebuilds and the serving."""
    config_path = project / "bartleby.yml"
    server = DevServer(config_path, host="127.0.0.1", port=0, events=True)
    worker, port = start_running_server(server)
    try:
        assert "Welcome" in _fetch(port)
        config_path.write_text(
            config_path.read_text(encoding="utf-8") + "\noutput_dir: public\n", encoding="utf-8"
        )
        events_seen = _events_until(capsys, '"output_dir": "public/"')
        rebuilt = [json.loads(line) for line in events_seen.splitlines() if '"rebuild"' in line]
        assert rebuilt and rebuilt[-1]["output_dir"] == "public/"
        assert (project / "public" / "index.html").is_file()

        shutil.rmtree(project / "site")
        assert "Welcome" in _fetch(port)
    finally:
        stop_running_server(server, worker)


def test_run_prints_the_output_dir_change_in_text_mode(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In text mode one line says where the output moved to."""
    config_path = project / "bartleby.yml"
    server = DevServer(config_path, host="127.0.0.1", port=0)
    worker, _port = start_running_server(server)
    try:
        config_path.write_text(
            config_path.read_text(encoding="utf-8") + "\noutput_dir: public\n", encoding="utf-8"
        )
        assert "public/" in _events_until(capsys, "Output directory changed")
    finally:
        stop_running_server(server, worker)


def test_run_rebuilds_when_a_content_directory_moves_out(project: Path, tmp_path: Path) -> None:
    """Moving a content directory out of the project is one directory event, and it rebuilds."""
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    calls = _count_rebuilds(server)
    worker, _port = start_running_server(server)
    try:
        shutil.move(project / "content" / "blog", tmp_path / "elsewhere")
        assert _wait_for(lambda: bool(calls)), "the directory move never rebuilt"
    finally:
        stop_running_server(server, worker)


def test_watcher_forwards_directory_deletes_and_moves_only(tmp_path: Path) -> None:
    """A directory delete or move is a change; a directory modify is noise."""
    changes: list[str] = []
    handler = _ProjectChangeHandler(tmp_path, changes.append)
    handler.dispatch(DirDeletedEvent(str(tmp_path / "content" / "articles")))
    handler.dispatch(
        DirMovedEvent(str(tmp_path / "content" / "guides"), str(tmp_path.parent / "guides"))
    )
    handler.dispatch(DirModifiedEvent(str(tmp_path / "content")))
    assert changes == ["content/articles", "content/guides"]


def test_serve_json_stdout_holds_only_json_while_a_hook_prints(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under ``serve --output json`` stdout holds only JSON lines while hooks print.

    The ``on_serve`` handler prints and then holds the loop thread inside its hook while a
    rebuild runs on the worker thread, whose own ``on_page_markdown`` handler prints too. The
    worker's ``change`` and ``rebuild`` lines still reach stdout, and the hook text reaches stderr.
    """
    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    started, release = project / "serve-started", project / "serve-release"
    (hooks_dir / "loud.py").write_text(
        "import time\n"
        "from pathlib import Path\n\n"
        "ROOT = Path(__file__).parent.parent\n\n\n"
        "def on_page_markdown(markdown, **kwargs):\n"
        "    print('page hook says hi')\n\n\n"
        "def on_serve(server, config):\n"
        "    print('serve hook says hi')\n"
        "    (ROOT / 'serve-started').touch()\n"
        "    deadline = time.monotonic() + 10\n"
        "    while not (ROOT / 'serve-release').exists() and time.monotonic() < deadline:\n"
        "        time.sleep(0.02)\n",
        encoding="utf-8",
    )
    servers: list[DevServer] = []

    class RecordedServer(DevServer):
        def run(self, *, ready: Callable[[int], None] | None = None) -> None:
            servers.append(self)
            super().run(ready=ready)

    monkeypatch.setattr("bartleby.server.DevServer", RecordedServer)
    argv = ["serve", "--config", str(project / "bartleby.yml"), "--port", "0", "--output", "json"]
    worker = threading.Thread(target=main, args=(argv,), daemon=True)
    worker.start()
    out_seen, err_seen = "", ""
    try:
        assert _wait_for(started.exists), "on_serve never ran"
        (project / "content" / "index.md").write_text(
            "---\ntitle: Home\n---\n\nEdited.\n", encoding="utf-8"
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and '"type": "rebuild"' not in out_seen:
            captured = capsys.readouterr()
            out_seen, err_seen = out_seen + captured.out, err_seen + captured.err
            time.sleep(0.05)
        release.touch()
        out_seen += _events_until(capsys, '"type": "ready"')
    finally:
        release.touch()
        stop_running_server(servers[0], worker)
    err_seen += capsys.readouterr().err
    events = [json.loads(line) for line in out_seen.splitlines() if line.strip()]
    assert [event["type"] for event in events] == ["change", "rebuild", "ready"]
    assert "serve hook says hi" in err_seen
    assert "page hook says hi" in err_seen


def test_a_rebuild_wait_polls_through_a_missing_output_directory(project: Path) -> None:
    """A condition built on :func:`_fetch_or_none` passes once the output is back.

    The first request lands while the output directory is gone, as in the swap window, and
    gets a 404; the condition then puts the directory back and the next request serves it.
    """
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    worker, port = start_running_server(server)
    site, away = project / "site", project / "site-away"
    seen: list[str | None] = []

    def served_again() -> bool:
        body = _fetch_or_none(port)
        seen.append(body)
        if body is None:
            away.rename(site)
        return body is not None and "Welcome" in body

    try:
        # Served once first, as the server has by the time any rebuild swaps the output.
        assert "Welcome" in _fetch(port)
        site.rename(away)
        assert _wait_for(served_again)
    finally:
        stop_running_server(server, worker)
    assert seen[0] is None
    assert len(seen) == 2
