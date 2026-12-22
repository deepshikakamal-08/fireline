# Data quality report

Made by `data/load_data.py`. The raw files are never changed.

| Table | Issue | Before | After | What we did | Why |
|---|---|---|---|---|---|
| terrain | duplicate cell_ids | 4186 rows | 4096 rows | removed 90, kept most complete row | each grid cell must appear once |
| terrain | fuel_density = -999 | 71 rows (70 cells) | 0 | marked as missing | -999 is a code for 'no data', not a real density |
| terrain | elevation in feet | 180 cells | 0 | multiplied by 0.3048 | mixed units would create fake 5,000 m cliffs |
| terrain | cell_id to grid | 4096 cells | 4096 agree with x_m/y_m | used row*64 + column | IDs are a running number; the CXXYY reading does not match x_m/y_m |
| terrain | fuel_density missing | 70 cells | 0 | neighbour average, same land cover (within 4 cells) | nearby cells of the same type are the best local guess |
| terrain | fuel_density outside 0-1 | 0 cells | 0 | clipped to 0-1 | valid range check |
| terrain | fuel_moisture missing | 130 cells | 0 | neighbour average, same land cover (within 4 cells) | nearby cells of the same type are the best local guess |
| terrain | fuel_moisture outside 0-1 | 0 cells | 0 | clipped to 0-1 | valid range check |
| terrain | rock cells with fuel > 0 | 206 cells | 0 | fuel set to 0 | rock is not burnable |
| weather | duplicate station+hour | 1571 rows | 1536 rows | removed 35 exact copies | a copy would count twice in averages |
| weather | wind speed in km/h | 794 rows | 0 | divided by 3.6 to get m/s | one unit for all stations |
| weather | wind_from_deg outside 0-360 | 0 rows | 0 | flagged as invalid, then filled like a missing value | not a compass direction |
| weather | wind speed missing | 75 rows | 0 | straight line between the same station's hours before and after | wind changes smoothly by the hour |
| weather | direction is 'wind from' | 1536 rows | 0 | added 180 degrees | the engine needs where the wind blows TO |
| historical | exact duplicate rows | 12120 rows | 12000 rows | removed 120 | a copy in both train and test would inflate ML scores |
| historical | moisture missing | 300 rows | 0 | median of its fuel band (5 bands of 0.2) | keeps the row for ML; column moisture_was_missing marks it |
| packets CAL01 | duplicate packets | 1369 rows | 1314 rows | removed 55 | same packet_id sent twice |
| packets CAL01 | impossible wind speed | 66 rows | 0 | ignored (valid: 0-40 m/s) | sensor error; the map uses the other stations |
| packets CAL01 | impossible wind direction | 61 rows | 0 | ignored (valid: 0-360) | sensor error; the map uses the other stations |
| packets CAL01 | impossible temperature | 17 rows | 0 | ignored (valid: -10 to 55 C) | sensor error; the map uses the other stations |
| packets CAL01 | impossible humidity | 57 rows | 0 | ignored (valid: 0-100 %) | sensor error; the map uses the other stations |

## Things to know

- **North:** `y_m` points north. In calibration run CAL01, wind from the south (steps 24-42) pushes the fire towards higher `y_m`. Our grid has north at the top, so rows are flipped.
- **Time:** weather hour 0 = simulation step 0 (the CAL01 wind packets match it).
- **Terrain after cleaning:** 1482-2343 m, mean slope 10.6 deg, 3 cells steeper than 30 deg (units cannot enter them).
- **Temperature and humidity** maps are built and shown, but the spread formula does not use them.
- **Units:** no fixes needed. Cooldown is rounded up to whole 10-minute steps.

| Unit | Start (row, col) | Speed m/min | Capacity (cells) | Cooldown (steps) |
|---|---|---|---|---|
| U1 | (63, 0) | 90 | 8 | 3 |
| U2 | (63, 63) | 80 | 10 | 4 |
| U3 | (0, 0) | 70 | 12 | 5 |
| U4 | (0, 63) | 100 | 6 | 3 |
| U5 | (63, 32) | 60 | 14 | 5 |
| U6 | (31, 0) | 85 | 9 | 4 |
