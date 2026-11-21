"""
sample_library.py — Katalog 20 oficiálních vzorových grafů (.tg) ze cvičení PEF MENDELU.
"""

import os
from typing import Dict, List, Optional

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_graphs")

SAMPLE_CATALOG: List[Dict[str, str]] = [
    {
        "id": "01",
        "filename": "01.tg",
        "title": "Graf 01 — Orientovaný ohodnocený (prokládaný zápis, operátor <)",
        "exercise": "Cvičení 1 & 2",
        "topics": "Vlastnosti, charakteristiky uzlů, matice, nejkratší cesty",
        "recommended_scenario": "properties_and_matrices",
    },
    {
        "id": "02",
        "filename": "02.tg",
        "title": "Graf 02 — Neorientovaný ohodnocený (11 uzlů)",
        "exercise": "Cvičení 1–3",
        "topics": "Kostra grafu (Kruskal, Jarník–Prim, Borůvka), max. kostra, počet koster",
        "recommended_scenario": "kruskal",
    },
    {
        "id": "03",
        "filename": "03.tg",
        "title": "Graf 03 — Orientovaný graf se smyčkami (D→D, F→F)",
        "exercise": "Cvičení 1 & 2",
        "topics": "Rozdíl prostý vs. jednoduchý graf, matice sousednosti a incidence",
        "recommended_scenario": "properties_and_matrices",
    },
    {
        "id": "04",
        "filename": "04.tg",
        "title": "Graf 04 — Neohodnocený multigraf s násobnou hranou (B→C)",
        "exercise": "Cvičení 1 & 2",
        "topics": "Multigraf (není prostý), charakteristiky uzlů, matice incidence",
        "recommended_scenario": "properties_and_matrices",
    },
    {
        "id": "05",
        "filename": "05.tg",
        "title": "Graf 05 — Neorientovaný ohodnocený (prokládaný zápis)",
        "exercise": "Cvičení 1–3",
        "topics": "Minimální a maximální kostra, Laplaceova matice a počet koster",
        "recommended_scenario": "prim",
    },
    {
        "id": "06",
        "filename": "06.tg",
        "title": "Graf 06 — Orientovaný ohodnocený (5 uzlů)",
        "exercise": "Cvičení 1 & 2",
        "topics": "Všechny matice (A, A², A³, incidence, délek, předchůdců)",
        "recommended_scenario": "properties_and_matrices",
    },
    {
        "id": "07",
        "filename": "07.tg",
        "title": "Graf 07 — Orientovaný acyklický graf (DAG, 6 uzlů)",
        "exercise": "Cvičení 2 & 4",
        "topics": "Metoda kritické cesty (CPM), nejdelší cesta, Dijkstra, Floyd–Warshall",
        "recommended_scenario": "cpm",
    },
    {
        "id": "08",
        "filename": "08.tg",
        "title": "Graf 08 — Orientovaný neohodnocený se smyčkou (D→D)",
        "exercise": "Cvičení 1 & 2",
        "topics": "Smyčky, souvislost, izolované uzly, matice sousednosti a incidence",
        "recommended_scenario": "properties_and_matrices",
    },
    {
        "id": "09",
        "filename": "09.tg",
        "title": "Graf 09 — Orientovaný neohodnocený (6 uzlů)",
        "exercise": "Cvičení 2 & 4",
        "topics": "Moorův algoritmus, mocniny matice sousednosti, SCC",
        "recommended_scenario": "toposort",
    },
    {
        "id": "10",
        "filename": "10.tg",
        "title": "Graf 10 — Orientovaný se zápornou hranou",
        "exercise": "Cvičení 4",
        "topics": "Bellman–Fordův algoritmus, Floyd–Warshall, didaktická past",
        "recommended_scenario": "bellman_ford",
    },
    {
        "id": "11",
        "filename": "11.tg",
        "title": "Graf 11 — Orientovaný ohodnocený (11 uzlů, 19 hran)",
        "exercise": "Cvičení 4 & 5",
        "topics": "Dijkstra, Floyd–Warshall, nejširší cesta, maximální tok",
        "recommended_scenario": "dijkstra",
    },
    {
        "id": "12",
        "filename": "12.tg",
        "title": "Graf 12 — Síťový graf projektu (DAG, 9 uzlů)",
        "exercise": "Cvičení 4",
        "topics": "Metoda kritické cesty (CPM), nejdelší cesta, topologické řazení",
        "recommended_scenario": "cpm",
    },
    {
        "id": "13",
        "filename": "13.tg",
        "title": "Graf 13 — Orientovaný se zápornou hranou (6 uzlů)",
        "exercise": "Cvičení 4",
        "topics": "Bellman–Fordův algoritmus, detekce záporných cyklů",
        "recommended_scenario": "bellman_ford",
    },
    {
        "id": "14",
        "filename": "14.tg",
        "title": "Graf 14 — Orientovaný ohodnocený (8 uzlů, 13 hran)",
        "exercise": "Cvičení 4 & 5",
        "topics": "Optimální sledy (Dijkstra, nejširší, nejbezpečnější) a silná souvislost",
        "recommended_scenario": "widest_path",
    },
    {
        "id": "15",
        "filename": "15.tg",
        "title": "Graf 15 — Neorientovaný multigraf s ohodnocením (6 uzlů)",
        "exercise": "Cvičení 3",
        "topics": "Počet koster (Kirchhoff), minimální/maximální kostra, párování",
        "recommended_scenario": "kruskal",
    },
    {
        "id": "16",
        "filename": "16.tg",
        "title": "Graf 16 — Toková síť (8 uzlů, 18 hran)",
        "exercise": "Cvičení 5",
        "topics": "Maximální tok (Edmonds–Karp), zlepšující polocesty, minimální řez",
        "recommended_scenario": "max_flow",
    },
    {
        "id": "17",
        "filename": "17.tg",
        "title": "Graf 17 — Rozsáhlá toková síť (14 uzlů)",
        "exercise": "Cvičení 5",
        "topics": "Maximální tok (Edmonds–Karp) a minimální řez",
        "recommended_scenario": "max_flow",
    },
    {
        "id": "18",
        "filename": "18.tg",
        "title": "Graf 18 — Neorientovaný ohodnocený (9 uzlů, 14 hran)",
        "exercise": "Cvičení 3 & 4",
        "topics": "Kruskal, Jarník–Prim, Borůvka, nejširší cesta, čínský pošťák",
        "recommended_scenario": "prim",
    },
    {
        "id": "19",
        "filename": "19.tg",
        "title": "Graf 19 — Rozsáhlý neorientovaný ohodnocený (13 uzlů)",
        "exercise": "Cvičení 3 & 4",
        "topics": "Minimální a maximální kostra, nejkratší a nejširší cesta",
        "recommended_scenario": "kruskal",
    },
    {
        "id": "20",
        "filename": "20.tg",
        "title": "Graf 20 — Úplný graf K₅ (neohodnocený, 5 uzlů, 10 hran)",
        "exercise": "Cvičení 1–3",
        "topics": "Úplný regulární nerovinný graf, Cayleyho vzorec (5³ = 125 koster), barvení",
        "recommended_scenario": "properties_and_matrices",
    },
]


def list_sample_graphs() -> List[Dict[str, str]]:
    """Vrátí seznam všech dostupných vzorových grafů ze cvičení."""
    available = []
    for item in SAMPLE_CATALOG:
        filepath = os.path.join(SAMPLES_DIR, item["filename"])
        if os.path.exists(filepath):
            available.append(dict(item))
    return available


def get_sample_meta(sample_id: str) -> Optional[Dict[str, str]]:
    """Vrátí metadata vzorového grafu dle ID ('01'..'20')."""
    clean_id = sample_id.strip().replace(".tg", "").zfill(2)
    for item in SAMPLE_CATALOG:
        if item["id"] == clean_id:
            return dict(item)
    return None


def load_sample_tg(sample_id: str) -> str:
    """Načte textový obsah vzorového .tg souboru."""
    meta = get_sample_meta(sample_id)
    if not meta:
        raise ValueError(f"Vzorový graf '{sample_id}' neexistuje.")
    filepath = os.path.join(SAMPLES_DIR, meta["filename"])
    if not os.path.exists(filepath):
        raise ValueError(f"Soubor {meta['filename']} nebyl nalezen.")
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()
