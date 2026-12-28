"""Local-language words reach the English concept (and the sibling words of their own language)."""

import pytest

from europa_mcp import server
from europa_mcp.sourcemap import SourceMap, expand, merge_synonyms, siblings

ENTRY = {"period": "", "updated": "", "keywords": "", "path": "", "call": "c"}


def groups(query: str) -> list[set[str]]:
    return [set(g) for g in expand(query, server.all_synonyms())]


def test_local_synonyms_also_find_the_other_words_of_their_language():
    table = {"unemployment": ("arbeitslosigkeit", "arbeitslose")}
    syn = merge_synonyms([table], [siblings(table)])
    assert {"unemployment", "arbeitslose"} <= set(expand("Arbeitslosigkeit", syn)[0])


def test_a_multi_word_local_term_is_one_group_with_its_english_concept():
    syn = merge_synonyms([{"life expectancy": ("oodatav eluiga", "eluiga")}], [])
    g = expand("oodatav eluiga", syn)
    assert g[0][:2] == ["oodatav eluiga", "life expectancy"] and len(g) == 1


def test_a_multi_word_local_term_finds_a_title_written_in_english():
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    m.replace("StatEE", [{**ENTRY, "source": "StatEE", "id": "RL0621", "title": "LIFE EXPECTANCY BY SEX AND AGE"}])
    m.replace("SCB", [{**ENTRY, "source": "SCB", "id": "x", "title": "Population by age"}])
    assert [r["id"] for r in m.search("oodatav eluiga")] == ["RL0621"]


# (query, an English word the query's group must contain) from the tester's list of missing local words
WORDS = [
    ("Durchschnittslohn", "wages"), ("Hauspreise", "house price"), ("Immobilienpreise", "house price"),
    ("medellön", "wages"), ("medellivslängd", "life expectancy"), ("gästnätter", "nights"), ("bostadspriser", "house price"),
    ("keskipalkka", "wages"), ("elinajanodote", "life expectancy"), ("yöpymiset", "nights"),
    ("oodatav eluiga", "life expectancy"), ("ööbimised", "nights"), ("korterite hinnad", "house price"),
    ("mūža ilgums", "life expectancy"), ("nakšņojumi", "nights"), ("mājokļu cenas", "house price"), ("IKP", "gdp"),
    ("gjennomsnittslønn", "wages"), ("overnattinger", "nights"),
    ("pričakovano trajanje življenja", "life expectancy"),
    ("ævilengd", "life expectancy"), ("íbúðaverð", "house price"),
    ("očekivano trajanje života", "life expectancy"),
    ("животен век", "life expectancy"), ("живородени", "births"),
    ("speranța de viață", "life expectancy"), ("prețul locuințelor", "house price"),
    ("jetëgjatësia", "life expectancy"), ("çmimet e banesave", "house price"), ("turistë", "tourists"),
]  # fmt: skip


@pytest.mark.parametrize(("query", "english"), WORDS)
def test_the_local_word_reaches_its_english_concept(query, english):
    assert any(english in g for g in groups(query)), groups(query)


def test_arbeitslosigkeit_reaches_the_destatis_wording():
    assert any({"arbeitslose", "unemployment"} <= g for g in groups("Arbeitslosigkeit"))


def test_only_offices_with_titles_in_their_own_language_use_sibling_words():
    syn = server.all_synonyms()
    assert "arbeitslose" in syn["arbeitslosigkeit"] and "werkloze" not in syn["werkloosheid"]
    assert "turizem" not in syn["turisti"] or "turizam" not in syn["turizem"]  # no cross-language chains
