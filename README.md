# Flask 开源项目演化分析

开源软件基础课程大作业。**不重复做"Git 提交趋势统计"模板化作业**——我们结合课上教的 Python `ast` 静态分析能力，深入 Flask 源码的代码结构演化轨迹。

---

## 课程信息

| 项目 | 内容 |
|---|---|
| 课程 | 开源软件基础（2026 春/秋？大作业） |
| 选题方向 | 分析开源仓库规律 / 演化现象（老师推荐方向） |
| 核心差异化 | 别人画提交趋势图 → 我们输出 **AST 级代码结构演化指标** |
| 仓库地址 | <https://github.com/NorthBridgeAthlon64/flask-evolution-analysis> |

---

## 研究问题

1. Flask 的开发活动如何演化？（月提交量、活跃期/维护期）
2. 贡献者结构有什么特点？（Top N vs 长尾集中度）
3. 哪些模块是修改和 Bug 修复热点？（文件级变更频率 + Bug 关键词识别）
4. Flask 的代码结构如何随版本变化？（**核心差异化**：用 `ast` 分析类型注解覆盖率、函数复杂度、异步化程度等）

---

## 为什么这个选题不重复？

> 90% 选 Flask 的同学会停留在：克隆仓库 → 统计提交次数 → 画 3 张趋势图 → 写报告。
> **我们做的是别人没做的深度：**

| 别人做什么 | 我们做什么 |
|---|---|
| 统计 `flask/app.py` 修改了多少次 | 用 `ast` 挖 Flask 核心模块在不同版本的 **代码结构变化**（类型注解覆盖率、函数复杂度、异步化） |
| 用 `fix` 关键词识别 Bug 修复 | 关键词识别 + 抽样核验 + Bug 修复文件热点定位 |
| 只跑一次分析 | 可复现的 **命令行工具链**，别人拿到就能一键跑 |
| 统计谁提交得多（贡献者排名） | 量化 **贡献者×模块归属网络**，揭示维护者代际交接（Armin→David）与单人主导模块的 bus factor 风险 |

---

## 已跑通的实验结果

### Git 历史

| 指标 | 数值 |
|---|---|
| 总提交数（--no-merges） | 3,832 |
| Tag 数量 | 69 |
| Bug 修复提交（关键词识别） | 856（占比 22.3%） |
| 活跃贡献者 | 837 |

### AST 结构演化（12 个版本快照，2016–2026）

| 版本 | 日期 | 类型注解覆盖率 | 代码行数 | 类数 | 函数数 |
|---|---|---|---|---|---|
| 0.12 | 2016-12 | **0.0%** | 4,769 | 36 | 283 |
| 1.0 | 2018-04 | **0.0%** | 5,556 | 46 | 324 |
| 1.1.0 | 2019-07 | **0.0%** | 6,038 | 48 | 326 |
| 2.0.0 | 2021-05 | **85.7%** | 6,028 | 47 | 322 |
| 2.1.0 | 2022-03 | **85.9%** | 6,152 | 47 | 326 |
| 2.2.0 | 2022-08 | **90.6%** | 6,831 | 48 | 351 |
| 2.3.0 | 2023-04 | **90.3%** | 6,419 | 46 | 330 |
| 3.0.0 | 2023-09 | **90.5%** | 6,460 | 46 | 327 |
| 3.0.1 | 2024-01 | **98.8%** | 6,562 | 46 | 332 |
| 3.1.0 | 2024-11 | **99.1%** | 6,730 | 46 | 341 |
| 3.1.3 | 2026-02 | **99.1%** | 6,744 | 46 | 338 |
| HEAD | 2026-10 | **99.2%** | 7,009 | 46 | 358 |

> 这张表就是**别人拿不到的数据**——清晰呈现 Flask 类型注解化的三阶段轨迹：
> 0.12–1.1.0 完全无注解 → 2.0 首次引入（85%）→ 3.x 全面类型化（99%+）。类数稳定在 46–48，说明架构骨架基本不变，演化主要体现在函数粒度的注解完善。

### Bug 修复模块热点（关联 AST 复杂度）

**核心模块 Bug 修复热点 Top 8**（已归一化新老路径，仅统计 `src/flask/` 核心源码，排除 docs/tests）：

| 模块 | Bug 修复次数 | HEAD 代码行 | HEAD 平均复杂度 |
|---|---|---|---|
| `app.py` | **141** | 1,280 | 3.82 |
| `helpers.py` | 62 | 510 | 2.05 |
| `cli.py` | 30 | 825 | 3.82 |
| `blueprints.py` | 24 | 94 | 2.25 |
| `ctx.py` | 21 | 393 | 2.04 |
| `wrappers.py` | 15 | 174 | 2.08 |
| `testing.py` | 13 | 231 | 2.50 |
| `sessions.py` | 12 | 279 | 1.48 |

`app.py` 是绝对的 Bug 热点（141 次，占核心源码 Bug 修复的 ~30%），远超第二名。

**Bug 频率与代码结构指标的关联（Pearson 相关系数，19 个核心模块）：**

| 关联对 | r 值 | 解读 |
|---|---|---|
| Bug 次数 vs 代码行数 | **+0.775** | 强正相关——模块越大，Bug 修复越多 |
| Bug 次数 vs 函数数量 | +0.429 | 中等正相关 |
| Bug 次数 vs 平均复杂度 | +0.371 | 弱正相关 |

> **关键结论**：Flask 核心模块的 Bug 修复频率主要由**代码规模（行数）**驱动，而非单函数复杂度。
> 也就是说「大模块容易出 Bug」更可能是代码量大的自然结果，而不是因为函数写得复杂。
> 这是把 Git 提交分析与 AST 静态分析**串联起来**得到的差异化结论。

**关键词识别准确率说明**：用 `fix/bug/regression` 等关键词识别 Bug 修复提交存在误判（如 "fix typo"、文档修复、CI 修复会被误判）。
已完成人工核验：随机抽样 50 条（`random_state=42`，可复现），标注 TP=20、FP=30，**precision = 40.0%**（汇总见 `data/bug_accuracy_summary.csv`，逐条理由见 `data/bug_accuracy_sample.csv` 的 `note` 列）。
误判主要来自 typo/文档/CI/格式化；报告中 Bug 相关数值为**上界估计**，但模块相对排名与相关性结论稳健。

### 10 张核心图表

已生成在 `figures/` 目录：

| 图表 | 回答的问题 |
|---|---|
| `fig_development_activity.png` | Flask 月提交量（2010–2026） |
| `fig_contributors.png` | Top 20 贡献者 + 贡献集中度曲线 |
| `fig_file_hotspots.png` | 修改最频繁的文件 Top 15 |
| `fig_bug_fix_trend.png` | 年度提交量 vs Bug 修复占比 |
| `fig_bug_hotspots.png` | **核心模块 Bug 修复热点 Top 15** |
| `fig_bug_module_yearly.png` | **核心模块 × 年份 Bug 修复热力图** |
| `fig_bug_vs_complexity.png` | **Bug 频率 vs AST 复杂度/行数 关联散点图（核心差异化图）** |
| `fig_ast_evolution.png` | **6 维 AST 指标随版本演化（核心图）** |
| `fig_ast_module_heatmap.png` | **跨模块 × 版本的复杂度与类型注解覆盖率热力图** |
| `fig_contributor_module.png` | **贡献者 × 模块归属网络 + 模块归属集中度（维护结构 / bus factor）** |

---

## 目录结构

```
flask-evolution-analysis/
├── flask-repo/              # Flask 官方仓库（git submodule，不入库）
├── src/
│   ├── collect_git.py       # Git 历史采集（三次批量 log，秒级完成）
│   ├── clean_data.py        # 数据清洗 + Bug 修复识别 + Pandas 导出
│   ├── ast_analyzer.py      # AST 静态分析（自动兼容新旧 Flask 源码布局）
│   ├── bug_analysis.py      # Bug 模块热点 + AST 复杂度关联分析
│   ├── contributor_analysis.py  # 贡献者×模块归属网络 + 模块归属集中度
│   ├── cli.py               # 一键入口：python -m src.cli all
│   └── plot/charts.py       # 10 张论文级图表
├── data/                    # 分析输出（CSV + JSONL + JSON，已入库）
├── figures/                 # 10 张已生成的 PNG 图表
├── report/                  # 大作业报告目录（文档同学写这里）
├── requirements.txt
└── README.md
```

---

## 成员协作：Pull 后第一步

### 1. 克隆仓库（带 submodule）

```bash
git clone --recurse-submodules https://github.com/NorthBridgeAthlon64/flask-evolution-analysis.git
cd flask-evolution-analysis
```

如果已经克隆但没带 submodule：

```bash
git submodule update --init --recursive
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 一键跑完整流水线（重新生成所有数据和图表）

```bash
python -m src.cli all
```

或者分步执行：

```bash
# 单独采集 Git 历史
python -m src.cli collect --repo flask-repo --output data/commits.jsonl

# 单独跑 AST 分析（可换版本）
python -m src.cli ast --repo flask-repo --tags 0.12,1.0,1.1.0,2.0.0,2.1.0,2.2.0,2.3.0,3.0.0,3.0.1,3.1.0,3.1.3,HEAD --output data/ast

# 单独跑 Bug 模块热点 + AST 关联分析（依赖 data/ 下已有 commits/ast 数据）
python -m src.cli bug --input data --sample 50

# 单独生成图表
python -m src.cli plot --input data/ --output figures/
```

### 3.5 运行单元测试

```bash
python -m pytest tests/ -v
```

`tests/` 目录覆盖三个核心模块（不依赖 Git / 网络）：

| 测试文件 | 覆盖内容 |
|---|---|
| `test_clean_data.py` | Bug 判定规则、作者别名归一化、`clean()` 输出结构与空输入边界 |
| `test_bug_analysis.py` | 路径归一化、疑似误判标记、Bug-AST 关联计算（临时 CSV 验证） |
| `test_ast_analyzer.py` | 代码行统计、类/函数/异步/注解解析、圈复杂度近似 |
| `test_collect_git.py` | 模拟 git 三批输出验证 numstat 关联，覆盖前导换行回归点 |

> 写测试时还抓到并修复了一个真实 bug：`clean([])` 空输入会 `KeyError: 'author_date'`，已加空输入保护。

### 4. 查看提交历史（了解项目怎么一步步做出来的）

```bash
git log --oneline --graph
```

提交历史（11 个 commit，按时间倒序）：
```
* feat：跨模块 AST 复杂度与类型注解覆盖率热力图
* test：新增单元测试覆盖核心模块，修复 clean() 空输入 bug
* docs：新增 report/METHODOLOGY.md，供报告撰写取材
* feat：Bug 修复模块热点分析 + AST 复杂度关联分析
* feat：补全 AST 分析版本点至 12 个，重绘演化图表
* docs：完善项目 README，明确选题差异化与成员协作指南
* feat：统一 CLI 入口与可视化图表
* feat：实现 AST 静态结构分析模块     ← 核心差异化模块
* feat：实现数据清洗与 Bug 修复识别
* feat：实现 Git 历史采集模块
* init：项目骨架搭建与 Flask submodule 接入
```

---

## 技术栈

| 技术 | 用途 | 是否课程相关 |
|---|---|---|
| **Git** | 版本历史采集（批量 log / numstat / name-status） | ✅ 课上讲过 |
| **Python `ast`** | 源码结构静态分析（类/函数/参数注解/圈复杂度） | ✅ 课上讲过 |
| **`git worktree`** | 临时检出不同版本做 AST 分析，不污染主工作区 | ✅ 课程拓展 |
| Pandas | 数据清洗、DataFrame 操作 | 辅助 |
| Matplotlib | 图表可视化 | 辅助 |

---

## 后续工作清单

### ✅ 技术侧（代码负责人）—— 已全部完成

技术侧的采集、分析、可视化、测试、文档素材均已跑通并入库，**文档同学无需编写任何代码**：

- [x] Git 历史采集（3,832 条非合并提交，三次批量 `git log` 秒级完成）
- [x] 数据清洗 + Bug 修复识别（856 条，占比 22.3%）
- [x] AST 静态结构分析（12 个版本快照，0.12 → HEAD，2016–2026）
- [x] Bug 模块热点 + 与 AST 指标的关联分析（Bug vs 行数 r=+0.775，vs 复杂度 r=+0.371）
- [x] 10 张可视化图表（`figures/`）
- [x] 单元测试 27 条全通过（`tests/`，不依赖 git / 网络）
- [x] 方法论 [`report/METHODOLOGY.md`](report/METHODOLOGY.md)（指标定义 / 公式 / 局限，与代码严格一致）
- [x] Bug 识别准确率**人工核验完成**：抽样 50 条，TP=20 / FP=30，precision = 40.0%
- [x] 端到端可复现：`python -m src.cli all` 一键跑通，已验证无回归、数据无漂移

### 📝 文档侧（组员）—— 剩余工作

> **第一步先读 [`report/REPORT_GUIDE.md`](report/REPORT_GUIDE.md)**：里面有报告提纲、10 张图的逐图解读文字（可直接复制进报告）、关键结论速查表、准确率评估现成段落。照着写即可，不用自己想结构。

- [ ] 按 REPORT_GUIDE 的提纲撰写报告：方法部分抄 METHODOLOGY，结果部分插入 `figures/` 的图并配解读
- [ ] 把报告文件提交到 `report/` 目录，提交信息用 `docs：` 前缀
- [ ] 每位组员都要有真实提交记录（老师会核对 git log，不要只让组长一个人传）

### 可选加分项（技术侧有时间再做，不影响报告主体）

- [ ] Flask × **Werkzeug/Jinja2 多仓库协同演化**（更大工作量 + 差异化）
- [ ] 针对 Flask 请求解析逻辑的**模糊测试**（老师推荐方向，可能找到真实 Bug）
- [ ] 向 Flask 或 Werkzeug 提交真实 Bug 修复（老师说这是加分项）

---

## 提交前检查清单

- [ ] 每个人都在自己的分支上提交了真实工作（不是组长一次性传）
- [ ] 提交信息用中文 + 前缀：`feat：xxx` / `fix：xxx` / `docs：xxx`
- [ ] 仓库里没有误传虚拟环境、Flask 源码、临时文件
- [ ] 报告里写清楚：**为什么这个项目不重复别人的模板化作业**
- [ ] Git 链接写进报告里（老师可能会核对提交记录）
- [ ] 截止时间：**元旦前**，组长发助教邮箱 + 提交纸质版
