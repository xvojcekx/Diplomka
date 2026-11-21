# Webová aplikace pro generování úloh z teorie grafů

**Diplomová práce — PEF MENDELU v Brně**  
**Autor:** Bc. Vojtěch Střílka  
**Vedoucí práce:** Ing. Pavel Haluza, Ph.D.

---

## 1. K čemu aplikace slouží

Tato webová aplikace slouží k **automatizovanému generování, analýze, interaktivní vizualizaci, přípravě tiskových písemek se slovním zadáním, tvorbě podkladů pro přednáškové prezentace a exportu grafových úloh** pro výuku předmětu *Teorie grafů* na Provozně ekonomické fakultě Mendelovy univerzity v Brně (PEF MENDELU).

Řeší klíčový problém přípravy testových, cvičebních i přednáškových materiálů: vyučující nemusí ručně vymýšlet grafy, kreslit jejich obrázky do slajdů či písemek, vymýšlet kontextová slovní zadání a ručně přepočítávat mezivýsledky pro každou variantu testu. Aplikace na základě zvolených parametrů nebo didaktických předvoleb vygeneruje požadovaný počet unikátních grafů, automaticky pro ně vypočítá správná řešení referenčních algoritmů, sestaví tiskový pracovní list písemky, umožní jedním kliknutím stáhnout přehledné PNG obrázky či snímky kroků algoritmů do prezentací a připraví podklady pro přímý import do **Univerzitního informačního systému (UIS MENDELU)**.

---

## 2. Přehled funkcionalit

### Výuka — demo, didaktické předvolby a knihovna 20 cvičných grafů (`app/scenarios.py`, `app/sample_library.py`, `/teaching`, `/exam/{id}`)
* **Didaktické předvolby na jedno kliknutí (`/teaching`):** Rychlé vygenerování grafu se zaručenými pedagogickými vlastnostmi pro **11 typových úloh pokrývajících všech 5 cvičení předmětu**:
  1. **Vlastnosti grafu, charakteristiky uzlu X a matice (Cvičení 1–2)** — 10 základních vlastností, $U^+, U^-, U, H^+, H^-, H, d^+, d^-, d$, matice sousednosti a incidence.
  2. **Nejkratší cesta (Dijkstrův algoritmus)** — logistický rozvoz zásilek mezi městy.
  3. **Trasa s povinnou mezizastávkou (prostá cesta)** — nalezení nejkratší prosté cesty $S \to M \to T$ (bez opakování vrcholů i hran) s automatickým výběrem mezizastávky mimo přímou nejkratší cestu a vyčíslením časového zdržení.
  4. **Minimální kostra sítě (Kruskalův algoritmus)** — návrh páteřní optické sítě s volitelnou garancí unikátních vah hran (zaručeně jednoznačná kostra).
  5. **Jarníkův–Primův–Dijkstrův algoritmus, maximální kostra a počet koster (Cvičení 3)** — růst kostry ze zadaného uzlu, nejtěžší kostra a Kirchhoffova věta nad Laplaceovou maticí.
  6. **Záporné ohodnocení hran (Bellmanův-Fordův algoritmus)** — finanční arbitráž s alespoň jednou zápornou hranou bez záporného cyklu.
  7. **Nejširší cesta (Max-Min / Bottleneck — Cvičení 4)** — přenosová kapacita datové sítě (maximalizace úzkého hrdla).
  8. **Metoda kritické cesty — CPM (Cvičení 4)** — časová analýza síťového grafu projektu (chod vpřed $T_i^m$, chod vzad $T_i^p$, kritická cesta, rezervy $R_{ij}^c, R_{ij}^v, R_{ij}^n$).
  9. **Harmonogram projektu (Topologické řazení DAG)** — projektové řízení s výpočtem vstupních stupňů $\deg^-(v)$ pro Kahnův algoritmus.
  10. **Přepravní kapacita potrubní sítě (Edmonds–Karp Max-Flow / Min-Cut — Cvičení 5)** — včetně kompletní tabulky všech zlepšujících polocest, rezerv $\delta$ a minimálního řezu $(S, T)$.
  11. **Zranitelnost sítě (Mosty a artikulace)** — kritická infrastruktura se zaručeným mostem a artikulačními body včetně automatického návrhu záložní linky.
* **Vestavěná knihovna 20 oficiálních vzorových grafů ze cvičení PEF MENDELU (`01.tg`–`20.tg`, `/import-sample/{id}`):** Okamžité načtení a analýza libovolného z 20 testových `.tg` souborů ze cvičení včetně automatického rozpoznání orientovanosti, smyček, násobných hran a záporných vah.
* **Tiskové pracovní listy písemek (`/exam/{id}`):**
  * **Režim pro studenta:** Záhlaví písemky (jméno, skupina, datum, ID varianty, seed), kontextové slovní zadání, obrázek grafu se sjednoceným označením uzlů `A (0), B (1)...`, otázky, **předtištěná tabulka pro ruční výpočet** (dle typu algoritmu) a linkovaný prostor pro zápis postupu.
  * **Autorské řešení pro vyučujícího:** Přepnutí jedním tlačítkem zobrazí kompletní vyřešenou tabulku vzdáleností $d(v)$ a předchůdců $p(v)$, rozhodovací tabulku všech hran u Kruskala (*Zařazena / Zamítnuta — tvoří cyklus*), stupně uzlů či toky na hranách.
  * **Interaktivní přepočet nad existujícím grafem:** Vyučující může přímo v záhlaví písemky změnit typ scénáře nebo přepnout výchozí uzel (*Start*), *Mezizastávku* a *Cíl*, případně jedním klikem vygenerovat novou náhodnou variantu.

### Konfigurovatelný generátor grafů (`app/generator.py`, `/generate`)
* **Dávkové generování (Batching):** Možnost vygenerovat 1 až 50 grafů najednou.
* **Dva režimy zadávání:** Přesný počet uzlů/hran nebo náhodný interval `[min, max]`.
* **Strukturální a didaktické vlastnosti:**
  * Orientované (`DiGraph`) i neorientované (`Graph`) grafy.
  * Ohodnocené hrany s nastavitelným rozsahem vah `[weight_min, weight_max]` i neohodnocené grafy.
  * Zaručeně souvislé grafy — u orientovaných grafů generátor konstruuje dopřednou orientovanou kostru (arborescenci) z uzlu `A (0)` do všech ostatních uzlů, aby byla vždy zaručena dosažitelnost cílového uzlu.
  * Acyklické grafy — orientované acyklické grafy (**DAG**) a neorientované **stromy**.
  * **Bipartitní** grafy.
  * **Didaktické přepínače:** *Unikátní váhy hran* (`unique_weights`), *Záporná hrana bez záporného cyklu* (`allow_negative_edge`), *Garantovaný most a artikulace* (`force_bridge`).
* **Štítkování a organizace (`tag`):** Každému grafu či dávce lze přiřadit vlastní štítek (např. `Cvičení 3`, `Písemka A`) a podle něj grafy filtrovat i hromadně exportovat.
* **Reprodukovatelnost:** Podpora `seed` parametru (stejný seed vygeneruje identický graf).

### Výpočetní jádro a kompletní pokrytí sylabu TGR (`app/solver.py`, `app/course_algorithms.py`)
* **Cvičení 1 (TGR01) — 10 vlastností grafu a charakteristiky všech uzlů:** Ohodnocený, orientovaný, souvislý (slabě/silně), prostý (bez multihran), jednoduchý (prostý bez smyček), rovinný (`check_planarity`), konečný, úplný, regulární, bipartitní, acyklický/strom, eulerovský, klikovost $\omega(G)$, číslo nezávislosti $\alpha(G)$ + tabulka $U^+(x), U^-(x), U(x), H^+(x), H^-(x), H(x), d^+(x), d^-(x), d(x)$.
* **Cvičení 2 (TGR02) — Všech 9 maticových a seznamových reprezentací:** Matice sousednosti $A_G$, znaménková matice, mocniny $A_G^2$ a $A_G^3$ (počty sledů délky 2 a 3), matice incidence ($|U|\times|H|$), matice délek $D^{(0)}$ a nejkratších vzdáleností $D^{(n)}$, matice předchůdců $P$, Laplaceova matice $L_G$, tabulka incidentních hran, seznam sousedů a seznam hran.
* **Cvičení 3 (TGR03–TGR04) — Stromy a kostry:** Přesný **počet koster grafu** pomocí determinantu kofaktoru Laplaceovy matice (Kirchhoffova věta / Bareissův algoritmus + Cayleyho vzorec), minimální kostra třemi algoritmy (**Kruskal**, **Jarník–Prim–Dijkstra**, **Borůvka–Sollin**), **maximální kostra** a průchody stromem (`level-order`, `pre-order`, `in-order`, `post-order`).
* **Cvičení 4 (TGR05) — Optimální sledy a Metoda kritické cesty (CPM):** **Moorův**, **Dijkstrův**, **Bellmanův–Fordův**, **Floydův–Warshallův**, **nejdelší cesta v DAG**, **nejširší cesta (Max-Min)**, **nejbezpečnější cesta (Max-Product)** a kompletní **Metoda kritické cesty (CPM)** ($T_i^m, T_i^p$, kritická cesta, rezervy $R_{ij}^c, R_{ij}^v, R_{ij}^n$).
* **Cvičení 5 & Přednášky 6–9 (TGR06–TGR09):** **Edmondsův–Karpův algoritmus** (maximální tok, seznam všech zlepšujících polocest včetně zpětných hran `−` a rezerv $\delta$, minimální řez), **Eulerovský tah/kružnice** & **Problém čínského pošťáka**, **Hamiltonovská cesta/kružnice** & **Problém obchodního cestujícího (TSP — Held–Karp + heuristika nejbližšího souseda)**, **Párování a pokrytí** (největší párování $\nu(G)$, minimální uzlové pokrytí dle Königovy věty, přiřazovací problém), **Uzlové barvení $\chi(G)$ i Hranové barvení $\chi_H(G)$** a **Komponenty souvislosti (SCC), mosty a artikulace**.
* **Krokování algoritmů pro výuku (10 algoritmů):** **BFS**, **DFS**, **Dijkstrův**, **Bellmanův–Fordův**, **Nejširší cesta**, **Kruskalův**, **Jarníkův–Primův–Dijkstrův**, **Borůvkův**, **Metoda kritické cesty (CPM)** a **Edmondsův–Karpův algoritmus**.

### Automatický validátor studentských řešení — Grader v2 (`app/grader.py`)
* Řeší klíčový didaktický problém **víceznačných úloh**, kde má jeden graf více různých, ale stejně správných řešení:
  * **Validace minimální kostry (MST):** Uzná libovolnou podmnožinu hran (např. `h1, h3, h5` nebo `u0-u1, u1-u2`), která je souvislá, bez cyklů a dosahuje minimální možné váhy.
  * **Validace nejkratší cesty:** Uzná libovolnou platnou cestu ze zdroje do cíle, jejíž součet vah se rovná optimální nejkratší vzdálenosti.
  * **Validace topologického uspořádání:** Ověří, že pro každou orientovanou hranu $(u, v)$ se uzel $u$ nachází v odpovědi studenta před uzlem $v$.
* Při neočekávaném nebo nečitelném formátu odpovědi automaticky nastaví příznak `manual_review: True` pro upozornění vyučujícího.

### Vizualizace a grafický editor (`app/static/js/graph_visualizer.js`)
* **Sjednocené duální popisky uzlů (`A (0)`, `B (1)`, …):** Ve statickém PNG, interaktivním Pyvis modelu i v SVG krokovacím plátně jsou uzly označeny současně písmenem i číselným indexem.
* **Interaktivní pohled (Pyvis):** Dynamický fyzikální model (zoom, drag & drop uzlů).
* **Statický SVG editor (pro písemky i přednáškové prezentace):** Umožňuje vyučujícímu ručně doladit pozice uzlů myší, trvale uložit souřadnice do databáze a přegenerovat čistý **PNG obrázek** pro tisk písemky, vložení do slajdů prezentace nebo studijních opor.
* **Interaktivní přehrávač algoritmů (`/visualize/{id}`):** Krokování průchodu grafem (Play/Pause, Další/Předchozí krok, volba rychlosti animace, barevné zvýraznění právě zkoumaných, přijatých a zamítnutých hran, sjednocený log kroků `A (0) → B (1)` a přímé tlačítko pro uložení rozložení do PNG) — vhodné jak pro živou demonstraci na projektoru, tak pro pořízení výukových snímků (screenshotů) jednotlivých fází algoritmu do prezentací.

### Obousměrná podpora formátu `.tg` a exporty pro UIS (`app/exporter.py`)
* **Export do `.tg` (formát používaný v předmětu Teorie grafů na PEF MENDELU):**
  * Zápis uzlů (`u A; u B; ...`) a hran (`h A > B 4 :h1;`).
  * Možnost stáhnout `.tg` soubor pro jednotlivý graf, zkopírovat jeho definici jedním kliknutím do schránky nebo stáhnout hromadný **ZIP archiv** vygenerovaných grafů (včetně filtrování podle štítku `tag`).
* **Import existujícího `.tg` zadání (`POST /import-tg`):**
  * Vyučující může vložit existující `.tg` předpis a aplikace z něj automaticky sestaví graf, vykreslí jej, spočítá všechny vlastnosti i algoritmy a umožní z něj vygenerovat i tiskovou písemku (`/exam/{id}`).
* **Export výsledků do CSV a JSON:** Tabulkový přehled vygenerovaných otázek a správných odpovědí.

### Databázová persistence v SQLite (`app/database.py`)
* Implementován návrhový vzor **DAO (Data Access Object)** nad vestavěnou databází **SQLite** v režimu WAL (`Write-Ahead Logging`) s automatickou migrací schématu při startu.
* Relační tabulky:
  * `graphs` — metadata grafu, konfigurace, vlastnosti, výsledky algoritmů a uživatelský štítek (`tag`).
  * `graph_edges` — normalizované hrany grafu umožňující rychlou rekonstrukci objektu `networkx.Graph`.
  * `graph_positions` — uložené $(x, y)$ souřadnice uzlů z grafického editoru.

### Automatizované testy a CI/CD (`tests/`, `.github/workflows/tests.yml`)
* Sada **86 automatizovaných testů** postavených na frameworku **Pytest** (unit testy algoritmů a validátoru v `test_solver.py`, kompletní testy pokrytí kurzu a všech 20 reálných `.tg` souborů ze cvičení v `test_course_coverage.py`, testy generátoru a didaktických voleb v `test_generator.py`, integrační testy REST API, výukových předvoleb a písemek v `test_api.py` a nezávislé matematické ověření v `test_independent_verification.py`).
* Testy běží nad izolovanou testovací databází (`TESTING=1`), takže neovlivňují produkční data.
* Součástí repozitáře je **GitHub Actions CI/CD pipeline**, která spouští testy při každém `push` nebo `pull_request`.

---

## 3. Architektura a struktura projektu

```text
.
├── app/
│   ├── main.py                  # Vstupní bod FastAPI aplikace, routování a controller logika
│   ├── database.py              # DAO vrstva pro SQLite (graphs, graph_edges, graph_positions)
│   ├── generator.py             # Generátor grafů a didaktických garancí nad knihovnou NetworkX
│   ├── solver.py                # Výpočet vlastností grafu, algoritmy a krokování pro vizualizér
│   ├── scenarios.py             # Generátor slovních zadání, předtištěných tabulek a klíčů písemek
│   ├── grader.py                # Automatický validátor studentských odpovědí (Grader v2)
│   ├── exporter.py              # Export do .tg, CSV, JSON a parser vstupního .tg formátu
│   ├── models.py                # Pydantic schémata pro validaci vstupů a konfigurace
│   ├── templates/               # Jinja2 HTML šablony (Bootstrap 5)
│   │   ├── base.html            # Hlavní layout a navigace
│   │   ├── index.html           # Domovská stránka
│   │   ├── teaching.html        # Výuka — demo (didaktické předvolby na jedno kliknutí)
│   │   ├── exam.html            # Tiskový pracovní list písemky (verze pro studenta i učitele)
│   │   ├── generate.html        # Formulář ručního generátoru + import .tg zadání
│   │   ├── result.html          # Detail grafu, výsledky algoritmů, matice sousednosti, .tg kód
│   │   ├── export.html          # Přehled všech zadání, filtrování podle štítků a hromadný export
│   │   ├── visualize.html       # Interaktivní přehrávač kroků algoritmů a editor pozic
│   │   └── documentation.html   # Teoretická dokumentace algoritmů v aplikaci
│   └── static/
│       ├── css/style.css        # Vlastní styly
│       ├── js/graph_visualizer.js # SVG editor a animace průchodu algoritmů
│       └── graphs/              # Vygenerované PNG a HTML soubory (gitignored)
├── tests/                       # Automatizované testy (Pytest — 68 testů)
│   ├── conftest.py              # Nastavení testovacího prostředí (TESTING=1)
│   ├── test_solver.py           # Unit testy grafových algoritmů a validátoru
│   ├── test_generator.py        # Unit testy generátoru grafů a didaktických voleb
│   ├── test_api.py              # Integrační testy FastAPI endpointů, výuky a písemek
│   └── test_independent_verification.py  # Nezávislé ověření algoritmů hrubou silou a vlastní implementací
├── docs/                        # Dokumentace architektury a podklady pro text diplomové práce
├── .github/workflows/tests.yml  # GitHub Actions CI pipeline
├── Dockerfile                   # Definice kontejneru aplikace
├── docker-compose.yml           # Orchestrace kontejneru a persistentních volumes
├── requirements.txt             # Python závislosti
└── pytest.ini                   # Konfigurace Pytestu
```

---

## 4. Jak aplikaci spustit

### Varianta A: Pomocí Dockeru (Doporučeno)

```bash
docker compose up --build -d
```

Aplikace poběží na adrese **http://localhost:8000**.  
Vygenerované obrázky a SQLite databáze jsou namapovány do lokálních složek `app/static/graphs` a `app/data`, takže data zůstanou zachována i po vypnutí kontejneru.

### Varianta B: Lokální spuštění (Python 3.9+)

1. Vytvořte a aktivujte virtuální prostředí:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
2. Nainstalujte závislosti:
   ```bash
   pip install -r requirements.txt
   ```
3. Spusťte server (z kořenového adresáře nebo ze složky `app/`):
   ```bash
   cd app && uvicorn main:app --reload --port 8000
   ```
4. Otevřete v prohlížeči **http://localhost:8000**.

---

## 5. Spuštění automatizovaných testů

```bash
source venv/bin/activate
TESTING=1 pytest tests/ -v
```
