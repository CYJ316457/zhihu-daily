#!/usr/bin/env python3
"""用官方热榜 JSON 填充内置海报模板。"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def output_path(directory: Path, date: str, extension: str) -> Path:
    path = directory / f"zhihu-hot-{date}.{extension}"
    if path.exists():
        suffix = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%H%M%S")
        path = directory / f"zhihu-hot-{date}-{suffix}.{extension}"
        sequence = 2
        while path.exists():
            path = directory / f"zhihu-hot-{date}-{suffix}-{sequence}.{extension}"
            sequence += 1
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="生成知乎热榜海报 HTML")
    parser.add_argument("--input", type=Path, help="官方 CLI hot 命令输出的 JSON 文件")
    parser.add_argument("--stdin", action="store_true", help="从标准输入读取官方 CLI JSON")
    parser.add_argument("--cli", type=Path, help="知乎 CLI 绝对路径；指定后直接运行 hot --limit 10")
    parser.add_argument("--template", type=Path, help="HTML 模板路径")
    parser.add_argument("--output-dir", required=True, type=Path, help="输出目录")
    parser.add_argument("--captured-at", help="Asia/Shanghai 抓取时间，格式 YYYY-MM-DD HH:mm")
    args = parser.parse_args()

    input_modes = int(args.stdin) + int(args.input is not None) + int(args.cli is not None)
    if input_modes != 1:
        parser.error("必须且只能指定 --input FILE、--stdin 或 --cli CLI_PATH 其中一项")

    skill_dir = Path(__file__).resolve().parent.parent
    template_path = args.template or skill_dir / "assets" / "zhihu-hot-poster.html"
    if args.cli:
        result = subprocess.run(
            [str(args.cli), "hot", "--limit", "10"], capture_output=True, text=True, encoding="utf-8",
            check=False,
        )
        if result.returncode != 0:
            raise SystemExit(f"知乎 CLI 热榜命令失败：{result.stderr.strip() or result.stdout.strip()}")
        raw_input = result.stdout
    else:
        raw_input = sys.stdin.read() if args.stdin else args.input.read_text(encoding="utf-8-sig")
    payload = json.loads(raw_input)
    if payload.get("Code") != 0:
        raise SystemExit(f"知乎热榜返回错误：{payload.get('Message', '未知错误')}")

    source_items = payload.get("Data", {}).get("Items", [])
    items = []
    for rank, source in enumerate(source_items[:10], start=1):
        title = source.get("Title")
        if not title:
            raise SystemExit(f"热榜第 {rank} 条缺少标题，停止生成。")
        item = {"rank": rank, "title": title}
        for source_key, output_key in (("Heat", "heat"), ("Summary", "summary"), ("Url", "url")):
            value = source.get(source_key)
            if value:
                item[output_key] = value
        items.append(item)

    if not items:
        raise SystemExit("知乎热榜没有返回条目，停止生成。")

    captured_at = args.captured_at or datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M")
    data = json.dumps({"capturedAt": captured_at, "items": items}, ensure_ascii=False).replace("<", "\\u003c")
    template = template_path.read_text(encoding="utf-8-sig")
    pattern = re.compile(r'<script type="application/json" id="hot-data">.*?</script>', re.DOTALL)
    html, replacements = pattern.subn(
        lambda _: f'<script type="application/json" id="hot-data">{data}</script>', template, count=1
    )
    if replacements != 1:
        raise SystemExit("HTML 模板中未找到唯一的 #hot-data 数据节点。")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    date = captured_at[:10]
    destination = output_path(args.output_dir, date, "html")
    destination.write_text(html, encoding="utf-8")
    print(json.dumps({"html": str(destination.resolve()), "capturedAt": captured_at, "count": len(items)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
