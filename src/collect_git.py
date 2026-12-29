"""
Git 历史采集模块
================
从 Flask 官方仓库提取完整的提交历史，输出结构化 JSONL 文件。

策略：三次批量 git log，一次性拿齐所有信息，再在内存里关联。
  1. 元数据（author/email/date/subject/parents）
  2. 文件增删行数（numstat）
  3. 文件变更状态（name-status）

对 5000 级提交可在秒级完成，比逐 commit 调 git 快两个数量级。
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Optional


# 用 ASCII 控制字符作为字段分隔符，不会出现在 commit message 中
_F = "\x1f"  # Unit Separator
_R = "\x1e"  # Record Separator


@dataclass
class FileChange:
    path: str
    status: str  # M=修改, A=新增, D=删除, R=重命名, C=复制
    additions: int = 0
    deletions: int = 0


@dataclass
class Commit:
    commit_hash: str
    author_name: str
    author_email: str
    author_date: str
    subject: str
    parents: list[str] = field(default_factory=list)
    files: list[FileChange] = field(default_factory=list)

    @property
    def is_merge(self) -> bool:
        return len(self.parents) > 1

    @property
    def total_additions(self) -> int:
        return sum(f.additions for f in self.files)

    @property
    def total_deletions(self) -> int:
        return sum(f.deletions for f in self.files)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_merge"] = self.is_merge
        d["total_additions"] = self.total_additions
        d["total_deletions"] = self.total_deletions
        d["files"] = [asdict(f) for f in self.files]
        return d


def run_git(repo_path: Path, args: list[str]) -> str:
    """在指定仓库目录下运行 git 命令并返回 stdout。"""
    result = subprocess.run(
        ["git", *args],
        cwd=repo_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败: {result.stderr.strip()}")
    return result.stdout


def collect_commits(repo_path: str | Path, include_merges: bool = True) -> list[Commit]:
    """采集仓库的完整提交历史。三次批量 git log + 内存关联。"""
    repo_path = Path(repo_path).resolve()
    if not (repo_path / ".git").exists():
        raise ValueError(f"{repo_path} 不是一个 Git 仓库")

    base = ["log"]
    if not include_merges:
        base.append("--no-merges")

    # ---- 1. 元数据 ----
    meta_fmt = _F.join(["%H", "%an", "%ae", "%aI", "%s", "%P"]) + _R
    meta_raw = run_git(repo_path, base + [f"--pretty=format:{meta_fmt}"])
    commits: dict[str, Commit] = {}
    for block in meta_raw.split(_R):
        if not block.strip():
            continue
        # git 在 --pretty=format: 下会在第 2 条起的输出前补 \n，必须 strip 掉，
        # 否则 hash 带前导换行，后续 numstat/name-status 关联时匹配不上
        parts = block.strip().split(_F)
        if len(parts) < 5:
            continue
        parents = parts[5].strip().split() if len(parts) > 5 and parts[5].strip() else []
        commits[parts[0].strip()] = Commit(
            commit_hash=parts[0],
            author_name=parts[1],
            author_email=parts[2],
            author_date=parts[3],
            subject=parts[4],
            parents=parents,
        )

    # ---- 2. numstat（每个文件的增删行数）----
    ns_fmt = f"COMMIT{_F}%H{_R}"
    ns_raw = run_git(repo_path, base + [f"--pretty=format:{ns_fmt}", "--numstat"])
    current_hash = None
    for line in ns_raw.splitlines():
        if line.startswith(f"COMMIT{_F}"):
            current_hash = line.split(_F)[1]
            continue
        if not line.strip() or current_hash is None:
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        add_s, del_s, fpath = parts
        additions = int(add_s) if add_s.isdigit() else 0
        deletions = int(del_s) if del_s.isdigit() else 0
        # 重命名: "old => new" → 取新路径
        if "=>" in fpath:
            fpath = fpath.split("=>", 1)[1].strip()
        if current_hash in commits:
            commits[current_hash].files.append(
                FileChange(
                    path=fpath,
                    status="?",
                    additions=additions,
                    deletions=deletions,
                )
            )

    # ---- 3. name-status（每个文件的变更状态 M/A/D/R/C）----
    ns_fmt2 = f"COMMIT{_F}%H{_R}"
    ns2_raw = run_git(repo_path, base + [f"--pretty=format:{ns_fmt2}", "--name-status"])
    current_hash = None
    for line in ns2_raw.splitlines():
        if line.startswith(f"COMMIT{_F}"):
            current_hash = line.split(_F)[1]
            continue
        if not line.strip() or current_hash is None:
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0][0]  # M/A/D/R/C
        fpath = parts[-1]  # R 状态下最后一个是新路径
        if current_hash in commits:
            for fc in commits[current_hash].files:
                if fc.path == fpath:
                    fc.status = status
                    break
            else:
                # numstat 里没记录但 name-status 有（罕见）
                commits[current_hash].files.append(
                    FileChange(
                        path=fpath,
                        status=status,
                    )
                )

    return list(commits.values())


def collect_tags(repo_path: str | Path) -> list[dict]:
    """导出仓库的 tag 列表，包含 tag 名和对应 commit 日期。"""
    repo_path = Path(repo_path).resolve()
    raw = run_git(
        repo_path,
        [
            "tag",
            "--sort=creatordate",
            "--format=%(refname:short)\t%(creatordate:iso8601)\t%(objectname)",
        ],
    )
    tags = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        name, date, commit_hash = line.split("\t")
        tags.append({"name": name, "date": date, "commit": commit_hash})
    return tags


def write_jsonl(commits: list[Commit], output_path: str | Path) -> None:
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for c in commits:
            f.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")


def load_jsonl(input_path: str | Path) -> list[dict]:
    input_path = Path(input_path).resolve()
    records = []
    with open(input_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def main() -> None:
    """命令行入口：python -m src.collect_git <repo_path> <output.jsonl> [--no-merges]"""
    if len(sys.argv) < 3:
        print("用法: python -m src.collect_git <repo_path> <output.jsonl> [--no-merges]")
        sys.exit(1)

    repo_path = sys.argv[1]
    output_path = sys.argv[2]
    include_merges = "--no-merges" not in sys.argv

    print(f"[collect_git] 开始采集 {repo_path} ...")
    commits = collect_commits(repo_path, include_merges=include_merges)
    print(f"[collect_git] 共采集 {len(commits)} 条提交")

    # 打印一条样例确认
    if commits:
        s = commits[-1].to_dict()
        print(
            f"  样例: {s['commit_hash'][:8]} {s['author_name']} "
            f"{s['subject'][:50]} files={len(s['files'])} "
            f"+{s['total_additions']}/-{s['total_deletions']} "
            f"merge={s['is_merge']}"
        )

    write_jsonl(commits, output_path)
    print(f"[collect_git] 已写入 {output_path}")

    # 顺便导出 tags
    tags_output = Path(output_path).parent / "tags.json"
    tags = collect_tags(repo_path)
    tags_output.write_text(json.dumps(tags, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[collect_git] 已导出 {len(tags)} 个 tag → {tags_output}")


if __name__ == "__main__":
    main()
