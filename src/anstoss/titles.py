"""Titles of honour (and of mockery) for the clubs of a league, shown as badges in the club view.

A title goes to the club in first place of its ranking, as in a question (see questions.py): the value is a rate per
match, a club needs MIN_MATCHES matches that count, and among equal values the club where the thing happened more
often comes first. Only clubs equal in both share the first place, so a title can have several holders, but only with
a value above 0. All seasons of the league count. Some titles combine two rates, e.g. losses against weak
opponents plus wins against strong ones.

Opponents are placed by their final position in the season of the match, as everywhere in the app (README).
Names and descriptions are German and translated when they are shown.
"""

from __future__ import annotations

import base64
import functools
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import builder, questions, situations
from .leagues import League

MIN_MATCHES = 20
RUN = 3  # matches in a row before the match, for Aufbaugegner and Serienkiller
LONG_SHOT, SAFE_BET = 4.0, 1.5  # Bet365 odds for a win
SAFE_BET_TEXT = f"{SAFE_BET:g}".replace(".", ",")  # with a German decimal comma
HEAVY = 4  # goals of difference
SPECTACLE = 5  # goals in a match
HALF_TIME_POINTS = {"Führung": 3, "Gleichstand": 1, "Rückstand": 0}

Column = Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class Rate:
    """`value` per match, NaN where the match does not count; divided by the sum of `per`, or by the matches."""
    value: Column
    per: Column | None = None
    percent: bool = False  # a share, shown in per cent


@dataclass(frozen=True)
class Title:
    name: str
    icon: str  # a Lucide icon in icons/, see icon()
    description: str
    parts: tuple[tuple[float, Rate], ...]  # weight and rate; the value of a club is the weighted sum


def _share(counts: Column, hit: Column) -> Rate:
    """Share of the matches for which `counts` holds in which `hit` holds."""
    return Rate(lambda v: hit(v).astype(float).where(counts(v).fillna(False).astype(bool)), percent=True)


def _points(counts: Column) -> Rate:
    return Rate(lambda v: v["Points"].astype(float).where(counts(v).fillna(False).astype(bool)))


def _all(v: pd.DataFrame) -> pd.Series:
    return pd.Series(True, index=v.index)


def _won(v):
    return v["Result"] == "W"


def _lost(v):
    return v["Result"] == "L"


def _margin(v):
    return v["GoalsFor"] - v["GoalsAgainst"]


def _third(name: str) -> Column:
    """Matches against a club from that third of the table, while the club itself finished elsewhere."""
    return lambda v: (v["OpponentThird"] == name) & (v["OwnThird"] != name)


def _half_time(state: str) -> Column:
    return lambda v: builder.half_time_state(v) == state


def _title(name: str, icon: str, description: str, *parts: Rate | tuple[float, Rate]) -> Title:
    return Title(name, icon, description, tuple(part if isinstance(part, tuple) else (1.0, part) for part in parts))


TITLES = [
    _title("Aufbaugegner", "bandage", f"Die meisten Niederlagen gegen Vereine, die vorher mindestens {RUN} Spiele in Folge verloren hatten",
           _share(lambda v: v["OpponentLossRun"] >= RUN, _lost)),
    _title("Serienkiller", "scissors", f"Die meisten Siege gegen Vereine, die vorher mindestens {RUN} Spiele in Folge gewonnen hatten",
           _share(lambda v: v["OpponentWinRun"] >= RUN, _won)),
    _title("Robin Hood", "target", "Die meisten Niederlagen gegen Vereine aus dem unteren Tabellendrittel, "
           "zusammen mit den meisten Siegen gegen Vereine aus dem oberen, jeweils wenn man selbst nicht in diesem Drittel stand",
           _share(_third("bottom"), _lost), _share(_third("top"), _won)),
    _title("Wohltäter", "gift", "Die meisten Niederlagen gegen Mannschaften auf Abstiegs- und Relegationsplätzen",
           _share(lambda v: v["OpponentRelegated"], _lost)),
    _title("Riesentöter", "sword", "Die meisten Siege gegen Vereine aus dem oberen Tabellendrittel, "
           "wenn man selbst nicht im oberen Drittel stand",
           _share(_third("top"), _won)),
    _title("Angsthase", "rabbit", "Die meisten Niederlagen gegen Vereine aus dem unteren Tabellendrittel, "
           "wenn man selbst nicht im unteren Drittel stand",
           _share(_third("bottom"), _lost)),
    _title("Spielverderber", "bomb", "Die meisten Siege gegen den Meister der Saison",
           _share(lambda v: v["OpponentPos"] == 1, _won)),
    _title("Kellerkönig", "crown", "Die meisten Punkte gegen das untere Tabellendrittel bei den wenigsten gegen das obere, "
           "jeweils wenn man selbst nicht in diesem Drittel stand",
           _points(_third("bottom")), (-1.0, _points(_third("top")))),
    _title("Pokalschreck", "ghost", f"Die meisten Siege als klarer Außenseiter (Siegquote über {LONG_SHOT:g})",
           _share(lambda v: v["WinOdds"] > LONG_SHOT, _won)),
    _title("Wettschein-Killer", "ticket-x", f"Die meisten Niederlagen als klarer Favorit (Siegquote unter {SAFE_BET_TEXT})",
           _share(lambda v: v["WinOdds"] < SAFE_BET, _lost)),
    _title("Langweiler", "snail", "Die meisten Spiele, die so ausgingen, wie die Wettquoten es versprachen",
           _share(lambda v: builder.role(v).notna(),
                  lambda v: ((builder.role(v) == "Favorit") & _won(v)) | ((builder.role(v) == "Außenseiter") & _lost(v)))),
    _title("Comeback-König", "flame", "Die meisten Siege nach einem Rückstand zur Pause",
           _share(_half_time("Rückstand"), _won)),
    _title("Umfaller", "trending-down", "Die meisten Niederlagen nach einer Führung zur Pause",
           _share(_half_time("Führung"), _lost)),
    _title("Spätzünder", "alarm-clock", "Der größte Anteil der eigenen Tore nach der Pause",
           Rate(lambda v: (v["GoalsFor"] - v["HalfTimeFor"]).where(v["GoalsFor"] > 0), lambda v: v["GoalsFor"], percent=True)),
    _title("Zweite-Halbzeit-Mannschaft", "battery-charging", "Die meisten Punkte, die nach der Pause dazugewonnen wurden, gemessen am Halbzeitstand",
           Rate(lambda v: v["Points"] - builder.half_time_state(v).map(HALF_TIME_POINTS))),
    _title("Remis-König", "handshake", "Die meisten Unentschieden", _share(_all, lambda v: v["Result"] == "D")),
    _title("Beton", "brick-wall", "Die meisten Spiele, die 0:0 ausgingen",
           _share(_all, lambda v: (v["GoalsFor"] == 0) & (v["GoalsAgainst"] == 0))),
    _title("Minimalist", "feather", "Die meisten 1:0-Siege",
           _share(_all, lambda v: (v["GoalsFor"] == 1) & (v["GoalsAgainst"] == 0))),
    _title("Spektakel", "sparkles", f"Die meisten Spiele mit {SPECTACLE} oder mehr Toren",
           _share(_all, lambda v: v["GoalsFor"] + v["GoalsAgainst"] >= SPECTACLE)),
    _title("Schützenfestgeber", "tent", f"Die meisten Niederlagen mit {HEAVY} oder mehr Toren Unterschied",
           _share(_all, lambda v: _margin(v) <= -HEAVY)),
    _title("Knapp daneben", "ruler", "Die meisten Niederlagen mit einem Tor Unterschied",
           _share(_all, lambda v: _margin(v) == -1)),
    _title("Effizienzwunder", "crosshair", "Die meisten Siege in Spielen mit weniger Schüssen als der Gegner",
           _share(lambda v: v["Shots"] < v["ShotsAgainst"], _won)),
    _title("Chancentod", "skull", "Die meisten Spiele ohne Sieg trotz mehr Schüssen aufs Tor als der Gegner",
           _share(lambda v: v["ShotsOnTarget"] > v["ShotsOnTargetAgainst"], lambda v: ~_won(v))),
    _title("Eckenkönig ohne Ertrag", "flag", "Die meisten Ecken in Spielen ohne eigenes Tor",
           Rate(lambda v: v["Corners"].where(v["GoalsFor"] == 0))),
    _title("Treter", "footprints", "Die meisten Gelben Karten pro Spiel", Rate(lambda v: v["YellowCards"])),
    _title("Rote Laterne der Fairness", "lamp", "Die meisten Roten Karten pro Spiel", Rate(lambda v: v["RedCards"])),
    _title("Unterzahl-Helden", "shield", "Die meisten Punkte in Spielen mit eigener Roter Karte",
           _points(lambda v: v["RedCards"] > 0)),
    _title("Heimmacht", "castle", "Der größte Unterschied zwischen den Punkten zu Hause und auswärts",
           _points(lambda v: v["IsHome"]), (-1.0, _points(lambda v: ~v["IsHome"]))),
    _title("Herbstmeister-Fluch", "leaf", "Die meisten Punkte in der Hinrunde bei den wenigsten in der Rückrunde",
           _points(lambda v: v["FirstHalf"]), (-1.0, _points(lambda v: ~v["FirstHalf"]))),
    _title("Frühlingserwachen", "flower", "Die meisten Punkte in der Rückrunde bei den wenigsten in der Hinrunde",
           _points(lambda v: ~v["FirstHalf"]), (-1.0, _points(lambda v: v["FirstHalf"]))),
    _title("Achterbahn", "activity", "Die meisten Wechsel zwischen Sieg und Niederlage von einem Spiel zum nächsten",
           _share(lambda v: v["Previous"].notna(),
                  lambda v: ((v["Previous"] == "w") & _lost(v)) | ((v["Previous"] == "l") & _won(v)))),
]


BY_NAME = {title.name: title for title in TITLES}
ICONS = Path(__file__).parent / "icons"  # from Lucide (lucide.dev), ISC license in icons/LICENSE


@functools.cache
def icon(name: str) -> str:
    """The SVG of a Lucide icon; its lines are drawn in currentColor."""
    return (ICONS / f"{name}.svg").read_text(encoding="utf-8").strip()


@functools.cache
def icon_url(name: str) -> str:
    """The icon as a data URL, e.g. for a CSS mask: HTML shown by Streamlit drops inline SVG."""
    return "data:image/svg+xml;base64," + base64.b64encode(icon(name).encode()).decode()


def texts():
    """All texts that need a translation."""
    for title in TITLES:
        yield from (title.name, title.description)


def _run_before(view: pd.DataFrame, result: str) -> pd.Series:
    """How many matches in a row with `result` a team had right before each match; streaks go over the summer break."""
    hit = view["Result"] == result
    breaks = (~hit).groupby(view["Team"]).cumsum()
    run = hit.astype(int).groupby([view["Team"], breaks]).cumsum()
    return run.groupby(view["Team"]).shift(fill_value=0)


def prepare(team_view: pd.DataFrame, tables: pd.DataFrame, league: League) -> pd.DataFrame:
    """Team view of a league with the columns the titles need."""
    view = questions.prepare(team_view, tables, league.code)
    places = tables.set_index(["Team", "Season"])
    opponent = pd.MultiIndex.from_frame(view[["Opponent", "Season"]])
    position = pd.Series(places["Pos"].reindex(opponent).to_numpy(), index=view.index)
    size = pd.Series(places["Teams"].reindex(pd.MultiIndex.from_frame(view[["Team", "Season"]])).to_numpy(), index=view.index)
    relegation = view["SeasonStart"].astype(int).map(league.relegation_from)

    runs = {}
    for result, column in (("L", "OpponentLossRun"), ("W", "OpponentWinRun")):
        own = pd.Series(_run_before(view, result).to_numpy(), index=pd.MultiIndex.from_frame(view[["MatchId", "Team"]]))
        runs[column] = own.reindex(pd.MultiIndex.from_frame(view[["MatchId", "Opponent"]])).to_numpy()
    # By the number of the match in the club's season, so that the first half of a running season is complete first
    number = view.groupby(["Team", "Season"]).cumcount()
    own = view.assign(Opponent=view["Team"])  # the club's own third, found the way the opponent's is
    third = situations.opponent_third(own, tables).map(dict(zip(situations.THIRDS, ["top", "middle", "bottom"])))
    return view.assign(OwnThird=third, OpponentPos=position, OpponentRelegated=position >= relegation, FirstHalf=number < size - 1, **runs)


def _ranked(table: pd.DataFrame) -> pd.DataFrame:
    """Sorted by value, then by hits, with a column Rank in front that only equal values and hits share."""
    table = table.assign(Exact=table["Value"].round(9)).sort_values(["Exact", "Hits"], ascending=False, kind="stable")
    table = table.reset_index(drop=True)
    first = ~table.duplicated(["Exact", "Hits"])
    rank = pd.Series(range(1, len(table) + 1), index=table.index).where(first).ffill()
    return table.drop(columns="Exact").assign(Rank=rank.astype(int))[["Rank", *table.columns.drop("Exact")]]


def rankings(view: pd.DataFrame, min_matches: int | None = None) -> dict[str, pd.DataFrame]:
    """For every title the ranking of the clubs: Rank, Team, Value, Parts (the value of every part), Hits and Matches.

    Hits are how often the thing happened (the weighted sum of the parts before dividing), Matches the matches that
    count, summed over the parts. Among equal values the club with more hits comes first; only clubs equal in both
    share a rank. Clubs with a value of 0 or less are left out, since "the most" of nothing is no title; a title
    without a holder has an empty frame.
    """
    min_matches = MIN_MATCHES if min_matches is None else min_matches
    found = {}
    for title in TITLES:
        parts, hits, matches = [], 0.0, None
        for weight, rate in title.parts:
            rows = pd.DataFrame({"Team": view["Team"], "Value": rate.value(view).astype(float)})
            rows["Per"] = rate.per(view).astype(float) if rate.per else 1.0
            rows = rows.dropna()
            groups = rows.groupby("Team").agg(Sum=("Value", "sum"), Per=("Per", "sum"), Matches=("Value", "size"))
            groups = groups[(groups["Matches"] >= min_matches) & (groups["Per"] > 0)]
            parts.append(groups["Sum"] / groups["Per"])
            hits = weight * groups["Sum"] + hits if isinstance(hits, float) else hits.add(weight * groups["Sum"]).dropna()
            matches = groups["Matches"] if matches is None else matches.add(groups["Matches"]).dropna()
        table = pd.concat(parts, axis=1, join="inner")
        value = sum(weight * table[i] for i, (weight, _) in enumerate(title.parts))
        ranking = pd.DataFrame({
            "Team": table.index, "Value": value.to_numpy(), "Parts": list(map(tuple, table.to_numpy())),
            "Hits": hits.reindex(table.index).to_numpy(), "Matches": matches.reindex(table.index).to_numpy()})
        found[title.name] = _ranked(ranking[ranking["Value"] > 0])
    return found


def holders(view: pd.DataFrame) -> dict[str, list[str]]:
    """The names of the titles of every club that holds at least one, in the order of TITLES."""
    held: dict[str, list[str]] = {}
    for name, ranking in rankings(view).items():
        for team in ranking.loc[ranking["Rank"] == 1, "Team"]:
            held.setdefault(team, []).append(name)
    return held
