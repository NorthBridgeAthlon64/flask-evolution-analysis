"""
ast_analyzer 模块单元测试
=========================
覆盖纯函数：代码行统计、源码解析（类/函数/异步/注解/复杂度）。
不依赖 Git 仓库，直接传入源码字符串。
"""

from src.ast_analyzer import count_code_lines, analyze_source


SAMPLE = """
def add(a: int, b: int) -> int:
    return a + b


async def fetch(x):
    if x:
        return x


class Foo:
    def bar(self):
        for i in range(3):
            pass
"""


def test_count_code_lines_excludes_blank_and_comment():
    assert count_code_lines("a = 1\n# comment\n\nb = 2") == 2
    assert count_code_lines("") == 0
    assert count_code_lines("# only comment\n\n") == 0


def test_count_code_lines_sample():
    # SAMPLE 中的非空非注释行：def/return(2)、async def/if/return(3)、class/def/for/pass(4) = 9
    assert count_code_lines(SAMPLE) == 9


def test_analyze_source_class_and_functions():
    classes, module_fns = analyze_source(SAMPLE)

    assert len(classes) == 1
    assert classes[0].name == "Foo"
    assert len(classes[0].methods) == 1
    assert classes[0].methods[0].name == "bar"

    names = {f.name for f in module_fns}
    assert names == {"add", "fetch"}


def test_analyze_source_annotations():
    _, module_fns = analyze_source(SAMPLE)
    add = next(f for f in module_fns if f.name == "add")
    assert add.has_return_annotation is True
    assert add.total_params == 2        # a, b（不含 self/cls）
    assert add.typed_params == 2       # 两个都带注解


def test_analyze_source_async():
    _, module_fns = analyze_source(SAMPLE)
    fetch = next(f for f in module_fns if f.name == "fetch")
    assert fetch.is_async is True
    assert fetch.has_return_annotation is False
    assert fetch.total_params == 1


def test_analyze_source_complexity():
    """圈复杂度近似：基础 1，每个 if/for 等 +1。"""
    classes, module_fns = analyze_source(SAMPLE)
    add = next(f for f in module_fns if f.name == "add")
    fetch = next(f for f in module_fns if f.name == "fetch")
    bar = classes[0].methods[0]

    assert add.complexity == 1      # 无分支
    assert fetch.complexity == 2    # +1 (if)
    assert bar.complexity == 2      # +1 (for)
    assert bar.is_method is True
    assert bar.total_params == 0    # self 不计入


def test_analyze_source_private_function():
    src = "def _helper():\n    pass\n"
    _, fns = analyze_source(src)
    assert fns[0].is_private is True
