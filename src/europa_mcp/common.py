"""Helpers shared by every country package: errors, error wrapping, text and compact tables."""

from __future__ import annotations

import functools
import json
import logging
import os
import unicodedata
from importlib.resources import files
from pathlib import Path
from typing import Any

from platformdirs import user_cache_dir

from .langdata import COUNTRY_FORMS, EU_QUESTION_WORDS

log = logging.getLogger("europa_mcp")


def setting(name: str, default: str = "") -> str:
    """EUROPA_<name> from the environment."""
    return os.environ.get(f"EUROPA_{name}") or default


def add_synonyms(table: dict[str, tuple[str, ...]], extra: dict[str, tuple[str, ...]]) -> None:
    """Add words to a country's SYNONYMS (English term → local words), keeping what is already listed."""
    for key, words in extra.items():
        table[key] = tuple(dict.fromkeys((*table.get(key, ()), *words)))


def load_hints(package: str) -> dict[str, Any]:
    """A country package's hand-written hints.json (sources, synonyms, keywords, headline, entries)."""
    data = json.loads(files(package).joinpath("hints.json").read_text("utf-8"))
    keys = ("sources", "synonyms", "keywords", "headline", "entries")
    return {k: data.get(k) or ({} if k != "entries" else []) for k in keys}


def cache_dir() -> Path:
    path = Path(setting("CACHE_DIR") or user_cache_dir("europa-mcp"))
    path.mkdir(parents=True, exist_ok=True)
    return path


class UserError(Exception):
    """A user-facing error: the message is safe to return to the model."""


class UnsupportedCountry(UserError):
    """A country that is known but deliberately not covered (the United Kingdom)."""


class NotFound(UserError):
    pass


# Query words that never help ranking. English, German, French, Spanish, Italian and Dutch, so a
# question asked in any of them is reduced to its topic words.
STOPWORDS = set(
    # English
    "the a an and or of in on for with per to by from is are what how many much which latest "
    "recent current newest number total data statistics figures table measurements measurement "
    "europe european eu "
    # German
    "der die das des dem den und oder fur vom im mit wie viel viele welche zahl anzahl daten "
    "deutschland germany german destatis govdata "
    # French
    "le la les un une des du et ou en au aux pour par sur dans est sont quel quelle quels combien "
    "donnees statistiques nombre "
    # Spanish
    "el los las y o en por para con es son que cual cuantos cuantas datos estadisticas numero "
    # Italian
    "il lo gli e o di da per con su che quale quanti quante dati statistiche numero "
    # Countries (English names): datasets are per topic, the country is a filter applied later
    "austria belgium bulgaria croatia cyprus czechia czech denmark estonia finland france greece "
    "hungary ireland italy latvia lithuania luxembourg malta netherlands poland portugal romania "
    "slovakia slovenia spain sweden norway iceland liechtenstein switzerland turkey turkiye "
    "albania montenegro serbia macedonia ukraine moldova "
    # Countries in their own languages, with the forms a question uses ('Suomessa' = in Finland)
    "sverige sveriges suomi suomessa suomen eesti eestis latvija latvijas norge norges noreg slovenija sloveniji "
    "slovenije slovenijo schweiz schweizer suisse svizzera deutschlands "
    "islandi islande islanda islandia ijsland hrvatska hrvatske hrvatskoj hrvatsku kroatien croatie croacia croazia "
    "kroatie kypros kipros cipro chypre zypern cypern κυπροσ κυπρου κυπρο makedonija macedoine mazedonien "
    "nordmazedonien северна македонија македонски македонска moldovei moldavie moldau moldawien moldavia "
    "republica kosovo kosova kosove kosoves "
    # Countries in French, Italian, Spanish and German
    "allemagne germania alemania autriche osterreich belgique belgie belgien danemark danimarca dinamarca espana "
    "espagne spagna spanien francia frankreich finlande finlandia finnland grece grecia griechenland irlande irlanda "
    "irland italia italie italien niederlande norvege norvegia noruega norwegen pologne polonia polen suede svezia "
    "suecia schweden suiza schweiz "
    "slowenien slovenie eslovenia estland estonie lettland letland lettonie lettonia letonia noorwegen zwitserland zweden duitsland frankrijk italie spanje oostenrijk denemarken ierland griekenland polen "
    # Swedish, Finnish, Estonian, Latvian, Norwegian and Slovenian filler words ('number of', 'and', 'how many')
    "och antal av för ja lukumaara maara ning arv un skaits og antall hvor mange hva koliko stevilo podatki "
    # Icelandic, Croatian, Greek, Macedonian, Romanian and Albanian filler words
    "hversu margir mikil hvad hvada fjoldi og fra hvernig eru broj za od sto koja koji koje kolika kolike podaci "
    "αριθμοσ ποσοι ποσεσ ποσο ποια ποιο ποιοσ ποιοι τι ειναι στην στη στο στον και του τησ των για απο σε με "
    "колку каков каква какво кои која кој што се во на од за и број бројот колкав колкава колкаво според по "
    # (not the ones that are English words too, Romanian 'care', 'ce', Albanian 'si', 'sa'; but Albanian 'në' = 'in',
    # in nearly every question)
    "numarul numar cati eshte numri ne dhe cila cili cilat ishte sipas "
    # question words ('how many people live in …', 'what is …') in those languages, German, Dutch and French
    "hur manga har finns det kuinka monta montako paljonko onko kui palju mitu cik ir je hat haben gibt heeft "
    "hebben combien "
    # 'compare' ('compare unemployment in …' would match 'compared with' in table titles)
    "compare comparing comparison versus vs vergleiche vergleich vergleichen vergelijk vergelijken compara comparar "
    "comparer comparez confronta confrontare jamfor sammenlign vertaa vorrelda primerjaj salidzini "
    # Dutch
    "de het een en van op voor met naar over bij uit door zijn wat hoe hoeveel welke gegevens "
    "cijfers aantal".split()
)
# Cities and regions: in find_data and the national table searches the place is a code picked later, not a topic,
# so they are stopwords there. data.europa.eu searches keep them ('Basel III', 'Amsterdam parking'): see TOPIC_STOPWORDS.
PLACES = set(
    # Swedish, Finnish, Estonian, Latvian, Norwegian, Slovenian and Swiss
    "stockholm gothenburg goteborg malmo uppsala helsinki espoo tampere vantaa oulu turku tallinn tartu "
    "narva parnu riga daugavpils liepaja jelgava jurmala lapland "
    "stockholms goteborgs malmos helsingissa helsingin tampereella tampereen turussa turun oulussa oulun espoossa "
    "espoon vantaalla vantaan tallinnas tallinna tartus narvas parnus rigas liepajas jelgavas "
    "oslo bergen trondheim stavanger drammen kristiansand tromso tromsø bergens trondheims "
    "ljubljana maribor celje kranj koper velenje ptuj ljubljani ljubljane mariboru maribora celju kranju kopru "
    "zurich genf geneve geneva basel bern berne lausanne winterthur luzern lucerne lugano zurigo ginevra berna "
    "basilea losanna "
    # Icelandic, Croatian, Cypriot, North Macedonian, Moldovan and Kosovan
    "reykjavik reykjavikur reykjavikurborg kopavogur kopavogsbaer hafnarfjordur akureyri reykjanesbaer gardabaer "
    "mosfellsbaer zagreb zagrebu zagreba rijeka rijeci osijek osijeku zadar zadru dubrovnik dubrovniku varazdin "
    "karlovac sibenik nicosia lefkosia λευκωσια λευκωσιασ limassol lemesos λεμεσοσ λεμεσου larnaca larnaka λαρνακα "
    "λαρνακασ paphos pafos παφοσ παφου famagusta skopje bitola kumanovo prilep tetovo ohrid veles stip strumica "
    "gostivar скопје битола куманово прилеп тетово охрид велес штип струмица гостивар chisinau chisinaului chisinaul balti "
    "tiraspol cahul orhei comrat soroca ungheni pristina prishtina prishtine prishtines prizren peja pec peje gjakova "
    "gjakove mitrovica mitrovice ferizaj gjilan vushtrri podujeve lipjan "
    # Dutch municipalities and provinces
    "amsterdam rotterdam utrecht eindhoven groningen tilburg almere breda nijmegen haarlem maastricht "
    "arnhem zwolle leiden dordrecht hague haag gravenhage drenthe flevoland friesland fryslan gelderland "
    "limburg brabant overijssel zeeland holland "
    # German cities, and the Greek, Latvian and Albanian forms a question uses
    "nederland nederlandse chisinaul berlin hamburg munchen munich koln cologne frankfurt stuttgart dusseldorf daugavpili rigaa λεμεσο λευκωσια "
    "prishtina".split()
)


def fold(s: str) -> str:
    """Lowercase and strip accents (matches the FTS `remove_diacritics` tokenizer)."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


# Question and filler words per language, so 'Hoe hoog is de werkloosheid in Nederland nu?' is reduced to its
# topic. Only words that are never a topic: no 'people', 'children', 'price' (those are topics; see PHRASES).
QUESTION_WORDS: dict[str, str] = {
    "en": "does do did has have there was were be been it this that these those can will you your me my we our "
    "about live lives living born show tell give please",
    "de": "werden wird wurde sind ist gerade aktuell jetzt hoch stark gestiegen heute wieviel wieviele gibt es "
    "ein eine einen im ins",
    "nl": "hoog nu er worden wordt geworden gestegen duurder gemiddelde gemiddeld heeft hebben was waar waarom "
    "wanneer wie wat is zijn dit dat deze",
    "sv": "stigit hur mycket manga vad ar den det ett en har stor stora fods bor finns senaste gick",
    "fi": "kuinka paljon monta montako paljonko mika mitka onko on ovat suuri ja etta nyt viimeisin",
    "et": "tousnud kasvanud kui palju mitu mis mida kas on ja suur praegu viimane kus millal",
    "lv": "cik kads kada kas ir un vai kur kad liels lielais pedejais",
    "no": "hvor mange mye hva er det en et og pa av til for hvem hvilke hvordan stor store har siste fodes bor",
    "sl": "se si koliko kaksna kaksen kaj je so v na za z s ali zadnji kdaj kje kolikšna",
    "is": "hversu margir hvað er hver hvernig mikið í á og síðasta",
    "hr": "se koliko kolika koja koje sto je su tko kako gdje zadnji",
    "el": "ποσοι ποσες ποσα ποσο ποια ποιο ποιος τι ειναι ο η το οι τα την του της στο στη στην σε και τελευταια",
    "mk": "колку колкав кој која кои што е се во на за и последен",
    "ro": "cati cat cum care ce este sunt un o si in la de are au a ultimul ultima",
    "sq": "sa cili cila cilat cfare eshte jane ka nje dhe ne te e i per fundit",
}
QUESTION_WORDS = {**QUESTION_WORDS, **EU_QUESTION_WORDS}
STOPWORDS |= {fold(w) for words in QUESTION_WORDS.values() for w in words.split()}
STOPWORDS |= {fold(w) for names in COUNTRY_FORMS.values() for w in names.split()}
TOPIC_STOPWORDS = frozenset(STOPWORDS)  # filler words and country names only
STOPWORDS |= PLACES


READ_ONLY = {"readOnlyHint": True, "openWorldHint": True}


def safe(fn):
    """Turn known errors into short strings; never leak tracebacks to the model."""

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except UserError as e:
            return f"Error: {e}"
        except Exception as e:  # noqa: BLE001
            log.exception("tool %s failed", fn.__name__)
            return f"Error: internal failure ({type(e).__name__}). Try again or simplify."

    return wrapper


def fmt_value(v: Any) -> str:
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else str(round(v, 6))
    return str(v)


def cell(s: Any) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def clip(s: Any, n: int = 200) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def compact_table(cols: list[str], table: list[list[str]], keep_last: bool = True) -> list[str]:
    """`fixed: col=v; …` for columns constant across rows, then a `|` table of the rest."""
    if not table:
        return []
    last = len(cols) - 1
    keep = [i for i in range(len(cols)) if (keep_last and i == last) or len({t[i] for t in table}) > 1] or [last]
    out = []
    fixed = [f"{cols[i]}={table[0][i]}" for i in range(len(cols)) if i not in keep and table[0][i]]
    if fixed:
        out.append("fixed: " + "; ".join(cell(f) for f in fixed))
    out.append("|".join(cell(cols[i]) for i in keep))
    out += ["|".join(cell(t[i]) for i in keep) for t in table]
    return out


def as_list(v: Any) -> list[str]:
    """Accept 'a', 'a,b' or ['a','b'] from the model."""
    if v is None:
        return []
    items = v if isinstance(v, (list, tuple, set)) else str(v).split(",")
    return [s for s in (str(x).strip() for x in items) if s]


def source_line(url: str, licence: str) -> str:
    """Last line of every data answer, so the model can cite where the numbers come from."""
    return f"source: {url} · licence: {licence}"


EC_LICENCE = "CC BY 4.0, © European Union"  # Commission reuse policy (Decision 2011/833/EU)


# Country names, demonyms and big cities (folded) → Eurostat `geo` code, so find_data can tell the user which
# national source covers the country they named (or that only Eurostat does) and lead with it.
COUNTRY_NAMES: dict[str, str] = {
    **{
        name: code
        for code, names in {
            "AT": "austria austrian autriche osterreich oostenrijk",
            "AL": "albania albanian shqiperia shqiperi albanie albanien",
            "LI": "liechtenstein",
            "BE": "belgium belgian belgique belgie belgien",
            "BG": "bulgaria bulgarian",
            "HR": "croatia croatian hrvatska hrvatske hrvatskoj hrvatsku kroatien croatie croacia croazia kroatie zagreb "
            "zagrebu zagreba rijeka rijeci osijek osijeku zadar zadru dubrovnik dubrovniku",
            "CY": "cyprus cypriot kypros kipros cipro chypre zypern cypern κυπροσ κυπρου κυπρο nicosia lefkosia λευκωσια λεμεσο "
            "limassol lemesos λεμεσοσ larnaca larnaka λαρνακα paphos pafos παφοσ",
            "CZ": "czechia czech",
            "DK": "denmark danish danemark danimarca dinamarca denemarken",
            "EE": "estonia estonian eesti eestis tallinn tallinnas tallinna tartu tartus narva narvas parnu parnus estland estonie",
            "FI": "finland finnish suomi suomessa suomen helsinki helsingissa helsingin espoo espoossa espoon tampere finlande finlandia finnland "
            "tampereella tampereen vantaa vantaalla vantaan oulu oulussa oulun turku turussa turun",
            "FR": "france french francia frankreich frankrijk",
            "DE": "germany german deutschland deutschlands bayern bavaria hessen sachsen thuringen niedersachsen brandenburg berlin hamburg munich munchen cologne koln frankfurt stuttgart dusseldorf allemagne germania alemania duitsland",
            "EL": "greece greek grece grecia griechenland griekenland",
            "HU": "hungary hungarian",
            "IE": "ireland irish irlande irlanda irland ierland",
            "IT": "italy italian italia italie italien",
            "LV": "latvia latvian latvija latvijas riga rigas daugavpils liepaja liepajas jelgava jelgavas jurmala lettland letland lettonie lettonia letonia",
            "LT": "lithuania lithuanian",
            "LU": "luxembourg",
            "MT": "malta maltese",
            "NL": "netherlands dutch nederland nederlandse holland amsterdam rotterdam utrecht eindhoven groningen tilburg almere breda nijmegen haarlem maastricht niederlande",
            "PL": "poland polish pologne polonia polen",
            "PT": "portugal portuguese",
            "RO": "romania romanian",
            "SK": "slovakia slovak",
            "SI": "slovenia slovenian slovenija sloveniji slovenije slovenijo ljubljana ljubljani ljubljane maribor "
            "mariboru maribora celje celju kranj kranju koper kopru velenje ptuj slowenien slovenie eslovenia",
            "ES": "spain spanish espana espagne spagna spanien spanje",
            "SE": "sweden swedish sverige sveriges stockholm stockholms gothenburg goteborg goteborgs malmo malmos uppsala suede svezia suecia schweden zweden",
            "NO": "norway norwegian norge norges noreg oslo bergen bergens trondheim trondheims stavanger drammen norvege norvegia noruega norwegen "
            "kristiansand tromso tromsø noorwegen",
            "IS": "iceland icelandic islandi islande islanda islandia ijsland reykjavik reykjavikur kopavogur hafnarfjordur "
            "akureyri",
            "MK": "macedonia macedonian makedonija macedoine mazedonien nordmazedonien македонија македонски "
            "македонска skopje скопје bitola битола kumanovo куманово ohrid охрид",
            "MD": "moldova moldovan moldovei moldavie moldau moldawien moldavia chisinau chisinaului chisinaul balti tiraspol",
            "XK": "kosovo kosovar kosova kosove kosoves pristina prishtina prishtine prishtines prizren peja gjakova",
            "CH": "switzerland swiss schweiz schweizer suisse svizzera zurich zurigo genf geneve geneva ginevra basel suiza "
            "basilea bern berne berna lausanne losanna winterthur luzern lucerne lugano zwitserland",
        }.items()
        for name in names.split()
    },
}


for _code, _names in COUNTRY_FORMS.items():  # country names in their own language (langdata.py)
    for _name in _names.split():
        COUNTRY_NAMES.setdefault(fold(_name), _code)


def countries_in(query: str) -> list[str]:
    """Eurostat geo codes of the countries a question names, in order, without repeats."""
    import re

    words = re.findall(r"\w+", fold(query))
    return list(dict.fromkeys(COUNTRY_NAMES[w] for w in words if w in COUNTRY_NAMES))


COUNTRY_FILLER = frozenset("the of republic north".split())  # 'the Netherlands', 'Czech Republic', 'North Macedonia'
UK_NAMES = frozenset({"uk", "gb", "united kingdom", "great britain", "britain", "england", "scotland", "wales"})


def resolve_country(text: str) -> str:
    """The Eurostat geo code ('DE', 'EL', 'EU' ...) of a `country` argument: an ISO2 code in any case ('gr' is
    Greece's 'EL') or a country name in English or its own language. UserError when unknown. The United Kingdom
    is rejected on purpose: it left the EU, Eurostat has no current figures and no national source is connected."""
    raw = fold(text).strip()
    if raw in UK_NAMES:
        raise UnsupportedCountry(
            f"'{text}': the United Kingdom is not covered (it left the EU, so Eurostat has no current UK figures, "
            "and no UK statistics office is connected). Use data.europa.eu: dataeu_search(query)."
        )
    code = {"gr": "el"}.get(raw, raw).upper()
    if code == "EU" or raw == "european union":
        return "EU"
    if code in set(COUNTRY_NAMES.values()):
        return code
    import re

    tokens = [t for t in re.findall(r"\w+", raw) if t not in COUNTRY_FILLER]
    geos = {COUNTRY_NAMES.get(t) for t in tokens}
    if tokens and len(geos) == 1 and None not in geos:
        return geos.pop()  # type: ignore[return-value]
    raise UserError(
        f"Unknown country '{text}'. Use an ISO2 code such as de, at, se, nl, ch, a country name, or 'eu' for EU-wide."
    )


# Languages several countries share, keyed by the country package whose word list detects them: a question
# written in one of them, with no country named, is asked "which country?" first (find_data).
SHARED_LANGUAGE: dict[str, tuple[str, ...]] = {
    "de": ("DE", "AT", "CH", "LI"),
    "ch": ("DE", "AT", "CH", "LI"),
    "se": ("SE", "FI"),
    "md": ("RO", "MD"),
    "cy": ("GR", "CY"),
    "xk": ("AL", "XK"),
    "nl": ("NL", "BE"),
}
_DE_NAMES = {"DE": "Deutschland", "AT": "Österreich", "CH": "Schweiz", "LI": "Liechtenstein", "EU": "EU-Vergleich"}
# package code → Eurostat geo → the country's name in that language (+ "EU"), for the suggested ask_user call
LOCAL_COUNTRY_NAMES: dict[str, dict[str, str]] = {
    "de": _DE_NAMES,
    "ch": _DE_NAMES,
    "se": {"SE": "Sverige", "FI": "Finland", "EU": "EU-jämförelse"},
    "md": {"RO": "România", "MD": "Republica Moldova", "EU": "Comparație UE"},
    "cy": {"GR": "Ελλάδα", "CY": "Κύπρος", "EU": "Σύγκριση ΕΕ"},
    "xk": {"AL": "Shqipëria", "XK": "Kosova", "EU": "Krahasim BE"},
    "nl": {"NL": "Nederland", "BE": "België", "EU": "EU-vergelijking"},
}
# package code → (ISO 639-1 language, country question, period question, period options)
ASK_WORDS: dict[str, tuple[str, str, str, tuple[str, str, str]]] = {
    "de": ("de", "Für welches Land?", "Welcher Zeitraum?", ("aktuell", "letzte 5 Jahre", "letzte 10 Jahre")),
    "se": ("sv", "För vilket land?", "Vilken period?", ("senaste", "senaste 5 åren", "senaste 10 åren")),
    "md": ("ro", "Pentru ce țară?", "Ce perioadă?", ("cea mai recentă", "ultimii 5 ani", "ultimii 10 ani")),
    "cy": ("el", "Για ποια χώρα;", "Ποια περίοδος;", ("τελευταία", "τελευταία 5 έτη", "τελευταία 10 έτη")),
    "xk": ("sq", "Për cilin vend?", "Cili periudhë?", ("më e fundit", "5 vitet e fundit", "10 vitet e fundit")),
    "nl": ("nl", "Voor welk land?", "Welke periode?", ("laatste", "laatste 5 jaar", "laatste 10 jaar")),
}
ASK_WORDS["ch"] = ASK_WORDS["de"]


def template_text(s: object) -> str:
    """Text inside a single-quoted template expression: no quote, `{{`/`}}`, backslash or line break of its own."""
    t = str(s).replace("'", "’").replace("{{", "{ {").replace("}}", "} }")
    return t.replace("\\", "＼").replace("\r", " ").replace("\n", " ")
