"""
Bug 修复模块热点分析
====================
基于已清洗的提交数据，分析 Flask 核心源码中哪些模块是 Bug 修复热点。

做的事情：
  1. 路径归一化：合并新老布局（src/flask/X vs flask/X），早期单文件 flask.py 归入 app
  2. 过滤核心源码：排除 docs/tests/examples/CHANGES/CI 等非核心文件
  3. 文件级 / 模块级 Bug 热点排名
  4. 年度 Bug 修复趋势 + 模块×年份热力图数据
  5. 关键词识别准确率抽样：随机抽 50 条，自动标记疑似误判（typo/doc/CI/format 类）

输出到 data/：
  - bug_hotspots_file.csv      文件级 Bug 热点（全量）
  - bug_hotspots_module.csv    模块级 Bug 热点（核心源码归一化后）
  - bug_trend_yearly.csv       年度 Bug 修复趋势
  - bug_module_yearly.csv      模块×年份 Bug 计数（热力图用）
  - bug_accuracy_sample.csv    50 条准确率抽样（供人工核验）
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


# ---- 核心源码模块归一化 ----
# 新布局: src/flask/xxx.py    老布局: flask/xxx.py    早期: flask.py（单文件，归入 app）
def normalize_module(path: str) -> str | None:
    """把文件路径归一到核心源码模块名；非核心源码返回 None。"""
    p = str(path).replace("\\", "/")

    # 早期单文件 flask.py → 整个框架当时都在这，归入 app
    if p == "flask.py":
        return "app.py"

    # 先去掉新老布局前缀，得到 flask 包内的相对路径
    rel = None
    for pre in ["src/flask/", "flask/"]:
        if p.startswith(pre):
            rel = p[len(pre) :]
            break
    if rel is None:
        return None  # 不在 flask 包内

    # 排除非核心源码（测试、示例、内部 testsuite 等）
    skip_prefixes = ("tests/", "testsuite/", "examples/")
    if any(rel.startswith(pre) for pre in skip_prefixes):
        return None
    if not rel.endswith(".py"):
        return None
    return rel


# ---- 疑似误判关键词（文档/拼写/CI/格式类，非真实代码 Bug）----
FALSE_POSITIVE_PATTERNS = [
    r"\btypo\b",
    r"\bwording\b",
    r"\bdoc(s|umentation)?\b",
    r"\bgrammar\b",
    r"\bspelling\b",
    r"\bpunctuation\b",
    r"\bchangelog\b",
    r"\bchanges\.rst\b",
    r"\bci\b",
    r"\bgithub actions?\b",
    r"\bworkflow\b",
    r"\bpre-?commit\b",
    r"\brelease action\b",
    r"\bcache key\b",
    r"\bformatting\b",
    r"\bformat\b",
    r"\bstyle\b",
    r"\blint\b",
    r"\bbump version\b",
    r"\bbump\b",
    r"\bversion\b",
    r"\bdependabot\b",
    r"\bpip\b",
    r"\brequirements\b",
]
FP_REGEX = re.compile("|".join(FALSE_POSITIVE_PATTERNS), re.IGNORECASE)


def is_likely_false_positive(subject: str) -> bool:
    """根据 subject 判断是否疑似误判（非真实代码 Bug 修复）。"""
    return bool(FP_REGEX.search(str(subject)))


def analyze(data_dir: str | Path = "data", sample_size: int = 50) -> dict[str, pd.DataFrame]:
    data_dir = Path(data_dir).resolve()
    commits = pd.read_csv(data_dir / "commits.csv", parse_dates=["author_date"])
    fc = pd.read_csv(data_dir / "file_changes.csv", parse_dates=["author_date"])

    # 只保留 Bug 修复提交涉及的文件变更
    bug_fc = fc[fc["is_bug_fix"]].copy()
    bug_fc["year"] = bug_fc["author_date"].dt.year
    bug_fc["module"] = bug_fc["path"].apply(normalize_module)

    # ---- 1. 文件级 Bug 热点（全仓库，不过滤）----
    file_hot = (
        bug_fc.groupby("path")
        .agg(bug_fix_count=("commit_hash", "count"), bug_fix_commits=("commit_hash", "nunique"))
        .reset_index()
        .sort_values("bug_fix_count", ascending=False)
        .reset_index(drop=True)
    )

    # ---- 2. 模块级 Bug 热点（仅核心源码，归一化后）----
    core = bug_fc[bug_fc["module"].notna()].copy()
    module_hot = (
        core.groupby("module")
        .agg(bug_fix_count=("commit_hash", "count"), bug_fix_commits=("commit_hash", "nunique"))
        .reset_index()
        .sort_values("bug_fix_count", ascending=False)
        .reset_index(drop=True)
    )

    # ---- 3. 年度 Bug 修复趋势 ----
    yearly = (
        commits.assign(year=commits["author_date"].dt.year)
        .groupby("year")
        .agg(total_commits=("commit_hash", "size"), bug_fixes=("is_bug_fix", "sum"))
        .reset_index()
    )
    yearly["bug_ratio"] = (yearly["bug_fixes"] / yearly["total_commits"] * 100).round(1)

    # 核心源码模块的年度趋势
    core_yearly = (
        core.groupby(["year", "module"]).agg(bug_fix_count=("commit_hash", "count")).reset_index()
    )

    # ---- 4. 模块×年份热力图（Top N 模块 × 年份）----
    top_modules = module_hot["module"].head(10).tolist()
    heat = core_yearly[core_yearly["module"].isin(top_modules)]
    heat_pivot = heat.pivot_table(
        index="module", columns="year", values="bug_fix_count", fill_value=0
    )
    # 只保留有数据的年份
    heat_pivot = heat_pivot.loc[:, (heat_pivot.sum() > 0)]

    # ---- 5. 准确率抽样 ----
    bug_commits = commits[commits["is_bug_fix"]].copy()
    sample = bug_commits.sample(n=min(sample_size, len(bug_commits)), random_state=42)
    sample = sample[["commit_hash", "author_name", "author_date", "subject"]].copy()
    sample["auto_flag_fp"] = sample["subject"].apply(is_likely_false_positive)
    sample["human_label"] = ""  # 留空给人工核验填：TP / FP
    sample["note"] = ""

    # 回填已有标注：重跑流水线时不丢失人工核验结果（random_state=42 固定样本，
    # 按 commit_hash 匹配旧 CSV 里已填的 human_label / note）
    existing_path = data_dir / "bug_accuracy_sample.csv"
    if existing_path.exists():
        try:
            old = pd.read_csv(existing_path)
            if {"commit_hash", "human_label"}.issubset(old.columns):
                labeled = old[old["human_label"].astype(str).str.strip() != ""]
                labeled = labeled.dropna(subset=["human_label"]).set_index("commit_hash")
                for col in ["human_label", "note"]:
                    if col in labeled.columns:
                        sample[col] = sample["commit_hash"].map(labeled[col]).fillna(sample[col])
        except Exception:
            pass  # 旧文件损坏时忽略，不阻断流水线

    fp_count = sample["auto_flag_fp"].sum()
    auto_precision = (1 - fp_count / len(sample)) * 100 if len(sample) else 0

    result = {
        "file_hotspots": file_hot,
        "module_hotspots": module_hot,
        "yearly_trend": yearly,
        "module_yearly": core_yearly,
        "heatmap": heat_pivot.reset_index(),
        "accuracy_sample": sample,
    }
    result["_auto_precision"] = auto_precision
    result["_fp_count"] = fp_count
    result["_sample_size"] = len(sample)
    result["_top_modules"] = top_modules
    return result


def _normalize_ast_module(name: str) -> str | None:
    """把 ast_modules.csv 里的 name（如 src/flask/app.py）归一到模块名。"""
    p = str(name).replace("\\", "/")
    for pre in ["src/flask/", "flask/"]:
        if p.startswith(pre):
            return p[len(pre) :]
    return None


def analyze_correlation(data_dir: str | Path = "data") -> pd.DataFrame:
    """
    亮点分析：Bug 修复频率 vs AST 复杂度/代码规模 的关联。
    读取 ast_modules.csv 的 HEAD 版本指标，与 bug_hotspots_module.csv 关联，
    计算 Pearson 相关系数。
    """
    data_dir = Path(data_dir).resolve()
    ast = pd.read_csv(data_dir / "ast_modules.csv")
    bug = pd.read_csv(data_dir / "bug_hotspots_module.csv")

    ast_head = ast[ast["version"] == "HEAD"].copy()
    ast_head["module"] = ast_head["name"].apply(_normalize_ast_module)
    ast_head = ast_head[ast_head["module"].notna()]
    # 只保留有函数的模块（avg_complexity > 0），避免 0 复杂度的空模块干扰
    ast_head = ast_head[ast_head["total_functions"] > 0]

    merged = bug.merge(
        ast_head[
            ["module", "line_count", "total_functions", "avg_complexity", "avg_function_lines"]
        ],
        on="module",
        how="inner",
    )

    # Pearson 相关系数
    corr_complexity = merged["bug_fix_count"].corr(merged["avg_complexity"])
    corr_lines = merged["bug_fix_count"].corr(merged["line_count"])
    corr_funcs = merged["bug_fix_count"].corr(merged["total_functions"])

    merged["corr_bug_complexity"] = round(corr_complexity, 3)
    merged["corr_bug_lines"] = round(corr_lines, 3)
    merged["corr_bug_funcs"] = round(corr_funcs, 3)
    return merged


def save(result: dict, data_dir: str | Path = "data") -> None:
    data_dir = Path(data_dir).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    result["file_hotspots"].to_csv(
        data_dir / "bug_hotspots_file.csv", index=False, encoding="utf-8-sig"
    )
    result["module_hotspots"].to_csv(
        data_dir / "bug_hotspots_module.csv", index=False, encoding="utf-8-sig"
    )
    result["yearly_trend"].to_csv(
        data_dir / "bug_trend_yearly.csv", index=False, encoding="utf-8-sig"
    )
    result["module_yearly"].to_csv(
        data_dir / "bug_module_yearly.csv", index=False, encoding="utf-8-sig"
    )
    result["heatmap"].to_csv(
        data_dir / "bug_module_yearly_heatmap.csv", index=False, encoding="utf-8-sig"
    )
    acc = result["accuracy_sample"]
    acc.to_csv(data_dir / "bug_accuracy_sample.csv", index=False, encoding="utf-8-sig")

    # 若已有人工标注，自动生成准确率汇总（重跑流水线时随标注同步更新）
    if "human_label" in acc.columns:
        labeled = acc[acc["human_label"].astype(str).str.strip().isin(["TP", "FP"])]
        if len(labeled):
            tp = int((labeled["human_label"] == "TP").sum())
            fp = int((labeled["human_label"] == "FP").sum())
            summary = pd.DataFrame(
                [
                    {
                        "sample_size": len(labeled),
                        "true_positive": tp,
                        "false_positive": fp,
                        "precision": round(tp / len(labeled), 4),
                        "labeling_criteria": (
                            "TP=修复Flask运行时或测试代码的真实功能缺陷；"
                            "FP=typo/文档/CI/格式化/changelog/非缺陷开发提交"
                        ),
                    }
                ]
            )
            summary.to_csv(data_dir / "bug_accuracy_summary.csv", index=False, encoding="utf-8-sig")

    if "correlation" in result:
        result["correlation"].to_csv(
            data_dir / "bug_vs_complexity.csv", index=False, encoding="utf-8-sig"
        )


def main() -> None:
    import sys

    data_dir = sys.argv[1] if len(sys.argv) > 1 else "data"
    sample_size = int(sys.argv[2]) if len(sys.argv) > 2 else 50

    print(f"[bug_analysis] 分析 {data_dir}/ ...")
    result = analyze(data_dir, sample_size)

    # 关联分析（需要 ast_modules.csv 已存在）
    ast_csv = Path(data_dir) / "ast_modules.csv"
    if ast_csv.exists():
        print("[bug_analysis] 计算 Bug 频率 vs AST 复杂度关联 ...")
        result["correlation"] = analyze_correlation(data_dir)

    save(result, data_dir)

    mh = result["module_hotspots"]
    print(f"\n=== 核心模块 Bug 修复热点 Top 15 ===")
    for _, r in mh.head(15).iterrows():
        print(f"  {int(r['bug_fix_count']):4d} 次  {r['module']}")

    print(f"\n=== 准确率抽样（自动初判）===")
    print(f"  抽样 {result['_sample_size']} 条，其中 {result['_fp_count']} 条被自动标记为疑似误判")
    print(f"  自动估算 precision ≈ {result['_auto_precision']:.1f}%（仅供参考，需人工核验）")
    print(f"  抽样表已保存: {data_dir}/bug_accuracy_sample.csv，human_label 列待人工填写 TP/FP")

    if "correlation" in result:
        corr = result["correlation"]
        print(f"\n=== Bug 频率 vs AST 指标关联（{len(corr)} 个核心模块）===")
        print(f"  Bug次数 vs 平均复杂度   Pearson r = {corr['corr_bug_complexity'].iloc[0]:+.3f}")
        print(f"  Bug次数 vs 代码行数     Pearson r = {corr['corr_bug_lines'].iloc[0]:+.3f}")
        print(f"  Bug次数 vs 函数数量     Pearson r = {corr['corr_bug_funcs'].iloc[0]:+.3f}")
        print(f"  关联数据已保存: {data_dir}/bug_vs_complexity.csv")


if __name__ == "__main__":
    main()
