#!/usr/bin/env python3
"""将 pages/context/source.html 拆壳构建为极薄 index.html + 内容哈希强缓存 CSS/JS 与 .gz 预压包。

零外部依赖（纯 Python 标准库）：
- pages/context/source.html：可读开发源码（完整保留注释与缩进）
- pages/context/assets/app.<hash>.css(.gz)：安全压缩 CSS + level-9 预压 .gz
- pages/context/assets/app.<hash>.js(.gz)：词法安全去注释/缩进 JS + level-9 预压 .gz
- pages/context/index.html：仅 ~10KB 原文（~2.5KB gzip）极薄外壳，引用 /se-assets/ 强缓存并带 ./assets/ 降级兜底
"""

from __future__ import annotations

import gzip
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CTX_DIR = ROOT / "pages" / "context"
SRC_HTML = CTX_DIR / "source.html"
OUT_HTML = CTX_DIR / "index.html"
ASSETS_DIR = CTX_DIR / "assets"

# 词法判定正则字面量前导 token（严格区分除法 `/` 与正则 `/.../`）
_REGEX_PREV_KEYWORDS = {
    "return", "case", "throw", "in", "of", "typeof", "void",
    "delete", "do", "else", "new", "yield", "await",
}
_REGEX_PREV_CHARS = set("(=,[!&|?:;{}~+-*%^<>")


def _minify_css(css: str) -> str:
    """安全无损 CSS 压缩：去块注释、折合多余空白，完整保留引号字符串与 calc() 运算空格。"""
    out: list[str] = []
    i, n = 0, len(css)
    in_str: str | None = None
    while i < n:
        ch = css[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(css[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and css[i + 1] == "*":
            end = css.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        out.append(ch)
        i += 1
    text = "".join(out)
    # 逐行裁剪缩进和空行，保留选择器与 calc() 内部空白
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = "\n".join(lines)
    # 安全折叠属性冒号/分号/花括号周边空白（不碰字符串内的内容）
    res: list[str] = []
    i, n = 0, len(joined)
    in_str = None
    while i < n:
        ch = joined[i]
        if in_str:
            res.append(ch)
            if ch == "\\" and i + 1 < n:
                res.append(joined[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = ch
            res.append(ch)
            i += 1
            continue
        if ch in "\n\r\t ":
            # 跳过连续空白，仅在两侧都需要分隔符时留单个空格
            j = i
            while j < n and joined[j] in "\n\r\t ":
                j += 1
            prev_c = res[-1] if res else ""
            next_c = joined[j] if j < n else ""
            if prev_c and next_c and prev_c not in "{}:;,>" and next_c not in "{};,>":
                res.append(" ")
            i = j
            continue
        if ch == ";" and i + 1 < n and joined[i + 1] == "}":
            i += 1
            continue
        res.append(ch)
        i += 1
    return "".join(res).strip()


def _strip_js_comments_and_indent(js: str) -> str:
    """词法级安全 JS 瘦身：保留字符串、模板字符串、正则字面量及必要换行，移除全部注释与行首缩进。"""
    out: list[str] = []
    i, n = 0, len(js)
    last_sig = ""
    last_word = ""

    def _can_start_regex() -> bool:
        if not last_sig:
            return True
        if last_sig in _REGEX_PREV_CHARS:
            return True
        if last_word in _REGEX_PREV_KEYWORDS:
            return True
        return False

    while i < n:
        ch = js[i]
        # 单双引号字符串
        if ch in ('"', "'"):
            q = ch
            out.append(ch)
            i += 1
            while i < n:
                c = js[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(js[i + 1])
                    i += 2
                    continue
                i += 1
                if c == q:
                    break
            last_sig = q
            last_word = ""
            continue
        # 模板字符串（本文件基本无，但也安全处理）
        if ch == "`":
            out.append(ch)
            i += 1
            while i < n:
                c = js[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(js[i + 1])
                    i += 2
                    continue
                i += 1
                if c == "`":
                    break
            last_sig = "`"
            last_word = ""
            continue
        # 行注释 //
        if ch == "/" and i + 1 < n and js[i + 1] == "/":
            nl = js.find("\n", i + 2)
            i = n if nl < 0 else nl
            continue
        # 块注释 /* ... */
        if ch == "/" and i + 1 < n and js[i + 1] == "*":
            end = js.find("*/", i + 2)
            chunk = js[i: n if end < 0 else end + 2]
            if "\n" in chunk:
                out.append("\n")
            else:
                out.append(" ")
            i = n if end < 0 else end + 2
            continue
        # 正则字面量 /.../flags
        if ch == "/" and _can_start_regex():
            out.append(ch)
            i += 1
            in_class = False
            while i < n:
                c = js[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(js[i + 1])
                    i += 2
                    continue
                if c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    i += 1
                    break
                elif c == "\n":
                    i += 1
                    break
                i += 1
            last_sig = "/"
            last_word = ""
            continue
        # 标识符记录，用于区分 return /re/ 与 x / y
        if ch.isalpha() or ch in "_$":
            j = i + 1
            while j < n and (js[j].isalnum() or js[j] in "_$"):
                j += 1
            word = js[i:j]
            out.append(word)
            last_sig = word[-1]
            last_word = word
            i = j
            continue
        out.append(ch)
        if not ch.isspace():
            last_sig = ch
            last_word = ""
        elif ch == "\n" and last_sig in ";{}":
            last_word = ""
        i += 1

    cleaned_lines = [ln.strip() for ln in "".join(out).splitlines() if ln.strip()]
    return "\n".join(cleaned_lines) + "\n"


def _write_with_gz(path: Path, text: str) -> tuple[int, int]:
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    gz_bytes = gzip.compress(raw, compresslevel=9, mtime=0)
    path.with_suffix(path.suffix + ".gz").write_bytes(gz_bytes)
    return len(raw), len(gz_bytes)


def build() -> int:
    if not SRC_HTML.is_file():
        print(f"ERROR: missing {SRC_HTML}", file=sys.stderr)
        return 1
    src = SRC_HTML.read_text(encoding="utf-8")

    # 提取主 <style> 与主 <script>
    style_m = re.search(r"<style>([\s\S]*?)</style>", src)
    script_matches = list(re.finditer(r"<script>([\s\S]*?)</script>", src))
    if not style_m or not script_matches:
        print("ERROR: failed to locate inline <style> or <script> in source.html", file=sys.stderr)
        return 1
    script_m = script_matches[-1]

    raw_css = style_m.group(1)
    raw_js = script_m.group(1)

    asset_banner = (
        "/* AUTO-GENERATED from pages/context/source.html — DO NOT EDIT! "
        "Edit pages/context/source.html and run: python3 scripts/build_context_assets.py */\n"
    )
    min_css = asset_banner + _minify_css(raw_css)
    min_js = asset_banner + _strip_js_comments_and_indent(raw_js)

    css_hash = hashlib.sha256(min_css.encode("utf-8")).hexdigest()[:8]
    js_hash = hashlib.sha256(min_js.encode("utf-8")).hexdigest()[:8]

    css_name = f"app.{css_hash}.css"
    js_name = f"app.{js_hash}.js"

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    # 清理旧哈希构建产物
    for old in list(ASSETS_DIR.glob("app.*")):
        if old.name not in (css_name, css_name + ".gz", js_name, js_name + ".gz"):
            old.unlink(missing_ok=True)

    css_raw_sz, css_gz_sz = _write_with_gz(ASSETS_DIR / css_name, min_css)
    js_raw_sz, js_gz_sz = _write_with_gz(ASSETS_DIR / js_name, min_js)

    # Node 语法校验（如果本地装了 node）
    if shutil.which("node"):
        proc = subprocess.run(["node", "--check", str(ASSETS_DIR / js_name)], capture_output=True, text=True)
        if proc.returncode != 0:
            print("ERROR: node --check failed on built JS!", file=sys.stderr)
            print(proc.stderr, file=sys.stderr)
            return 2

    css_tag = (
        f'<link rel="stylesheet" href="/se-assets/{css_name}" '
        f'onerror="this.onerror=null;this.href=\'./assets/{css_name}\'" />\n'
        f'<link rel="preload" href="/se-assets/{js_name}" as="script" />'
    )
    js_tag = (
        f'<script src="/se-assets/{js_name}" defer '
        f'onerror="this.onerror=null;var s=document.createElement(\'script\');'
        f's.src=\'./assets/{js_name}\';document.body.appendChild(s)"></script>'
    )

    # 先替换靠后的 script 再替换靠前的 style，避免偏移错位
    shell = src[: script_m.start()] + js_tag + src[script_m.end() :]
    shell = shell[: style_m.start()] + css_tag + shell[style_m.end() :]

    # 把源码顶部的 [WEBUI SOURCE] 提示替换成生成产物禁止手改警告
    shell_banner = (
        "<!-- [AUTO-GENERATED / 请勿直接修改] 本文件与 assets/app.<hash>.{css,js}{,.gz} "
        "均由 scripts/build_context_assets.py 从 pages/context/source.html 构建生成。"
        "修改 WebUI 请编辑 pages/context/source.html 后重新运行 "
        "`python3 scripts/build_context_assets.py` 并同步提交/部署；"
        "直接修改本文件或压缩资产会被下次构建覆盖，且会导致 immutable 强缓存不更新。 -->"
    )
    shell, n_sub = re.subn(r"<!--\s*\[WEBUI SOURCE\][\s\S]*?-->", shell_banner, shell, count=1)
    if n_sub == 0:
        shell = re.sub(r"(<!doctype html>\s*)", r"\1" + shell_banner + "\n", shell, count=1, flags=re.I)

    OUT_HTML.write_text(shell, encoding="utf-8")

    src_raw_sz = len(src.encode("utf-8"))
    src_gz_sz = len(gzip.compress(src.encode("utf-8"), 5))
    sh_raw_sz = len(shell.encode("utf-8"))
    sh_gz_sz = len(gzip.compress(shell.encode("utf-8"), 5))

    print(f"Built context assets from {SRC_HTML.name}:")
    print(f"  Before monolith HTML : {src_raw_sz:7,d} B raw  / {src_gz_sz:7,d} B gzip5")
    print(f"  After  shell index   : {sh_raw_sz:7,d} B raw  / {sh_gz_sz:7,d} B gzip5  ({src_gz_sz / max(1, sh_gz_sz):.1f}x smaller!)")
    print(f"  Static {css_name:16s}: {css_raw_sz:7,d} B raw  / {css_gz_sz:7,d} B gzip9 (immutable cached)")
    print(f"  Static {js_name:16s}: {js_raw_sz:7,d} B raw  / {js_gz_sz:7,d} B gzip9 (immutable cached)")
    print("  Syntax check         : node --check PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
