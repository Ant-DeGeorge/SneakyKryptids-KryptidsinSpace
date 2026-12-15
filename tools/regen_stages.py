#!/usr/bin/env python3
"""Regenerate only the four stages' data (scenery, rows, sprites, bosses, BG palette library and
src/stage_defs.c) without the reference photos that the portraits and title art need.

gen_assets.py is run into a scratch folder (missing ref/ photos are replaced by grey stand-ins),
then only the stage arrays and defines are copied into src/. Everything else in src/ (portraits,
title, font, HUD) is left exactly as committed. Run from the repo root:
    python3 tools/regen_stages.py
"""
import os, re, sys, shutil, tempfile
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "src")
STAGE = re.compile(r"^(s[1-4]_|S[1-4]_|BP_|bg_pal_lib$)")

def key(line):
    m = re.match(r"\s*#define (\w+)", line) or re.match(r"\s*(?:extern )?const \w+ (\w+)\[", line)
    return m.group(1) if m else None

def merge(old, new):
    """lines of old with stage entries taken from new (stage entries missing from new are dropped)."""
    newd = {key(l): l for l in new if key(l)}
    out, seen = [], set()
    for l in old:
        k = key(l)
        if k and STAGE.match(k):
            if k in newd: out.append(newd[k]); seen.add(k)
            continue
        out.append(l)
    extra = [l for l in new if key(l) and STAGE.match(key(l)) and key(l) not in seen]
    if extra:                                   # new stage entries go before the closing line(s)
        tail = 1 if out and out[-1].startswith("#endif") else 0
        out[len(out) - tail:len(out) - tail] = extra
    return out

def main():
    tmp = tempfile.mkdtemp()
    shutil.copytree(SRC, os.path.join(tmp, "src"))
    os.makedirs(os.path.join(ROOT, "build", "preview"), exist_ok=True)
    real_open = Image.open
    def fake_open(fp, *a, **k):
        if isinstance(fp, str) and "/ref/" in fp.replace("\\", "/") and not os.path.exists(fp):
            return Image.new("RGB", (1200, 1600), (128, 128, 128))
        return real_open(fp, *a, **k)
    Image.open = fake_open
    code = open(os.path.join(ROOT, "tools", "gen_assets.py")).read()
    code = code.replace('SRC = os.path.join(ROOT, "src")', f'SRC = {os.path.join(tmp, "src")!r}')
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    g = {"__name__": "__main__", "__file__": os.path.join(ROOT, "tools", "gen_assets.py")}
    exec(compile(code, "gen_assets.py", "exec"), g)
    changed = []
    for fn in sorted(os.listdir(os.path.join(tmp, "src"))):
        if not (fn.startswith("assets") or fn == "stage_defs.c"): continue
        new = open(os.path.join(tmp, "src", fn)).read()
        dst = os.path.join(SRC, fn)
        if fn == "stage_defs.c": out = new
        else:
            old = open(dst).read() if os.path.exists(dst) else ""
            out = "\n".join(merge(old.split("\n"), new.split("\n")))
        if out != (open(dst).read() if os.path.exists(dst) else None):
            open(dst, "w").write(out); changed.append(fn)
    # bank size check on the merged files
    for fn in os.listdir(SRC):
        m = re.match(r"assets_b(\d+)\.c$", fn)
        if not m: continue
        n = 0
        for l in open(os.path.join(SRC, fn)):
            mm = re.match(r"const (\w+) \w+\[\] = \{(.*)\};", l)
            if mm: n += (len(mm.group(2).split(",")) * (2 if mm.group(1) == "uint16_t" else 1))
        assert n <= 16384, f"{fn}: {n} bytes"
    shutil.rmtree(tmp)
    print("changed:", changed or "nothing")

if __name__ == "__main__":
    main()
