"""
collect_git 解析鲁棒性测试。
不依赖真实 git 仓库：monkeypatch run_git 返回构造的 git 输出，
验证元数据 / numstat / name-status 三批的内存关联逻辑，
重点覆盖「git 在 --pretty=format: 下第 2 条起补前导 \\n」导致 hash 匹配失败的回归点。
"""

import src.collect_git as cg


def test_collect_commits_handles_leading_newline_in_meta(monkeypatch, tmp_path):
    """git 会在第 2 条 commit 输出前补 \\n，必须 strip，否则 numstat 关联全丢。"""
    (tmp_path / ".git").write_text("")  # 绕过「不是 git 仓库」的检查
    F, R = cg._F, cg._R

    # 元数据批：2 个 commit，第 2 个前带换行（模拟 git 2.48 的 --pretty=format: 行为）
    meta = (
        F.join(["aaa111", "Alice", "a@x.com", "2020-01-01T00:00:00+00:00", "fix bug", ""])
        + R
        + "\n"
        + F.join(["bbb222", "Bob", "b@x.com", "2020-01-02T00:00:00+00:00", "fix thing", ""])
        + R
    )
    # numstat 批
    ns = (
        f"COMMIT{F}aaa111{R}\n5\t3\tsrc/flask/app.py\n\n"
        f"COMMIT{F}bbb222{R}\n1\t1\tsrc/flask/helpers.py\n"
    )
    # name-status 批
    ns2 = (
        f"COMMIT{F}aaa111{R}\nM\tsrc/flask/app.py\n\nCOMMIT{F}bbb222{R}\nM\tsrc/flask/helpers.py\n"
    )

    def fake_run(repo, args):
        if "--numstat" in args:
            return ns
        if "--name-status" in args:
            return ns2
        return meta  # 元数据批

    monkeypatch.setattr(cg, "run_git", fake_run)
    commits = cg.collect_commits(tmp_path, include_merges=False)

    assert len(commits) == 2
    by_hash = {c.commit_hash: c for c in commits}
    # 两个 hash 都不带前导换行，且都正确关联到文件（修复前第 2 个会是 0 条）
    assert "aaa111" in by_hash
    assert "bbb222" in by_hash
    assert len(by_hash["aaa111"].files) == 1
    assert len(by_hash["bbb222"].files) == 1
    assert by_hash["bbb222"].files[0].path == "src/flask/helpers.py"
    assert by_hash["bbb222"].files[0].status == "M"
