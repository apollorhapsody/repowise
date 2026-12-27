"""LanguageSpec for haxe."""

from ..spec import LanguageSpec

SPEC = LanguageSpec(
    tag="haxe",
    display_name="Haxe",
    import_support="partial",
    extensions=frozenset({".hx"}),
    grammar_package="tree_sitter_haxe",
    scm_file="haxe.scm",
    heritage_node_types=frozenset({"class_declaration", "interface_declaration"}),
    # Installed from the grammar's repository: there is no release on PyPI.
    entry_point_patterns=("Main.hx",),
    manifest_files=("haxelib.json",),
    builtin_calls=frozenset(
        {"trace", "super", "Std", "Math", "Reflect", "Type", "StringTools", "Lambda", "Sys"}
    ),
    builtin_parents=frozenset({"Dynamic"}),
    color_hex="#DF7900",
)
