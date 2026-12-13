# Podklad ke konzultaci diplomové práce — MENDELU Graph Studio

**Téma práce:** Webová aplikace na generování grafů pro potřeby výuky teorie grafů  
**Autor:** Bc. Vojtěch Střílka (`xstrilka@mendelu.cz`)  
**Vedoucí práce:** Ing. Pavel Haluza, Ph.D.  
**Pracoviště:** Ústav informatiky, PEF MENDELU v Brně

---

## 1. Smysl konzultace a plnění Záměru diplomové práce

Připravil jsem funkční beta verzi webové aplikace **MENDELU Graph Studio** v modro-bílo-černé identitě PEF MENDELU. Cílem této konzultace je představit aktuální stav, ověřit, jak aplikace zapadá do Vašeho reálného postupu při přípravě výuky, a **uzavřít finální rozsah funkcí** (případně skrýt to, co v praxi nevyužijete) před uživatelským testováním a sepsáním textu práce.

### Plnění cílů ze schváleného Záměru DP

| Cíl definovaný v Záměru DP | Aktuální stav | Konkrétní realizace v aplikaci |
| :--- | :---: | :--- |
| **1. Generování grafů dle vlastností** | **Splněno ✓** | Parametrický generátor (2–60 uzlů, dávky 1–50 sad, `seed`), garance: souvislý, DAG/strom, bipartitní, úplný, unikátní váhy, záporná hrana bez záporného cyklu, most, smyčky, multihrany + 7 šablon na 1 klik. |
| **2. Automatický výpočet výsledků** | **Splněno ✓** | 10 základních vlastností dle definic předmětu, charakteristiky uzlů, 10 typů matic, sledy délky $k$, operace nad BST a 14 algoritmů včetně krokování a tabulek mezivýsledků. |
| **3. Vizualizace a ruční rozmístění uzlů** | **Splněno ✓** | Interaktivní vektorové SVG plátno: přesun uzlů myší s uložením pozic, 5 automatických rozložení, přímá úprava uzlů/hran/vah na plátně a přehrávač kroků algoritmu. |
| **4. Exporty (`.tg`, PNG, CSV) a Docker** | **Splněno ✓** | Obousměrný formát `.tg` (vč. 20 souborů `01.tg`–`20.tg` poskytnutých v předmětu Teorie grafů pro přípravu kódů), export 3× PNG a SVG, tiskové A4 písemky se skupinami a klíčem, CSV/ZIP balíčky. Ověřený běh v Dockeru (`docker compose up`). |

> **Zdůvodněná architektonická úprava oproti Záměru DP (podklad pro kap. 3 a 5):**  
> V Záměru DP byly jako zvažované varianty uvedeny šablony *Jinja2 + Bootstrap CDN* a kombinace knihoven *Matplotlib + Pyvis*. Během vývoje se ukázalo, že kombinace tří různých vykreslovacích nástrojů způsobuje nejednotný vzhled grafů mezi editorem, prezentací a tiskem a zbytečně zvětšuje kontejner. Finální verze proto využívá **čisté REST API (FastAPI) + 100% offline jednostránkové rozhraní s jediným vektorovým SVG enginem**. Výsledkem je plná funkčnost bez internetu, ostřejší vektorový tisk do PDF a malý Docker obraz (**258 MB**, pouze **4** runtime Python knihovny bez `Matplotlib`, `Pyvis`, `Pandas` a `NumPy`).

---

## 2. Tři hlavní pracovní scénáře pro vyučujícího

Celé rozhraní tvoří tři propojené plochy (*Studio*, *Písemka A4*, *Knihovna & Export*):

### Scénář 1: Příprava přednáškových snímků, živé krokování a úprava grafů (*Studio*)
* Vyučující jedním klikem zvolí šablonu, vygeneruje graf podle parametrů, načte existující `.tg` soubor (nebo graf ručně nakliká na *Prázdném plátně*).
* Uzly rozmístí myší bez křížení hran, dvojklikem případně upraví váhy a jedním klikem stáhne čistý obrázek **PNG (3× rozlišení)** nebo **SVG** do prezentace.
* Spodní přehrávač umožňuje **krokovat algoritmus vpřed i vzad** s barevným zvýrazněním zkoumaných, přijatých a zamítnutých hran a českým výkladem každého kroku.
* Pokryté okruhy algoritmů:
  * *Optimalizace cest a průchody:* Dijkstra, Bellman–Ford, Floyd–Warshall, Nejdelší cesta v DAG, Nejširší cesta (Bottleneck), BFS, DFS.
  * *Kostry a stromy:* Kruskal, Jarník–Prim, Maximální kostra (MaxST), počet koster (Kirchhoff), kontrola a operace **BST (`Insert`, `Delete`)**.
  * *Sítě a struktura:* Maximální tok a minimální řez (Edmonds–Karp), Topologické řazení (Kahn), Mosty a artikulace, Bipartitnost.

![Pracovní plocha Studio — krokování Dijkstrova algoritmu nad souborem 01.tg](docs_assets/01_studio.png)

---

### Scénář 2: Rychlá kontrola vlastností grafu, detailu uzlu a matic (*Inspektor & Matice*)
* Kliknutím na libovolný uzel na plátně se v záložce **Inspektor** zobrazí kompletní správné řešení pro daný uzel: předchůdci $U^-$, následníci $U^+$, sousedé $U$, incidentní hrany $H^-, H^+, H$, stupně $d^-, d^+, d$, nejtěžší/nejlehčí incidentní hrana i dosažitelné uzly.
* Pod kartou uzlu se automaticky vyhodnocuje **10 základních vlastností** přesně dle definic předmětu (včetně rozlišení *Prostý* bez násobných hran vs. *Jednoduchý* bez smyček i násobných hran, *Silně / Slabě souvislý*, detekce smyček a záporných cyklů) + globální extrémy a počty sledů délky $k$.
* Záložka **Matice** zobrazuje po jedné všech **10 maticových reprezentací** ($A$, $A_w$, mocnina $A^k$, znaménková, **incidence** včetně multigrafů a smyček, $D^{(0)}, P^{(0)}$, Floyd–Warshall $D$ a $P$, Laplaceova $L$) včetně dotazu na buňku `[Řádek, Sloupec]`, vyhledání hodnoty (použitelné i pro 50uzlové grafy) a exportu všech matic do CSV.

![Záložka Inspektor — detail vybraného uzlu E a 10 vlastností grafu](docs_assets/02_inspektor.png)

---

### Scénář 3: Tisková písemka A4 se Skupinami (`A, B, C…`), klíčem a archivním balíčkem
* Přímo v horní liště **Písemky (A4)** lze nastavit parametry grafu (počet uzlů, hran, orientovanost, ohodnocení, acykličnost, unikátní či záporné váhy), název písemky a označení **Skupiny (`A, B, C…`)**.
* Tlačítkem **Další skupina →** vznikne obratem stejně obtížná další varianta. Přepínačem lze volit mezi **Zadáním pro studenta** (s prázdnou návodnou tabulkou) a **Autorským řešením (Klíčem)** s vyplněnými mezivýsledky.
* Při tisku do PDF se ovládací lišty skryjí a automaticky se předvyplní spárovaný název souboru (`Pisemka_1_Skupina_A_ZADANI` / `_KLIC`). Tlačítko **Stáhnout balíček (ZIP)** vyexportuje pohromadě `.tg` předpis, protokol `_analyza.txt`, klíč v CSV/JSON i matice.

![Tiskový pracovní list písemky A4 — synchronizované parametry, Skupina A a Autorské řešení](docs_assets/03_pisemka_a4.png)

---

## 3. Technické shrnutí a jak aplikaci spustit

* **Ověřené spuštění v Dockeru (1 příkaz):** v adresáři aplikace stačí spustit `docker compose up --build` a otevřít `http://localhost:8000` (opakované spuštění `docker compose up` funguje plně **offline bez internetu**).
* **Spolehlivost a přenositelnost:** 4 runtime Python knihovny (`FastAPI`, `Uvicorn`, `NetworkX`, `Pydantic`), lokální databáze v jediném souboru `data/studio.db` (SQLite) a **114 automatizovaných testů (`pytest`)** ověřujících mimo jiné všech 20 souborů `01.tg`–`20.tg` (poskytnutých v předmětu Teorie grafů pro přípravu kódů), binární stromy `u *;`, multigrafy, matice i algoritmy.

---

## 4. Otázky k doplnění funkcionalit na vedoucího práce

Aby výsledná aplikace i text diplomové práce přesně odpovídaly Vašim představám, zajímá mě především Váš pohled na následující body:

### Část A — Otevřené otázky k Vašemu pracovnímu postupu (nejdůležitější)
1. **Kde dnes ušetříme nejvíce práce?** Jak aktuálně probíhá Vaše příprava nové sady úloh na cvičení, písemku nebo do UIS a která část je pro Vás nejpracnější?
2. **Případný budoucí export pro UIS:** Stačí Vám samostatné soubory (`.tg`, PNG, PDF písemky, CSV pro Excel), nebo by pro Vás mělo smysl export výhledově přizpůsobit nějakému konkrétnímu formátu pro UIS MENDELU?
3. **Typické parametry úloh:** Jaké velikosti grafů (rozsah uzlů a hran) a jaké kombinace vlastností jsou v předmětu nejčastější u papírových písemek oproti elektronickým úlohám v UIS?

### Část B — Rychlá rozhodnutí k finálnímu rozsahu (zaškrtněte prosím preferovanou variantu)

**1. Rozsah algoritmů a úloh v aplikaci:**
* [ ] Stávající rozsah (vlastnosti, uzel `X`, 10 matic, BST a 14 algoritmů) je vyhovující — nic dalšího nepřidávat.
* [ ] Pro větší jednoduchost doporučuji některé pokročilejší funkce skrýt: `........................................`
* [ ] Do finální verze by se v předmětu ještě reálně hodilo doplnit *(např. CPM – metoda kritické cesty, Borůvkův algoritmus, Eulerovský tah / čínský pošťák)*: `........................................`

**2. Značení uzlů na obrázcích a v tabulkách:**
* [ ] Ponechat čisté značení **`A, B, C…`** (shodné se soubory `01.tg`–`20.tg`).
* [ ] Přepnout na duální značení **`A (0), B (1)…`**.
* [ ] Přepnout na čistě číselné značení **`1, 2, 3…`**.

**3. Záložka „Validátor“** *(slouží k rychlé kontrole, zda studentem odevzdaná jiná kostra / cesta s optimální vahou je skutečně platným řešením bez cyklů)*:
* [ ] **Ponechat** v rozhraní (hodí se při ručním opravování písemek s víceznačným řešením).
* [ ] **Skrýt** (opravuji výhradně podle klíče nebo automaticky v UIS).

**4. Co má největší smysl doladit v poslední fázi před odevzdáním (lze vybrat více):**
* [ ] **Hromadný tisk více skupin najednou** (vygenerování Skupin A–D + klíčů do jednoho vícestránkového PDF na 1 klik).
* [ ] **Export obrázku konkrétního kroku algoritmu** (PNG/SVG včetně barevně zvýrazněných hran přímo do slajdů) + celoobrazovkový režim na projektor s ovládáním šipkami.
* [ ] **Kontrola čitelnosti a jednoznačnosti** (počítadlo křížení hran + indikátor, zda má úloha právě jedno optimální řešení).
