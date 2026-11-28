#!/usr/bin/env python3
"""用 browser-use 渲染海报 HTML，并裁成透明圆角卡片 PNG。"""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw


class PosterHandler(BaseHTTPRequestHandler):
    html_path: Path

    def do_GET(self) -> None:
        if self.path != "/poster.html":
            self.send_error(404)
            return
        content = self.html_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, _format: str, *_args: object) -> None:
        pass


def run_browser(browser: str, session: str, *args: str, timeout: int = 120) -> str:
    result = subprocess.run(
        [browser, "--session", session, *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description="导出透明圆角卡片形式的知乎热榜 PNG")
    parser.add_argument("--input", required=True, type=Path, help="已生成的热榜 HTML")
    parser.add_argument("--output", type=Path, help="PNG 输出路径，默认与 HTML 同名")
    args = parser.parse_args()

    html_path = args.input.resolve()
    if not html_path.is_file():
        parser.error(f"HTML 文件不存在：{html_path}")
    browser = shutil.which("browser-use")
    if not browser:
        raise SystemExit("找不到 browser-use 命令；请按技能要求使用现有浏览器截图能力，不要自动安装依赖。")

    output = args.output or html_path.with_suffix(".png")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        suffix = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%H%M%S")
        candidate = output.with_name(f"{output.stem}-{suffix}{output.suffix}")
        sequence = 2
        while candidate.exists():
            candidate = output.with_name(f"{output.stem}-{suffix}-{sequence}{output.suffix}")
            sequence += 1
        output = candidate
    output = output.resolve()

    handler = type("BoundPosterHandler", (PosterHandler,), {"html_path": html_path})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    session = f"zhihu-daily-{uuid.uuid4().hex[:8]}"

    try:
        url = f"http://127.0.0.1:{server.server_port}/poster.html"
        run_browser(browser, session, "open", url)
        style = (
            "html{width:1080px!important;min-width:0!important;margin:0!important;"
            "padding:0!important;background:transparent!important;overflow:hidden!important}"
            "body{width:1080px!important;min-width:0!important;min-height:0!important;"
            "margin:0!important;padding:0!important;background:transparent!important}"
            ".poster{margin:0!important}"
        )
        expression = (
            "(()=>{const s=document.createElement('style');s.textContent="
            + json.dumps(style)
            + ";document.head.append(s);const p=document.querySelector('.poster');"
            "if(!p)throw new Error('找不到 .poster 海报卡片');"
            "const r=p.getBoundingClientRect();return JSON.stringify({x:r.x,y:r.y,width:r.width,"
            "height:r.height,dpr:devicePixelRatio,radius:parseFloat(getComputedStyle(p).borderTopLeftRadius)||0,"
            "count:document.querySelectorAll('.item').length})})()"
        )
        result_text = run_browser(browser, session, "eval", expression)
        match = re.search(r"result:\s*(\{.*\})", result_text)
        if not match:
            raise RuntimeError(f"无法读取海报渲染信息：{result_text.strip()}")
        rect = json.loads(match.group(1))
        if rect["count"] < 1:
            raise RuntimeError("页面没有渲染任何热榜条目。")
        if rect["x"] < -0.5 or rect["y"] < -0.5:
            raise RuntimeError(f"海报位置异常：{rect}")

        with tempfile.TemporaryDirectory(prefix="zhihu-poster-") as temp_dir:
            screenshot = Path(temp_dir) / "full-page.png"
            run_browser(browser, session, "screenshot", str(screenshot), "--full")
            with Image.open(screenshot) as source:
                image = source.convert("RGBA")
                scale = rect["dpr"]
                left = round(rect["x"] * scale)
                top = round(rect["y"] * scale)
                width = round(rect["width"] * scale)
                height = round(rect["height"] * scale)
                right, bottom = left + width, top + height
                if left < 0 or top < 0 or right > image.width or bottom > image.height:
                    raise RuntimeError(
                        f"海报边界 {left},{top},{right},{bottom} 超出截图尺寸 {image.width}x{image.height}。"
                    )
                card = image.crop((left, top, right, bottom))

            radius = round(rect["radius"] * scale)
            mask = Image.new("L", card.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, card.width - 1, card.height - 1), radius=radius, fill=255
            )
            card.putalpha(mask)
            card.save(output, format="PNG", optimize=True)

    finally:
        try:
            run_browser(browser, session, "close", timeout=30)
        except (subprocess.SubprocessError, OSError):
            pass
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    with Image.open(output) as exported:
        if exported.format != "PNG" or exported.width == 0 or exported.height == 0:
            raise RuntimeError(f"PNG 导出结果无效：{output}")
        alpha = exported.getchannel("A")
        if alpha.getpixel((0, 0)) != 0:
            raise RuntimeError("PNG 圆角外侧并非透明像素。")
        dimensions = exported.size
    print(json.dumps({"png": str(output), "width": dimensions[0], "height": dimensions[1], "count": rect["count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
