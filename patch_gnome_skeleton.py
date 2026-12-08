#!/usr/bin/env python3
"""Make ValveBiped.Bip01 the sole root in every SMD in the model archive.

Usage:
    python patch_gnome_skeleton.py "decompiled gnome model.zip"

The original archive is left untouched. A new *_rootfixed.zip is written beside it.
"""
from pathlib import Path
import re
import sys
import zipfile

NODE_LINE = re.compile(r'^(\s*)(\d+)\s+"([^"]+)"\s+(-?\d+)(\s*)$')


def patch_smd(data: bytes):
    text = data.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)

    nodes_start = None
    for i, line in enumerate(lines):
        if line.strip() == "nodes":
            nodes_start = i + 1
            break
    if nodes_start is None:
        return data, False

    nodes = []
    root_index = None
    for i in range(nodes_start, len(lines)):
        raw = lines[i].rstrip("\r\n")
        if raw.strip() == "end":
            break
        match = NODE_LINE.match(raw)
        if not match:
            continue
        index = int(match.group(2))
        name = match.group(3)
        parent = int(match.group(4))
        nodes.append((i, raw, match, index, parent))
        if name == "ValveBiped.Bip01":
            root_index = index

    if root_index is None:
        return data, False

    changed = False
    for line_index, raw, match, index, parent in nodes:
        wanted_parent = -1 if index == root_index else (root_index if parent == -1 else parent)
        if parent == wanted_parent:
            continue
        newline = lines[line_index][len(raw):]
        lines[line_index] = (
            f'{match.group(1)}{match.group(2)} "{match.group(3)}" '
            f'{wanted_parent}{match.group(5)}{newline}'
        )
        changed = True

    return ("".join(lines).encode("utf-8"), True) if changed else (data, False)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python patch_gnome_skeleton.py <model.zip>")
    source = Path(sys.argv[1])
    if not source.is_file():
        raise SystemExit(f"file not found: {source}")
    output = source.with_name(source.stem + "_rootfixed" + source.suffix)

    changed = []
    checked = 0
    with zipfile.ZipFile(source, "r") as zin, zipfile.ZipFile(output, "w") as zout:
        for info in zin.infolist():
            payload = zin.read(info.filename)
            if info.filename.lower().endswith(".smd"):
                payload, did_change = patch_smd(payload)
                if did_change:
                    changed.append(info.filename)
                text = payload.decode("utf-8-sig", errors="replace")
                if "\\nnodes\\n" in text or text.lstrip().startswith("nodes"):
                    checked += 1
            zout.writestr(info, payload)

    if not changed:
        output.unlink(missing_ok=True)
        raise SystemExit("No SMD files needed changes; archive left unchanged.")
    print(f"Made ValveBiped.Bip01 the sole root in {len(changed)} SMD file(s). Audited {checked} SMD file(s).")
    for name in changed:
        print("  " + name)
    print(f"\nCreated: {output}")


if __name__ == "__main__":
    main()
