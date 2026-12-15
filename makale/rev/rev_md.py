"""Applies the LaTeX revisions of rev_tr.py to makale_tr_v2.md (the source of the Word/Google Doc version).

Usage: python rev_md.py makale_tr_v2.md citemap.json rev_tr.py
"""
import json
import re
import sys

md_path, map_path, rev_path = sys.argv[1:4]
md = open(md_path, encoding="utf-8").read()
cm = json.load(open(map_path))
old_num, new_num = cm["old"], cm["new"]
old_inv = {v: k for k, v in old_num.items()}


def fmt(nums):
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        if j - i >= 2:
            out.append(f"[{nums[i]}]–[{nums[j]}]")
        else:
            out.extend(f"[{n}]" for n in nums[i:j + 1])
        i = j + 1
    return ", ".join(out)


# 1) renumber existing citations in the body
body, refs = md.split("\n# Kaynaklar", 1)
grp = re.compile(r"\[(\d+)\](?:(?:, |–)\[\d+\])*")


def renum(m):
    txt = m.group(0)
    toks = re.findall(r"(–)?\[(\d+)\]", txt)
    olds, prev = [], None
    for dash, n in toks:
        n = int(n)
        if dash and prev is not None:
            olds.extend(range(prev + 1, n + 1))
        else:
            olds.append(n)
        prev = n
    keys = [old_inv[n] for n in olds]
    news = [new_num[k] for k in keys if k in new_num]
    return fmt(news) if news else ""


body = grp.sub(renum, body)

# 2) collect the LaTeX replacement pairs from rev_tr.py
src = open(rev_path, encoding="utf-8").read()
start = src.index("# ---------- title")
end = src.index("# ---------- italic task names")
pairs = []
exec(src[start:end], {"rep": lambda o, n, count=1: pairs.append((o, n)), "s": ""})


def tex2md(t):
    t = re.sub(r"\\cite\{([^}]+)\}", lambda m: fmt([new_num[k] for k in m.group(1).split(",") if k in new_num]), t)
    t = re.sub(r"~?\\cite", "", t)
    for a, b in [("``", '"'), ("''", '"'), ("$-$", "−"), ("$\\times$", "×"), ("$\\pm$", "±"), ("\\%", "%"),
                 ("N$\\cdot$m", "N·m"), ("$^\\circ$", "°"), ("--", "–"), ("\\_", "_"), ("~", " "),
                 ("$z = 0{,}42$ m", "*z* = 0,42 m"), ("$z = 0{,}445$ m", "*z* = 0,445 m")]:
        t = t.replace(a, b)
    t = re.sub(r"\\texttt\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\\textit\{([^}]*)\}", r"*\1*", t)
    return t


fails = []
for o, n in pairs:
    if "\\title{" in o or "\\ead{" in o or "\\subsection" in o or "\\begin{equation}" in o or "\\caption" in o or "\\item" in o:
        fails.append((o, n))
        continue
    mo, mn = tex2md(o), tex2md(n)
    if "\\" in mo or "\\" in mn:
        fails.append((o, n))
        continue
    c = body.count(mo)
    if c != 1:
        fails.append((o, n))
        continue
    body = body.replace(mo, mn)

open(md_path, "w", encoding="utf-8").write(body + "\n# Kaynaklar" + refs)
json.dump([[tex2md(o), tex2md(n)] for o, n in fails], open("/tmp/md_fails.json", "w"), ensure_ascii=False, indent=1)
print("applied", len(pairs) - len(fails), "of", len(pairs), "; manual:", len(fails))
