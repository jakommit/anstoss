"""Altair charts for the dashboard. Labels follow the current language (see i18n.py)."""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from .i18n import SOURCE, day, language, tr, tr_all
from .plotting import DRAW, LOSS, TEXT, WIN, WIN_LIGHT
from .theme import Theme


def season_axis(seasons: list[str]) -> alt.Axis:
    """Horizontal labels for every third season, counted back from the latest one."""
    return alt.Axis(labelAngle=0, grid=False, values=seasons[::-1][::3], labelOverlap=True)


def season_result_bars(df: pd.DataFrame, colors: dict[str, str], theme: Theme) -> alt.Chart:
    """100 % stacked columns per season. `df` needs the columns Season, Result, Order, Count and Share."""
    return alt.Chart(df).mark_bar(stroke=theme.background, strokeWidth=2, cornerRadius=4).encode(
        x=alt.X("Season:N", title=None, sort=None, axis=season_axis(sorted(df["Season"].unique()))),
        y=alt.Y("Share:Q", stack="zero", title=None, scale=alt.Scale(domain=[0, 100], nice=False),
                axis=alt.Axis(values=[0, 50, 100], labelExpr=f"datum.value + '{tr(' %')}'")),
        color=alt.Color("Result:N", sort=None, scale=alt.Scale(domain=list(colors), range=list(colors.values()))),
        order=alt.Order("Order:Q"),
        tooltip=[alt.Tooltip("Season:N", title=tr("Saison")), alt.Tooltip("Result:N", title=tr("Ergebnis|outcome")),
                 alt.Tooltip("Count:Q", title=tr("Spiele")), alt.Tooltip("Share:Q", title=tr("Anteil (%)"), format=".1f")],
    )


def place_label() -> str:
    """Vega expression for league positions on an axis."""
    return "datum.value + '.'" if language() == SOURCE else "datum.value"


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
        "axis": alt.Axis(values=[1, round(teams / 3), round(teams * 2 / 3), teams], labelExpr=place_label()),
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
        latest.mark_text(text=tr("Abstiegszone"), align="left", baseline="middle", dx=12, fontSize=13,
                         color=theme.text_secondary).encode(x=alt.value("width")),
    )
    area = base.mark_area(interpolate="monotone", color=fade, opacity=0.22).encode(y=y, y2=alt.datum(teams + 1))
    tooltip = [alt.Tooltip("Season:N", title=tr("Saison")), alt.Tooltip("Pos:Q", title=tr("Platz")),
               alt.Tooltip("Pts:Q", title=tr("Punkte")), alt.Tooltip("Played:Q", title=tr("Spiele"))]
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
    home, away = tr_all("Heim", "Auswärts")
    ppg = ppg.rename(columns={"Heim": home, "Auswärts": away})
    latest = ppg[home].last_valid_index()
    home_end, away_end = ppg.loc[latest, home], ppg.loc[latest, away]
    # Push the labels apart when both lines end close together
    shift = 10 if abs(home_end - away_end) < 0.3 else 0
    home_offset = -shift if home_end >= away_end else shift
    offsets = {home: home_offset, away: -home_offset}
    colors = dict(zip((home, away), line_colors))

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
    tooltip = [alt.Tooltip("Season:N", title=tr("Saison")),
               *(alt.Tooltip(f"{name}:Q", title=name, format=".2f") for name in colors)]
    return alt.layer(*layers, _hover(base, colors, y_options, tooltip, theme))


def market_chart(seasons: pd.DataFrame, all_seasons: list[str], theme: Theme):
    """Points above (green) or below (red) the expectation of the betting odds, per season."""
    df = seasons.set_index("Season").reindex(all_seasons).rename_axis("Season").reset_index()
    bars = alt.Chart(df).mark_bar(cornerRadiusEnd=4, stroke=theme.background, strokeWidth=2).encode(
        x=alt.X("Season:N", title=None, sort=None, axis=season_axis(all_seasons)),
        y=alt.Y("Diff:Q", title=None, axis=alt.Axis(labelExpr="datum.value == 0 ? '0' : format(datum.value, '+d')", tickCount=5)),
        color=alt.condition("datum.Diff >= 0", alt.value(WIN), alt.value(LOSS)),
        tooltip=[alt.Tooltip("Season:N", title=tr("Saison")), alt.Tooltip("Points:Q", title=tr("Punkte geholt")),
                 alt.Tooltip("Expected:Q", title=tr("Punkte erwartet"), format=".1f"),
                 alt.Tooltip("Diff:Q", title=tr("Unterschied"), format="+.1f")],
    )
    zero = alt.Chart(pd.DataFrame({"Diff": [0]})).mark_rule(color=theme.text_faint).encode(y="Diff:Q")
    return alt.layer(bars, zero)


def spread(values: list[float], gap: float) -> list[float]:
    """Move positions apart until neighbours have at least `gap` between them; the order is kept."""
    order = sorted(range(len(values)), key=values.__getitem__)
    placed = [values[i] for i in order]
    for _ in range(100):
        for low in range(len(placed) - 1):
            overlap = gap - (placed[low + 1] - placed[low])
            if overlap > 1e-9:
                placed[low] -= overlap / 2
                placed[low + 1] += overlap / 2
    result = [0.0] * len(values)
    for i, position in zip(order, placed):
        result[i] = position
    return result


def twins_chart(own: tuple[str, str, np.ndarray], twins: list[tuple[str, str, np.ndarray]], color: str, theme: Theme,
                height: int):
    """Cumulative points after every match: the club's season on top of its most similar seasons.

    Every course is (crest URL, name, points). The grey courses carry their crest and final points at the end.
    """
    matches = max(len(course) for _, _, course in [own, *twins])
    top = max(course[-1] for _, _, course in [own, *twins]) * 1.08
    y = {"title": None, "scale": alt.Scale(domain=[0, top], nice=False), "axis": alt.Axis(tickCount=5, format="d")}

    def course_data(entries):
        return pd.DataFrame([{"Match": n, "Points": int(points), "Name": name}
                             for _, name, course in entries for n, points in enumerate([0, *course])])

    x = alt.X("Match:Q", title=None, scale=alt.Scale(domain=[0, matches], nice=False),
              axis=alt.Axis(grid=False, values=[1, *range(5, matches + 1, 5)], format="d"))
    tooltip = [alt.Tooltip("Name:N", title=tr("Saison")), alt.Tooltip("Match:Q", title=tr("Spiele")),
               alt.Tooltip("Points:Q", title=tr("Punkte"))]
    layers = []
    for entries, stroke, width in ((twins, theme.text_faint, 2), ([own], color, 4)):
        base = alt.Chart(course_data(entries)).encode(
            x=x, y=alt.Y("Points:Q", **y), detail="Name:N", tooltip=tooltip)
        # The wide invisible line makes the thin one easy to hit with the pointer
        layers += [base.mark_line(color=stroke, strokeWidth=width, strokeCap="round", strokeJoin="round"),
                   base.mark_line(strokeWidth=16, opacity=0)]
    ends = pd.DataFrame({"Crest": [crest for crest, _, _ in twins], "Final": [f"{course[-1]}" for _, _, course in twins],
                         "Match": matches, "Points": spread([float(course[-1]) for _, _, course in twins], 28 / height * top)})
    end = alt.Chart(ends).encode(x=x, y=alt.Y("Points:Q", **y))
    latest = alt.Chart(pd.DataFrame({"Match": [len(own[2])], "Points": [int(own[2][-1])]})).encode(x=x, y=alt.Y("Points:Q", **y))
    layers += [
        end.mark_image(width=24, height=24, xOffset=22, clip=False).encode(url="Crest:N"),
        end.mark_text(align="left", dx=40, fontSize=17, font="Barlow Condensed", fontWeight=600, color=theme.text,
                      clip=False).encode(text="Final:N"),
        latest.mark_point(size=150, filled=True, color=color, stroke=theme.background, strokeWidth=3, opacity=1),
    ]
    return alt.layer(*layers)


def custom_chart(groups: pd.DataFrame, horizontal: bool, color: str, unit: str, theme: Theme):
    """The club's value per group as bars, the league average as a line across each bar.

    `groups` needs the columns Group, Value, League, Matches and Few (too few matches, shown faded).
    """
    order = list(groups["Group"])
    number_format = ".1f" if unit else ".2f"
    label = f"format(datum.value, '~g') + '{unit}'"
    value_axis = alt.Axis(labelExpr=label, tickCount=5)
    tooltip = [alt.Tooltip("Group:N", title=tr("Gruppe")), alt.Tooltip("Value:Q", title=tr("Verein"), format=number_format),
               alt.Tooltip("League:Q", title=tr("Liga-Schnitt"), format=number_format), alt.Tooltip("Matches:Q", title=tr("Spiele"))]
    base = alt.Chart(groups).encode(tooltip=tooltip)
    opacity = alt.condition("datum.Few", alt.value(0.35), alt.value(1))
    # The outline in the page colour keeps the tick visible on bars of any colour
    tick = {"color": theme.text, "thickness": 5, "cornerRadius": 2, "stroke": theme.background, "strokeWidth": 1.5, "opacity": 1}
    if horizontal:
        y = alt.Y("Group:N", title=None, sort=order, axis=alt.Axis(grid=False, labelLimit=170),
                  scale=alt.Scale(paddingInner=0.35))
        bars = base.mark_bar(color=color, cornerRadiusEnd=4).encode(
            y=y, x=alt.X("Value:Q", title=None, axis=value_axis), opacity=opacity)
        return alt.layer(bars, base.mark_tick(size=24, **tick).encode(y=y, x="League:Q"))
    is_season = "/" in order[0]
    axis = season_axis(order) if is_season else alt.Axis(labelAngle=0, grid=False)
    x = alt.X("Group:N", title=None, sort=order, axis=axis, scale=alt.Scale(paddingInner=0.3))
    bars = base.mark_bar(color=color, cornerRadiusEnd=4).encode(
        x=x, y=alt.Y("Value:Q", title=None, axis=value_axis), opacity=opacity)
    return alt.layer(bars, base.mark_tick(width=alt.RelativeBandSize(0.9), **tick).encode(x=x, y="League:Q"))


def title_race_chart(course: pd.DataFrame, colors: dict[str, str], crests: dict[str, str], names: dict[str, str],
                     leaders: list[str], relegation: int, theme: Theme, height: int):
    """Position of every team after each match, with the crests at the end. The leaders stand out."""
    teams = len(names)
    matches = int(course["Match"].max())
    df = course.assign(Name=course["Team"].map(names))
    x = alt.X("Match:Q", title=None, scale=alt.Scale(domain=[1, max(matches, 2)], nice=False),
              axis=alt.Axis(grid=False, values=[1, *range(5, matches + 1, 5)], format="d"))
    y = alt.Y("Pos:Q", title=None, scale=alt.Scale(domain=[0.5, teams + 0.5], reverse=True, nice=False, zero=False),
              axis=alt.Axis(values=[1, *range(5, teams + 1, 5)], labelExpr=place_label()))
    color = alt.Color("Name:N", legend=None, scale=alt.Scale(domain=[names[t] for t in colors], range=list(colors.values())))
    tooltip = [alt.Tooltip("Name:N", title=tr("Verein")), alt.Tooltip("Match:Q", title=tr("Spiele")),
               alt.Tooltip("Pos:Q", title=tr("Platz")), alt.Tooltip("Points:Q", title=tr("Punkte"))]
    hovered = alt.selection_point(on="pointerover", clear="pointerout", fields=["Name"], empty=False)
    base = alt.Chart(df).encode(x=x, y=y, detail="Name:N", tooltip=tooltip)
    leading = alt.FieldOneOfPredicate("Name", [names[t] for t in leaders])
    lines = base.mark_line(strokeCap="round", strokeJoin="round").encode(
        color=alt.condition(hovered | leading, color, alt.value(theme.text_faint)),
        opacity=alt.condition(hovered | leading, alt.value(1), alt.value(0.3)),
        strokeWidth=alt.condition(hovered | leading, alt.value(4), alt.value(2)))
    # The wide invisible line makes the thin one easy to hit with the pointer
    target = base.mark_line(strokeWidth=14, opacity=0).add_params(hovered)
    threshold = alt.Chart(pd.DataFrame({"Pos": [relegation - 0.5]})).mark_rule(
        color=LOSS, strokeWidth=1.5, strokeDash=[2, 5], strokeCap="round").encode(y=y)
    ends = df[df["Match"] == matches].assign(Crest=lambda d: d["Team"].map(crests))
    size = min(22, height / teams - 2)
    end = alt.Chart(ends).mark_image(width=size, height=size, xOffset=size / 2 + 8, clip=False).encode(
        x=x, y=y, url="Crest:N", tooltip=tooltip)
    return alt.layer(threshold, lines, target, end)


def trend_chart(values: pd.Series, color: str, unit: str, theme: Theme):
    """One figure per season as a smooth line, with its value at the latest season."""
    seasons = list(values.index)
    digits = ".1f" if unit else ".2f"
    df = pd.DataFrame({"Season": seasons, "Value": values.to_numpy(), "Point": needs_point(values).to_numpy()})
    low, high = values.min(), values.max()
    room = (high - low) * 0.25 or 1
    y_options = {"title": None, "scale": alt.Scale(domain=[max(low - room, 0), high + room], nice=True, zero=False),
                 "axis": alt.Axis(tickCount=4, labelExpr=f"format(datum.value, '~g') + '{unit}'")}
    base = alt.Chart(df).encode(x=alt.X("Season:N", title=None, sort=None, axis=season_axis(seasons)))
    y = alt.Y("Value:Q", **y_options)
    tooltip = [alt.Tooltip("Season:N", title=tr("Saison")), alt.Tooltip("Value:Q", title=tr("Wert"), format=digits)]
    points = base.transform_filter("datum.Point")
    average = alt.Chart(pd.DataFrame({"Value": [values.mean()]})).mark_rule(
        color=theme.text_faint, strokeWidth=1.5, strokeDash=[2, 5], strokeCap="round").encode(y=y)
    return alt.layer(average, _line(base, y, color), _points(points, y, color, theme),
                     _hover(base, {"Value": color}, y_options, tooltip, theme))


def season_course_chart(course: pd.DataFrame, teams: int, relegation: int, color: str, theme: Theme):
    """One club's position after every match of a season; the latest one carries a badge."""
    matches = int(course["Match"].max())
    df = course.assign(Last=course["Match"] == matches)
    x = alt.X("Match:Q", title=None, scale=alt.Scale(domain=[0.5, max(matches, 5) + 0.5], nice=False),
              axis=alt.Axis(grid=False, values=[1, *range(5, matches + 1, 5)], format="d"))
    y_options = {"title": None, "scale": alt.Scale(domain=[0, teams + 1], reverse=True, nice=False, zero=False),
                 "axis": alt.Axis(values=[1, round(teams / 3), round(teams * 2 / 3), teams], labelExpr=place_label())}
    y = alt.Y("Pos:Q", **y_options)
    tooltip = [alt.Tooltip("Match:Q", title=tr("Spiele")), alt.Tooltip("Pos:Q", title=tr("Platz")), alt.Tooltip("Points:Q", title=tr("Punkte"))]
    base = alt.Chart(df).encode(x=x)
    threshold = alt.Chart(pd.DataFrame({"Pos": [relegation - 0.5]})).mark_rule(
        color=LOSS, strokeWidth=1.5, strokeDash=[2, 5], strokeCap="round").encode(y=y)
    last = base.transform_filter("datum.Last").encode(y=y, tooltip=tooltip)
    return alt.layer(
        threshold, _line(base, y, color), _hover(base, {"Pos": color}, y_options, tooltip, theme),
        last.mark_point(size=620, filled=True, color=color, stroke=theme.background, strokeWidth=3, opacity=1),
        last.mark_text(fontSize=17, font="Barlow Condensed", fontWeight=600, color=ink_on(color), baseline="middle",
                       dy=1).encode(text=alt.Text("Pos:Q", format="d")))


def elo_chart(course: pd.DataFrame, color: str, theme: Theme):
    """Elo rating over the years. `course` needs Date, Elo and Stint; years in another league are gaps."""
    y = alt.Y("Elo:Q", title=None, scale=alt.Scale(zero=False, nice=True, padding=12), axis=alt.Axis(tickCount=5, format="d"))
    x = alt.X("Date:T", title=None, axis=alt.Axis(grid=False, format="%Y", tickCount=6, labelOverlap=True))
    tooltip = [alt.Tooltip("Date:T", title=tr("Datum"), format=tr("%d.%m.%Y")), alt.Tooltip("Elo:Q", title=tr("Elo"), format=".0f")]
    base = alt.Chart(course).encode(x=x, y=y)
    nearest = alt.selection_point(nearest=True, on="pointerover", clear="pointerout", encodings=["x"], empty=False)
    hover = base.mark_point(size=90, filled=True, color=color, stroke=theme.background, strokeWidth=2).encode(
        tooltip=tooltip, opacity=alt.condition(nearest, alt.value(1), alt.value(0))).add_params(nearest)
    average = alt.Chart(pd.DataFrame({"Elo": [1500]})).mark_rule(
        color=theme.text_faint, strokeWidth=1.5, strokeDash=[2, 5], strokeCap="round").encode(y=y)
    line = base.mark_line(color=color, strokeWidth=2.5, strokeJoin="round").encode(detail="Stint:N")
    latest = alt.Chart(course.tail(1)).mark_point(
        size=150, filled=True, color=color, stroke=theme.background, strokeWidth=3, opacity=1).encode(x=x, y=y)
    return alt.layer(average, line, hover, latest)


def duel_chart(duels: pd.DataFrame, theme: Theme):
    """Goal difference of every match between two clubs; draws are short marks on the zero line."""
    margin = duels["GoalsFor"] - duels["GoalsAgainst"]
    kinds = {tr("Heimsieg"): WIN, tr("Auswärtssieg"): WIN_LIGHT, tr("Remis|one"): DRAW, tr("Niederlage"): LOSS}
    kind = np.select([(margin > 0) & duels["IsHome"], margin > 0, margin == 0], list(kinds)[:3], default=tr("Niederlage"))
    df = pd.DataFrame({
        "Match": duels["Season"] + duels["Date"].dt.strftime(" %Y-%m-%d"), "Kind": kind,
        "Low": margin.where(margin != 0, -0.12), "High": np.where(margin == 0, 0.12, 0),
        "Date": duels["Date"].map(day), "Venue": duels["IsHome"].map({True: tr("Zu Hause"), False: tr("Auswärts")}),
        "Score": duels["GoalsFor"].astype(str) + ":" + duels["GoalsAgainst"].astype(str)})
    limit = max(3, int(margin.abs().max()))
    base = alt.Chart(df).encode(x=alt.X("Match:O", title=None, sort=None, axis=alt.Axis(
        labelAngle=0, grid=False, values=list(df["Match"][::-1][::6]), labelExpr="slice(datum.label, 0, 7)", labelOverlap=True)))
    bars = base.mark_bar(cornerRadius=4, width=alt.RelativeBandSize(0.75)).encode(
        y=alt.Y("Low:Q", title=None, scale=alt.Scale(domain=[-limit, limit]), axis=alt.Axis(
            tickMinStep=1, labelExpr="(datum.value > 0 ? '+' : datum.value < 0 ? '−' : '') + abs(datum.value)")),
        y2="High:Q",
        color=alt.Color("Kind:N", sort=None, legend=alt.Legend(columns=2), scale=alt.Scale(
            domain=[k for k in kinds if k in set(kind)], range=[c for k, c in kinds.items() if k in set(kind)])),
        tooltip=[alt.Tooltip("Date:N", title=tr("Datum")), alt.Tooltip("Venue:N", title=tr("Spielort")), alt.Tooltip("Score:N", title=tr("Ergebnis"))])
    zero = alt.Chart(pd.DataFrame({"Zero": [0]})).mark_rule(color=theme.text_faint, strokeWidth=1).encode(y="Zero:Q")
    return alt.layer(zero, bars)
