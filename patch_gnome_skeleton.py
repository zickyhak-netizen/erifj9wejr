#!/usr/bin/env python3
"""Patch the gnome model's SMD hierarchy so ValveBiped.Bip01 is the sole root.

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
    # SMD files are text; preserve their original newline convention.
    text = data.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)

    nodes_start = None
    skeleton_start = None
    for i, line in enumerate(lines):
        if line.strip() == "nodes":
            nodes_start = i + 1
        elif nodes_start is not None and line.strip() == "end":
            skeleton_start = i + 1
            break
    if nodes_start is None:
        return data, False

    root_index = pelvis_index = None
    root_parent = pelvis_parent = None
    for i in range(nodes_start, len(lines)):
        raw = lines[i].rstrip("\r\n")
        if raw.strip() == "end":
            break
        m = NODE_LINE.match(raw)
        if not m:
            continue
        idx, name, parent = int(m.group(2)), m.group(3), int(m.group(4))
        if name == "ValveBiped.Bip01":
            root_index, root_parent = idx, parent
        elif name == "ValveBiped.Bip01_Pelvis":
            pelvis_index, pelvis_parent = idx, parent

    if root_index is None or pelvis_index is None:
        return data, False
    if root_parent != -1 or pelvis_parent != -1:
        return data, False

    for i in range(nodes_start, len(lines)):
        raw = lines[i].rstrip("\r\n")
        if raw.strip() == "end":
            break
        m = NODE_LINE.match(raw)
        if m and int(m.group(2)) == pelvis_index:
            newline = lines[i][len(raw):]
            lines[i] = (
                f'{m.group(1)}{m.group(2)} "{m.group(3)}" '
                f'{root_index}{m.group(5)}{newline}'
            )
            return "".join(lines).encode("utf-8"), True
    return data, False


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python patch_gnome_skeleton.py <model.zip>")
    source = Path(sys.argv[1])
    if not source.is_file():
        raise SystemExit(f"file not found: {source}")
    output = source.with_name(source.stem + "_rootfixed" + source.suffix)

    changed = []
    with zipfile.ZipFile(source, "r") as zin, zipfile.ZipFile(output, "w") as zout:
        for info in zin.infolist():
            payload = zin.read(info.filename)
            if info.filename.lower().endswith(".smd"):
                payload, did_change = patch_smd(payload)
                if did_change:
                    changed.append(info.filename)
            zout.writestr(info, payload)

    if not changed:
        output.unlink(missing_ok=True)
        raise SystemExit("No SMD files had both bones as independent roots; archive left unchanged.")
    print(f"Patched {len(changed)} SMD file(s):")
    for name in changed:
        print("  " + name)
    print(f"\nCreated: {output}")


if __name__ == "__main__":
    main()
