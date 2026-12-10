#!/usr/bin/env python3
"""Inspect every SMD node hierarchy in the supplied decompiled model ZIP."""
from pathlib import Path
import re, sys, zipfile

NODE = re.compile(r'^\s*(\d+)\s+"([^"]+)"\s+(-?\d+)\s*$')

def read_nodes(data):
    lines = data.decode("utf-8-sig", errors="replace").splitlines()
    try:
        i = next(i for i, line in enumerate(lines) if line.strip() == "nodes") + 1
    except StopIteration:
        return []
    nodes = []
    for line in lines[i:]:
        if line.strip() == "end":
            break
        m = NODE.match(line)
        if m:
            nodes.append((int(m.group(1)), m.group(2), int(m.group(3))))
    return nodes

def main():
    archive = Path(sys.argv[1])
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.lower().endswith(".smd"):
                continue
            nodes = read_nodes(z.read(name))
            if not nodes:
                continue
            by_id = {n[0]: n for n in nodes}
            children = {}
            for idx, bone, parent in nodes:
                children.setdefault(parent, []).append((idx, bone))
            print(f"\n=== {name} ({len(nodes)} bones) ===")
            roots = children.get(-1, [])
            print("ROOTS:", ", ".join(f"{n}[{i}]" for i,n in roots) or "(none)")
            def walk(idx, depth=0, seen=None):
                seen = set() if seen is None else seen
                if idx in seen: return
                seen.add(idx)
                node = by_id.get(idx)
                if not node: return
                print("  " * depth + f"{node[1]} [{idx}]")
                for child, _ in children.get(idx, []):
                    walk(child, depth+1, seen)
            for idx, name in roots:
                walk(idx)
            missing = [(i,n,p) for i,n,p in nodes if p != -1 and p not in by_id]
            if missing:
                print("MISSING PARENTS:", missing)
if __name__ == "__main__":
    main()
