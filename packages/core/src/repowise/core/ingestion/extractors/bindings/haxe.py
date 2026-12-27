"""Haxe import bindings."""

import re

from ...models import NamedBinding


def extract_haxe_bindings(stmt_node, src):
    m = re.match(
        r"\s*(?:import|using)\s+([\w.]+)(?:\s+(?:as|in)\s+(\w+))?",
        stmt_node.text.decode("utf-8", "replace"),
    )
    if not m or m.group(1).endswith("."):
        return [], []
    name = m.group(1).rsplit(".", 1)[-1]
    local = m.group(2) or name
    return [local], [NamedBinding(local_name=local, exported_name=name, source_file=None)]
