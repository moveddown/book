#!/usr/bin/env python3
"""Maintain the lightweight reading record files."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


INDEX_NAME = "阅读索引.md"
BOOKS_DIR = "books"

BOOK_FIELDS = [
    "书名",
    "作者",
    "类型",
    "状态",
    "建议读法",
    "更新时间",
    "主要内容大纲",
    "核心主题",
    "总体评价",
    "值得细读的部分",
    "可以略读的部分",
    "适合人群",
    "不适合人群",
    "对我的价值",
    "我的简短备注",
]

APPEND_FIELDS = [
    "书名",
    "追加类型",
    "追加标题",
    "追加内容",
    "是否适合整理进正式笔记",
]


@dataclass
class Paths:
    root: Path

    @property
    def index(self) -> Path:
        return self.root / INDEX_NAME

    @property
    def books(self) -> Path:
        return self.root / BOOKS_DIR


def parse_fixed_fields(text: str, fields: list[str]) -> dict[str, str]:
    pattern = re.compile(rf"^({'|'.join(map(re.escape, fields))})：\s*(.*)$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    data: dict[str, str] = {}

    for index, match in enumerate(matches):
        key = match.group(1)
        inline_value = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block_value = text[start:end].strip()
        value = inline_value
        if block_value:
            value = f"{inline_value}\n{block_value}".strip() if inline_value else block_value
        data[key] = value.strip()

    return data


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", name).strip()
    cleaned = cleaned.rstrip(". ")
    if not cleaned:
        raise ValueError("书名为空，无法生成文件名。")
    return f"{cleaned}.md"


def one_line(value: str) -> str:
    return " ".join(value.split())


def today_if_empty(value: str | None) -> str:
    return value.strip() if value and value.strip() else date.today().isoformat()


def ensure_layout(paths: Paths) -> None:
    paths.books.mkdir(parents=True, exist_ok=True)
    if not paths.index.exists():
        paths.index.write_text(
            "# 阅读索引\n\n"
            "| 书名 | 作者 | 类型 | 状态 | 建议读法 | 总体评价 | 更新时间 |\n"
            "|---|---|---|---|---|---|---|\n",
            encoding="utf-8",
        )


def section(title: str, content: str) -> str:
    body = content.strip() if content.strip() else "暂无"
    return f"## {title}\n\n{body}\n"


def render_book(data: dict[str, str], existing: str | None = None) -> str:
    title = data["书名"].strip()
    remark = data.get("我的简短备注", "").strip()
    if not remark and existing:
        remark = extract_section(existing, "我的简短备注").strip()

    parts = [
        f"# {title}\n",
        "## 基本信息\n",
        f"- 作者：{data.get('作者', '').strip() or '暂无'}",
        f"- 类型：{data.get('类型', '').strip() or '暂无'}",
        f"- 状态：{data.get('状态', '').strip() or '暂无'}",
        f"- 建议读法：{data.get('建议读法', '').strip() or '暂无'}",
        f"- 更新时间：{today_if_empty(data.get('更新时间'))}",
        "",
        section("内容大纲", data.get("主要内容大纲", "")),
        section("核心主题", data.get("核心主题", "")),
        section("总体评价", data.get("总体评价", "")),
        section("适合细读的部分", data.get("值得细读的部分", "")),
        section("可以略读的部分", data.get("可以略读的部分", "")),
        section("适合人群", data.get("适合人群", "")),
        section("不适合人群", data.get("不适合人群", "")),
        section("对我的价值", data.get("对我的价值", "")),
        section("我的简短备注", remark),
    ]

    return "\n".join(parts).rstrip() + "\n"


def extract_section(text: str, title: str) -> str:
    pattern = re.compile(rf"^## {re.escape(title)}\s*$", re.MULTILINE)
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(r"^##\s+", text[start:], re.MULTILINE)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end].strip()


def escape_table_cell(value: str) -> str:
    return one_line(value).replace("|", "\\|") or "暂无"


def update_index(paths: Paths, data: dict[str, str]) -> None:
    ensure_layout(paths)
    text = paths.index.read_text(encoding="utf-8")
    lines = text.splitlines()
    title = data["书名"].strip()
    row = (
        f"| {escape_table_cell(title)} "
        f"| {escape_table_cell(data.get('作者', ''))} "
        f"| {escape_table_cell(data.get('类型', ''))} "
        f"| {escape_table_cell(data.get('状态', ''))} "
        f"| {escape_table_cell(data.get('建议读法', ''))} "
        f"| {escape_table_cell(data.get('总体评价', ''))} "
        f"| {escape_table_cell(today_if_empty(data.get('更新时间')))} |"
    )

    replaced = False
    for index, line in enumerate(lines):
        if line.startswith(f"| {title} |"):
            lines[index] = row
            replaced = True
            break

    if not replaced:
        lines.append(row)

    paths.index.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def upsert_book(paths: Paths, input_path: Path) -> None:
    ensure_layout(paths)
    data = parse_fixed_fields(input_path.read_text(encoding="utf-8"), BOOK_FIELDS)
    if not data.get("书名", "").strip():
        raise ValueError("缺少字段：书名")

    book_path = paths.books / sanitize_filename(data["书名"])
    existing = book_path.read_text(encoding="utf-8") if book_path.exists() else None
    book_path.write_text(render_book(data, existing), encoding="utf-8")
    update_index(paths, data)
    print(f"updated: {book_path}")
    print(f"updated: {paths.index}")


def append_discussion(paths: Paths, input_path: Path) -> None:
    ensure_layout(paths)
    data = parse_fixed_fields(input_path.read_text(encoding="utf-8"), APPEND_FIELDS)
    if not data.get("书名", "").strip():
        raise ValueError("缺少字段：书名")

    book_path = paths.books / sanitize_filename(data["书名"])
    if not book_path.exists():
        book_path.write_text(render_book({"书名": data["书名"]}), encoding="utf-8")

    existing = book_path.read_text(encoding="utf-8").rstrip()
    discussion = "\n\n## 讨论记录\n" if "## 讨论记录" not in existing else ""
    entry = (
        f"{discussion}\n"
        f"### {data.get('追加标题', '').strip() or data.get('追加类型', '').strip() or '未命名讨论'}\n\n"
        f"- 类型：{data.get('追加类型', '').strip() or '暂无'}\n"
        f"- 是否适合整理进正式笔记：{data.get('是否适合整理进正式笔记', '').strip() or '暂无'}\n\n"
        f"{data.get('追加内容', '').strip() or '暂无'}\n"
    )
    book_path.write_text(existing + entry, encoding="utf-8")
    print(f"updated: {book_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="维护个人阅读记录。")
    parser.add_argument("--root", default=".", help="项目根目录，默认当前目录。")
    subparsers = parser.add_subparsers(dest="command", required=True)

    upsert = subparsers.add_parser("upsert", help="创建或更新一本书的阅读记录。")
    upsert.add_argument("input", type=Path, help="GPT 固定字段 Markdown 文件。")

    append = subparsers.add_parser("append", help="追加讨论摘要到单书文件。")
    append.add_argument("input", type=Path, help="GPT 追加内容 Markdown 文件。")

    return parser


def main() -> None:
    args = build_parser().parse_args()
    paths = Paths(Path(args.root).resolve())
    if args.command == "upsert":
        upsert_book(paths, args.input)
    elif args.command == "append":
        append_discussion(paths, args.input)


if __name__ == "__main__":
    main()
