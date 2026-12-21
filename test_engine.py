"""Quick check of the fire engine: start a fire in the centre, run 30 steps, save a picture."""
import os
import matplotlib
matplotlib.use("Agg")                     # save to file, no window
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from sim.engine import init_state, step, N, STEP_MIN

SEED, STEPS = 42, 30

# synthetic terrain: does not need the data files, and its numbers never change
state = init_state(seed=SEED, wind={"dir_deg": 90, "speed_kmh": 15}, source="synthetic")   # wind blowing east
print(f"Fire starts at centre ({N // 2}, {N // 2}), wind {state['wind']}")
for _ in range(STEPS):
    state = step(state)
    m = state["metrics"]
    print(f"step {state['t']:2d} ({state['t'] * STEP_MIN:3d} min): "
          f"burned cells = {m['burned_cells']:4d}  contained = {m['contained']}")

# Same seed must give exactly the same fire
again = init_state(seed=SEED, wind={"dir_deg": 90, "speed_kmh": 15}, source="synthetic")
for _ in range(STEPS):
    again = step(again)
assert (again["fire"] == state["fire"]).all(), "same seed gave a different result!"
print("Repeat run with same seed: identical ✔")

# Save picture: green unburnt, red burning, black burnt, blue suppressed
os.makedirs("outputs", exist_ok=True)
colors = ListedColormap(["#2e8b3d", "#e8231a", "#111111", "#2a6fdb"])
plt.figure(figsize=(6, 6))
plt.imshow(state["fire"], cmap=colors, vmin=0, vmax=3)
plt.title(f"Fire after {STEPS} steps ({STEPS * STEP_MIN} min), wind → east")
plt.axis("off")
plt.savefig("outputs/final_grid.png", dpi=120, bbox_inches="tight")
print("Saved outputs/final_grid.png")
