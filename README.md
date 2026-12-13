# MENDELU Graph Studio

Webová aplikace pro generování, interaktivní vizualizaci, krokování algoritmů, maticovou analýzu a přípravu tiskových písemek z předmětu **Teorie grafů** (PEF MENDELU v Brně).

Aplikace plně podporuje obousměrný formát `.tg` (včetně 20 oficiálních vzorových grafů ze cvičení, binárních stromů `u *;` a multigrafů se smyčkami), deterministické generování zadání pomocí `seed`, živou editaci grafu na vektorovém SVG plátně, **14 algoritmů** s krokováním, **Inspektor uzlu a 10 typů matic**, operace nad **BST**, tiskové A4 písemky se **Skupinami (`A, B, C…`)** a validátor víceznačných odpovědí (Grader v2).

---

## Rychlé spuštění přes Docker (doporučeno)

### 1. První spuštění (sestavení obrazu)
```bash
docker compose up --build
```
Po spuštění otevřete v prohlížeči:
- **Aplikace:** http://localhost:8000
- **OpenAPI dokumentace:** http://localhost:8000/docs

### 2. Opakované / offline spuštění (bez přístupu k internetu)
```bash
docker compose up
```
Pro běh na pozadí přidejte `-d` (`docker compose up -d`), pro zastavení `docker compose down`. Lokální SQLite databáze se ukládá do `./data/studio.db`.

---

## Lokální spuštění pomocí Pythonu (bez Dockeru)

Vyžaduje **Python 3.9+**.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## Spuštění automatizovaných testů (111 testů)

```bash
pip install -r requirements-dev.txt
pytest -v
```
Testy automaticky používají izolovanou dočasnou SQLite databázi (`GRAPH_STUDIO_DB`), takže nijak neovlivňují data v `./data/studio.db`.

---

## Architektura a struktura projektu

Runtime aplikace vyžaduje pouze **4 Python knihovny** (`fastapi`, `uvicorn`, `networkx`, `pydantic`) — bez těžkých závislostí typu `matplotlib`, `pyvis`, `pandas` nebo `numpy`.

```text
.
├── backend/
│   ├── main.py          # REST API (FastAPI) a servírování SPA frontendu
│   ├── models.py        # Pydantic v2 datové modely a validace konfigurace
│   ├── tg_codec.py      # Obousměrný parser/serializátor .tg + 5 čistě Python layoutů
│   ├── generator.py     # Deterministický generátor grafů (až 60 uzlů) a 7 šablon
│   ├── algorithms.py    # 10 vlastností MENDELU, Inspektor uzlu, 10 matic, BST a 14 algoritmů
│   ├── grader.py        # Grader v2 – validace víceznačných řešení (MST, cesty, DAG)
│   ├── storage.py       # SQLite persistence (WAL režim, štítky a vyhledávání)
│   └── exporter.py      # Exporty: .tg, _analyza.txt, ZIP matic v CSV, balíčky skupin písemek
├── frontend/
│   ├── index.html       # 100% offline jednostránkové rozhraní (PEF MENDELU modrá/bílá/černá)
│   ├── css/styles.css   # Stylování aplikace a @media print pro A4 písemky
│   └── js/
│       ├── api.js       # Klient REST API a stahování souborů
│       ├── canvas.js    # Interaktivní SVG plátno (drag&drop, živá editace, 3× PNG & SVG export)
│       ├── exam.js      # Generátor A4 písemek, skupin (A, B, C…) a autorských klíčů
│       └── app.js       # Řízení stavů Studia, Inspektora, Matic, Písemky a Knihovny
├── samples/             # 20 oficiálních souborů 01.tg–20.tg + strom u *; + multigraf se smyčkami
├── tests/               # 111 Pytest unit a integračních testů
├── Dockerfile
├── docker-compose.yml
├── requirements.txt     # 4 runtime závislosti pro produkční Docker obraz
├── requirements-dev.txt # Rozšíření o pytest a httpx pro vývoj a testování
└── pytest.ini
```
