"""
可视化模块
==========
基于 Pandas + Matplotlib，生成论文所需的核心图表。

所有函数输入 CSV/DataFrame，输出 PNG 到指定目录。
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd


# 中文显示（Windows）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def fig_development_activity(commits: pd.DataFrame, out_dir: Path) -> str:
    """按月统计提交量（开发活动趋势）。"""
    df = commits.copy()
    df["month"] = df["author_date"].dt.to_period("M")
    monthly = df.groupby("month").size().reset_index(name="commits")
    monthly["date"] = monthly["month"].dt.to_timestamp()

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.bar(monthly["date"], monthly["commits"], width=20, color="#3498db")
    ax.set_title("Flask 按月提交量（2010–2026）")
    ax.set_xlabel("日期")
    ax.set_ylabel("提交数")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.axhline(monthly["commits"].mean(), color="red", ls="--", lw=1,
               label=f"月均值 {monthly['commits'].mean():.0f}")
    ax.legend()
    plt.tight_layout()

    out = out_dir / "fig_development_activity.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_contributor_distribution(commits: pd.DataFrame, out_dir: Path) -> str:
    """贡献者提交量分布（Top 20 + 长尾）。"""
    df = commits.copy()
    top = df["author_name"].value_counts().head(20)
    rest_sum = df["author_name"].value_counts().iloc[20:].sum()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # 左：Top 20
    ax1.barh(range(len(top)), top.values, color="#2ecc71")
    ax1.set_yticks(range(len(top)))
    ax1.set_yticklabels(top.index)
    ax1.invert_yaxis()
    ax1.set_title("Top 20 贡献者提交数")
    ax1.set_xlabel("提交数")

    # 右：贡献集中度（Cumeulative）
    counts = df["author_name"].value_counts().values
    cumsum = counts.cumsum() / counts.sum()
    x = range(1, len(cumsum) + 1)
    ax2.plot(x, cumsum * 100, color="#e74c3c", lw=2)
    ax2.set_xscale("log")
    ax2.set_title("贡献集中度曲线")
    ax2.set_xlabel("贡献者排名")
    ax2.set_ylabel("累计提交占比 (%)")
    ax2.axhline(80, color="gray", ls=":", lw=1, label="80% 阈值")
    ax2.legend()

    plt.tight_layout()
    out = out_dir / "fig_contributors.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_file_hotspots(file_changes: pd.DataFrame, out_dir: Path) -> str:
    """修改最频繁的文件 Top 15。"""
    df = file_changes.copy()
    top = df["path"].value_counts().head(15)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.barh(range(len(top)), top.values, color="#9b59b6")
    ax.set_yticks(range(len(top)))
    # 简化路径显示
    labels = []
    for p in top.index:
        short = p.replace("src/flask/", "").replace("flask/", "")
        labels.append(short)
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_title("修改最频繁的文件 Top 15")
    ax.set_xlabel("变更次数")
    plt.tight_layout()

    out = out_dir / "fig_file_hotspots.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_bug_fix_trend(commits: pd.DataFrame, out_dir: Path) -> str:
    """Bug 修复提交占比趋势。"""
    df = commits.copy()
    df["year"] = df["author_date"].dt.year
    yearly = df.groupby("year").agg(
        total=("commit_hash", "size"),
        bug_fixes=("is_bug_fix", "sum"),
    ).reset_index()
    yearly["ratio"] = yearly["bug_fixes"] / yearly["total"] * 100

    fig, ax1 = plt.subplots(figsize=(10, 4))

    ax1.bar(yearly["year"], yearly["total"], color="#bdc3c7", label="总提交数")
    ax1.set_xlabel("年份")
    ax1.set_ylabel("总提交数", color="#7f8c8d")
    ax1.tick_params(axis="y", labelcolor="#7f8c8d")

    ax2 = ax1.twinx()
    ax2.plot(yearly["year"], yearly["ratio"], color="#e74c3c", marker="o", lw=2,
             label="Bug 修复占比")
    ax2.set_ylabel("Bug 修复占比 (%)", color="#e74c3c")
    ax2.tick_params(axis="y", labelcolor="#e74c3c")

    fig.suptitle("Flask 年度提交量与 Bug 修复占比趋势")
    fig.legend(loc="upper right", bbox_to_anchor=(0.9, 0.9))
    plt.tight_layout()

    out = out_dir / "fig_bug_fix_trend.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_ast_evolution(summary: pd.DataFrame, out_dir: Path) -> str:
    """AST 指标随版本演化的多子图。"""
    df = summary.copy()

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    fig.suptitle("Flask 代码结构演化（AST 静态分析）", fontsize=14)

    xs = range(len(df))
    labels = df["version"]

    # 1. 代码行数
    ax = axes[0, 0]
    ax.plot(xs, df["total_lines"], marker="o", color="#3498db", lw=2)
    ax.set_title("代码总行数")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)

    # 2. 函数/类数量
    ax = axes[0, 1]
    ax.plot(xs, df["total_functions"], marker="o", color="#2ecc71", lw=2, label="函数")
    ax.plot(xs, df["total_classes"], marker="s", color="#e67e22", lw=2, label="类")
    ax.set_title("函数/类数量")
    ax.set_xticks(xs); ax.set_xticklabels(labels, rotation=30)
    ax.legend()

    # 3. 类型注解覆盖率（核心发现！）
    ax = axes[0, 2]
    ax.plot(xs, df["return_annotation_ratio"] * 100, marker="o", color="#e74c3c", lw=2)
    ax.set_title("返回值类型注解覆盖率")
    ax.set_ylabel("覆盖率 (%)")
    ax.set_xticks(xs); ax.set_xticklabels(labels, rotation=30)
    # 标注关键节点
    for i, v in enumerate(df["return_annotation_ratio"]):
        ax.annotate(f"{v*100:.0f}%", (xs[i], v*100), textcoords="offset points",
                    xytext=(0, 10), ha="center", fontsize=9)

    # 4. 平均函数长度
    ax = axes[1, 0]
    ax.bar(xs, df["avg_function_lines"], color="#9b59b6")
    ax.set_title("平均函数长度（行数）")
    ax.set_xticks(xs); ax.set_xticklabels(labels, rotation=30)

    # 5. 平均圈复杂度
    ax = axes[1, 1]
    ax.plot(xs, df["avg_complexity"], marker="o", color="#1abc9c", lw=2)
    ax.set_title("平均圈复杂度")
    ax.set_xticks(xs); ax.set_xticklabels(labels, rotation=30)

    # 6. 私有函数比例
    ax = axes[1, 2]
    ax.plot(xs, df["private_function_ratio"] * 100, marker="o", color="#f39c12", lw=2)
    ax.set_title("私有函数占比")
    ax.set_ylabel("占比 (%)")
    ax.set_xticks(xs); ax.set_xticklabels(labels, rotation=30)

    plt.tight_layout()
    out = out_dir / "fig_ast_evolution.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def generate_all(data_dir: str | Path, out_dir: str | Path) -> list[str]:
    """一键生成所有图表，返回输出路径列表。"""
    data_dir = Path(data_dir).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    commits = pd.read_csv(data_dir / "commits.csv", parse_dates=["author_date"])
    file_changes = pd.read_csv(data_dir / "file_changes.csv", parse_dates=["author_date"])
    ast_summary = pd.read_csv(data_dir / "ast_summary.csv")

    paths = []
    print("[plot] 开发活动趋势 ...")
    paths.append(fig_development_activity(commits, out_dir))
    print("[plot] 贡献者分布 ...")
    paths.append(fig_contributor_distribution(commits, out_dir))
    print("[plot] 文件热点 ...")
    paths.append(fig_file_hotspots(file_changes, out_dir))
    print("[plot] Bug 修复趋势 ...")
    paths.append(fig_bug_fix_trend(commits, out_dir))
    print("[plot] AST 结构演化 ...")
    paths.append(fig_ast_evolution(ast_summary, out_dir))

    print(f"[plot] 共生成 {len(paths)} 张图表 → {out_dir}/")
    return paths
