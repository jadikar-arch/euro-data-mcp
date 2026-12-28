"""One multilingual layer in the eu package: everyday questions in EU languages reduce to English Eurostat topics."""

import pytest

from europa_mcp import server
from europa_mcp.common import countries_in
from europa_mcp.sourcemap import expand


def groups(query: str) -> list[set[str]]:
    return [set(g) for g in expand(query, server.all_synonyms())]


# (question, geo it names, English words each topic group must reach)
CASES = [
    ("Quante persone vivono in Italia?", "IT", [{"population"}]),
    ("Prezzi delle case in Italia", "IT", [{"house price"}]),
    ("Crescita del PIL in Italia", "IT", [{"growth"}, {"gdp"}]),
    ("Stipendio medio in Italia", "IT", [{"wages"}]),
    ("¿Cuánto han subido los precios en España?", "ES", [{"inflation"}]),
    ("Tasa de desempleo en España", "ES", [{"rate"}, {"unemployment"}]),
    ("Quantas pessoas vivem em Portugal?", "PT", [{"population"}]),
    ("Taxa de desemprego em Portugal", "PT", [{"rate"}, {"unemployment"}]),
    ("Preços das casas em Portugal", "PT", [{"house price"}]),
    ("De combien les prix ont augmenté en France ?", "FR", [{"inflation"}]),
    ("Taux de chômage en France", "FR", [{"rate"}, {"unemployment"}]),
    ("Ile osób mieszka w Polsce?", "PL", [{"population"}]),
    ("PKB Polski", "PL", [{"gdp"}]),
    ("Średnia długość życia w Polsce", "PL", [{"life expectancy"}]),
    ("Kolik lidí žije v Česku?", "CZ", [{"population"}]),
    ("Míra nezaměstnanosti v Česku", "CZ", [{"rate"}, {"unemployment"}]),
    ("HDP Česka", "CZ", [{"gdp"}]),
    ("Inflácia na Slovensku", "SK", [{"inflation"}]),
    ("Hányan élnek Magyarországon?", "HU", [{"population"}]),
    ("Infláció Magyarországon", "HU", [{"inflation"}]),
    ("Kiek žmonių gyvena Lietuvoje?", "LT", [{"population"}]),
    ("Lietuvos BVP", "LT", [{"gdp"}]),
    ("Инфлация в България", "BG", [{"inflation"}]),
    ("Цени на жилищата в България", "BG", [{"house price"}]),
    ("Hvor mange mennesker bor i Danmark?", "DK", [{"population"}]),
    ("Πόσοι είναι οι άνεργοι στην Ελλάδα;", "EL", [{"unemployment"}]),
]


@pytest.mark.parametrize(("query", "geo", "topics"), CASES)
def test_everyday_question_reduces_to_english_topics(query, geo, topics):
    assert geo in countries_in(query)
    g = groups(query)
    assert len(g) == len(topics), g  # no question word or country name left as a topic
    for group, want in zip(g, topics, strict=True):
        assert want <= group, (query, g)


def test_non_english_questions_do_not_make_find_data_ask_in_another_language():
    for q in (
        "Quante persone vivono in Italia?",
        "Taux de chômage en France",
        "Tasa de paro en España",
        "Inflação em Portugal",
    ):
        assert server.language_group(q) is None, q


def test_foreign_words_that_are_english_words_are_not_synonyms():
    syn = server.all_synonyms()
    for word in ("media", "medio", "gains"):
        assert "average" not in syn.get(word, []) and "earnings" not in syn.get(word, []), word
    assert ["average"] not in [g for g in groups("medio ambiente España")]


def test_slovenian_forms_do_not_name_slovakia():
    assert "SK" not in countries_in("Slovenska brezposelnost")
    assert countries_in("Inflácia na Slovensku") == ["SK"]
