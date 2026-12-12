"""Crests and chart colours per club, keyed by the team name used in the data.

Crest URLs come from OpenLigaDB (api.openligadb.de/getavailableteams) and are
loaded by the browser; the images themselves are not part of this repo.
Colours are the club colours, adjusted where needed: white is replaced by a dark
partner colour, and bright tones are darkened to stay visible on a white page.
"""

from __future__ import annotations

from typing import NamedTuple

WIKIMEDIA = "https://upload.wikimedia.org/wikipedia/"
IMGUR = "https://i.imgur.com/"


class Club(NamedTuple):
    primary: str
    secondary: str
    crest: str | None


DEFAULT = Club("#257de0", "#191919", None)
LEAGUE = Club("#d10214", "#1f1f1f", WIKIMEDIA + "en/d/df/Bundesliga_logo_%282017%29.svg")

CLUBS = {
    "Aachen": Club("#dba800", "#1f1f1f", WIKIMEDIA + "commons/9/94/Alemannia_Aachen_2010.svg"),
    "Augsburg": Club("#ba3733", "#7db58f", IMGUR + "sdE62e2.png"),
    "Bayern Munich": Club("#dc052d", "#0066b2", WIKIMEDIA + "commons/8/8d/FC_Bayern_M%C3%BCnchen_logo_%282024%29.svg"),
    "Bielefeld": Club("#0a5fa8", "#1f1f1f", WIKIMEDIA + "commons/f/fd/Arminia_Bielefeld_Logo_2021%E2%80%93.svg"),
    "Bochum": Club("#1a5fa8", "#6fa8dc", IMGUR + "5jy3Gfr.png"),
    "Braunschweig": Club("#dba800", "#1b4f9c", WIKIMEDIA + "de/4/45/Logo_Eintracht_Braunschweig.svg"),
    "Cottbus": Club("#d3222a", "#1f1f1f", WIKIMEDIA + "commons/5/55/Logo_Energie_Cottbus.svg"),
    "Darmstadt": Club("#1b5fa6", "#6fa8dc", WIKIMEDIA + "commons/e/e5/SV_Darmstadt_98_Logo.svg"),
    "Dortmund": Club("#dfb400", "#1f1f1f", WIKIMEDIA + "commons/thumb/6/67/Borussia_Dortmund_logo.svg/960px-Borussia_Dortmund_logo.svg.png"),
    "Duisburg": Club("#1b62ad", "#6fa8dc", WIKIMEDIA + "en/c/c8/Msv_duisburg%28new%29.svg"),
    "Ein Frankfurt": Club("#d81e28", "#1f1f1f", IMGUR + "X8NFkOb.png"),
    "Elversberg": Club("#1f1f1f", "#8a8a8a", WIKIMEDIA + "commons/thumb/3/35/SV_Elversberg_Logo.svg/500px-SV_Elversberg_Logo.svg.png"),
    "FC Koln": Club("#dc1f2b", "#1f1f1f", WIKIMEDIA + "commons/0/01/1._FC_Koeln_Logo_2014%E2%80%93.svg"),
    "Fortuna Dusseldorf": Club("#d8232a", "#1f1f1f", WIKIMEDIA + "commons/thumb/9/94/Fortuna_D%C3%BCsseldorf.svg/960px-Fortuna_D%C3%BCsseldorf.svg.png"),
    "Freiburg": Club("#d0182b", "#1f1f1f", IMGUR + "r3mvi0h.png"),
    "Greuther Furth": Club("#0b8a45", "#1f1f1f", IMGUR + "pwuVbKr.png"),
    "Hamburg": Club("#1a5dab", "#1f1f1f", WIKIMEDIA + "commons/f/f7/Hamburger_SV_logo.svg"),
    "Hannover": Club("#2c8c45", "#1f1f1f", WIKIMEDIA + "commons/c/cd/Hannover_96_Logo.svg"),
    "Hansa Rostock": Club("#1479c4", "#d3222a", WIKIMEDIA + "commons/thumb/8/8f/F.C._Hansa_Rostock_Logo.svg/960px-F.C._Hansa_Rostock_Logo.svg.png"),
    "Heidenheim": Club("#d3202c", "#12407c", WIKIMEDIA + "commons/9/9d/1._FC_Heidenheim_1846.svg"),
    "Hertha": Club("#1459a6", "#6fa8dc", IMGUR + "apFwbYZ.png"),
    "Hoffenheim": Club("#1961b5", "#6fa8dc", IMGUR + "gF0PfEl.png"),
    "Holstein Kiel": Club("#1a56a0", "#d3222a", WIKIMEDIA + "commons/thumb/3/30/Holstein_Kiel_Logo.svg/330px-Holstein_Kiel_Logo.svg.png"),
    "Ingolstadt": Club("#c8202f", "#1f1f1f", WIKIMEDIA + "de/thumb/5/55/FC-Ingolstadt_logo.svg/960px-FC-Ingolstadt_logo.svg.png"),
    "Kaiserslautern": Club("#c4161c", "#1f1f1f", WIKIMEDIA + "commons/d/d3/Logo_1_FC_Kaiserslautern.svg"),
    "Karlsruhe": Club("#1a5aa0", "#6fa8dc", WIKIMEDIA + "commons/c/c8/Karlsruher_SC_Logo_2.svg"),
    "Leverkusen": Club("#e32221", "#1f1f1f", WIKIMEDIA + "de/f/f7/Bayer_Leverkusen_Logo.svg"),
    "M'gladbach": Club("#1f1f1f", "#1f9a54", IMGUR + "KSIk0Eu.png"),
    "Mainz": Club("#c8202f", "#1f1f1f", WIKIMEDIA + "commons/9/9e/Logo_Mainz_05.svg"),
    "Nurnberg": Club("#a01c33", "#1f1f1f", WIKIMEDIA + "commons/f/fa/1._FC_N%C3%BCrnberg_logo.svg"),
    "Paderborn": Club("#1a5fae", "#1f1f1f", WIKIMEDIA + "commons/e/e3/SC_Paderborn_07_Logo.svg"),
    "RB Leipzig": Club("#d9123f", "#12315e", IMGUR + "Rpwsjz1.png"),
    "Schalke 04": Club("#0a54a3", "#6fa8dc", WIKIMEDIA + "commons/9/97/FC_Schalke_04_Logo.png"),
    "St Pauli": Club("#4a2c17", "#d3222a", WIKIMEDIA + "commons/b/b3/Fc_st_pauli_logo.svg"),
    "Stuttgart": Club("#d81e2c", "#1f1f1f", IMGUR + "v0tkpNx.png"),
    "Union Berlin": Club("#d4111b", "#c79a00", "https://assets.dfb.de/uploads/000/018/232/small_union-Berlin.jpg"),
    "Werder Bremen": Club("#16915a", "#1f1f1f", WIKIMEDIA + "commons/b/be/SV-Werder-Bremen-Logo.svg"),
    "Wolfsburg": Club("#0f6b45", "#7ab82e", WIKIMEDIA + "commons/thumb/c/c5/VfL_Wolfsburg_logo_2026.svg/960px-VfL_Wolfsburg_logo_2026.svg.png"),
}


def get(team: str) -> Club:
    """Crest and colours of a team; neutral colours and no crest if unknown."""
    return CLUBS.get(team, DEFAULT)
