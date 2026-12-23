"""Check a Graphify code graph against calls that really happen.

Runs a driver script, records every function-to-function call inside one
package, builds Graphify's graph for that package, and asks Graphify's own
``affected`` walk about each function that was called: does the answer include
the functions that were on the stack when it ran?

    python runtime_check.py examples/shop examples/drive_shop.py
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from graphify.affected import affected_nodes
from graphify.build import build_from_json
from graphify.extract import collect_files, extract

Function = tuple[str, int]  # (path relative to the package's parent, line of `def`)
MAX_DEPTH = 50


def function_names(package: Path) -> dict[Function, str]:
    """Every function in the package. Keys use the line of ``def``, not of a decorator."""
    names: dict[Function, str] = {}

    def visit(node: ast.AST, path: str, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = prefix
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                inner = f"{prefix}{child.name}."
                if not isinstance(child, ast.ClassDef):
                    names[(path, child.lineno)] = f"{Path(path).stem}.{prefix}{child.name}"
            visit(child, path, inner)

    for file in sorted(package.rglob("*.py")):
        visit(ast.parse(file.read_text(encoding="utf-8")), file.relative_to(package.parent).as_posix(), "")
    return names


def _first_lines(package: Path) -> dict[Function, Function]:
    """Code objects start at the first decorator; map that line back to ``def``."""
    out = {}
    for file in package.rglob("*.py"):
        path = file.relative_to(package.parent).as_posix()
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                out[(path, first)] = (path, node.lineno)
    return out


def record(package: Path, driver: Path) -> tuple[dict[Function, set[Function]], set[tuple[Function, Function]]]:
    """Run the driver. For each function called, return everything above it on
    the stack, and separately the pairs (caller, callee) that are adjacent."""
    starts = _first_lines(package)
    closures = _closures(package)
    direct: set[tuple[Function, Function]] = set()
    root = package.parent.resolve()
    above: dict[Function, set[Function]] = defaultdict(set)
    paths: dict[str, str | None] = {}

    def locate(frame) -> Function | None:
        name = frame.f_code.co_filename
        if name not in paths:
            with contextlib.suppress(ValueError, OSError):
                paths[name] = Path(name).resolve().relative_to(root).as_posix()
            paths.setdefault(name, None)
        return starts.get((paths[name], frame.f_code.co_firstlineno)) if paths[name] else None

    def profile(frame, event, _arg) -> None:
        if event != "call" or (callee := locate(frame)) is None:
            return
        callers, nearest = above[callee], True
        while (frame := frame.f_back) is not None:
            # A decorator's wrapper sits above everything it wraps. Counting it
            # would inflate the misses, so closures are not counted as callers.
            if (caller := locate(frame)) is None or caller in closures:
                continue
            if nearest and caller != callee:
                direct.add((caller, callee))
            nearest = False
            if caller != callee:
                callers.add(caller)

    sys.path.insert(0, str(package.parent.resolve()))
    # Import a fresh copy so import-time state (registries) is rebuilt under the recorder.
    for name in [m for m in sys.modules if m.split(".")[0] == package.name]:
        del sys.modules[name]
    spec = importlib.util.spec_from_file_location("driver", driver)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.setprofile(profile)
    try:
        module.main()
    finally:
        sys.setprofile(None)
        sys.path.pop(0)
    return above, direct


def build_graph(package: Path):
    root = package.parent.resolve()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        data = extract(collect_files(package.resolve()), root=root, cache_root=root)
        graph = build_from_json(data, directed=True)
    nodes: dict[Function, str] = {}
    for node, attrs in graph.nodes(data=True):
        file, line = attrs.get("source_file"), str(attrs.get("source_location", ""))
        if file and line.startswith("L") and line[1:].isdigit():
            label = str(attrs.get("label", ""))
            if label.endswith(")"):  # functions and methods, not files or classes
                nodes[(Path(file).as_posix(), int(line[1:]))] = node
    return graph, nodes


@dataclass
class Report:
    pairs: int = 0
    found: int = 0
    unmapped: list[str] = field(default_factory=list)
    missed: dict[str, list[str]] = field(default_factory=dict)
    links: int = 0  # adjacent caller/callee pairs seen at run time
    missing_links: dict[str, list[str]] = field(default_factory=dict)


def _closures(package: Path) -> set[Function]:
    """Functions defined inside other functions, such as a decorator's wrapper."""
    found: set[Function] = set()
    for file in package.rglob("*.py"):
        path = file.relative_to(package.parent).as_posix()
        for outer in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(outer, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found |= {(path, n.lineno) for n in ast.walk(outer) if n is not outer and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return found


def compare(package: Path, driver: Path) -> Report:
    """Work on a copy: Graphify skips folders like site-packages and writes a cache."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp).resolve() / package.resolve().name
        shutil.copytree(package, copy, ignore=shutil.ignore_patterns("__pycache__", "graphify-out"))
        return _compare(copy, driver)


def _compare(package: Path, driver: Path) -> Report:
    names = function_names(package)
    above, direct = record(package, driver)
    graph, nodes = build_graph(package)
    report = Report()
    for callee in sorted(above):
        if callee not in nodes:
            report.unmapped.append(names[callee])
            continue
        hits = _affected(graph, nodes[callee], names[callee], MAX_DEPTH)
        for caller in sorted(above[callee]):
            if caller not in nodes:
                continue
            report.pairs += 1
            if nodes[caller] in hits:
                report.found += 1
            else:
                report.missed.setdefault(names[callee], []).append(names[caller])
    kinds = _kinds(package)
    for caller, callee in sorted(direct):
        if caller in nodes and callee in nodes:
            report.links += 1
            # Conservative: a link only counts as missing when no route exists at all.
            if nodes[caller] not in _affected(graph, nodes[callee], names[callee], MAX_DEPTH):
                report.missing_links.setdefault(kinds.get(callee, "other call"), []).append(f"{names[caller]} -> {names[callee]}")
    return report


def _affected(graph, node: str, name: str, depth: int) -> set[str]:
    hits = {hit.node_id for hit in affected_nodes(graph, node, depth=depth)}
    if name.endswith(".__init__"):
        # A constructor call is an edge to the class, so ask about the class too.
        for owner, _, data in graph.in_edges(node, data=True):
            if data.get("relation") == "method":
                hits |= {hit.node_id for hit in affected_nodes(graph, owner, depth=depth)}
    return hits


def _kinds(package: Path) -> dict[Function, str]:
    """How the called function is normally reached, when that is not a plain call."""
    kinds = {}
    for file in package.rglob("*.py"):
        path = file.relative_to(package.parent).as_posix()
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                decorators = {d.attr if isinstance(d, ast.Attribute) else getattr(d, "id", "") for d in node.decorator_list}
                if decorators & {"property", "cached_property"}:
                    kinds[(path, node.lineno)] = "property read"
                elif node.name.startswith("__") and node.name.endswith("__") and node.name != "__init__":
                    kinds[(path, node.lineno)] = "operator or built-in"
    return kinds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path, help="folder of the package to check")
    parser.add_argument("driver", type=Path, help="script with a main() that exercises it")
    parser.add_argument("--all", action="store_true", help="list every miss")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = compare(args.package, args.driver)
    if args.json:
        print(json.dumps(report.__dict__, indent=2))
        return 0
    share = 100 * report.found / report.pairs if report.pairs else 0.0
    print(f"{report.found} of {report.pairs} observed dependencies are in Graphify's affected answer ({share:.1f}%)")
    if report.unmapped:
        print("no graph node for: " + ", ".join(report.unmapped))
    missing = sum(map(len, report.missing_links.values()))
    print(f"{missing} of {report.links} direct links are missing, which explains the rest:")
    for kind, links in sorted(report.missing_links.items(), key=lambda item: -len(item[1])):
        print(f"  {kind}: {len(links)}")
        for link in links if args.all else links[:6]:
            print(f"    {link}")
    if args.all:
        for callee, callers in report.missed.items():
            print(f"  change {callee}: not told about {', '.join(callers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
