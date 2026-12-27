"""Haxe references that no import statement names.

A Haxe module sees the other modules of its own package, and of every package
above it, without an import. Only a module's main type, the one named like the
file, is visible that way. Any module can also be named by its full path. An ``import.hx`` file applies its imports to every
module in its folder and below.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..cohesion import SAME_PACKAGE_HINT
from .scope_scan import FileScope, ScopeTier, add_hint_edges, emit_scope_edges

if TYPE_CHECKING:
    import networkx as nx

_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_IMPORT_RE = re.compile(r"^\s*import\s+[\w.]+?(?:\s+(?:as|in)\s+(\w+))?\s*;", re.MULTILINE)
_IMPORTED_NAME_RE = re.compile(r"^\s*import\s+(?:\w+\.)*(\w+)\s*;", re.MULTILINE)
_COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
# Skips strings, so that a "//" inside one is not taken for a comment.
_COMMENT_OR_STRING_RE = re.compile(
    rf"(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')|{_COMMENT_RE.pattern}", re.DOTALL
)

# ``a.b.Module``, written out instead of imported: lower-case packages, then the module.
_QUALIFIED_RE = re.compile(r"(?<![\w.])((?:[a-z_]\w*\.)+)([A-Z]\w*)")
_STATIC_MAIN_RE = re.compile(r"\bstatic\s+(?:public\s+|private\s+)?function\s+main\s*\(")

_IMPORT_HX = "import.hx"


@dataclass(frozen=True, slots=True)
class _Module:
    package: tuple[str, ...]
    #: The class-path folder the package path starts from.
    root: str


def _without_comments(text: str) -> str:
    return _COMMENT_OR_STRING_RE.sub(lambda match: match.group(1) or " ", text)


def _module_of(path: str, text: str) -> _Module:
    declared = _PACKAGE_RE.search(text)
    # Every segment is kept: this is a package path, not a type name.
    package = tuple(declared.group(1).split(".")) if declared else ()
    folder = path.rpartition("/")[0]
    tail = "/".join(package)
    if tail and (folder == tail or folder.endswith("/" + tail)):
        folder = folder[: -len(tail)].rstrip("/")
    return _Module(package=package, root=folder)


def _shadowed_names(text: str) -> frozenset[str]:
    """Names an explicit import binds, which hide a module of the same name."""
    aliases = (name for name in _IMPORT_RE.findall(text) if name)
    return frozenset(aliases) | frozenset(_IMPORTED_NAME_RE.findall(text))


def _nearest(declaring: list[str], modules: dict[str, _Module], root: str) -> tuple[str, ...]:
    """The candidates on the caller's own class path, when that settles it."""
    own = [path for path in declaring if modules[path].root == root]
    return tuple(own or declaring)


def _link_qualified(
    graph: nx.DiGraph,
    path: str,
    text: str,
    modules: dict[str, _Module],
    index: dict[tuple[tuple[str, ...], str], list[str]],
) -> int:
    """Link *path* to the modules it names by their full path."""
    found: dict[str, tuple[list[str], str]] = {}
    for dotted, name in set(_QUALIFIED_RE.findall(text)):
        package = tuple(dotted.rstrip(".").split("."))
        declaring = _nearest(index.get((package, name), []), modules, modules[path].root)
        if len(declaring) == 1 and declaring[0] != path:
            found.setdefault(declaring[0], ([], SAME_PACKAGE_HINT))[0].append(name)
    return add_hint_edges(graph, path, found)


def _mark_programs(graph: nx.DiGraph, code: dict[str, str]) -> None:
    """A file with ``static function main`` is what a build's ``-main`` can start."""
    for path, text in code.items():
        if graph.has_node(path) and _STATIC_MAIN_RE.search(text):
            graph.nodes[path]["is_entry_point"] = True


def _link_import_hx(graph: nx.DiGraph, paths: list[str]) -> int:
    """Link each file to the ``import.hx`` files that apply to it."""
    import_files = [path for path in paths if path.rpartition("/")[2] == _IMPORT_HX]
    count = 0
    for path in paths:
        applying = {
            candidate: ([], SAME_PACKAGE_HINT)
            for candidate in import_files
            if candidate != path and path.startswith(candidate[: -len(_IMPORT_HX)])
        }
        count += add_hint_edges(graph, path, applying)
    return count


def resolve_haxe_same_package_refs(
    graph: nx.DiGraph, texts: dict[str, str], scope: frozenset[str] | None = None
) -> int:
    """Add ``imports`` edges for implicit Haxe references; returns how many.

    *texts* holds every Haxe file, so that the index is complete. *scope*
    limits which of them are scanned.
    """
    code = {path: _without_comments(text) for path, text in texts.items()}
    modules = {path: _module_of(path, text) for path, text in code.items()}
    index: dict[tuple[tuple[str, ...], str], list[str]] = defaultdict(list)
    for path, module in sorted(modules.items()):
        name = path.rpartition("/")[2].removesuffix(".hx")
        index[(module.package, name)].append(path)

    def plan(path: str, text: str) -> FileScope:
        module = modules[path]

        def tier(depth: int) -> ScopeTier:
            package = module.package[:depth]
            return ScopeTier(
                hint=SAME_PACKAGE_HINT,
                lookup=lambda name: _nearest(index.get((package, name), []), modules, module.root),
            )

        # Own package first, then each package above it.
        tiers = tuple(tier(depth) for depth in range(len(module.package), -1, -1))
        return FileScope(tiers=tiers, shadowed=_shadowed_names(text))

    scanned = [path for path in sorted(code) if scope is None or path in scope]
    added = emit_scope_edges(
        graph, ((path, code[path]) for path in scanned), plan, skip_names=frozenset()
    )
    added += sum(_link_qualified(graph, path, code[path], modules, index) for path in scanned)
    _mark_programs(graph, code)
    return added + _link_import_hx(graph, scanned)
