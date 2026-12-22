# Fireline in plain language

Every technical term we use, in one simple sentence. For judges without a technical background.

## The fire and the map

| Term | In simple words |
|---|---|
| Cell | One square of our map, 100 m x 100 m. |
| Hectare (ha) | 10,000 square metres, the size of one cell. |
| Step | 10 minutes of fire time. |
| Grid | The map as a board of 64 x 64 squares. |
| Simulation | A fire that exists only in the computer, so we can test plans safely. |
| Cellular automaton | A map of squares where each square looks at its neighbours to decide if it catches fire. |
| Fire engine | The part of our program that makes the simulated fire spread. |
| Ignition | The moment a square catches fire. |
| Fuel density | How much there is to burn: trees, bushes, grass. |
| Moisture | How wet the plants are; wet plants burn less easily. |
| Slope | How steep the ground is; fire climbs uphill faster. |
| Wind shift | The wind turns to a new direction in the middle of the fire. |
| Head, flank, rear of the fire | The front, the sides and the back of a moving fire. |

## Fighting the fire

| Term | In simple words |
|---|---|
| Unit | One firefighting team. |
| Capacity | How many squares a team can treat before it must rest. |
| Cooldown | How long a team rests before it can work again. |
| Deployment | One time a team stops and treats squares. |
| Suppressed | A square that a team has treated, so it cannot burn any more. |
| Firebreak | A strip treated before the fire arrives, so the fire has nothing left to burn there. |
| Direct attack | Going straight to the flames and putting them out. |
| Containment | The moment when nothing burns any more. |
| Baseline | The simple plan we compare with: every team runs to the nearest flames. |
| Hybrid | Our plan: attack a small fire directly, build firebreaks ahead of a big one. |
| Teamwork | Our newest plan: the hybrid with teams closer together, so their firebreaks join into one line. |
| Tobler's hiking function | A well-known rule for how much slower people walk on steep ground. |
| A* ("A star") | A method to find the fastest safe route, like the navigation in a phone. |
| Assignment problem | Sharing out jobs so that each team gets the one that suits it best. |
| Safety rule | No team may stand where the fire is close and can rush up the hill with the wind towards it. |

## Predicting

| Term | In simple words |
|---|---|
| Machine learning (ML) | The computer learns a pattern from many examples instead of following a rule we wrote. |
| Logistic regression | A simple learning method that turns fuel, moisture, wind and slope into one chance of catching fire. |
| Random forest | Many small yes/no question trees that vote together. |
| XGBoost | Many small question trees, where each new one corrects the mistakes of the ones before. |
| Hand formula | Our first fire rule, written by us and not learned from data. |
| Calibration (Platt) | Correcting the chances, so that "30%" really means about 3 times out of 10. |
| Monte Carlo | We play the same fire many times with different luck and count what happens how often. |
| Forecast | The chance that each square burns in the next 30 or 60 minutes. |
| Permutation importance | We mix up one kind of information and see how much worse the prediction gets. |

## The Blackout: when we cannot see the fire

| Term | In simple words |
|---|---|
| Sensor | A device that measures heat, from a drone, a satellite or the ground. |
| Packet | One message from a sensor. |
| Late packet | A message that arrives some time after it was measured, so it shows the past. |
| Noise | Small random errors in a measurement. |
| Particle filter | We imagine 200 possible fires and trust the ones that match the sensors. |
| Particle | One of those possible fires. |
| Naive method | Simply believing the latest sensor reading of each square. |
| Checkpoint | A moment at which we must say where the fire is. |
| CAL01 | The official practice fire, where we know the answer. |
| BLIND01, BLIND02 | The official exam fires, where we do not know the answer. |
| No future data | At each moment we use only messages that had already arrived. |

## How we check ourselves

| Term | In simple words |
|---|---|
| Mean (average) | Add everything up and divide by how many there are. |
| Median | The one in the middle when all fires are lined up by size. |
| Worst 10% (90th percentile) | One fire in ten is bigger than this. |
| Standard deviation (±) | How much single fires differ from the average. |
| "Not statistically certain" | The difference could be just luck. |
| 95% range | If we repeated the test many times, about 95 of 100 such ranges would contain the true value. |
| AUC | How often we give a burning square a higher chance than a safe one: 0.5 is guessing, 1 is perfect. |
| Brier score | How far our chances are from what really happened; lower is better. |
| Overlap (IoU) | How well two fire shapes cover each other: 0 is not at all, 1 is exactly. |
| Held-out test | We test on fires the system has never seen, like an exam with new questions. |
| Cross-validation (folds) | We repeat the test several times, each time hiding a different part of the data. |
| Overfitting | Learning one fire by heart instead of learning how fires behave. |
| Tuning | Trying different settings to see which works best. |
| Seed | A number that fixes the luck, so every plan meets exactly the same fire. |
| Fresh clone | We download our own project into an empty folder to prove that it works for others. |
