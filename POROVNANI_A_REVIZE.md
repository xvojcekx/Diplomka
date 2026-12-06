# Revize funkcí a srovnání: `ANTIGRAVITY` (MENDELU Graph Studio) vs. původní řešení

Tento dokument shrnuje architektonická rozhodnutí nové aplikace ve složce `ANTIGRAVITY/`, vysvětluje **co bylo odstraněno nebo zjednodušeno a proč**, a dává ti přímé srovnání s původní verzí pro účely diplomové práce na PEF MENDELU.

---

## 1. Hlavní architektonická změna

| Oblast | Původní přístup (`aplikace_ver_2`) | Nový přístup (`ANTIGRAVITY`) | Proč je to lepší |
| :--- | :--- | :--- | :--- |
| **Frontend architektura** | Server-side Jinja2 šablony + Bootstrap 5 CDN + 7 oddělených stránek (`/teaching`, `/generate`, `/result`, `/visualize`, `/exam`, `/export`, `/documentation`) | **Čisté REST API (FastAPI) + 100% offline zero-build SPA** (3 soustředěné pohledy: *Studio*, *Písemka A4*, *Knihovna & Export*) | Učitel generuje graf, doladí rozložení myší, zakrokuje algoritmus i ověří odpověď studenta na **jedné obrazovce** bez znovunačítání stránky. Navíc běží 100 % offline bez CDN. |
| **Vizualizační engine** | **3 oddělené enginy**: Matplotlib (PNG na serveru) + Pyvis (vis.js iframe) + vlastní SVG editor | **1 jednotné interaktivní SVG plátno** (`canvas.js`) s okamžitým klientským exportem do **vektorového SVG** i **3× retina PNG** | Žádná desynchronizace vzhledu ani rozložení mezi editorem, prezentací a písemkou. Vektorové SVG při tisku A4 písemky do PDF je dokonale ostré. |
| **Python závislosti & Docker** | `matplotlib`, `pyvis`, `pandas`, `numpy`, `jinja2`, `python-multipart` + systémový `libfreetype6-dev` (~400+ MB obraz) | Pouze **4 runtime balíčky**: `fastapi`, `uvicorn`, `networkx`, `pydantic` (čistě Python layout bez `numpy`!) | Mnohonásobně menší, rychlejší a dlouhodobě udržitelnější Docker obraz (splňuje požadavek funkčnosti i za několik let bez aktualizací). |
| **Interaktivní editace grafu** | Primárně jen přesun uzlů | Přesun uzlů + **přímé přidávání/mazání uzlů a hran na plátně** s automatickým přepočtem vlastností a `.tg` kódu | Učitel si může vygenerovaný graf okamžitě ručně upravit (např. přidat zápornou hranu nebo smazat most) bez psaní `.tg` kódu. |

---

## 2. Co bylo ZÁMĚRNĚ ODSTRANĚNO nebo zredukováno (a proč)

### 1. Odstraněn Matplotlib, Pyvis, Pandas a NumPy
- **Proč:** Pro generování PNG a interaktivní pohled stačí jediný moderní SVG engine v prohlížeči. Udržovat 3 různé knihovny pro vykreslení téhož grafu je zbytečný technický dluh: Pyvis má odlišnou fyziku než Matplotlib, Matplotlib na serveru vyžaduje `libfreetype6-dev` a pomalé přegenerovávání souborů na disk, a `pandas` na export jednoduchého CSV je zbytečný kanón na vrabce (stačí standardní knihovna `csv` s UTF-8 BOM).
- **Přínos:** Rychlejší start, čistší kód, nulová potřeba ukládat dočasné PNG/HTML soubory na disk, ostřejší 3× PNG exporty pro PowerPoint/PDF.

### 2. Zredukováno z 16 algoritmů a 9 matic na 8 klíčových zkouškových algoritmů + 2 stěžejní matice
- **Co bylo odstraněno:** Exotické / zřídka testované okrajové úlohy (Problém čínského pošťáka, TSP Held–Karp, hranové barvení $\chi_H$, 9 oddělených záložek matic typu znaménková matice, $A_G^2$, $A_G^3$, matice incidence, Laplaceova matice zvlášť).
- **Co zůstalo (jádro výuky TGR):**
  1. **Dijkstrův algoritmus** (nejkratší cesta + tabulka $d(v), p(v)$ + krokování)
  2. **Bellmanův–Fordův algoritmus** (záporné hrany, detekce záporného cyklu + krokování)
  3. **Kruskalův algoritmus** (MST + rozhodovací tabulka Zařazena/Zamítnuta + krokování)
  4. **Jarníkův–Primův algoritmus** (MST z počátečního uzlu + krokování)
  5. **Topologické řazení — Kahnův algoritmus** (DAG + vstupní stupně + krokování)
  6. **Edmonds–Karp (Maximální tok & Minimální řez)** (zlepšující cesty, toky, řez $(S,T)$ + krokování)
  7. **Mosty a artikulace** (zranitelnost sítě + zvýraznění v plátně)
  8. **Ověření bipartitnosti** (2-barvení přes BFS + krokování)
  - Plus **Vlastnosti grafu** (souvislost, acykličnost, bipartitnost, rovinnost, úplnost, hustota, průměr, **Kirchhoffův počet koster** přes čistý Python Bareissův determinant), **tabulka stupňů** ($d^-, d^+, d$), **matice sousednosti** a **matice vzdáleností**.
- **Proč:** V diplomové práci i u reálného vyučujícího je mnohem přesvědčivější **8 hluboce, bezchybně a jednotně zpracovaných algoritmů s krokovačem a písemkou** než 16 napůl poslepovaných funkcí s přehlceným UI.

### 3. Odstraněna samostatná stránka `/documentation` a 20 napevno naklikaných karet vzorových grafů
- **Proč:** Teoretická dokumentace algoritmů patří do textu diplomové práce a studijních opor, ne jako statická HTML stránka v aplikaci. A místo 20 karet, které zabírají polovinu stránky, má nová verze **6 didaktických šablon na 1 klik** + kompaktní **rozbalovací seznam vzorových `.tg` souborů** a okamžitý import libovolného `.tg` souboru ze cvičení (drag/upload nebo vložení textu).

### 4. Odstraněna zbytečná fragmentace UI (7 stránek → 3 pohledy)
- **Proč:** Původní aplikace nutila učitele přeskakovat mezi `/teaching` → `/result/{id}` → `/visualize/{id}` → `/exam/{id}` → `/export`. Nové **Graph Studio** spojuje generování, editaci, krokování, vlastnosti i validátor (Grader v2) do jednoho kontextu, odkud je 1 klik na tiskovou **Písemku (A4)** a 1 klik na **Knihovnu & Export**.

---

## 3. Co naopak ZŮSTALO jako nejdůležitější přidaná hodnota pro diplomku

1. **Obousměrný formát `.tg` (PEF MENDELU)** — plná podpora `u`, `h`, `>`, `<` (automatická normalizace), `-`, záporných vah, smyček, komentářů i exportu do jednotlivých `.tg` a dávkového `.zip`.
2. **Deterministický generátor se `seed` a didaktickými garancemi** — souvislost (včetně orientované arborescence), DAG/strom, bipartitní graf, úplný graf, unikátní váhy, záporná hrana bez záporného cyklu, garantovaný most a dávkové generování 1–50 sad se štítky.
3. **Grader v2 (validace vlastností pro víceznačné úlohy)** — uzná jakoukoliv optimální minimální kostru, jakoukoliv optimální nejkratší cestu i jakékoliv platné topologické uspořádání; u nejasného vstupu nastaví příznak `manual_review: true`.
4. **Tisková A4 písemka s autorským klíčem** — přepínač *Zadání pro studenta* / *Autorské řešení (Klíč)*, upravitelné české slovní zadání, přesné uložené vektorové rozložení grafu a čistý `@media print` styl.
5. **SQLite persistence (WAL) a Docker** — lokální běh jedním příkazem `docker compose up --build` bez nutnosti napojení na UIS.
6. **Automatizované testy (`pytest`)** — 44 testů pokrývajících `.tg` kodek (včetně reálných cvičných souborů MENDELU), generátor, všechny algoritmy, Grader v2 i celé REST API (vše proběhne za ~0,2 s).
