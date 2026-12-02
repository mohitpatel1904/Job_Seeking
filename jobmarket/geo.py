"""Guess the country of a posting from its free-text location.

Arbeitnow gives only a string like "Munich", "London, United Kingdom" or "Remote".
The board is German, so a plain town name that is not on the foreign list is taken as
German (this catches small towns like Frechen or Memmingen without a full city list).
"""

import re

GERMANY = "Germany"
OTHER = "Other country"
UNSPECIFIED = "Remote / not stated"

_GERMAN = re.compile(
    r"\b(germany|deutschland|bayern|bavaria|baden-w\w+|nordrhein-westfalen|nrw|hessen|niedersachsen|sachsen|"
    r"berlin|hamburg|m(ü|ue|u)nchen|munich|k(ö|oe)ln|cologne|frankfurt|stuttgart|d(ü|ue|u)sseldorf|leipzig|dresden|"
    r"hannover|hanover|n(ü|ue|u)rnberg|nuremberg|bremen|essen|dortmund|karlsruhe|mannheim|heidelberg|aachen|bonn)\b",
    re.I,
)

_FOREIGN = re.compile(
    r"\b(uk|united\s+kingdom|england|scotland|wales|london|manchester|bristol|cambridge|oxford|edinburgh|glasgow|"
    r"leeds|birmingham|newcastle|bracknell|farringdon|"
    r"france|paris|lyon|marseille|nantes|lille|toulouse|bordeaux|carquefou|rennes|strasbourg|montpellier|grenoble|rouen|reims|nice|sophia\s+antipolis|"
    r"netherlands|nederland|amsterdam|rotterdam|utrecht|leiden|eindhoven|den\s+haag|the\s+hague|"
    r"switzerland|schweiz|suisse|z(ü|ue|u)rich|bern|basel|lugano|geneva|gen(è|e)ve|lausanne|zug|"
    r"austria|(ö|oe)sterreich|wien|vienna|graz|linz|salzburg|"
    r"spain|madrid|barcelona|portugal|lisbon|lisboa|italy|milan|milano|rome|poland|warsaw|krak(ó|o)w|"
    r"ireland|dublin|belgium|brussels|bruxelles|antwerp|denmark|copenhagen|sweden|stockholm|norway|oslo|"
    r"finland|helsinki|czech|prague|praha|usa|united\s+states|new\s+york|san\s+francisco|india|bangalore|"
    r"european\s+union|emea)\b",
    re.I,
)

_REMOTE_ONLY = re.compile(r"^\W*(remote|homeoffice|home\s*office|hybrid|anywhere|remote\s*job|remote/home\s*based|worldwide)?\W*$", re.I)


def guess_country(location: str | None) -> str:
    loc = (location or "").strip()
    if _GERMAN.search(loc):
        return GERMANY
    if _FOREIGN.search(loc):
        return OTHER
    if _REMOTE_ONLY.match(loc):
        return UNSPECIFIED
    return GERMANY
