# MENDELU Graph Studio

Webová aplikace pro generování, vizualizaci, krokové řešení a automatické hodnocení úloh z předmětu **Teorie grafů** (PEF MENDELU). Aplikace podporuje oficiální formát `.tg`, deterministické generování zadání pomocí `seed`, interaktivní editor grafu na SVG plátně, 8 výukových algoritmů a hodnotič studentských odpovědí (Grader v2) respektující nejednoznačnost optimálních řešení.

---

## Rychlé spuštění přes Docker (doporučeno)

### 1. První spuštění (sestavení obrazu)
V adresáři aplikace spusťte:

```bash
docker compose up --build
```

Po spuštění otevřete v prohlížeči:
- **Aplikace:** [http://localhost:8000](http://localhost:8000)
- **Swagger / OpenAPI dokumentace:** [http://localhost:8000/docs](http://localhost:8000/docs)

### 2. Offline / opakované spuštění (bez přístupu k internetu)
Jakmile byl obraz jednou sestaven, lze aplikaci kdykoli spustit bez stahování závislostí:

```bash
docker compose up
```

Pro spuštění na pozadí přidejte `-d` (`docker compose up -d`), pro zastavení `docker compose down`. Databáze grafů se ukládá do lokálního adresáře `./data/studio.db` a zůstává zachována i po restartu kontejneru.

---

## Lokální spuštění pomocí Pythonu (bez Dockeru)

Vyžaduje **Python 3.9+**.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Poté otevřete [http://127.0.0.1:8000](http://127.0.0.1:8000).

---

## Spuštění automatických testů

```bash
pytest -v
```

Testy automaticky používají dočasnou SQLite databázi (`GRAPH_STUDIO_DB`), takže nijak neovlivňují produkční data v `./data/studio.db`.

---

## Přehled architektury

Aplikace využívá lehký a snadno udržitelný technologický stack (**FastAPI + NetworkX + SQLite + Vanilla JS/SVG**, bez těžkých knihoven typu matplotlib/pandas/numpy):

```text
.
├── backend/
│   ├── main.py          # REST API (FastAPI) a servírování frontendu
│   ├── models.py        # Pydantic v2 datové modely a validace konfigurace
│   ├── tg_codec.py      # Parser/serializátor MENDELU formátu .tg + výpočet rozložení
│   ├── generator.py     # Deterministický generátor grafů a 6 výukových šablon (presetů)
│   ├── algorithms.py    # Vlastnosti grafů (vč. Kirchhoffovy věty) + 8 krokových algoritmů
│   ├── grader.py        # Grader v2 – vlastnostní hodnocení MST, nejkratší cesty a topologického řazení
│   ├── storage.py       # SQLite persistence (WAL režim, vyhledávání a filtrování)
│   └── exporter.py      # Export do .tg, ZIP balíčku, UIS/Excel CSV (UTF-8 BOM) a JSON
├── frontend/
│   ├── index.html       # Jednostránkové uživatelské rozhraní
│   ├── css/styles.css   # Stylování a tiskový režim zadání
│   └── js/
│       ├── api.js       # Komunikace s REST API
│       ├── canvas.js    # Interaktivní SVG plátno (drag&drop, editace, animace kroků)
│       └── exam.js      # Ovládání knihovny, algoritmů, hodnocení a exportů
├── samples/             # Oficiální ukázkové soubory MENDELU (.tg)
├── tests/               # Komplexní Pytest testovací sada (unit + API integrace)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── pytest.ini
```

### Podporované algoritmy
1. **Dijkstrův algoritmus** (nejkratší cesta s nezápornými vahami)
2. **Bellman–Fordův algoritmus** (nejkratší cesta se zápornými hranami + detekce záporného cyklu)
3. **Kruskalův algoritmus** (minimální kostra / les)
4. **Primův algoritmus** (minimální kostra z vybraného uzlu)
5. **Topologické řazení** (Kahnův algoritmus pro DAG)
6. **Maximální tok** (Edmonds–Karp + minimální řez)
7. **Mosty a artikulace** (Tarjanův algoritmus)
8. **Test bipartitnosti** (BFS 2-obarvení + detekce lichého cyklu)
