/**
 * Main SPA State & View Controller for MENDELU Graph Studio (PEF MENDELU).
 * Connects Studio, Printable Exam Sheet (A4), and Library & Export views.
 */
(function (global) {
  "use strict";

  const state = {
    activeView: "studio",
    graph: null,
    selectedNodeId: null,
    lastPresetId: null,
    presets: [],
    samples: [],
    tags: [],
    library: [],
    selectedIds: new Set(),
    solveResult: null,
    currentStepIndex: 0,
    isPlaying: false,
    playTimer: null,
    examMode: "student",
    edgeModal: null, // { mode: "add", sourceId, targetId } | { mode: "edit", edgeId }
    lastMatrixGraphId: null,
  };

  let canvas = null;
  let examBuilder = null;

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function getUtils() {
    return global.GraphUtils;
  }

  function escapeHTML(str) {
    return getUtils().escapeHTML(str);
  }

  function showToast(message, isError = false) {
    const container = $("#toast-container");
    while (container.children.length >= 2) {
      container.firstElementChild.remove();
    }
    const toast = document.createElement("div");
    toast.className = `toast${isError ? " is-error" : ""}`;
    toast.title = "Kliknutím zavřete upozornění";
    toast.textContent = message;
    const dismiss = () => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.18s ease";
      setTimeout(() => toast.remove(), 200);
    };
    toast.addEventListener("click", dismiss);
    container.appendChild(toast);
    setTimeout(dismiss, 3200);
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    try {
      const d = new Date(isoStr);
      if (isNaN(d.getTime())) return isoStr;
      return d.toLocaleString("cs-CZ", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch (_) {
      return isoStr;
    }
  }

  function sanitizeFilename(name, ext) {
    const base = (name || "graf")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-zA-Z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "")
      .toLowerCase();
    return `${base || "graf"}.${ext}`;
  }

  function sanitizeTitleToken(name, fallback) {
    const clean = (name || fallback)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-zA-Z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "");
    return clean || fallback;
  }

  function normalizeGroupCode(raw) {
    let g = String(raw || "").trim();
    g = g.replace(/^skupina[\s:\-_]+/i, "").trim();
    return g || "A";
  }

  function incrementAlphaCode(str) {
    const isLower = str === str.toLowerCase();
    const chars = str.toUpperCase().split("");
    let carry = 1;
    for (let i = chars.length - 1; i >= 0 && carry; i--) {
      const code = chars[i].charCodeAt(0) - 65 + carry;
      if (code >= 26) {
        chars[i] = "A";
        carry = 1;
      } else {
        chars[i] = String.fromCharCode(65 + code);
        carry = 0;
      }
    }
    if (carry) chars.unshift("A");
    const out = chars.join("");
    return isLower ? out.toLowerCase() : out;
  }

  function incrementGroupCode(raw) {
    const trimmed = String(raw || "").trim().replace(/^skupina[\s:\-_]+/i, "").trim();
    if (!trimmed) return "A";
    if (/^\d+$/.test(trimmed)) return String(Number(trimmed) + 1);
    if (/^[A-Za-z]+$/.test(trimmed)) return incrementAlphaCode(trimmed);
    const match = trimmed.match(/^(.*?)(\d+)$/);
    if (match) return `${match[1]}${Number(match[2]) + 1}`;
    return `${trimmed}2`;
  }

  /* =========================================================================
     View & Subtab Navigation
     ========================================================================= */
  function switchView(viewName) {
    state.activeView = viewName;
    $$(".nav-tab").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.view === viewName);
    });
    $$(".view-section").forEach((sec) => {
      sec.classList.toggle("is-active", sec.id === `view-${viewName}`);
    });

    if (viewName === "library") {
      refreshLibrary();
    } else if (viewName === "exam") {
      syncExamSelectors();
      renderExamView();
    }
  }

  function switchSubtab(group, target) {
    const groupEl = document.querySelector(`.subtabs[data-subtab-group="${group}"]`);
    if (!groupEl) return;
    groupEl.querySelectorAll(".subtab").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.subtab === target);
    });
    const panel = groupEl.closest(".panel");
    if (!panel) return;
    panel.querySelectorAll(".subtab-pane").forEach((pane) => {
      pane.classList.toggle("is-active", pane.id === `${group}-${target}`);
    });

    if (group === "right" && target === "matrices" && state.graph && state.graph.nodes.length > 0) {
      if (state.lastMatrixGraphId !== state.graph.id) {
        loadSelectedMatrix();
      }
    }
  }

  function bindSubtabs() {
    $$(".subtabs").forEach((groupEl) => {
      const group = groupEl.dataset.subtabGroup;
      groupEl.addEventListener("click", (e) => {
        const btn = e.target.closest(".subtab");
        if (!btn) return;
        switchSubtab(group, btn.dataset.subtab);
      });
    });
  }

  /* =========================================================================
     Active Graph Management
     ========================================================================= */
  function setActiveGraph(graph, { resetAlgo = true } = {}) {
    state.graph = graph;
    state.lastMatrixGraphId = null;

    if (resetAlgo) {
      stopPlayback();
      state.solveResult = null;
      state.currentStepIndex = 0;
      $("#algo-player").classList.add("is-hidden");
      $("#algo-output").innerHTML = `<p class="muted-state">Vyberte algoritmus a klikněte na „Spustit &amp; krokovat“.</p>`;
      $("#grader-result").innerHTML = "";
      $("#bst-result").innerHTML = "";
      $("#filter-result").innerHTML = "";
      $("#walks-result").innerHTML = "";
    }

    const hasGraph = Boolean(graph && Array.isArray(graph.nodes));
    const hasNodes = hasGraph && graph.nodes.length > 0;

    $("#canvas-empty-state").classList.toggle("is-hidden", hasGraph);

    // Controls requiring any loaded graph (even empty canvas)
    const graphButtons = [
      "#btn-save-layout",
      "#btn-export-png",
      "#btn-export-svg",
      "#btn-export-tg",
      "#btn-export-analysis-txt",
      "#btn-copy-tg",
      "#btn-download-tg-panel",
    ];
    graphButtons.forEach((sel) => {
      const el = $(sel);
      if (el) el.disabled = !hasGraph;
    });
    $$("[data-edit-mode]").forEach((btn) => {
      btn.disabled = !hasGraph;
    });

    // Controls requiring at least 1 node
    const nodeButtons = [
      "#btn-run-algo",
      "#btn-grade",
      "#btn-bst-check",
      "#btn-bst-insert",
      "#btn-bst-delete",
      "#btn-filter-run",
      "#btn-walks-run",
      "#btn-matrix-query",
      "#btn-export-matrices-zip",
      "#btn-exam-print",
      "#btn-exam-zip",
    ];
    nodeButtons.forEach((sel) => {
      const el = $(sel);
      if (el) el.disabled = !hasNodes;
    });
    $$("[data-layout]").forEach((btn) => {
      btn.disabled = !hasNodes;
    });

    if (!hasGraph) {
      state.selectedNodeId = null;
      $("#active-graph-pill").textContent = "Žádný aktivní graf";
      $("#canvas-graph-title").textContent = "Interaktivní plátno";
      $("#canvas-seed-badge").classList.add("is-hidden");
      $("#canvas-type-badge").classList.add("is-hidden");
      $("#tg-code-preview").innerHTML = `<code>// Žádný načtený graf</code>`;
      $("#node-inspector-body").innerHTML = `<p class="muted-state">Načtěte graf nebo klikněte na uzel na plátně.</p>`;
      $("#properties-grid-wrap").innerHTML = `<p class="muted-state">Načtěte graf pro zobrazení vlastností.</p>`;
      $("#global-extremes-box").innerHTML = `<p class="muted-text">Načtěte graf pro výpočet extrémů.</p>`;
      $("#matrix-query-answer").classList.add("is-hidden");
      $("#matrix-stats-strip").classList.add("is-hidden");
      $("#matrix-table-container").innerHTML = `<p class="muted-state">Načtěte graf pro zobrazení a dotazování matic.</p>`;
      canvas.setGraph(null);
      return;
    }

    if (
      !state.selectedNodeId ||
      !graph.nodes.some((n) => String(n.id) === String(state.selectedNodeId))
    ) {
      state.selectedNodeId = graph.nodes[0] ? String(graph.nodes[0].id) : null;
    }

    $("#active-graph-pill").textContent = `${graph.title || "Graf"} (${graph.nodes.length}u / ${graph.edges.length}h)`;
    $("#canvas-graph-title").textContent = graph.title || "Graf bez názvu";

    const seedBadge = $("#canvas-seed-badge");
    if (graph.seed !== null && graph.seed !== undefined) {
      seedBadge.textContent = `Seed: ${graph.seed}`;
      seedBadge.classList.remove("is-hidden");
    } else {
      seedBadge.classList.add("is-hidden");
    }

    const typeBadge = $("#canvas-type-badge");
    typeBadge.textContent = `${graph.directed ? "Orientovaný" : "Neorientovaný"} · ${graph.weighted ? "Ohodnocený" : "Neohodnocený"}`;
    typeBadge.classList.remove("is-hidden");

    canvas.setGraph(graph);
    canvas.setSelectedNode(state.selectedNodeId);

    populateNodeSelectors();
    syncExamParamsFromGraph(graph);
    renderInspectorTab(graph);
    syncMatrixAxisSelectors();
    $("#tg-code-preview").innerHTML = `<code>${escapeHTML(graph.tg_source || "// Prázdný zdrojový kód .tg")}</code>`;

    // If Matrices tab is currently open, refresh matrix immediately
    const matricesPane = $("#right-matrices");
    if (matricesPane && matricesPane.classList.contains("is-active") && hasNodes) {
      loadSelectedMatrix();
    } else if (!hasNodes) {
      $("#matrix-query-answer").classList.add("is-hidden");
      $("#matrix-stats-strip").classList.add("is-hidden");
      $("#matrix-table-container").innerHTML = `<p class="muted-state">Prázdný graf — kliknutím na plátno přidejte uzly.</p>`;
    }

    if (state.activeView === "exam") {
      syncExamSelectors();
      renderExamView();
    }
  }

  function populateNodeSelectors() {
    const nodes = (state.graph && state.graph.nodes) || [];
    const optionsHTML = nodes
      .map((n) => `<option value="${escapeHTML(n.id)}">${escapeHTML(n.label || n.id)}</option>`)
      .join("");

    const selectorIds = [
      "#algo-source",
      "#algo-target",
      "#grader-source",
      "#grader-target",
      "#walks-source",
      "#walks-target",
      "#inspector-node-select",
      "#exam-source-select",
      "#exam-target-select",
      "#exam-focus-node-select",
    ];

    selectorIds.forEach((sel) => {
      const selectEl = $(sel);
      if (!selectEl) return;
      const prevVal = selectEl.value;
      selectEl.innerHTML = optionsHTML;
      if (nodes.length > 0) {
        if (sel === "#inspector-node-select" && state.selectedNodeId) {
          selectEl.value = state.selectedNodeId;
        } else if (
          prevVal &&
          nodes.some((n) => String(n.id) === String(prevVal)) &&
          !(sel.includes("target") && nodes.length > 1 && String(prevVal) === String(nodes[0].id))
        ) {
          selectEl.value = prevVal;
        } else if (sel.includes("target")) {
          selectEl.value = nodes[nodes.length - 1].id;
        } else {
          selectEl.value = nodes[0].id;
        }
      }
    });

    updateAlgoNodeVisibility();
    updateGraderNodeVisibility();
  }

  function updateAlgoNodeVisibility() {
    const algo = $("#algo-select").value;
    const needs = getUtils().ALGO_NEEDS[algo] || { source: false, target: false };
    $("#algo-source").disabled = !needs.source;
    $("#algo-target").disabled = !needs.target;
    $("#algo-node-selectors").classList.toggle("is-hidden", !needs.source && !needs.target);
  }

  function updateGraderNodeVisibility() {
    const task = $("#grader-task").value;
    const needsNodes = task === "shortest_path";
    $("#grader-node-selectors").classList.toggle("is-hidden", !needsNodes);
  }

  /* =========================================================================
     Left Panel: Presets, Generator, Empty Canvas, Import .tg
     ========================================================================= */
  async function loadPresets() {
    const container = $("#presets-list");
    try {
      state.presets = await global.API.getPresets();
      if (state.presets.length === 0) {
        container.innerHTML = `<p class="muted-state">Žádné šablony nejsou k dispozici.</p>`;
        return;
      }
      container.innerHTML = state.presets
        .map(
          (p) => `
          <button type="button" class="preset-card" data-preset-id="${escapeHTML(p.id)}">
            <div class="preset-card-top">
              <span class="preset-card-title">${escapeHTML(p.name || p.title || p.id)}</span>
              <span class="badge badge-ice">${escapeHTML(p.default_algorithm || p.algorithm || "graf")}</span>
            </div>
            <p class="preset-card-desc">${escapeHTML(p.description || "")}</p>
          </button>
        `
        )
        .join("");
    } catch (err) {
      container.innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
    }
  }

  async function launchPreset(presetId) {
    try {
      const graph = await global.API.createFromPreset(presetId);
      state.lastPresetId = presetId;
      setActiveGraph(graph);
      refreshLibraryCount();

      const preset = state.presets.find((p) => p.id === presetId);
      const recommendedAlgo = (preset && (preset.default_algorithm || preset.algorithm)) || "dijkstra";

      if (presetId === "bst_tree" || recommendedAlgo === "bst") {
        switchSubtab("right", "algorithms");
        const bstCard = $("#bst-card");
        if (bstCard) bstCard.open = true;
        await runBSTOperation("check");
        const bstAlgo = getUtils().ALGO_NEEDS[recommendedAlgo] ? recommendedAlgo : "bfs";
        $("#algo-select").value = bstAlgo;
        $("#exam-algo-select").value = bstAlgo;
        updateAlgoNodeVisibility();
        await runSelectedAlgorithm();
      } else if (getUtils().ALGO_NEEDS[recommendedAlgo]) {
        $("#algo-select").value = recommendedAlgo;
        $("#exam-algo-select").value = recommendedAlgo;
        updateAlgoNodeVisibility();
        await runSelectedAlgorithm();
      }
      showToast(`Načtena šablona: ${graph.title}`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function loadSamples() {
    const select = $("#sample-select");
    try {
      state.samples = await global.API.getSamples();
      const opts = state.samples
        .map((item) => {
          const fname = typeof item === "string" ? item : item && item.filename ? item.filename : "";
          if (!fname) return "";
          const label =
            typeof item === "object" && item && item.size
              ? `${fname} (${item.size} B)`
              : fname;
          return `<option value="${escapeHTML(fname)}">${escapeHTML(label)}</option>`;
        })
        .filter(Boolean)
        .join("");
      select.innerHTML = `<option value="">— Vyberte vzorový soubor .tg —</option>${opts}`;
    } catch (_) {
      select.innerHTML = `<option value="">(Nelze načíst vzorové soubory)</option>`;
    }
  }

  function bindLeftPanelEvents() {
    $("#presets-list").addEventListener("click", (e) => {
      const card = e.target.closest(".preset-card");
      if (!card) return;
      launchPreset(card.dataset.presetId);
    });

    $("#btn-quick-start").addEventListener("click", () => {
      const firstId = (state.presets[0] && state.presets[0].id) || "dijkstra";
      launchPreset(firstId);
    });

    // Generator form submit
    $("#generator-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("#generator-error");
      errBox.classList.add("is-hidden");

      const fd = new FormData(e.target);
      const seedRaw = String(fd.get("seed") || "").trim();
      const config = {
        count: Number(fd.get("count")) || 1,
        node_count_min: Number(fd.get("node_count_min")) || 7,
        node_count_max: Number(fd.get("node_count_max")) || 7,
        edge_count_min: Number(fd.get("edge_count_min")) || 0,
        edge_count_max: Number(fd.get("edge_count_max")) || 0,
        weight_min: Number(fd.get("weight_min")),
        weight_max: Number(fd.get("weight_max")),
        directed: fd.get("directed") === "on",
        weighted: fd.get("weighted") === "on",
        connected: fd.get("connected") === "on",
        acyclic: fd.get("acyclic") === "on",
        bipartite: fd.get("bipartite") === "on",
        complete: fd.get("complete") === "on",
        unique_weights: fd.get("unique_weights") === "on",
        allow_negative_edge: fd.get("allow_negative_edge") === "on",
        force_bridge: fd.get("force_bridge") === "on",
        allow_loops: fd.get("allow_loops") === "on",
        allow_multiedges: fd.get("allow_multiedges") === "on",
        seed: seedRaw !== "" ? Number(seedRaw) : null,
        title: String(fd.get("title") || "").trim(),
        tag: String(fd.get("tag") || "").trim(),
      };

      const btn = $("#btn-generate");
      btn.disabled = true;
      btn.textContent = "Generuji…";
      try {
        const res = await global.API.generateGraphs(config);
        const graphs = res.graphs || (Array.isArray(res) ? res : [res]);
        if (graphs.length > 0) {
          state.lastPresetId = null;
          setActiveGraph(graphs[0]);
          refreshLibraryCount();
          showToast(
            graphs.length === 1
              ? `Vygenerován graf: ${graphs[0].title}`
              : graphs.length >= 2 && graphs.length <= 4
              ? `Vygenerovány ${graphs.length} grafy (první otevřen ve Studiu).`
              : `Vygenerováno ${graphs.length} grafů (první otevřen ve Studiu).`
          );
        }
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("is-hidden");
      } finally {
        btn.disabled = false;
        btn.textContent = "Vygenerovat graf";
      }
    });

    // Empty Canvas button
    $("#btn-empty-canvas").addEventListener("click", async () => {
      const form = $("#generator-form");
      const fd = new FormData(form);
      const directed = fd.get("directed") === "on";
      const weighted = fd.get("weighted") === "on";
      const title = String(fd.get("title") || "").trim() || "Vlastní graf";
      const tag = String(fd.get("tag") || "").trim() || "Ruční návrh";

      const btn = $("#btn-empty-canvas");
      btn.disabled = true;
      try {
        const graph = await global.API.createEmptyGraph({ title, tag, directed, weighted });
        state.lastPresetId = null;
        setActiveGraph(graph);
        setEditModeUI("add-node");
        refreshLibraryCount();
        showToast("Prázdné plátno připraveno — kliknutím na plochu přidáte první uzly.");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
      }
    });

    // Import MENDELU sample
    $("#btn-import-sample").addEventListener("click", async () => {
      const filename = $("#sample-select").value;
      if (!filename) {
        showToast("Vyberte prosím vzorový soubor .tg.", true);
        return;
      }
      try {
        const graph = await global.API.importSample(filename);
        state.lastPresetId = null;
        setActiveGraph(graph);
        refreshLibraryCount();
        showToast(`Načten vzorový soubor ${filename}`);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    // File upload .tg
    $("#tg-file-input").addEventListener("change", (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      $("#tg-file-name").textContent = file.name;
      const reader = new FileReader();
      reader.onload = () => {
        $("#import-tg-text").value = String(reader.result || "");
        const baseName = file.name.replace(/\.[^.]+$/, "");
        if (baseName) $("#import-tg-title").value = baseName;
      };
      reader.readAsText(file, "utf-8");
    });

    // Import .tg form
    $("#import-tg-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("#import-error");
      errBox.classList.add("is-hidden");

      const tg_text = $("#import-tg-text").value.trim();
      if (!tg_text) {
        errBox.textContent = "Vložte prosím zdrojový kód .tg nebo nahrajte soubor.";
        errBox.classList.remove("is-hidden");
        return;
      }

      try {
        const graph = await global.API.importTG({
          tg_text,
          title: $("#import-tg-title").value.trim() || "Importovaný graf (.tg)",
          tag: $("#import-tg-tag").value.trim() || "Import .tg",
        });
        state.lastPresetId = null;
        setActiveGraph(graph);
        refreshLibraryCount();
        showToast(`Graf „${graph.title}“ úspěšně importován.`);
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("is-hidden");
      }
    });
  }

  /* =========================================================================
     Center Panel: Canvas Toolbar, Editing, Exports & Algorithm Player
     ========================================================================= */
  function setEditModeUI(mode) {
    canvas.setMode(mode);
    $$("[data-edit-mode]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.editMode === mode);
    });

    const banner = $("#edit-mode-banner");
    const hints = {
      select: "",
      "add-node": "Režim přidání uzlu: klikněte na volné místo na plátně.",
      "add-edge": "Režim přidání hrany: klikněte nejprve na počáteční uzel a poté na cílový uzel.",
      delete: "Režim mazání: klikněte na uzel nebo hranu pro jejich odstranění z grafu.",
    };
    if (hints[mode]) {
      banner.textContent = hints[mode];
      banner.classList.remove("is-hidden");
    } else {
      banner.classList.add("is-hidden");
    }
  }

  function generateNextNodeId(nodes) {
    const existing = new Set(nodes.map((n) => String(n.id)));
    const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    for (let i = 0; i < letters.length; i++) {
      if (!existing.has(letters[i])) return letters[i];
    }
    let idx = 1;
    while (existing.has(`V${idx}`)) idx++;
    return `V${idx}`;
  }

  function generateNextEdgeId(edges) {
    const existing = new Set(edges.map((e) => String(e.id)));
    let idx = 1;
    while (existing.has(`h${idx}`)) idx++;
    return `h${idx}`;
  }

  async function persistStructure(nodes, edges, weightedOverride = null) {
    if (!state.graph) return;
    try {
      const updated = await global.API.updateStructure(state.graph.id, {
        nodes,
        edges,
        directed: state.graph.directed,
        weighted: weightedOverride !== null ? weightedOverride : state.graph.weighted,
      });
      setActiveGraph(updated, { resetAlgo: true });
      refreshLibraryCount();
    } catch (err) {
      showToast(`Chyba při úpravě grafu: ${err.message}`, true);
    }
  }

  async function saveCurrentLayout(silent = false) {
    if (!state.graph) return;
    try {
      const positions = canvas.getPositions();
      const updated = await global.API.updateLayout(state.graph.id, { positions });
      state.graph = updated;
      if (!silent) showToast("Rozložení uzlů bylo uloženo.");
    } catch (err) {
      if (!silent) showToast(err.message, true);
    }
  }

  function openAddEdgeWeightModal(sourceId, targetId) {
    state.edgeModal = { mode: "add", sourceId, targetId };
    $("#edge-modal-title").textContent = "Nová hrana";
    $("#edge-modal-desc").textContent = `Hrana ${sourceId} ${state.graph.directed ? "→" : "—"} ${targetId}: zadejte váhu hrany.`;
    $("#edge-weight-input").value = "1";
    $("#btn-edge-modal-submit").textContent = "Přidat hranu";
    $("#edge-weight-modal").classList.remove("is-hidden");
    setTimeout(() => {
      const inp = $("#edge-weight-input");
      inp.focus();
      inp.select();
    }, 30);
  }

  function openEditEdgeWeightModal(edgeId) {
    if (!state.graph) return;
    const edge = (state.graph.edges || []).find((e) => String(e.id) === String(edgeId));
    if (!edge) return;
    state.edgeModal = { mode: "edit", edgeId: edge.id };
    $("#edge-modal-title").textContent = `Upravit váhu hrany (${edge.label || edge.id})`;
    $("#edge-modal-desc").textContent = `Hrana ${edge.source} ${state.graph.directed ? "→" : "—"} ${edge.target}: zadejte novou váhu.`;
    $("#edge-weight-input").value =
      edge.weight !== null && edge.weight !== undefined ? String(edge.weight) : "1";
    $("#btn-edge-modal-submit").textContent = "Uložit váhu";
    $("#edge-weight-modal").classList.remove("is-hidden");
    setTimeout(() => {
      const inp = $("#edge-weight-input");
      inp.focus();
      inp.select();
    }, 30);
  }

  function closeEdgeWeightModal() {
    state.edgeModal = null;
    $("#edge-weight-modal").classList.add("is-hidden");
    if (canvas && typeof canvas.clearEdgeSource === "function") {
      canvas.clearEdgeSource();
    }
  }

  function bindCanvasEvents() {
    canvas = new global.GraphCanvas($("#graph-svg"), $("#graph-canvas-wrap"), {
      onLayoutChange: () => {
        saveCurrentLayout(true);
      },
      onZoomChange: (pct) => {
        const readout = $("#btn-zoom-reset");
        if (readout) readout.textContent = `${pct}%`;
      },
      onSelectNode: (nodeId) => {
        if (!state.graph) return;
        state.selectedNodeId = String(nodeId);
        const sel = $("#inspector-node-select");
        if (sel) sel.value = state.selectedNodeId;
        renderSelectedNodeCard(state.graph, state.selectedNodeId);
        switchSubtab("right", "inspector");
      },
      onEditEdgeWeight: (edgeId) => {
        openEditEdgeWeightModal(edgeId);
      },
      onAddNode: (x, y) => {
        if (!state.graph) return;
        const nextId = generateNextNodeId(state.graph.nodes);
        const nodes = state.graph.nodes.concat([{ id: nextId, label: nextId, x, y }]);
        persistStructure(nodes, state.graph.edges);
        showToast(`Přidán uzel ${nextId}`);
      },
      onEdgeSourceSelected: (sourceId) => {
        const banner = $("#edit-mode-banner");
        banner.textContent = `Vybrán počáteční uzel ${sourceId} — nyní klikněte na cílový uzel.`;
      },
      onAddEdge: (sourceId, targetId) => {
        if (!state.graph) return;
        if (state.graph.weighted) {
          openAddEdgeWeightModal(sourceId, targetId);
        } else {
          const eid = generateNextEdgeId(state.graph.edges);
          const edges = state.graph.edges.concat([
            { id: eid, source: sourceId, target: targetId, weight: null, label: eid },
          ]);
          persistStructure(state.graph.nodes, edges);
          showToast(`Přidána hrana ${sourceId} ${state.graph.directed ? "→" : "—"} ${targetId}`);
        }
      },
      onDeleteNode: (nodeId) => {
        if (!state.graph) return;
        const nodes = state.graph.nodes.filter((n) => String(n.id) !== String(nodeId));
        const edges = state.graph.edges.filter(
          (e) => String(e.source) !== String(nodeId) && String(e.target) !== String(nodeId)
        );
        persistStructure(nodes, edges);
        showToast(`Uzel ${nodeId} byl odstraněn.`);
      },
      onDeleteEdge: (edgeId) => {
        if (!state.graph) return;
        const edges = state.graph.edges.filter((e) => String(e.id) !== String(edgeId));
        persistStructure(state.graph.nodes, edges);
        showToast(`Hrana ${edgeId} byla odstraněna.`);
      },
    });

    // Edge weight modal (add + edit)
    $("#btn-edge-modal-cancel").addEventListener("click", closeEdgeWeightModal);
    $("#edge-weight-modal").addEventListener("click", (e) => {
      if (e.target === $("#edge-weight-modal")) closeEdgeWeightModal();
    });
    $("#edge-weight-form").addEventListener("submit", (e) => {
      e.preventDefault();
      if (!state.graph || !state.edgeModal) return;
      const weight = Number($("#edge-weight-input").value);
      if (Number.isNaN(weight)) {
        showToast("Zadejte platné číslo jako váhu hrany.", true);
        return;
      }

      if (state.edgeModal.mode === "add") {
        const { sourceId, targetId } = state.edgeModal;
        const eid = generateNextEdgeId(state.graph.edges);
        const edges = state.graph.edges.concat([
          { id: eid, source: sourceId, target: targetId, weight, label: eid },
        ]);
        closeEdgeWeightModal();
        persistStructure(state.graph.nodes, edges);
        showToast(`Přidána hrana ${sourceId} ${state.graph.directed ? "→" : "—"} ${targetId} (váha ${weight})`);
      } else if (state.edgeModal.mode === "edit") {
        const targetEdgeId = String(state.edgeModal.edgeId);
        const edges = state.graph.edges.map((ed) =>
          String(ed.id) === targetEdgeId ? Object.assign({}, ed, { weight }) : ed
        );
        closeEdgeWeightModal();
        persistStructure(state.graph.nodes, edges, true);
        showToast(`Váha hrany ${targetEdgeId} aktualizována na ${weight}.`);
      }
    });

    // Layout buttons (circle, force, layered, bipartite, tree)
    $$("[data-layout]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!state.graph) return;
        const layoutType = btn.dataset.layout;
        canvas.applyLayout(layoutType);
        await saveCurrentLayout(true);
        showToast(`Použito rozložení: ${btn.textContent}`);
      });
    });

    // Edit mode buttons
    $$("[data-edit-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        setEditModeUI(btn.dataset.editMode);
      });
    });

    // Save layout & Exports
    $("#btn-save-layout").addEventListener("click", () => saveCurrentLayout(false));
    $("#btn-export-png").addEventListener("click", async () => {
      if (!state.graph) return;
      try {
        await canvas.exportPNG(3, sanitizeFilename(state.graph.title, "png"));
        showToast("Exportováno jako PNG (3× vysoké rozlišení).");
      } catch (err) {
        showToast(err.message, true);
      }
    });
    $("#btn-export-svg").addEventListener("click", () => {
      if (!state.graph) return;
      canvas.exportSVG(sanitizeFilename(state.graph.title, "svg"));
      showToast("Exportováno jako vektorové SVG.");
    });
    $("#btn-export-tg").addEventListener("click", () => {
      if (!state.graph) return;
      global.API.exportGraphTG(state.graph.id, sanitizeFilename(state.graph.title, "tg")).catch((err) =>
        showToast(err.message, true)
      );
    });
    $("#btn-export-analysis-txt").addEventListener("click", () => {
      if (!state.graph) return;
      global.API.exportAnalysisTxt(state.graph.id, sanitizeFilename(`${state.graph.title}_analyza`, "txt"))
        .then(() => showToast("Textový rozbor grafu (.txt) byl stažen."))
        .catch((err) => showToast(err.message, true));
    });

    // Floating zoom pill
    $("#btn-zoom-in").addEventListener("click", () => canvas.zoomIn());
    $("#btn-zoom-out").addEventListener("click", () => canvas.zoomOut());
    $("#btn-zoom-reset").addEventListener("click", () => canvas.resetView());

    // Algorithm Player controls
    $("#btn-step-prev").addEventListener("click", () => {
      stopPlayback();
      goToStep(state.currentStepIndex - 1);
    });
    $("#btn-step-next").addEventListener("click", () => {
      stopPlayback();
      goToStep(state.currentStepIndex + 1);
    });
    $("#btn-step-play").addEventListener("click", togglePlayback);
    $("#player-slider").addEventListener("input", (e) => {
      stopPlayback();
      goToStep(Number(e.target.value));
    });
  }

  /* =========================================================================
     Right Tab 1: Algorithms, Step Player & BST Operations
     ========================================================================= */
  async function runSelectedAlgorithm() {
    if (!state.graph || !state.graph.nodes.length) return;
    stopPlayback();

    const algorithm = $("#algo-select").value;
    const needs = getUtils().ALGO_NEEDS[algorithm] || { source: false, target: false };
    const source = needs.source ? $("#algo-source").value || null : null;
    const target = needs.target ? $("#algo-target").value || null : null;

    const btn = $("#btn-run-algo");
    btn.disabled = true;
    btn.textContent = "Počítám…";

    try {
      const res = await global.API.solveGraph(state.graph.id, { algorithm, source, target });
      state.solveResult = res;
      renderAlgorithmOutput(res);

      if (res.valid && Array.isArray(res.steps) && res.steps.length > 0) {
        const player = $("#algo-player");
        player.classList.remove("is-hidden");
        const slider = $("#player-slider");
        slider.min = "0";
        slider.max = String(res.steps.length - 1);
        goToStep(0);
      } else {
        $("#algo-player").classList.add("is-hidden");
        canvas.setStep(null);
      }
    } catch (err) {
      $("#algo-output").innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
      $("#algo-player").classList.add("is-hidden");
      canvas.setStep(null);
    } finally {
      btn.disabled = false;
      btn.textContent = "Spustit & krokovat";
    }
  }

  function renderAlgorithmOutput(res) {
    const out = $("#algo-output");
    if (!res.valid) {
      out.innerHTML = `<div class="alert alert-error"><strong>Nelze provést:</strong> ${escapeHTML(
        res.error || "Algoritmus není na tento graf aplikovatelný."
      )}</div>`;
      return;
    }

    let tableHTML = "";
    if (res.table && Array.isArray(res.table.headers) && res.table.headers.length > 0) {
      const ths = res.table.headers.map((h) => `<th>${escapeHTML(h)}</th>`).join("");
      const trs = (res.table.rows || [])
        .map((row) => `<tr>${row.map((c) => `<td>${escapeHTML(c)}</td>`).join("")}</tr>`)
        .join("");
      tableHTML = `
        <div class="mini-table-wrap">
          <table class="mini-table">
            <thead><tr>${ths}</tr></thead>
            <tbody>${trs}</tbody>
          </table>
        </div>
      `;
    }

    out.innerHTML = `
      <div class="summary-box">
        <strong>${escapeHTML(res.name || res.algorithm)}</strong>
        <div>${escapeHTML(res.summary || "Výpočet dokončen.")}</div>
      </div>
      ${tableHTML}
    `;
  }

  function goToStep(index) {
    const steps = (state.solveResult && state.solveResult.steps) || [];
    if (steps.length === 0) return;
    const clamped = Math.max(0, Math.min(steps.length - 1, index));
    state.currentStepIndex = clamped;
    const step = steps[clamped];

    $("#player-slider").value = String(clamped);
    $("#player-step-counter").textContent = `Krok ${clamped + 1} / ${steps.length}`;
    $("#player-step-title").textContent = step.title || `Krok ${clamped + 1}`;
    $("#player-step-desc").textContent = step.description || "";
    $("#btn-step-prev").disabled = clamped === 0;
    $("#btn-step-next").disabled = clamped === steps.length - 1;

    canvas.setStep(step);
  }

  function stopPlayback() {
    state.isPlaying = false;
    if (state.playTimer) {
      clearInterval(state.playTimer);
      state.playTimer = null;
    }
    const playBtn = $("#btn-step-play");
    if (playBtn) playBtn.textContent = "▶ Přehrát";
  }

  function togglePlayback() {
    const steps = (state.solveResult && state.solveResult.steps) || [];
    if (steps.length === 0) return;

    if (state.isPlaying) {
      stopPlayback();
      return;
    }

    if (state.currentStepIndex >= steps.length - 1) {
      goToStep(0);
    }

    state.isPlaying = true;
    $("#btn-step-play").textContent = "⏸ Pauza";
    state.playTimer = setInterval(() => {
      if (state.currentStepIndex >= steps.length - 1) {
        stopPlayback();
      } else {
        goToStep(state.currentStepIndex + 1);
      }
    }, 950);
  }

  async function runBSTOperation(operation, value = null) {
    if (!state.graph) return;
    const resultBox = $("#bst-result");
    if ((operation === "insert" || operation === "delete") && (!value || !String(value).trim())) {
      showToast("Zadejte prosím hodnotu uzlu pro operaci nad BST.", true);
      return;
    }

    try {
      const res = await global.API.bstOperation(state.graph.id, { operation, value });
      const ok = res.valid !== undefined ? res.valid : res.is_bst !== undefined ? res.is_bst : res.ok !== false;
      const msg = res.message || res.summary || res.detail || (ok ? "Operace BST proběhla úspěšně." : "Graf nesplňuje podmínku BST.");

      const extraParts = [];
      if (res.root !== undefined && res.root !== null) extraParts.push(`Kořen: ${res.root}`);
      if (Array.isArray(res.inorder) && res.inorder.length > 0) extraParts.push(`Inorder: ${res.inorder.join(", ")}`);
      if (Array.isArray(res.violations) && res.violations.length > 0) {
        extraParts.push(`Porušení: ${res.violations.join("; ")}`);
      }

      resultBox.innerHTML = `
        <div class="alert ${ok ? "alert-info" : "alert-error"}">
          <strong>${escapeHTML(msg)}</strong>
          ${extraParts.length ? `<div style="margin-top:4px;font-size:11.5px">${escapeHTML(extraParts.join(" · "))}</div>` : ""}
        </div>
      `;

      // Update canvas immediately after insert/delete
      if (operation === "insert" || operation === "delete") {
        let updatedGraph = null;
        if (res.graph && Array.isArray(res.graph.nodes)) {
          updatedGraph = res.graph;
        } else if (Array.isArray(res.nodes) && Array.isArray(res.edges)) {
          updatedGraph = res;
        } else if (ok) {
          updatedGraph = await global.API.getGraph(state.graph.id);
        }

        if (updatedGraph) {
          setActiveGraph(updatedGraph, { resetAlgo: false });
          refreshLibraryCount();
          if (operation === "insert") $("#bst-insert-val").value = "";
          if (operation === "delete") $("#bst-delete-val").value = "";
          showToast(msg);
        }
      }
    } catch (err) {
      resultBox.innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
    }
  }

  /* =========================================================================
     Right Tab 2: Inspector (Node X, 10 Properties, Extremes, Filter, Walks)
     ========================================================================= */
  function renderInspectorTab(graph) {
    renderSelectedNodeCard(graph, state.selectedNodeId);
    renderTenPropertiesGrid(graph);
    renderGlobalExtremes(graph);
  }

  function renderSelectedNodeCard(graph, nodeId) {
    const body = $("#node-inspector-body");
    if (!graph || !graph.nodes || graph.nodes.length === 0) {
      body.innerHTML = `<p class="muted-state">Prázdný graf — klikněte na plátno pro přidání uzlu.</p>`;
      return;
    }

    const info = getUtils().inspectNode(graph, nodeId || graph.nodes[0].id);
    if (!info) return;

    const fmtList = (arr) => (arr && arr.length > 0 ? `{${arr.join(", ")}} (${arr.length})` : "∅ (0)");

    body.innerHTML = `
      <div class="node-kpi-row">
        <div class="node-kpi">
          <span class="node-kpi-label">d⁻(${escapeHTML(info.label)})</span>
          <span class="node-kpi-val">${info.inDegree}</span>
        </div>
        <div class="node-kpi">
          <span class="node-kpi-label">d⁺(${escapeHTML(info.label)})</span>
          <span class="node-kpi-val">${info.outDegree}</span>
        </div>
        <div class="node-kpi">
          <span class="node-kpi-label">d(${escapeHTML(info.label)})</span>
          <span class="node-kpi-val">${info.degree}</span>
        </div>
      </div>
      <div class="inspector-kv-list">
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">U⁻ předchůdci</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.predecessors))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">U⁺ následníci</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.successors))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">U sousedé</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.neighbors))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">H⁻ vstupní</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.inEdges))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">H⁺ výstupní</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.outEdges))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">H incidentní</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.incidentEdges))}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">Nejtěžší hrana</span>
          <span class="inspector-kv-val">${escapeHTML(info.maxEdgeText)}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">Nejlehčí hrana</span>
          <span class="inspector-kv-val">${escapeHTML(info.minEdgeText)}</span>
        </div>
        <div class="inspector-kv-row">
          <span class="inspector-kv-key">Dosažitelné uzly</span>
          <span class="inspector-kv-val">${escapeHTML(fmtList(info.reachable))}</span>
        </div>
      </div>
    `;
  }

  function renderTenPropertiesGrid(graph) {
    const wrap = $("#properties-grid-wrap");
    if (!graph || !graph.nodes || graph.nodes.length === 0) {
      wrap.innerHTML = `<p class="muted-state">Načtěte graf pro zobrazení vlastností.</p>`;
      return;
    }

    const { ten, extras } = getUtils().extractTenProperties(graph);
    const valClass = (item) => {
      if (item.bool === true) return "prop-val is-yes";
      if (item.bool === false) return "prop-val is-no";
      return "prop-val";
    };

    const cards = ten
      .concat(extras)
      .map(
        (item) => `
        <div class="prop-card">
          <span class="prop-label">${escapeHTML(item.label)}</span>
          <span class="${valClass(item)}">${escapeHTML(item.value)}</span>
        </div>
      `
      )
      .join("");

    wrap.innerHTML = `<div class="props-grid">${cards}</div>`;
  }

  function renderGlobalExtremes(graph) {
    const box = $("#global-extremes-box");
    const ext = getUtils().computeGlobalExtremes(graph);
    if (!ext) {
      box.innerHTML = `<p class="muted-text">Graf neobsahuje žádné uzly.</p>`;
      return;
    }

    box.innerHTML = `
      <span class="mini-label">Globální extrémy grafu</span>
      <div class="inspector-kv-list" style="margin-top:5px">
        <div class="inspector-kv-row"><span class="inspector-kv-key">Max. následníci</span><span class="inspector-kv-val">${escapeHTML(ext.maxSucc)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Min. následníci</span><span class="inspector-kv-val">${escapeHTML(ext.minSucc)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Max. předchůdci</span><span class="inspector-kv-val">${escapeHTML(ext.maxPred)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Min. předchůdci</span><span class="inspector-kv-val">${escapeHTML(ext.minPred)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Max. / Min. stupeň</span><span class="inspector-kv-val">${escapeHTML(ext.maxDeg)} / ${escapeHTML(ext.minDeg)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Nejtěžší hrana</span><span class="inspector-kv-val">${escapeHTML(ext.heaviestEdge)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Nejlehčí hrana</span><span class="inspector-kv-val">${escapeHTML(ext.lightestEdge)}</span></div>
        <div class="inspector-kv-row"><span class="inspector-kv-key">Glob. nejkratší cesta</span><span class="inspector-kv-val">${escapeHTML(ext.globalShortest)}</span></div>
      </div>
    `;
  }

  /* =========================================================================
     Right Tab 3: Matrices (10 Matrix Types + Cell Query + Stats + ZIP CSV)
     ========================================================================= */
  function syncMatrixAxisSelectors(rowLabelsOverride = null, colLabelsOverride = null) {
    const rowSel = $("#matrix-row-select");
    const colSel = $("#matrix-col-select");
    const type = $("#matrix-type-select").value;
    const isPower = type === "adjacency_power";

    $("#matrix-power-wrap").classList.toggle("is-hidden", !isPower);
    $("#matrix-min-walks-wrap").classList.toggle("is-hidden", !isPower);

    const skel = state.graph
      ? getUtils().getMatrixSkeleton(state.graph, type)
      : { rowLabels: [], colLabels: [] };
    const rows = rowLabelsOverride || skel.rowLabels;
    const cols = colLabelsOverride || skel.colLabels;

    const prevRow = rowSel.value;
    const prevCol = colSel.value;

    rowSel.innerHTML = `<option value="">— Vše —</option>${rows
      .map((r) => `<option value="${escapeHTML(r)}">${escapeHTML(r)}</option>`)
      .join("")}`;
    colSel.innerHTML = `<option value="">— Vše —</option>${cols
      .map((c) => `<option value="${escapeHTML(c)}">${escapeHTML(c)}</option>`)
      .join("")}`;

    if (prevRow && rows.includes(prevRow)) rowSel.value = prevRow;
    if (prevCol && cols.includes(prevCol)) colSel.value = prevCol;
  }

  function computeFallbackMatrixStats(matrix) {
    if (!Array.isArray(matrix) || matrix.length === 0) return null;
    let zeros = 0;
    let ones = 0;
    let nonzeros = 0;
    let diagSum = 0;
    let zeroRows = 0;
    let zeroCols = 0;
    const nRows = matrix.length;
    const nCols = (matrix[0] || []).length;

    for (let i = 0; i < nRows; i++) {
      let rowAllZero = true;
      for (let j = 0; j < nCols; j++) {
        const v = matrix[i][j];
        const num = Number(v);
        if (v === 0 || v === "0") {
          zeros++;
        } else if (v !== null && v !== undefined && v !== "∞" && v !== "inf" && v !== "-" && v !== "") {
          nonzeros++;
          rowAllZero = false;
          if (v === 1 || v === "1") ones++;
          if (i === j && Number.isFinite(num)) diagSum += num;
        } else {
          rowAllZero = false;
        }
      }
      if (rowAllZero && nCols > 0) zeroRows++;
    }

    for (let j = 0; j < nCols; j++) {
      let colAllZero = true;
      for (let i = 0; i < nRows; i++) {
        if (matrix[i][j] !== 0 && matrix[i][j] !== "0") {
          colAllZero = false;
          break;
        }
      }
      if (colAllZero && nRows > 0) zeroCols++;
    }

    return {
      zeros,
      ones,
      nonzeros,
      diagonal_sum: Math.round(diagSum * 1000) / 1000,
      zero_rows: zeroRows,
      zero_cols: zeroCols,
    };
  }

  async function loadSelectedMatrix() {
    if (!state.graph || !state.graph.nodes.length) return;
    const type = $("#matrix-type-select").value;
    const power = Number($("#matrix-power-input").value) || 3;
    const row = $("#matrix-row-select").value || null;
    const col = $("#matrix-col-select").value || null;
    const searchVal = $("#matrix-search-input").value.trim() || null;
    const minWalksRaw = $("#matrix-min-walks-input").value.trim();
    const minWalks = type === "adjacency_power" && minWalksRaw ? Number(minWalksRaw) : null;

    const btn = $("#btn-matrix-query");
    btn.disabled = true;
    btn.textContent = "Načítám…";

    try {
      const res = await global.API.queryMatrix(state.graph.id, {
        matrix_type: type,
        power,
        row,
        col,
        search_value: searchVal,
        min_walks: minWalks,
      });
      state.lastMatrixGraphId = state.graph.id;
      renderMatrixResponse(res, { row, col, searchVal, minWalks });
    } catch (err) {
      $("#matrix-query-answer").classList.add("is-hidden");
      $("#matrix-stats-strip").classList.add("is-hidden");
      $("#matrix-table-container").innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Zobrazit / Dotázat matici";
    }
  }

  function renderMatrixResponse(res, queryMeta) {
    const answerBox = $("#matrix-query-answer");
    const statsStrip = $("#matrix-stats-strip");
    const tableContainer = $("#matrix-table-container");

    const rowLabels = res.row_labels || res.labels || [];
    const colLabels = res.col_labels || res.labels || [];
    const matrix = Array.isArray(res.matrix) ? res.matrix : Array.isArray(res.data) ? res.data : null;

    if (rowLabels.length > 0 && colLabels.length > 0) {
      syncMatrixAxisSelectors(rowLabels, colLabels);
    }

    // 0. Matrix didactic note / warning (e.g. negative cycle or directed Laplacian)
    const noteBox = $("#matrix-note-box");
    if (noteBox) {
      if (res.note) {
        noteBox.innerHTML = `<div class="alert alert-amber">${escapeHTML(res.note)}</div>`;
        noteBox.classList.remove("is-hidden");
      } else {
        noteBox.innerHTML = "";
        noteBox.classList.add("is-hidden");
      }
    }

    // 1. Cell query / search / min_walks answer box
    const answerParts = [];
    const cellObj = res.cell_query || res.cell || null;
    if (queryMeta.row && queryMeta.col) {
      let val = cellObj ? cellObj.value : res.cell_value;
      if (val === undefined && matrix) {
        const ri = rowLabels.indexOf(queryMeta.row);
        const ci = colLabels.indexOf(queryMeta.col);
        if (ri >= 0 && ci >= 0 && matrix[ri]) val = matrix[ri][ci];
      }
      const disp = val === null || val === undefined || val === "inf" ? "∞" : String(val);
      answerParts.push(`<div><strong>Hodnota buňky [${escapeHTML(queryMeta.row)}, ${escapeHTML(queryMeta.col)}]:</strong> <code>${escapeHTML(disp)}</code></div>`);
    }

    const matches = res.search_matches || res.matches || null;
    if (queryMeta.searchVal && Array.isArray(matches)) {
      const preview = matches
        .slice(0, 18)
        .map((m) => (Array.isArray(m) ? `[${m[0]},${m[1]}]` : m && m.row ? `[${m.row},${m.col}]` : String(m)))
        .join(", ");
      answerParts.push(
        `<div><strong>Výskyty hodnoty „${escapeHTML(queryMeta.searchVal)}“:</strong> ${matches.length}${
          preview ? ` — <code>${escapeHTML(preview)}${matches.length > 18 ? " …" : ""}</code>` : ""
        }</div>`
      );
    }

    const walkNodes = res.min_walks_nodes || res.min_walks_matches || res.walk_pairs || null;
    if (queryMeta.minWalks && Array.isArray(walkNodes)) {
      const preview = walkNodes
        .slice(0, 15)
        .map((p) => {
          if (p && p.node !== undefined) {
            return `${p.node} (IN: ${p.in_walks ?? 0}, OUT: ${p.out_walks ?? 0})`;
          }
          if (Array.isArray(p)) return `${p[0]}→${p[1]} (${p[2] ?? ""})`;
          if (p && p.row) return `${p.row}→${p.col} (${p.value ?? p.count ?? ""})`;
          return String(p);
        })
        .join(", ");
      answerParts.push(
        `<div><strong>Uzly s ≥ ${queryMeta.minWalks} sledy délky ${res.power ?? queryMeta.power ?? ""}:</strong> ${walkNodes.length}${
          preview ? ` — <code>${escapeHTML(preview)}${walkNodes.length > 15 ? " …" : ""}</code>` : " (žádné)"
        }</div>`
      );
    }

    if (answerParts.length > 0) {
      answerBox.innerHTML = answerParts.join("");
      answerBox.classList.remove("is-hidden");
    } else {
      answerBox.classList.add("is-hidden");
    }

    // 2. Matrix statistics strip
    const stats = res.stats || computeFallbackMatrixStats(matrix);
    if (stats) {
      let items;
      if (res.matrix_type === "sign" || stats.plus_count !== undefined) {
        items = [
          ["Kladné (+)", stats.plus_count ?? stats.positive ?? 0],
          ["Záporné (−)", stats.minus_count ?? stats.negative ?? 0],
          ["Rozměr", `${stats.rows ?? rowLabels.length}×${stats.cols ?? colLabels.length}`],
        ];
      } else if (
        res.matrix_type === "predecessor" ||
        res.matrix_type === "direct_predecessor" ||
        stats.defined_count !== undefined
      ) {
        items = [
          ["Definované", stats.defined_count ?? stats.nonzero ?? 0],
          ["Prázdné (−)", stats.empty_count ?? 0],
          ["Rozměr", `${stats.rows ?? rowLabels.length}×${stats.cols ?? colLabels.length}`],
        ];
      } else {
        const zRows = Array.isArray(stats.zero_rows) ? stats.zero_rows.length : stats.zero_rows ?? 0;
        const zCols = Array.isArray(stats.zero_cols) ? stats.zero_cols.length : stats.zero_cols ?? 0;
        items = [
          ["Nuly", stats.zeros ?? stats.zero_count ?? "—"],
          ["Jedničky", stats.ones ?? stats.one_count ?? "—"],
          ["Nenulové", stats.nonzero ?? stats.nonzeros ?? stats.nonzero_count ?? "—"],
        ];
        if (stats.unreachable_count !== undefined) {
          items.push(["Nedosaž. (∞)", stats.unreachable_count]);
        } else if (stats.is_square !== false && stats.diag_ones !== null && stats.diag_ones !== undefined) {
          items.push(["Diagonála", `${stats.diag_ones}×1 / ${stats.diag_zeros ?? 0}×0`]);
        } else {
          items.push(["Rozměr", `${stats.rows ?? rowLabels.length}×${stats.cols ?? colLabels.length}`]);
        }
        items.push(["Nul. řádky", zRows]);
        items.push(["Nul. sloupce", zCols]);
      }
      statsStrip.innerHTML = items
        .map(
          ([lbl, val]) => `
          <div class="stat-chip">
            <span class="stat-chip-label">${escapeHTML(lbl)}</span>
            <span class="stat-chip-val">${escapeHTML(val)}</span>
          </div>
        `
        )
        .join("");
      statsStrip.classList.remove("is-hidden");
    } else {
      statsStrip.classList.add("is-hidden");
    }

    // 3. Matrix table (collapsed gracefully for large graphs)
    const rowCount = matrix ? matrix.length : rowLabels.length;
    const colCount = matrix && matrix[0] ? matrix[0].length : colLabels.length;

    if (res.truncated || !matrix || rowCount > 20 || colCount > 25) {
      tableContainer.innerHTML = `
        <div class="alert alert-info">
          <strong>Velká matice (${rowCount} × ${colCount}):</strong>
          Plná tabulka je v bočním panelu sbalena pro zachování přehlednosti.
          Použijte <strong>Dotaz na buňku [Řádek, Sloupec]</strong> výše nebo stáhněte kompletní CSV matici přes tlačítko ZIP níže.
        </div>
      `;
      return;
    }

    if (rowCount === 0 || colCount === 0) {
      tableContainer.innerHTML = `<p class="muted-state">Matice je prázdná.</p>`;
      return;
    }

    const head = `<tr><th></th>${colLabels.map((c) => `<th>${escapeHTML(c)}</th>`).join("")}</tr>`;
    const body = matrix
      .map((rData, ri) => {
        const rLbl = rowLabels[ri] !== undefined ? String(rowLabels[ri]) : String(ri);
        const cells = rData
          .map((val, ci) => {
            const cLbl = colLabels[ci] !== undefined ? String(colLabels[ci]) : String(ci);
            const txt = val === null || val === undefined || val === "inf" || val === Infinity ? "∞" : String(val);
            const isCellHit = queryMeta.row && queryMeta.col && rLbl === queryMeta.row && cLbl === queryMeta.col;
            const isSearchHit = queryMeta.searchVal && txt === queryMeta.searchVal;
            const cls = isCellHit ? "cell-highlight" : isSearchHit ? "cell-match" : "";
            return `<td${cls ? ` class="${cls}"` : ""}>${escapeHTML(txt)}</td>`;
          })
          .join("");
        return `<tr><th>${escapeHTML(rLbl)}</th>${cells}</tr>`;
      })
      .join("");

    tableContainer.innerHTML = `
      <div class="mini-table-wrap">
        <table class="mini-table matrix-table">
          <thead>${head}</thead>
          <tbody>${body}</tbody>
        </table>
      </div>
    `;
  }

  /* =========================================================================
     Right Panel Event Bindings
     ========================================================================= */
  function bindRightPanelEvents() {
    // Tab 1: Algorithms & BST
    $("#algo-select").addEventListener("change", updateAlgoNodeVisibility);
    $("#algo-form").addEventListener("submit", (e) => {
      e.preventDefault();
      runSelectedAlgorithm();
    });

    $("#btn-bst-check").addEventListener("click", () => runBSTOperation("check"));
    $("#btn-bst-insert").addEventListener("click", () => runBSTOperation("insert", $("#bst-insert-val").value));
    $("#btn-bst-delete").addEventListener("click", () => runBSTOperation("delete", $("#bst-delete-val").value));

    // Tab 2: Inspector Node X & Quick Queries
    $("#inspector-node-select").addEventListener("change", (e) => {
      state.selectedNodeId = e.target.value;
      canvas.setSelectedNode(state.selectedNodeId);
      renderSelectedNodeCard(state.graph, state.selectedNodeId);
    });

    $("#filter-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.graph) return;
      const degRaw = $("#filter-exact-degree").value.trim();
      const weightRaw = $("#filter-exact-weight").value.trim();
      if (!degRaw && !weightRaw) {
        showToast("Zadejte přesný stupeň k nebo váhu hrany w.", true);
        return;
      }

      const btn = $("#btn-filter-run");
      btn.disabled = true;
      try {
        const res = await global.API.filterGraph(state.graph.id, {
          degree_type: degRaw ? $("#filter-degree-type").value : null,
          exact_degree: degRaw ? Number(degRaw) : null,
          exact_weight: weightRaw ? Number(weightRaw) : null,
        });
        const matchedNodes = res.degree_matches || res.nodes || res.matching_nodes || [];
        const matchedEdges = res.weight_matches || res.edges || res.matching_edges || [];

        const parts = [];
        if (degRaw) {
          const nStr = matchedNodes.length
            ? matchedNodes.map((n) => (typeof n === "string" ? n : n.label || n.id)).join(", ")
            : "žádné";
          parts.push(`<div><strong>Uzly (st. = ${escapeHTML(degRaw)}):</strong> ${escapeHTML(nStr)} (${matchedNodes.length})</div>`);
        }
        if (weightRaw) {
          const edgeSep = state.graph && state.graph.directed ? "→" : "—";
          const eStr = matchedEdges.length
            ? matchedEdges
                .map((ed) =>
                  typeof ed === "string" ? ed : `${ed.label || ed.id} (${ed.source}${edgeSep}${ed.target})`
                )
                .join(", ")
            : "žádné";
          parts.push(`<div><strong>Hrany (w = ${escapeHTML(weightRaw)}):</strong> ${escapeHTML(eStr)} (${matchedEdges.length})</div>`);
        }
        $("#filter-result").innerHTML = `<div class="alert alert-info">${parts.join("")}</div>`;
      } catch (err) {
        $("#filter-result").innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
      } finally {
        btn.disabled = false;
      }
    });

    $("#walks-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.graph) return;
      const source = $("#walks-source").value;
      const target = $("#walks-target").value;
      const length = Number($("#walks-length").value) || 3;

      const btn = $("#btn-walks-run");
      btn.disabled = true;
      try {
        const res = await global.API.queryWalks(state.graph.id, { source, target, length, max_output: 20 });
        const count = res.count ?? res.total_walks ?? (Array.isArray(res.walks) ? res.walks.length : 0);
        const walks = Array.isArray(res.walks) ? res.walks : [];
        const listHTML = walks.length
          ? `<ul class="walks-list">${walks
              .map((w) => `<li>${escapeHTML(Array.isArray(w) ? w.join(" → ") : String(w))}</li>`)
              .join("")}</ul>`
          : "";
        $("#walks-result").innerHTML = `
          <div class="alert alert-info">
            <strong>Počet sledů (${escapeHTML(source)} → ${escapeHTML(target)}, délka ${length}): ${escapeHTML(count)}</strong>
            ${listHTML}
          </div>
        `;
      } catch (err) {
        $("#walks-result").innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
      } finally {
        btn.disabled = false;
      }
    });

    // Tab 3: Matrices
    $("#matrix-type-select").addEventListener("change", () => {
      syncMatrixAxisSelectors();
      if (state.graph && state.graph.nodes.length > 0) {
        loadSelectedMatrix();
      }
    });
    $("#matrix-form").addEventListener("submit", (e) => {
      e.preventDefault();
      loadSelectedMatrix();
    });
    $("#btn-export-matrices-zip").addEventListener("click", () => {
      if (!state.graph) return;
      global.API.exportMatricesZip(state.graph.id, sanitizeFilename(`${state.graph.title}_matice`, "zip"))
        .then(() => showToast("ZIP archiv všech matic (CSV) byl stažen."))
        .catch((err) => showToast(err.message, true));
    });

    // Tab 4: Validator & .tg
    $("#grader-task").addEventListener("change", updateGraderNodeVisibility);
    $("#grader-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.graph) return;
      const answer = $("#grader-answer").value.trim();
      if (!answer) {
        showToast("Zadejte prosím studentskou odpověď k vyhodnocení.", true);
        return;
      }

      const task_type = $("#grader-task").value;
      const source = task_type === "shortest_path" ? $("#grader-source").value || null : null;
      const target = task_type === "shortest_path" ? $("#grader-target").value || null : null;

      const btn = $("#btn-grade");
      btn.disabled = true;
      btn.textContent = "Vyhodnocuji…";
      try {
        const res = await global.API.gradeAnswer(state.graph.id, {
          task_type,
          answer,
          source,
          target,
        });
        renderGraderResult(res);
      } catch (err) {
        $("#grader-result").innerHTML = `<div class="alert alert-error">${escapeHTML(err.message)}</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "Vyhodnotit odpověď";
      }
    });

    $("#btn-copy-tg").addEventListener("click", async () => {
      if (!state.graph || !state.graph.tg_source) return;
      try {
        await navigator.clipboard.writeText(state.graph.tg_source);
        showToast("Kód .tg zkopírován do schránky.");
      } catch (_) {
        showToast("Kopírování do schránky se nezdařilo.", true);
      }
    });

    $("#btn-download-tg-panel").addEventListener("click", () => {
      if (!state.graph) return;
      global.API.exportGraphTG(state.graph.id, sanitizeFilename(state.graph.title, "tg")).catch((err) =>
        showToast(err.message, true)
      );
    });
  }

  function renderGraderResult(res) {
    const scorePct = Math.round((Number(res.score) || 0) * 100);
    const manualBadge = res.manual_review
      ? `<div><span class="badge badge-amber">⚠ Vyžaduje ruční kontrolu</span></div>`
      : "";

    $("#grader-result").innerHTML = `
      <div class="verdict-card ${res.correct ? "is-correct" : "is-wrong"}">
        <div class="verdict-header">
          <span class="verdict-title">${res.correct ? "✓ Správná odpověď" : "✕ Nesprávná odpověď"}</span>
          <span class="badge ${res.correct ? "badge-green" : "badge-red"}">Skóre: ${scorePct} %</span>
        </div>
        ${manualBadge}
        <p class="verdict-feedback">${escapeHTML(res.feedback || "")}</p>
      </div>
    `;
  }

  /* =========================================================================
     View 2: Písemka (A4) — 2-Row Controls, Group Rotation, Print & ZIP Package
     ========================================================================= */
  function syncExamParamsFromGraph(graph) {
    if (!graph || !Array.isArray(graph.nodes) || graph.nodes.length === 0) return;
    const edges = Array.isArray(graph.edges) ? graph.edges : [];
    const props = graph.properties || {};

    const nodesInput = $("#exam-nodes");
    const edgesInput = $("#exam-edges");
    const dirCheck = $("#exam-directed");
    const weightCheck = $("#exam-weighted");
    const acyclicCheck = $("#exam-acyclic");
    const uniqueCheck = $("#exam-unique-weights");
    const negCheck = $("#exam-negative");

    if (nodesInput) nodesInput.value = String(Math.max(2, Math.min(60, graph.nodes.length)));
    if (edgesInput) edgesInput.value = String(edges.length);
    if (dirCheck) dirCheck.checked = Boolean(graph.directed);
    if (weightCheck) weightCheck.checked = Boolean(graph.weighted);
    if (acyclicCheck) acyclicCheck.checked = Boolean(props.is_acyclic);

    const numericWeights = edges
      .map((e) => (e.weight !== null && e.weight !== undefined ? Number(e.weight) : NaN))
      .filter((w) => !Number.isNaN(w));
    if (negCheck) negCheck.checked = numericWeights.some((w) => w < 0);
    if (uniqueCheck) {
      uniqueCheck.checked =
        Boolean(graph.weighted) &&
        numericWeights.length > 1 &&
        new Set(numericWeights).size === numericWeights.length;
    }
    const genBtn = $("#btn-exam-generate");
    if (genBtn) genBtn.classList.remove("is-dirty");
  }

  function syncExamSelectors() {
    const task = $("#exam-algo-select").value;
    const isTest1 = task === "test1_analysis";
    const needs = isTest1
      ? { source: false, target: false }
      : getUtils().ALGO_NEEDS[task] || { source: false, target: false };

    $("#exam-source-wrap").classList.toggle("is-hidden", isTest1 || !needs.source);
    $("#exam-target-wrap").classList.toggle("is-hidden", isTest1 || !needs.target);
    $("#exam-focus-wrap").classList.toggle("is-hidden", !isTest1);
    $("#exam-matrix-wrap").classList.toggle("is-hidden", !isTest1);

    const isPower = isTest1 && $("#exam-matrix-select").value === "adjacency_power";
    $("#exam-power-wrap").classList.toggle("is-hidden", !isPower);
  }

  function renderExamView() {
    examBuilder.render({
      graph: state.graph,
      algorithm: $("#exam-algo-select").value,
      source: $("#exam-source-select").value || null,
      target: $("#exam-target-select").value || null,
      focusNode: $("#exam-focus-node-select").value || null,
      matrixType: $("#exam-matrix-select").value || "incidence",
      matrixPower: Number($("#exam-matrix-power").value) || 3,
      examName: $("#exam-name-input").value.trim() || "Písemka 1",
      group: normalizeGroupCode($("#exam-group-input").value),
      mode: state.examMode,
    });
  }

  async function generateExamGraph({ advanceGroup = false } = {}) {
    if (advanceGroup) {
      const nextG = incrementGroupCode($("#exam-group-input").value);
      $("#exam-group-input").value = nextG;
    }

    const examName = $("#exam-name-input").value.trim() || "Písemka 1";
    const group = normalizeGroupCode($("#exam-group-input").value);
    const task = $("#exam-algo-select").value;

    const nodesCount = Math.max(2, Math.min(60, Number($("#exam-nodes").value) || 7));
    const edgesCount = Math.max(0, Math.min(1800, Number($("#exam-edges").value) || 11));
    const directed = $("#exam-directed").checked;
    const weighted = $("#exam-weighted").checked;
    const acyclic = $("#exam-acyclic").checked;
    const uniqueWeights = $("#exam-unique-weights").checked;
    const allowNegative = $("#exam-negative").checked;

    const tagLabel = `${examName} — Skupina ${group}`;
    const btnGen = $("#btn-exam-generate");
    const btnNext = $("#btn-exam-next-group");
    btnGen.disabled = true;
    btnNext.disabled = true;

    try {
      const res = await global.API.generateGraphs({
        count: 1,
        node_count_min: nodesCount,
        node_count_max: nodesCount,
        edge_count_min: edgesCount,
        edge_count_max: edgesCount,
        directed,
        weighted,
        weight_min: allowNegative ? -5 : 1,
        weight_max: Math.max(15, uniqueWeights ? edgesCount + 5 : 15),
        connected: true,
        acyclic,
        bipartite: task === "bipartite",
        unique_weights: uniqueWeights,
        allow_negative_edge: allowNegative,
        force_bridge: task === "bridges_articulations",
        seed: null,
        title: tagLabel,
        tag: tagLabel,
      });
      const list = res.graphs || (Array.isArray(res) ? res : [res]);
      if (list.length > 0) {
        state.lastPresetId = null;
        setActiveGraph(list[0], { resetAlgo: true });
        refreshLibraryCount();
        syncExamSelectors();
        renderExamView();
        showToast(`Vygenerován graf pro ${tagLabel}.`);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btnGen.disabled = false;
      btnNext.disabled = false;
    }
  }

  function printExamWithFilename() {
    if (!state.graph || !Array.isArray(state.graph.nodes) || state.graph.nodes.length === 0) {
      showToast("Graf je prázdný (0 uzlů) – nejprve vygenerujte nebo načtěte graf.", true);
      return;
    }
    const origTitle = document.title;
    const testSlug = sanitizeTitleToken($("#exam-name-input").value.trim(), "Pisemka_1");
    const groupSlug = sanitizeTitleToken(normalizeGroupCode($("#exam-group-input").value), "A");
    const suffix = state.examMode === "key" ? "KLIC" : "ZADANI";
    document.title = `${testSlug}_Skupina_${groupSlug}_${suffix}`;

    let restored = false;
    const restore = () => {
      if (restored) return;
      restored = true;
      document.title = origTitle;
      window.removeEventListener("afterprint", restore);
    };
    window.addEventListener("afterprint", restore);
    setTimeout(restore, 4000);
    window.print();
  }

  async function downloadExamZipPackage() {
    if (!state.graph || !Array.isArray(state.graph.nodes) || state.graph.nodes.length === 0) {
      showToast("Graf je prázdný (0 uzlů) – nejprve vygenerujte nebo načtěte graf.", true);
      return;
    }
    const exam_name = $("#exam-name-input").value.trim() || "Písemka 1";
    const group = normalizeGroupCode($("#exam-group-input").value);
    const task_type = $("#exam-algo-select").value;
    const isTest1 = task_type === "test1_analysis";
    const needs = isTest1
      ? { source: false, target: false }
      : getUtils().ALGO_NEEDS[task_type] || { source: false, target: false };

    const payload = {
      exam_name,
      group,
      task_type,
      source: needs.source ? $("#exam-source-select").value || null : null,
      target: needs.target ? $("#exam-target-select").value || null : null,
      focus_node: isTest1 ? $("#exam-focus-node-select").value || null : null,
      matrix_type: $("#exam-matrix-select").value || "incidence",
      power: Number($("#exam-matrix-power").value) || 3,
    };

    const fallbackZip = `${sanitizeTitleToken(exam_name, "Test1")}_Skupina_${sanitizeTitleToken(group, "A")}_komplet.zip`;
    const btn = $("#btn-exam-zip");
    btn.disabled = true;
    try {
      await global.API.exportExamPackage(state.graph.id, payload, fallbackZip);
      showToast(`Balíček písemky (${fallbackZip}) byl stažen.`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  function bindExamEvents() {
    examBuilder = new global.ExamBuilder($("#exam-sheet"));

    $("#exam-algo-select").addEventListener("change", () => {
      const task = $("#exam-algo-select").value;
      // Gently align direction/acyclicity checkboxes to match task requirements for next generation
      if (task === "topological_sort" || task === "longest_path_dag") {
        $("#exam-directed").checked = true;
        $("#exam-acyclic").checked = true;
      } else if (task === "max_flow") {
        $("#exam-directed").checked = true;
        $("#exam-weighted").checked = true;
      } else if (task === "kruskal" || task === "prim" || task === "max_spanning_tree") {
        $("#exam-directed").checked = false;
        $("#exam-weighted").checked = true;
      } else if (task === "bellman_ford") {
        $("#exam-weighted").checked = true;
        $("#exam-negative").checked = true;
      } else if (task === "bridges_articulations") {
        $("#exam-directed").checked = false;
      }
      syncExamSelectors();
      renderExamView();
    });

    $("#exam-matrix-select").addEventListener("change", () => {
      syncExamSelectors();
      renderExamView();
    });
    $("#exam-matrix-power").addEventListener("change", renderExamView);
    $("#exam-source-select").addEventListener("change", renderExamView);
    $("#exam-target-select").addEventListener("change", renderExamView);
    $("#exam-focus-node-select").addEventListener("change", renderExamView);
    $("#exam-name-input").addEventListener("input", renderExamView);
    $("#exam-group-input").addEventListener("input", renderExamView);

    [
      "#exam-nodes",
      "#exam-edges",
      "#exam-directed",
      "#exam-weighted",
      "#exam-acyclic",
      "#exam-unique-weights",
      "#exam-negative",
    ].forEach((sel) => {
      const el = $(sel);
      if (el) {
        el.addEventListener("input", () => $("#btn-exam-generate").classList.add("is-dirty"));
        el.addEventListener("change", () => $("#btn-exam-generate").classList.add("is-dirty"));
      }
    });

    $$("[data-exam-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.examMode = btn.dataset.examMode;
        $$("[data-exam-mode]").forEach((b) => b.classList.toggle("is-active", b === btn));
        renderExamView();
      });
    });

    $("#btn-exam-generate").addEventListener("click", () => generateExamGraph({ advanceGroup: false }));
    $("#btn-exam-next-group").addEventListener("click", () => generateExamGraph({ advanceGroup: true }));
    $("#btn-exam-print").addEventListener("click", printExamWithFilename);
    $("#btn-exam-zip").addEventListener("click", downloadExamZipPackage);
  }

  /* =========================================================================
     View 3: Knihovna & Export
     ========================================================================= */
  async function refreshLibraryCount() {
    try {
      const list = await global.API.listGraphs();
      $("#library-count-badge").textContent = String(list.length);
      return list;
    } catch (_) {
      return [];
    }
  }

  async function refreshTagsDropdown() {
    const select = $("#library-tag-filter");
    const prev = select.value;
    try {
      state.tags = await global.API.getTags();
      const opts = state.tags
        .map((t) => `<option value="${escapeHTML(t)}">${escapeHTML(t)}</option>`)
        .join("");
      select.innerHTML = `<option value="">Všechny štítky</option>${opts}`;
      if (prev && state.tags.includes(prev)) select.value = prev;
    } catch (_) {
      // ignore
    }
  }

  async function refreshLibrary() {
    await refreshTagsDropdown();
    const q = $("#library-search").value.trim();
    const tag = $("#library-tag-filter").value;
    const tbody = $("#library-tbody");

    try {
      state.library = await global.API.listGraphs({ tag, q });
      if (!q && !tag) {
        $("#library-count-badge").textContent = String(state.library.length);
      }

      const currentIds = new Set(state.library.map((g) => g.id));
      state.selectedIds.forEach((id) => {
        if (!currentIds.has(id)) state.selectedIds.delete(id);
      });
      updateBatchSelectionUI();

      if (state.library.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" class="empty-cell">Žádné uložené grafy neodpovídají filtru.</td></tr>`;
        return;
      }

      tbody.innerHTML = state.library
        .map((g) => {
          const checked = state.selectedIds.has(g.id) ? "checked" : "";
          const typeLabel = `${g.directed ? "Orient." : "Neorient."} · ${g.weighted ? "Ohodn." : "Neohodn."}`;
          return `
            <tr data-graph-id="${escapeHTML(g.id)}">
              <td class="col-check">
                <input type="checkbox" class="lib-row-check" value="${escapeHTML(g.id)}" ${checked} />
              </td>
              <td><strong>${escapeHTML(g.title || "Bez názvu")}</strong></td>
              <td>${g.tag ? `<span class="badge badge-pef">${escapeHTML(g.tag)}</span>` : `<span class="muted-text">—</span>`}</td>
              <td class="mono-cell">${g.node_count} / ${g.edge_count}</td>
              <td>${escapeHTML(typeLabel)}</td>
              <td class="mono-cell">${g.seed !== null && g.seed !== undefined ? escapeHTML(g.seed) : "—"}</td>
              <td>${escapeHTML(formatDate(g.created_at))}</td>
              <td class="col-actions">
                <div class="row-actions">
                  <button type="button" class="btn btn-xs btn-primary" data-lib-action="open">Otevřít ve Studiu</button>
                  <button type="button" class="btn btn-xs btn-outline" data-lib-action="exam">Písemka</button>
                  <button type="button" class="btn btn-xs btn-outline" data-lib-action="tg">.tg</button>
                  <button type="button" class="btn btn-xs btn-ghost btn-danger-ghost" data-lib-action="delete">Smazat</button>
                </div>
              </td>
            </tr>
          `;
        })
        .join("");
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-cell">${escapeHTML(err.message)}</td></tr>`;
    }
  }

  function updateBatchSelectionUI() {
    const count = state.selectedIds.size;
    $("#library-selected-count").textContent = `Vybráno: ${count}`;
    $("#btn-batch-zip").disabled = count === 0;
    $("#btn-batch-csv").disabled = count === 0;
    $("#btn-batch-json").disabled = count === 0;

    const allChecked = state.library.length > 0 && count === state.library.length;
    $("#library-select-all").checked = allChecked;
  }

  function bindLibraryEvents() {
    let searchTimer = null;
    $("#library-search").addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(refreshLibrary, 260);
    });
    $("#library-tag-filter").addEventListener("change", refreshLibrary);
    $("#btn-library-refresh").addEventListener("click", refreshLibrary);

    $("#library-select-all").addEventListener("change", (e) => {
      const checked = e.target.checked;
      state.selectedIds.clear();
      if (checked) {
        state.library.forEach((g) => state.selectedIds.add(g.id));
      }
      $$(".lib-row-check").forEach((cb) => {
        cb.checked = checked;
      });
      updateBatchSelectionUI();
    });

    $("#library-tbody").addEventListener("change", (e) => {
      const cb = e.target.closest(".lib-row-check");
      if (!cb) return;
      if (cb.checked) state.selectedIds.add(cb.value);
      else state.selectedIds.delete(cb.value);
      updateBatchSelectionUI();
    });

    $("#library-tbody").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-lib-action]");
      if (!btn) return;
      const tr = btn.closest("tr");
      const graphId = tr && tr.dataset.graphId;
      if (!graphId) return;

      const action = btn.dataset.libAction;
      try {
        if (action === "open") {
          const graph = await global.API.getGraph(graphId);
          state.lastPresetId = null;
          setActiveGraph(graph);
          switchView("studio");
          showToast(`Otevřen graf: ${graph.title}`);
        } else if (action === "exam") {
          const graph = await global.API.getGraph(graphId);
          state.lastPresetId = null;
          setActiveGraph(graph);
          switchView("exam");
        } else if (action === "tg") {
          const summary = state.library.find((g) => g.id === graphId);
          await global.API.exportGraphTG(graphId, sanitizeFilename(summary && summary.title, "tg"));
        } else if (action === "delete") {
          await global.API.deleteGraph(graphId);
          state.selectedIds.delete(graphId);
          if (state.graph && state.graph.id === graphId) {
            setActiveGraph(null);
          }
          await refreshLibrary();
          showToast("Graf byl odstraněn z knihovny.");
        }
      } catch (err) {
        showToast(err.message, true);
      }
    });

    const runBatchExport = async (format) => {
      const ids = Array.from(state.selectedIds);
      if (ids.length === 0) return;
      try {
        await global.API.exportBatch(format, ids);
        showToast(`Hromadný export (${format.toUpperCase()}) připraven.`);
      } catch (err) {
        showToast(err.message, true);
      }
    };

    $("#btn-batch-zip").addEventListener("click", () => runBatchExport("zip"));
    $("#btn-batch-csv").addEventListener("click", () => runBatchExport("csv"));
    $("#btn-batch-json").addEventListener("click", () => runBatchExport("json"));
  }

  /* =========================================================================
     Bootstrap Application
     ========================================================================= */
  async function init() {
    $$(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    bindSubtabs();
    bindLeftPanelEvents();
    bindCanvasEvents();
    bindRightPanelEvents();
    bindExamEvents();
    bindLibraryEvents();
    syncExamSelectors();

    const [, , graphs] = await Promise.all([
      loadPresets(),
      loadSamples(),
      refreshLibraryCount(),
    ]);

    if (Array.isArray(graphs) && graphs.length > 0) {
      try {
        const latest = await global.API.getGraph(graphs[0].id);
        setActiveGraph(latest);
      } catch (_) {
        // Leave empty welcome state if fetch fails
      }
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})(window);
