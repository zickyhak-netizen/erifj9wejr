#!/usr/bin/env python3
"""Repair the split ValveBiped root in every SMD in the decompiled gnome archive.

The stock hierarchy has both ValveBiped.Bip01 and ValveBiped.Bip01_Pelvis
as separate roots. A normal ValveBiped hierarchy has Bip01 as the sole root
and the pelvis directly beneath it. This preserves all bone names, indices,
and SMD transforms; it only repairs node parent links.
"""
from pathlib import Path
import re
import sys
import tempfile
import zipfile

NODE_LINE = re.compile(r'^(\s*)(\d+)\s+"([^"]+)"\s+(-?\d+)(\s*)$')

def patch_smd(data: bytes, filename: str):
    text = data.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == "nodes") + 1
    except StopIteration:
        return data, False

    nodes = []
    root_id = None
    for i in range(start, len(lines)):
        raw = lines[i].rstrip("\r\n")
        if raw.strip() == "end":
            break
        m = NODE_LINE.match(raw)
        if not m:
            continue
        idx, name, parent = int(m.group(2)), m.group(3), int(m.group(4))
        nodes.append((i, raw, m, idx, name, parent))
        if name == "ValveBiped.Bip01":
            if root_id is not None:
                raise ValueError(f"{filename}: duplicate ValveBiped.Bip01")
            root_id = idx

    if not nodes or root_id is None:
        return data, False

    ids = {n[3] for n in nodes}
    if len(ids) != len(nodes):
        raise ValueError(f"{filename}: duplicate bone indices")

    changed = False
    for line_index, raw, m, idx, name, parent in nodes:
        wanted = -1 if idx == root_id else (root_id if parent == -1 else parent)
        if wanted != -1 and wanted not in ids:
            raise ValueError(f"{filename}: bone {name} has missing parent {wanted}")
        if parent != wanted:
            newline = lines[line_index][len(raw):]
            lines[line_index] = (
                f'{m.group(1)}{m.group(2)} "{m.group(3)}" '
                f'{wanted}{m.group(5)}{newline}'
            )
            changed = True

    if changed:
        # Validate the resulting hierarchy has one root and no parent cycles.
        parents = {n[3]: (root_id if n[5] == -1 and n[3] != root_id else n[5]) for n in nodes}
        parents[root_id] = -1
        roots = [idx for idx, parent in parents.items() if parent == -1]
        if roots != [root_id]:
            raise ValueError(f"{filename}: expected only Bip01 as root, got {roots}")
        for idx in parents:
            seen = set()
            cur = idx
            while cur != -1:
                if cur in seen:
                    raise ValueError(f"{filename}: parent cycle at bone index {cur}")
                seen.add(cur)
                cur = parents[cur]
        return "".join(lines).encode("utf-8"), True
    return data, False

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python patch_gnome_skeleton.py <model.zip>")
    source = Path(sys.argv[1])
    if not source.is_file():
        raise SystemExit(f"file not found: {source}")

    changed = []
    temp = source.with_name(source.name + ".tmp")
    try:
        with zipfile.ZipFile(source, "r") as zin, zipfile.ZipFile(temp, "w") as zout:
            for info in zin.infolist():
                payload = zin.read(info.filename)
                if info.filename.lower().endswith(".smd"):
                    payload, did_change = patch_smd(payload, info.filename)
                    if did_change:
                        changed.append(info.filename)
                zout.writestr(info, payload)
        if not changed:
            raise SystemExit("No SMD hierarchy changes were needed; original archive left untouched.")
        # Re-open and validate that all edited SMDs now have a single Bip01 root.
        with zipfile.ZipFile(temp, "r") as check:
            for name in changed:
                data = check.read(name).decode("utf-8-sig")
                block = data.split("nodes", 1)[1].split("end", 1)[0]
                roots = [m.group(3) for line in block.splitlines()
                         if (m := NODE_LINE.match(line)) and int(m.group(4)) == -1]
                if roots != ["ValveBiped.Bip01"]:
                    raise ValueError(f"{name}: post-write root validation failed: {roots}")
        temp.replace(source)
    finally:
        temp.unlink(missing_ok=True)

    print(f"Repaired {len(changed)} SMD hierarchies in {source.name}:")
    for name in changed:
        print(f"  {name}")
    print("ValveBiped.Bip01 is now the sole root; pelvis is parented to Bip01.")
    print("Bone names, indices, geometry, and animation transforms were preserved.")

if __name__ == "__main__":
    main()
