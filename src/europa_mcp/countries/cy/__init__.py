"""Cyprus: Statistical Service of Cyprus (CYSTAT), through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import load_hints

CODE = "cy"
NAME = "Cyprus"
HINTS = load_hints(__name__)

# English → Greek statistics terms. The tables have English titles, so these let Greek questions find them
# (find_data and stats_search apply them in both directions; the search folds accents and final sigma).
# Single words only.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("πληθυσμός", "πληθυσμού", "πληθυσμό", "κάτοικοι", "κατοίκων"),
    "inhabitants": ("κάτοικοι", "κατοίκων"),
    "births": ("γεννήσεις", "γεννήσεων", "γεννητικότητα"),
    "deaths": ("θάνατοι", "θανάτων", "θνησιμότητα"),
    "marriages": ("γάμοι", "γάμων"),
    "divorces": ("διαζύγια", "διαζυγίων"),
    "migration": ("μετανάστευση", "μετανάστευσης"),
    "immigration": ("εισερχόμενοι",),
    "households": ("νοικοκυριά", "νοικοκυριών"),
    "income": ("εισόδημα", "εισοδήματα", "εισοδήματος"),
    "wages": ("μισθοί", "μισθών", "μισθός", "απολαβές", "αποδοχές"),
    "salaries": ("μισθοί", "μισθών", "μισθός"),
    "earnings": ("αποδοχές", "αποδοχών", "απολαβές", "μισθοί", "μισθών", "μισθός"),
    "employment": ("απασχόληση", "απασχόλησης"),
    "unemployment": ("ανεργία", "ανεργίας", "άνεργοι", "ανέργων"),
    "rate": ("ποσοστό", "ποσοστά", "ποσοστού"),
    "labour": ("εργατικό", "εργασίας"),
    "poverty": ("φτώχεια", "φτώχειας"),
    "housing": ("στέγαση", "στέγασης"),
    "dwellings": ("κατοικίες", "κατοικιών"),
    "house": ("κατοικία", "κατοικίας", "κατοικιών", "σπίτια", "σπιτιών"),
    "prices": ("τιμές", "τιμών"),
    "inflation": ("πληθωρισμός", "πληθωρισμού", "πληθωρισμό"),
    "consumer": ("καταναλωτή", "καταναλωτικές"),
    "energy": ("ενέργεια", "ενέργειας"),
    "electricity": ("ηλεκτρισμός", "ηλεκτρισμού", "ηλεκτρική"),
    "emissions": ("εκπομπές", "εκπομπών"),
    "environment": ("περιβάλλον", "περιβάλλοντος"),
    "waste": ("απόβλητα", "αποβλήτων"),
    "education": ("εκπαίδευση", "εκπαίδευσης"),
    "students": ("φοιτητές", "φοιτητών", "μαθητές", "μαθητών"),
    "health": ("υγεία", "υγείας"),
    "crime": ("εγκληματικότητα", "εγκλήματα", "εγκλημάτων"),
    "road": ("οδικά", "οδικές"),
    "accidents": ("ατυχήματα", "ατυχημάτων"),
    "traffic": ("κυκλοφορία",),
    "transport": ("μεταφορές", "μεταφορών"),
    "vehicles": ("οχήματα", "οχημάτων"),
    "cars": ("αυτοκίνητα", "αυτοκινήτων"),
    "tourism": ("τουρισμός", "τουρισμού", "τουρισμό"),
    "tourists": ("τουρίστες", "τουριστών"),
    "arrivals": ("αφίξεις", "αφίξεων"),
    "hotels": ("ξενοδοχεία", "ξενοδοχείων"),
    "trade": ("εμπόριο", "εμπορίου"),
    "exports": ("εξαγωγές", "εξαγωγών"),
    "imports": ("εισαγωγές", "εισαγωγών"),
    "gdp": ("ΑΕΠ",),
    "domestic": ("εγχώριο", "εγχώριου", "ΑΕΠ"),  # titles say "Gross Domestic Product", never "GDP"
    "economy": ("οικονομία", "οικονομίας"),
    "debt": ("χρέος", "χρέους"),
    "deficit": ("έλλειμμα", "ελλείμματος"),
    "companies": ("επιχειρήσεις", "επιχειρήσεων"),
    "agriculture": ("γεωργία", "γεωργίας"),
    "livestock": ("κτηνοτροφία", "κτηνοτροφίας"),
    "construction": ("κατασκευές", "οικοδομές", "οικοδομών"),
    "permits": ("άδειες", "αδειών"),
    "industry": ("βιομηχανία", "βιομηχανίας"),
    "research": ("έρευνα", "έρευνας"),
    "internet": ("διαδίκτυο", "διαδικτύου"),
    "pensions": ("συντάξεις", "συντάξεων"),
    "life": ("ζωής",),
    "expectancy": ("προσδόκιμο",),
    "age": ("ηλικία", "ηλικίες", "ηλικιακή"),
    "women": ("γυναίκες", "γυναικών"),
    "men": ("άνδρες", "ανδρών"),
    "district": ("επαρχία", "επαρχίες", "επαρχιών"),
}


PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("άνθρωποι ζουν",),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"CYSTAT": mapping.build_cystat}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
