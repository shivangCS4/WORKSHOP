"""AST-based knowledge graph compiler inspired by understand-anything."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _cyclomatic_complexity(node: ast.AST) -> int:
    """Compute a deterministic cyclomatic complexity score for an AST subtree."""
    score = 1
    branch_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith)
    for child in ast.walk(node):
        if isinstance(child, branch_nodes):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += max(0, len(child.values) - 1)
    return score


def _collect_call_names(node: ast.AST) -> set[str]:
    """Extract simple function/method call names inside an AST node."""
    calls: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name):
                calls.add(child.func.id)
            elif isinstance(child.func, ast.Attribute):
                calls.add(child.func.attr)
    return calls


def _module_name(source_dir: Path, file_path: Path) -> str:
    """Convert a Python file path into its dotted module name."""
    rel = file_path.relative_to(source_dir).with_suffix("")
    parts = [source_dir.name, *rel.parts]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def build_knowledge_graph(
    source_dir: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Parse Python AST under ``source_dir`` into nodes and edges saved as code_graph.json."""
    src_root = (source_dir or REPO_ROOT / "sample_shop_app").resolve()
    out_file = (output_path or REPO_ROOT / "analytics" / "code_graph.json").resolve()

    py_files = sorted(p for p in src_root.rglob("*.py") if "__pycache__" not in p.parts)
    mod_paths = {_module_name(src_root, p): p for p in py_files}
    known_modules = set(mod_paths.keys())

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    symbol_index: dict[str, list[str]] = {}
    parsed_units: list[tuple[str, str, ast.AST, bool]] = []

    for mod_name in sorted(mod_paths.keys()):
        file_path = mod_paths[mod_name]
        rel_path = file_path.relative_to(src_root.parent).as_posix()
        text = file_path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(file_path))
        is_test_mod = "tests" in file_path.parts or file_path.name.startswith("test_")

        nodes.append(
            {
                "id": mod_name,
                "type": "test_module" if is_test_mod else "module",
                "name": mod_name.split(".")[-1],
                "file": rel_path,
                "lineno": 1,
                "loc": len(text.splitlines()),
                "complexity": _cyclomatic_complexity(tree),
                "docstring": (ast.get_docstring(tree) or "").splitlines()[0] if ast.get_docstring(tree) else "",
            }
        )

        # Import edges
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                target_mod = node.module
                if target_mod in known_modules and target_mod != mod_name:
                    edges.append({"source": mod_name, "target": target_mod, "type": "imports"})
                for alias in node.names:
                    sub_mod = f"{target_mod}.{alias.name}"
                    if sub_mod in known_modules and sub_mod != mod_name:
                        edges.append({"source": mod_name, "target": sub_mod, "type": "imports"})

        for stmt in tree.body:
            if isinstance(stmt, ast.ClassDef):
                cls_id = f"{mod_name}.{stmt.name}"
                nodes.append(
                    {
                        "id": cls_id,
                        "type": "class",
                        "name": stmt.name,
                        "file": rel_path,
                        "lineno": stmt.lineno,
                        "complexity": _cyclomatic_complexity(stmt),
                        "docstring": (ast.get_docstring(stmt) or "").splitlines()[0] if ast.get_docstring(stmt) else "",
                    }
                )
                edges.append({"source": mod_name, "target": cls_id, "type": "defines"})
                symbol_index.setdefault(stmt.name, []).append(cls_id)

                for item in stmt.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        m_id = f"{cls_id}.{item.name}"
                        nodes.append(
                            {
                                "id": m_id,
                                "type": "method",
                                "name": item.name,
                                "file": rel_path,
                                "lineno": item.lineno,
                                "complexity": _cyclomatic_complexity(item),
                                "docstring": (ast.get_docstring(item) or "").splitlines()[0] if ast.get_docstring(item) else "",
                            }
                        )
                        edges.append({"source": cls_id, "target": m_id, "type": "defines"})
                        symbol_index.setdefault(item.name, []).append(m_id)
                        parsed_units.append((m_id, mod_name, item, is_test_mod))

            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_id = f"{mod_name}.{stmt.name}"
                fn_type = "test" if (is_test_mod and stmt.name.startswith("test_")) else "function"
                nodes.append(
                    {
                        "id": fn_id,
                        "type": fn_type,
                        "name": stmt.name,
                        "file": rel_path,
                        "lineno": stmt.lineno,
                        "complexity": _cyclomatic_complexity(stmt),
                        "docstring": (ast.get_docstring(stmt) or "").splitlines()[0] if ast.get_docstring(stmt) else "",
                    }
                )
                edges.append({"source": mod_name, "target": fn_id, "type": "defines"})
                symbol_index.setdefault(stmt.name, []).append(fn_id)
                parsed_units.append((fn_id, mod_name, stmt, is_test_mod))

    # Call and Test edges
    for unit_id, owner_mod, ast_node, is_test_mod in parsed_units:
        for call_name in sorted(_collect_call_names(ast_node)):
            targets = symbol_index.get(call_name, [])
            for target_id in targets:
                if target_id == unit_id:
                    continue
                edge_type = "tests" if is_test_mod else "calls"
                edges.append({"source": unit_id, "target": target_id, "type": edge_type})

    # Deduplicate edges deterministically
    graph_edges = [
        {"source": s, "target": t, "type": et}
        for s, t, et in sorted({(e["source"], e["target"], e["type"]) for e in edges})
    ]

    graph = {
        "package": src_root.name,
        "summary": {
            "total_nodes": len(nodes),
            "total_edges": len(graph_edges),
            "modules": sum(1 for n in nodes if n["type"] in {"module", "test_module"}),
            "classes": sum(1 for n in nodes if n["type"] == "class"),
            "functions_and_methods": sum(1 for n in nodes if n["type"] in {"function", "method", "test"}),
            "avg_complexity": round(
                sum(n["complexity"] for n in nodes) / len(nodes), 2
            ) if nodes else 0.0,
        },
        "nodes": nodes,
        "edges": graph_edges,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
    return graph


def main() -> int:
    """CLI entrypoint for building analytics/code_graph.json."""
    parser = argparse.ArgumentParser(description="Compile AST knowledge graph for FORGEBENCH.")
    parser.add_argument("--source", type=Path, default=REPO_ROOT / "sample_shop_app")
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "analytics" / "code_graph.json")
    args = parser.parse_args()

    graph = build_knowledge_graph(source_dir=args.source, output_path=args.output)
    summary = graph["summary"]
    print(
        f"Compiled code graph -> {args.output} "
        f"(nodes={summary['total_nodes']}, edges={summary['total_edges']}, "
        f"avg_complexity={summary['avg_complexity']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
