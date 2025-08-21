import os, re
from typing import Dict, List
from PySide6 import QtGui
from config import DEBUG

_num_pattern = re.compile(r"(\d+)")

def _natural_key(name: str):
    m = _num_pattern.search(name)
    return (int(m.group(1)) if m else 0, name.lower())

def load_frames(folder: str, debug: bool = False):
    if not os.path.isdir(folder):
        if debug:
            print(f"[PET] Folder not found: {folder}")
        return []
    files = [f for f in os.listdir(folder) if f.lower().endswith('.png')]
    files.sort(key=_natural_key)
    frames = []
    for f in files:
        path = os.path.join(folder, f)
        pm = QtGui.QPixmap(path)
        if pm.isNull():
            if debug:
                print(f"[PET] Skipped unreadable: {path}")
            continue
        frames.append(pm)
    if debug:
        print(f"[PET] Loaded {len(frames)} frame(s) from {folder}")
    return frames

def load_all_states(base_dir: str, states: List[str], debug: bool = False) -> Dict[str, List[QtGui.QPixmap]]:
    result = {}
    for state in states:
        path = os.path.join(base_dir, state)
        frames = load_frames(path, debug=debug)
        if frames:
            result[state] = frames
    if debug:
        print(f"[PET] States loaded: {list(result.keys())}")
    return result
