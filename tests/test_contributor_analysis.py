"""
contributor_analysis 测试。
用临时 file_changes.csv 验证：路径归一化、(commit,author,module) 去重、
邻接矩阵排序、模块归属集中度计算。
"""

import pandas as pd

import src.contributor_analysis as ca


def _write_fc(tmp_path, rows):
    pd.DataFrame(rows).to_csv(tmp_path / "file_changes.csv", index=False, encoding="utf-8-sig")


def test_analyze_dedup_and_ownership(tmp_path):
    """验证跨模块提交、路径归一化和模块内贡献占比。"""
    rows = [
        # Alice 在提交 c1 同时修改 app.py 和 cli.py。
        {"commit_hash": "c1", "author_name": "Alice", "path": "src/flask/app.py"},
        {"commit_hash": "c1", "author_name": "Alice", "path": "src/flask/cli.py"},
        # Alice 另一次改 app.py
        {"commit_hash": "c2", "author_name": "Alice", "path": "src/flask/app.py"},
        # Bob 改 app.py 一次
        {"commit_hash": "c3", "author_name": "Bob", "path": "flask/app.py"},  # 老布局归一
        # Bob 改 helpers.py
        {"commit_hash": "c4", "author_name": "Bob", "path": "src/flask/helpers.py"},
        # 非核心源码应被排除
        {"commit_hash": "c5", "author_name": "Bob", "path": "docs/quickstart.rst"},
        {"commit_hash": "c6", "author_name": "Bob", "path": "flask/testsuite/test_x.py"},
    ]
    _write_fc(tmp_path, rows)

    result = ca.analyze(tmp_path)
    edges = result["edges"]
    pivot = result["pivot"].set_index("author_name")
    ownership = result["ownership"].set_index("module")

    # 去重后：Alice-app=2(c1,c2), Alice-cli=1, Bob-app=1(c3), Bob-helpers=1
    alice_app = edges[(edges.author_name == "Alice") & (edges.module == "app.py")]
    assert alice_app["commits"].iloc[0] == 2
    # docs/testsuite 被排除，不出现在 edges
    assert not edges["module"].isin(["docs/quickstart.rst"]).any()

    # Alice 和 Bob 各有 2 次独立提交；app.py 共涉及 3 次提交，排在第一列。
    assert pivot.index.tolist() == ["Alice", "Bob"]
    assert pivot.columns[0] == "app.py"  # 总提交最高的模块排第一
    assert set(pivot.columns) == {"app.py", "helpers.py", "cli.py"}
    assert pivot.loc["Alice", "app.py"] == 2
    assert pivot.loc["Bob", "helpers.py"] == 1

    # app.py 归属：总 3，Alice 2 (66.7%) > Bob 1
    app = ownership.loc["app.py"]
    assert app["total_commits"] == 3
    assert app["top_contributor"] == "Alice"
    assert app["top_share_pct"] == 66.7
    assert app["n_contributors"] == 2
