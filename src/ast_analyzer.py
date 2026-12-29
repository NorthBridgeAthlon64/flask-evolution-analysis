"""
AST 结构分析模块
================
对 Flask 仓库在不同版本（tag/commit）下的核心 Python 源码进行静态分析。
用 Git 检出历史版本，以标准库 ast 解析源码，并使用 pandas 汇总指标。

分析指标：
  - 模块数（.py 文件）
  - 每个模块的行数（代码行，排除纯空行和注释）
  - 类数量、函数数量
  - 平均函数长度（行数）
  - 平均函数参数数量
  - async def 异步函数数量
  - 带类型注解的函数占比
  - 带类型注解的参数占比
  - 公开/私有函数比例（以 _ 开头为私有）
  - 每个函数的圈复杂度近似（以 1 为基数，统计分支、循环、异常处理和上下文管理节点）
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from dataclasses import dataclass, asdict, field


@dataclass
class FuncInfo:
    name: str
    is_method: bool = False  # 是否在 class 内
    is_async: bool = False
    is_private: bool = False  # name 以 _ 开头
    has_return_annotation: bool = False
    total_params: int = 0  # 参数总数（不含 self/cls）
    typed_params: int = 0  # 带注解的参数数（不含 self/cls）
    line_start: int = 0
    line_end: int = 0
    complexity: int = 1  # 圈复杂度近似


@dataclass
class ClassInfo:
    name: str
    is_private: bool = False
    methods: list[FuncInfo] = field(default_factory=list)


@dataclass
class ModuleInfo:
    name: str  # 相对路径
    line_count: int = 0  # 代码行数（非空非注释）
    total_classes: int = 0
    total_functions: int = 0  # 模块级函数 + 方法
    classes: list[ClassInfo] = field(default_factory=list)
    functions: list[FuncInfo] = field(default_factory=list)


@dataclass
class Snapshot:
    version: str  # tag 名或 commit hash
    commit_hash: str = ""
    date: str = ""
    modules: list[ModuleInfo] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "commit_hash": self.commit_hash,
            "date": self.date,
            "total_modules": len(self.modules),
            "total_lines": sum(m.line_count for m in self.modules),
            "total_classes": sum(m.total_classes for m in self.modules),
            "total_functions": sum(m.total_functions for m in self.modules),
            "modules": [_module_to_dict(m) for m in self.modules],
        }


def _module_to_dict(m: ModuleInfo) -> dict:
    fns = m.functions + [f for c in m.classes for f in c.methods]
    async_fns = sum(1 for f in fns if f.is_async)
    typed_ret = sum(1 for f in fns if f.has_return_annotation)
    total_params = sum(f.total_params for f in fns)
    typed_params = sum(f.typed_params for f in fns)
    return {
        "name": m.name,
        "line_count": m.line_count,
        "total_classes": m.total_classes,
        "total_functions": m.total_functions,
        "async_functions": async_fns,
        "return_annotation_ratio": typed_ret / len(fns) if fns else 0.0,
        "param_annotation_ratio": typed_params / total_params if total_params else 0.0,
        "avg_function_lines": _safe_avg([f.line_end - f.line_start + 1 for f in fns]),
        "avg_param_count": _safe_avg([f.total_params for f in fns]),
        "avg_complexity": _safe_avg([f.complexity for f in fns]),
        "private_function_ratio": sum(1 for f in fns if f.is_private) / len(fns) if fns else 0.0,
    }


def _safe_avg(xs: list[float]) -> float:
    return round(sum(xs) / len(xs), 2) if xs else 0.0


# ---------------------------------------------------------------------------
# AST 解析器
# ---------------------------------------------------------------------------


class _ComplexityVisitor(ast.NodeVisitor):
    """统计圈复杂度近似：if/for/while/except/with 各 +1。"""

    def __init__(self) -> None:
        self.count = 1  # 基础路径

    def visit_If(self, node: ast.If) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        self.count += 1
        self.generic_visit(node)


def _parse_func(node: ast.FunctionDef | ast.AsyncFunctionDef, *, is_method: bool) -> FuncInfo:
    fn = FuncInfo(
        name=node.name,
        is_method=is_method,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        is_private=node.name.startswith("_"),
        has_return_annotation=node.returns is not None,
        line_start=node.lineno,
        line_end=getattr(node, "end_lineno", node.lineno),
    )
    # 只统计 args.args 中的普通参数，排除 self 和 cls。
    args = [a for a in node.args.args if a.arg not in ("self", "cls")]
    fn.total_params = len(args)
    fn.typed_params = sum(1 for a in args if a.annotation is not None)

    # 圈复杂度
    cv = _ComplexityVisitor()
    cv.visit(node)
    fn.complexity = cv.count
    return fn


def analyze_source(source: str) -> tuple[list[ClassInfo], list[FuncInfo]]:
    """解析一段 Python 源码，返回类和模块级函数。"""
    tree = ast.parse(source)
    classes: list[ClassInfo] = []
    module_fns: list[FuncInfo] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            ci = ClassInfo(
                name=node.name,
                is_private=node.name.startswith("_"),
            )
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    ci.methods.append(_parse_func(child, is_method=True))
            classes.append(ci)

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            module_fns.append(_parse_func(node, is_method=False))

    return classes, module_fns


def count_code_lines(source: str) -> int:
    """统计代码行：排除纯空行和纯注释行。"""
    count = 0
    for line in source.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            count += 1
    return count


# 默认分析的版本顺序（按时间）
VERSION_ORDER = [
    "0.12",
    "1.0",
    "1.1.0",
    "2.0.0",
    "2.1.0",
    "2.2.0",
    "2.3.0",
    "3.0.0",
    "3.0.1",
    "3.1.0",
    "3.1.3",
    "HEAD",
]


def _normalize_module_name(name: str) -> str:
    """把 src/flask/app.py / flask/app.py 归一为 app.py。"""
    p = str(name).replace("\\", "/")
    for pre in ["src/flask/", "flask/"]:
        if p.startswith(pre):
            return p[len(pre) :]
    return p


def modules_to_pivot(
    ast_modules_df,
    metric: str = "avg_complexity",
    min_versions: int = 11,
    min_non_null: int = 6,
    version_order: list[str] | None = None,
):
    """
    把模块级 AST 数据转成 模块×版本 的透视表，供热力图使用。

    过滤规则：
      1. 模块需在 >= min_versions 个版本的记录中出现；
      2. 仅保留有函数（total_functions > 0）的行；
      3. 透视后行内非空值数需 >= min_non_null，去掉极端稀疏的模块（如 signals.py）。
    行按 HEAD 版本的 metric 降序排列，列按 version_order 排列。
    """
    import pandas as pd

    if version_order is None:
        version_order = VERSION_ORDER

    df = ast_modules_df.copy()
    df["module"] = df["name"].apply(_normalize_module_name)

    # 只保留跨大部分版本存在、且有函数的模块
    presence = df.groupby("module")["version"].nunique()
    keep_modules = presence[presence >= min_versions].index
    df = df[df["module"].isin(keep_modules) & (df["total_functions"] > 0)]

    pivot = df.pivot_table(index="module", columns="version", values=metric)

    # 去掉极端稀疏的行（非空值不足 min_non_null 个）
    pivot = pivot[pivot.notna().sum(axis=1) >= min_non_null]

    # 行：按 HEAD 的 metric 降序
    if "HEAD" in pivot.columns:
        order = pivot["HEAD"].sort_values(ascending=False).index
        pivot = pivot.loc[order]

    # 列：按时间顺序，只保留数据中存在的版本
    cols = [v for v in version_order if v in pivot.columns]
    pivot = pivot[cols]
    return pivot


# ---------------------------------------------------------------------------
# Git + 快照构建
# ---------------------------------------------------------------------------


def _run_git(repo_path: Path, args: list[str]) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败: {result.stderr.strip()}")
    return result.stdout


def _get_commit_info(repo_path: Path, ref: str) -> tuple[str, str]:
    """返回 (commit_hash, date_iso)。"""
    fmt = "%H%x1f%aI"
    out = _run_git(repo_path, ["log", "-1", f"--format={fmt}", ref]).strip()
    h, d = out.split("\x1f")
    return h, d


def build_snapshot(
    repo_path: str | Path,
    ref: str,
    python_subdir: str = "src/flask",
) -> Snapshot:
    """
    对指定 ref（tag/commit）做 AST 分析。

    实现方式：创建临时工作树（git worktree），检出该 ref，遍历 .py 文件。
    不污染主工作区，也不影响主仓库的 submodule HEAD。
    """
    repo_path = Path(repo_path).resolve()

    # 拿到 commit 信息
    commit_hash, commit_date = _get_commit_info(repo_path, ref)

    # 创建临时 worktree
    tmpdir = Path(tempfile.mkdtemp(prefix="flask_ast_"))
    worktree = tmpdir / "wt"
    _run_git(repo_path, ["worktree", "add", "--detach", str(worktree), commit_hash])

    snapshot = Snapshot(version=ref, commit_hash=commit_hash, date=commit_date)

    try:
        # 自动检测 flask 包的实际位置（新旧布局兼容）
        candidate_dirs = [
            worktree / "src" / "flask",  # 新布局: src/flask/
            worktree / "flask",  # 旧布局: flask/
        ]
        src_root = None
        for c in candidate_dirs:
            if c.exists() and c.is_dir():
                src_root = c
                break
        if src_root is None:
            print(f"  [warn] {ref}: 未找到 flask 源码目录", file=sys.stderr)
            return snapshot

        # 记录相对于仓库根的前缀，用于模块名
        rel_prefix = src_root.relative_to(worktree).as_posix()

        for pyfile in sorted(src_root.rglob("*.py")):
            # 跳过 __pycache__ 和测试文件
            rel = pyfile.relative_to(worktree).as_posix()
            if "__pycache__" in pyfile.parts:
                continue
            if "/tests/" in rel or rel.endswith("/tests/conftest.py"):
                continue

            try:
                source = pyfile.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                print(f"  [warn] 无法读取 {rel}: {e}", file=sys.stderr)
                continue

            classes, module_fns = analyze_source(source)
            mi = ModuleInfo(
                name=rel,
                line_count=count_code_lines(source),
                total_classes=len(classes),
                total_functions=len(module_fns) + sum(len(c.methods) for c in classes),
                classes=classes,
                functions=module_fns,
            )
            snapshot.modules.append(mi)
    finally:
        # 清理 worktree
        try:
            _run_git(repo_path, ["worktree", "remove", "--force", str(worktree)])
            import shutil

            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

    return snapshot


def snapshots_to_dataframe(snapshots: list[Snapshot]) -> pd.DataFrame:
    """将多个版本快照合并成一个 DataFrame（每行一个模块在一个版本的指标）。"""
    rows = []
    for snap in snapshots:
        for md in snap.to_dict()["modules"]:
            row = {"version": snap.version, "date": snap.date}
            row.update(md)
            rows.append(row)
    import pandas as pd

    return pd.DataFrame(rows)


def snapshots_to_summary(snapshots: list[Snapshot]) -> pd.DataFrame:
    """版本级汇总（每行一个版本）。"""
    rows = []
    for snap in snapshots:
        d = snap.to_dict()
        total_fns = d["total_functions"]
        total_params = sum(
            m["param_annotation_ratio"] * m.get("avg_param_count", 0) * 0 for m in d["modules"]
        )  # 占位，下面重算

        # 聚合版本级指标
        all_fns = []
        for m in snap.modules:
            all_fns.extend(m.functions)
            for c in m.classes:
                all_fns.extend(c.methods)

        rows.append(
            {
                "version": snap.version,
                "commit_hash": snap.commit_hash[:8],
                "date": snap.date,
                "modules": len(snap.modules),
                "total_lines": d["total_lines"],
                "total_classes": d["total_classes"],
                "total_functions": total_fns,
                "async_functions": sum(1 for f in all_fns if f.is_async),
                "return_annotation_ratio": round(
                    sum(1 for f in all_fns if f.has_return_annotation) / len(all_fns), 3
                )
                if all_fns
                else 0.0,
                "private_function_ratio": round(
                    sum(1 for f in all_fns if f.is_private) / len(all_fns), 3
                )
                if all_fns
                else 0.0,
                "avg_function_lines": _safe_avg([f.line_end - f.line_start + 1 for f in all_fns]),
                "avg_complexity": _safe_avg([f.complexity for f in all_fns]),
            }
        )
    import pandas as pd

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="AST 结构分析")
    parser.add_argument("--repo", required=True, help="Flask 仓库路径")
    parser.add_argument(
        "--tags", required=True, help="用逗号分隔的版本 ref，如 0.12.0,1.0,2.0.0,3.0.0,HEAD"
    )
    parser.add_argument("--output", required=True, help="输出 CSV 路径前缀")
    args = parser.parse_args()

    refs = [t.strip() for t in args.tags.split(",") if t.strip()]
    snapshots: list[Snapshot] = []

    for ref in refs:
        print(f"[ast] 分析 {ref} ...")
        snap = build_snapshot(args.repo, ref)
        print(
            f"  → {snap.to_dict()['total_modules']} 模块, "
            f"{snap.to_dict()['total_functions']} 函数, "
            f"{snap.to_dict()['total_classes']} 类, "
            f"{snap.to_dict()['total_lines']} 行"
        )
        snapshots.append(snap)

    module_df = snapshots_to_dataframe(snapshots)
    summary_df = snapshots_to_summary(snapshots)

    out_dir = Path(args.output).parent
    out_dir.mkdir(parents=True, exist_ok=True)
    module_df.to_csv(args.output + "_modules.csv", index=False, encoding="utf-8-sig")
    summary_df.to_csv(args.output + "_summary.csv", index=False, encoding="utf-8-sig")

    # 同时保存各版本和模块的汇总指标，供后续跨版本比较。
    json_path = args.output + "_snapshots.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump([s.to_dict() for s in snapshots], f, ensure_ascii=False, indent=2)

    print(f"[ast] 模块级 → {args.output}_modules.csv")
    print(f"[ast] 版本级 → {args.output}_summary.csv")
    print(f"[ast] 详细快照 → {json_path}")


if __name__ == "__main__":
    main()
