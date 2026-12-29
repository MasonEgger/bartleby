# ABOUTME: Tests for the internal hook system and hooks/*.py discovery.
# Covers BasePlugin, run_event semantics, priority ordering, and hooks/ glob loading.

from __future__ import annotations

import importlib.metadata
import json
import shutil
import sys
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from bartleby.build import LABELED_ERRORS, BuildError, PageError, build, render_content
from bartleby.cli import main
from bartleby.config import ConfigError
from bartleby.plugins import (
    KNOWN_EVENTS,
    BasePlugin,
    PluginCollection,
    PluginError,
    discover_hooks,
    discover_plugins,
    event_priority,
)

if TYPE_CHECKING:
    from collections.abc import Callable


def test_base_plugin_hooks_are_noop() -> None:
    """Every BasePlugin hook method does nothing by default.

    Hooks that may return a replacement value return ``None``; hooks typed to
    return nothing accept the call and raise nothing.
    """
    plugin = BasePlugin()
    assert plugin.on_config(None) is None
    assert plugin.on_page_markdown("md", None, None) is None
    plugin.on_pre_build(None)
    plugin.on_post_build(None)


def test_plugin_collection_register_and_run() -> None:
    """Registering a handler against an event makes ``run_event`` call it."""
    collection = PluginCollection()
    calls: list[object] = []

    def handler(item: str, **_: object) -> str:
        calls.append(item)
        return item + "!"

    collection.register("on_config", handler)
    result = collection.run_event("on_config", "hi")
    assert calls == ["hi"]
    assert result == "hi!"


def test_run_event_none_keeps_value() -> None:
    """A handler returning ``None`` leaves the item unchanged."""
    collection = PluginCollection()

    def handler(item: str, **_: object) -> None:
        return None

    collection.register("on_config", handler)
    assert collection.run_event("on_config", "original") == "original"


def test_run_event_new_value_replaces() -> None:
    """A non-``None`` return replaces the threaded value."""
    collection = PluginCollection()
    collection.register("on_config", lambda item, **_: "replaced")
    assert collection.run_event("on_config", "original") == "replaced"


def test_event_priority_ordering() -> None:
    """Handlers with higher ``event_priority`` are called first."""
    collection = PluginCollection()
    order: list[str] = []

    @event_priority(50)
    def high(item: str, **_: object) -> str:
        order.append("high")
        return item

    @event_priority(10)
    def low(item: str, **_: object) -> str:
        order.append("low")
        return item

    collection.register("on_config", low)
    collection.register("on_config", high)
    collection.run_event("on_config", "x")
    assert order == ["high", "low"]


def test_event_priority_default() -> None:
    """Handlers without an ``@event_priority`` decorator default to priority 0."""
    collection = PluginCollection()
    order: list[str] = []

    def first(item: str, **_: object) -> str:
        order.append("first")
        return item

    @event_priority(1)
    def prioritised(item: str, **_: object) -> str:
        order.append("prioritised")
        return item

    collection.register("on_config", first)
    collection.register("on_config", prioritised)
    collection.run_event("on_config", "x")
    assert order == ["prioritised", "first"]


def test_multiple_handlers_chain() -> None:
    """Three handlers modifying the same event compose left-to-right by priority."""
    collection = PluginCollection()
    collection.register("on_page_markdown", lambda item, **_: item + "1")
    collection.register("on_page_markdown", lambda item, **_: item + "2")
    collection.register("on_page_markdown", lambda item, **_: item + "3")
    result = collection.run_event("on_page_markdown", "x")
    # Order is registration order at priority 0; all increment.
    assert result == "x123"


def test_discover_hooks_directory() -> None:
    """``discover_hooks`` glob-loads every ``hooks/*.py`` and registers on_* functions."""
    project_dir = Path(__file__).parent / "fixtures" / "hooks_site"
    collection = discover_hooks(project_dir)
    assert "on_page_markdown" in collection.events
    assert "on_env" in collection.events
    assert len(collection.events["on_page_markdown"]) == 1


def test_discover_hooks_module_level_only() -> None:
    """Functions named ``on_<event>`` are registered; private/helper names are not."""
    project_dir = Path(__file__).parent / "fixtures" / "hooks_site"
    collection = discover_hooks(project_dir)
    # No "_helper" or arbitrary helpers got picked up; only on_* names map to events.
    for event_name in collection.events:
        assert event_name.startswith("on_")


def test_discover_hooks_missing_directory_is_ok(tmp_path: Path) -> None:
    """A site without a ``hooks/`` directory returns an empty PluginCollection."""
    collection = discover_hooks(tmp_path)
    assert collection.events == {}


def test_no_entry_point_discovery() -> None:
    """``discover_hooks`` must never call ``importlib.metadata.entry_points``."""
    project_dir = Path(__file__).parent / "fixtures" / "hooks_site"
    with patch("importlib.metadata.entry_points") as mock_ep:
        discover_hooks(project_dir)
    mock_ep.assert_not_called()


def test_hook_can_import_sibling_module(tmp_path: Path) -> None:
    """A ``hooks/*.py`` file can ``import`` a sibling helper from the same dir.

    The ``hooks/`` directory is put on ``sys.path`` during discovery, so a hook
    can split shared logic into a ``_helpers.py`` sibling (underscore-prefixed,
    so it is not itself loaded as a hook) and import it by module name.
    """
    hooks_dir = tmp_path / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "_shared.py").write_text("GREETING = 'hi from sibling'\n", encoding="utf-8")
    (hooks_dir / "greet.py").write_text(
        "import _shared\n\n\ndef on_page_markdown(source, **_):\n"
        "    return source + _shared.GREETING\n",
        encoding="utf-8",
    )

    collection = discover_hooks(tmp_path)

    result = collection.run_event("on_page_markdown", "src: ")
    assert result == "src: hi from sibling"


def test_discover_hooks_restores_sys_path(tmp_path: Path) -> None:
    """``discover_hooks`` removes its ``hooks/`` insertion from ``sys.path`` before returning.

    The insertion exists only so a hook can import an underscore-prefixed
    sibling during discovery (see ``test_hook_can_import_sibling_module``);
    it must not shadow imports for the rest of the process.
    """
    hooks_dir = tmp_path / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "greet.py").write_text(
        "def on_page_markdown(source, **_):\n    return source\n",
        encoding="utf-8",
    )
    path_before = list(sys.path)

    discover_hooks(tmp_path)

    assert sys.path == path_before


def test_discover_hooks_twice_does_not_grow_sys_path(tmp_path: Path) -> None:
    """Calling ``discover_hooks`` twice in a row leaves ``sys.path`` unchanged.

    Regression guard for repeated dev-server rebuilds, which re-discover hooks
    on every rebuild (R5).
    """
    hooks_dir = tmp_path / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "greet.py").write_text(
        "def on_page_markdown(source, **_):\n    return source\n",
        encoding="utf-8",
    )
    path_before = list(sys.path)

    discover_hooks(tmp_path)
    discover_hooks(tmp_path)

    assert sys.path == path_before


def test_event_priority_works_on_methods() -> None:
    """``@event_priority`` decorates instance methods just as well as plain functions."""

    class Plugin(BasePlugin):
        @event_priority(99)
        def on_config(self, config: object) -> object:
            return config

    method = Plugin().on_config
    assert getattr(method, "__event_priority__", 0) == 99


# --- Step 8: every declared hook event fires at the right point ---------------

# The build-phase and per-page events Bartleby dispatches during a full build.
# Lifecycle events (on_startup/on_shutdown) and on_serve are driven from the CLI
# and dev server, so they are covered by their own tests below.
_BUILD_EVENTS: tuple[str, ...] = (
    "on_config",
    "on_pre_build",
    "on_files",
    "on_nav",
    "on_env",
    "on_pre_page",
    "on_page_read_source",
    "on_page_markdown",
    "on_page_content",
    "on_page_context",
    "on_post_page",
    "on_post_build",
)

# Per-page events fire once per rendered page; build-phase events fire once total.
_PER_PAGE_EVENTS: frozenset[str] = frozenset(
    {
        "on_pre_page",
        "on_page_read_source",
        "on_page_markdown",
        "on_page_content",
        "on_page_context",
        "on_post_page",
    }
)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Copy the sample fixture site into a temp dir so build can mutate ``site/``."""
    source = Path(__file__).parent / "fixtures" / "site"
    destination = tmp_path / "site_project"
    shutil.copytree(source, destination)
    return destination


def _install_recording_hook(project_dir: Path) -> Path:
    """Write a ``hooks/record.py`` that logs every build event call to JSON.

    Each handler appends ``{"event": name, "args": [<repr of positional args>]}``
    to a JSON-lines file next to ``bartleby.yml`` and returns ``None`` so it does
    not perturb the pipeline. Returns the path the records are written to.
    """
    hooks_dir = project_dir / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    record_path = project_dir / "events.jsonl"
    handlers = "\n".join(
        f"def {event}(*args, **kwargs):\n    _record({event!r}, args, kwargs)\n    return None\n"
        for event in _BUILD_EVENTS
    )
    (hooks_dir / "record.py").write_text(
        "# ABOUTME: Test hook recording every build event for the dispatch test.\n"
        "# Writes one JSON object per call to events.jsonl for assertions.\n"
        "from __future__ import annotations\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "RECORD = Path(__file__).parent.parent / 'events.jsonl'\n"
        "\n"
        "def _record(event, args, kwargs):\n"
        "    line = json.dumps({'event': event, 'argc': len(args),\n"
        "                       'kwargs': sorted(kwargs)})\n"
        "    with RECORD.open('a', encoding='utf-8') as handle:\n"
        "        handle.write(line + '\\n')\n"
        "\n" + handlers,
        encoding="utf-8",
    )
    return record_path


def _recorded_events(record_path: Path) -> list[str]:
    """Return the ``event`` name from each JSON line in order."""
    text = record_path.read_text(encoding="utf-8")
    return [json.loads(line)["event"] for line in text.splitlines() if line.strip()]


@pytest.mark.parametrize("event", _BUILD_EVENTS)
def test_build_dispatches_every_declared_event(project: Path, event: str) -> None:
    """Every declared build/per-page event fires at least once during a build."""
    from bartleby.build import build

    record_path = _install_recording_hook(project)
    build(project / "bartleby.yml")
    fired = _recorded_events(record_path)
    assert event in fired, f"{event} never dispatched during build"


def test_build_phase_events_fire_exactly_once(project: Path) -> None:
    """Build-phase (non-per-page) events fire exactly once per build."""
    from bartleby.build import build

    record_path = _install_recording_hook(project)
    build(project / "bartleby.yml")
    fired = _recorded_events(record_path)
    for event in _BUILD_EVENTS:
        if event in _PER_PAGE_EVENTS:
            continue
        assert fired.count(event) == 1, f"{event} fired {fired.count(event)} times, expected 1"


def test_per_page_events_fire_once_per_published_page(project: Path) -> None:
    """Per-page events fire once for each rendered page (content + generated)."""
    from bartleby.build import build

    record_path = _install_recording_hook(project)
    result = build(project / "bartleby.yml")
    fired = _recorded_events(record_path)
    for event in _PER_PAGE_EVENTS:
        assert fired.count(event) == result.page_count, (
            f"{event} fired {fired.count(event)} times, expected {result.page_count}"
        )


def test_on_page_read_source_replaces_source_when_returning_string(project: Path) -> None:
    """A non-``None`` return from on_page_read_source replaces the page source."""
    from bartleby.build import build

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "source.py").write_text(
        "# ABOUTME: Test hook that overrides one page's source via on_page_read_source.\n"
        "# Returns replacement markdown so the build proves the return value is used.\n"
        "from __future__ import annotations\n"
        "\n"
        "MARKER = 'SOURCE_REPLACED_BY_HOOK'\n"
        "\n"
        "def on_page_read_source(page, config):\n"
        "    if page.title == 'First Post':\n"
        "        return f'# {MARKER}\\n'\n"
        "    return None\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "posts" / "first-post" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "SOURCE_REPLACED_BY_HOOK" in rendered


def test_on_page_content_modifies_rendered_html(project: Path) -> None:
    """A return from on_page_content replaces the rendered HTML downstream."""
    from bartleby.build import build

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "content.py").write_text(
        "# ABOUTME: Test hook that appends a marker to rendered HTML.\n"
        "# Proves on_page_content's return value flows into the template render.\n"
        "from __future__ import annotations\n"
        "\n"
        "def on_page_content(html, page, config):\n"
        "    return html + '<!-- CONTENT_HOOK_RAN -->'\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "posts" / "first-post" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "CONTENT_HOOK_RAN" in rendered


def test_on_post_build_fires_after_output_written(project: Path) -> None:
    """on_post_build runs once, after the site/ output exists."""
    from bartleby.build import build

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "postbuild.py").write_text(
        "# ABOUTME: Test hook asserting site/ is present when on_post_build fires.\n"
        "# Writes a sentinel only if the index page already exists on disk.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "def on_post_build(config):\n"
        "    site = Path(config.config_dir) / 'site' / 'index.html'\n"
        "    sentinel = Path(config.config_dir) / 'postbuild_saw_output.txt'\n"
        "    sentinel.write_text('yes' if site.exists() else 'no', encoding='utf-8')\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    sentinel = project / "postbuild_saw_output.txt"
    assert sentinel.exists()
    assert sentinel.read_text(encoding="utf-8") == "yes"


def test_on_startup_fires_once_with_command_name(project: Path) -> None:
    """on_startup runs once at build start, receiving the command name."""
    from bartleby.build import build

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "startup.py").write_text(
        "# ABOUTME: Test hook recording the on_startup command argument.\n"
        "# Writes the received command name to startup.txt for assertion.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "def on_startup(command):\n"
        "    Path(__file__).parent.parent.joinpath('startup.txt').write_text(\n"
        "        command, encoding='utf-8')\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    assert (project / "startup.txt").read_text(encoding="utf-8") == "build"


def test_on_shutdown_fires_with_no_arguments(project: Path) -> None:
    """on_shutdown runs once at the end and takes no positional arguments."""
    from bartleby.build import build

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "shutdown.py").write_text(
        "# ABOUTME: Test hook proving on_shutdown is called with no arguments.\n"
        "# A zero-arg signature must not raise; it writes a sentinel file.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "def on_shutdown():\n"
        "    Path(__file__).parent.parent.joinpath('shutdown.txt').write_text(\n"
        "        'ran', encoding='utf-8')\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    assert (project / "shutdown.txt").read_text(encoding="utf-8") == "ran"


def test_on_serve_fires_with_server_and_config(project: Path) -> None:
    """on_serve runs when the dev server dispatches it, with server and config."""
    from bartleby.server import DevServer

    hooks_dir = project / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "serve.py").write_text(
        "# ABOUTME: Test hook recording that on_serve received a server and config.\n"
        "# Writes a sentinel only when both arguments are present.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "def on_serve(server, config):\n"
        "    ok = server is not None and config is not None\n"
        "    Path(config.config_dir).joinpath('serve.txt').write_text(\n"
        "        'ok' if ok else 'bad', encoding='utf-8')\n",
        encoding="utf-8",
    )
    server = DevServer(project / "bartleby.yml", host="127.0.0.1", port=0)
    sentinel_server = object()
    server.dispatch_on_serve(sentinel_server)
    assert (project / "serve.txt").read_text(encoding="utf-8") == "ok"


def test_base_plugin_defines_a_method_for_every_known_event() -> None:
    """BasePlugin must define a callable method for every entry in KNOWN_EVENTS."""
    plugin = BasePlugin()
    for event in KNOWN_EVENTS:
        assert hasattr(plugin, event), f"BasePlugin missing method for {event}"
        assert callable(getattr(plugin, event))


def test_known_events_matches_spec_hook_set() -> None:
    """KNOWN_EVENTS is exactly the 16 hook events the spec declares.

    The spec lists 16 events; ``on_pages`` is an internal convenience that is not
    a public hook, so it must not leak into the declared event set.
    """
    expected = {
        "on_startup",
        "on_shutdown",
        "on_config",
        "on_pre_build",
        "on_files",
        "on_nav",
        "on_env",
        "on_pre_page",
        "on_page_read_source",
        "on_page_markdown",
        "on_page_content",
        "on_page_context",
        "on_post_page",
        "on_post_build",
        "on_build_error",
        "on_serve",
    }
    assert set(KNOWN_EVENTS) == expected


def test_priority_then_registration_ordering_for_arbitrary_event() -> None:
    """For any event, handlers run by priority desc, then registration order."""
    collection = PluginCollection()
    order: list[str] = []

    def first(item: object, **_: object) -> None:
        order.append("first")
        return None

    def second(item: object, **_: object) -> None:
        order.append("second")
        return None

    @event_priority(10)
    def prioritised(item: object, **_: object) -> None:
        order.append("prioritised")
        return None

    collection.register("on_files", first)
    collection.register("on_files", second)
    collection.register("on_files", prioritised)
    collection.run_event("on_files", object())
    assert order == ["prioritised", "first", "second"]


# --- Step 9: entry-point plugin discovery -------------------------------------


def _make_plugin_module(name: str, **handlers: object) -> types.ModuleType:
    """Build an in-memory module carrying module-level ``on_<event>`` handlers."""
    module = types.ModuleType(name)
    for attr_name, handler in handlers.items():
        setattr(module, attr_name, handler)
    return module


def _fake_entry_point(name: str, module: types.ModuleType) -> object:
    """A stand-in for ``importlib.metadata.EntryPoint`` whose ``load`` returns ``module``."""

    class _EntryPoint:
        def __init__(self) -> None:
            self.name = name
            self.group = "bartleby.plugins"

        def load(self) -> types.ModuleType:
            return module

    return _EntryPoint()


def test_discover_plugins_registers_entry_point_handlers() -> None:
    """A ``bartleby.plugins`` entry-point module has its ``on_<event>`` functions registered."""

    def on_page_markdown(markdown: object, page: object, config: object) -> None:
        return None

    module = _make_plugin_module("fake_plugin", on_page_markdown=on_page_markdown)
    entry_point = _fake_entry_point("fake_plugin", module)

    with patch("importlib.metadata.entry_points", return_value=[entry_point]) as mock_ep:
        collection = discover_plugins(set())

    mock_ep.assert_called_once_with(group="bartleby.plugins")
    assert "on_page_markdown" in collection.events
    assert on_page_markdown in collection.events["on_page_markdown"]


def test_discover_plugins_ignores_non_event_functions() -> None:
    """Only module-level functions named after a known event are registered."""

    def on_pre_build(config: object) -> None:
        return None

    def helper() -> None:
        return None

    module = _make_plugin_module("fake_plugin", on_pre_build=on_pre_build, helper=helper)
    entry_point = _fake_entry_point("fake_plugin", module)

    with patch("importlib.metadata.entry_points", return_value=[entry_point]):
        collection = discover_plugins(set())

    assert set(collection.events) == {"on_pre_build"}


def test_discover_plugins_orders_entry_points_alphabetically() -> None:
    """Installed plugins register in alphabetical entry-point name order at equal priority."""

    def make_handler(tag: str) -> Callable[..., None]:
        def on_files(files: object, **_: object) -> None:
            files.append(tag)  # type: ignore[attr-defined]
            return None

        return on_files

    zed = _fake_entry_point("zed", _make_plugin_module("zed", on_files=make_handler("zed")))
    alpha = _fake_entry_point(
        "alpha", _make_plugin_module("alpha", on_files=make_handler("alpha"))
    )

    # Return them out of order; discovery must sort by entry-point name.
    with patch("importlib.metadata.entry_points", return_value=[zed, alpha]):
        collection = discover_plugins(set())

    order: list[str] = []
    collection.run_event("on_files", order)
    assert order == ["alpha", "zed"]


def test_discover_plugins_honors_disable_list() -> None:
    """A name in the disabled set is skipped during entry-point discovery."""

    def on_pre_build(config: object) -> None:
        return None

    keep = _fake_entry_point("keep", _make_plugin_module("keep", on_pre_build=on_pre_build))
    drop = _fake_entry_point("drop", _make_plugin_module("drop", on_pre_build=on_pre_build))

    with patch("importlib.metadata.entry_points", return_value=[keep, drop]):
        collection = discover_plugins({"drop"})

    assert len(collection.events.get("on_pre_build", [])) == 1


def test_discover_plugins_no_entry_points_is_ok() -> None:
    """No installed plugins yields an empty collection without error."""
    with patch("importlib.metadata.entry_points", return_value=[]):
        collection = discover_plugins(set())
    assert collection.events == {}


def test_combined_registration_order_internal_plugins_hooks() -> None:
    """Equal priority: internal, then installed plugins (alpha), then project hooks last."""
    order: list[str] = []

    def internal(files: object, **_: object) -> None:
        order.append("internal")
        return None

    collection = PluginCollection()
    collection.register("on_files", internal)

    def make_handler(tag: str) -> Callable[..., None]:
        def on_files(files: object, **_: object) -> None:
            order.append(tag)
            return None

        return on_files

    bravo = _fake_entry_point(
        "bravo", _make_plugin_module("bravo", on_files=make_handler("plugin-bravo"))
    )
    alpha = _fake_entry_point(
        "alpha", _make_plugin_module("alpha", on_files=make_handler("plugin-alpha"))
    )

    with patch("importlib.metadata.entry_points", return_value=[bravo, alpha]):
        collection.merge(discover_plugins(set()))

    project_hooks = PluginCollection()
    project_hooks.register("on_files", make_handler("project-hook"))
    collection.merge(project_hooks)

    collection.run_event("on_files", None)
    assert order == ["internal", "plugin-alpha", "plugin-bravo", "project-hook"]


def _hooked_site(tmp_path: Path, hook_source: str) -> Path:
    """Write a one-page site whose ``hooks/seo.py`` is ``hook_source``; return its config path."""
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "index.md").write_text("Home.\n", encoding="utf-8")
    (tmp_path / "hooks").mkdir()
    (tmp_path / "hooks" / "seo.py").write_text(hook_source, encoding="utf-8")
    config_path = tmp_path / "bartleby.yml"
    config_path.write_text("site: {title: T, url: https://example.com}\n", encoding="utf-8")
    return config_path


#: Records the two failure events, with the type of the error on_build_error received.
_RECORDER = """
from pathlib import Path
LOG = Path(__file__).parent.parent / "fired.log"
def _record(text):
    with LOG.open("a", encoding="utf-8") as log:
        log.write(text + "\\n")
def on_build_error(error):
    _record(f"on_build_error {type(error).__name__}")
def on_shutdown():
    _record("on_shutdown")
"""


def _fired(tmp_path: Path) -> list[str]:
    """The lines :data:`_RECORDER` logged."""
    log = tmp_path / "fired.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


@pytest.mark.parametrize(
    ("event", "signature"),
    [
        ("on_page_content", "html, page, config"),
        ("on_page_read_source", "page, config"),
        ("on_shutdown", ""),
    ],
    ids=["threaded", "query", "lifecycle"],
)
def test_hook_failure_is_a_plugin_error(tmp_path: Path, event: str, signature: str) -> None:
    """Each dispatch method names the hook file, the event, and the exception, with a hint."""
    config_path = _hooked_site(tmp_path, f"def {event}({signature}):\n    raise KeyError('x')\n")

    with pytest.raises(PluginError) as exc:
        build(config_path)

    text = str(exc.value)
    assert text.startswith(f"hooks/seo.py: {event}: KeyError: 'x' (fix: ")
    assert isinstance(exc.value.__cause__, KeyError)


def test_hook_failure_names_the_hook_behind_a_decorator(tmp_path: Path) -> None:
    """A ``functools.wraps`` decorator from another file does not take the blame."""
    config_path = _hooked_site(
        tmp_path,
        "from _traced import traced\n@traced\ndef on_config(config):\n    raise KeyError('x')\n",
    )
    (tmp_path / "hooks" / "_traced.py").write_text(
        "import functools\n"
        "def traced(function):\n"
        "    @functools.wraps(function)\n"
        "    def wrapper(*args, **kwargs):\n"
        "        return function(*args, **kwargs)\n"
        "    return wrapper\n",
        encoding="utf-8",
    )

    try:
        with pytest.raises(PluginError, match=r"^hooks/seo\.py: on_config: "):
            build(config_path)
    finally:
        sys.modules.pop("_traced", None)


def test_handler_outside_the_project_is_named_by_its_full_path(tmp_path: Path) -> None:
    """A handler from an installed plugin has no project-relative name."""

    def on_config(config: object) -> None:
        raise KeyError("x")

    collection = PluginCollection()
    collection.project_dir = tmp_path
    collection.register("on_config", on_config)
    with pytest.raises(PluginError) as exc:
        collection.run_event("on_config", None)
    assert exc.value.source == __file__


@pytest.mark.parametrize(
    "error",
    [BuildError([PageError(file_path="a.md", message="no")]), ConfigError("no")],
    ids=["build", "config"],
)
def test_labeled_error_from_a_hook_passes_through(error: Exception) -> None:
    """A hook that raises a labeled Bartleby error on purpose keeps that error."""

    def on_config(config: object) -> None:
        raise error

    collection = PluginCollection()
    collection.passthrough = LABELED_ERRORS
    collection.register("on_config", on_config)
    with pytest.raises(type(error)) as exc:
        collection.run_event("on_config", None)
    assert exc.value is error


@pytest.mark.parametrize(
    "event", ["on_startup", "on_config", "on_page_content", "on_post_page", "on_post_build"]
)
def test_hook_failure_still_fires_the_failure_events(tmp_path: Path, event: str) -> None:
    """``on_build_error`` gets the PluginError and ``on_shutdown`` fires once, in any phase."""
    config_path = _hooked_site(
        tmp_path, f"{_RECORDER}\ndef {event}(*args, **kwargs):\n    raise KeyError('x')\n"
    )
    with pytest.raises(PluginError):
        build(config_path)
    assert _fired(tmp_path) == ["on_build_error PluginError", "on_shutdown"]


@pytest.mark.parametrize("run", [build, render_content], ids=["build", "render-content"])
def test_failure_in_on_shutdown_does_not_fire_the_failure_events(
    tmp_path: Path, run: Callable[[Path], object]
) -> None:
    """A failing ``on_shutdown`` is reported once and is not dispatched again."""
    config_path = _hooked_site(
        tmp_path,
        f"{_RECORDER}\ndef on_shutdown():\n    _record('on_shutdown')\n    raise KeyError('x')\n",
    )
    with pytest.raises(PluginError, match="on_shutdown"):
        run(config_path)
    assert _fired(tmp_path) == ["on_shutdown"]


def test_failure_in_on_build_error_does_not_fire_the_failure_events(tmp_path: Path) -> None:
    """A failing ``on_build_error`` is the reported error and keeps the first one in its chain."""
    config_path = _hooked_site(
        tmp_path,
        f"{_RECORDER}\ndef on_build_error(error):\n"
        "    _record('on_build_error')\n    raise KeyError('x')\n",
    )
    (tmp_path / "content" / "index.md").write_text("[% nope %]\n", encoding="utf-8")
    with pytest.raises(PluginError, match="on_build_error") as exc:
        build(config_path)
    assert _fired(tmp_path) == ["on_build_error"]
    assert isinstance(exc.value.__cause__, KeyError)
    assert isinstance(exc.value.__cause__.__context__, BuildError)


def test_hook_file_that_does_not_load_is_a_plugin_error(tmp_path: Path) -> None:
    """A failure at import time names the file, since no event was running yet."""
    config_path = _hooked_site(tmp_path, "import not_a_real_module\n")
    with pytest.raises(PluginError) as exc:
        build(config_path)
    assert str(exc.value).startswith("hooks/seo.py: import: ModuleNotFoundError: ")


def test_plugin_that_does_not_import_is_a_plugin_error() -> None:
    """The error names the installed plugin and the setting that turns it off."""
    entry_point = importlib.metadata.EntryPoint("acme", "not_a_real_module", "bartleby.plugins")
    with (
        patch("importlib.metadata.entry_points", return_value=[entry_point]),
        pytest.raises(PluginError) as exc,
    ):
        discover_plugins(set())
    assert str(exc.value).startswith("plugin acme (not_a_real_module): import: ")
    assert "set `acme: false` under `plugins` in bartleby.yml" in str(exc.value)


def test_hook_file_that_exits_while_loading_is_a_plugin_error(tmp_path: Path) -> None:
    """``sys.exit`` at a hook file's top level does not end the command in silence."""
    config_path = _hooked_site(tmp_path, "import sys\nsys.exit(0)\n")
    with pytest.raises(PluginError, match=r"^hooks/seo\.py: import: SystemExit: 0"):
        build(config_path)


def test_hook_that_wraps_a_callable_object_is_named(tmp_path: Path) -> None:
    """``functools.wraps`` over an object with ``__call__`` leaves no function to unwrap to."""
    config_path = _hooked_site(
        tmp_path,
        "import functools\n"
        "class Check:\n"
        "    def __call__(self, config):\n"
        "        raise KeyError('x')\n"
        "check = Check()\n"
        "@functools.wraps(check)\n"
        "def on_config(config):\n"
        "    return check(config)\n",
    )
    with pytest.raises(PluginError, match=r"^hooks/seo\.py: on_config: KeyError: 'x'"):
        build(config_path)


def test_unlabeled_failure_fires_the_failure_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A bug in a phase fires both events once and leaves unchanged, with its own traceback."""
    config_path = _hooked_site(tmp_path, _RECORDER)
    bug = RuntimeError("boom")

    def boom(*args: object) -> None:
        raise bug

    monkeypatch.setattr("bartleby.build.render_markdown", boom)
    with pytest.raises(RuntimeError) as exc:
        build(config_path)
    assert exc.value is bug
    assert exc.traceback[-1].name == "boom"
    assert _fired(tmp_path) == ["on_build_error RuntimeError", "on_shutdown"]


@pytest.mark.parametrize(
    ("hook", "nav"),
    [
        ("", "nav: [{A: gone.md}]\n"),
        (
            "from bartleby.config import ConfigError\n"
            "def on_config(config):\n    raise ConfigError('no')\n",
            "",
        ),
    ],
    ids=["nav", "hook"],
)
def test_config_error_after_startup_fires_the_failure_events(
    tmp_path: Path, hook: str, nav: str
) -> None:
    """A labeled error of any type after ``on_startup`` fires both events once."""
    config_path = _hooked_site(tmp_path, _RECORDER + hook)
    config_path.write_text(config_path.read_text(encoding="utf-8") + nav, encoding="utf-8")
    with pytest.raises(ConfigError):
        build(config_path)
    assert _fired(tmp_path) == ["on_build_error ConfigError", "on_shutdown"]


@pytest.mark.parametrize(
    ("command", "argv"),
    [("render", ["render", "index.md"]), ("validate", ["validate"])],
    ids=["render", "validate"],
)
def test_render_and_validate_fire_the_events_through_on_page_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str, argv: list[str]
) -> None:
    """Both fire the events ``lint`` fires, in order, and none that needs a template."""
    handlers = "".join(
        f"def {event}(*args, **kwargs):\n    _record({event!r})\n"
        for event in KNOWN_EVENTS
        if event != "on_startup"
    )
    _hooked_site(
        tmp_path,
        f"{_RECORDER}\ndef on_startup(command):\n    _record('on_startup ' + command)\n{handlers}",
    )
    monkeypatch.chdir(tmp_path)
    main(argv)
    # One content page, so each per-page event fires once.
    assert _fired(tmp_path) == [
        f"on_startup {command}",
        "on_config",
        "on_pre_build",
        "on_files",
        "on_nav",
        "on_env",
        "on_pre_page",
        "on_page_read_source",
        "on_page_markdown",
        "on_page_content",
        "on_shutdown",
    ]


def test_handler_print_goes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    """What a handler prints lands on stderr, so stdout holds only the command's result."""
    collection = PluginCollection()

    def handler(item: str, **_: object) -> None:
        print("hi")

    collection.register("on_config", handler)
    collection.run_event("on_config", "value")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "hi\n"


def test_handler_stdout_write_goes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    """A handler that writes to ``sys.stdout`` directly is redirected as well."""
    collection = PluginCollection()

    def handler(item: str, **_: object) -> None:
        sys.stdout.write("direct\n")

    collection.register("on_config", handler)
    collection.run_event("on_config", "value")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "direct\n"


def test_hook_file_print_at_import_goes_to_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ``hooks/*.py`` file whose top level prints writes to stderr while it loads."""
    hooks_dir = tmp_path / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "loud.py").write_text("print('loading')\n", encoding="utf-8")
    discover_hooks(tmp_path)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "loading\n"


def test_stdout_is_restored_after_a_handler_returns_or_raises() -> None:
    """``sys.stdout`` is the stream it was before the call, on return and on a raise."""
    collection = PluginCollection()
    before = sys.stdout

    def quiet(item: str, **_: object) -> None:
        return None

    def failing(item: str, **_: object) -> None:
        raise ValueError("boom")

    collection.register("on_config", quiet)
    collection.run_event("on_config", "value")
    assert sys.stdout is before

    collection.register("on_pre_build", failing)
    with pytest.raises(PluginError):
        collection.run_event("on_pre_build", "value")
    assert sys.stdout is before


def test_nested_dispatch_restores_stdout_at_the_outer_exit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A handler that dispatches another event stays redirected until it returns itself."""
    collection = PluginCollection()
    before = sys.stdout
    restored_early: list[bool] = []

    def inner(item: str, **_: object) -> None:
        print("inner")

    def outer(item: str, **_: object) -> None:
        collection.run_event("on_pre_build", item)
        restored_early.append(sys.stdout is before)
        print("outer")

    collection.register("on_pre_build", inner)
    collection.register("on_config", outer)
    collection.run_event("on_config", "value")
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "inner\nouter\n")
    assert restored_early == [False]
    assert sys.stdout is before


def _site_with_a_metadata_error(project_dir: Path) -> Path:
    """Give ``project_dir`` a page with an unusable date and a hook that logs ``on_env``."""
    (project_dir / "content" / "blog" / "posts" / "bad.md").write_text(
        "---\ntitle: Bad\ndate: never\n---\nBad.\n", encoding="utf-8"
    )
    hooks_dir = project_dir / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    (hooks_dir / "env.py").write_text(
        "from pathlib import Path\n\n"
        "LOG = Path(__file__).parent.parent / 'env.log'\n\n\n"
        "def on_env(env, config):\n"
        "    with LOG.open('a', encoding='utf-8') as handle:\n"
        "        handle.write('on_env\\n')\n",
        encoding="utf-8",
    )
    return project_dir / "env.log"


def test_failing_build_fires_no_on_env(project: Path) -> None:
    """A build that fails on metadata fires no ``on_env``, as before."""
    log = _site_with_a_metadata_error(project)
    with pytest.raises(BuildError):
        build(project / "bartleby.yml")
    assert not log.exists()


@pytest.mark.parametrize(("env_on_failure", "fired"), [(False, 0), (True, 1)])
def test_render_content_fires_on_env_on_a_metadata_error_only_when_asked(
    project: Path, env_on_failure: bool, fired: int
) -> None:
    """``env_on_failure`` fires ``on_env`` exactly once before the metadata error leaves."""
    from bartleby.build import PagePlacementError

    log = _site_with_a_metadata_error(project)
    with pytest.raises(PagePlacementError) as exc_info:
        render_content(project / "bartleby.yml", command="validate", env_on_failure=env_on_failure)
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert lines == ["on_env"] * fired
    assert (exc_info.value.env is not None) is env_on_failure


def test_overlapping_hooks_on_two_threads_route_each_print(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """While any hook runs every print goes to stderr, whichever hook ends first.

    ``on_serve`` returns on the main thread while a rebuild hook is still running on a
    worker, as in ``serve``: both threads' prints go to stderr until the worker's hook ends,
    and once both end ``sys.stdout`` is the stream it was.
    """
    collection = PluginCollection()
    worker_inside, serve_done = threading.Event(), threading.Event()
    worker = threading.Thread(target=lambda: collection.run_event("on_page_markdown", "md"))

    def serve_handler(item: str, **_: object) -> None:
        print("serve hook")
        worker.start()
        assert worker_inside.wait(timeout=10)

    def page_handler(item: str, **_: object) -> None:
        worker_inside.set()
        assert serve_done.wait(timeout=10)
        print("worker hook")

    collection.register("on_serve", serve_handler)
    collection.register("on_page_markdown", page_handler)
    before = sys.stdout
    collection.run_event("on_serve", "server")
    print("main during the worker hook")
    serve_done.set()
    worker.join(timeout=10)
    print("main after both")
    captured = capsys.readouterr()
    assert captured.out == "main after both\n"
    assert captured.err == "serve hook\nmain during the worker hook\nworker hook\n"
    assert sys.stdout is before


def test_print_from_a_thread_a_hook_starts_goes_to_stderr(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A hook that prints from a thread pool it starts and joins still prints on stderr."""
    collection = PluginCollection()

    def handler(item: str, **_: object) -> None:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda index: print(f"optimized image {index}"), range(2)))

    collection.register("on_post_build", handler)
    collection.run_event("on_post_build", "config")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert sorted(captured.err.splitlines()) == ["optimized image 0", "optimized image 1"]
