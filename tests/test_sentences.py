"""Full-sentence questions: question words are not topic words, and 'how many people live' is population."""

import pytest

from europa_mcp import server
from europa_mcp.sourcemap import expand


def groups(query: str) -> list[set[str]]:
    return [set(g) for g in expand(query, server.all_synonyms())]


# (question, the one topic group it must reduce to, a word in that group)
POPULATION = [
    ("How many people live in Norway?", "population"),
    ("how many people live in Germany", "population"),
    ("Wie viele Menschen leben in Hamburg?", "bevolkerung"),
    ("Hoeveel mensen wonen er in Rotterdam?", "bevolking"),
    ("Hur många bor i Stockholm?", "befolkning"),
    ("Hur många människor bor i Sverige?", "befolkning"),
    ("Hvor mange bor i Stavanger?", "population"),
    ("Kui palju inimesi elab Tartus?", "population"),
    ("Cik cilvēku dzīvo Daugavpilī?", "population"),
    ("Koliko ljudi živi v Mariboru?", "population"),
    ("Koliko ljudi živi u Zagrebu?", "population"),
    ("Hversu margir búa í Reykjavík?", "population"),
    ("Πόσοι άνθρωποι ζουν στη Λεμεσό;", "population"),
    ("Колку луѓе живеат во Скопје?", "population"),
    ("Câți oameni trăiesc în Chișinău?", "population"),
    ("Sa njerëz jetojnë në Prishtinë?", "population"),
]


@pytest.mark.parametrize(("query", "word"), POPULATION)
def test_how_many_people_live_is_population(query, word):
    g = groups(query)
    assert len(g) == 1, g  # only the topic: no question word, no place
    assert word in g[0] or "population" in g[0], g


@pytest.mark.parametrize(
    "query",
    [
        "how many babies are born in Sweden",
        "Wie viele Babys werden in Deutschland geboren?",
        "Hoeveel baby's worden er geboren in Nederland?",
        "Hur många barn föds i Sverige?",
        "Montako lasta syntyy Suomessa?",
        "Kui palju lapsi sünnib Eestis?",
        "Hvor mange barn fødes i Norge?",
        "Koliko otrok se rodi v Sloveniji?",
        "Koliko se djece rodi u Hrvatskoj?",
        "Колку деца се раѓаат во Македонија?",
        "Câți copii se nasc în Moldova?",
        "Sa fëmijë lindin në Kosovë?",
    ],
)
def test_babies_and_born_are_births(query):
    g = groups(query)
    assert g and all("births" in x for x in g), g


@pytest.mark.parametrize(
    ("query", "left"),
    [
        ("Hoe hoog is de werkloosheid in Nederland nu?", 1),
        ("Wie hoch ist die Arbeitslosigkeit in Deutschland gerade?", 1),
        ("Kui suur on tööpuudus Eestis?", 1),
        ("Kolika je stopa nezaposlenosti?", 2),
        ("Care este rata șomajului în Moldova?", 2),
        ("Hvað er atvinnuleysi á Íslandi?", 1),
        ("Hur mycket kostar ett hus i Stockholm?", 2),
    ],
)
def test_question_words_are_not_topic_words(query, left):
    assert len(groups(query)) == left, groups(query)
