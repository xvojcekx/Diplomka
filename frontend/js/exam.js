/**
 * Printable A4 Exam Sheet Builder for MENDELU Graph Studio (PEF MENDELU).
 * Supports Student Mode (blank worksheets) vs Teacher Key Mode (complete solved key),
 * Test 1 (10 properties, node X inspection & selected matrix) and all 14 algorithms.
 */
(function (global) {
  "use strict";

  const MATRIX_MAX_ROWS = 16;
  const MATRIX_MAX_COLS = 18;
  const EDGE_STEP_TABLE_CAP = 18;

  const NODE_INDEXED_ALGOS = new Set([
    "dijkstra",
    "bellman_ford",
    "longest_path_dag",
    "widest_path",
    "bipartite",
  ]);

  const ORDER_INDEXED_ALGOS = new Set([
    "bfs",
    "dfs",
    "topological_sort",
  ]);

  const EDGE_SORT_ALGOS = new Set([
    "kruskal",
    "max_spanning_tree",
  ]);

  const ALGO_META = {
    test1_analysis: {
      title: "Vlastnosti grafu, analýza uzlu a matice",
      needsSource: false,
      needsTarget: false,
      isTest1: true,
      prompt: ({ focusNode, matrixLabel }) =>
        `Pro zadaný graf určete: <strong>(1)</strong> všech 10 základních vlastností grafu, <strong>(2)</strong> podrobnou charakteristiku uzlu <strong>${focusNode}</strong> (předchůdci <em>U⁻</em>, následníci <em>U⁺</em>, sousedé <em>U</em>, incidentní hrany <em>H⁻, H⁺, H</em>, stupně <em>d⁻, d⁺, d</em> a nejtěžší/nejlehčí incidentní hranu) a <strong>(3)</strong> sestavte matici: <strong>${matrixLabel}</strong>.`,
    },
    dijkstra: {
      title: "Dijkstrův algoritmus — Nejkratší cesta",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `Pomocí Dijkstrova algoritmu nalezněte nejkratší cesty z počátečního uzlu <strong>${source}</strong> do všech ostatních uzlů zadaného ohodnoceného grafu. Zapište výsledné vzdálenosti <em>d(v)</em>, předchůdce <em>p(v)</em> a nejkratší cesty do tabulky a uveďte konkrétní nejkratší cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong> včetně její celkové délky.`,
      blankTable: (graph) => ({
        headers: ["Uzel", "Vzdálenost d(v)", "Předchůdce p(v)", "Nejkratší cesta"],
        rows: sortedNodeLabels(graph).map((lbl) => [lbl, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Výsledná nejkratší cesta (${source} → ${target}) a celková délka:`,
    },
    bellman_ford: {
      title: "Bellman-Fordův algoritmus — Nejkratší cesty se zápornými vahami",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `Aplikujte Bellman-Fordův algoritmus na zadaný graf z počátečního uzlu <strong>${source}</strong>. Zaznamenejte výsledné vzdálenosti <em>d(v)</em>, předchůdce <em>p(v)</em> a nejkratší cesty po dokončení relaxací. Ověřte existenci záporného cyklu a určete nejkratší cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>.`,
      blankTable: (graph) => ({
        headers: ["Uzel", "Vzdálenost d(v)", "Předchůdce p(v)", "Nejkratší cesta"],
        rows: sortedNodeLabels(graph).map((lbl) => [lbl, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Existuje záporný cyklus? Nejkratší cesta (${source} → ${target}) a délka:`,
    },
    floyd_warshall: {
      title: "Floyd-Warshallův algoritmus — Nejkratší cesty mezi všemi páry",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Pomocí Floyd-Warshallova algoritmu vypočtěte matici nejkratších vzdáleností <strong>D</strong> mezi všemi dvojicemi uzlů zadaného grafu. Průběžně kontrolujte možnost existence záporného cyklu na hlavní diagonále.`,
      blankTable: (graph) => {
        const labels = (graph.nodes || []).map((n) => n.label || n.id);
        return {
          headers: ["Z \\ Do"].concat(labels),
          rows: labels.map((lbl) => [lbl].concat(labels.map(() => ""))),
        };
      },
      answerPrompt: () => "Průměr grafu / vybraná nejkratší cesta a poznámka k zápornému cyklu:",
    },
    longest_path_dag: {
      title: "Nejdelší (kritická) cesta v acyklickém grafu (DAG)",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `V zadaném orientovaném acyklickém grafu (DAG) určete nejdelší (kritickou) cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>. Nejprve sestavte topologické uspořádání uzlů a následně vypočtěte nejdelší vzdálenosti <em>L(v)</em>, předchůdce <em>p(v)</em> a nejdelší cesty.`,
      blankTable: (graph) => ({
        headers: ["Uzel", "Nejdelší vzdálenost L(v)", "Předchůdce p(v)", "Nejdelší cesta"],
        rows: sortedNodeLabels(graph).map((lbl) => [lbl, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Topologické pořadí, nejdelší cesta (${source} → ${target}) a její celková délka:`,
    },
    widest_path: {
      title: "Nejširší cesta (maximální propustnost / úzké hrdlo)",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `Nalezněte cestu s maximální propustností (nejširší cestu — největší minimální kapacitu hrany na cestě) z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>. Do tabulky zapište maximální kapacitu (šířku) <em>c(v)</em>, předchůdce <em>p(v)</em> a nejširší cestu pro jednotlivé uzly.`,
      blankTable: (graph) => ({
        headers: ["Uzel", "Max. kapacita c(v)", "Předchůdce p(v)", "Nejširší cesta"],
        rows: sortedNodeLabels(graph).map((lbl) => [lbl, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Nejširší cesta (${source} → ${target}) a její propustnost (úzké hrdlo):`,
    },
    kruskal: {
      title: "Kruskalův algoritmus — Minimální kostra grafu (MST)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Pomocí Kruskalova algoritmu nalezněte minimální kostru (MST) zadaného neorientovaného ohodnoceného grafu. Seřaďte hrany neklesajícím způsobem podle vah, u každé hrany zapište její koncové uzly, váhu a rozhodnutí o zařazení či zamítnutí (vznik cyklu) a vypočtěte celkovou váhu minimální kostry.`,
      blankTable: (graph) => {
        const count = Math.min(Math.max((graph.edges || []).length, 1), EDGE_STEP_TABLE_CAP);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", "", ""]);
        return {
          headers: ["Pořadí", "Hrana", "Uzly", "Váha", "Rozhodnutí"],
          rows,
        };
      },
      answerPrompt: () => "Množina hran minimální kostry a celková váha w(T):",
    },
    prim: {
      title: "Jarníkův–Primův algoritmus — Minimální kostra grafu",
      needsSource: true,
      needsTarget: false,
      prompt: ({ source }) =>
        `Pomocí Jarníkova–Primova algoritmu nalezněte minimální kostru grafu počínaje uzlem <strong>${source}</strong>. Postupně zaznamenávejte přidávané hrany, nově připojené uzly, váhu hrany a kumulativní váhu kostry.`,
      blankTable: (graph) => {
        const count = Math.min(Math.max(1, (graph.nodes || []).length - 1), EDGE_STEP_TABLE_CAP);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", "", ""]);
        return {
          headers: ["Krok", "Hrana", "Přidaný uzel", "Váha", "Kumulativní váha"],
          rows,
        };
      },
      answerPrompt: () => "Seznam vybraných hran v pořadí přidání a celková váha w(T):",
    },
    max_spanning_tree: {
      title: "Maximální kostra grafu (MaxST)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Nalezněte maximální kostru (MaxST) zadaného neorientovaného ohodnoceného grafu. Seřaďte hrany sestupně podle vah, postupně zaznamenávejte hrany, jejich koncové uzly, váhu a rozhodnutí o zařazení (bez vzniku cyklu) a vypočtěte celkovou váhu maximální kostry.`,
      blankTable: (graph) => {
        const count = Math.min(Math.max((graph.edges || []).length, 1), EDGE_STEP_TABLE_CAP);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", "", ""]);
        return {
          headers: ["Pořadí", "Hrana", "Uzly", "Váha", "Rozhodnutí"],
          rows,
        };
      },
      answerPrompt: () => "Množina hran maximální kostry a celková váha w(T_max):",
    },
    bfs: {
      title: "Prohledávání grafu do šířky (BFS)",
      needsSource: true,
      needsTarget: false,
      prompt: ({ source }) =>
        `Proveďte prohledávání zadaného grafu do šířky (BFS) z počátečního uzlu <strong>${source}</strong> (při výběru sousedů postupujte abecedně). Do tabulky zapište pořadí navštívení uzlů, hloubku (vrstvu), předchůdce a objevnou hranu v BFS stromu.`,
      blankTable: (graph) => ({
        headers: ["Pořadí", "Uzel", "Hloubka (vrstva)", "Předchůdce", "Objevná hrana"],
        rows: (graph.nodes || []).map((_, idx) => [String(idx + 1), "", "", "", ""]),
      }),
      answerPrompt: ({ source }) => `Pořadí průchodu BFS od uzlu ${source}:`,
    },
    dfs: {
      title: "Prohledávání grafu do hloubky (DFS)",
      needsSource: true,
      needsTarget: false,
      prompt: ({ source }) =>
        `Proveďte prohledávání zadaného grafu do hloubky (DFS) z počátečního uzlu <strong>${source}</strong> (při výběru sousedů postupujte abecedně). Do tabulky zapište pořadí průchodu, časy objevení <em>d(v)</em> a uzavření <em>f(v)</em>, předchůdce a stromovou hranu v DFS stromu.`,
      blankTable: (graph) => ({
        headers: ["Pořadí", "Uzel", "Objevení d(v)", "Uzavření f(v)", "Předchůdce", "Stromová hrana"],
        rows: (graph.nodes || []).map((_, idx) => [String(idx + 1), "", "", "", "", ""]),
      }),
      answerPrompt: ({ source }) => `Pořadí průchodu DFS od uzlu ${source}:`,
    },
    topological_sort: {
      title: "Topologické uspořádání orientovaného acyklického grafu (DAG)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Ověřte, zda je zadaný orientovaný graf acyklický (DAG), a pomocí Kahnova algoritmu (postupného odebírání uzlů se vstupním stupněm <em>d⁻(v) = 0</em>, při shodě abecedně) určete topologické uspořádání všech jeho uzlů.`,
      blankTable: (graph) => ({
        headers: ["Pořadí", "Uzel", "Počáteční d⁻(v)", "Výstupní sousedé"],
        rows: (graph.nodes || []).map((_, idx) => [String(idx + 1), "", "", ""]),
      }),
      answerPrompt: () => "Výsledné topologické uspořádání uzlů:",
    },
    max_flow: {
      title: "Maximální tok v síti (Ford-Fulkerson / Edmonds-Karp)",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `V zadané orientované síti s kapacitami hran <em>c(e)</em> nalezněte maximální tok ze zdroje <strong>${source}</strong> do spotřebiče <strong>${target}</strong> pomocí algoritmu Edmonds-Karp (hledání nejkratších zlepšujících cest). Do tabulky doplňte výsledný tok <em>f(e)</em>, využití hran a příslušnost k minimálnímu řezu; níže uveďte zlepšující cesty, velikost maximálního toku a minimální řez <em>(S, T)</em>.`,
      blankTable: (graph) => {
        const edges = (graph.edges || [])
          .filter((e) => e.source !== e.target)
          .slice()
          .sort((a, b) => naturalCompare(a.label || a.id, b.label || b.id));
        return {
          headers: ["Hrana", "Orientace", "Kapacita c(e)", "Tok f(e)", "Využití", "Minimální řez"],
          rows: edges.map((e) => [
            e.label || e.id,
            `${e.source} → ${e.target}`,
            String(graph.weighted && e.weight !== null && e.weight !== undefined ? e.weight : 1),
            "",
            "",
            "",
          ]),
        };
      },
      answerPrompt: ({ source, target }) =>
        `Zlepšující cesty, velikost maximálního toku z ${source} do ${target} a minimální řez (S, T):`,
    },
    bridges_articulations: {
      title: "Mosty a artikulace v neorientovaném grafu",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Analyzujte souvislost zadaného neorientovaného grafu. Určete všechny <strong>artikulace</strong> (uzly, jejichž odebráním vzroste počet komponent souvislosti) a všechny <strong>mosty</strong> (hrany, jejichž odebráním vzroste počet komponent souvislosti). Nalezené prvky zapište do tabulky a své rozhodnutí zdůvodněte.`,
      blankTable: () => ({
        headers: ["Typ prvku", "Identifikátor", "Význam"],
        rows: Array.from({ length: 6 }, () => ["", "", ""]),
      }),
      answerPrompt: () => "Stručné zdůvodnění (např. existence cyklů / 2-souvislé komponenty):",
    },
    bipartite: {
      title: "Test bipartitnosti grafu (2-obarvení uzlů)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Rozhodněte, zda je zadaný graf <strong>bipartitní</strong>. Pokud ano, rozdělte uzly do dvou disjunktních partit (Partita A / Partita B) v jednotlivých komponentách tak, aby každá hrana spojovala uzly z různých partit. Pokud graf bipartitní není, uveďte konkrétní lichý cyklus (konfliktní hranu) jako důkaz.`,
      blankTable: (graph) => ({
        headers: ["Uzel", "Partita / Barva", "Komponenta"],
        rows: sortedNodeLabels(graph).map((lbl) => [lbl, "", ""]),
      }),
      answerPrompt: () => "Závěr (Bipartitní ANO / NE, partity A a B nebo lichý cyklus):",
    },
  };

  function escapeHTML(str) {
    return global.GraphUtils
      ? global.GraphUtils.escapeHTML(str)
      : String(str === null || str === undefined ? "" : str)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
  }

  function formatMatrixCell(val) {
    if (val === null || val === undefined || val === "inf" || val === Infinity) return "∞";
    if (val === "-inf" || val === -Infinity) return "−∞";
    return String(val);
  }

  /**
   * Natural comparison matching backend `_natural_sort_key` (e.g. h1, h2, ..., h7, h8, ..., h14).
   */
  function naturalCompare(a, b) {
    const sa = String(a === null || a === undefined ? "" : a);
    const sb = String(b === null || b === undefined ? "" : b);
    const pa = sa.split(/(\d+)/);
    const pb = sb.split(/(\d+)/);
    const len = Math.min(pa.length, pb.length);
    for (let i = 0; i < len; i++) {
      if (pa[i] === pb[i]) continue;
      const da = /^\d+$/.test(pa[i]);
      const db = /^\d+$/.test(pb[i]);
      if (da && db) {
        const diff = Number(pa[i]) - Number(pb[i]);
        if (diff !== 0) return diff;
      } else if (da !== db) {
        return da ? -1 : 1;
      } else {
        const cmp = pa[i].toLowerCase().localeCompare(pb[i].toLowerCase(), "cs");
        if (cmp !== 0) return cmp;
      }
    }
    return pa.length - pb.length || sa.localeCompare(sb, "cs");
  }

  function sortedNodeLabels(graph) {
    return (graph.nodes || [])
      .map((n) => n.label || n.id)
      .slice()
      .sort(naturalCompare);
  }

  /**
   * Build a structural fingerprint of the current graph so in-memory caches
   * invalidate immediately whenever nodes, edges, weights, or direction change.
   */
  function computeGraphSignature(graph) {
    if (!graph) return "";
    const nSig = (graph.nodes || []).map((n) => `${n.id}:${n.label || ""}`).join(",");
    const eSig = (graph.edges || [])
      .map((e) => `${e.id}:${e.source}>${e.target}=${e.weight ?? ""}:${e.label || ""}`)
      .join(",");
    return `${graph.id}|${graph.directed ? "D" : "U"}|${graph.weighted ? "W" : "N"}|${nSig}|${eSig}`;
  }

  function formatIncompatibilityMessage(rawError) {
    const cleaned = String(rawError || "Neplatný vstupní graf pro zvolenou úlohu.")
      .trim()
      .replace(/\.+$/, "");
    return `<div class="alert alert-error"><strong>Úlohu nelze na aktuální graf použít:</strong> ${escapeHTML(
      cleaned
    )}. Upravte parametry a klikněte na „Vygenerovat graf“ nebo zvolte kompatibilní úlohu.</div>`;
  }

  /**
   * Construct 100% column- and symbol-aligned Student & Teacher Key tables
   * directly from the backend `solveResult.table`.
   */
  function buildAlignedTables(algorithm, graph, solveTable) {
    const headers =
      solveTable && Array.isArray(solveTable.headers) ? solveTable.headers.slice() : [];
    const rawRows =
      solveTable && Array.isArray(solveTable.rows)
        ? solveTable.rows.map((r) => (Array.isArray(r) ? r.slice() : []))
        : [];

    if (headers.length === 0) {
      return { headers: [], studentRows: [], keyRows: [], isMatrix: false };
    }

    // 1. Floyd–Warshall all-pairs distance matrix
    if (algorithm === "floyd_warshall") {
      const keyRows = rawRows;
      const studentRows = rawRows.map((r) => [r[0]].concat(r.slice(1).map(() => "")));
      return { headers, studentRows, keyRows, isMatrix: true };
    }

    // 2. Node-indexed tables (sorted consistently in both Student & Key so topo/traversal order never leaks)
    if (NODE_INDEXED_ALGOS.has(algorithm)) {
      const sortedRows = rawRows.slice().sort((a, b) => naturalCompare(a[0], b[0]));
      const studentRows = sortedRows.map((r) => [r[0]].concat(r.slice(1).map(() => "")));
      return { headers, studentRows, keyRows: sortedRows, isMatrix: false };
    }

    // 3. Visit / topological order tables (pre-fill 1..n in Column 0 "Pořadí", blank rest so order & unreachability never leak)
    if (ORDER_INDEXED_ALGOS.has(algorithm)) {
      const count = Math.max(rawRows.length, (graph.nodes || []).length);
      const studentRows = Array.from({ length: count }, (_, idx) =>
        [String(idx + 1)].concat(headers.slice(1).map(() => ""))
      );
      return { headers, studentRows, keyRows: rawRows, isMatrix: false };
    }

    // 4. Kruskal / Maximum Spanning Tree (pre-fill step index 1..m so students sort edges themselves)
    if (EDGE_SORT_ALGOS.has(algorithm)) {
      const nodeSet = new Set((graph.nodes || []).map((n) => String(n.id)));
      const validEdgeCount = (graph.edges || []).filter(
        (e) => nodeSet.has(String(e.source)) && nodeSet.has(String(e.target))
      ).length;
      const count = Math.max(
        rawRows.length,
        Math.min(validEdgeCount, EDGE_STEP_TABLE_CAP),
        1
      );
      const studentRows = Array.from({ length: count }, (_, idx) =>
        [String(idx + 1)].concat(headers.slice(1).map(() => ""))
      );
      return { headers, studentRows, keyRows: rawRows, isMatrix: false };
    }

    // 5. Jarník–Prim MST (pre-fill Krok 1..(|V|-1))
    if (algorithm === "prim") {
      const targetSteps = Math.max(
        rawRows.length,
        Math.min(Math.max(1, (graph.nodes || []).length - 1), EDGE_STEP_TABLE_CAP)
      );
      const studentRows = Array.from({ length: targetSteps }, (_, idx) =>
        [String(idx + 1)].concat(headers.slice(1).map(() => ""))
      );
      return { headers, studentRows, keyRows: rawRows, isMatrix: false };
    }

    // 6. Maximum Flow (sort edges naturally; pre-fill Hrana, Orientace & Kapacita c(e); blank Tok, Využití & Minimální řez)
    if (algorithm === "max_flow") {
      const sortedRows = rawRows.slice().sort((a, b) => naturalCompare(a[0], b[0]));
      const studentRows = sortedRows.map((r) =>
        r.map((cell, idx) => (idx <= 2 ? cell : ""))
      );
      return { headers, studentRows, keyRows: sortedRows, isMatrix: false };
    }

    // 7. Bridges & Articulations (fixed blank rows so count of bridges/articulations never leaks)
    if (algorithm === "bridges_articulations") {
      const studentRows = Array.from({ length: 6 }, () => headers.map(() => ""));
      return { headers, studentRows, keyRows: rawRows, isMatrix: false };
    }

    // Generic fallback based on Column 0 header
    const col0 = String(headers[0] || "").trim();
    const keepCol0 =
      col0.startsWith("Uzel") ||
      col0 === "Krok" ||
      col0 === "Pořadí" ||
      col0 === "Iterace" ||
      col0 === "Hrana";
    const studentRows = rawRows.map((r) =>
      r.map((cell, idx) => (idx === 0 && keepCol0 ? cell : ""))
    );
    return { headers, studentRows, keyRows: rawRows, isMatrix: false };
  }

  class ExamBuilder {
    constructor(sheetElement) {
      this.sheet = sheetElement;
      this.mode = "student"; // "student" | "key"
      this.algorithm = "test1_analysis";
      this.source = null;
      this.target = null;
      this.focusNode = null;
      this.matrixType = "incidence";
      this.matrixPower = 3;
      this.examName = "Písemka 1";
      this.group = "A";
      this.graph = null;
      this.solveData = null;

      this._customPromptText = null;
      this._customPromptKey = null;
      this._renderSeq = 0;
      this._solveCache = { key: null, data: null };
      this._matrixCache = { key: null, data: null };
    }

    getAlgoMeta(algo) {
      return ALGO_META[algo] || ALGO_META.dijkstra;
    }

    async _fetchMatrixCached(graph, matrixType, matrixPower) {
      const cacheKey = `${computeGraphSignature(graph)}|${matrixType}|${matrixPower}`;
      if (this._matrixCache.key === cacheKey && this._matrixCache.data) {
        return this._matrixCache.data;
      }
      const data = await global.API.queryMatrix(graph.id, {
        matrix_type: matrixType,
        power: matrixPower,
      });
      this._matrixCache = { key: cacheKey, data };
      return data;
    }

    async _fetchSolveCached(graph, algorithm, sourceId, targetId) {
      const cacheKey = `${computeGraphSignature(graph)}|${algorithm}|${sourceId || ""}|${targetId || ""}`;
      if (this._solveCache.key === cacheKey && this._solveCache.data) {
        return this._solveCache.data;
      }
      const data = await global.API.solveGraph(graph.id, {
        algorithm,
        source: sourceId,
        target: targetId,
      });
      this._solveCache = { key: cacheKey, data };
      return data;
    }

    async render({
      graph,
      algorithm,
      source,
      target,
      focusNode,
      matrixType,
      matrixPower,
      examName,
      group,
      mode,
    }) {
      const seq = ++this._renderSeq;

      const currentAlgorithm = algorithm || this.algorithm || "test1_analysis";
      const currentMatrixType = matrixType || this.matrixType || "incidence";
      const parsedPower = Number(matrixPower);
      const currentMatrixPower =
        Number.isFinite(parsedPower) && parsedPower >= 1
          ? Math.min(10, Math.round(parsedPower))
          : 3;
      const currentExamName = (examName || "Písemka 1").trim();
      const currentGroup = (group || "A").trim().toUpperCase();
      const currentMode = mode || this.mode || "student";

      this.graph = graph;
      this.algorithm = currentAlgorithm;
      this.source = source || null;
      this.target = target || null;
      this.focusNode = focusNode || null;
      this.matrixType = currentMatrixType;
      this.matrixPower = currentMatrixPower;
      this.examName = currentExamName;
      this.group = currentGroup;
      this.mode = currentMode;

      if (!graph || !graph.nodes || graph.nodes.length === 0) {
        this.sheet.innerHTML = `<div class="exam-empty-msg">Vygenerujte graf pomocí ovládací lišty výše nebo načtěte graf ve Studiu pro sestavení tiskové písemky A4.</div>`;
        return;
      }

      const nodes = graph.nodes;
      const srcId = source || nodes[0].id;
      const tgtId = target || nodes[nodes.length - 1].id;
      const focusId = focusNode || nodes[0].id;

      const srcNode = nodes.find((n) => String(n.id) === String(srcId)) || nodes[0];
      const tgtNode = nodes.find((n) => String(n.id) === String(tgtId)) || nodes[nodes.length - 1];
      const focusNodeObj = nodes.find((n) => String(n.id) === String(focusId)) || nodes[0];

      const srcLabel = srcNode.label || srcNode.id;
      const tgtLabel = tgtNode.label || tgtNode.id;
      const focusLabel = focusNodeObj.label || focusNodeObj.id;

      const meta = this.getAlgoMeta(currentAlgorithm);
      const matrixLabels = (global.GraphUtils && global.GraphUtils.MATRIX_LABELS) || {};
      const matrixTitleBase = matrixLabels[currentMatrixType] || currentMatrixType;
      const fallbackMatrixTitle =
        currentMatrixType === "adjacency_power"
          ? `Mocnina matice sousednosti A^${currentMatrixPower}`
          : matrixTitleBase;

      // Context key governing custom prompt persistence vs parameter refresh
      const promptContextKey = [
        graph.id,
        currentAlgorithm,
        srcNode.id,
        tgtNode.id,
        focusNodeObj.id,
        currentMatrixType,
        currentMatrixPower,
      ].join("|");

      if (this._customPromptKey !== promptContextKey) {
        this._customPromptText = null;
        this._customPromptKey = promptContextKey;
      }

      let bodySectionHTML = "";
      let finalStep = null;
      let resolvedMatrixTitle = fallbackMatrixTitle;

      if (meta.isTest1) {
        const test1Out = await this._buildTest1Section(
          graph,
          focusNodeObj,
          fallbackMatrixTitle,
          currentMatrixType,
          currentMatrixPower,
          currentMode
        );
        if (seq !== this._renderSeq) return;
        bodySectionHTML = test1Out.html;
        resolvedMatrixTitle = test1Out.actualMatrixTitle || fallbackMatrixTitle;
      } else {
        const algoOut = await this._buildAlgorithmSection(
          graph,
          meta,
          currentAlgorithm,
          srcNode,
          tgtNode,
          currentMode
        );
        if (seq !== this._renderSeq) return;
        bodySectionHTML = algoOut.html;
        finalStep = algoOut.finalStep;
      }

      const defaultPromptHTML = meta.prompt({
        source: escapeHTML(srcLabel),
        target: escapeHTML(tgtLabel),
        focusNode: escapeHTML(focusLabel),
        matrixLabel: escapeHTML(resolvedMatrixTitle),
      });

      const hasCustomPrompt =
        this._customPromptKey === promptContextKey && this._customPromptText !== null;
      const activePromptHTML = hasCustomPrompt ? this._customPromptText : defaultPromptHTML;

      const seedLabel =
        graph.seed !== null && graph.seed !== undefined ? String(graph.seed) : "vlastní";
      const modeStampClass = currentMode === "key" ? "is-key" : "is-student";
      const modeStampText = currentMode === "key" ? "AUTORSKÉ ŘEŠENÍ — KLÍČ" : "ZADÁNÍ";

      const normA = currentExamName.toLowerCase().replace(/[\s\-_]+/g, "");
      const normB = meta.title.toLowerCase().replace(/[\s\-_]+/g, "");
      const composedTitle =
        !normA || normB.startsWith(normA)
          ? meta.title
          : `${currentExamName} — ${meta.title}`;

      this.sheet.innerHTML = `
        <header class="exam-header">
          <div class="exam-header-left">
            <div class="exam-institution">PEF MENDELU — TEORIE GRAFŮ</div>
            <h1 class="exam-title">${escapeHTML(composedTitle)}</h1>
          </div>
          <div class="exam-meta-right">
            <div class="exam-header-badges">
              <span class="exam-group-pill">SKUPINA ${escapeHTML(currentGroup)}</span>
              <span class="exam-mode-stamp ${modeStampClass}">${modeStampText}</span>
            </div>
            <div class="exam-meta-line">Seed: <strong>${escapeHTML(seedLabel)}</strong> · |V| = ${nodes.length}, |E| = ${(graph.edges || []).length}</div>
            <div class="exam-meta-line">${graph.directed ? "Orientovaný" : "Neorientovaný"} · ${graph.weighted ? "Ohodnocený" : "Neohodnocený"}</div>
          </div>
        </header>

        <div class="exam-prompt-toolbar no-print" style="display:${hasCustomPrompt ? "flex" : "none"};justify-content:flex-end;margin-bottom:4px;">
          <button type="button" class="btn btn-xs btn-ghost exam-prompt-reset-btn" style="font-size:11px;padding:2px 8px;">↺ Obnovit výchozí zadání</button>
        </div>
        <div class="exam-prompt-box" contenteditable="true" title="Kliknutím můžete text zadání před tiskem upravit">${activePromptHTML}</div>

        <div class="exam-graph-box">
          <svg id="exam-graph-svg" viewBox="0 0 1000 600" xmlns="http://www.w3.org/2000/svg"></svg>
        </div>

        ${bodySectionHTML}
      `;

      const promptEl = this.sheet.querySelector(".exam-prompt-box");
      const resetWrapEl = this.sheet.querySelector(".exam-prompt-toolbar");
      const resetBtnEl = this.sheet.querySelector(".exam-prompt-reset-btn");

      if (promptEl) {
        promptEl.addEventListener("input", () => {
          this._customPromptText = promptEl.innerHTML;
          this._customPromptKey = promptContextKey;
          if (resetWrapEl) {
            resetWrapEl.style.display = "flex";
          }
        });
      }

      if (resetBtnEl && promptEl) {
        resetBtnEl.addEventListener("click", () => {
          this._customPromptText = null;
          promptEl.innerHTML = defaultPromptHTML;
          if (resetWrapEl) {
            resetWrapEl.style.display = "none";
          }
        });
      }

      const examSvg = this.sheet.querySelector("#exam-graph-svg");
      if (examSvg) {
        global.GraphCanvas.renderStaticSVG(examSvg, graph, {
          step: finalStep,
          prefix: "exam",
          background: "#ffffff",
          highlightNodeId: meta.isTest1 ? focusNodeObj.id : null,
        });
      }
    }

    async _buildTest1Section(
      graph,
      focusNodeObj,
      fallbackMatrixTitle,
      matrixType,
      matrixPower,
      mode
    ) {
      const utils = global.GraphUtils;
      const { ten } = utils.extractTenProperties(graph);
      const nodeInfo = utils.inspectNode(graph, focusNodeObj.id);
      const extremes = utils.computeGlobalExtremes(graph);
      const focusLabel = focusNodeObj.label || focusNodeObj.id;

      // 1. Paired 2-column properties table (5 rows × 4 cells)
      const propRows = [];
      for (let i = 0; i < 5; i++) {
        const left = ten[i];
        const right = ten[i + 5];
        if (mode === "student") {
          propRows.push(`
            <tr>
              <td><strong>${escapeHTML(left.label)}</strong></td>
              <td class="blank-cell"></td>
              <td><strong>${escapeHTML(right.label)}</strong></td>
              <td class="blank-cell"></td>
            </tr>
          `);
        } else {
          propRows.push(`
            <tr>
              <td><strong>${escapeHTML(left.label)}</strong></td>
              <td><strong>${escapeHTML(left.value)}</strong></td>
              <td><strong>${escapeHTML(right.label)}</strong></td>
              <td><strong>${escapeHTML(right.value)}</strong></td>
            </tr>
          `);
        }
      }

      const propsTableHTML = `
        <h3 class="exam-section-title">1. Vlastnosti grafu (10 základních kritérií)</h3>
        <table class="exam-table exam-table-compact">
          <thead>
            <tr>
              <th>Vlastnost</th>
              <th>Ano / Ne / Typ</th>
              <th>Vlastnost</th>
              <th>Ano / Ne / Typ</th>
            </tr>
          </thead>
          <tbody>${propRows.join("")}</tbody>
        </table>
      `;

      // 2. Focus node X inspection table
      const fmtSet = (arr) =>
        arr && arr.length > 0 ? `{${arr.join(", ")}} (${arr.length})` : "∅ (0)";
      const nodeRowsData = [
        ["U⁻(" + focusLabel + ") — předchůdci", fmtSet(nodeInfo.predecessors)],
        ["U⁺(" + focusLabel + ") — následníci", fmtSet(nodeInfo.successors)],
        ["U(" + focusLabel + ") — sousedé", fmtSet(nodeInfo.neighbors)],
        [
          "H⁻(" + focusLabel + ") / H⁺(" + focusLabel + ") — vstupní / výstupní hrany",
          `${fmtSet(nodeInfo.inEdges)} / ${fmtSet(nodeInfo.outEdges)}`,
        ],
        ["H(" + focusLabel + ") — incidentní hrany", fmtSet(nodeInfo.incidentEdges)],
        [
          "Stupně d⁻ / d⁺ / d",
          `d⁻ = ${nodeInfo.inDegree}, d⁺ = ${nodeInfo.outDegree}, d = ${nodeInfo.degree}`,
        ],
        [
          "Nejtěžší / nejlehčí hrana uzlu " + focusLabel,
          `Max: ${nodeInfo.maxEdgeText} · Min: ${nodeInfo.minEdgeText}`,
        ],
      ];

      const nodeRowsHTML = nodeRowsData
        .map(([label, answer]) =>
          mode === "student"
            ? `<tr><td style="width:42%"><strong>${escapeHTML(label)}</strong></td><td class="blank-cell"></td></tr>`
            : `<tr><td style="width:42%"><strong>${escapeHTML(label)}</strong></td><td>${escapeHTML(answer)}</td></tr>`
        )
        .join("");

      const nodeTableHTML = `
        <h3 class="exam-section-title">2. Analýza vybraného uzlu ${escapeHTML(focusLabel)}</h3>
        <table class="exam-table exam-table-compact">
          <thead>
            <tr><th>Charakteristika uzlu ${escapeHTML(focusLabel)}</th><th>Výsledek</th></tr>
          </thead>
          <tbody>${nodeRowsHTML}</tbody>
        </table>
      `;

      // 3. Matrix section — query backend `/matrix` in BOTH Student and Teacher Key modes
      let matrixRes = null;
      try {
        matrixRes = await this._fetchMatrixCached(graph, matrixType, matrixPower);
      } catch (err) {
        matrixRes = { error: err.message || "Nepodařilo se načíst matici." };
      }

      const actualMatrixTitle = (matrixRes && matrixRes.title) || fallbackMatrixTitle;
      const skel = utils.getMatrixSkeleton(graph, matrixType);
      const fallbackCols =
        matrixType === "incidence"
          ? skel.colLabels.slice().sort(naturalCompare)
          : skel.colLabels;

      const rowLabels =
        (matrixRes && (matrixRes.row_labels || matrixRes.labels)) || skel.rowLabels;
      const colLabels =
        (matrixRes && (matrixRes.col_labels || matrixRes.labels)) || fallbackCols;
      const mat = matrixRes && (matrixRes.matrix || matrixRes.data);

      const rowCount = rowLabels.length;
      const colCount = colLabels.length;
      const headingSuffix = mode === "key" ? " (Autorské řešení)" : "";
      const noteHTML =
        matrixRes && matrixRes.note
          ? `<div class="alert ${
              matrixRes.has_negative_cycle ? "alert-error" : "alert-info"
            }" style="margin-bottom:8px">${escapeHTML(matrixRes.note)}</div>`
          : "";

      let matrixHTML = "";
      if (matrixRes && matrixRes.error) {
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}${headingSuffix}</h3>
          <div class="alert alert-error">Matici se nepodařilo načíst: ${escapeHTML(matrixRes.error)}</div>
        `;
      } else if (matrixRes && matrixRes.has_negative_cycle) {
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}${headingSuffix}</h3>
          ${noteHTML}
        `;
      } else if (colCount === 0 || rowCount === 0) {
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}${headingSuffix}</h3>
          ${noteHTML}
          <p class="exam-note">Graf neobsahuje žádné hrany — rozměr matice je ${rowCount} × ${colCount}.</p>
        `;
      } else if (rowCount <= MATRIX_MAX_ROWS && colCount <= MATRIX_MAX_COLS) {
        const head = `<tr><th></th>${colLabels
          .map((c) => `<th>${escapeHTML(c)}</th>`)
          .join("")}</tr>`;
        let body = "";
        if (mode === "student") {
          body = rowLabels
            .map(
              (r) =>
                `<tr><th>${escapeHTML(r)}</th>${colLabels
                  .map(() => `<td class="blank-cell matrix-cell"></td>`)
                  .join("")}</tr>`
            )
            .join("");
        } else {
          const safeMat = Array.isArray(mat) ? mat : [];
          body = rowLabels
            .map((r, i) => {
              const rowVals = Array.isArray(safeMat[i]) ? safeMat[i] : colLabels.map(() => "");
              return `<tr><th>${escapeHTML(r)}</th>${rowVals
                .map((v) => `<td class="matrix-cell">${escapeHTML(formatMatrixCell(v))}</td>`)
                .join("")}</tr>`;
            })
            .join("");
        }
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}${headingSuffix}</h3>
          ${noteHTML}
          <table class="exam-table exam-table-compact exam-matrix-table">
            <thead>${head}</thead>
            <tbody>${body}</tbody>
          </table>
        `;
      } else if (mode === "student") {
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}</h3>
          ${noteHTML}
          <p class="exam-note">Rozměr matice je ${rowCount} × ${colCount}. Zapište vybrané řádky / dotázané prvky níže:</p>
          <div class="exam-answer-lines">
            <div class="answer-line"></div>
            <div class="answer-line"></div>
            <div class="answer-line"></div>
          </div>
        `;
      } else {
        matrixHTML = `
          <h3 class="exam-section-title">3. ${escapeHTML(actualMatrixTitle)}${headingSuffix}</h3>
          ${noteHTML}
          <div class="exam-key-summary">Matice má rozměr ${rowCount} × ${colCount} — kompletní CSV matice je přiložena v ZIP balíčku písemky.</div>
        `;
      }

      if (mode === "key" && extremes) {
        matrixHTML += `
          <div class="exam-key-summary">
            <strong>Globální extrémy grafu (rychlá kontrola):</strong><br />
            Max. následníci: ${escapeHTML(extremes.maxSucc)} · Min. následníci: ${escapeHTML(extremes.minSucc)}<br />
            Max. předchůdci: ${escapeHTML(extremes.maxPred)} · Max. stupeň: ${escapeHTML(extremes.maxDeg)}<br />
            Nejtěžší hrana: ${escapeHTML(extremes.heaviestEdge)} · Nejlehčí hrana: ${escapeHTML(extremes.lightestEdge)}
          </div>
        `;
      }

      return {
        html: `${propsTableHTML}${nodeTableHTML}${matrixHTML}`,
        actualMatrixTitle,
      };
    }

    async _buildAlgorithmSection(graph, meta, algorithm, srcNode, tgtNode, mode) {
      const srcLabel = srcNode.label || srcNode.id;
      const tgtLabel = tgtNode.label || tgtNode.id;

      // Validate and solve in BOTH Student and Teacher Key modes
      let solveResult = null;
      try {
        solveResult = await this._fetchSolveCached(
          graph,
          algorithm,
          meta.needsSource ? srcNode.id : null,
          meta.needsTarget ? tgtNode.id : null
        );
      } catch (err) {
        solveResult = {
          valid: false,
          error: err.message || "Nepodařilo se spočítat řešení.",
        };
      }
      this.solveData = solveResult;

      if (!solveResult || solveResult.valid === false) {
        return {
          html: formatIncompatibilityMessage(solveResult && solveResult.error),
          finalStep: null,
        };
      }

      const aligned = buildAlignedTables(algorithm, graph, solveResult.table);
      let html = "";
      let finalStep = null;

      if (mode === "student") {
        let tableHTML = "";
        if (aligned.headers.length > 0) {
          if (
            aligned.isMatrix &&
            (aligned.studentRows.length > MATRIX_MAX_ROWS ||
              aligned.headers.length - 1 > MATRIX_MAX_COLS)
          ) {
            const dimR = aligned.studentRows.length;
            const dimC = aligned.headers.length - 1;
            tableHTML = `
              <h3 class="exam-section-title">Výpočtová tabulka</h3>
              <p class="exam-note">Rozměr matice vzdáleností je ${dimR} × ${dimC}. Zapište vybrané řádky / dotázané vzdálenosti níže:</p>
            `;
          } else if (aligned.isMatrix) {
            const headCells = aligned.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
            const bodyRows = aligned.studentRows
              .map(
                (row) =>
                  `<tr><th>${escapeHTML(row[0])}</th>${row
                    .slice(1)
                    .map(() => `<td class="blank-cell matrix-cell"></td>`)
                    .join("")}</tr>`
              )
              .join("");
            tableHTML = `
              <h3 class="exam-section-title">Výpočtová tabulka</h3>
              <table class="exam-table exam-table-compact exam-matrix-table">
                <thead><tr>${headCells}</tr></thead>
                <tbody>${bodyRows}</tbody>
              </table>
            `;
          } else {
            const headCells = aligned.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
            const bodyRows = aligned.studentRows
              .map(
                (row) =>
                  `<tr>${row
                    .map((cell, idx) => {
                      if (cell !== "" && cell !== null && cell !== undefined) {
                        return idx === 0
                          ? `<td><strong>${escapeHTML(cell)}</strong></td>`
                          : `<td>${escapeHTML(cell)}</td>`;
                      }
                      return `<td class="blank-cell"></td>`;
                    })
                    .join("")}</tr>`
              )
              .join("");
            tableHTML = `
              <h3 class="exam-section-title">Výpočtová tabulka</h3>
              <table class="exam-table">
                <thead><tr>${headCells}</tr></thead>
                <tbody>${bodyRows}</tbody>
              </table>
            `;
          }
        }

        html = `
          ${tableHTML}
          <h3 class="exam-section-title">${escapeHTML(
            meta.answerPrompt({ source: srcLabel, target: tgtLabel })
          )}</h3>
          <div class="exam-answer-lines">
            <div class="answer-line"></div>
            <div class="answer-line"></div>
            <div class="answer-line"></div>
          </div>
        `;
      } else {
        if (Array.isArray(solveResult.steps) && solveResult.steps.length > 0) {
          finalStep = solveResult.steps[solveResult.steps.length - 1];
        }

        let filledTableHTML = "";
        if (aligned.headers.length > 0) {
          if (
            aligned.isMatrix &&
            (aligned.keyRows.length > MATRIX_MAX_ROWS ||
              aligned.headers.length - 1 > MATRIX_MAX_COLS)
          ) {
            const dimR = aligned.keyRows.length;
            const dimC = aligned.headers.length - 1;
            filledTableHTML = `
              <h3 class="exam-section-title">Výsledná tabulka (Autorské řešení)</h3>
              <div class="exam-key-summary">Matice vzdáleností má rozměr ${dimR} × ${dimC} — kompletní CSV matice je přiložena v ZIP balíčku písemky.</div>
            `;
          } else if (aligned.isMatrix) {
            const headCells = aligned.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
            const bodyRows = aligned.keyRows
              .map(
                (row) =>
                  `<tr><th>${escapeHTML(row[0])}</th>${row
                    .slice(1)
                    .map((cell) => `<td class="matrix-cell">${escapeHTML(cell)}</td>`)
                    .join("")}</tr>`
              )
              .join("");
            filledTableHTML = `
              <h3 class="exam-section-title">Výsledná tabulka (Autorské řešení)</h3>
              <table class="exam-table exam-table-compact exam-matrix-table">
                <thead><tr>${headCells}</tr></thead>
                <tbody>${bodyRows}</tbody>
              </table>
            `;
          } else {
            const headCells = aligned.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
            const bodyRows = aligned.keyRows
              .map(
                (row) =>
                  `<tr>${row
                    .map((cell, idx) =>
                      idx === 0
                        ? `<td><strong>${escapeHTML(cell)}</strong></td>`
                        : `<td>${escapeHTML(cell)}</td>`
                    )
                    .join("")}</tr>`
              )
              .join("");
            filledTableHTML = `
              <h3 class="exam-section-title">Výsledná tabulka (Autorské řešení)</h3>
              <table class="exam-table exam-table-compact">
                <thead><tr>${headCells}</tr></thead>
                <tbody>${bodyRows}</tbody>
              </table>
            `;
          }
        }

        let extraSummaryLines = "";
        if (algorithm === "longest_path_dag" && solveResult.result && Array.isArray(solveResult.result.topological_order)) {
          extraSummaryLines += `<br />Topologické uspořádání: ${escapeHTML(
            solveResult.result.topological_order.join(" → ")
          )}.`;
        }
        if (algorithm === "max_flow" && solveResult.result) {
          const aug = solveResult.result.augmenting_paths;
          if (Array.isArray(aug) && aug.length > 0) {
            const augText = aug
              .map((p) => `${(p.path || []).join(" → ")} (δ = ${p.bottleneck})`)
              .join("; ");
            extraSummaryLines += `<br />Zlepšující cesty: ${escapeHTML(augText)}.`;
          }
          const mc = solveResult.result.min_cut;
          if (mc && Array.isArray(mc.S) && Array.isArray(mc.T)) {
            extraSummaryLines += `<br />Minimální řez: S = {${escapeHTML(
              mc.S.join(", ")
            )}}, T = {${escapeHTML(mc.T.join(", "))}}.`;
          }
        }

        html = `
          ${filledTableHTML}
          <h3 class="exam-section-title">Souhrn správného řešení</h3>
          <div class="exam-key-summary">
            <strong>${escapeHTML(solveResult.name || meta.title)}</strong><br />
            ${escapeHTML(solveResult.summary || "Výpočet úspěšně dokončen.")}${extraSummaryLines}
          </div>
        `;
      }

      return { html, finalStep };
    }
  }

  ExamBuilder.ALGO_META = ALGO_META;
  global.ExamBuilder = ExamBuilder;
})(window);
