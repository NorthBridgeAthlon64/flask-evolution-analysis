# 开发与复现指南

项目使用 Python 分析 Flask 的提交记录和源码快照。分析环境的安装步骤见 [README](README.md#运行与复现)。以下命令均在已激活虚拟环境的项目根目录运行。

## 检查代码格式

[EditorConfig](.editorconfig) 为 Python 文件约定 UTF-8、LF 和四空格缩进。[Ruff](ruff.toml) 负责统一引号、换行和多行表达式，目标行宽为 100 个字符。Ruff 仅用于开发，运行分析时无需安装。

```bash
python -m pip install ruff==0.16.3
python -m ruff format --check src tests
```

需要自动排版时，运行 `python -m ruff format src tests`。通过 `git diff` 查看变更。建议将批量排版和统计逻辑变更分开提交，便于审查。

## 验证变更

```bash
python -m pytest tests/ -q
git diff --check
git status --short
```

修改图表时，可用已有 CSV 在独立目录重绘，逐张与 [figures/](figures/) 中的图对照。

```bash
python -m src.cli plot --input data --output build/figures
```

| 修改范围 | 重点检查 |
| --- | --- |
| Git 采集与数据清洗 | 核对子模块版本、提交哈希、文件路径和作者日期。 |
| AST 分析 | 对照相同版本的函数数、返回值注解覆盖率和平均复杂度。 |
| 修复候选识别 | 对照抽样哈希、人工标签与判断理由，核对精确率的分母。 |
| 贡献者分析与绘图 | 确认计数单位、模块范围、排序和图例与报告说明一致。 |

## 保留实验基准

`python -m src.cli all` 会更新 `data/` 和 `figures/`。完整复现实验宜使用单独的仓库副本，通过 `git -C flask-repo rev-parse --short=8 HEAD` 核对基准提交 `49943b5a`。

改变 `bug --sample` 的样本量前，请在实验副本外留存 `data/bug_accuracy_sample.csv` 和 `data/bug_accuracy_summary.csv`。当前程序只从上一次样本表按哈希回填人工标注，缩小样本后再扩大可能丢失原有备注和标签。

提交说明建议写清改动原因、验证命令和结果。若统计值或图表发生变化，注明涉及的指标、版本和报告章节，便于复核。
