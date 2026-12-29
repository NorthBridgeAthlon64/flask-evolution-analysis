# Flask 开源项目演化分析

这套 Python 命令行工具分析 Web 框架 [Flask](https://github.com/pallets/flask) 从 2010 年至 2026 年的开发历史。它把 Git 提交记录与不同版本的源码关联起来，帮助读者找到反复修改的模块、了解谁在维护这些代码，并追踪框架的接口和复杂度如何变化。

**Flask 的代码规模变化很小时，框架内部发生了什么？** 从 1.1.0 到 2.0.0，核心源码从 6,038 行变为 6,028 行，总量只差 10 行。同期，写明返回值类型的函数和方法却从 0% 增至 85.7%。只看提交量和代码行数，很容易错过这次变化。

运行 `python -m src.cli all` 后，程序会从 Git 中提取每次提交涉及的文件和作者，再用 Python 抽象语法树（AST）统计各版本的函数、类型注解和控制流。分析结果以 [CSV 数据表](data/) 和 [10 张图表](figures/) 的形式保存，仓库中已有一份可直接查看的结果。

[数据分析](#数据分析) · [运行与复现](#运行与复现) · [结果文件](#结果文件) · [完整报告](docs/开源软件基础课程大作业.docx)

## 数据分析

分析范围为 2010 年 4 月至 2026 年 10 月，共 **3,832 条非合并提交、9,489 条文件变更**。源码分析选取从 Flask 0.12 到 3.1.3 的 11 个发布标签，加上仓库固定的基准提交 `49943b5a`，共 12 个快照。图表中的 `HEAD` 指该基准提交。

### 经常出现在修复提交中的模块，代码也更复杂吗？

程序通过 `fix`、`bug`、`regression` 等关键词筛选可能修复缺陷的提交，再统一新旧目录中的文件路径。例如，`flask/app.py` 和 `src/flask/app.py` 都归入 `app.py`。下表列出[候选修复提交最多的三个模块](data/bug_hotspots_module.csv)。提交次数取自完整历史，代码行数和复杂度取自基准版本。

| 核心模块 | 涉及该模块的提交 | 其中的候选修复提交 | 代码行数 | 函数平均圈复杂度 |
| --- | ---: | ---: | ---: | ---: |
| `app.py` | 598 | 141 | 1,280 | 3.82 |
| `helpers.py` | 294 | 62 | 510 | 2.05 |
| `cli.py` | 185 | 30 | 825 | 3.82 |

这里用分支、循环等控制流节点估算函数的圈复杂度。`app.py` 和 `cli.py` 的平均值都约为 3.82，前者涉及的候选修复提交却是后者的 4.7 倍。理解这一差距要考虑开发历史。涉及 `app.py` 的提交总数也更多，其中还包含 Flask 早期单文件 `flask.py` 的变更。

![19 个核心模块的候选修复变更次数与平均圈复杂度、代码行数的关系](figures/fig_bug_vs_complexity.png)

图中每个点代表一个模块。对[能匹配到源码指标的 19 个模块](data/bug_vs_complexity.csv)，候选修复变更次数与代码行数的 Pearson 相关系数为 **0.775**，与函数平均圈复杂度的相关系数为 **0.371**。去掉右图中最显眼的 `app.py` 后，前一个系数降到 **0.402**。可见，少数大模块会明显影响整体结果，不能据此断定代码越长就越容易出错。

> **这些数字能代表多少真实缺陷？** 关键词规则命中 856 条提交，占全部提交的 22.3%。从中随机抽取 50 条[逐条核验](data/bug_accuracy_sample.csv)，只有 20 条修复了功能缺陷，样本精确率为 **40.0%**。例如，`fix typo` 也会命中规则。图中的次数适合用来筛选值得进一步检查的模块，真实缺陷数量仍需结合具体改动判断。

### Flask 从哪个版本开始广泛使用类型注解？

在选取的快照中，返回值类型注解覆盖率有两次明显上升。第一次出现在 1.1.0 到 2.0.0 之间，第二次出现在 3.0.0 到 3.0.1 之间。

| Flask 版本 | 函数与方法数 | 返回值注解覆盖率 | 平均圈复杂度 |
| --- | ---: | ---: | ---: |
| 1.1.0 | 326 | 0.0% | 2.49 |
| 2.0.0 | 322 | 85.7% | 2.42 |
| 3.0.0 | 327 | 90.5% | 2.39 |
| 3.0.1 | 332 | 98.8% | 2.38 |
| `49943b5a` | 358 | 99.2% | 2.37 |

到基准版本，358 个函数和方法中有 355 个标明了返回值类型。同期平均圈复杂度变化较小。可在[全部版本数据](data/ast_summary.csv)中核对各项指标，或通过[模块热力图](figures/fig_ast_module_heatmap.png)查看哪些模块先完成了注解迁移。

### 开发节奏和贡献者分布如何变化？

![Flask 从 2010 年到 2026 年 10 月的月度非合并提交量](figures/fig_development_activity.png)

按[年度统计](data/bug_trend_yearly.csv)，2010 年有 521 条非合并提交，2020 年降至 162 条，2021 年回升至 267 条，2025 年为 51 条。2026 年只统计到 10 月 30 日。提交次数反映开发频率，单次改动的规模还需结合[文件变更记录](data/file_changes.csv)判断。

统一同一邮箱下的不同署名后，共得到 837 个作者名，[前 20 名贡献者](figures/fig_contributors.png)完成了 66.4% 的提交。按模块拆分后，`app.py` 提交最多的是 Armin Ronacher（226 次），`cli.py` 则是 David Lord（73 次）。[贡献者与模块关系图](figures/fig_contributor_module.png)展示了不同模块的历史贡献分布。

## 运行与复现

准备好 Git 和 Python 3.12，完成环境安装后，可选择用现有数据重绘图表，或从 Flask 的 Git 历史重新计算。

### 安装依赖

```bash
git clone https://github.com/NorthBridgeAthlon64/flask-evolution-analysis.git
cd flask-evolution-analysis
python -m venv .venv
```

Windows PowerShell 用户运行 `.\.venv\Scripts\Activate.ps1`，macOS 或 Linux 用户运行 `source .venv/bin/activate`。激活环境后安装依赖。

```bash
python -m pip install -r requirements.txt
```

### 用已有数据重绘图表

这条路径无需下载 Flask 源码。以下命令运行 27 个单元测试，并将 10 张图另存到 `build/figures/`，方便与仓库原图对照。

```bash
python -m pytest tests/ -q
python -m src.cli plot --input data --output build/figures
```

打开 `build/figures/fig_bug_vs_complexity.png` 查看上文的散点图。若中文显示为方框，请确认 Matplotlib 能找到微软雅黑或黑体。

### 从 Flask 的 Git 历史重新计算

完整分析需要 Flask 的历史提交和版本标签。下面的命令会检出项目固定的 Flask 子模块，并依次执行采集、清洗、源码分析、修复热点统计、贡献者分析和绘图。

```bash
git submodule update --init --recursive
git -C flask-repo rev-parse --short=8 HEAD
python -m src.cli all
```

第二条命令应输出 `49943b5a`。最后一条命令会更新 `data/` 和 `figures/`，请保留仓库自带的中间表和人工标注。程序按提交哈希回填已有标注。若更换 Flask 基准版本，需在完整运行后再执行 `python -m src.cli bug --input data --sample 50` 和 `python -m src.cli plot --input data --output figures`，让关联分析和图表读取最新的热点表。

### 核对分析结果

在项目根目录启动 Python，运行以下代码可复算上文的相关系数，并检查单个模块对结果的影响。

```python
import pandas as pd

modules = pd.read_csv("data/bug_vs_complexity.csv")
rest = modules[modules["module"] != "app.py"]

for df in (modules, rest):
    fixes = df["bug_fix_count"]
    print(len(df), round(fixes.corr(df["line_count"]), 3),
          round(fixes.corr(df["avg_complexity"]), 3))
```

输出的三列依次为模块数、与代码行数的相关系数、与平均圈复杂度的相关系数。

```text
19 0.775 0.371
18 0.402 0.045
```

## 结果文件

| 要查看的内容 | 数据 | 图表 |
| --- | --- | --- |
| 开发活动与文件修改 | [提交明细](data/commits.csv) | [文件修改热点](figures/fig_file_hotspots.png) |
| 版本间的代码结构变化 | [模块指标](data/ast_modules.csv) | [六项结构指标](figures/fig_ast_evolution.png) |
| 候选修复的时间分布 | [分年模块统计](data/bug_module_yearly.csv) | [模块年度热力图](figures/fig_bug_module_yearly.png) |
| 贡献者的模块分工 | [模块贡献占比](data/module_ownership.csv) | [贡献分布](figures/fig_contributor_module.png) |

[命令行入口](src/cli.py) · [单元测试](tests/) · [分析流程图](report/architecture_pipeline.png) · [详细实现](docs/04_第4章_详细实现.md) · [测试与验证](docs/05_第5章_测试与验证.md) · [LaTeX 源文件](docs/04_05_详细实现与测试.tex)
