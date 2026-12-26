"""Build prep/Go Handbook.html: one self-contained dark reading page from go-handbook/ch*.md.

Needs: pip install markdown pygments.   Run: python tools/build_site.py
"""
import glob, html, io, json, os, re

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), "Go Handbook.html")
GO_VERSION = "1.27.4"

PLANNED = []  # chapters not written yet (the book is complete and frozen)

FENCE = re.compile(r"^```(\w[\w-]*)?[ \t]*\n(.*?)\n```[ \t]*$", re.S | re.M)
DETAILS = re.compile(r"<details>\s*\n<summary>(.*?)</summary>\s*\n(.*?)\n</details>", re.S)
IMG = re.compile(r"!\[([^\]]*)\]\((diagrams/[^)]+\.svg)\)")


def code_html(lang, body):
    if lang == "output":
        lines = body.split("\n")
        if lines[0].strip() == "compile error":
            msg = "\n".join(lines[1:])
            return ('<div class="out err"><div class="out-label">Does not compile. The compiler reports:</div>'
                    f"<pre>{html.escape(msg)}</pre></div>")
        return f'<div class="out"><div class="out-label">Output</div><pre>{html.escape(body)}</pre></div>'
    try:
        lexer = get_lexer_by_name(lang or "text")
    except Exception:
        lexer = get_lexer_by_name("text")
    hl = highlight(body, lexer, HtmlFormatter(nowrap=True))
    label = {"go": "Go", "bash": "Terminal"}.get(lang, "")
    lab = f'<span class="code-lang">{label}</span>' if label else ""
    return f'<div class="code">{lab}<pre class="hl">{hl}</pre></div>'


def render_md(text, stash):
    """Markdown -> HTML, with code blocks, details blocks and diagrams handled outside the markdown parser."""
    def keep(fragment):
        stash.append(fragment)
        return f"\n\n@@STASH{len(stash) - 1}@@\n\n"

    text = FENCE.sub(lambda m: keep(code_html(m.group(1) or "", m.group(2))), text)

    def details(m):
        summary, body = m.group(1), m.group(2)
        inner = render_md(body, stash)
        return keep(f'<details class="qa"><summary>{summary}</summary><div class="ans">{inner}</div></details>')

    text = DETAILS.sub(details, text)

    def img(m):
        svg = io.open(os.path.join(ROOT, m.group(2)), encoding="utf-8").read()
        svg = svg.replace("<svg ", f'<svg role="img" aria-label="{html.escape(m.group(1))}" ', 1)
        return keep(f'<figure class="diagram">{svg}</figure>')

    text = IMG.sub(img, text)
    out = markdown.markdown(text, extensions=["tables", "sane_lists"])
    for _ in range(3):  # stashed fragments can contain other stashed fragments
        out = re.sub(r"<p>@@STASH(\d+)@@</p>", lambda m: stash[int(m.group(1))], out)
        out = re.sub(r"@@STASH(\d+)@@", lambda m: stash[int(m.group(1))], out)
    return out


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def build_chapter(path):
    src = io.open(path, encoding="utf-8").read()
    num = int(re.search(r"ch(\d+)", os.path.basename(path)).group(1))
    title = re.match(r"# Chapter \d+: (.+)", src).group(1).strip()
    body_md = src.split("\n", 1)[1]
    programs = len([m for m in FENCE.finditer(src) if m.group(1) == "go" and "package main" in m.group(2)])
    body = render_md(body_md, [])

    sections, search = [], []

    def h2(m):
        text = strip_tags(m.group(1))
        sid = "s" + re.sub(r"[^0-9a-z]+", "-", text.lower()).strip("-")[:40]
        kind = ""
        low = text.lower()
        if "under the hood" in low:
            kind = " hood"
        elif low.startswith("interview"):
            kind = " interview"
        elif low.startswith("predict"):
            kind = " puzzle"
        sections.append((sid, text))
        return f'<h2 id="{sid}" class="sec{kind}">{m.group(1)}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", h2, body)
    body = re.sub(r"<h3>(.*?)</h3>", lambda m: f'<h3 id="h-{re.sub(r"[^0-9a-z]+", "-", strip_tags(m.group(1)).lower()).strip("-")[:40]}">{m.group(1)}</h3>', body)
    body = body.replace("<blockquote>\n<p><strong>Trap:</strong>", '<blockquote class="trap">\n<p><strong>Trap:</strong>')
    body = body.replace("<blockquote>\n<p><strong>Coming from Java:</strong>", '<blockquote class="java">\n<p><strong>Coming from Java:</strong>')
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

    # search index: one entry per h2 section
    parts = re.split(r'(<h2 id="[^"]+"[^>]*>.*?</h2>)', body)
    intro = strip_tags(parts[0])
    search.append({"c": num, "s": "", "t": f"Chapter {num}: {title}", "x": intro[:4000]})
    for i in range(1, len(parts), 2):
        sid = re.search(r'id="([^"]+)"', parts[i]).group(1)
        search.append({"c": num, "s": sid, "t": strip_tags(parts[i]), "x": strip_tags(parts[i + 1])[:6000]})
    return {"num": num, "title": title, "body": body, "sections": sections, "programs": programs, "search": search}


def main():
    chapters = [build_chapter(p) for p in sorted(glob.glob(os.path.join(ROOT, "ch*.md")))]
    total_programs = sum(c["programs"] for c in chapters)
    pyg_css = HtmlFormatter(style="github-dark").get_style_defs(".hl")
    data = {
        "chapters": [{"n": c["num"], "t": c["title"], "sec": c["sections"], "p": c["programs"]} for c in chapters],
        "planned": PLANNED,
        "search": [e for c in chapters for e in c["search"]],
    }
    pages = "\n".join(
        f'<article class="chapter" id="page-ch{c["num"]:02d}" hidden>'
        f'<div class="eyebrow">Chapter {c["num"]}</div><h1>{html.escape(c["title"])}</h1>{c["body"]}'
        f'<div class="done-bar"><button class="done-btn" data-ch="{c["num"]}"></button></div>'
        f'<nav class="pager" data-ch="{c["num"]}"></nav></article>'
        for c in chapters
    )
    tpl = io.open(os.path.join(ROOT, "tools", "template.html"), encoding="utf-8").read()
    page = (tpl.replace("/*PYGMENTS*/", pyg_css)
               .replace("<!--PAGES-->", pages)
               .replace("/*DATA*/", "const DATA = " + json.dumps(data, ensure_ascii=False) + ";")
               .replace("{{GO_VERSION}}", GO_VERSION)
               .replace("{{PROGRAMS}}", str(total_programs)))
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(page)
    print(f"wrote {OUT}: {len(chapters)} chapters, {total_programs} verified programs, {len(page)//1024} KB")


main()
