#!/usr/bin/env python3
"""
Build the flat submission package for Image and Vision Computing (Editorial Manager keeps no subfolders).

Reads main.tex and writes submission/ next to this file:
  main.tex             main.tex with every \\input{tables/...} inlined and the figures renamed Figure_1.pdf ...
                       in order of appearance (the appendix figure becomes Figure_A1.pdf); no \\graphicspath
  refs.bib, main.bbl   bibliography source and the processed list (main.bbl from the test build)
  Figure_*.pdf         the figure files, copied from ../figures under the new names
  main.pdf             built from the package itself with tectonic, to show the package is self-contained
  Highlights.txt       highlights.txt (the guide asks for "highlights" in the file name)
  Graphical_abstract.tif
  Cover_letter.pdf     compiled from cover_letter.tex at build time (it prints the build date)
main.tex in this folder stays the master; rerun this script after every edit.

Usage:  python3 make_submission.py [--tectonic PATH]
"""

import argparse
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")
OUT = os.path.join(HERE, "submission")
TECTONIC = "/export/hbku-research/rakh90100/physweep_revision/envs/tex/bin/tectonic"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tectonic", default=TECTONIC)
    a = ap.parse_args()
    src = open(os.path.join(HERE, "main.tex")).read()

    src, n = re.subn(r"^\\graphicspath\{.*\}\n", "", src, flags=re.M)
    assert n == 1, "expected one \\graphicspath line"

    def inline(m):
        # \input yields two spaces after the table: the file's last line end and the main file's line end. TeX
        # drops only one at the paragraph end, so the four tables set without \resizebox keep one (a 1.8 pt shift).
        # " {}" plus the main file's line end gives the same two spaces; the PDF then matches the master exactly.
        return open(os.path.join(HERE, "tables", m.group(1))).read().rstrip("\n") + " {}"
    src, n_tab = re.subn(r"\\input\{tables/([^}]+)\}", inline, src)

    appendix = src.index("\\appendix")
    names, k = {}, 0
    for m in re.finditer(r"\\includegraphics(\[[^\]]*\])?\{([^}]+)\}", src):
        f = m.group(2)
        if f in names:
            continue
        if m.start() > appendix:
            names[f] = "Figure_A%d.pdf" % (sum(v.startswith("Figure_A") for v in names.values()) + 1)
        else:
            k += 1
            names[f] = "Figure_%d.pdf" % k
    src = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)([^}]+)\}", lambda m: m.group(1) + names[m.group(2)] + "}", src)

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    with open(os.path.join(OUT, "main.tex"), "w") as f:
        f.write(src)
    for old, new in names.items():
        shutil.copy2(os.path.join(FIG, old), os.path.join(OUT, new))
    shutil.copy2(os.path.join(HERE, "refs.bib"), OUT)
    shutil.copy2(os.path.join(HERE, "highlights.txt"), os.path.join(OUT, "Highlights.txt"))
    shutil.copy2(os.path.join(FIG, "graphical_abstract.tif"), os.path.join(OUT, "Graphical_abstract.tif"))

    # build from the package alone, in a temporary copy, and keep only main.pdf and main.bbl
    with tempfile.TemporaryDirectory() as tmp:
        for f in ["main.tex", "refs.bib"] + list(names.values()):
            shutil.copy2(os.path.join(OUT, f), tmp)
        r = subprocess.run([a.tectonic, "--keep-intermediates", "--keep-logs", "main.tex"], cwd=tmp,
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(r.stderr[-3000:])
        log = open(os.path.join(tmp, "main.log"), errors="replace").read()
        undefined = re.findall(r"(?:Reference|Citation) `[^']+' .*undefined", log)
        shutil.copy2(os.path.join(tmp, "main.pdf"), OUT)
        shutil.copy2(os.path.join(tmp, "main.bbl"), OUT)
        # the cover letter prints \today, so it is compiled afresh: its date is the day the package is built
        shutil.copy2(os.path.join(HERE, "cover_letter.tex"), tmp)
        r = subprocess.run([a.tectonic, "cover_letter.tex"], cwd=tmp, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(r.stderr[-3000:])
        shutil.copy2(os.path.join(tmp, "cover_letter.pdf"), os.path.join(OUT, "Cover_letter.pdf"))

    print(f"tables inlined: {n_tab}; figures: " + ", ".join(f"{o} -> {n}" for o, n in names.items()))
    print("undefined references/citations:", undefined or "none")
    print("wrote", OUT, sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
