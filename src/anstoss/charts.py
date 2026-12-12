"""Altair charts for the dashboard. Labels shown to the user are German."""

from __future__ import annotations

import altair as alt
import pandas as pd

from .plotting import LOSS, TEXT
from .theme import Theme


def season_axis(seasons: list[str]) -> alt.Axis:
    """Horizontal labels for every third season, counted back from the latest one."""
    return alt.Axis(labelAngle=0, grid=False, values=seasons[::-1][::3], labelOverlap=True)


def season_result_bars(df: pd.DataFrame, colors: dict[str, str], theme: Theme) -> alt.Chart:
    """100 % stacked columns per season. `df` needs the columns Season, Result, Order, Count and Share."""
    return alt.Chart(df).mark_bar(stroke=theme.background, strokeWidth=2, cornerRadius=4).encode(
        x=alt.X("Season:N", title=None, sort=None, axis=season_axis(sorted(df["Season"].unique()))),
        y=alt.Y("Share:Q", stack="zero", title=None, scale=alt.Scale(domain=[0, 100], nice=False),
                axis=alt.Axis(values=[0, 50, 100], labelExpr="datum.value + ' %'")),
        color=alt.Color("Result:N", sort=None, scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        order=alt.Order("Order:Q"),
        tooltip=[alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Result:N", title="Ergebnis"),
                 alt.Tooltip("Count:Q", title="Spiele"), alt.Tooltip("Share:Q", title="Anteil (%)", format=".1f")],
    )


def needs_point(values: pd.Series) -> pd.Series:
    """Seasons that a line alone would not show: the latest one and those without neighbours."""
    present = values.notna()
    isolated = present & ~present.shift(1, fill_value=False) & ~present.shift(-1, fill_value=False)
    return isolated | (values.index == values.last_valid_index())


def ink_on(color: str) -> str:
    """Readable text colour on a filled badge: white on dark colours, dark on light ones."""
    red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return TEXT if 0.299 * red + 0.587 * green + 0.114 * blue > 150 else "white"


def _line(base, y, color):
    # "monotone" never overshoots the data, so the curve shows no values that did not occur
    return base.mark_line(interpolate="monotone", color=color, strokeWidth=3, strokeCap="round").encode(y=y)


def _points(base, y, color, theme):
    return base.mark_point(size=110, filled=True, color=color, stroke=theme.background, strokeWidth=2, opacity=1).encode(y=y)


def _hover(base, series, y_options, tooltip, theme):
    """Vertical guide, points and a shared tooltip for the season closest to the pointer."""
    nearest = alt.selection_point(nearest=True, on="pointerover", clear="pointerout", encodings=["x"], empty=False)
    guide = base.mark_rule(color=theme.text_secondary, strokeWidth=1).encode(
        opacity=alt.condition(nearest, alt.value(0.4), alt.value(0)), tooltip=tooltip).add_params(nearest)
    points = [
        base.mark_point(size=90, filled=True, color=color, stroke=theme.background, strokeWidth=2).encode(
            y=alt.Y(f"{field}:Q", **y_options), tooltip=tooltip,
            opacity=alt.condition(nearest, alt.value(1), alt.value(0)))
        for field, color in series.items()
    ]
    return alt.layer(guide, *points)


def position_chart(positions: pd.DataFrame, relegation: pd.Series, teams: int, best_season: str | None, color: str,
                   theme: Theme):
    """League position as a smooth line; the best and the latest season carry a badge.

    `relegation` holds the first place of the relegation zone for every season
    on the axis, `teams` is the largest league size.
    """
    seasons = list(relegation.index)
    df = positions.set_index("Season").reindex(seasons)
    labelled = {best_season, df["Pos"].last_valid_index()}
    df["Badge"] = df.index.isin(labelled)
    df["Point"] = needs_point(df["Pos"]) & ~df["Badge"]
    df = df.rename_axis("Season").reset_index()

    # All layers need the same scale, otherwise Vega merges the domains into an empty chart
    y_options = {
        "title": None,
        "scale": alt.Scale(domain=[0, teams + 1], reverse=True, nice=False, zero=False),
        "axis": alt.Axis(values=[1, round(teams / 3), round(teams * 2 / 3), teams], labelExpr="datum.value + '.'"),
    }
    base = alt.Chart(df).encode(x=alt.X("Season:N", title=None, sort=None, axis=season_axis(seasons)))
    y = alt.Y("Pos:Q", **y_options)
    fade = alt.Gradient(gradient="linear", x1=0, x2=0, y1=0, y2=1,
                        stops=[alt.GradientStop(color=color, offset=0), alt.GradientStop(color=theme.background, offset=1)])
    # Threshold above the relegation zone, labelled outside the plot so that it never covers the line
    dotted = {"color": LOSS, "strokeWidth": 1.5, "strokeDash": [2, 5], "strokeCap": "round"}
    threshold = alt.Chart(pd.DataFrame({"Season": seasons, "Pos": relegation.to_numpy() - 0.5})).encode(y=y)
    latest = threshold.transform_filter(alt.datum.Season == seasons[-1])
    if relegation.nunique() == 1:
        line = latest.mark_rule(**dotted)
    else:
        line = threshold.mark_line(interpolate="step", **dotted).encode(x=alt.X("Season:N", title=None, sort=None))
    relegation_zone = alt.layer(
        line,
        latest.mark_text(text="Abstiegszone", align="left", baseline="middle", dx=12, fontSize=13,
                         color=theme.text_secondary).encode(x=alt.value("width")),
    )
    area = base.mark_area(interpolate="monotone", color=fade, opacity=0.22).encode(y=y, y2=alt.datum(teams + 1))
    tooltip = [alt.Tooltip("Season:N", title="Saison"), alt.Tooltip("Pos:Q", title="Platz"),
               alt.Tooltip("Pts:Q", title="Punkte"), alt.Tooltip("Played:Q", title="Spiele")]
    # The number sits inside the marker and on top of everything else, so no line can cross it
    badge = base.transform_filter("datum.Badge").encode(y=y, tooltip=tooltip)
    badges = alt.layer(
        badge.mark_point(size=620, filled=True, color=color, stroke=theme.background, strokeWidth=3, opacity=1),
        badge.mark_text(fontSize=17, font="Barlow Condensed", fontWeight=600, color=ink_on(color),
                        baseline="middle", dy=1).encode(text=alt.Text("Pos:Q", format="d")),
    )
    return alt.layer(area, relegation_zone, _line(base, y, color),
                     _points(base.transform_filter("datum.Point"), y, color, theme),
                     _hover(base, {"Pos": color}, y_options, tooltip, theme), badges)


def points_chart(ppg: pd.DataFrame, line_colors: tuple[str, str], theme: Theme):
    """Points per game at home and away, labelled directly at the end of each line.

    `ppg` is indexed by season and has the columns Heim and Auswärts;
    `line_colors` follow the same order.
    """
    seasons = list(ppg.index)
    latest = ppg["Heim"].last_valid_index()
    home_end, away_end = ppg.loc[latest, "Heim"], ppg.loc[latest, "Auswärts"]
    # Push the labels apart when both lines end close together
    shift = 10 if abs(home_end - away_end) < 0.3 else 0
    home_offset = -shift if home_end >= away_end else shift
    offsets = {"Heim": home_offset, "Auswärts": -home_offset}
    colors = dict(zip(("Heim", "Auswärts"), line_colors))

    df = ppg.assign(Last=ppg.index == latest, **{f"{name}Point": needs_point(ppg[name]) for name in colors})
    df = df.rename_axis("Season").reset_index()
    y_options = {"title": None, "scale": alt.Scale(domain=[0, 3]), "axis": alt.Axis(values=[0, 1, 2, 3], format="d")}
    base = alt.Chart(df).encode(x=alt.X("Season:N", title=None, sort=None, axis=season_axis(seasons)))
    layers = []
    for name, color in colors.items():
        y = alt.Y(f"{name}:Q", **y_options)
        layers += [
            _line(base, y, color),
            _points(base.transform_filter(f"datum['{name}Point']"), y, color, theme),
            base.transform_filter("datum.Last").mark_text(
                align="left", dx=12, dy=offsets[name], fontSize=15, fontWeight=600, color=theme.text, text=name).encode(y=y),
        ]
    tooltip = [alt.Tooltip("Season:N", title="Saison"),
               *(alt.Tooltip(f"{name}:Q", title=name, format=".2f") for name in colors)]
    return alt.layer(*layers, _hover(base, colors, y_options, tooltip, theme))
