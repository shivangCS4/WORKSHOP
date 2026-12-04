"""Deterministic AST-to-Markdown wiki compiler for FORGEBENCH."""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TOKEN_BUDGET = 4000


@dataclass(frozen=True)
class FunctionSpec:
    """Extracted metadata for a Python function or method."""

    name: str
    params: list[str]
    returns: str | None
    docstring: str | None
    lineno: int
    is_async: bool = False

    def signature(self) -> str:
        """Format the function signature for Markdown rendering."""
        prefix = "async def " if self.is_async else "def "
        ret = f" -> {self.returns}" if self.returns else ""
        return f"{prefix}{self.name}({', '.join(self.params)}){ret}"


@dataclass(frozen=True)
class ClassSpec:
    """Extracted metadata for a Python class and its methods."""

    name: str
    bases: list[str]
    docstring: str | None
    methods: list[FunctionSpec]
    lineno: int


@dataclass
class ModuleSpec:
    """Extracted AST representation of a single Python source module."""

    module_name: str
    rel_path: str
    docstring: str | None
    loc: int
    internal_imports: list[str] = field(default_factory=list)
    external_imports: list[str] = field(default_factory=list)
    classes: list[ClassSpec] = field(default_factory=list)
    functions: list[FunctionSpec] = field(default_factory=list)


def _unparse_node(node: ast.AST | None) -> str | None:
    """Safely unparse an AST annotation or expression node."""
    if node is None:
        return None
    return ast.unparse(node)


def _format_arg(arg: ast.arg, default: ast.expr | None = None) -> str:
    """Format an AST function argument with optional type annotation and default."""
    text = arg.arg
    if arg.annotation is not None:
        text += f": {ast.unparse(arg.annotation)}"
    if default is not None:
        text += f" = {ast.unparse(default)}"
    return text


def _extract_params(args: ast.arguments) -> list[str]:
    """Extract ordered parameter strings from an AST arguments node."""
    params: list[str] = []
    positional = list(args.posonlyargs) + list(args.args)
    num_pos = len(positional)
    num_defaults = len(args.defaults)
    default_offset = num_pos - num_defaults

    for idx, arg in enumerate(positional):
        default = args.defaults[idx - default_offset] if idx >= default_offset else None
        params.append(_format_arg(arg, default))
        if args.posonlyargs and idx == len(args.posonlyargs) - 1:
            params.append("/")

    if args.vararg is not None:
        params.append("*" + _format_arg(args.vararg))
    elif args.kwonlyargs:
        params.append("*")

    for kwarg, kwdefault in zip(args.kwonlyargs, args.kw_defaults):
        params.append(_format_arg(kwarg, kwdefault))

    if args.kwarg is not None:
        params.append("**" + _format_arg(args.kwarg))

    return params


def _extract_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> FunctionSpec:
    """Build a FunctionSpec from a FunctionDef or AsyncFunctionDef AST node."""
    return FunctionSpec(
        name=node.name,
        params=_extract_params(node.args),
        returns=_unparse_node(node.returns),
        docstring=ast.get_docstring(node),
        lineno=node.lineno,
        is_async=isinstance(node, ast.AsyncFunctionDef),
    )


def _path_to_module_name(source_dir: Path, file_path: Path) -> str:
    """Convert a Python file path into its dotted module name."""
    package_name = source_dir.name
    rel = file_path.relative_to(source_dir)
    parts = [package_name, *rel.with_suffix("").parts]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _resolve_relative_import(current_module: str, is_init: bool, level: int, target: str | None) -> str:
    """Resolve a relative Python import into an absolute dotted module path."""
    parts = current_module.split(".")
    base_parts = parts if is_init else parts[:-1]
    trim = max(0, level - 1)
    prefix = base_parts[: len(base_parts) - trim] if trim <= len(base_parts) else []
    if target:
        return ".".join([*prefix, target])
    return ".".join(prefix)


def _extract_imports(
    tree: ast.Module,
    module_name: str,
    is_init: bool,
    root_package: str,
    known_modules: set[str],
) -> tuple[list[str], list[str]]:
    """Collect sorted internal and external import dependencies from an AST module."""
    internal: set[str] = set()
    external: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if name == root_package or name.startswith(f"{root_package}."):
                    internal.add(name)
                else:
                    external.add(name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                resolved = _resolve_relative_import(module_name, is_init, node.level, node.module)
                if resolved:
                    internal.add(resolved)
                continue
            if not node.module:
                continue
            mod = node.module
            if mod == root_package or mod.startswith(f"{root_package}."):
                matched = False
                for alias in node.names:
                    candidate = f"{mod}.{alias.name}"
                    if candidate in known_modules:
                        internal.add(candidate)
                        matched = True
                if not matched or mod in known_modules:
                    internal.add(mod)
            else:
                external.add(mod.split(".")[0])

    internal.discard(module_name)
    return sorted(internal), sorted(external)


def parse_repository(source_dir: Path) -> list[ModuleSpec]:
    """Parse all Python modules under ``source_dir`` deterministically using ``ast``."""
    py_files = sorted(
        p for p in source_dir.rglob("*.py") if "__pycache__" not in p.parts
    )
    root_package = source_dir.name
    file_map = {
        _path_to_module_name(source_dir, path): path for path in py_files
    }
    known_modules = set(file_map.keys())
    modules: list[ModuleSpec] = []

    for mod_name in sorted(file_map.keys()):
        file_path = file_map[mod_name]
        source_text = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source_text, filename=str(file_path))
        is_init = file_path.name == "__init__.py"
        internal_imports, external_imports = _extract_imports(
            tree=tree,
            module_name=mod_name,
            is_init=is_init,
            root_package=root_package,
            known_modules=known_modules,
        )

        classes: list[ClassSpec] = []
        functions: list[FunctionSpec] = []
        for stmt in tree.body:
            if isinstance(stmt, ast.ClassDef):
                methods = [
                    _extract_function(item)
                    for item in stmt.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                classes.append(
                    ClassSpec(
                        name=stmt.name,
                        bases=[ast.unparse(base) for base in stmt.bases],
                        docstring=ast.get_docstring(stmt),
                        methods=methods,
                        lineno=stmt.lineno,
                    )
                )
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(_extract_function(stmt))

        modules.append(
            ModuleSpec(
                module_name=mod_name,
                rel_path=file_path.relative_to(source_dir.parent).as_posix(),
                docstring=ast.get_docstring(tree),
                loc=len(source_text.splitlines()),
                internal_imports=internal_imports,
                external_imports=external_imports,
                classes=classes,
                functions=functions,
            )
        )

    return modules


def _first_line(text: str | None) -> str:
    """Return the first non-empty line of a docstring or a fallback marker."""
    if not text:
        return "_No docstring._"
    for line in text.strip().splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return "_No docstring._"


def _estimate_tokens(text: str) -> int:
    """Estimate LLM token count deterministically using ~4 characters per token."""
    if not text:
        return 0
    return (len(text) + 3) // 4


def _render_overview(source_name: str, modules: list[ModuleSpec]) -> str:
    """Compile wiki/OVERVIEW.md from parsed module specifications."""
    total_classes = sum(len(m.classes) for m in modules)
    total_methods = sum(len(c.methods) for m in modules for c in m.classes)
    total_functions = sum(len(m.functions) for m in modules)
    total_edges = sum(len(m.internal_imports) for m in modules)
    total_loc = sum(m.loc for m in modules)

    lines = [
        f"# {source_name} — Wiki Overview",
        "",
        "Deterministically compiled via Python `ast` by `core/wiki_compiler.py`.",
        "",
        "## Codebase Metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Python Modules | {len(modules)} |",
        f"| Classes | {total_classes} |",
        f"| Top-Level Functions | {total_functions} |",
        f"| Class Methods | {total_methods} |",
        f"| Internal Dependency Edges | {total_edges} |",
        f"| Total Lines of Code | {total_loc} |",
        "",
        "## Module Inventory",
        "",
        "| Module | File | Classes | Functions | Purpose |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for mod in modules:
        lines.append(
            f"| `{mod.module_name}` | `{mod.rel_path}` | "
            f"{len(mod.classes)} | {len(mod.functions)} | {_first_line(mod.docstring)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_modules(modules: list[ModuleSpec]) -> str:
    """Compile wiki/MODULES.md with full class, method, and function signatures."""
    lines = [
        "# Module & API Reference",
        "",
        "Extracted deterministically from AST definitions (no LLM inference).",
        "",
    ]
    for mod in modules:
        lines.extend(
            [
                f"## `{mod.module_name}`",
                "",
                f"- **File:** `{mod.rel_path}` ({mod.loc} LOC)",
                f"- **Docstring:** {_first_line(mod.docstring)}",
                f"- **Internal Imports:** {', '.join(f'`{i}`' for i in mod.internal_imports) or 'None'}",
                f"- **External Imports:** {', '.join(f'`{e}`' for e in mod.external_imports) or 'None'}",
                "",
            ]
        )

        if mod.classes:
            lines.append("### Classes")
            lines.append("")
            for cls in mod.classes:
                bases = f"({', '.join(cls.bases)})" if cls.bases else ""
                lines.append(f"#### `class {cls.name}{bases}` (line {cls.lineno})")
                lines.append("")
                lines.append(_first_line(cls.docstring))
                lines.append("")
                if cls.methods:
                    for method in cls.methods:
                        lines.append(
                            f"- `{method.signature()}` (L{method.lineno}) — {_first_line(method.docstring)}"
                        )
                    lines.append("")

        if mod.functions:
            lines.append("### Functions")
            lines.append("")
            for fn in mod.functions:
                lines.append(
                    f"- `{fn.signature()}` (L{fn.lineno}) — {_first_line(fn.docstring)}"
                )
            lines.append("")

    return "\n".join(lines)


def _mermaid_id(module_name: str) -> str:
    """Convert a dotted module name into a valid Mermaid node identifier."""
    return module_name.replace(".", "_")


def _render_dependency_graph(modules: list[ModuleSpec]) -> str:
    """Compile wiki/DEPENDENCY_GRAPH.md with a Mermaid DAG and adjacency table."""
    imported_by: dict[str, list[str]] = {m.module_name: [] for m in modules}
    for mod in modules:
        for dep in mod.internal_imports:
            if dep in imported_by:
                imported_by[dep].append(mod.module_name)

    lines = [
        "# Dependency Graph",
        "",
        "```mermaid",
        "flowchart LR",
    ]
    for mod in modules:
        node_id = _mermaid_id(mod.module_name)
        lines.append(f'    {node_id}["{mod.module_name}"]')
    for mod in modules:
        src_id = _mermaid_id(mod.module_name)
        for dep in mod.internal_imports:
            dst_id = _mermaid_id(dep)
            lines.append(f"    {src_id} --> {dst_id}")
    lines.extend(
        [
            "```",
            "",
            "## Adjacency Matrix",
            "",
            "| Module | Depends On (Internal) | Imported By | External Dependencies |",
            "| --- | --- | --- | --- |",
        ]
    )
    for mod in modules:
        deps = ", ".join(f"`{d}`" for d in mod.internal_imports) or "None"
        rev = ", ".join(f"`{r}`" for r in sorted(imported_by[mod.module_name])) or "None"
        ext = ", ".join(f"`{e}`" for e in mod.external_imports) or "None"
        lines.append(f"| `{mod.module_name}` | {deps} | {rev} | {ext} |")
    lines.append("")
    return "\n".join(lines)


def _render_lint_report(
    modules: list[ModuleSpec],
    compiled_docs: dict[str, str],
    token_budget: int,
) -> str:
    """Compile wiki/LINT_REPORT.md checking docstrings, orphans, and token budget."""
    undocumented: list[str] = []
    for mod in modules:
        if not mod.docstring:
            undocumented.append(f"`{mod.module_name}` (module docstring missing)")
        for cls in mod.classes:
            if not cls.docstring:
                undocumented.append(f"`{mod.module_name}.{cls.name}` (class, L{cls.lineno})")
            for method in cls.methods:
                if not method.docstring:
                    undocumented.append(
                        f"`{mod.module_name}.{cls.name}.{method.name}` (method, L{method.lineno})"
                    )
        for fn in mod.functions:
            if not fn.docstring:
                undocumented.append(f"`{mod.module_name}.{fn.name}` (function, L{fn.lineno})")

    imported_by: dict[str, set[str]] = {m.module_name: set() for m in modules}
    for mod in modules:
        for dep in mod.internal_imports:
            if dep in imported_by:
                imported_by[dep].add(mod.module_name)

    orphan_modules: list[str] = []
    for mod in modules:
        in_deg = len(imported_by[mod.module_name])
        out_deg = len(mod.internal_imports)
        if in_deg == 0 and out_deg == 0:
            orphan_modules.append(f"`{mod.module_name}` (0 incoming, 0 outgoing internal edges)")

    doc_tokens = {name: _estimate_tokens(content) for name, content in compiled_docs.items()}
    total_tokens = sum(doc_tokens.values())
    budget_ok = total_tokens <= token_budget
    overall_ok = not undocumented and not orphan_modules and budget_ok
    status_label = "PASS" if overall_ok else "WARN"

    lines = [
        "# Wiki Lint Report",
        "",
        f"**Overall Status:** `{status_label}`",
        "",
        "## Summary Checks",
        "",
        "| Check | Status | Details |",
        "| --- | --- | --- |",
        f"| Undocumented Symbols | `{'PASS' if not undocumented else 'WARN'}` | {len(undocumented)} undocumented symbol(s) |",
        f"| Orphan Modules | `{'PASS' if not orphan_modules else 'WARN'}` | {len(orphan_modules)} disconnected module(s) |",
        f"| Token Budget | `{'PASS' if budget_ok else 'WARN'}` | {total_tokens} / {token_budget} estimated tokens |",
        "",
        "## Undocumented Functions, Methods, Classes & Modules",
        "",
    ]
    if undocumented:
        lines.extend(f"- {item}" for item in undocumented)
    else:
        lines.append("- None. All parsed modules, classes, methods, and functions have docstrings.")

    lines.extend(["", "## Orphan Module Check", ""])
    if orphan_modules:
        lines.extend(f"- {item}" for item in orphan_modules)
    else:
        lines.append("- None. Every module participates in the internal dependency graph.")

    lines.extend(
        [
            "",
            "## Token Budget Breakdown",
            "",
            "| Artifact | Characters | Estimated Tokens |",
            "| --- | ---: | ---: |",
        ]
    )
    for name, content in compiled_docs.items():
        lines.append(f"| `wiki/{name}` | {len(content)} | {doc_tokens[name]} |")
    lines.append(f"| **Total (pre-lint)** | **{sum(len(c) for c in compiled_docs.values())}** | **{total_tokens}** |")
    lines.append("")
    return "\n".join(lines)


def compile_wiki(
    source_dir: Path,
    wiki_dir: Path,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
) -> dict[str, Path]:
    """Compile AST-derived Markdown documentation files into ``wiki_dir``."""
    modules = parse_repository(source_dir)
    wiki_dir.mkdir(parents=True, exist_ok=True)

    core_docs = {
        "OVERVIEW.md": _render_overview(source_dir.name, modules),
        "MODULES.md": _render_modules(modules),
        "DEPENDENCY_GRAPH.md": _render_dependency_graph(modules),
    }
    lint_report = _render_lint_report(modules, core_docs, token_budget=token_budget)
    all_docs = {**core_docs, "LINT_REPORT.md": lint_report}

    written: dict[str, Path] = {}
    for filename, content in all_docs.items():
        out_path = wiki_dir / filename
        out_path.write_text(content, encoding="utf-8")
        written[filename] = out_path
    return written


def main() -> int:
    """CLI entrypoint for compiling the FORGEBENCH AST wiki."""
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Compile AST Markdown wiki for FORGEBENCH.")
    parser.add_argument(
        "--source",
        type=Path,
        default=repo_root / "sample_shop_app",
        help="Path to the target Python package.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "wiki",
        help="Output directory for generated Markdown wiki files.",
    )
    parser.add_argument(
        "--token-budget",
        type=int,
        default=DEFAULT_TOKEN_BUDGET,
        help="Maximum estimated token budget for compiled wiki docs.",
    )
    args = parser.parse_args()

    written = compile_wiki(args.source, args.output, token_budget=args.token_budget)
    for name, path in written.items():
        print(f"Compiled wiki/{name} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
