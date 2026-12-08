# Flask 开源项目演化分析

开源软件基础课程大作业。基于 Git 历史与 AST 静态分析，对 Flask 官方仓库进行多维度演化分析。

## 研究问题

1. Flask 的开发活动如何演化？
2. 贡献者结构有什么特点？
3. 哪些模块是修改和 Bug 修复热点？
4. Flask 的代码结构如何随版本变化？

## 目录结构

```
flask-evolution-analysis/
├── flask-repo/          # Flask 官方仓库（git submodule）
├── src/                 # 分析脚本
│   ├── collect_git.py   # Git 历史采集
│   ├── clean_data.py    # 数据清洗
│   ├── ast_analyzer.py  # AST 结构分析
│   ├── cli.py           # 命令行入口
│   └── plot/            # 可视化脚本
├── data/                # 分析输出的结构化数据
├── figures/             # 生成的图表
├── report/              # 大作业报告
└── tests/               # 测试
```

## 快速开始

### 1. 克隆本仓库并拉取 Flask submodule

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

### 3. 一键运行完整分析流水线

```bash
python -m src.cli all
```

或者分步执行：

```bash
# 采集 Git 历史
python -m src.cli collect --repo flask-repo --output data/commits.jsonl

# 数据清洗
python -m src.cli clean --input data/commits.jsonl --output data/commits_clean.csv

# AST 结构分析（指定版本标签）
python -m src.cli ast --repo flask-repo --tags 0.12.0,1.0,2.0.0,3.0.0,HEAD --output data/ast_results.csv

# 生成图表
python -m src.cli plot --input data/ --output figures/
```

## 技术栈

- **Git**：版本历史采集
- **Python `ast`**：源码结构静态分析
- **Pandas / Matplotlib**：数据处理与可视化
- **Pygments**：代码行数统计
