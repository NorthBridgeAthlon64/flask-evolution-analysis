"""
统一命令行入口
==============
python -m src.cli <command> [options]

命令:
  all       一键跑完整流水线
  collect   Git 历史采集
  clean     数据清洗
  ast       AST 结构分析
  bug       Bug 修复模块热点 + AST 关联分析
  contributor  贡献者-模块归属网络分析
  plot      生成图表
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import src.collect_git as cg
import src.clean_data as cd
import src.ast_analyzer as aa
import src.bug_analysis as ba
import src.contributor_analysis as ca
from src.plot import charts


DEFAULT_TAGS = "0.12,1.0,1.1.0,2.0.0,2.1.0,2.2.0,2.3.0,3.0.0,3.0.1,3.1.0,3.1.3,HEAD"


def cmd_all(args: argparse.Namespace) -> None:
    """一键流水线。"""
    print("=" * 60)
    print("完整流水线：采集 → 清洗 → AST → Bug分析 → 贡献者归属 → 可视化")
    print("=" * 60)

    repo = args.repo
    data_dir = Path("data")
    fig_dir = Path("figures")
    data_dir.mkdir(exist_ok=True)
    fig_dir.mkdir(exist_ok=True)

    # 1. 采集
    print("\n[1/6] Git 历史采集")
    commits = cg.collect_commits(repo, include_merges=False)
    cg.write_jsonl(commits, data_dir / "commits.jsonl")
    tags = cg.collect_tags(repo)
    import json
    (data_dir / "tags.json").write_text(
        json.dumps(tags, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"  ✓ {len(commits)} 条提交, {len(tags)} 个 tag")

    # 2. 清洗
    print("\n[2/6] 数据清洗")
    records = cg.load_jsonl(data_dir / "commits.jsonl")
    commits_df, fc_df = cd.clean(records)
    cd.save(commits_df, fc_df, data_dir)
    print(f"  ✓ {len(commits_df)} 提交, {len(fc_df)} 文件变更")

    # 3. AST 分析
    print("\n[3/6] AST 结构分析")
    refs = [t.strip() for t in args.tags.split(",")]
    snapshots = [aa.build_snapshot(repo, ref) for ref in refs]
    aa.snapshots_to_dataframe(snapshots).to_csv(
        data_dir / "ast_modules.csv", index=False, encoding="utf-8-sig"
    )
    aa.snapshots_to_summary(snapshots).to_csv(
        data_dir / "ast_summary.csv", index=False, encoding="utf-8-sig"
    )
    print(f"  ✓ {len(snapshots)} 个版本快照")

    # 4. Bug 修复模块热点 + AST 关联
    print("\n[4/6] Bug 修复模块热点分析")
    result = ba.analyze(data_dir, 50)
    if (data_dir / "ast_modules.csv").exists():
        result["correlation"] = ba.analyze_correlation(data_dir)
    ba.save(result, data_dir)
    print(f"  ✓ 模块热点 + 关联分析完成")

    # 5. 贡献者-模块归属网络
    print("\n[5/6] 贡献者-模块归属网络分析")
    ca.save(ca.analyze(data_dir), data_dir)
    print(f"  ✓ 贡献者-模块归属分析完成")

    # 6. 可视化
    print("\n[6/6] 生成图表")
    paths = charts.generate_all(data_dir, fig_dir)
    for p in paths:
        print(f"  → {p}")

    print("\n" + "=" * 60)
    print("✅ 流水线完成！")
    print(f"  数据: {data_dir}/")
    print(f"  图表: {fig_dir}/")
    print("=" * 60)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Flask 开源项目演化分析")
    sub = parser.add_subparsers(dest="command", required=True)

    # all
    p_all = sub.add_parser("all", help="一键跑完整流水线")
    p_all.add_argument("--repo", default="flask-repo", help="Flask 仓库路径")
    p_all.add_argument("--tags", default=DEFAULT_TAGS,
                        help="逗号分隔的版本 refs")

    # collect
    p_collect = sub.add_parser("collect", help="Git 历史采集")
    p_collect.add_argument("--repo", required=True, help="Flask 仓库路径")
    p_collect.add_argument("--output", required=True, help="输出 JSONL")

    # clean
    p_clean = sub.add_parser("clean", help="数据清洗")
    p_clean.add_argument("--input", required=True, help="输入 JSONL")
    p_clean.add_argument("--output", required=True, help="输出目录")

    # ast
    p_ast = sub.add_parser("ast", help="AST 结构分析")
    p_ast.add_argument("--repo", required=True, help="Flask 仓库路径")
    p_ast.add_argument("--tags", default=DEFAULT_TAGS, help="逗号分隔的版本 refs")
    p_ast.add_argument("--output", required=True, help="输出前缀")

    # bug
    p_bug = sub.add_parser("bug", help="Bug 修复模块热点 + AST 关联分析")
    p_bug.add_argument("--input", default="data", help="CSV 数据目录")
    p_bug.add_argument("--sample", type=int, default=50, help="准确率抽样条数")

    # contributor
    p_contrib = sub.add_parser("contributor", help="贡献者-模块归属网络分析")
    p_contrib.add_argument("--input", default="data", help="CSV 数据目录")

    # plot
    p_plot = sub.add_parser("plot", help="生成图表")
    p_plot.add_argument("--input", required=True, help="CSV 数据目录")
    p_plot.add_argument("--output", required=True, help="输出图表目录")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "all":
        cmd_all(args)
    elif args.command == "collect":
        commits = cg.collect_commits(args.repo, include_merges=False)
        cg.write_jsonl(commits, args.output)
    elif args.command == "clean":
        records = cg.load_jsonl(args.input)
        commits_df, fc_df = cd.clean(records)
        cd.save(commits_df, fc_df, args.output)
    elif args.command == "ast":
        refs = [t.strip() for t in args.tags.split(",")]
        snapshots = [aa.build_snapshot(args.repo, ref) for ref in refs]
        aa.snapshots_to_dataframe(snapshots).to_csv(
            args.output + "_modules.csv", index=False, encoding="utf-8-sig"
        )
        aa.snapshots_to_summary(snapshots).to_csv(
            args.output + "_summary.csv", index=False, encoding="utf-8-sig"
        )
    elif args.command == "bug":
        result = ba.analyze(args.input, args.sample)
        if (Path(args.input) / "ast_modules.csv").exists():
            result["correlation"] = ba.analyze_correlation(args.input)
        ba.save(result, args.input)
        print(f"  ✓ Bug 模块热点 + 关联分析完成 → {args.input}/")
    elif args.command == "contributor":
        ca.save(ca.analyze(args.input), args.input)
        print(f"  ✓ 贡献者-模块归属分析完成 → {args.input}/")
    elif args.command == "plot":
        charts.generate_all(args.input, args.output)


if __name__ == "__main__":
    main()
