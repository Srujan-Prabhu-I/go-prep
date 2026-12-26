"""Run gofmt on every complete ```go program (one containing 'package main') in the chapter files, in place."""
import glob, io, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pat = re.compile(r"(```go\n)(.*?)(\n```)", re.S)
changed = 0
for f in sorted(glob.glob(os.path.join(ROOT, "ch*.md"))):
    s = io.open(f, encoding="utf-8").read()
    def fix(m):
        global changed
        code = m.group(2)
        if "package main" not in code:
            return m.group(0)
        r = subprocess.run(["gofmt"], input=code + "\n", capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            print("gofmt failed in", os.path.basename(f), r.stderr[:200]); return m.group(0)
        out = r.stdout.rstrip("\n")
        if out != code:
            changed += 1
        return m.group(1) + out + m.group(3)
    s2 = pat.sub(fix, s)
    if s2 != s:
        io.open(f, "w", encoding="utf-8", newline="\n").write(s2)
print("blocks reformatted:", changed)
