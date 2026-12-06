# Podklad ke konzultaci diplomové práce — MENDELU Graph Studio (PEF)

**Téma práce:** Webová aplikace na generování grafů pro potřeby výuky teorie grafů  
**Autor:** Bc. Vojtěch Střílka (`xstrilka@mendelu.cz`)  
**Vedoucí práce:** Ing. Pavel Haluza, Ph.D.  
**Pracoviště:** Ústav informatiky, PEF MENDELU v Brně

---

## 1. Smysl tohoto dokumentu

Připravil jsem funkční, odlehčený prototyp webové aplikace **MENDELU Graph Studio** v modro-bílo-černé vizuální identitě **PEF MENDELU** pro podporu výuky předmětu *Teorie grafů*. Cílem tohoto podkladu je:

1. **Ukázat, co aplikace aktuálně umí** — pokrývá kompletní agendu **Testu 1** (vlastnosti grafu, detail uzlu, extrémy, 10 matic, sledy) i **Testu 2** (14 algoritmů cest, koster, průchodů, sítí a operací nad BST).
2. **Představit technické řešení**, které běží lokálně v Dockeru, 100 % offline a bez složitých závislostí tak, aby spolehlivě fungovalo i za několik let.
3. **Vymezit přesný finální rozsah podle Vašich reálných potřeb**, abychom nestavěli zbytečný „moloch“, ale ergonomický a spolehlivý nástroj, který v každodenní výuce skutečně ušetří čas.

---

## 2. Co aplikace aktuálně umí (Ukázka 3 hlavních ploch)

Celé rozhraní je sjednoceno do **tří přehledných pracovních ploch** (*Studio*, *Písemka A4*, *Knihovna & Export*) bez zbytečného překlikávání:

### 2.1 Interaktivní Graph Studio — tvorba grafů, krokování 14 algoritmů a BST

* **Tvorba a import grafů (levý panel):**
  * **7 didaktických šablon na 1 klik:** *Dijkstra, Minimální kostra (Kruskal/Prim), Bellman–Ford se zápornou hranou, Topologické řazení (DAG), Maximální tok (Edmonds–Karp), Mosty a artikulace, Binární vyhledávací strom (BST)*.
  * **Parametrický generátor:** volba počtu uzlů (až 60), hran, orientovanosti, vah, smyček, násobných hran, reprodukovatelného semínka (`seed`), štítku a **dávkového generování 1–50 grafů**. Navíc tlačítko **Prázdné plátno** pro ruční naklikání libovolného grafu z papíru.
  * **Kompletní obousměrný formát `.tg`:** vestavěná knihovna **všech 20 oficiálních vzorových grafů `01.tg`–`20.tg`** ze cvičení PEF MENDELU + podpora zápisu **binárního stromu pomocí hvězdiček `u *;`** i **multigrafů se smyčkami a paralelními hranami**.
* **Vektorové SVG plátno (střední panel):**
  * Přesun uzlů myší, **5 automatických rozložení** (*Kruh, Síla, Vrstvy/DAG, Bipartitní, Strom*), přímé přidávání/mazání uzlů a hran, **dvojklik na váhu hrany pro okamžitou úpravu**, export do ostrého **3× PNG**, vektorového **SVG**, `.tg` i kompletní textové **Analýzy (`.txt`)**.
  * **Přehrávač kroků algoritmu** (spodní lišta): krokování vpřed/vzad s barevným odlišením zkoumaných, přijatých a zamítnutých hran a českým popisem (vhodné i na projektor).
* **14 algoritmů + BST operace (pravý panel — záložka *Algoritmy*):**
  * *Cesty (Test 2):* Dijkstra, Bellman–Ford, Floyd–Warshall, Nejdelší cesta (DAG), Nejširší cesta (Bottleneck).
  * *Kostry & Průchody (Test 2):* Kruskal, Jarník–Prim, Maximální kostra (MaxST), BFS, DFS.
  * *Sítě & Struktura:* Topologické řazení (Kahn), Maximální tok & minimální řez (Edmonds–Karp), Mosty a artikulace, Bipartitnost.
  * *Binární vyhledávací strom (BST):* ověření platnosti BST, **vložení uzlu (`Insert`)** a **smazání uzlu (`Delete`)** s okamžitým překreslením stromu.

![Hlavní pracovní plocha Studio v designu PEF MENDELU](docs_assets/01_studio.png)

---

### 2.2 Inspektor uzlu `X`, 10 vlastností MENDELU, extrémy a 10 matic (Test 1)

* **Inspektor uzlu `X` (záložka *Inspektor*):** kliknutím na libovolný uzel na plátně (nebo výběrem ze seznamu) se okamžitě zobrazí kompletní charakteristika: předchůdci $U^-(X)$, následníci $U^+(X)$, sousedé $U(X)$, vstupní/výstupní/incidentní hrany $H^-(X), H^+(X), H(X)$, stupně $d^-, d^+, d$, **nejtěžší a nejlehčí hrana uzlu `X`** a dosažitelné uzly.
* **10 základních vlastností grafu podle definic PEF MENDELU:** ohodnocený, orientovaný, souvislost (*Silně / Slabě / Nesouvislý*), přesné rozlišení **Prostý** *(bez násobných hran)* vs. **Jednoduchý** *(bez smyček i násobných hran)*, rovinný, konečný, úplný, regulární (+ stupeň), bipartitní — doplněno o počet smyček, detekci záporných cyklů a přesný **počet koster (Kirchhoffova věta)**.
* **Extrémy, rychlé filtry a sledy délky $k$:** globální maxima/minima stupňů a vah hran, vyhledání všech uzlů s přesným stupněm $k$ / hran s vahou $w$ a výpočet i výpis konkrétních **sledů délky $k$ z uzlu `Start` do `Cíl`**.
* **Všech 10 matic s interaktivním vyhledáváním (záložka *Matice*):** přepínání po jedné matici (*binární $A$, ohodnocená $A_w$, mocnina $A^k$, znaménková, incidence vč. multihran a smyček, přímé délky $D^{(0)}$, přímí předchůdci $P^{(0)}$, vzdálenosti $D$, předchůdci $P$, Laplaceova $L$*) + **dotaz na konkrétní buňku `[Řádek, Sloupec]`**, vyhledávání hodnoty, filtr minimálního počtu sledů (funguje spolehlivě i pro 50uzlové grafy) a export všech matic do **ZIP archivu CSV pro Excel**.
* **Validátor víceznačných odpovědí (záložka *Validátor & .tg*):** automaticky uzná i jinou platnou minimální kostru, jinou optimální nejkratší cestu nebo jiné platné topologické uspořádání.

![Inspektor uzlu E a 10 vlastností grafu podle MENDELU](docs_assets/02_inspektor.png)

---

### 2.3 Písemka (A4 / PDF), Skupiny (`A, B, C…`) a spárované exportní balíčky

* **Konfigurace grafu přímo v Písemce:** v horní liště lze přímo nastavit počet uzlů, hran, orientovanost, ohodnocení, acykličnost, unikátní váhy či záporné hrany a jedním klikem vygenerovat graf pro **Test 1 (vlastnosti, uzel `X` a zvolená matice)** i pro všech **14 algoritmů Testu 2**.
* **Skupiny místo Jména / UČO / Data:** arch A4 je očištěn od zbytečných vyplňovacích řádků; hlavička nese název testu, výrazný štítek **`SKUPINA A`** (tlačítkem **Další skupina →** vznikne obratem stejně obtížná *Skupina B, C…*) a `Seed` pro zpětnou kontrolu.
* **Spárované názvy souborů a balíček skupiny:**
  * Při tisku / uložení do PDF se automaticky předvyplní název souboru `<Test>_Skupina_<X>_ZADANI` nebo `<Test>_Skupina_<X>_KLIC` (ovládací lišty se při tisku skryjí).
  * Tlačítko **Stáhnout balíček (ZIP)** stáhne přehledně spárovaný archiv `<Test>_Skupina_<X>_komplet.zip` obsahující `.tg` soubor, kompletní `_analyza.txt`, `_KLIC_vysledky.json`, `_KLIC_tabulka.csv` i CSV matice.
* **Knihovna & Export:** všechny skupiny a grafy se ukládají do lokální databáze se štítky (např. `Test1 — Skupina A`) pro pozdější návrat, filtrování a hromadný export (`.tg` ZIP, UIS CSV, JSON).

![Tiskový pracovní list písemky A4 se Skupinou A a parametry generování](docs_assets/03_pisemka_a4.png)

---

## 3. Jak je aplikace technicky postavena (odlehčená a dlouhodobě udržitelná)

| Vrstva | Zvolené řešení | Praktický přínos pro vyučujícího |
| :--- | :--- | :--- |
| **Provoz a nasazení** | **Docker Desktop** (`docker compose up`) nebo lokální Python | Běží přímo na počítači učitele (`localhost:8000`). Nevyžaduje veřejný server, účty ani zásah do UIS. |
| **100% Offline chod** | Vlastní lehká webová SPA bez externích CDN a bez JS buildu | Funguje spolehlivě bez internetu (v učebně i po letech bez aktualizací). |
| **Backend a výpočty** | **Python + FastAPI + NetworkX + Pydantic** (pouze **4** runtime knihovny) | Bez těžkých knihoven (`Matplotlib`, `Pyvis`, `Pandas`, `NumPy`). Rychlý start a malý Docker obraz. |
| **Vizualizace a tisk** | **Jednotný vektorový SVG engine** přímo v prohlížeči | Rozložení uzlů upravené myší se 1:1 propíše do 3× PNG pro slajdy i do vektorového PDF písemky. |
| **Ukládání a kvalita** | Vestavěná databáze **SQLite (WAL)** + **111 automatizovaných testů (`pytest`)** | Data v jediném souboru `studio.db`; testy ověřují všech 22 `.tg` souborů, matice, BST, algoritmy i exporty. |

---

## 4. Otázky k vymezení finálního rozsahu (proti zbytečnému „molochu“)

Aplikace nyní pokrývá kompletní okruh **Testu 1** i **Testu 2**. Aby byla výsledná verze co nejčistší a neobsahovala funkce, které ve výuce nevyužijete, prosím o krátkou zpětnou vazbu k těmto bodům:

### A. Rozsah úloh a algoritmů (co případně doplnit vs. vypustit)
* [ ] Stávajících **14 algoritmů + BST + Inspektor Test 1 + 10 matic** plně pokrývá potřeby předmětu.
* [ ] Z chybějících pokročilejších úloh by se v předmětu ještě reálně hodilo doplnit: *(např. Metoda kritické cesty CPM, Borůvkův algoritmus, Eulerovský tah / čínský pošťák, trasa s povinnou mezizastávkou?)*
* [ ] Některou ze stávajících funkcí v praxi nevyužijete a doporučujete ji pro větší přehlednost skrýt/vypustit *(napište prosím kterou)*.

### B. Značení uzlů a podpora `.tg` / UIS importu
* [ ] Vyhovuje čisté značení uzlů **`A, B, C…`** (shodné se soubory `01.tg`–`20.tg`), nebo preferujete duální značení **`A (0), B (1)…`**?
* [ ] Používáte v UIS MENDELU konkrétní šablonu/formát pro hromadný import otázek (CSV/XML/ZIP), kterému bychom měli náš export na míru přizpůsobit?

### C. Priorita dalšího doladění ergonomie
* [ ] **Dávkový tisk více skupin najednou** (vygenerování Skupin A–D + společný klíč do jednoho vícestránkového PDF jedním kliknutím).
* [ ] **Export obrázku konkrétního kroku algoritmu** (PNG/SVG včetně barevně zvýrazněných hran přímo do přednáškových prezentací) + celoobrazovkový režim na projektor s ovládáním šipkami.
* [ ] **Kontrola čitelnosti a jednoznačnosti** (automatické počítání křížení hran + upozornění, zda má úloha právě jedno optimální řešení).
* [ ] **Záložka Validátor (Grader):** využijete ji při ručním opravování písemek s více správnými řešeními, nebo ji v rozhraní nepotřebujete?

---

## 5. Otevřené otázky — Vaše představa ideálního nástroje

1. **Kde dnes ztrácíte nejvíce času?** Který krok při přípravě nové písemky, skupin A/B nebo cvičení je pro Vás dnes nejpracnější?
2. **Ideální rozměry a náročnost grafů:** Jaké rozsahy počtu uzlů a hran (a jaké kombinace vlastností) jsou nejtypičtější pro papírové písemky vs. elektronické testy v UIS?
3. **Celkový dojem a ergonomie:** Působí rozhraní a struktura 4 záložek v pravém panelu přehledně? Co byste změnil, abyste nástroj v dalších semestrech skutečně rád používal?
