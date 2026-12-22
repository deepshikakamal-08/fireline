"""Clicks through the app without a browser and with the internet blocked. Any error stops the test.
Run from the repo root (fireline folder)."""
import base64
import json
import re
import socket
import zlib
from pathlib import Path

real_connect = socket.socket.connect


def local_only(self, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "localhost", "::1"):
        raise OSError(f"the app tried to use the internet: {address}")
    return real_connect(self, address)


socket.socket.connect = local_only

import numpy as np
import streamlit as st
from streamlit.testing.v1 import AppTest

from data import load_data
from experiments.compare import WINDS
from ui import player, screens

REPLAYS = Path("data/replays")

app = AppTest.from_file("app.py", default_timeout=90).run()
state = app.session_state


def check(what):
    assert not app.exception, f"{what}: {app.exception[0].value}"
    print(f"{what} ✔", flush=True)


def page():
    return " ".join(m.value for m in app.markdown)


def open_tab(name):
    state["tab"] = name
    app.run()
    check(f"tab {name}")


def players():
    return [f.proto.srcdoc for f in app.get("iframe")]


# ---- the browser player gets exactly what the simulator recorded
data = json.loads(player.pack_all(REPLAYS, [200, 201, 202]))
for name, packed in data["runs"].items():
    with np.load(REPLAYS / f"{name}.npz") as f:
        run = dict(f)
    maps = np.frombuffer(zlib.decompress(base64.b64decode(packed["maps"])), np.uint8).reshape(-1, 64, 64)
    assert (player.unpack_cells(*maps[:3], 61) == run["fire"]).all(), f"{name}: the fire is not the same"
    assert (maps[3:].reshape(61, 2, 64, 64) == run["forecast"]).all(), f"{name}: the forecast is not the same"
    assert packed["burned"] == run["burned"].tolist() and packed["x"] == run["x"].tolist()
    text = " ".join(line for _, lines in packed["log"] for _, line in lines)
    assert ("wind shifts" in text) == ("_B_" in name), "the wind shift must be in the decision log"
    assert not re.search(r"C\d{4}|T\+|ETA", text), "the log must use plain words"
    print(f"replay {name}: {packed['burned'][-1]:,} ha ✔", flush=True)
assert len({tuple(p["burned"]) for p in data["runs"].values()}) == 12          # twelve really different replays

# ---- every tab opens
check("Mission Control loads")
html = players()[0]
assert "__DATA__" not in html and not re.search(r"""(src|href)=["']http""", html), "the player must work offline"
open_tab("Strategy Race")
assert 'MODE = "race"' in players()[0]
open_tab("3D Terrain")
assert 'MODE = "hills"' in players()[0]

# ---- You Command: six crews that follow our plan give exactly the recorded fire, other orders give another one
if load_data.available():
    from ui import command
    everyone = lambda order: ((0, (order,) * 6),)
    with np.load(REPLAYS / "hybrid_A_201.npz") as f:
        assert (command.play(201, WINDS[0], everyone(command.PLAN), 30)["fire"] == f["fire"][30]).all()
    with np.load(REPLAYS / "baseline_B_201.npz") as f:
        assert (command.play(201, WINDS[1], everyone(command.NEAREST), 30)["fire"] == f["fire"][30]).all()
    open_tab("You Command")
    for order in (*command.SIDES, command.STAY, command.PLAN):
        for i in range(1, 7):
            app.selectbox(key=f"crew{i}").set_value(order)
        app.button[0].click().run()
        check(f"order: {order}")
    assert state["game"]["step"] == 18 and "You, hour 3:00" in page()

open_tab("Blackout")
for scenario in ("CAL01", "BLIND01", "BLIND02"):
    for step in (18, 30, 42, 54, 66):
        state["scenario"], state["checkpoint"] = scenario, step
        app.run()
        check(f"Blackout {scenario} step {step}")
        assert ("only the organisers know" in page()) == (scenario != "CAL01")

open_tab("Data & Model")
open_tab("Mission Control")
# ---- without data/official/ (in the cloud) the saved screens show exactly the same
live = {(sc, c): screens.blackout(sc, c) for sc in screens.SCENARIOS for c in (18, 30, 42, 54, 66)} if load_data.available() else {}
ground = screens.ground()
load_data.available = lambda: False
assert screens.ground() == ground and all(screens.blackout(*k) == v for k, v in live.items()), "run: python -m ui.screens"
st.cache_data.clear()
for tab in ("Mission Control", "Strategy Race", "3D Terrain", "You Command", "Blackout", "Data & Model"):
    open_tab(tab)
    assert "showing precomputed results" in page()
print("App test passed, without internet ✔")
