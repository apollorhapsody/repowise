"""Haxe: ``import a.b.Module[.Sub]`` names ``<source root>/a/b/Module.hx``."""

import re
from collections import defaultdict


def _dotted(text):
    m = re.match(r"\s*(?:import|using)\s+([\w.]+)", text)
    return (m.group(1) if m else text).strip(".")


def resolve_haxe_import(module_path, importer_path, ctx):
    idx = getattr(ctx, "_haxe_idx", None)
    if idx is None:
        idx = defaultdict(list)
        for p in sorted(ctx.path_set):
            if p.endswith(".hx"):
                idx[p.rsplit("/", 1)[-1][:-3]].append(p)
        ctx._haxe_idx = idx
    parts = _dotted(module_path).split(".")
    for end in range(len(parts), 0, -1):
        if not parts[end - 1][:1].isupper():
            continue
        tail = "/".join(parts[:end]) + ".hx"
        hits = [p for p in idx.get(parts[end - 1], ()) if p == tail or p.endswith("/" + tail)]
        if hits:
            same = [p for p in hits if p.split("/")[:2] == importer_path.split("/")[:2]]
            return min(same or hits, key=len)
    return None
