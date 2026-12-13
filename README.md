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
自动抽样 50 条初步估算 precision ≈ 56%，已生成 `data/bug_accuracy_sample.csv` 供人工核验（`human_label` 列填 TP/FP），
报告的「测试与验证」章节需以人工核验后的数字为准。

### 9 张核心图表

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
│   ├── cli.py               # 一键入口：python -m src.cli all
│   └── plot/charts.py       # 9 张论文级图表
├── data/                    # 分析输出（CSV + JSONL + JSON，已入库）
├── figures/                 # 9 张已生成的 PNG 图表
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

> 写测试时还抓到并修复了一个真实 bug：`clean([])` 空输入会 `KeyError: 'author_date'`，已加空输入保护。

### 4. 查看提交历史（了解项目怎么一步步做出来的）

```bash
git log --oneline --graph
```

提交历史分 5 个清晰阶段：
```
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

### 高优先级（必须做）

- [ ] **报告撰写**（文档同学）
  - 📖 **取材先看 [`report/METHODOLOGY.md`](report/METHODOLOGY.md)**：已写好采集方法、指标定义、计算公式、局限说明，可直接搬进报告的「详细实现」「测试验证」章节
  - [ ] 需求分析 → 为什么选这个项目
  - [ ] 总体设计 → 系统架构图
  - [ ] 详细实现 → 关键算法（Git 采集 / AST 分析）→ 抄 METHODOLOGY 第 3–5 节
  - [ ] 测试与验证 → Bug 修复关键词抽样核验 → 核验 `data/bug_accuracy_sample.csv`
  - [ ] 实验结果与分析 → 把 `figures/` 里的 9 张图放进报告并解释
- [x] **补充更多版本快照**（已完成：0.12→1.1.0→2.x→3.x→HEAD 共 12 个版本）
- [x] **完善 Bug 修复分析**（已完成：模块热点 + 年度趋势 + ×年份热力图 + AST 关联）

### 中优先级（加分项）

- [x] **单元测试**：`tests/` 已覆盖 clean_data / bug_analysis / ast_analyzer 共 25 条用例，`pytest` 全通过（支撑报告测试章节）
- [x] Bug 修复关键词识别的**准确率评估**：抽样表已生成（`data/bug_accuracy_sample.csv`，自动初估 precision ~56%），待人工逐条核验 `human_label` 列
- [x] AST 分析结果的**跨模块对比**：已完成模块 × 版本的复杂度与类型注解覆盖率热力图（`figures/fig_ast_module_heatmap.png`）
- [ ] Flask × **Werkzeug/Jinja2 多仓库协同演化**（更大工作量 + 差异化）

### 低优先级（有时间再做）

- [ ] 针对 Flask 请求解析逻辑的**模糊测试**（老师推荐方向，可能找到真实 Bug）
- [ ] Bug 修复的 **`z3-solver` 验证**
- [ ] 向 Flask 或 Werkzeug 提交真实 Bug 修复（老师说这是加分项）

---

## 提交前检查清单

- [ ] 每个人都在自己的分支上提交了真实工作（不是组长一次性传）
- [ ] 提交信息用中文 + 前缀：`feat：xxx` / `fix：xxx` / `docs：xxx`
- [ ] 仓库里没有误传虚拟环境、Flask 源码、临时文件
- [ ] 报告里写清楚：**为什么这个项目不重复别人的模板化作业**
- [ ] Git 链接写进报告里（老师可能会核对提交记录）
- [ ] 截止时间：**元旦前**，组长发助教邮箱 + 提交纸质版
