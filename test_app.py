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


def check(what):
    assert not app.exception, f"{what}: {app.exception[0].value}"
    print(f"{what} ✔")


def radio(label, nr=0):
    return [r for r in app.radio if r.label == label][nr]


def clock():
    return next(m.value for m in app.metric if m.label == "Clock")


check("all five tabs load")
app.button(key="one_step").click().run()
assert clock() == "T + 10 min"
check("Step")
app.button(key="play").click().run()
app.run()
assert app.session_state.playing and app.session_state.step > 1
app.button(key="play").click().run()
assert not app.session_state.playing
check("Play and Pause")

for strategy in ("Baseline", "Hybrid"):
    for wind in ("Official weather", "Shift to north at step 20"):
        for area in ("3x3 only", "Up to full capacity"):
            radio("Strategy").set_value(strategy)
            radio("Wind").set_value(wind)
            radio("Cells a unit may treat").set_value(area).run()
            assert clock() == "T + 0 min"                     # a new choice starts again
            app.slider(key="step").set_value(app.slider(key="step").max).run()
            check(f"{strategy}, {wind}, {area}: to the end ({clock()})")

app.selectbox[0].set_value("Other seed").run()
app.number_input[0].set_value(777).run()
check("a seed that is not saved")

for fire in ("CAL01", "BLIND01", "BLIND02"):
    for step in (18, 30, 42, 54, 66):
        radio("Fire").set_value(fire)
        radio("Checkpoint (step)").set_value(step).run()
    check(f"Blackout {fire}, all 5 checkpoints")
print("App test passed, without internet ✔")
