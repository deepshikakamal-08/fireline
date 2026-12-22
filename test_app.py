"""Clicks through the app without a browser and with the internet blocked. Any error stops the test.
Run from the repo root (fireline folder)."""
import socket

real_connect = socket.socket.connect


def local_only(self, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "localhost", "::1"):
        raise OSError(f"the app tried to use the internet: {address}")
    return real_connect(self, address)


socket.socket.connect = local_only

from streamlit.testing.v1 import AppTest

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


check("Mission Control loads")
app.button(key="one_step").click().run()
assert state.step == 1 and "T+10 min" in page()
app.button(key="play").click().run()
state["last_tick"] = 0.0                              # pretend the timer has passed
app.run()
assert state.playing and state.step == 2
app.button(key="play").click().run()
assert not state.playing
app.button(key="again").click().run()
assert state.step == 0
check("Step, Play, Pause, Restart")

app.select_slider(key="speed").set_value("8x").run()
app.slider(key="step").set_value(58).run()
app.button(key="play").click().run()
state["last_tick"] = 0.0
app.run()
assert state.step == 60 and not state.playing         # stops by itself at the end
check("Speed 8x stops at the end")

endings = set()
for seed in (200, 201, 202):
    for strategy in ("Baseline", "Hybrid"):
        for shifted in (False, True):
            app.selectbox(key="seed").set_value(seed).run()
            app.selectbox(key="strategy").set_value(strategy).run()
            app.toggle(key="shifted").set_value(shifted).run()
            app.slider(key="step").set_value(60).run()
            assert ("wind shifts" in page()) == shifted, "the wind shift must be in the decision log"
            endings.add(page().split("<strong>")[1].split("<")[0])
            check(f"fire {seed}, {strategy}, wind shift {shifted}: {page().split('<strong>')[1].split('<')[0]}")
assert len(endings) == 12                             # twelve really different replays

for tab in ("Strategy Race", "3D Terrain"):
    open_tab(tab)
    assert state.seed == 202 and state.shifted and state.step == 60       # choices survive the tab change
    for shifted in (False, True):
        app.toggle(key="shifted").set_value(shifted).run()
        for step in (0, 20, 60):
            app.slider(key="step").set_value(step).run()
        check(f"{tab}, wind shift {shifted}")

open_tab("Blackout")
for scenario in ("CAL01", "BLIND01", "BLIND02"):
    for step in (18, 30, 42, 54, 66):
        state["scenario"], state["checkpoint"] = scenario, step
        app.run()
        check(f"Blackout {scenario} step {step}")
        assert ("only the organisers know" in " ".join(i.value for i in app.info)) == (scenario != "CAL01")

open_tab("Data & Model")
open_tab("Mission Control")
assert state.seed == 202
print("App test passed, without internet ✔")
