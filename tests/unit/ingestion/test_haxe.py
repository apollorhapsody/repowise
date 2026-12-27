"""Haxe: symbols, visibility, heritage, imports and implicit package references.

The grammar has no release on PyPI, so these skip where it is not installed.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import networkx as nx
import pytest

pytest.importorskip("tree_sitter_haxe")

from repowise.core.ingestion.languages.haxe_same_package import resolve_haxe_same_package_refs
from repowise.core.ingestion.models import FileInfo, ParsedFile
from repowise.core.ingestion.parser import ASTParser
from repowise.core.ingestion.resolvers.haxe import resolve_haxe_import

SOURCE = """\
package a.b;

import x.Helper as Tool;

class Widget extends x.Module.Base implements Drawable {
    var count:Int;
    function hidden() {}
    public function shown() {
        this.hidden();
        Tool.run();
        new Gadget();
    }
    override function draw() {}
}
private class Secret {}
interface Drawable { function draw():Void; }
enum Colour { Red; Custom(code:Int); }
abstract Id(Int) { public function raw() return this; }
@:publicFields class Open { function f() {} }
"""


def _parse(tmp_path: Path, source: str) -> ParsedFile:
    path = tmp_path / "Widget.hx"
    path.write_text(source)
    info = FileInfo(
        path="a/b/Widget.hx",
        abs_path=str(path),
        language="haxe",
        size_bytes=len(source),
        git_hash="",
        last_modified=datetime.now(),
        is_test=False,
        is_config=False,
        is_api_contract=False,
        is_entry_point=False,
    )
    return ASTParser().parse_file(info, source.encode())


def test_symbols_and_visibility(tmp_path: Path) -> None:
    symbols = {s.name: (s.kind, s.visibility) for s in _parse(tmp_path, SOURCE).symbols}

    assert symbols["Widget"] == ("class", "public")
    assert symbols["hidden"] == ("method", "private")
    assert symbols["shown"] == ("method", "public")
    assert symbols["Secret"] == ("class", "private")
    assert symbols["draw"][1] == "public"
    assert symbols["Red"] == ("constant", "public")
    assert symbols["Custom"] == ("constant", "public")
    assert symbols["Id"] == ("class", "public")
    assert symbols["f"] == ("method", "public")


def test_heritage_takes_the_type_of_a_qualified_name(tmp_path: Path) -> None:
    heritage = {(h.child_name, h.parent_name, h.kind) for h in _parse(tmp_path, SOURCE).heritage}

    assert heritage == {("Widget", "Base", "extends"), ("Widget", "Drawable", "implements")}


def test_calls_carry_their_receiver(tmp_path: Path) -> None:
    calls = {(c.receiver_name, c.target_name) for c in _parse(tmp_path, SOURCE).calls}

    assert {("this", "hidden"), ("Tool", "run"), (None, "Gadget")} <= calls


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("import x.Helper;", "src/x/Helper.hx"),
        ("import x.Helper.Inner;", "src/x/Helper.hx"),
        ("using x.Helper;", "src/x/Helper.hx"),
        ("import haxe.Json;", None),
    ],
)
def test_import_resolves_to_the_module_file(statement: str, expected: str | None) -> None:
    context = SimpleNamespace(path_set={"src/x/Helper.hx", "src/Main.hx"})

    assert resolve_haxe_import(statement, "src/Main.hx", context) == expected


def _links(texts: dict[str, str]) -> set[tuple[str, str]]:
    graph = nx.DiGraph()
    graph.add_nodes_from(texts)
    resolve_haxe_same_package_refs(graph, texts)
    return set(graph.edges())


def test_same_and_parent_packages_need_no_import() -> None:
    texts = {
        "src/a/b/User.hx": "package a.b;\nclass User { var one:Near; var two:Far; }",
        "src/a/b/Near.hx": "package a.b;\nclass Near {}",
        "src/a/Far.hx": "package a;\nclass Far {}",
        "src/c/Near.hx": "package c;\nclass Near {}",
    }

    assert _links(texts) == {
        ("src/a/b/User.hx", "src/a/b/Near.hx"),
        ("src/a/b/User.hx", "src/a/Far.hx"),
    }


def test_the_callers_own_class_path_wins() -> None:
    texts = {
        "src/a/User.hx": "package a;\nclass User extends Thing {}",
        "src/a/Thing.hx": "package a;\nclass Thing {}",
        "test/a/Thing.hx": "package a;\nclass Thing {}",
    }

    assert _links(texts) == {("src/a/User.hx", "src/a/Thing.hx")}


def test_comments_and_explicit_imports_add_nothing() -> None:
    texts = {
        "a/User.hx": 'package a;\nimport b.Thing;\n// Other\nclass User { var x:Thing; var u="//"; }',
        "a/Thing.hx": "package a;\nclass Thing {}",
        "a/Other.hx": "package a;\nclass Other {}",
    }

    assert _links(texts) == set()


def test_interpolated_and_fully_qualified_names_link() -> None:
    texts = {
        "src/Main.hx": "class Main { static function main() { a.b.Tool.run(); } }",
        "src/a/b/Tool.hx": "package a.b;\nclass Tool { function f() return '${Text.of()}'; }",
        "src/a/b/Text.hx": "package a.b;\nclass Text {}",
    }

    assert _links(texts) == {
        ("src/Main.hx", "src/a/b/Tool.hx"),
        ("src/a/b/Tool.hx", "src/a/b/Text.hx"),
    }


def test_a_file_with_a_static_main_is_an_entry_point() -> None:
    texts = {"tool/Probe.hx": "class Probe { static public function main() {} }"}
    graph = nx.DiGraph()
    graph.add_nodes_from(texts)

    resolve_haxe_same_package_refs(graph, texts)

    assert graph.nodes["tool/Probe.hx"]["is_entry_point"] is True


def test_import_hx_applies_to_its_folder() -> None:
    texts = {
        "src/a/import.hx": "import x.Y;",
        "src/a/b/User.hx": "package a.b;\nclass User {}",
        "src/c/Other.hx": "package c;\nclass Other {}",
    }

    assert _links(texts) == {("src/a/b/User.hx", "src/a/import.hx")}
