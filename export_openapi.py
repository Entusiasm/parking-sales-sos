"""Экспорт спецификации в openapi.yaml (версия 3.0.2, как требует ЛР1): python export_openapi.py"""
import yaml
from app.main import app


def to_30(node):
    """FastAPI формирует 3.1; приводим конструкции к 3.0 (nullable вместо type: 'null')."""
    if isinstance(node, dict):
        for key in ("anyOf", "oneOf"):
            alts = node.get(key)
            if alts and any(a == {"type": "null"} for a in alts):
                rest = [a for a in alts if a != {"type": "null"}]
                del node[key]
                node["nullable"] = True
                if len(rest) == 1:
                    node.update(rest[0])
                else:
                    node[key] = rest
        for k in ("exclusiveMinimum", "exclusiveMaximum"):   # 3.1: число -> 3.0: boolean + minimum/maximum
            if isinstance(node.get(k), (int, float)) and not isinstance(node.get(k), bool):
                node["minimum" if k == "exclusiveMinimum" else "maximum"] = node[k]
                node[k] = True
        if "$ref" in node and len(node) > 1:                 # 3.0: соседи $ref игнорируются -> allOf
            ref = node.pop("$ref")
            node["allOf"] = [{"$ref": ref}]
        for k in list(node):
            if k in ("examples",) and isinstance(node[k], list):   # 3.0: example вместо examples[]
                node["example"] = node.pop(k)[0]
            else:
                to_30(node[k])
    elif isinstance(node, list):
        for x in node:
            to_30(x)
    return node


spec = app.openapi()
spec["openapi"] = "3.0.2"
to_30(spec)
with open("openapi.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(spec, f, allow_unicode=True, sort_keys=False)
