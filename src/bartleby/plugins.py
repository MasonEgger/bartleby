# ABOUTME: Plugin system: base classes, hook dispatch, and hooks/ directory discovery.
# Provides BasePlugin (16 hooks), PluginCollection (priority-ordered dispatch), and PluginError.

from __future__ import annotations

import importlib.metadata
import inspect
import sys
import threading
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, TypeVar

from bartleby.errors import format_error

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import TextIO

PLUGIN_ENTRY_POINT_GROUP = "bartleby.plugins"

EventHandler = Callable[..., Any]

KNOWN_EVENTS: tuple[str, ...] = (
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
)


F = TypeVar("F", bound=Callable[..., Any])


def event_priority(priority: int) -> Callable[[F], F]:
    """Decorator that tags a handler with an integer priority (higher runs first)."""

    def decorator(func: F) -> F:
        func.__event_priority__ = priority  # type: ignore[attr-defined]
        return func

    return decorator


class PluginError(Exception):
    """Raised when a plugin's or a hook file's own code fails.

    Message contract: ``<source>: <event>: <Type>: <message> (fix: <hint>)`` (see
    :func:`bartleby.errors.format_error`). The exception the code raised is the
    ``__cause__``, so a traceback of this error shows the hook's own line.

    :ivar message: The type and message of the exception the code raised.
    :ivar source: The hook file, relative to the project when it sits under it, or the
        installed plugin.
    :ivar event: The event being dispatched, or ``import`` when the module did not load.
    :ivar hint: A concrete fix.
    """

    def __init__(self, message: str, *, source: str, event: str, hint: str) -> None:
        super().__init__(message)
        self.message = message
        self.source = source
        self.event = event
        self.hint = hint

    def __str__(self) -> str:
        return format_error(self.message, source=self.source, key_path=self.event, hint=self.hint)


class _StdoutRouter:
    """Points ``sys.stdout`` at stderr when the first hook starts and back after the last.

    The whole process is redirected while any hook runs, so a thread a hook starts prints
    on stderr too. A count, not a stack, decides when ``sys.stdout`` goes back, because
    hooks on two threads can end in either order.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._open = 0
        self._original: TextIO | None = None
        self._redirected: TextIO | None = None

    @contextmanager
    def to_stderr(self) -> Iterator[None]:
        """Send ``sys.stdout`` writes to ``sys.stderr``, as it was when the first block opened."""
        with self._lock:
            if self._open == 0:
                self._original, self._redirected = sys.stdout, sys.stderr
                sys.stdout = sys.stderr
            self._open += 1
        try:
            yield
        finally:
            with self._lock:
                self._open -= 1
                # A stream someone else installed meanwhile is theirs to keep.
                if self._open == 0 and sys.stdout is self._redirected:
                    assert self._original is not None
                    sys.stdout = self._original


_STDOUT_ROUTER = _StdoutRouter()


@contextmanager
def _plugin_errors(
    event: str,
    locate: Callable[[], str],
    *,
    passthrough: tuple[type[Exception], ...] = (),
    hint: str = "correct the hook's code at the line the traceback on stderr shows",
) -> Iterator[None]:
    """Turn any exception plugin code raises inside the block into a :class:`PluginError`.

    That includes ``SystemExit``: a hook's ``sys.exit()`` would otherwise end a build in
    silence, or stop the dev server's rebuild thread. Ctrl+C is left alone.

    What the plugin code prints goes to stderr for the length of the block, so stdout
    holds only the command's result in every output mode. Every thread's ``sys.stdout``
    is redirected while any block is open; ``sys.stderr`` is read when the first one opens.

    :param event: The event being dispatched, or ``import``.
    :param locate: Names the source of the code; called only after a failure.
    :param passthrough: Exception types that leave the block unchanged.
    :param hint: The fix the error suggests.
    :raises PluginError: From the original exception.
    """
    try:
        with _STDOUT_ROUTER.to_stderr():
            yield
    except passthrough:
        raise
    except (Exception, SystemExit) as exc:
        raise PluginError(
            f"{type(exc).__name__}: {exc}", source=locate(), event=event, hint=hint
        ) from exc


class BasePlugin:
    """Internal base class for Bartleby's own feature modules.

    User-facing extensions live in ``hooks/*.py`` and use module-level
    ``on_<event>`` functions, not BasePlugin subclasses. This class is kept
    internal so future Bartleby refactors can group related handlers into
    a single object.
    """

    def on_startup(self, command: str) -> None: ...  # noqa: D401
    def on_shutdown(self) -> None: ...
    def on_config(self, config: object) -> object | None: ...
    def on_pre_build(self, config: object) -> None: ...
    def on_files(self, files: object, config: object) -> object | None: ...
    def on_nav(self, nav: object, config: object) -> object | None: ...
    def on_env(self, env: object, config: object) -> object | None: ...
    def on_pre_page(self, page: object, config: object) -> object | None: ...
    def on_page_read_source(self, page: object, config: object) -> object | None: ...
    def on_page_markdown(
        self, markdown: object, page: object, config: object
    ) -> object | None: ...
    def on_page_content(self, html: object, page: object, config: object) -> object | None: ...
    def on_page_context(self, context: object, page: object, config: object) -> object | None: ...
    def on_post_page(self, output: object, page: object, config: object) -> object | None: ...
    def on_post_build(self, config: object) -> None: ...
    def on_build_error(self, error: object) -> None: ...
    def on_serve(self, server: object, config: object) -> None: ...


class PluginCollection:
    """Holds registered event handlers and dispatches build hooks.

    An exception a handler raises leaves the dispatch as a :class:`PluginError`.

    :ivar events: The handlers of each event, in dispatch order.
    :ivar passthrough: Exception types a handler may raise on purpose; they leave the
        dispatch unchanged.
    :ivar project_dir: The directory a handler's file is named relative to.
    """

    def __init__(self) -> None:
        self.events: dict[str, list[EventHandler]] = {}
        self.passthrough: tuple[type[Exception], ...] = ()
        self.project_dir: Path | None = None

    def register(self, name: str, handler: EventHandler) -> None:
        """Register ``handler`` for event ``name``, ordered by ``@event_priority``."""
        self.events.setdefault(name, []).append(handler)
        # Keep the list ordered by priority (descending) for each registration.
        self.events[name].sort(key=lambda fn: -_priority_of(fn))

    def run_event(self, name: str, item: Any, **kwargs: Any) -> Any:
        """Dispatch an event through its registered handlers in priority order.

        Each handler receives the threaded ``item`` as its first positional
        argument plus ``kwargs``; a non-``None`` return replaces ``item`` for the
        next handler and is returned at the end. ``None`` returns preserve it.
        """
        handlers = self.events.get(name, [])
        current = item
        for handler in handlers:
            result = self._call(name, handler, current, **kwargs)
            if result is not None:
                current = result
        return current

    def run_query(self, name: str, **kwargs: Any) -> Any:
        """Dispatch a query event whose handlers take no threaded value.

        Used for ``on_page_read_source(page, config)``, where each handler is
        offered the chance to produce a value (the page source). Handlers run in
        priority-then-registration order; the first non-``None`` return wins and
        short-circuits the rest. Returns ``None`` when no handler supplies one.
        """
        for handler in self.events.get(name, []):
            result = self._call(name, handler, **kwargs)
            if result is not None:
                return result
        return None

    def run_lifecycle(self, name: str, **kwargs: Any) -> None:
        """Dispatch a no-threaded-value lifecycle event (e.g. ``on_shutdown``).

        Handlers run in the same priority-then-registration order as
        :meth:`run_event` but receive no threaded item, matching the spec
        signature of argument-free lifecycle hooks. Return values are ignored.
        """
        for handler in self.events.get(name, []):
            self._call(name, handler, **kwargs)

    def _call(self, name: str, handler: EventHandler, *args: Any, **kwargs: Any) -> Any:
        """Call one handler of event ``name`` and return its result.

        :raises PluginError: When the handler raises anything but a :attr:`passthrough` type.
        """
        with _plugin_errors(
            name, lambda: self._handler_source(handler), passthrough=self.passthrough
        ):
            return handler(*args, **kwargs)

    def _handler_source(self, handler: EventHandler) -> str:
        """Name the file ``handler`` was written in, or its module when it has no file."""
        # A decorator that uses functools.wraps leaves the hook itself on __wrapped__.
        # When it wraps a callable object, only the handler itself has a file.
        unwrapped = inspect.unwrap(handler)
        function = unwrapped if inspect.isfunction(unwrapped) else handler
        source_file = inspect.getsourcefile(function)
        if source_file is None:
            return str(function.__module__)
        if self.project_dir is None:
            return source_file
        # Not resolve(): a hook file that is a symlink is still the project's own.
        path, project = Path(source_file).absolute(), self.project_dir.absolute()
        return path.relative_to(project).as_posix() if path.is_relative_to(project) else str(path)

    def merge(self, other: PluginCollection) -> None:
        """Fold another PluginCollection's handlers into this one."""
        for name, handlers in other.events.items():
            for handler in handlers:
                self.register(name, handler)


def discover_hooks(project_dir: Path) -> PluginCollection:
    """Glob-load ``project_dir/hooks/*.py`` and register module-level ``on_<event>`` handlers.

    ``hooks/`` is put on ``sys.path`` only for the duration of this call, so a
    hook can import an underscore-prefixed sibling module at its top level
    (import-time resolution, per house style); a hook that defers the sibling
    import to call time will not find it, which is intended.

    :param project_dir: The user's project directory.
    :returns: A PluginCollection populated from the loaded modules. Returns
        an empty collection when ``hooks/`` does not exist.
    :raises PluginError: When a hook file cannot be read or fails while it loads.
    """
    collection = PluginCollection()
    hooks_dir = project_dir / "hooks"
    if not hooks_dir.exists() or not hooks_dir.is_dir():
        return collection

    # Put hooks/ on sys.path so a hook can import an underscore-prefixed sibling
    # helper module (which discovery itself skips) instead of being forced to
    # install shared logic as a separate package. Scoped to the load loop and
    # removed in the finally block so the insertion does not outlive this call.
    hooks_path = str(hooks_dir)
    added_hooks_path = hooks_path not in sys.path
    if added_hooks_path:
        sys.path.insert(0, hooks_path)

    try:
        for path in sorted(hooks_dir.glob("*.py")):
            if path.name.startswith("_"):
                continue
            module = _load_hook_module(path)
            _register_module_handlers(collection, module)
    finally:
        if added_hooks_path:
            sys.path.remove(hooks_path)
    return collection


def _load_hook_module(path: Path) -> ModuleType:
    """Execute a ``hooks/*.py`` file fresh into a new module each call.

    The source is read and compiled directly rather than going through
    ``SourceFileLoader``, whose mtime-keyed bytecode cache would otherwise serve
    a stale version when a hook is edited within the same second the dev server
    last loaded it. Re-reading guarantees an edited hook re-registers on the
    next rebuild.

    :param path: The hook file to load.
    :returns: A fresh module with the file's top-level definitions.
    :raises PluginError: When the file cannot be read, compiled, or run.
    """
    module = ModuleType(f"_bartleby_hook_{path.stem}")
    module.__file__ = str(path)
    with _plugin_errors("import", lambda: f"hooks/{path.name}"):
        source = path.read_text(encoding="utf-8")
        code = compile(source, str(path), "exec")
        exec(code, module.__dict__)  # noqa: S102  # trusted project-local hook code
    return module


def discover_plugins(disabled: set[str]) -> PluginCollection:
    """Discover installed plugin packages via the ``bartleby.plugins`` entry-point group.

    Each entry point names a module; its module-level ``on_<event>`` functions
    are registered exactly like a ``hooks/*.py`` file. Entry points are processed
    in alphabetical name order so installed plugins keep a deterministic relative
    order at equal priority. A name present in ``disabled`` is skipped.

    :param disabled: Plugin (entry-point) names to skip, from the ``plugins:``
        config section's ``<name>: false`` entries.
    :returns: A PluginCollection populated from every enabled entry-point module.
    :raises PluginError: When an entry point's module fails to import.
    """
    collection = PluginCollection()
    entry_points = importlib.metadata.entry_points(group=PLUGIN_ENTRY_POINT_GROUP)
    for entry_point in sorted(entry_points, key=lambda ep: ep.name):
        if entry_point.name in disabled:
            continue
        _register_module_handlers(collection, _load_plugin_module(entry_point))
    return collection


def _load_plugin_module(entry_point: importlib.metadata.EntryPoint) -> ModuleType:
    """Import the module an installed plugin's entry point names.

    :raises PluginError: When the import fails.
    """
    with _plugin_errors(
        "import",
        lambda: f"plugin {entry_point.name} ({entry_point.value})",
        hint=(
            f"reinstall or update the package, or set `{entry_point.name}: false` under "
            "`plugins` in bartleby.yml"
        ),
    ):
        module: ModuleType = entry_point.load()
    return module


def _register_module_handlers(collection: PluginCollection, module: ModuleType) -> None:
    """Register every module-level ``on_<event>`` function in ``module`` onto ``collection``."""
    for attr_name, attr_value in inspect.getmembers(module, inspect.isfunction):
        if attr_name in KNOWN_EVENTS:
            collection.register(attr_name, attr_value)


def _priority_of(handler: EventHandler) -> int:
    """Return the ``__event_priority__`` of ``handler`` or ``0`` when absent."""
    return getattr(handler, "__event_priority__", 0)
