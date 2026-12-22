"""Turns the recorded decisions into short, plain sentences. It only changes the words, never the decisions."""
import re

import numpy as np

from data.load_data import cell_to_rc

COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


def compass(degrees):
    return COMPASS[round(degrees / 45) % 8]


def place(cell, fire):
    """'C2015' -> '0.8 km north-east of its centre', seen from the middle of the flames."""
    burning = np.argwhere(fire == 1)
    south, east = np.array(cell_to_rc(cell)) - (burning.mean(axis=0) if len(burning) else 32)
    km = np.hypot(south, east) / 10                              # 1 cell = 100 m
    return f"{km:.1f} km {compass(np.degrees(np.arctan2(east, -south)) % 360)} of its centre" if km >= 0.1 else "in its centre"


def cells(n, kind=""):
    return f"{n} {kind}cell{'s' * (int(n) != 1)}"


def order(entry, fire):
    """One crew's decision -> (what it does, where exactly, minutes to walk or None). Same 'what' = same order."""
    text = entry["text"]
    walk = re.search(r"ETA (\d+) min", text)
    minutes = int(walk[1]) if walk else None
    cell = re.search(r"C\d+", text)
    where = place(cell[0], fire) if cell else ""
    note = " · the way crosses a danger zone" if "crosses danger" in text else " · already there" if "already in position" in text else ""
    if entry["kind"] == "treat":
        out, saved, rest = re.search(r"(\d+) burning put out, (\d+) protected · rests (\d+) min", text).groups()
        done = [f"put out {cells(out, 'burning ')}"] * (out != "0") + [f"protected {cells(saved)}"] * (saved != "0")
        return f"{', '.join(done)} · now resting {rest} min", "", None
    if entry["kind"] == "safety":
        return "stopped before a danger zone, looking for a way around", "", None
    if text.startswith("no useful target"):
        return "wait, nothing useful to do right now", "", None
    if "no route" in text:
        return "wait, there is no safe way to the target yet", "", None
    if text.startswith("firebreak"):
        side = {"head": "ahead of", "flank": "beside", "rear": "behind"}[re.search(r"(\w+) of fire", text)[1]]
        chance = re.search(r"(\d+)% chance", text)[1]
        return f"cut a firebreak {side} the fire, {where} · {chance}% chance that fire comes there within 1 h{note}", "", minutes
    if text.startswith("direct attack"):
        return f"attack the fire directly{note}", "", minutes
    if text.startswith("attack"):
        return f"go to the nearest flames{note}", where, minutes
    return text, "", minutes


def headquarters(text):
    count = re.search(r"\d+", text)
    if "strategy: firebreaks" in text:
        return f"Control room → the fire is big ({cells(count[0])} burning): cut firebreaks around it"
    if "strategy: direct" in text:
        return f"Control room → the fire is small ({cells(count[0])} burning): attack it directly"
    if text.startswith("wind shifts"):
        return "Control room → the wind shifts and now blows to the north"
    if text.startswith("no cell is burning"):
        return "Control room → nothing burns any more, the fire is contained"
    return "Control room → " + text


def crews(numbers, everyone):
    if len(numbers) == everyone:
        return f"All {everyone} crews"
    names = [str(n) for n in numbers]
    return "Crew " + names[0] if len(names) == 1 else "Crews " + ", ".join(names[:-1]) + " and " + names[-1]


def sentences(entries, fire, everyone=6):
    """All decisions of one time step -> [[kind, sentence], ...]. Crews with the same order share one line."""
    lines, groups = [], {}
    for e in entries:
        if not re.fullmatch(r"U\d+", e["unit"]):
            lines.append([e["kind"], headquarters(e["text"])])
            continue
        what, where, minutes = order(e, fire)
        groups.setdefault((e["kind"], what), []).append((int(e["unit"][1:]), where, minutes))
    for (kind, what), members in groups.items():
        members.sort()
        walks = [m for _, _, m in members if m is not None]
        text = f"{crews([n for n, _, _ in members], everyone)} → {what}"
        if len(members) == 1 and members[0][1]:
            text += f", {members[0][1]}"
        if walks:
            text += f" · {min(walks)}{f'–{max(walks)}' if max(walks) > min(walks) else ''} min walk"
        lines.append([kind, text])
    return lines
