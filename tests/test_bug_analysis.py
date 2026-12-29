"""
bug_analysis 模块单元测试
=========================
覆盖：路径归一化、疑似误判标记、Bug-AST 关联计算（用临时 CSV 验证）。
"""

from pathlib import Path

import pandas as pd

from src.bug_analysis import (
    normalize_module,
    is_likely_false_positive,
    analyze_correlation,
)


# ---------------------------------------------------------------------------
# normalize_module
# ---------------------------------------------------------------------------


def test_normalize_module_merges_layouts():
    """新老布局应归一到同一模块名。"""
    assert normalize_module("src/flask/app.py") == "app.py"
    assert normalize_module("flask/app.py") == "app.py"


def test_normalize_module_early_single_file():
    """早期单文件 flask.py 归入 app 模块。"""
    assert normalize_module("flask.py") == "app.py"


def test_normalize_module_keeps_subpackages():
    assert normalize_module("src/flask/json/provider.py") == "json/provider.py"


def test_normalize_module_excludes_tests_and_examples():
    assert normalize_module("src/flask/tests/test_x.py") is None
    assert normalize_module("flask/testsuite/basic.py") is None
    assert normalize_module("flask/examples/tutorial/views.py") is None


def test_normalize_module_excludes_non_core():
    assert normalize_module("docs/api.rst") is None
    assert normalize_module("setup.py") is None
    assert normalize_module("CHANGES.rst") is None
    assert normalize_module("src/flask/typing.pyi") is None  # 非 .py


def test_normalize_module_windows_path():
    assert normalize_module("src\\flask\\app.py") == "app.py"


# ---------------------------------------------------------------------------
# is_likely_false_positive
# ---------------------------------------------------------------------------


def test_fp_flag_catches_doc_typo_ci():
    assert is_likely_false_positive("fix typo in README") is True
    assert is_likely_false_positive("Fixed wording") is True
    assert is_likely_false_positive("Fix pre-commit cache key in GitHub Actions") is True
    assert is_likely_false_positive("bump version to 3.0") is True
    assert is_likely_false_positive("fix syntax error and typo in quickstart.rst") is True


def test_fp_flag_keeps_real_bug():
    assert is_likely_false_positive("fix response bases order") is False
    assert is_likely_false_positive("fix windows failure to remove temp file") is False
    assert is_likely_false_positive("removed bug in memory sqlite uri") is False


# ---------------------------------------------------------------------------
# analyze_correlation
# ---------------------------------------------------------------------------


def test_analyze_correlation(tmp_path: Path):
    """用临时 CSV 验证关联计算：行数/复杂度与 Bug 次数完全正相关时 r=1。"""
    # 让 line_count / total_functions / avg_complexity 三者成比例，
    # 这样 bug 与每个指标都严格线性相关，r 应等于 1.0
    ast = pd.DataFrame(
        [
            {
                "version": "HEAD",
                "name": "src/flask/app.py",
                "line_count": 300,
                "total_functions": 30,
                "avg_complexity": 3.0,
                "avg_function_lines": 10.0,
            },
            {
                "version": "HEAD",
                "name": "src/flask/helpers.py",
                "line_count": 200,
                "total_functions": 20,
                "avg_complexity": 2.0,
                "avg_function_lines": 10.0,
            },
            {
                "version": "HEAD",
                "name": "src/flask/tiny.py",
                "line_count": 100,
                "total_functions": 10,
                "avg_complexity": 1.0,
                "avg_function_lines": 10.0,
            },
            # 非 HEAD 版本应被忽略
            {
                "version": "3.0.0",
                "name": "src/flask/app.py",
                "line_count": 900,
                "total_functions": 28,
                "avg_complexity": 3.0,
                "avg_function_lines": 32.0,
            },
            # 无函数的模块应被过滤
            {
                "version": "HEAD",
                "name": "src/flask/typing.py",
                "line_count": 63,
                "total_functions": 0,
                "avg_complexity": 0.0,
                "avg_function_lines": 0.0,
            },
        ]
    )
    bug = pd.DataFrame(
        [
            {"module": "app.py", "bug_fix_count": 90, "bug_fix_commits": 80},
            {"module": "helpers.py", "bug_fix_count": 60, "bug_fix_commits": 50},
            {"module": "tiny.py", "bug_fix_count": 30, "bug_fix_commits": 25},
            {"module": "typing.py", "bug_fix_count": 5, "bug_fix_commits": 5},
        ]
    )
    ast.to_csv(tmp_path / "ast_modules.csv", index=False)
    bug.to_csv(tmp_path / "bug_hotspots_module.csv", index=False)

    result = analyze_correlation(tmp_path)

    # typing.py 被过滤（无函数），只剩 3 个模块
    assert len(result) == 3
    assert set(result["module"]) == {"app.py", "helpers.py", "tiny.py"}

    # 行数与 Bug 次数完全线性 → r=1
    assert result["corr_bug_lines"].iloc[0] == 1.0
    # 复杂度与 Bug 次数完全线性 → r=1
    assert result["corr_bug_complexity"].iloc[0] == 1.0
    # 相关系数列存在且为有限数值
    assert pd.notna(result["corr_bug_funcs"].iloc[0])
