"""
clean_data 模块单元测试
======================
覆盖：Bug 修复判定规则、作者别名归一化、clean() 输出结构。
"""

import pandas as pd

from src.clean_data import detect_bug_fix, normalize_authors, clean


# ---------------------------------------------------------------------------
# detect_bug_fix
# ---------------------------------------------------------------------------


def test_detect_bug_fix_true_positives():
    """命中关键词的真实 Bug 修复应被判为 True。"""
    subjects = [
        "fix login redirect bug",
        "Fix response bases order",
        "fixed #3738 crash on startup",
        "Fix windows failure to remove temp file",
        "regression in request parsing",
        "closes #1234",
        "resolves #56",
        "hotfix for session expiry",
    ]
    for s in subjects:
        assert detect_bug_fix(s) is True, f"应判为 Bug 修复: {s!r}"


def test_detect_bug_fix_non_bug_excluded():
    """含排除词的提交应被判为 False（即使含 fix 字样）。"""
    assert detect_bug_fix("bump version to 2.0") is False
    assert detect_bug_fix("update dependencies") is False
    assert detect_bug_fix("merge pull request #100") is False
    assert detect_bug_fix("revert bad commit") is False
    assert detect_bug_fix("chore: clean up") is False


def test_detect_bug_fix_irrelevant_subject():
    """不含任何关键词的普通提交应为 False。"""
    assert detect_bug_fix("refactor routing module") is False
    assert detect_bug_fix("add new documentation page") is False
    assert detect_bug_fix("") is False
    assert detect_bug_fix(None) is False


def test_detect_bug_fix_typo_still_detected():
    """'fix typo' 命中 fix，会被判为 Bug——这是已知局限，由后续准确率抽样修正。"""
    assert detect_bug_fix("fix typo in README") is True


# ---------------------------------------------------------------------------
# normalize_authors
# ---------------------------------------------------------------------------


def test_normalize_authors_picks_most_frequent_name():
    """同一 email 多个 name 时，选出现次数最多的作为规范名。"""
    records = [
        {"author_email": "a@example.com", "author_name": "Alice"},
        {"author_email": "a@example.com", "author_name": "Alice"},
        {"author_email": "a@example.com", "author_name": "A. Smith"},
        {"author_email": "b@example.com", "author_name": "Bob"},
    ]
    mapping = normalize_authors(records)
    assert mapping["a@example.com"] == "Alice"
    assert mapping["b@example.com"] == "Bob"


def test_normalize_authors_email_lowercased():
    mapping = normalize_authors(
        [
            {"author_email": "A@Example.COM", "author_name": "Alice"},
        ]
    )
    assert "a@example.com" in mapping


# ---------------------------------------------------------------------------
# clean
# ---------------------------------------------------------------------------


def _sample_records():
    return [
        {
            "commit_hash": "aaa",
            "author_name": "Alice",
            "author_email": "a@x.com",
            "author_date": "2021-01-01T00:00:00+00:00",
            "subject": "fix crash in app",
            "files": [
                {"path": "src/flask/app.py", "status": "M", "additions": 5, "deletions": 2},
            ],
        },
        {
            "commit_hash": "bbb",
            "author_name": "Bob",
            "author_email": "b@x.com",
            "author_date": "2021-02-01T00:00:00+00:00",
            "subject": "add docs",
            "files": [
                {"path": "docs/api.rst", "status": "A", "additions": 10, "deletions": 0},
            ],
        },
    ]


def test_clean_output_structure():
    commits_df, fc_df = clean(_sample_records())

    assert list(commits_df.columns)[:1] == ["commit_hash"]
    assert "is_bug_fix" in commits_df.columns
    assert len(commits_df) == 2
    assert commits_df["is_bug_fix"].tolist() == [True, False]
    # 按日期升序
    assert commits_df.iloc[0]["commit_hash"] == "aaa"

    assert len(fc_df) == 2
    assert fc_df.iloc[0]["path"] == "src/flask/app.py"
    assert bool(fc_df.iloc[0]["is_bug_fix"]) is True


def test_clean_empty_input():
    commits_df, fc_df = clean([])
    assert len(commits_df) == 0
    assert len(fc_df) == 0
