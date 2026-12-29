"""
数据清洗与转换模块
==================
将 JSONL 原始提交数据清洗成 Pandas DataFrame，输出 CSV 格式供后续分析。

做的事情：
  1. 加载 JSONL → DataFrame
  2. 按作者邮箱统一同一地址下的姓名变体
  3. 生成提交级表 commits.csv 和文件级表 file_changes.csv
  4. Bug 修复提交识别（关键词 + 规则）
  5. 统一日期格式
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd


# ---- Bug 修复关键词 ----
# 仅检查提交标题。命中正则且未触发排除规则时，标为候选修复。
BUG_KEYWORDS = [
    r"\bfix(?:es|ed|ing)?\b",
    r"\bbug(?:gy)?\b",
    r"\berror\b",
    r"\bcrash(?:ed|ing|es)?\b",
    r"\bregression\b",
    r"\bissue\s+#\d+",
    r"\bcloses?\s+#\d+",
    r"\bresolves?\s+#\d+",
    r"\bhotfix\b",
]
BUG_PATTERN = re.compile("|".join(BUG_KEYWORDS), re.IGNORECASE)

# 排除词优先于修复关键词，按小写标题中的子串匹配。
NON_BUG_KEYWORDS = [
    "bump",
    "update",
    "upgrade",
    "version",
    "chore",
    "merge",
    "revert",
]


def load_jsonl(input_path: str | Path) -> list[dict]:
    input_path = Path(input_path).resolve()
    with open(input_path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize_authors(records: list[dict]) -> dict[str, str]:
    """
    按小写化后的完整邮箱地址分组，选择各组最常用的作者名。

    返回邮箱地址到规范署名的映射。同一作者使用多个邮箱时，各邮箱分别统计。
    """
    # 统计每个 email 出现的所有 name 及其频率
    email_names: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in records:
        email = r.get("author_email", "").lower()
        name = r.get("author_name", "").strip()
        if email and name:
            email_names[email][name] += 1

    # 每个 email 选出现最多的 name 作为 canonical
    mapping: dict[str, str] = {}
    for email, names in email_names.items():
        canonical = max(names, key=names.get)
        mapping[email] = canonical

    return mapping


def detect_bug_fix(subject: str) -> bool:
    """根据提交标题筛选可能的缺陷修复。"""
    if not subject:
        return False
    s = subject.lower()
    # 先检查排除词
    for kw in NON_BUG_KEYWORDS:
        if kw in s:
            return False
    # 再匹配 Bug 关键词
    return bool(BUG_PATTERN.search(subject))


def clean(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    清洗原始记录，返回 (commits_df, file_changes_df)。

    commits_df: 每行一条提交
    file_changes_df: 每行一个文件变更（explode 后的长表）
    """
    # 空输入直接返回空表，避免 sort_values 缺列报错
    if not records:
        return pd.DataFrame(), pd.DataFrame()

    author_map = normalize_authors(records)

    # ---- 提交级 ----
    commit_rows = []
    for r in records:
        commit_rows.append(
            {
                "commit_hash": r["commit_hash"],
                "author_name": author_map.get(r["author_email"].lower(), r["author_name"]),
                "author_email": r["author_email"].lower(),
                "author_date": pd.to_datetime(r["author_date"], utc=True),
                "subject": r["subject"],
                "is_merge": r.get("is_merge", False),
                "total_additions": r.get("total_additions", 0),
                "total_deletions": r.get("total_deletions", 0),
                "is_bug_fix": detect_bug_fix(r["subject"]),
                "file_count": len(r.get("files", [])),
            }
        )
    commits_df = pd.DataFrame(commit_rows)
    commits_df = commits_df.sort_values("author_date").reset_index(drop=True)

    # ---- 文件级（长表）----
    file_rows = []
    for r in records:
        for fc in r.get("files", []):
            file_rows.append(
                {
                    "commit_hash": r["commit_hash"],
                    "author_name": author_map.get(r["author_email"].lower(), r["author_name"]),
                    "author_date": pd.to_datetime(r["author_date"], utc=True),
                    "subject": r["subject"],
                    "is_bug_fix": detect_bug_fix(r["subject"]),
                    "path": fc["path"],
                    "status": fc["status"],
                    "additions": fc.get("additions", 0),
                    "deletions": fc.get("deletions", 0),
                }
            )
    file_changes_df = pd.DataFrame(file_rows)
    file_changes_df = file_changes_df.sort_values("author_date").reset_index(drop=True)

    return commits_df, file_changes_df


def save(commits_df: pd.DataFrame, file_changes_df: pd.DataFrame, out_dir: str | Path) -> None:
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    commits_df.to_csv(out_dir / "commits.csv", index=False, encoding="utf-8-sig")
    file_changes_df.to_csv(out_dir / "file_changes.csv", index=False, encoding="utf-8-sig")


def main() -> None:
    import sys

    if len(sys.argv) < 3:
        print("用法: python -m src.clean_data <input.jsonl> <output_dir>")
        sys.exit(1)

    input_path = sys.argv[1]
    out_dir = sys.argv[2]

    print(f"[clean_data] 加载 {input_path} ...")
    records = load_jsonl(input_path)
    print(f"[clean_data] 原始记录 {len(records)} 条")

    print("[clean_data] 清洗中 ...")
    commits_df, file_changes_df = clean(records)

    print(f"[clean_data] 提交级: {len(commits_df)} 行")
    print(f"[clean_data] 文件级: {len(file_changes_df)} 行")
    print(
        f"[clean_data] Bug 修复提交: {commits_df['is_bug_fix'].sum()} "
        f"({commits_df['is_bug_fix'].mean() * 100:.1f}%)"
    )
    print(f"[clean_data] 活跃贡献者: {commits_df['author_name'].nunique()}")

    save(commits_df, file_changes_df, out_dir)
    print(f"[clean_data] 已保存到 {out_dir}/")


if __name__ == "__main__":
    main()
