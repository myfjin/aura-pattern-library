#!/usr/bin/env python3
"""unrecorded_methods — write the table of class methods that the checks in checks/ do not record.

    python tools/unrecorded_methods.py

A check records calls to top-level functions only, never to class methods. This tool reads the
pattern of every check under checks/ and rewrites the generated part of checks/README.md (between
the two marker lines) with the methods those patterns define. The rest of the file is kept.

Run it after a check is added or removed and after a checked pattern is edited. library_verify.py
is RED while the table differs from what this tool writes. checks/README.md is a signed file, so
re-sign checks/ after a change.

Patterns are parsed with `ast`, never imported or run. The output depends only on the tree: same
files, same bytes, on every supported Python. Anything that cannot be read is an error (rc 1 and
nothing written), never a missing row.
"""
from __future__ import annotations

import argparse
import ast
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = "checks/README.md"
CHECK_SUFFIX = ".check.json"
BEGIN = "<!-- BEGIN GENERATED TABLE: written by tools/unrecorded_methods.py, do not edit by hand -->"
END = "<!-- END GENERATED TABLE -->"


class TableError(ValueError):
    """The table cannot be generated, or checks/README.md has no single place for it."""


def is_special(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def base_name(node: ast.expr) -> str:
    """A base class as written, for plain and dotted names; anything else is shortened to '...'."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{base_name(node.value)}.{node.attr}"
    if isinstance(node, ast.Subscript):
        return f"{base_name(node.value)}[...]"
    return "..."


def class_methods(source: bytes) -> list:
    """[(class as written, [method names])] for the top-level classes, in source order."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")             # a pattern's SyntaxWarning is not this tool's output
        tree = ast.parse(source)
    out = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = ", ".join(base_name(b) for b in node.bases)
            names = [m.name for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            out.append((f"{node.name}({bases})" if bases else node.name, names))
    return out


def cell(classes: list, special: bool) -> str:
    """One table cell: the special or the ordinary methods of each class that has any."""
    parts = []
    for name, methods in classes:
        chosen = [m for m in methods if is_special(m) == special]
        if chosen:
            parts.append(f"`{name}`: " + ", ".join(f"`{m}`" for m in chosen))
    unique = list(dict.fromkeys(parts))             # a class can be defined twice in one file
    return "; ".join(p + (f" (defined {parts.count(p)} times)" if parts.count(p) > 1 else "")
                     for p in unique) or "none"


def table(root: Path) -> str:
    """The generated text for the checks in this tree, without the marker lines."""
    croot = root / "checks"
    rels = sorted(p.relative_to(croot).as_posix() for p in croot.rglob("*" + CHECK_SUFFIX)
                  if "__pycache__" not in p.parts)
    rows, n_ordinary, n_with_ordinary = [], 0, 0
    for rel in rels:
        pattern = rel[:-len(CHECK_SUFFIX)] + ".py"
        try:
            classes = class_methods((root / pattern).read_bytes())
        except (OSError, SyntaxError, ValueError) as e:
            raise TableError(f"cannot read the pattern of checks/{rel} as Python: {pattern} "
                             f"({type(e).__name__})") from e
        methods = [m for _, names in classes for m in names]
        if not methods:
            continue
        ordinary = sum(not is_special(m) for m in methods)
        n_ordinary += ordinary
        n_with_ordinary += ordinary > 0
        rows.append(f"| [`{pattern}`]({rel}) | {cell(classes, False)} | {cell(classes, True)} |")
    return "\n".join([
        "These methods are defined in the top-level classes of the checked patterns. No check records a",
        "call to any of them, so a check can pass an implementation in which one of them is wrong. A method",
        "can still run during a replay, when a function that the check does call uses it; the table does",
        "not show which methods do.",
        "",
        "Special methods have names like `__init__`; every other method is listed as ordinary. Where the",
        "only entry is the `__init__` of an error class, such as `AuraInputError(ValueError)`, the unrecorded",
        "method is the one that builds that error. Inherited methods and methods added by a decorator",
        "are not listed. A check that is not in the table has a pattern that defines no such methods.",
        "",
        f"- Checks: {len(rels)}",
        f"- Checks whose pattern defines class methods: {len(rows)}",
        f"- Of those, checks whose pattern defines ordinary methods: {n_with_ordinary} "
        f"(ordinary methods in total: {n_ordinary})",
        "",
        "| Pattern (links to its check) | Ordinary methods, not recorded | Special methods, not recorded |",
        "|---|---|---|",
        *rows,
    ]) + "\n"


def updated(text: str, root: Path) -> str:
    """The README text with its generated part replaced by the table for this tree."""
    lines = text.split("\n")
    if lines.count(BEGIN) != 1 or lines.count(END) != 1 or lines.index(BEGIN) > lines.index(END):
        raise TableError(f"{README} must have the two marker lines of the generated table once each, in order")
    head, tail = lines[:lines.index(BEGIN) + 1], lines[lines.index(END):]
    return "\n".join(head) + "\n\n" + table(root) + "\n" + "\n".join(tail)


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args(argv)
    path = ROOT / README
    try:
        old = path.read_bytes()
        new = updated(old.decode("utf-8"), ROOT).encode("utf-8")
    except (OSError, ValueError) as e:
        print(f"ERROR — nothing was written: {e}")
        return 1
    if new == old:
        print(f"{README}: the table is up to date")
        return 0
    path.write_bytes(new)
    print(f"{README}: the table was rewritten; now re-sign checks/ and run library_verify.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
