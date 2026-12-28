"""Word lists of the EU languages without a national connector (no imports: common.py reads them)."""

from __future__ import annotations

# Country names in their own language (Eurostat geo code → folded names a question uses), for countries_in() and as
# stop words: 'Quante persone vivono in Italia?' names Italy, and 'Italia' is not a topic.
COUNTRY_FORMS: dict[str, str] = {
    "FR": "francais francaise",
    "IT": "italiano italiana italiani",
    "ES": "espanol espanola",
    "PT": "portugalia portugues portuguesa",
    "PL": "polska polsce polski polskiej polskie",
    "CZ": "cesko cesku ceska ceske ceska cesky cechy",
    "SK": "slovensko slovensku slovenska slovenskej slovenske",
    "HU": "magyarorszag magyarorszagon magyar",
    "LT": "lietuva lietuvoje lietuvos lietuvai",
    "BG": "българия българия българския bulgarie bulgarien bulgaria",
    "DK": "danmark danmarks danmark",
    "EL": "ελλαδα ελλαδασ ελλαδοσ",
    "RO": "romaniei romania romanian",
    "AT": "oesterreich",
    "BE": "belgica",
    "IE": "eire",
    "HR": "hrvatska",
}

# Question words per language (folded by the caller): how many / what is / is / in / the ...
EU_QUESTION_WORDS: dict[str, str] = {
    "fr": "combien de ont augmente augmentent est sont quel quelle quels quelles y a il les des du la le l en au aux",
    "it": "quante quanti quanto quale quali sono vivono e in di del della delle dei degli nel nella per il lo la le "
    "gli un una ci aumentati",
    "es": "cuanto cuantos cuantas han subido hay de del la las los en el es son que cual cuales viven",
    "pt": "quantas quantos quanto vivem em de do da dos das os as o a e sao qual quais no na nos nas subiram",
    "pl": "ile jest sa jaka jaki jakie w we na z o i mieszka mieszkaja jaka",
    "cs": "kolik jaka jaky jake je jsou v ve na o a zije",
    "sk": "kolko aka aky ake je su v vo na o a zije",
    "hu": "hany hanyan mennyi mi mekkora a az van vannak es",
    "lt": "kiek koks kokia kokie yra ir gyvena",
    "bg": "колко каква какъв какво е са в във на и",
    "da": "hvor mange hvad hvilken er i og af til bor",
    "el": "ποσοι ποσες ποσα ποσο ποιο ποια τι ειναι οι η ο το στην στη στο",
}
