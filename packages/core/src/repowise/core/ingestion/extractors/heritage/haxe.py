"""Haxe heritage."""

from ...models import HeritageRelation


def _extract_haxe_heritage(def_node, name, line, src, out):
    interface_kind = "extends" if def_node.type == "interface_declaration" else "implements"
    for field, kind in (("super_class_name", "extends"), ("interface_name", interface_kind)):
        for n in def_node.children_by_field_name(field):
            # A qualified name is several nodes; the type is the last one.
            following = n.next_sibling
            if n.type == "type_name" and (following is None or following.type != "."):
                out.append(
                    HeritageRelation(
                        child_name=name, parent_name=n.text.decode(), kind=kind, line=line
                    )
                )
