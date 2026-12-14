# 研究方法与实现说明（METHODOLOGY）

> 本文档是大作业报告「详细实现」「测试与验证」章节的事实依据。
> 所有指标定义、计算公式、数据规模均与仓库 `src/` 下的代码严格一致，可直接引用。
> 文档同学：请把对应小节搬进报告，并按需插入 `figures/` 中的图表。

---

## 1. 研究对象与数据来源

| 项 | 值 |
|---|---|
| 目标仓库 | [pallets/flask](https://github.com/pallets/flask)（Python Web 框架） |
| 接入方式 | Git submodule（仓库内 `flask-repo/`，不随本项目入库，pull 时 `--recurse-submodules`） |
| 分析基准 | 本地仓库 HEAD = `49943b5a`，对应日期 **2026-10-30**（已确认与官方 origin/main 一致） |
| 历史范围 | 从首个提交至 HEAD 的**完整提交历史**，共 **5,566** 条 commit（含合并提交的原始历史） |
| 采集口径 | 分析提交时**排除合并提交**（`git log --no-merges`），最终纳入分析 **3,832** 条非合并提交 |
| Tag 数 | 69 个；AST 分析选取其中 11 个代表性 tag + HEAD，共 12 个版本快照 |
| 数据采集日期 | 2026-12 |

选择 Flask 的理由：本组对 Flask 框架较熟悉；其十年演化历史（2010–2026）覆盖了单文件→包结构→类型注解化等多个阶段，适合做演化分析。

---

## 2. 整体分析流水线

```
Git 历史采集 → 数据清洗 → AST 静态分析 → Bug 模块热点分析 → 贡献者-模块归属 → 可视化
   collect_git     clean_data     ast_analyzer       bug_analysis      contributor_analysis   plot/charts
```

一键复现命令（在项目根目录）：

```bash
python -m src.cli all          # 完整流水线
python -m src.cli bug          # 单独跑 Bug 分析（需已有 data/）
python -m src.cli contributor  # 单独跑贡献者-模块归属分析（需已有 data/）
python -m src.cli plot         # 单独生成图表
```

各模块输入输出：

| 阶段 | 输入 | 输出 |
|---|---|---|
| 采集 | `flask-repo/`（submodule） | `data/commits.jsonl`、`data/tags.json` |
| 清洗 | `commits.jsonl` | `data/commits.csv`、`data/file_changes.csv` |
| AST | `flask-repo/` + 12 个 ref | `data/ast_modules.csv`、`data/ast_summary.csv`、`data/ast_snapshots.json` |
| Bug 分析 | `commits.csv` + `file_changes.csv` + `ast_modules.csv` | `data/bug_*.csv`（7 个文件） |
| 贡献者归属 | `file_changes.csv` | `data/contributor_module.csv`、`data/module_ownership.csv` |
| 可视化 | `data/` 下全部 CSV | `figures/*.png`（10 张图） |

---

## 3. 数据采集方法（`src/collect_git.py`）

为避免对每条提交单独调用 `git`（数万次进程开销），采用**三次批量 `git log` + 内存关联**策略，秒级完成全历史采集：

1. **元数据批**：`git log --no-merges --pretty=format:...` 一次性获取所有提交的 hash、作者名、作者邮箱、作者日期（ISO 8601，带时区）、提交说明（subject）、父提交列表。
2. **numstat 批**：`git log --no-merges --numstat` 获取每个文件的新增/删除行数。重命名文件（`old => new`）取新路径；非数字行（二进制文件）记为 0。
3. **name-status 批**：`git log --no-merges --name-status` 获取每个文件的变更状态（M 修改 / A 新增 / D 删除 / R 重命名 / C 复制）。

三批结果在内存中按 `commit_hash` 关联，输出 JSONL。Tag 通过 `git for-each-ref` 采集，记录 tag 名、创建日期、指向的 commit。

> 性能：全量采集耗时约 2–5 秒，远快于逐条调用。

---

## 4. 数据清洗（`src/clean_data.py`）

### 4.1 作者别名归一化

同一贡献者可能使用不同的 name/email。策略：

- 按 `author_email`（小写化）聚类；
- 每个 email 选取**出现频率最高**的 name 作为该作者的规范名；
- 报告中所有作者统计均基于规范名。

> 局限：若同一人使用多个不同邮箱（如个人邮箱 + 公司邮箱），当前策略不会合并，仍计为多人。这会略微高估贡献者数量。

### 4.2 日期处理

`author_date` 统一解析为带 UTC 时区的 `pandas.Timestamp`，按时间升序排序。月度/年度趋势按作者日期（而非提交日期）聚合。

### 4.3 Bug 修复提交识别

采用**关键词正则匹配 + 排除词**的启发式规则（作用于提交说明 `subject`）：

**判为 Bug 修复的关键词**（正则，忽略大小写）：

| 模式 | 含义 |
|---|---|
| `\bfix(?:es\|ed\|ing)?\b` | fix / fixes / fixed / fixing |
| `\bbug(?:gy)?\b` | bug / buggy |
| `\berror\b` | error |
| `\bcrash(?:ed\|ing\|es)?\b` | crash 等 |
| `\bregression\b` | regression |
| `\bissue\s+#\d+` | 引用 issue 号 |
| `\bcloses?\s+#\d+` | closes #N |
| `\bresolves?\s+#\d+` | resolves #N |
| `\bhotfix\b` | hotfix |

**明确排除的非 Bug 场景**（命中任一即判为非 Bug）：
`bump`、`update`、`upgrade`、`version`、`chore`、`merge`、`revert`。

### 4.4 已知局限与准确率验证

关键词法存在**系统性误判**：`fix typo`、`Fixed wording`、文档修复、CI/Action 修复、格式调整等也会命中 `fix`，被误判为 Bug 修复。

为此设计了**准确率抽样评估**（`src/bug_analysis.py`）：

- 从判为 Bug 修复的提交中**随机抽取 50 条**（固定 random_state=42，可复现）；
- 用规则自动标记疑似误判（subject 含 `typo / wording / doc / grammar / ci / workflow / pre-commit / formatting / style / lint / bump / version / dependabot` 等）；
- 生成 `data/bug_accuracy_sample.csv`，由人工逐条核验填写 `human_label`（`TP` 真 Bug / `FP` 误判）与 `note` 理由；
- **已完成人工核验**：50 条中 TP=20、FP=30，**precision = 40.0%**（汇总见 `data/bug_accuracy_summary.csv`）。
  误判主要来自 typo/文档/CI 与格式化；自动预标记的 22 条全部正确，但漏判了 8 条文档类误判；
- 重跑流水线时，已标注的行会按 `commit_hash` 自动回填，不会丢失人工核验成果；
- 报告「测试与验证」章节应以 **40.0%** 为准，并说明该方法的局限性（结论详见 `report/REPORT_GUIDE.md` 第四节）。

---

## 5. AST 静态结构分析（`src/ast_analyzer.py`）

### 5.1 版本快照获取

对 12 个版本 ref（`0.12, 1.0, 1.1.0, 2.0.0, 2.1.0, 2.2.0, 2.3.0, 3.0.0, 3.0.1, 3.1.0, 3.1.3, HEAD`），逐个：

- 用 `git worktree add` 创建**临时工作树**检出该 ref（避免污染主工作区，且可并发安全）；
- 遍历 `src/flask/`（或老版本的 `flask/`）下所有 `.py` 文件；
- 用 Python 标准库 `ast.parse` 解析，**零额外依赖**；
- 解析失败的文件（罕见，如编码问题）记录并跳过；
- 分析完毕删除临时 worktree。

> 说明：本项目仅做**静态结构分析**（ast 模块），不执行 Flask 代码，因此不需要安装 Flask 的运行时依赖。

### 5.2 指标定义

所有指标均在**模块级**统计后汇总到版本级。下表给出精确定义：

| 指标 | 定义 |
|---|---|
| `line_count` | 模块的**代码行数**：统计非空、非纯注释的行（用 `ast` 的 token 行范围近似，排除空行与注释行） |
| `total_classes` | 模块内顶层 `class` 定义数量 |
| `total_functions` | 模块级函数 + 所有类的方法数量之和 |
| `async_functions` | `async def` 定义的函数/方法数量 |
| `return_annotation_ratio` | 带返回值类型注解的函数占比 = 有 `returns` 注解的函数数 / 总函数数 |
| `param_annotation_ratio` | 带类型注解的参数占比 = 带注解的参数数 / 总参数数（`self`/`cls` 不计入分母） |
| `avg_function_lines` | 函数平均长度 = 所有函数的 `(end_lineno - lineno + 1)` 之和 / 函数数 |
| `avg_param_count` | 函数平均参数数（不含 `self`/`cls`） |
| `avg_complexity` | **圈复杂度近似**：基础值 1，每出现一个 `if / for / async for / while / except / with / async with` 节点 +1，再对所有函数取平均 |
| `private_function_ratio` | 私有函数占比 = 名称以 `_` 开头的函数数 / 总函数数 |

> 圈复杂度说明：此处为近似实现，未计入布尔运算符 `and/or` 的分支，与标准 McCabe 复杂度略有差异，但作为**跨版本相对比较**的指标是自洽的。

---

## 6. Bug 修复模块热点分析（`src/bug_analysis.py`）

### 6.1 路径归一化（关键）

Flask 的源码布局在演化中发生过变化，必须归一化才能跨版本比较：

| 原始路径 | 归一化后模块 | 说明 |
|---|---|---|
| `src/flask/app.py` | `app.py` | 新布局（2.0+） |
| `flask/app.py` | `app.py` | 老布局 |
| `flask.py` | `app.py` | 最早的单文件版本（整个框架在一个文件里），归入 app 模块 |

**排除非核心源码**：`docs/`、`tests/`、`testsuite/`、`examples/`、配置文件（`*.rst/*.md/*.toml/*.cfg` 等）、非 `.py` 文件。仅保留 `flask` 包内的核心 `.py` 模块。

### 6.2 热点排名

- **文件级**：统计每个文件被 Bug 修复提交修改的次数（`bug_hotspots_file.csv`，全仓库不过滤，用于全量参考）；
- **模块级**：归一化后统计每个核心模块的 Bug 修复次数与涉及的不同提交数（`bug_hotspots_module.csv`，核心分析对象）。

### 6.3 年度趋势与热力图

- 按年份聚合提交数与 Bug 修复数，计算 Bug 修复占比（`bug_trend_yearly.csv`）；
- 取 Bug 修复次数 Top 10 的核心模块，构建**模块 × 年份**的 Bug 修复次数矩阵（`bug_module_yearly_heatmap.csv`），绘制热力图。

### 6.4 Bug 频率与代码结构的关联分析（核心差异化）

将模块级 Bug 修复次数与该模块在 **HEAD 版本** 的 AST 指标关联，计算 **Pearson 相关系数**：

| 关联对 | 相关系数 r | 数据来源 |
|---|---|---|
| Bug 修复次数 vs 代码行数 | 见实验结果 | `bug_hotspots_module.csv` × `ast_modules.csv`（HEAD） |
| Bug 修复次数 vs 函数数量 | 见实验结果 | 同上 |
| Bug 修复次数 vs 平均复杂度 | 见实验结果 | 同上 |

> 分析时仅保留 `total_functions > 0` 的模块（排除 `typing.py`、`signals.py` 等无函数的空模块对相关性的干扰），共纳入 19 个核心模块。
> 解读时注意：相关性 ≠ 因果性，仅说明统计上的共变趋势。

---

## 7. 贡献者-模块归属网络分析（`src/contributor_analysis.py`）

### 7.1 目标
量化「谁在维护哪个模块」，刻画开源项目的维护结构：识别核心模块的主导贡献者、维护者之间的交接格局，以及单人主导模块带来的 **bus factor（关键人员依赖）风险**。这是区别于一般提交统计的差异化分析。

### 7.2 方法
1. **路径归一化**：复用 `bug_analysis.normalize_module`，把 `src/flask/x.py` 与历史布局 `flask/x.py` 合并为同一模块，`flask.py`→`app.py`，排除 `tests/`、`testsuite/`、`examples/`、文档与非 `.py` 文件，仅保留核心源码模块。
2. **去重粒度**：以 `(commit_hash, author_name, module)` 为唯一键去重——一次提交即使改动了同一模块的多个文件，该模块也只计 1 次，避免「大文件改动多导致模块权重虚高」。
3. **归属网络（邻接矩阵）**：按 `(author, module)` 聚合提交数，取提交总量 Top 10 贡献者 × Top 12 模块，生成贡献者×模块的邻接热力图。
4. **模块归属集中度**：对每个模块，统计总提交数、贡献者人数、Top1 贡献者及其占比：

$$
\text{top\_share\_pct} = \frac{\text{该模块 Top1 贡献者提交数}}{\text{该模块总提交数}} \times 100
$$

5. **bus factor 分级**（用于可视化着色）：`top_share ≥ 50%` 标红（单人主导，流失风险高），`35%–50%` 标橙，`< 35%` 标绿（贡献分散，维护稳健）。

### 7.3 输出
- `data/contributor_module.csv`：长格式边表 `author_name, module, commits`；
- `data/module_ownership.csv`：每模块一行 `module, total_commits, top_contributor, top_commits, top_share_pct, n_contributors`。

### 7.4 说明
- 作者名使用清洗阶段的别名归一化结果（同一邮箱合并为最高频名称）；
- 指标为**累计历史归属**，反映该模块历史上谁贡献最多，不等于当前活跃维护者；
- 以提交数而非代码行数（LOC）计量，与项目其余指标口径一致。

---

## 8. 可视化（`src/plot/charts.py`）

- 工具：`pandas` + `matplotlib`；
- 中文字体：Windows 下设置 `font.sans-serif = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]`，关闭坐标轴负号的 unicode 转义；
- 所有图表分辨率 150 DPI，适合论文插图；
- 图表与数据来自**同一份聚合结果**，避免「图变了但结论没变」的口径漂移。

10 张图表清单见 `README.md` 的图表表。

---

## 9. 指标速查表（报告可直接引用）

| 指标 | 当前值 | 出处 |
|---|---|---|
| 非合并提交总数 | 3,832 | `commits.csv` |
| 被识别为 Bug 修复的提交 | 856（22.3%） | `commits.csv` 的 `is_bug_fix` |
| 活跃贡献者（按规范名） | 837 | `commits.csv` 的 `author_name` 去重 |
| AST 分析版本数 | 12 | `ast_summary.csv` |
| Bug 关联分析纳入模块数 | 19 | `bug_vs_complexity.csv` |
| Bug 修复准确率抽样数 | 50 | `bug_accuracy_sample.csv` |
| Bug 识别准确率（人工核验） | precision = **40.0%**（TP=20 / FP=30） | `bug_accuracy_summary.csv` |

---

## 10. 可复现性说明

- 所有原始数据（`commits.jsonl` 等）与处理结果（`*.csv`）均已入库，**不依赖运行时网络**；
- 克隆仓库时需带 submodule：`git clone --recurse-submodules ...`；
- 依赖：`pip install -r requirements.txt`（pandas、matplotlib）；
- 从干净克隆运行 `python -m src.cli all` 应能重新生成 `data/` 与 `figures/` 下全部产物（AST 分析会调用 `git worktree`，需本地 git 可用）；
- 随机抽样固定 `random_state=42`，准确率抽样结果可复现。

---

## 11. 已知局限（报告「讨论」章节可写）

1. **Bug 识别为启发式**：关键词法会把 typo/文档/CI 修复误判为 Bug，precision 需人工核验修正；
2. **作者归一化不彻底**：同一人多邮箱未合并，贡献者数量可能被高估；
3. **圈复杂度为近似值**：未计入布尔运算分支，绝对值与标准工具有差异，但跨版本比较自洽；
4. **关联分析基于 HEAD 版本的代码结构**：历史 Bug 频率与当前复杂度对比，存在时间错配（早期 Bug 对应的模块结构可能已变化），结论应表述为「当前规模大的模块历史上 Bug 修复也多」，而非因果；
5. **仅分析 Flask 单项目**：结论是否适用于其他项目需进一步验证。

---

## 12. 单元测试（报告「测试」章节可写）

测试位于 `tests/`，使用 `pytest`，不依赖 Git 仓库或网络，运行命令：

```bash
python -m pytest tests/ -v
```

| 测试文件 | 用例数 | 覆盖的功能点 |
|---|---|---|
| `tests/test_clean_data.py` | 8 | `detect_bug_fix` 的真阳性/排除词/无关提交边界；`normalize_authors` 选最高频 name、email 小写化；`clean()` 输出列结构、日期升序、Bug 标志、空输入处理 |
| `tests/test_bug_analysis.py` | 9 | `normalize_module` 新老布局合并、`flask.py`→`app.py`、排除 tests/docs/非 .py、Windows 反斜杠；`is_likely_false_positive` 对 typo/doc/CI 的标记；`analyze_correlation` 用临时 CSV 验证 Pearson r 计算与模块过滤逻辑 |
| `tests/test_ast_analyzer.py` | 8 | `count_code_lines` 排除空行/注释；`analyze_source` 的类/方法/模块函数解析、返回值与参数注解计数、`async def` 识别、圈复杂度近似（无分支=1、含 if/for=2）、私有函数判定；`modules_to_pivot` 的模块名归一化（`src/flask/` 与 `flask/` 前缀合并）、无函数/稀疏模块过滤、按 HEAD 降序与按版本顺序排列 |
| `tests/test_collect_git.py` | 1 | 用 `monkeypatch` 模拟 `git log` 三批输出，验证元数据/numstat/name-status 的内存关联；覆盖「git 在 `--pretty=format:` 下第 2 条起补前导换行导致 hash 匹配失败」的回归点 |
| `tests/test_contributor_analysis.py` | 1 | 用临时 `file_changes.csv` 验证 `normalize_module` 过滤、`(commit,author,module)` 去重（同提交同模块多文件只计 1 次）、邻接矩阵排序、模块 Top1 归属占比计算 |

**测试中发现并修复的缺陷**：`clean_data.clean([])` 在空输入时因 `sort_values("author_date")` 缺列而抛 `KeyError`，已增加空输入早返回保护，验证用例 `test_clean_empty_input` 覆盖。

当前共 **27 条用例全部通过**。
