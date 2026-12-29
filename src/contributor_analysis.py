"""
贡献者-模块归属网络分析
========================
把「谁提交」与「改了哪个核心模块」关联起来，刻画 Flask 的维护结构：

  1. 路径归一化（复用 bug_analysis.normalize_module），只保留核心源码模块
  2. 去重到 (commit, author, module) 粒度：一次提交改一个模块只计 1 次
  3. 构建「贡献者 × 模块」邻接矩阵（二部网络的边权 = 共同提交数）
  4. 计算每个模块的「归属集中度」：Top1 贡献者占比（反映 bus factor / 单人主导风险）

输出到 data/：
  - contributor_module.csv       长表：author_name, module, commits（二部网络边权）
  - module_ownership.csv         每模块的 Top1 贡献者与占比
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.bug_analysis import normalize_module


def analyze(
    data_dir: str | Path = "data", top_authors: int = 10, top_modules: int = 12
) -> dict[str, pd.DataFrame]:
    """
    返回：
      edges          长表 (author_name, module, commits)
      pivot          Top 贡献者 × Top 模块 的提交数矩阵（带行列合计，供热力图）
      ownership      每模块的归属集中度
    """
    data_dir = Path(data_dir).resolve()
    fc = pd.read_csv(data_dir / "file_changes.csv")

    fc = fc.copy()
    fc["module"] = fc["path"].apply(normalize_module)
    core = fc[fc["module"].notna()].copy()

    # 去重到 (commit, author, module)：同一提交改同一模块的多个文件只算 1 次
    cm = core[["commit_hash", "author_name", "module"]].drop_duplicates()

    # ---- 1. 边权长表：每个 (作者, 模块) 的提交数 ----
    edges = (
        cm.groupby(["author_name", "module"])
        .agg(commits=("commit_hash", "nunique"))
        .reset_index()
        .sort_values("commits", ascending=False)
        .reset_index(drop=True)
    )

    # ---- 2. Top 贡献者 × Top 模块 邻接矩阵 ----
    author_totals = cm.groupby("author_name")["commit_hash"].nunique().sort_values(ascending=False)
    module_totals = cm.groupby("module")["commit_hash"].nunique().sort_values(ascending=False)
    top_a = author_totals.head(top_authors).index.tolist()
    top_m = module_totals.head(top_modules).index.tolist()

    sub = cm[cm["author_name"].isin(top_a) & cm["module"].isin(top_m)]
    pivot = sub.pivot_table(
        index="author_name",
        columns="module",
        values="commit_hash",
        aggfunc="nunique",
        fill_value=0,
    )
    # 行按总提交降序，列按模块总提交降序，保证热力图左上最密集
    pivot = pivot.reindex(index=top_a, columns=top_m).fillna(0).astype(int)

    # ---- 3. 模块归属集中度：每模块 Top1 贡献者占比 ----
    mod_total = edges.groupby("module")["commits"].sum()
    own_rows = []
    for m, tot in mod_total.sort_values(ascending=False).items():
        sub_e = edges[edges["module"] == m].sort_values("commits", ascending=False)
        top1 = sub_e.iloc[0]
        own_rows.append(
            {
                "module": m,
                "total_commits": int(tot),
                "top_contributor": top1["author_name"],
                "top_commits": int(top1["commits"]),
                "top_share_pct": round(top1["commits"] / tot * 100, 1),
                "n_contributors": int(sub_e["author_name"].nunique()),
            }
        )
    ownership = pd.DataFrame(own_rows)

    return {"edges": edges, "pivot": pivot.reset_index(), "ownership": ownership}


def save(result: dict, data_dir: str | Path = "data") -> None:
    data_dir = Path(data_dir).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    result["edges"].to_csv(data_dir / "contributor_module.csv", index=False, encoding="utf-8-sig")
    result["ownership"].to_csv(data_dir / "module_ownership.csv", index=False, encoding="utf-8-sig")


def main() -> None:
    import sys

    data_dir = sys.argv[1] if len(sys.argv) > 1 else "data"
    print(f"[contributor] 分析 {data_dir}/ ...")
    result = analyze(data_dir)
    save(result, data_dir)

    own = result["ownership"]
    print(f"\n=== 核心模块归属集中度（Top1 贡献者占比，按总提交降序）===")
    for _, r in own.head(12).iterrows():
        print(
            f"  {r['module']:20s} 总{r['total_commits']:4d}  "
            f"Top1={r['top_contributor']:22s} {r['top_commits']:4d} "
            f"({r['top_share_pct']}%)  [{r['n_contributors']}人参与]"
        )
    print(f"\n数据已保存: {data_dir}/contributor_module.csv, module_ownership.csv")


if __name__ == "__main__":
    main()
