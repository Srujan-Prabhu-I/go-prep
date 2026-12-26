"""Run every complete Go program in the handbook and compare it with its stated output.

A ```go block containing `package main`, followed (blank lines, <details>, <summary> allowed between)
by an ```output block, is a checked pair.
- Output block starting with "compile error" -> the build must fail and every later line must appear in the error text.
- Output block whose last line is "..." -> the real output must start with the lines before it.
- Otherwise the trimmed output (stdout+stderr, exit-status lines dropped) must match exactly.
Usage: python check_examples.py [chapter-file ...]   (default: all ch*.md)
"""
import os, re, subprocess, sys, tempfile, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FENCE = re.compile(r"^```(\w[\w-]*)?\s*$")

def blocks(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    out, i = [], 0
    while i < len(lines):
        m = FENCE.match(lines[i])
        if m and m.group(1):
            lang, start, body = m.group(1), i + 1, []
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                body.append(lines[i]); i += 1
            out.append((lang, start, "\n".join(body), i))
        i += 1
    return out, lines

def pairs(path):
    bl, lines = blocks(path)
    res = []
    for k, (lang, start, body, end) in enumerate(bl):
        if lang != "go" or "package main" not in body:
            continue
        if k + 1 < len(bl) and bl[k + 1][0] == "output":
            between = lines[end + 1: bl[k + 1][1] - 1]
            if all(not l.strip() or l.strip().startswith(("<details", "<summary")) for l in between):
                res.append((start, body, bl[k + 1][2]))
                continue
        res.append((start, body, None))
    return res

def run(code):
    d = tempfile.mkdtemp(prefix="gohb")
    open(os.path.join(d, "go.mod"), "w").write("module example\n\ngo 1.27\n")
    open(os.path.join(d, "main.go"), "w", encoding="utf-8").write(code)
    b = subprocess.run(["go", "build", "-o", "prog.exe", "."], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if b.returncode != 0:
        return "BUILD", b.stdout + b.stderr
    r = subprocess.run([os.path.join(d, "prog.exe")], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    txt = (r.stdout + r.stderr).replace("\r\n", "\n")
    txt = "\n".join(l for l in txt.split("\n") if not l.startswith("exit status"))
    return "RUN", txt.strip()

def main():
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, "ch*.md")))
    bad = total = unpaired = skipped = 0
    for f in files:
        for line, code, exp in pairs(f):
            if "//go:embed" in code:  # needs files on disk: verified by hand in a real module
                skipped += 1
                continue
            total += 1
            name = f"{os.path.basename(f)}:{line}"
            if exp is None:
                unpaired += 1
                kind, got = run(code)
                if kind == "BUILD":
                    bad += 1; print(f"FAIL {name}: program without output block does not build\n{got}")
                continue
            kind, got = run(code)
            exp = exp.strip()
            if exp.startswith("compile error"):
                need = [l.strip() for l in exp.split("\n")[1:] if l.strip()]
                if kind != "BUILD" or any(n not in got for n in need):
                    bad += 1; print(f"FAIL {name}: expected compile error {need}\n--- got ({kind}):\n{got}\n")
                continue
            if kind == "BUILD":
                bad += 1; print(f"FAIL {name}: build failed\n{got}\n"); continue
            el = exp.split("\n")
            ok = got.split("\n")[:len(el) - 1] == el[:-1] if el[-1].strip() == "..." else got == exp
            if not ok:
                bad += 1; print(f"FAIL {name}\n--- expected:\n{exp}\n--- got:\n{got}\n")
    print(f"{total} programs checked ({unpaired} without an output block, build-only; {skipped} embed programs skipped), {bad} failed")
    sys.exit(1 if bad else 0)

main()
