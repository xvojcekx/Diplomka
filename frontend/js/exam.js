/**
 * Printable A4 Exam Sheet Builder for MENDELU Graph Studio (PEF MENDELU).
 * Supports Student Mode (blank worksheets) vs Teacher Key Mode (complete solved key),
 * Test 1 (10 properties, node X inspection & selected matrix) and all 14 algorithms.
 */
(function (global) {
  "use strict";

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
        `Pomocí Dijkstrova algoritmu nalezněte nejkratší cestu z počátečního uzlu <strong>${source}</strong> do všech ostatních uzlů zadaného ohodnoceného grafu. Zapište výsledné vzdálenosti <em>d(v)</em> a předchůdce <em>p(v)</em> do tabulky a uveďte konkrétní nejkratší cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong> včetně její celkové délky.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Vzdálenost d(v)", "Předchůdce p(v)", "Pořadí uzavření / poznámka"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Výsledná nejkratší cesta (${source} → ${target}) a celková délka:`,
    },
    bellman_ford: {
      title: "Bellman-Fordův algoritmus — Nejkratší cesty se zápornými vahami",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `Aplikujte Bellman-Fordův algoritmus na zadaný graf z počátečního uzlu <strong>${source}</strong>. Zaznamenejte výsledné vzdálenosti <em>d(v)</em> a předchůdce <em>p(v)</em> po dokončení relaxací. Ověřte existenci záporného cyklu a určete nejkratší cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Vzdálenost d(v)", "Předchůdce p(v)", "Relaxace"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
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
          headers: ["D"].concat(labels),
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
        `V zadaném orientovaném acyklickém grafu (DAG) určete nejdelší (kritickou) cestu z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>. Nejprve sestavte topologické uspořádání uzlů a následně vypočtěte maximální vzdálenosti <em>d(v)</em> a předchůdce <em>p(v)</em>.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Max. délka d(v)", "Předchůdce p(v)", "Poznámka"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Nejdelší cesta (${source} → ${target}) a její celková délka:`,
    },
    widest_path: {
      title: "Nejširší cesta (maximální propustnost / úzké hrdlo)",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `Nalezněte cestu s maximální propustností (nejširší cestu — největší minimální kapacitu hrany na cestě) z uzlu <strong>${source}</strong> do uzlu <strong>${target}</strong>. Do tabulky zapište dosažitelnou šířku <em>b(v)</em> a předchůdce <em>p(v)</em> pro jednotlivé uzly.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Max. šířka b(v)", "Předchůdce p(v)", "Poznámka"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
      }),
      answerPrompt: ({ source, target }) =>
        `Nejširší cesta (${source} → ${target}) a její propustnost (úzké hrdlo):`,
    },
    kruskal: {
      title: "Kruskalův algoritmus — Minimální kostra grafu (MST)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Pomocí Kruskalova algoritmu nalezněte minimální kostru (MST) zadaného souvislého ohodnoceného grafu. Seřaďte hrany neklesajícím způsobem podle vah, u každé hrany rozhodněte o jejím přijetí či zamítnutí (vznik cyklu) a vypočtěte celkovou váhu minimální kostry.`,
      blankTable: (graph) => {
        const count = Math.min(Math.max((graph.edges || []).length, 6), 14);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", ""]);
        return {
          headers: ["Krok", "Hrana (u — v)", "Váha w(e)", "Rozhodnutí (Přijata / Zamítnuta — cyklus)"],
          rows,
        };
      },
      answerPrompt: () => "Množina hran minimální kostry a celková váha w(T):",
    },
    prim: {
      title: "Primův (Jarníkův) algoritmus — Minimální kostra grafu",
      needsSource: true,
      needsTarget: false,
      prompt: ({ source }) =>
        `Pomocí Primova (Jarníkova) algoritmu nalezněte minimální kostru grafu počínaje uzlem <strong>${source}</strong>. Postupně zaznamenávejte přidávané hrany do kostry a na závěr spočítejte celkovou váhu výsledné minimální kostry.`,
      blankTable: (graph) => {
        const count = Math.max(1, (graph.nodes || []).length - 1);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", ""]);
        return {
          headers: ["Krok", "Přidaná hrana", "Váha", "Nově připojený uzel"],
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
        `Nalezněte maximální kostru (MaxST) zadaného souvislého ohodnoceného grafu. Seřaďte hrany sestupně podle vah, postupně zařazujte hrany nevytvářející cyklus a vypočtěte celkovou váhu maximální kostry.`,
      blankTable: (graph) => {
        const count = Math.min(Math.max((graph.edges || []).length, 6), 14);
        const rows = [];
        for (let i = 1; i <= count; i++) rows.push([String(i), "", "", ""]);
        return {
          headers: ["Krok", "Hrana (u — v)", "Váha w(e)", "Rozhodnutí (Přijata / Zamítnuta — cyklus)"],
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
        `Provedte prohledávání zadaného grafu do šířky (BFS) z počátečního uzlu <strong>${source}</strong> (při výběru sousedů postupujte abecedně). Zapište pořadí navštívení uzlů, vzdálenost v počtu hran (hloubku) a předchůdce v BFS stromu.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Pořadí návštěvy", "Vzdálenost (hloubka)", "Předchůdce v BFS stromu"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
      }),
      answerPrompt: ({ source }) => `Pořadí průchodu BFS od uzlu ${source}:`,
    },
    dfs: {
      title: "Prohledávání grafu do hloubky (DFS)",
      needsSource: true,
      needsTarget: false,
      prompt: ({ source }) =>
        `Provedte prohledávání zadaného grafu do hloubky (DFS) z počátečního uzlu <strong>${source}</strong> (při výběru sousedů postupujte abecedně). Zapište pořadí objevení uzlů, časy vstupu/výstupu a předchůdce v DFS stromu.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Pořadí objevení", "Vstup / Výstup", "Předchůdce v DFS stromu"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", "", ""]),
      }),
      answerPrompt: ({ source }) => `Pořadí průchodu DFS od uzlu ${source}:`,
    },
    topological_sort: {
      title: "Topologické uspořádání orientovaného acyklického grafu (DAG)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Ověřte, zda je zadaný orientovaný graf acyklický (DAG), a pomocí Kahnova algoritmu (postupného odebírání zdrojů se vstupním stupněm <em>d⁻(v) = 0</em>) určete jedno platné topologické uspořádání všech jeho uzlů.`,
      blankTable: (graph) => ({
        headers: ["Pořadí", "Vybraný uzel", "Původní d⁻(v)", "Snížené stupně sousedů"],
        rows: (graph.nodes || []).map((_, idx) => [String(idx + 1), "", "", ""]),
      }),
      answerPrompt: () => "Výsledné topologické uspořádání uzlů:",
    },
    max_flow: {
      title: "Maximální tok v síti (Ford-Fulkerson / Edmonds-Karp)",
      needsSource: true,
      needsTarget: true,
      prompt: ({ source, target }) =>
        `V zadané orientované síti s kapacitami hran nalezněte maximální tok ze zdroje <strong>${source}</strong> do spotřebiče <strong>${target}</strong> pomocí algoritmu Edmonds-Karp (hledání nejkratších zlepšujících cest). Zaznamenejte jednotlivé zlepšující cesty, jejich rezervu (úzké hrdlo) a určete velikost maximálního toku.`,
      blankTable: () => ({
        headers: ["Iterace", "Zlepšující cesta (s → t)", "Rezerva cesty Δ", "Průběžný tok |f|"],
        rows: [
          ["1", "", "", ""],
          ["2", "", "", ""],
          ["3", "", "", ""],
          ["4", "", "", ""],
          ["5", "", "", ""],
        ],
      }),
      answerPrompt: ({ source, target }) =>
        `Celková velikost maximálního toku z ${source} do ${target} a minimální řez:`,
    },
    bridges_articulations: {
      title: "Mosty a artikulace v neorientovaném grafu",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Analyzujte souvislost zadaného neorientovaného grafu. Určete všechny <strong>mosty</strong> (hrany, jejichž odstraněním vzroste počet komponent souvislosti) a všechny <strong>artikulace</strong> (uzly, jejichž odstraněním vzroste počet komponent). Své rozhodnutí zdůvodněte.`,
      blankTable: () => ({
        headers: ["Typ prvku", "Identifikované prvky (uzly / hrany)", "Počet komponent po odebrání"],
        rows: [
          ["Mosty (hrany)", "", ""],
          ["Artikulace (uzly)", "", ""],
        ],
      }),
      answerPrompt: () => "Stručné zdůvodnění (např. existence cyklů / 2-souvislé komponenty):",
    },
    bipartite: {
      title: "Test bipartitnosti grafu (2-obarvení uzlů)",
      needsSource: false,
      needsTarget: false,
      prompt: () =>
        `Rozhodněte, zda je zadaný graf <strong>bipartitní</strong>. Pokud ano, rozdělte množinu uzlů V na dvě disjunktní partity V₁ a V₂ tak, aby každá hrana spojovala uzel z V₁ s uzlem z V₂. Pokud graf bipartitní není, uveďte konkrétní lichý cyklus jako důkaz.`,
      blankTable: (graph) => ({
        headers: ["Uzel v", "Přiřazená partita (V₁ / V₂)", "Kontrola sousedů"],
        rows: (graph.nodes || []).map((n) => [n.label || n.id, "", ""]),
      }),
      answerPrompt: () => "Závěr (Bipartitní ANO / NE, partity V₁, V₂ nebo lichý cyklus):",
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
    return String(val);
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
    }

    getAlgoMeta(algo) {
      return ALGO_META[algo] || ALGO_META.dijkstra;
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
      this.graph = graph;
      this.algorithm = algorithm || this.algorithm;
      this.source = source || null;
      this.target = target || null;
      this.focusNode = focusNode || null;
      this.matrixType = matrixType || this.matrixType || "incidence";
      this.matrixPower = Number(matrixPower) || 3;
      this.examName = (examName || "Písemka 1").trim();
      this.group = (group || "A").trim().toUpperCase();
      this.mode = mode || this.mode;

      if (!graph || !graph.nodes || graph.nodes.length === 0) {
        this.sheet.innerHTML = `<div class="exam-empty-msg">Vygenerujte graf pomocí ovládací lišty výše nebo načtěte graf ve Studiu pro sestavení tiskové písemky A4.</div>`;
        return;
      }

      const nodes = graph.nodes;
      const srcId = this.source || nodes[0].id;
      const tgtId = this.target || nodes[nodes.length - 1].id;
      const focusId = this.focusNode || nodes[0].id;

      const srcNode = nodes.find((n) => String(n.id) === String(srcId)) || nodes[0];
      const tgtNode = nodes.find((n) => String(n.id) === String(tgtId)) || nodes[nodes.length - 1];
      const focusNodeObj = nodes.find((n) => String(n.id) === String(focusId)) || nodes[0];

      const srcLabel = srcNode.label || srcNode.id;
      const tgtLabel = tgtNode.label || tgtNode.id;
      const focusLabel = focusNodeObj.label || focusNodeObj.id;

      const meta = this.getAlgoMeta(this.algorithm);
      const matrixLabels = (global.GraphUtils && global.GraphUtils.MATRIX_LABELS) || {};
      const matrixTitleBase = matrixLabels[this.matrixType] || this.matrixType;
      const matrixTitle =
        this.matrixType === "adjacency_power"
          ? `Mocnina matice sousednosti A^${this.matrixPower}`
          : matrixTitleBase;

      const seedLabel = graph.seed !== null && graph.seed !== undefined ? String(graph.seed) : "vlastní";
      const modeStampClass = this.mode === "key" ? "is-key" : "is-student";
      const modeStampText = this.mode === "key" ? "AUTORSKÉ ŘEŠENÍ — KLÍČ" : "ZADÁNÍ";

      let bodySectionHTML = "";
      let finalStep = null;

      if (meta.isTest1) {
        bodySectionHTML = await this._buildTest1Section(graph, focusNodeObj, matrixTitle);
      } else {
        const algoOut = await this._buildAlgorithmSection(graph, meta, srcNode, tgtNode);
        bodySectionHTML = algoOut.html;
        finalStep = algoOut.finalStep;
      }

      const normA = this.examName.toLowerCase().replace(/[\s\-_]+/g, "");
      const normB = meta.title.toLowerCase().replace(/[\s\-_]+/g, "");
      const composedTitle =
        !normA || normB.startsWith(normA)
          ? meta.title
          : `${this.examName} — ${meta.title}`;

      this.sheet.innerHTML = `
        <header class="exam-header">
          <div class="exam-header-left">
            <div class="exam-institution">PEF MENDELU — TEORIE GRAFŮ</div>
            <h1 class="exam-title">${escapeHTML(composedTitle)}</h1>
          </div>
          <div class="exam-meta-right">
            <div class="exam-header-badges">
              <span class="exam-group-pill">SKUPINA ${escapeHTML(this.group)}</span>
              <span class="exam-mode-stamp ${modeStampClass}">${modeStampText}</span>
            </div>
            <div class="exam-meta-line">Seed: <strong>${escapeHTML(seedLabel)}</strong> · |V| = ${nodes.length}, |E| = ${(graph.edges || []).length}</div>
            <div class="exam-meta-line">${graph.directed ? "Orientovaný" : "Neorientovaný"} · ${graph.weighted ? "Ohodnocený" : "Neohodnocený"}</div>
          </div>
        </header>

        <div class="exam-prompt-box" contenteditable="true" title="Kliknutím můžete text zadání před tiskem upravit">
          ${meta.prompt({
            source: escapeHTML(srcLabel),
            target: escapeHTML(tgtLabel),
            focusNode: escapeHTML(focusLabel),
            matrixLabel: escapeHTML(matrixTitle),
          })}
        </div>

        <div class="exam-graph-box">
          <svg id="exam-graph-svg" viewBox="0 0 1000 600" xmlns="http://www.w3.org/2000/svg"></svg>
        </div>

        ${bodySectionHTML}
      `;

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

    async _buildTest1Section(graph, focusNodeObj, matrixTitle) {
      const utils = global.GraphUtils;
      const { ten } = utils.extractTenProperties(graph);
      const nodeInfo = utils.inspectNode(graph, focusNodeObj.id);
      const extremes = utils.computeGlobalExtremes(graph);
      const focusLabel = focusNodeObj.label || focusNodeObj.id;

      // Build paired 2-col properties table (5 rows × 4 cells)
      const propRows = [];
      for (let i = 0; i < 5; i++) {
        const left = ten[i];
        const right = ten[i + 5];
        if (this.mode === "student") {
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

      // Focus node X table
      const fmtSet = (arr) => (arr && arr.length > 0 ? `{${arr.join(", ")}} (${arr.length})` : "∅ (0)");
      const nodeRowsData = [
        ["U⁻(" + focusLabel + ") — předchůdci", fmtSet(nodeInfo.predecessors)],
        ["U⁺(" + focusLabel + ") — následníci", fmtSet(nodeInfo.successors)],
        ["U(" + focusLabel + ") — sousedé", fmtSet(nodeInfo.neighbors)],
        ["H⁻(" + focusLabel + ") / H⁺(" + focusLabel + ") — vstupní / výstupní hrany", `${fmtSet(nodeInfo.inEdges)} / ${fmtSet(nodeInfo.outEdges)}`],
        ["H(" + focusLabel + ") — incidentní hrany", fmtSet(nodeInfo.incidentEdges)],
        ["Stupně d⁻ / d⁺ / d", `d⁻ = ${nodeInfo.inDegree}, d⁺ = ${nodeInfo.outDegree}, d = ${nodeInfo.degree}`],
        ["Nejtěžší / nejlehčí hrana uzlu " + focusLabel, `Max: ${nodeInfo.maxEdgeText} · Min: ${nodeInfo.minEdgeText}`],
      ];

      const nodeRowsHTML = nodeRowsData
        .map(([label, answer]) =>
          this.mode === "student"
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

      // Matrix section
      let matrixHTML = "";
      if (this.mode === "student") {
        const skel = utils.getMatrixSkeleton(graph, this.matrixType);
        if (skel.rowLabels.length <= 12 && skel.colLabels.length <= 14) {
          const head = `<tr><th></th>${skel.colLabels.map((c) => `<th>${escapeHTML(c)}</th>`).join("")}</tr>`;
          const body = skel.rowLabels
            .map(
              (r) =>
                `<tr><th>${escapeHTML(r)}</th>${skel.colLabels
                  .map(() => `<td class="blank-cell matrix-cell"></td>`)
                  .join("")}</tr>`
            )
            .join("");
          matrixHTML = `
            <h3 class="exam-section-title">3. ${escapeHTML(matrixTitle)}</h3>
            <table class="exam-table exam-table-compact exam-matrix-table">
              <thead>${head}</thead>
              <tbody>${body}</tbody>
            </table>
          `;
        } else {
          matrixHTML = `
            <h3 class="exam-section-title">3. ${escapeHTML(matrixTitle)}</h3>
            <p class="exam-note">Rozměr matice je ${skel.rowLabels.length} × ${skel.colLabels.length}. Zapište vybrané řádky / dotázané prvky níže:</p>
            <div class="exam-answer-lines">
              <div class="answer-line"></div>
              <div class="answer-line"></div>
              <div class="answer-line"></div>
            </div>
          `;
        }
      } else {
        // Teacher Key: fetch matrix from backend
        let matData = null;
        try {
          matData = await global.API.queryMatrix(graph.id, {
            matrix_type: this.matrixType,
            power: this.matrixPower,
          });
        } catch (err) {
          matData = { error: err.message };
        }

        const mat = matData && (matData.matrix || matData.data);
        const rowLabels =
          (matData && (matData.row_labels || matData.labels)) ||
          utils.getMatrixSkeleton(graph, this.matrixType).rowLabels;
        const colLabels =
          (matData && (matData.col_labels || matData.labels)) ||
          utils.getMatrixSkeleton(graph, this.matrixType).colLabels;

        if (Array.isArray(mat) && mat.length > 0 && mat.length <= 16 && (mat[0] || []).length <= 18) {
          const head = `<tr><th></th>${colLabels.map((c) => `<th>${escapeHTML(c)}</th>`).join("")}</tr>`;
          const body = mat
            .map(
              (row, i) =>
                `<tr><th>${escapeHTML(rowLabels[i] ?? i)}</th>${row
                  .map((v) => `<td class="matrix-cell">${escapeHTML(formatMatrixCell(v))}</td>`)
                  .join("")}</tr>`
            )
            .join("");
          matrixHTML = `
            <h3 class="exam-section-title">3. ${escapeHTML(matrixTitle)} (Autorské řešení)</h3>
            <table class="exam-table exam-table-compact exam-matrix-table">
              <thead>${head}</thead>
              <tbody>${body}</tbody>
            </table>
          `;
        } else if (matData && matData.error) {
          matrixHTML = `<div class="alert alert-error">Matici se nepodařilo načíst: ${escapeHTML(matData.error)}</div>`;
        } else {
          matrixHTML = `
            <h3 class="exam-section-title">3. ${escapeHTML(matrixTitle)}</h3>
            <div class="exam-key-summary">Matice má rozměr ${rowLabels.length} × ${colLabels.length} — kompletní CSV matice je přiložena v ZIP balíčku písemky.</div>
          `;
        }

        // Global extremes summary for Teacher Key
        if (extremes) {
          matrixHTML += `
            <div class="exam-key-summary">
              <strong>Globální extrémy grafu (rychlá kontrola):</strong><br />
              Max. následníci: ${escapeHTML(extremes.maxSucc)} · Min. následníci: ${escapeHTML(extremes.minSucc)}<br />
              Max. předchůdci: ${escapeHTML(extremes.maxPred)} · Max. stupeň: ${escapeHTML(extremes.maxDeg)}<br />
              Nejtěžší hrana: ${escapeHTML(extremes.heaviestEdge)} · Nejlehčí hrana: ${escapeHTML(extremes.lightestEdge)}
            </div>
          `;
        }
      }

      return `${propsTableHTML}${nodeTableHTML}${matrixHTML}`;
    }

    async _buildAlgorithmSection(graph, meta, srcNode, tgtNode) {
      const srcLabel = srcNode.label || srcNode.id;
      const tgtLabel = tgtNode.label || tgtNode.id;

      let solveResult = null;
      if (this.mode === "key") {
        this.sheet.innerHTML = `<div class="exam-empty-msg">Generuji autorské řešení (klíč)…</div>`;
        try {
          solveResult = await global.API.solveGraph(graph.id, {
            algorithm: this.algorithm,
            source: meta.needsSource ? srcNode.id : null,
            target: meta.needsTarget ? tgtNode.id : null,
          });
        } catch (err) {
          solveResult = {
            valid: false,
            error: err.message || "Nepodařilo se spočítat řešení.",
          };
        }
      }
      this.solveData = solveResult;

      let html = "";
      let finalStep = null;

      if (this.mode === "student") {
        const blank = meta.blankTable(graph);
        const headCells = blank.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
        const bodyRows = blank.rows
          .map(
            (row) =>
              `<tr>${row
                .map((cell, idx) =>
                  idx === 0 && cell !== ""
                    ? `<td><strong>${escapeHTML(cell)}</strong></td>`
                    : `<td class="blank-cell">${escapeHTML(cell)}</td>`
                )
                .join("")}</tr>`
          )
          .join("");

        html = `
          <h3 class="exam-section-title">Výpočtová tabulka</h3>
          <table class="exam-table">
            <thead><tr>${headCells}</tr></thead>
            <tbody>${bodyRows}</tbody>
          </table>
          <h3 class="exam-section-title">${escapeHTML(meta.answerPrompt({ source: srcLabel, target: tgtLabel }))}</h3>
          <div class="exam-answer-lines">
            <div class="answer-line"></div>
            <div class="answer-line"></div>
            <div class="answer-line"></div>
          </div>
        `;
      } else if (solveResult && solveResult.valid) {
        if (Array.isArray(solveResult.steps) && solveResult.steps.length > 0) {
          finalStep = solveResult.steps[solveResult.steps.length - 1];
        }
        let filledTableHTML = "";
        if (solveResult.table && Array.isArray(solveResult.table.headers) && solveResult.table.headers.length > 0) {
          const headCells = solveResult.table.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
          const bodyRows = (solveResult.table.rows || [])
            .map((row) => `<tr>${row.map((cell) => `<td>${escapeHTML(cell)}</td>`).join("")}</tr>`)
            .join("");
          filledTableHTML = `
            <h3 class="exam-section-title">Výsledná tabulka (Autorské řešení)</h3>
            <table class="exam-table exam-table-compact">
              <thead><tr>${headCells}</tr></thead>
              <tbody>${bodyRows}</tbody>
            </table>
          `;
        }

        html = `
          ${filledTableHTML}
          <h3 class="exam-section-title">Souhrn správného řešení</h3>
          <div class="exam-key-summary">
            <strong>${escapeHTML(solveResult.name || meta.title)}</strong><br />
            ${escapeHTML(solveResult.summary || "Výpočet úspěšně dokončen.")}
          </div>
        `;
      } else {
        html = `
          <div class="alert alert-error">
            <strong>Algoritmus nelze na tento graf použít:</strong> ${escapeHTML(
              (solveResult && solveResult.error) || "Neplatný vstupní graf pro zvolenou úlohu."
            )}
          </div>
        `;
      }

      return { html, finalStep };
    }
  }

  ExamBuilder.ALGO_META = ALGO_META;
  global.ExamBuilder = ExamBuilder;
})(window);
