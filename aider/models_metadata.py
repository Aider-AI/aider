"""The models-metadata oracle for the /models listings aider reads.

A listing item may carry ``describedby`` (OCI content descriptors). The descriptor's mediaType says
what it points at: an Arazzo profile or a facts document. This module validates that extension
against the models-metadata grammar and returns warnings. It never raises: a vendor's native members
belong to the vendor, and an unknown key is reported, not rejected.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from aider.models_metadata_grammar import GRAMMAR_TABLE


class _Spec:
    __slots__ = ("types", "values", "nullable")

    def __init__(self) -> None:
        self.types: set[str] = set()
        self.values: list[str] = []
        self.nullable = False


def _parse(table: str) -> dict[str, _Spec]:
    paths: dict[str, _Spec] = {}
    for line in table.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fields = (line.split("\t") + ["", "", "", ""])[:4]
        entry = paths.setdefault(fields[0], _Spec())
        entry.types |= {name for name in fields[1].split("|") if name} or {"any"}
        entry.nullable = entry.nullable or "nullable" in fields[3]
        entry.values += [value for value in fields[2].split(",") if value]
    return paths


PATHS = _parse(GRAMMAR_TABLE)


def _json_type(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def _walk(value: object, doc: str, grammar: str, warnings: list[dict[str, str]]) -> None:
    spec = PATHS.get(grammar)
    if spec is not None:
        if value is None:
            if not spec.nullable:
                warnings.append({"path": doc or "(document)", "message": "null where a value is expected"})
            return
        got = _json_type(value)
        if "any" not in spec.types and got not in spec.types and not (got == "integer" and "number" in spec.types):
            warnings.append({"path": doc, "message": f"expected {' or '.join(sorted(spec.types))}, got {got}"})
            return
        if spec.values and not isinstance(value, (dict, list)) and str(value) not in spec.values:
            warnings.append({"path": doc, "message": f"value {value!r} is not one of {spec.values}"})

    if isinstance(value, list):
        for item in value:
            _walk(item, doc, grammar, warnings)
        return
    if not isinstance(value, dict):
        return
    for key, child in value.items():
        if key.startswith("x-"):
            continue
        doc_child = f"{doc}.{key}" if doc else key
        grammar_child = f"{grammar}.{key}" if grammar else key
        if grammar_child in PATHS:
            _walk(child, doc_child, grammar_child, warnings)
        elif f"{grammar}.*" in PATHS:
            _walk(child, doc_child, f"{grammar}.*", warnings)
        else:
            warnings.append({"path": doc_child, "message": "unknown member (not in models-metadata v0)"})


def warnings_for_describedby(extension: object) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    _walk(extension, "describedby", "describedby", warnings)
    return warnings


def warnings_for_listing(document: object) -> list[dict[str, str]]:
    """Warnings for a /models body: every item's describedby extension, nothing else."""
    if not isinstance(document, Mapping):
        return []
    data = document.get("data")
    items: Iterable[Any] = data if isinstance(data, list) else [document]
    warnings: list[dict[str, str]] = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        describedby = item.get("describedby")
        if describedby is None:
            continue
        try:
            warnings += warnings_for_describedby(describedby)
        except Exception as error:  # a document the walker cannot read is itself a warning
            warnings.append({"path": "describedby", "message": f"not checked: {error}"})
    return warnings


def report(document: object, limit: int = 20) -> list[str]:
    """The warning lines to show a user, deduplicated and capped."""
    lines: list[str] = []
    for warning in warnings_for_listing(document):
        line = f"models-metadata: {warning['path']}: {warning['message']}"
        if line not in lines:
            lines.append(line)
        if len(lines) >= limit:
            break
    return lines
