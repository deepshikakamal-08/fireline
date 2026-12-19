"""Run the BASELINE strategy (each unit chases the nearest fire) and save a picture."""
import os
import time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

from sim.agents import run_scenario
from sim.engine import STEP_MIN

start = time.time()
result = run_scenario(seed=42, strategy="baseline", n_units=4,
                      wind_schedule={0: {"dir_deg": 90, "speed_kmh": 15}}, max_steps=60)
m, state = result["metrics"], result["state"]

print(f"Baseline run finished in {time.time() - start:.1f} s, {len(result['history'])} steps")
print(f"  burned cells     : {m['burned_cells']}  ({m['burned_cells'] / 100:.1f} km²)")
print(f"  water used       : {m['water_used']}")
print(f"  distance walked  : {m['distance_m'] / 1000:.1f} km (all units)")
print(f"  containment step : {m['containment_step']}"
      + (f"  ({m['containment_step'] * STEP_MIN} min)" if m['containment_step'] else "  (not contained)"))
print(f"  safety blocks    : {m['safety_blocks']}")
for u in state["units"]:
    print(f"  unit {u['id']}: at ({u['y']},{u['x']}) {u['status']}, water {u['water']}")

# Picture: green unburnt, red burning, black burnt, blue suppressed + unit paths
os.makedirs("outputs", exist_ok=True)
plt.figure(figsize=(7, 7))
plt.imshow(state["fire"], cmap=ListedColormap(["#2e8b3d", "#e8231a", "#111111", "#2a6fdb"]),
           vmin=0, vmax=3)
plt.contour(state["elevation"], levels=8, colors="white", linewidths=0.4, alpha=0.5)
for u, color in zip(state["units"], ["#ffd400", "#ff7ad9", "#00e5ff", "#ffffff"]):
    rows, cols = zip(*u["trail"])
    plt.plot(cols, rows, color=color, linewidth=1.5, label=f"unit {u['id']}")
    plt.plot(u["x"], u["y"], "o", color=color, markeredgecolor="black")
plt.plot(state["base"][1], state["base"][0], "s", color="white", markeredgecolor="black",
         markersize=10, label="base")
plt.title(f"Baseline: burned {m['burned_cells']} cells, wind → east 15 km/h")
plt.legend(loc="upper left", fontsize=8)
plt.axis("off")
plt.savefig("outputs/baseline.png", dpi=120, bbox_inches="tight")
print("Saved outputs/baseline.png")
