# Flask 开源项目演化分析

本项目结合 [Flask](https://github.com/pallets/flask) 的 Git 历史与 Python 抽象语法树（AST），研究开发活动、贡献者分布、候选缺陷修复热点和代码结构如何随版本演化。仓库包含《开源软件基础》课程项目的分析脚本、测试、数据、图表与报告。

[课程报告终稿（Word）](docs/开源软件基础课程大作业.docx) · [第 4 章 详细实现](docs/04_第4章_详细实现.md) · [第 5 章 测试与验证](docs/05_第5章_测试与验证.md) · [第 4、5 章 LaTeX 源文件](docs/04_05_详细实现与测试.tex)

## 主要发现

实验以 Flask 子模块的 `49943b5a`（2026 年 10 月 30 日）为基准。Git 历史包含 3,832 条非合并提交和 9,489 条文件变更。静态分析选取 11 个发布标签及基准提交，共 12 个源码快照。

| 研究问题 | 观察结果 | 数据与图表 |
| --- | --- | --- |
| 提交由哪些人完成？ | 按规范作者名统计，共有 837 个不同署名。提交量前 20 名贡献者合计占 66.4%。 | [贡献分布](figures/fig_contributors.png) · [模块归属](data/module_ownership.csv) |
| 返回值注解如何演化？ | Flask 1.1.0 的覆盖率为 0.0%，2.0.0 升至 85.7%。基准版本的 358 个函数和方法中有 355 个带返回值注解，覆盖率为 99.2%。 | [版本汇总](data/ast_summary.csv) · [结构演化图](figures/fig_ast_evolution.png) |
| 哪些模块经常出现在候选修复中？ | 统一新旧源码路径后，`app.py` 有 141 次候选修复变更，`helpers.py` 有 62 次，`cli.py` 有 30 次。 | [模块明细](data/bug_hotspots_module.csv) · [年度热力图](figures/fig_bug_module_yearly.png) |
| 候选修复次数与哪些指标相关？ | 在匹配的 19 个模块中，历史候选修复次数与基准版本代码行数、函数数、平均圈复杂度的 Pearson 相关系数分别为 0.775、0.427、0.371。 | [关联数据](data/bug_vs_complexity.csv) · [散点图](figures/fig_bug_vs_complexity.png) |

**如何解读候选修复数**  
关键词规则命中 856 条提交，占 22.3%。团队以固定随机种子 `42` 抽取其中 50 条进行[人工核验](data/bug_accuracy_sample.csv)，确认 20 条为真实修复，另有 30 条误判，[样本精确率](data/bug_accuracy_summary.csv)为 **40.0%**。文档、拼写和持续集成配置的修改也可能命中规则。此次抽样无法估计召回率，误判还可能影响模块排名。相关分析将历史变更次数与单个版本的结构指标配对，不能据此推断因果关系。

## 快速开始

查看[已有数据](data/)和 [10 张图表](figures/)无需运行脚本。完整复现需要 Git、Python 和 Flask 子模块的完整历史。建议使用 Python 3.12，在独立虚拟环境中安装[项目依赖](requirements.txt)。

### 1. 获取项目并准备环境

```bash
git clone --recurse-submodules https://github.com/NorthBridgeAthlon64/flask-evolution-analysis.git
cd flask-evolution-analysis
python -m venv .venv
```

在 Windows PowerShell 中运行 `.\.venv\Scripts\Activate.ps1`，在 macOS 或 Linux 中运行 `source .venv/bin/activate`。如果克隆时未拉取子模块，在项目根目录运行 `git submodule update --init --recursive`。

```bash
python -m pip install -r requirements.txt
```

### 2. 运行测试或复用已有数据

以下操作无需重新采集 Flask 历史。5 个[测试文件](tests/)包含 27 个用例，覆盖 Git 日志关联、数据清洗、AST 特征、热点统计和贡献者归属。

```bash
python -m pytest tests/ -v
python -m src.cli plot --input data --output figures
```

只需重算模块统计时，可分别运行 `python -m src.cli bug --input data --sample 50` 和 `python -m src.cli contributor --input data`。修改统计结果后，再运行绘图命令更新图表。

### 3. 复现完整分析

先核对子模块的提交号。复现报告时，第一条命令的输出应以 `49943b5a` 开头。

```bash
git -C flask-repo rev-parse HEAD
python -m src.cli all
```

`all` 会更新 `data/` 和 `figures/` 中的文件。请保留仓库已有的中间表和人工标注，程序会按提交哈希回填匹配的标注。若更换了 Flask 版本，建议在流水线结束后重新运行 `bug` 和 `plot`，使关联分析使用最新的模块热点表。新增样本需要另行核验。

## 分析流程

[命令行入口](src/cli.py)依次执行以下六个阶段。运行 `python -m src.cli --help` 可查看子命令，运行 `python -m src.cli ast --help` 可查看快照参数。

| 阶段 | 实现 | 主要输出 |
| --- | --- | --- |
| 采集 Git 历史 | [collect_git.py](src/collect_git.py) | [提交记录](data/commits.jsonl)、[版本标签](data/tags.json) |
| 清洗数据并识别候选修复 | [clean_data.py](src/clean_data.py) | [提交表](data/commits.csv)、[文件变更表](data/file_changes.csv) |
| 提取 AST 指标 | [ast_analyzer.py](src/ast_analyzer.py) | [模块指标](data/ast_modules.csv)、[版本汇总](data/ast_summary.csv) |
| 统计修复热点与相关性 | [bug_analysis.py](src/bug_analysis.py) | [年度趋势](data/bug_trend_yearly.csv)、[模块关联表](data/bug_vs_complexity.csv) |
| 分析贡献者与模块归属 | [contributor_analysis.py](src/contributor_analysis.py) | [贡献者与模块的提交次数](data/contributor_module.csv)、[归属集中度](data/module_ownership.csv) |
| 绘制分析图表 | [charts.py](src/plot/charts.py) | [PNG 图表](figures/) |

## 报告与方法

- [报告文档](docs/)收录课程报告终稿、分章 Markdown 与 LaTeX 源文件。
- [总体设计](docs/03_第3章_总体设计.md)和[架构图](report/architecture_pipeline.png)说明各阶段的输入、输出和依赖关系。
- [详细实现](docs/04_第4章_详细实现.md)给出指标定义和计算方法。[测试与验证](docs/05_第5章_测试与验证.md)列出测试用例、人工标注规则及抽样限制。
- 编译第 4、5 章时，进入 `docs/`，使用含 `ctex` 的 TeX 发行版连续运行两次 `xelatex 04_05_详细实现与测试.tex`，以更新交叉引用。
