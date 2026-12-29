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
import numpy as np
import pandas as pd

from src.ast_analyzer import modules_to_pivot


# 中文显示（Windows）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def fig_development_activity(commits: pd.DataFrame, out_dir: Path) -> str:
    """按月统计提交量（开发活动趋势）。"""
    df = commits.copy()
    df["month"] = df["author_date"].dt.to_period("M")
    # 月均值仅覆盖有提交记录的月份。
    monthly = df.groupby("month").size().reset_index(name="commits")
    monthly["date"] = monthly["month"].dt.to_timestamp()

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.bar(monthly["date"], monthly["commits"], width=20, color="#3498db")
    ax.set_title("Flask 按月提交量（2010–2026）")
    ax.set_xlabel("日期")
    ax.set_ylabel("提交数")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.axhline(
        monthly["commits"].mean(),
        color="red",
        ls="--",
        lw=1,
        label=f"月均值 {monthly['commits'].mean():.0f}",
    )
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

    # 右图按提交数降序展示累计贡献占比。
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
    # 先按原路径统计，再缩短图中标签。新旧目录下的同名文件仍分开计数。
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
    yearly = (
        df.groupby("year")
        .agg(
            total=("commit_hash", "size"),
            bug_fixes=("is_bug_fix", "sum"),
        )
        .reset_index()
    )
    yearly["ratio"] = yearly["bug_fixes"] / yearly["total"] * 100

    fig, ax1 = plt.subplots(figsize=(10, 4))

    ax1.bar(yearly["year"], yearly["total"], color="#bdc3c7", label="总提交数")
    ax1.set_xlabel("年份")
    ax1.set_ylabel("总提交数", color="#7f8c8d")
    ax1.tick_params(axis="y", labelcolor="#7f8c8d")

    ax2 = ax1.twinx()
    ax2.plot(
        yearly["year"], yearly["ratio"], color="#e74c3c", marker="o", lw=2, label="Bug 修复占比"
    )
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
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)
    ax.legend()

    # 3. 类型注解覆盖率（核心发现！）
    ax = axes[0, 2]
    ax.plot(xs, df["return_annotation_ratio"] * 100, marker="o", color="#e74c3c", lw=2)
    ax.set_title("返回值类型注解覆盖率")
    ax.set_ylabel("覆盖率 (%)")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)
    # 标注关键节点
    for i, v in enumerate(df["return_annotation_ratio"]):
        ax.annotate(
            f"{v * 100:.0f}%",
            (xs[i], v * 100),
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            fontsize=9,
        )

    # 4. 平均函数长度
    ax = axes[1, 0]
    ax.bar(xs, df["avg_function_lines"], color="#9b59b6")
    ax.set_title("平均函数长度（行数）")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)

    # 5. 平均圈复杂度
    ax = axes[1, 1]
    ax.plot(xs, df["avg_complexity"], marker="o", color="#1abc9c", lw=2)
    ax.set_title("平均圈复杂度")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)

    # 6. 私有函数比例
    ax = axes[1, 2]
    ax.plot(xs, df["private_function_ratio"] * 100, marker="o", color="#f39c12", lw=2)
    ax.set_title("私有函数占比")
    ax.set_ylabel("占比 (%)")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=30)

    plt.tight_layout()
    out = out_dir / "fig_ast_evolution.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_bug_module_hotspots(module_hotspots: pd.DataFrame, out_dir: Path) -> str:
    """核心模块 Bug 修复次数 Top 15（水平条形图）。"""
    df = module_hotspots.head(15).copy()
    df = df.sort_values("bug_fix_count", ascending=True)  # 水平图从下往上

    fig, ax = plt.subplots(figsize=(10, 6))
    colors = [
        "#c0392b" if v >= 30 else "#e67e22" if v >= 15 else "#f39c12" for v in df["bug_fix_count"]
    ]
    ax.barh(range(len(df)), df["bug_fix_count"], color=colors)
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df["module"], fontsize=10)
    ax.set_xlabel("Bug 修复涉及次数")
    ax.set_title("Flask 核心模块 Bug 修复热点 Top 15")
    # 标注数值
    for i, v in enumerate(df["bug_fix_count"]):
        ax.text(v + 1, i, str(int(v)), va="center", fontsize=9)
    ax.set_xlim(0, df["bug_fix_count"].max() * 1.15)
    plt.tight_layout()

    out = out_dir / "fig_bug_hotspots.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_bug_module_yearly_heatmap(heatmap_df: pd.DataFrame, out_dir: Path) -> str:
    """核心模块 × 年份 Bug 修复次数热力图。"""
    df = heatmap_df.copy()
    df = df.set_index(df.columns[0])  # module 列设为索引
    # 按总次数排序（热门模块在上）
    df = df.loc[df.sum(axis=1).sort_values(ascending=False).index]

    fig, ax = plt.subplots(figsize=(12, max(4, len(df) * 0.5)))
    im = ax.imshow(df.values, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(range(len(df.columns)))
    ax.set_xticklabels(df.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(df.index)))
    ax.set_yticklabels(df.index, fontsize=10)
    ax.set_title("Flask 核心模块 × 年份 Bug 修复次数热力图")
    # 标注格子数值
    for i in range(len(df.index)):
        for j in range(len(df.columns)):
            val = int(df.values[i, j])
            color = "white" if val > df.values.max() * 0.6 else "black"
            ax.text(
                j, i, str(val) if val > 0 else "", ha="center", va="center", fontsize=8, color=color
            )
    fig.colorbar(im, ax=ax, label="Bug 修复次数")
    plt.tight_layout()

    out = out_dir / "fig_bug_module_yearly.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_bug_vs_complexity(corr_df: pd.DataFrame, out_dir: Path) -> str:
    """Bug 修复次数 vs AST 平均复杂度 散点图（含标注与回归线）。"""
    df = corr_df.copy()
    df = df.sort_values("bug_fix_count", ascending=False)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # 左：Bug次数 vs 平均复杂度
    ax1.scatter(
        df["avg_complexity"],
        df["bug_fix_count"],
        s=df["line_count"] / 5,
        alpha=0.6,
        color="#8e44ad",
        edgecolors="white",
    )
    # 回归线
    z = np.polyfit(df["avg_complexity"], df["bug_fix_count"], 1)
    xline = np.linspace(df["avg_complexity"].min(), df["avg_complexity"].max(), 50)
    ax1.plot(xline, np.polyval(z, xline), "r--", lw=1, alpha=0.7)
    r = df["corr_bug_complexity"].iloc[0]
    ax1.set_title(f"Bug 修复次数 vs 平均复杂度 (r={r:+.2f})")
    ax1.set_xlabel("平均圈复杂度")
    ax1.set_ylabel("Bug 修复次数")
    for _, row in df.head(6).iterrows():
        ax1.annotate(
            row["module"],
            (row["avg_complexity"], row["bug_fix_count"]),
            textcoords="offset points",
            xytext=(5, 5),
            fontsize=8,
        )

    # 右：Bug次数 vs 代码行数
    ax2.scatter(
        df["line_count"],
        df["bug_fix_count"],
        s=df["total_functions"] * 8,
        alpha=0.6,
        color="#16a085",
        edgecolors="white",
    )
    z2 = np.polyfit(df["line_count"], df["bug_fix_count"], 1)
    xline2 = np.linspace(df["line_count"].min(), df["line_count"].max(), 50)
    ax2.plot(xline2, np.polyval(z2, xline2), "r--", lw=1, alpha=0.7)
    r2 = df["corr_bug_lines"].iloc[0]
    ax2.set_title(f"Bug 修复次数 vs 代码行数 (r={r2:+.2f})")
    ax2.set_xlabel("代码行数")
    ax2.set_ylabel("Bug 修复次数")
    for _, row in df.head(6).iterrows():
        ax2.annotate(
            row["module"],
            (row["line_count"], row["bug_fix_count"]),
            textcoords="offset points",
            xytext=(5, 5),
            fontsize=8,
        )

    fig.suptitle("Flask 核心模块：Bug 修复频率与代码结构指标的关联", fontsize=13)
    plt.tight_layout()

    out = out_dir / "fig_bug_vs_complexity.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return str(out)


def fig_ast_module_heatmap(ast_modules_df: pd.DataFrame, out_dir: Path) -> str:
    """跨模块 AST 指标热力图：左=平均复杂度，右=返回值类型注解覆盖率。"""
    pivot_c = modules_to_pivot(ast_modules_df, metric="avg_complexity")
    pivot_a = modules_to_pivot(ast_modules_df, metric="return_annotation_ratio")
    # 两个子图用同一行顺序（按 HEAD 复杂度降序），便于横向对比
    row_order = pivot_c.index.tolist()
    pivot_a = pivot_a.reindex(row_order)

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(16, max(5, len(row_order) * 0.55)), gridspec_kw={"width_ratios": [1, 1.25]}
    )

    # ---- 左：平均复杂度 ----
    cmap1 = plt.cm.YlOrRd.copy()
    cmap1.set_bad(color="#eeeeee")  # 缺失值浅灰
    data_c = pivot_c.values
    im1 = ax1.imshow(data_c, aspect="auto", cmap=cmap1, vmin=0, vmax=5)
    ax1.set_xticks(range(len(pivot_c.columns)))
    ax1.set_xticklabels(pivot_c.columns, rotation=45, ha="right")
    ax1.set_yticks(range(len(row_order)))
    ax1.set_yticklabels(row_order, fontsize=10)
    ax1.set_title("平均圈复杂度（模块 × 版本）")
    for i in range(data_c.shape[0]):
        for j in range(data_c.shape[1]):
            v = data_c[i, j]
            if not np.isnan(v):
                color = "white" if v > 3.2 else "black"
                ax1.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=8, color=color)
    fig.colorbar(im1, ax=ax1, shrink=0.8, label="平均复杂度")

    # ---- 右：返回值类型注解覆盖率 ----
    cmap2 = plt.cm.YlGn.copy()
    cmap2.set_bad(color="#eeeeee")
    data_a = pivot_a.values
    im2 = ax2.imshow(data_a, aspect="auto", cmap=cmap2, vmin=0, vmax=1)
    ax2.set_xticks(range(len(pivot_a.columns)))
    ax2.set_xticklabels(pivot_a.columns, rotation=45, ha="right")
    ax2.set_yticks(range(len(row_order)))
    ax2.set_yticklabels(row_order, fontsize=10)
    ax2.set_title("返回值类型注解覆盖率（模块 × 版本）")
    for i in range(data_a.shape[0]):
        for j in range(data_a.shape[1]):
            v = data_a[i, j]
            if not np.isnan(v):
                color = "white" if v > 0.55 else "black"
                ax2.text(j, i, f"{v * 100:.0f}%", ha="center", va="center", fontsize=8, color=color)
    fig.colorbar(im2, ax=ax2, shrink=0.8, label="注解覆盖率")

    fig.suptitle("Flask 核心模块 AST 指标跨版本演化热力图", fontsize=14, y=1.01)
    plt.tight_layout()

    out = out_dir / "fig_ast_module_heatmap.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(out)


def fig_contributor_module_network(
    edges: pd.DataFrame, ownership: pd.DataFrame, out_dir: Path
) -> str:
    """贡献者-模块归属网络：左=贡献者×模块邻接热力图（谁维护什么），
    右=各模块归属集中度（Top1 贡献者占比，反映 bus factor）。"""
    # 按各模块的提交次数之和筛选作者。同一次跨模块提交在不同模块分别计数。
    author_totals = edges.groupby("author_name")["commits"].sum().sort_values(ascending=False)
    module_totals = edges.groupby("module")["commits"].sum().sort_values(ascending=False)
    top_a = author_totals.head(10).index.tolist()
    top_m = module_totals.head(12).index.tolist()
    pivot = edges.pivot_table(index="author_name", columns="module", values="commits", fill_value=0)
    pivot = pivot.reindex(index=top_a, columns=top_m).fillna(0).astype(int)

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(16, max(5, len(top_a) * 0.62)), gridspec_kw={"width_ratios": [1.35, 1]}
    )

    # ---- 左：贡献者 × 模块 邻接热力图 ----
    cmap = plt.cm.YlOrRd.copy()
    cmap.set_bad(color="#eeeeee")
    data = pivot.values
    im = ax1.imshow(data, aspect="auto", cmap=cmap)
    ax1.set_xticks(range(len(top_m)))
    ax1.set_xticklabels(top_m, rotation=45, ha="right")
    ax1.set_yticks(range(len(top_a)))
    ax1.set_yticklabels(top_a, fontsize=10)
    ax1.set_title("贡献者 × 核心模块 提交邻接热力图")
    vmax = data.max()
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = int(data[i, j])
            if v > 0:
                color = "white" if v > vmax * 0.45 else "black"
                ax1.text(j, i, str(v), ha="center", va="center", fontsize=8, color=color)
    fig.colorbar(im, ax=ax1, shrink=0.8, label="共同提交数")

    # ---- 右：模块归属集中度（Top1 贡献者占比）----
    own = ownership.head(12).copy()
    own = own.sort_values("top_share_pct", ascending=True)  # 水平条形从下往上
    colors = [
        "#c0392b" if v >= 50 else "#e67e22" if v >= 35 else "#27ae60" for v in own["top_share_pct"]
    ]
    ax2.barh(range(len(own)), own["top_share_pct"], color=colors)
    ax2.set_yticks(range(len(own)))
    ax2.set_yticklabels(own["module"], fontsize=10)
    ax2.set_xlabel("Top1 贡献者占比 (%)")
    ax2.set_title("核心模块归属集中度（bus factor 风险）")
    ax2.set_xlim(0, max(own["top_share_pct"].max() * 1.25, 65))
    ax2.axvline(50, color="#c0392b", ls=":", lw=1, label="50% 单人主导线")
    ax2.legend(loc="lower right", fontsize=8)
    # 在条末端标注 Top1 贡献者名 + 数值
    for i, (_, r) in enumerate(own.iterrows()):
        ax2.text(
            r["top_share_pct"] + 1,
            i,
            f"{r['top_contributor']} {r['top_share_pct']:.0f}%",
            va="center",
            fontsize=8,
        )

    fig.suptitle("Flask 核心模块的维护结构：贡献者归属网络", fontsize=14, y=1.01)
    plt.tight_layout()

    out = out_dir / "fig_contributor_module.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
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

    # 跨模块 AST 热力图（依赖模块级数据）
    ast_modules_csv = data_dir / "ast_modules.csv"
    if ast_modules_csv.exists():
        print("[plot] 跨模块 AST 热力图 ...")
        paths.append(fig_ast_module_heatmap(pd.read_csv(ast_modules_csv), out_dir))

    # Bug 模块热点（若已运行 bug_analysis）
    bug_module_csv = data_dir / "bug_hotspots_module.csv"
    if bug_module_csv.exists():
        print("[plot] Bug 模块热点 ...")
        paths.append(fig_bug_module_hotspots(pd.read_csv(bug_module_csv), out_dir))
    heatmap_csv = data_dir / "bug_module_yearly_heatmap.csv"
    if heatmap_csv.exists():
        print("[plot] Bug 模块×年份热力图 ...")
        paths.append(fig_bug_module_yearly_heatmap(pd.read_csv(heatmap_csv), out_dir))
    corr_csv = data_dir / "bug_vs_complexity.csv"
    if corr_csv.exists():
        print("[plot] Bug频率 vs AST复杂度 关联散点图 ...")
        paths.append(fig_bug_vs_complexity(pd.read_csv(corr_csv), out_dir))

    # 贡献者-模块归属网络（依赖 contributor_analysis 输出）
    cm_csv = data_dir / "contributor_module.csv"
    own_csv = data_dir / "module_ownership.csv"
    if cm_csv.exists() and own_csv.exists():
        print("[plot] 贡献者-模块归属网络 ...")
        paths.append(
            fig_contributor_module_network(pd.read_csv(cm_csv), pd.read_csv(own_csv), out_dir)
        )

    print(f"[plot] 共生成 {len(paths)} 张图表 → {out_dir}/")
    return paths
