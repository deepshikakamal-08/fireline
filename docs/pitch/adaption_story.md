# How we used Adaption AI

All facts are from [adaption_usage.md](../adaption_usage.md).

- **What we gave it:** the official fire history, all 12,120 rows. Each row says how much fuel, moisture, slope and wind there
  was, and if the next cell caught fire within 10 minutes.
- **What it found:** wind matters most, with fuel a close second, then slope, then moisture. Distance adds almost nothing.
- **Where fire spreads most:** steep uphill together with strong wind towards the cell. There, up to 62% of the cells caught
  fire. Downhill with the wind blowing away, it was near zero.
- **How it matched our model:** places 3 to 5 are the same. The first two are swapped (our model puts fuel first, wind
  second), but they are almost tied in both. The uphill-and-wind pattern is the one our fire engine already used, and
  Adaption found it without knowing our rules.
- **What it meant for our development:** it was an independent check. We built the model first (21 December) and ran
  Adaption afterwards (22 December). It **confirmed** our choices, it did not make them. It also showed that nobody can say
  for sure which cell burns next, which supports our use of many simulations instead of one prediction.

## Say it in one sentence

"We asked Adaption AI to look at the same fire history without telling it our rules, and it found the same pattern: wind and
fuel matter most, and fire races uphill with the wind."

## Please do not say

- "Adaption trained our model" or "Adaption runs inside Fireline". It does neither.
- "The rankings are identical". The first two places are swapped.
