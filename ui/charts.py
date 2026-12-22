"""All pictures of the app, made with Plotly. No online maps: the terrain is drawn from our own elevation data."""
import base64
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from PIL import Image

from data.load_data import load_official

N, ZOOM = 64, 10
ACCENT, NEUTRAL, TEXT, DIM, LINE = "#FF6B35", "#8d9aa8", "#e8edf2", "#93a1b0", "#232b35"
BURNING, BURNT, SUPPRESSED = "#FF4A1C", "#15110f", "#3987e5"
SOON, LATER = "#ffd166", "#d9b8ff"                       # 30-minute and 60-minute forecast lines
HEAT = [[0, "#1a2027"], [0.35, "#7a2f16"], [0.7, "#FF6B35"], [1, "#ffe0c2"]]
RING = {"idle": "#8d9aa8", "moving": "#ffffff", "treating fire": "#3987e5", "resting": "#f2c14e"}


def rgb(colour):
    return np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


# ---------------------------------------------------------------- terrain and fire as a picture
def bigger(a, method):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((N * ZOOM, N * ZOOM), method))


@lru_cache(maxsize=1)
def terrain_picture():
    """Hills lit from the north-west: green = burnable, grey = rock."""
    ground = load_official()["terrain"]
    calm = Image.fromarray(ground["elevation"].astype(np.float32)).resize((20, 20), Image.BOX)   # hills, not bumps
    height = np.asarray(calm.resize((N * ZOOM, N * ZOOM), Image.BICUBIC))
    south, east = np.gradient(height, 100 / ZOOM)
    light = np.clip(0.72 + 1.6 * (east + south) / np.sqrt(1 + east ** 2 + south ** 2), 0.25, 1.15)
    level = (height - height.min()) / np.ptp(height)
    green = rgb("#2f4a35") + level[..., None] * (rgb("#8a9468") - rgb("#2f4a35"))
    rock = bigger(~ground["burnable"], Image.NEAREST)[..., None]
    return np.clip((green * (1 - rock) + rgb("#7d838a") * rock) * light[..., None], 0, 255)


def fire_picture(burning, burnt, suppressed=None):
    """Lay the fire over the terrain. Values 0-1 per cell, so it also works for chances."""
    picture = terrain_picture()
    for share, colour in ((burnt, BURNT), (burning, BURNING), (suppressed, SUPPRESSED)):
        if share is not None:
            a = np.asarray(share, dtype=float).repeat(ZOOM, 0).repeat(ZOOM, 1)[..., None] * 0.92
            picture = picture * (1 - a) + rgb(colour) * a
    file = io.BytesIO()
    Image.fromarray(picture.astype(np.uint8)).save(file, "WEBP", quality=88)
    return "data:image/webp;base64," + base64.b64encode(file.getvalue()).decode()


def style(fig, height, **layout):
    fig.update_layout(**{**dict(
        height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, sans-serif", color=TEXT, size=13), showlegend=False, uirevision="keep",
        hoverlabel=dict(bgcolor="#1b222c", bordercolor=LINE, font_color=TEXT)), **layout})
    return fig


def map_axes(fig):
    fig.update_xaxes(range=[-0.5, N - 0.5], visible=False, constrain="domain")
    fig.update_yaxes(range=[N - 0.5, -0.5], visible=False, scaleanchor="x", constrain="domain")
    return fig


def map_figure(source, height):
    fig = go.Figure()
    fig.add_layout_image(source=source, xref="x", yref="y", x=-0.5, y=-0.5, sizex=N, sizey=N, sizing="stretch",
                         layer="below")
    fig.add_trace(go.Scatter(x=[None], y=[None]))           # keeps the axes alive on maps without units
    return map_axes(style(fig, height))


def fire_map(run, t, unit_ids, height=620, forecast=True, status_names=()):
    """The mission map: terrain, fire, units, and lines around the area that may burn next."""
    fire = run["fire"][t]
    fig = map_figure(fire_picture(fire == 1, fire == 2, fire == 3), height)
    if forecast:
        for chance, colour, dash in ((run["forecast"][t][1], LATER, "dot"), (run["forecast"][t][0], SOON, "solid")):
            fig.add_trace(go.Contour(
                z=chance, contours=dict(start=20, end=80, size=30, coloring="none", showlabels=True,
                                        labelfont=dict(size=10, color=colour), labelformat=".0f"),
                line=dict(color=colour, width=1.8, dash=dash), hoverinfo="skip", showscale=False))
    x, y = run["x"][t].astype(float), run["y"][t].astype(float)
    names = [status_names[k] for k in run["status"][t]]
    gap = 24 * N / height                                    # width of one label, in cells
    x, y = np.clip(x, gap / 2, N - 1 - gap / 2), np.clip(y, gap / 2, N - 1 - gap / 2)
    for i in range(len(x)):                                  # labels that would overlap: put them side by side
        taken = lambda px: any(abs(px - x[k]) < gap and abs(y[i] - y[k]) < gap for k in range(i))
        x[i] = next((x[i] + d for d in sorted(np.arange(-24, 24.5, 0.5), key=abs)
                     if gap / 2 <= x[i] + d <= N - 1 - gap / 2 and not taken(x[i] + d)), x[i])
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="markers+text", text=[f"<b>{u}</b>" for u in unit_ids], textfont=dict(size=11, color="#ffffff"),
        marker=dict(symbol="square", size=23, color="#0b0f14", line=dict(width=2.5, color=[RING[n] for n in names])),
        customdata=names, hovertemplate="<b>%{text}</b>: %{customdata}<extra></extra>"))
    return fig


# ---------------------------------------------------------------- strategy race
def race_lines(runs, t, wind_shift):
    """Burned area up to now. runs: {name: (run, colour)}"""
    fig = go.Figure()
    minutes = np.arange(len(next(iter(runs.values()))[0]["burned"])) * 10
    for name, (run, colour) in runs.items():
        fig.add_trace(go.Scatter(x=minutes[:t + 1], y=run["burned"][:t + 1], name=name, line=dict(color=colour, width=2.5),
                                 hovertemplate="%{y:,} ha"))
    ends = sorted(runs, key=lambda n: runs[n][0]["burned"][t])
    for name, shift in zip(ends, (9, -9)):
        run, colour = runs[name]
        fig.add_trace(go.Scatter(x=[minutes[t]], y=[run["burned"][t]], mode="markers", hoverinfo="skip",
                                 marker=dict(size=9, color=colour, line=dict(color="#0b0f14", width=2))))
        fig.add_annotation(x=minutes[t], y=run["burned"][t], text=f"{name} {run['burned'][t]:,} ha", showarrow=False,
                           xanchor="left", xshift=10, yshift=shift, font=dict(color=TEXT))
    if wind_shift:
        fig.add_vline(x=200, line=dict(color=DIM, width=1, dash="dash"))
        fig.add_annotation(x=200, y=1, yref="paper", text="wind shifts to north", showarrow=False, xanchor="left",
                           xshift=6, font=dict(color=DIM))
    top = max(r["burned"][-1] for r, _ in runs.values()) * 1.12
    style(fig, 300, margin=dict(l=60, r=10, t=8, b=40), hovermode="x unified")
    fig.update_xaxes(range=[0, 700], tickvals=list(range(0, 601, 60)), title="Minutes since the fire started",
                     gridcolor=LINE, zeroline=False)
    fig.update_yaxes(range=[0, top], title="Burned area (ha)", gridcolor=LINE, zeroline=False)
    return fig


def bars(groups, series, title, height=320, percent=False):
    """Grouped bars. series: {name: (values, spread or None, colour)}. Thin lines = ± one standard deviation."""
    fig = go.Figure()
    show = (lambda v: f"{v:.0%}") if percent else (lambda v: f"{v:,.0f}" if v >= 10 else f"{v:.3f}")
    for name, (values, spread, colour) in series.items():
        low = None if spread is None else np.minimum(values, spread)        # an area cannot go below zero
        fig.add_trace(go.Bar(
            x=groups, y=values, name=name, marker=dict(color=colour, cornerradius=4), text=[show(v) for v in values],
            textposition="inside", insidetextanchor="start", textfont=dict(color="#0b0f14", size=13), textangle=0,
            error_y=None if spread is None else dict(array=spread, arrayminus=low, color=TEXT, thickness=1.2, width=4),
            hovertemplate="%{x}<br>" + name + ": %{text}<extra></extra>"))
    style(fig, height, margin=dict(l=60, r=10, t=30, b=30), bargap=0.3, bargroupgap=0.06, showlegend=len(series) > 1,
          legend=dict(orientation="h", y=1.12, x=0))
    fig.update_yaxes(title=title, gridcolor=LINE, zeroline=False, tickformat=".0%" if percent else None)
    return fig


# ---------------------------------------------------------------- 3D terrain
@lru_cache(maxsize=1)
def smooth_height():
    side = N * 4
    return np.asarray(Image.fromarray(load_official()["terrain"]["elevation"].astype(np.float32))
                      .resize((side, side), Image.BICUBIC)).round(1)


def terrain_3d(fire, stretch):
    """Elevation as a surface. The colour number: 0-0.5 = height, then burnt, suppressed and burning."""
    height = smooth_height()
    colour = 0.5 * (height - height.min()) / np.ptp(height)
    state = fire.repeat(4, 0).repeat(4, 1)
    for value, number in ((2, 0.65), (3, 0.8), (1, 1.0)):
        colour = np.where(state == value, number, colour)
    km = (np.arange(N * 4) + 0.5) / 40
    fig = go.Figure(go.Surface(
        x=km, y=km[::-1], z=height, surfacecolor=colour.astype(np.float32), cmin=0, cmax=1, showscale=False,
        colorscale=[[0, "#2f4a35"], [0.5, "#a9b184"], [0.58, BURNT], [0.72, BURNT], [0.73, SUPPRESSED],
                    [0.9, SUPPRESSED], [0.91, BURNING], [1, BURNING]],
        lighting=dict(ambient=0.55, diffuse=0.8, specular=0.05, roughness=0.9), lightposition=dict(x=-1000, y=1000, z=3000),
        hovertemplate="%{x:.1f} km east, %{y:.1f} km north<br>%{z:.0f} m high<extra></extra>"))
    axis = dict(backgroundcolor="rgba(0,0,0,0)", gridcolor=LINE, color=DIM, showspikes=False)
    return style(fig, 640, scene=dict(
        xaxis=dict(title="km east", **axis), yaxis=dict(title="km north", **axis), zaxis=dict(title="metres", **axis),
        aspectmode="manual", aspectratio=dict(x=1, y=1, z=np.ptp(height) / 6400 * stretch),
        camera=dict(eye=dict(x=-0.85, y=-1.05, z=0.8), center=dict(x=0, y=0, z=-0.22)), uirevision="keep"))


# ---------------------------------------------------------------- blackout
def chance_map(values, height=400, percent=True):
    """A heat map from dark (0) to bright (1). Cells without a value stay empty."""
    fig = go.Figure(go.Heatmap(
        z=values, zmin=0, zmax=1, colorscale=HEAT, hoverongaps=False,
        hovertemplate=("%{z:.0%}" if percent else "heat %{z:.2f}") + "<extra></extra>",
        colorbar=dict(orientation="h", thickness=10, len=0.7, y=-0.02, yanchor="top", outlinewidth=0,
                      tickvals=[0, 0.5, 1], ticktext=["0%", "50%", "100%"] if percent else ["cold", "0.5", "hot"])))
    fig = map_axes(style(fig, height, margin=dict(l=0, r=0, t=0, b=40)))
    fig.add_shape(type="rect", x0=-0.5, y0=-0.5, x1=N - 0.5, y1=N - 0.5, line=dict(color=LINE, width=1))
    return fig


# ---------------------------------------------------------------- small helpers
def legend(*items):
    return "<div class='legend'>" + "".join(f"<i style='background:{c}'></i>{t}" for c, t in items) + "</div>"


def compass(degrees):
    names = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]
    return names[round(degrees / 45) % 8]


def md_tables(path):
    """Every table of a markdown file as a DataFrame of text (bold marks removed)."""
    tables, block = [], []
    for line in [*Path(path).read_text(encoding="utf-8").splitlines(), ""]:
        if line.startswith("|"):
            block.append([c.strip().replace("**", "") for c in line.strip().strip("|").split("|")])
        elif block:
            tables.append(pd.DataFrame(block[2:], columns=block[0]))
            block = []
    return tables
