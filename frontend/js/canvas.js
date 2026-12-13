/**
 * Interactive SVG Graph Studio, Vector Renderer & Shared Graph Utilities
 * for MENDELU Graph Studio (PEF MENDELU — Blue, White, Black theme).
 *
 * Supports drag-and-drop nodes, node selection, double-click edge weight editing,
 * zoom/pan, 5 auto-layouts (circle, force, layered, bipartite, tree),
 * structure editing, algorithm step highlighting, and high-DPI PNG / vector SVG export.
 */
(function (global) {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const VB_W = 1000;
  const VB_H = 600;
  const NODE_R = 22;
  const PAD = 68;

  const COLORS = {
    pefBlue: "#005596",
    pefBlueHover: "#003f70",
    pefAccent: "#0077cc",
    pefIce: "#eff6ff",
    pefIceStrong: "#dbeafe",
    defaultEdge: "#475569",
    active: "#d97706",
    activeBg: "#fef3c7",
    accepted: "#059669",
    acceptedBg: "#d1fae5",
    rejected: "#dc2626",
    rejectedBg: "#fee2e2",
    ink: "#0f172a",
    white: "#ffffff",
    pillStroke: "#cbd5e1",
  };

  /* =========================================================================
     Shared Pure Graph Utilities (consumed by app.js & exam.js)
     ========================================================================= */
  const ALGO_NEEDS = {
    dijkstra: { source: true, target: true },
    bellman_ford: { source: true, target: true },
    floyd_warshall: { source: false, target: false },
    longest_path_dag: { source: true, target: true },
    widest_path: { source: true, target: true },
    kruskal: { source: false, target: false },
    prim: { source: true, target: false },
    max_spanning_tree: { source: false, target: false },
    bfs: { source: true, target: false },
    dfs: { source: true, target: false },
    topological_sort: { source: false, target: false },
    max_flow: { source: true, target: true },
    bridges_articulations: { source: false, target: false },
    bipartite: { source: false, target: false },
  };

  const MATRIX_LABELS = {
    adjacency_binary: "Matice sousednosti (0/1) — A",
    adjacency_weighted: "Matice sousednosti (váhy) — W",
    adjacency_power: "Mocnina matice sousednosti — A^k",
    sign: "Znaménková matice",
    incidence: "Matice incidence — I",
    direct_distance: "Matice přímých vzdáleností — D^(0)",
    direct_predecessor: "Matice přímých předchůdců — P^(0)",
    distance: "Matice nejkratších vzdáleností — D",
    predecessor: "Matice předchůdců — P",
    laplacian: "Laplaceova matice — L",
  };

  function escapeHTML(str) {
    return String(str === null || str === undefined ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatWeight(w) {
    if (w === null || w === undefined || Number.isNaN(Number(w))) return "—";
    const num = Number(w);
    return Number.isInteger(num) ? String(num) : String(Math.round(num * 1000) / 1000);
  }

  function formatEdgeBrief(edge, directed) {
    if (!edge) return "—";
    const arrow = directed ? "→" : "—";
    const lbl = edge.label || edge.id || "";
    const wPart = edge.weight !== null && edge.weight !== undefined ? ` (w=${formatWeight(edge.weight)})` : "";
    return `${lbl ? lbl + ": " : ""}${edge.source}${arrow}${edge.target}${wPart}`;
  }

  /**
   * Compute full inspection data for a single node X (MENDELU Test 1).
   * Uses backend props.node_details when present, falling back cleanly to exact client computation.
   */
  function inspectNode(graph, nodeId) {
    if (!graph || !Array.isArray(graph.nodes) || graph.nodes.length === 0) return null;
    const node = graph.nodes.find((n) => String(n.id) === String(nodeId)) || graph.nodes[0];
    const nid = String(node.id);
    const edges = graph.edges || [];
    const directed = Boolean(graph.directed);
    const props = graph.properties || {};
    const backendDetail =
      (props.node_details && (props.node_details[nid] || props.node_details[node.label])) || null;

    const predsSet = new Set();
    const succsSet = new Set();
    const neighborsSet = new Set();
    const inEdges = [];
    const outEdges = [];
    const incEdges = [];

    let dIn = 0;
    let dOut = 0;
    let dTotal = 0;

    edges.forEach((e) => {
      const s = String(e.source);
      const t = String(e.target);
      if (directed) {
        if (t === nid) {
          predsSet.add(s);
          neighborsSet.add(s);
          inEdges.push(e);
          incEdges.push(e);
          dIn += 1;
        }
        if (s === nid) {
          succsSet.add(t);
          neighborsSet.add(t);
          outEdges.push(e);
          if (t !== nid) incEdges.push(e);
          dOut += 1;
        }
      } else {
        if (s === nid && t === nid) {
          predsSet.add(nid);
          succsSet.add(nid);
          neighborsSet.add(nid);
          inEdges.push(e);
          outEdges.push(e);
          incEdges.push(e);
          dIn += 1;
          dOut += 1;
          dTotal += 2;
        } else if (s === nid) {
          predsSet.add(t);
          succsSet.add(t);
          neighborsSet.add(t);
          inEdges.push(e);
          outEdges.push(e);
          incEdges.push(e);
          dIn += 1;
          dOut += 1;
          dTotal += 1;
        } else if (t === nid) {
          predsSet.add(s);
          succsSet.add(s);
          neighborsSet.add(s);
          inEdges.push(e);
          outEdges.push(e);
          incEdges.push(e);
          dIn += 1;
          dOut += 1;
          dTotal += 1;
        }
      }
    });

    if (directed) dTotal = dIn + dOut;

    // BFS reachability from nid
    const adj = new Map(graph.nodes.map((n) => [String(n.id), []]));
    edges.forEach((e) => {
      const s = String(e.source);
      const t = String(e.target);
      if (adj.has(s) && adj.has(t)) {
        adj.get(s).push(t);
        if (!directed && s !== t) adj.get(t).push(s);
      }
    });

    const visited = new Set([nid]);
    const queue = [nid];
    while (queue.length > 0) {
      const u = queue.shift();
      for (const v of adj.get(u) || []) {
        if (!visited.has(v)) {
          visited.add(v);
          queue.push(v);
        }
      }
    }
    const reachable = Array.from(visited);

    // Heaviest and lightest incident edge
    const weightedInc = incEdges.filter((e) => e.weight !== null && e.weight !== undefined && !Number.isNaN(Number(e.weight)));
    let maxEdge = null;
    let minEdge = null;
    if (weightedInc.length > 0) {
      weightedInc.forEach((e) => {
        if (!maxEdge || Number(e.weight) > Number(maxEdge.weight)) maxEdge = e;
        if (!minEdge || Number(e.weight) < Number(minEdge.weight)) minEdge = e;
      });
    } else if (incEdges.length > 0) {
      maxEdge = incEdges[0];
      minEdge = incEdges[0];
    }

    const sortList = (arr) => Array.from(arr).sort((a, b) => a.localeCompare(b, "cs", { numeric: true }));
    const edgeNames = (arr) =>
      arr.map((e) =>
        typeof e === "string" ? e : e.label || e.id || `${e.source}-${e.target}`
      );

    const predecessors =
      backendDetail && Array.isArray(backendDetail.predecessors) ? backendDetail.predecessors : sortList(predsSet);
    const successors =
      backendDetail && Array.isArray(backendDetail.successors) ? backendDetail.successors : sortList(succsSet);
    const neighbors =
      backendDetail && Array.isArray(backendDetail.neighbors) ? backendDetail.neighbors : sortList(neighborsSet);

    return {
      id: nid,
      label: node.label || nid,
      predecessors,
      successors,
      neighbors,
      inEdges:
        backendDetail && Array.isArray(backendDetail.in_edges)
          ? edgeNames(backendDetail.in_edges)
          : edgeNames(inEdges),
      outEdges:
        backendDetail && Array.isArray(backendDetail.out_edges)
          ? edgeNames(backendDetail.out_edges)
          : edgeNames(outEdges),
      incidentEdges:
        backendDetail && Array.isArray(backendDetail.incident_edges)
          ? edgeNames(backendDetail.incident_edges)
          : edgeNames(incEdges),
      inDegree: backendDetail && backendDetail.in_degree !== undefined ? backendDetail.in_degree : dIn,
      outDegree: backendDetail && backendDetail.out_degree !== undefined ? backendDetail.out_degree : dOut,
      degree: backendDetail && backendDetail.degree !== undefined ? backendDetail.degree : dTotal,
      maxEdgeText:
        backendDetail && backendDetail.heaviest_edge
          ? typeof backendDetail.heaviest_edge === "string"
            ? backendDetail.heaviest_edge
            : formatEdgeBrief(backendDetail.heaviest_edge, directed)
          : formatEdgeBrief(maxEdge, directed),
      minEdgeText:
        backendDetail && backendDetail.lightest_edge
          ? typeof backendDetail.lightest_edge === "string"
            ? backendDetail.lightest_edge
            : formatEdgeBrief(backendDetail.lightest_edge, directed)
          : formatEdgeBrief(minEdge, directed),
      reachable:
        backendDetail && Array.isArray(backendDetail.reachable)
          ? backendDetail.reachable
          : sortList(reachable),
    };
  }

  /**
   * Extract the 10 canonical MENDELU graph properties plus secondary diagnostics.
   */
  function extractTenProperties(graph) {
    const props = (graph && graph.properties) || {};
    const nodes = (graph && graph.nodes) || [];
    const edges = (graph && graph.edges) || [];
    const directed = Boolean(graph && graph.directed);
    const weighted = Boolean(graph && graph.weighted);

    const loopCount =
      props.loop_count !== undefined && props.loop_count !== null
        ? props.loop_count
        : edges.filter((e) => String(e.source) === String(e.target)).length;

    const hasMultiedges =
      props.has_multiedges !== undefined
        ? Boolean(props.has_multiedges)
        : (() => {
            const seen = new Set();
            for (const e of edges) {
              const s = String(e.source);
              const t = String(e.target);
              const key = directed ? `${s}->${t}` : s <= t ? `${s}--${t}` : `${t}--${s}`;
              if (seen.has(key)) return true;
              seen.add(key);
            }
            return false;
          })();

    const isProsty = props.is_prosty !== undefined ? Boolean(props.is_prosty) : !hasMultiedges;
    const isJednoduchy =
      props.is_jednoduchy !== undefined
        ? Boolean(props.is_jednoduchy)
        : props.is_simple !== undefined
        ? Boolean(props.is_simple)
        : isProsty && loopCount === 0;

    let connectivityLabel = props.connectivity_label;
    if (!connectivityLabel) {
      if (directed) {
        if (props.is_strongly_connected) connectivityLabel = "Silně souvislý";
        else if (props.is_connected) connectivityLabel = "Slabě souvislý";
        else connectivityLabel = "Nesouvislý";
      } else {
        connectivityLabel = props.is_connected ? "Souvislý" : "Nesouvislý";
      }
    }

    let regularDegree = props.regular_degree;
    if (regularDegree === undefined && props.is_regular && nodes.length > 0) {
      const d0 = inspectNode(graph, nodes[0].id);
      if (d0) regularDegree = directed ? d0.outDegree : d0.degree;
    }

    const regularText = props.is_regular
      ? regularDegree !== undefined && regularDegree !== null
        ? `Ano (${regularDegree}-reg.)`
        : "Ano"
      : "Ne";

    const ten = [
      { key: "weighted", label: "Ohodnocený", value: weighted ? "Ano" : "Ne", bool: weighted },
      { key: "directed", label: "Orientovaný", value: directed ? "Ano" : "Ne", bool: directed },
      {
        key: "connectivity",
        label: "Souvislost",
        value: connectivityLabel,
        bool: Boolean(props.is_connected || props.is_strongly_connected),
      },
      { key: "prosty", label: "Prostý", value: isProsty ? "Ano" : "Ne", bool: isProsty },
      { key: "jednoduchy", label: "Jednoduchý", value: isJednoduchy ? "Ano" : "Ne", bool: isJednoduchy },
      {
        key: "planar",
        label: "Rovinný",
        value: props.is_planar === undefined ? "—" : props.is_planar ? "Ano" : "Ne",
        bool: props.is_planar,
      },
      {
        key: "finite",
        label: "Konečný",
        value: props.is_finite === false ? "Ne" : "Ano",
        bool: props.is_finite !== false,
      },
      {
        key: "complete",
        label: "Úplný",
        value: props.is_complete === undefined ? "—" : props.is_complete ? "Ano" : "Ne",
        bool: props.is_complete,
      },
      {
        key: "regular",
        label: "Regulární",
        value: props.is_regular === undefined ? "—" : regularText,
        bool: props.is_regular,
      },
      {
        key: "bipartite",
        label: "Bipartitní",
        value: props.is_bipartite === undefined ? "—" : props.is_bipartite ? "Ano" : "Ne",
        bool: props.is_bipartite,
      },
    ];

    const spanning =
      props.spanning_tree_count !== undefined && props.spanning_tree_count !== null
        ? String(props.spanning_tree_count)
        : props.spanning_trees !== undefined && props.spanning_trees !== null
        ? String(props.spanning_trees)
        : "—";

    const treeInfo = props.is_bst
      ? `BST (kořen ${props.tree_root || "—"})`
      : props.is_tree
      ? `Ano${props.tree_root ? ` (kořen ${props.tree_root})` : ""}`
      : props.tree_root
      ? `Kořen: ${props.tree_root}`
      : "Ne";

    const extras = [
      { key: "loops", label: "Smyčky", value: String(loopCount), bool: loopCount === 0 ? null : false },
      {
        key: "neg_cycle",
        label: "Záporný cyklus",
        value: props.has_negative_cycle === true ? "Ano" : props.has_negative_cycle === false ? "Ne" : "Ne",
        bool: props.has_negative_cycle === true ? false : null,
      },
      { key: "spanning", label: "Počet koster (Kirchhoff)", value: spanning, bool: null },
      { key: "tree_bst", label: "Strom / Kořen / BST", value: treeInfo, bool: Boolean(props.is_tree || props.is_bst) },
    ];

    return { ten, extras };
  }

  /**
   * Compute global graph extremes for Test 1 quick reference.
   */
  function computeGlobalExtremes(graph) {
    if (!graph || !Array.isArray(graph.nodes) || graph.nodes.length === 0) return null;
    const props = graph.properties || {};
    const directed = Boolean(graph.directed);
    const nodes = graph.nodes;
    const edges = graph.edges || [];

    const inspections = nodes.map((n) => inspectNode(graph, n.id));
    const pickExtreme = (getter, isMax) => {
      if (inspections.length === 0) return { val: 0, nodes: [] };
      const vals = inspections.map((x) => getter(x));
      const target = isMax ? Math.max(...vals) : Math.min(...vals);
      return {
        val: target,
        nodes: inspections.filter((x) => getter(x) === target).map((x) => x.label),
      };
    };

    const maxSucc = pickExtreme((x) => x.successors.length, true);
    const minSucc = pickExtreme((x) => x.successors.length, false);
    const maxPred = pickExtreme((x) => x.predecessors.length, true);
    const minPred = pickExtreme((x) => x.predecessors.length, false);
    const maxDeg = pickExtreme((x) => x.degree, true);
    const minDeg = pickExtreme((x) => x.degree, false);

    const wEdges = edges.filter((e) => e.weight !== null && e.weight !== undefined && !Number.isNaN(Number(e.weight)));
    let maxEdge = null;
    let minEdge = null;
    wEdges.forEach((e) => {
      if (!maxEdge || Number(e.weight) > Number(maxEdge.weight)) maxEdge = e;
      if (!minEdge || Number(e.weight) < Number(minEdge.weight)) minEdge = e;
    });

    // Global shortest non-trivial path from distance matrix if available
    let globalShortest = "—";
    if (props.extremes && props.extremes.shortest_path) {
      const sp = props.extremes.shortest_path;
      globalShortest =
        typeof sp === "string"
          ? sp
          : `${sp.source} → ${sp.target} (délka ${formatWeight(sp.distance)})`;
    } else if (props.distance_matrix && Array.isArray(props.distance_matrix.matrix)) {
      const labels = props.distance_matrix.labels || nodes.map((n) => n.id);
      const mat = props.distance_matrix.matrix;
      let best = null;
      for (let i = 0; i < mat.length; i++) {
        for (let j = 0; j < mat[i].length; j++) {
          if (i === j) continue;
          const v = mat[i][j];
          if (v !== null && v !== undefined && v !== "inf" && v !== "∞" && !Number.isNaN(Number(v))) {
            const num = Number(v);
            if (!best || num < best.dist) {
              best = { u: labels[i], v: labels[j], dist: num };
            }
          }
        }
      }
      if (best) {
        globalShortest = `${best.u} ${directed ? "→" : "—"} ${best.v} (d = ${formatWeight(best.dist)})`;
      }
    }

    return {
      maxSucc: `${maxSucc.nodes.join(", ")} (${maxSucc.val})`,
      minSucc: `${minSucc.nodes.join(", ")} (${minSucc.val})`,
      maxPred: `${maxPred.nodes.join(", ")} (${maxPred.val})`,
      minPred: `${minPred.nodes.join(", ")} (${minPred.val})`,
      maxDeg: `${maxDeg.nodes.join(", ")} (d = ${maxDeg.val})`,
      minDeg: `${minDeg.nodes.join(", ")} (d = ${minDeg.val})`,
      heaviestEdge: maxEdge ? formatEdgeBrief(maxEdge, directed) : "—",
      lightestEdge: minEdge ? formatEdgeBrief(minEdge, directed) : "—",
      globalShortest,
    };
  }

  /**
   * Build matrix row/col labels and optional fallback matrix on the client
   * (useful for student blank tables in Exam A4 or fallback display).
   */
  function getMatrixSkeleton(graph, matrixType) {
    const nodes = (graph && graph.nodes) || [];
    const edges = (graph && graph.edges) || [];
    const nodeLabels = nodes.map((n) => n.label || n.id);
    if (matrixType === "incidence") {
      const edgeLabels = edges.map((e, idx) => e.label || e.id || `h${idx + 1}`);
      return { rowLabels: nodeLabels, colLabels: edgeLabels };
    }
    return { rowLabels: nodeLabels, colLabels: nodeLabels };
  }

  function el(tag, attrs = {}, textContent = null) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== null && v !== undefined) {
        node.setAttribute(k, String(v));
      }
    }
    if (textContent !== null && textContent !== undefined) {
      node.textContent = String(textContent);
    }
    return node;
  }

  /**
   * Ensure all nodes have usable coordinates inside [PAD..VB_W-PAD, PAD..VB_H-PAD].
   */
  function ensureValidPositions(nodes) {
    if (!nodes || nodes.length === 0) return false;
    const allZero = nodes.every(
      (n) => (!n.x && !n.y) || (Math.abs(n.x) < 1e-6 && Math.abs(n.y) < 1e-6)
    );
    if (allZero) {
      const cx = VB_W / 2;
      const cy = VB_H / 2;
      const rx = Math.min(340, Math.max(140, nodes.length * 36));
      const ry = Math.min(220, Math.max(110, nodes.length * 24));
      nodes.forEach((n, i) => {
        const angle = (2 * Math.PI * i) / nodes.length - Math.PI / 2;
        n.x = Math.round(cx + rx * Math.cos(angle));
        n.y = Math.round(cy + ry * Math.sin(angle));
      });
      return true;
    }

    const xs = nodes.map((n) => Number(n.x) || 0);
    const ys = nodes.map((n) => Number(n.y) || 0);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const spanX = maxX - minX;
    const spanY = maxY - minY;

    if (spanX <= 2.5 && spanY <= 2.5 && (spanX > 0 || spanY > 0)) {
      nodes.forEach((n) => {
        const nx = spanX > 0 ? (n.x - minX) / spanX : 0.5;
        const ny = spanY > 0 ? (n.y - minY) / spanY : 0.5;
        n.x = Math.round(PAD + nx * (VB_W - 2 * PAD));
        n.y = Math.round(PAD + ny * (VB_H - 2 * PAD));
      });
      return true;
    }
    return false;
  }

  /**
   * Build marker definitions for directed arrows in all semantic states.
   */
  function createDefs(prefix) {
    const defs = el("defs");
    const variants = [
      { id: `${prefix}-arrow-default`, color: COLORS.defaultEdge },
      { id: `${prefix}-arrow-active`, color: COLORS.active },
      { id: `${prefix}-arrow-accepted`, color: COLORS.accepted },
      { id: `${prefix}-arrow-rejected`, color: COLORS.rejected },
    ];

    variants.forEach(({ id, color }) => {
      const marker = el("marker", {
        id,
        viewBox: "0 0 10 10",
        refX: "8.5",
        refY: "5",
        markerWidth: "6.5",
        markerHeight: "6.5",
        orient: "auto-start-reverse",
      });
      marker.appendChild(
        el("path", {
          d: "M 0 1.2 L 9.2 5 L 0 8.8 z",
          fill: color,
        })
      );
      defs.appendChild(marker);
    });

    return defs;
  }

  /**
   * Match whether an edge is contained in a highlight list from backend solver.
   */
  function matchEdgeInList(edge, list, directed) {
    if (!Array.isArray(list) || list.length === 0) return false;
    const u = String(edge.source);
    const v = String(edge.target);
    const eid = String(edge.id || "");
    const elabel = String(edge.label || "");

    for (const item of list) {
      if (typeof item === "string") {
        if (item === eid || (elabel && item === elabel)) return true;
        if (item === `${u}-${v}` || item === `${u}->${v}` || item === `${u},${v}`) return true;
        if (!directed && (item === `${v}-${u}` || item === `${v}->${u}` || item === `${v},${u}`)) return true;
      } else if (Array.isArray(item) && item.length >= 2) {
        const a = String(item[0]);
        const b = String(item[1]);
        if (a === u && b === v) return true;
        if (!directed && a === v && b === u) return true;
      } else if (item && typeof item === "object") {
        if (item.id && String(item.id) === eid) return true;
        if (item.source && item.target) {
          if (String(item.source) === u && String(item.target) === v) return true;
          if (!directed && String(item.source) === v && String(item.target) === u) return true;
        }
      }
    }
    return false;
  }

  /**
   * Compute geometry (SVG path `d` and badge anchor `{x, y}`) for each edge,
   * gracefully curving bidirectional edges, parallel edges, and self-loops.
   */
  function computeEdgeGeometry(edges, nodeMap, directed) {
    const pairGroups = new Map();
    edges.forEach((edge, idx) => {
      const u = String(edge.source);
      const v = String(edge.target);
      const key = u <= v ? `${u}__${v}` : `${v}__${u}`;
      if (!pairGroups.has(key)) pairGroups.set(key, []);
      pairGroups.get(key).push({ edge, idx });
    });

    const geomMap = new Map();

    pairGroups.forEach((group) => {
      const count = group.length;
      group.forEach(({ edge }, pos) => {
        const src = nodeMap.get(String(edge.source));
        const tgt = nodeMap.get(String(edge.target));
        if (!src || !tgt) return;

        // Self-loop
        if (String(edge.source) === String(edge.target)) {
          const loopH = 48 + pos * 18;
          const x1 = src.x - 10;
          const y1 = src.y - NODE_R + 2;
          const x2 = src.x + 10;
          const y2 = src.y - NODE_R + 2;
          const c1x = src.x - 36 - pos * 10;
          const c1y = src.y - NODE_R - loopH;
          const c2x = src.x + 36 + pos * 10;
          const c2y = src.y - NODE_R - loopH;
          geomMap.set(edge.id, {
            d: `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${c1x.toFixed(1)} ${c1y.toFixed(1)}, ${c2x.toFixed(1)} ${c2y.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`,
            labelX: src.x,
            labelY: src.y - NODE_R - loopH * 0.78,
          });
          return;
        }

        const dx = tgt.x - src.x;
        const dy = tgt.y - src.y;
        const dist = Math.hypot(dx, dy) || 1;
        const ux = dx / dist;
        const uy = dy / dist;

        let px = -uy;
        let py = ux;

        if (count === 1) {
          const startPad = NODE_R + 2;
          const endPad = directed ? NODE_R + 6 : NODE_R + 2;
          const sx = src.x + ux * startPad;
          const sy = src.y + uy * startPad;
          const tx = tgt.x - ux * endPad;
          const ty = tgt.y - uy * endPad;
          geomMap.set(edge.id, {
            d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${tx.toFixed(1)} ${ty.toFixed(1)}`,
            labelX: (sx + tx) / 2,
            labelY: (sy + ty) / 2,
          });
        } else {
          const canonicalFlip = String(edge.source) > String(edge.target) ? -1 : 1;
          px *= canonicalFlip;
          py *= canonicalFlip;

          const spread = 34;
          const offsetIndex = pos - (count - 1) / 2;
          const curveOffset = offsetIndex * spread * 2;

          const midX = (src.x + tgt.x) / 2 + px * curveOffset;
          const midY = (src.y + tgt.y) / 2 + py * curveOffset;

          const sdx = midX - src.x;
          const sdy = midY - src.y;
          const sdist = Math.hypot(sdx, sdy) || 1;
          const tdx = midX - tgt.x;
          const tdy = midY - tgt.y;
          const tdist = Math.hypot(tdx, tdy) || 1;

          const startPad = NODE_R + 2;
          const endPad = directed ? NODE_R + 6 : NODE_R + 2;

          const sx = src.x + (sdx / sdist) * startPad;
          const sy = src.y + (sdy / sdist) * startPad;
          const tx = tgt.x + (tdx / tdist) * endPad;
          const ty = tgt.y + (tdy / tdist) * endPad;

          const lx = 0.25 * sx + 0.5 * midX + 0.25 * tx;
          const ly = 0.25 * sy + 0.5 * midY + 0.25 * ty;

          geomMap.set(edge.id, {
            d: `M ${sx.toFixed(1)} ${sy.toFixed(1)} Q ${midX.toFixed(1)} ${midY.toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}`,
            labelX: lx,
            labelY: ly,
          });
        }
      });
    });

    return geomMap;
  }

  /**
   * Compute layout coordinates for a graph without mutating backend until saved.
   * @param {object} graph
   * @param {"circle"|"force"|"layered"|"bipartite"|"tree"} layoutType
   * @returns {Object.<string, {x: number, y: number}>}
   */
  function computeLayout(graph, layoutType) {
    const nodes = graph.nodes || [];
    const edges = graph.edges || [];
    const n = nodes.length;
    const positions = {};
    if (n === 0) return positions;

    if (layoutType === "circle") {
      const cx = VB_W / 2;
      const cy = VB_H / 2;
      const rx = Math.min(370, Math.max(150, n * 34));
      const ry = Math.min(230, Math.max(120, n * 22));
      nodes.forEach((node, i) => {
        const a = (2 * Math.PI * i) / n - Math.PI / 2;
        positions[node.id] = {
          x: Math.round(cx + rx * Math.cos(a)),
          y: Math.round(cy + ry * Math.sin(a)),
        };
      });
      return positions;
    }

    if (layoutType === "tree") {
      const nodeMap = new Map(nodes.map((node) => [String(node.id), node]));
      const adj = new Map(nodes.map((node) => [String(node.id), []]));
      const inDeg = new Map(nodes.map((node) => [String(node.id), 0]));

      edges.forEach((e) => {
        const s = String(e.source);
        const t = String(e.target);
        if (!adj.has(s) || !adj.has(t) || s === t) return;
        adj.get(s).push(t);
        inDeg.set(t, (inDeg.get(t) || 0) + 1);
        if (!graph.directed) {
          adj.get(t).push(s);
        }
      });

      const parseNum = (id) => {
        const nd = nodeMap.get(id);
        const raw = nd ? nd.label || nd.id : id;
        const num = Number(raw);
        return Number.isFinite(num) && String(raw).trim() !== "" ? num : null;
      };

      const compareChildIds = (a, b) => {
        const na = parseNum(a);
        const nb = parseNum(b);
        if (na !== null && nb !== null) return na - nb;
        return a.localeCompare(b, "cs", { numeric: true });
      };

      // Pick primary root
      const preferredRoot =
        graph.properties && graph.properties.tree_root && nodeMap.has(String(graph.properties.tree_root))
          ? String(graph.properties.tree_root)
          : null;

      const rootCandidates = [];
      if (preferredRoot) rootCandidates.push(preferredRoot);
      if (graph.directed) {
        nodes.forEach((node) => {
          const id = String(node.id);
          if (inDeg.get(id) === 0 && !rootCandidates.includes(id)) rootCandidates.push(id);
        });
      }
      nodes.forEach((node) => {
        const id = String(node.id);
        if (!rootCandidates.includes(id)) rootCandidates.push(id);
      });

      const visited = new Set();
      const childrenMap = new Map(nodes.map((node) => [String(node.id), []]));
      const depthMap = new Map();
      const forestRoots = [];

      rootCandidates.forEach((rootId) => {
        if (visited.has(rootId)) return;
        forestRoots.push(rootId);
        visited.add(rootId);
        depthMap.set(rootId, 0);
        const q = [rootId];
        while (q.length > 0) {
          const u = q.shift();
          const du = depthMap.get(u) || 0;
          const nbrs = Array.from(new Set(adj.get(u) || [])).sort(compareChildIds);
          for (const v of nbrs) {
            if (!visited.has(v)) {
              visited.add(v);
              depthMap.set(v, du + 1);
              childrenMap.get(u).push(v);
              q.push(v);
            }
          }
        }
      });

      // Assign horizontal slots via post-order traversal (respects BST left/right ordering)
      const xSlot = new Map();
      let cursor = 0;

      const assignSlots = (u) => {
        const kids = childrenMap.get(u) || [];
        if (kids.length === 0) {
          xSlot.set(u, cursor);
          cursor += 1;
          return xSlot.get(u);
        }
        // For BST single-child case with numeric keys, nudge left or right of parent
        if (kids.length === 1) {
          const parentNum = parseNum(u);
          const childNum = parseNum(kids[0]);
          if (parentNum !== null && childNum !== null) {
            if (childNum < parentNum) {
              const cx = assignSlots(kids[0]);
              cursor += 0.6;
              xSlot.set(u, cx + 0.5);
              return xSlot.get(u);
            }
            const myX = cursor;
            cursor += 0.6;
            assignSlots(kids[0]);
            xSlot.set(u, myX);
            return myX;
          }
        }
        const childXs = kids.map((k) => assignSlots(k));
        const mid = (childXs[0] + childXs[childXs.length - 1]) / 2;
        xSlot.set(u, mid);
        return mid;
      };

      forestRoots.forEach((r, idx) => {
        if (idx > 0) cursor += 1;
        assignSlots(r);
      });

      const allX = Array.from(xSlot.values());
      const minX = Math.min(...allX);
      const maxX = Math.max(...allX);
      const spanX = maxX - minX;

      const allDepth = Array.from(depthMap.values());
      const maxDepth = Math.max(0, ...allDepth);

      nodes.forEach((node) => {
        const id = String(node.id);
        const sx = xSlot.has(id) ? xSlot.get(id) : 0;
        const depth = depthMap.has(id) ? depthMap.get(id) : 0;
        const x = spanX > 0 ? PAD + ((sx - minX) / spanX) * (VB_W - 2 * PAD) : VB_W / 2;
        const y = maxDepth > 0 ? PAD + (depth / maxDepth) * (VB_H - 2 * PAD) : VB_H / 2;
        positions[node.id] = { x: Math.round(x), y: Math.round(y) };
      });
      return positions;
    }

    if (layoutType === "layered") {
      const inDeg = new Map();
      const adj = new Map();
      nodes.forEach((node) => {
        inDeg.set(node.id, 0);
        adj.set(node.id, []);
      });
      edges.forEach((e) => {
        if (adj.has(e.source) && inDeg.has(e.target) && e.source !== e.target) {
          adj.get(e.source).push(e.target);
          inDeg.set(e.target, inDeg.get(e.target) + 1);
          if (!graph.directed) {
            adj.get(e.target).push(e.source);
          }
        }
      });

      const layer = new Map();
      const queue = [];

      if (graph.directed) {
        nodes.forEach((node) => {
          if (inDeg.get(node.id) === 0) {
            layer.set(node.id, 0);
            queue.push(node.id);
          }
        });
      }
      if (queue.length === 0) {
        layer.set(nodes[0].id, 0);
        queue.push(nodes[0].id);
      }

      const visited = new Set(queue);
      while (queue.length > 0) {
        const u = queue.shift();
        const lu = layer.get(u) || 0;
        for (const v of adj.get(u) || []) {
          if (graph.directed) {
            const nextL = Math.max(layer.get(v) || 0, lu + 1);
            if (nextL <= n) {
              layer.set(v, nextL);
              if (!visited.has(v)) {
                visited.add(v);
                queue.push(v);
              }
            }
          } else if (!visited.has(v)) {
            visited.add(v);
            layer.set(v, lu + 1);
            queue.push(v);
          }
        }
      }

      nodes.forEach((node) => {
        if (!layer.has(node.id)) layer.set(node.id, 0);
      });

      const buckets = new Map();
      nodes.forEach((node) => {
        const l = layer.get(node.id) || 0;
        if (!buckets.has(l)) buckets.set(l, []);
        buckets.get(l).push(node.id);
      });

      const sortedLayers = Array.from(buckets.keys()).sort((a, b) => a - b);
      const colCount = Math.max(1, sortedLayers.length);
      sortedLayers.forEach((l, colIdx) => {
        const ids = buckets.get(l);
        const x = colCount === 1 ? VB_W / 2 : PAD + (colIdx / (colCount - 1)) * (VB_W - 2 * PAD);
        ids.forEach((id, rowIdx) => {
          const y = ids.length === 1 ? VB_H / 2 : PAD + (rowIdx / (ids.length - 1)) * (VB_H - 2 * PAD);
          positions[id] = { x: Math.round(x), y: Math.round(y) };
        });
      });
      return positions;
    }

    if (layoutType === "bipartite") {
      const adj = new Map();
      nodes.forEach((node) => adj.set(node.id, []));
      edges.forEach((e) => {
        if (adj.has(e.source) && adj.has(e.target) && e.source !== e.target) {
          adj.get(e.source).push(e.target);
          adj.get(e.target).push(e.source);
        }
      });

      const color = new Map();
      nodes.forEach((node) => {
        if (color.has(node.id)) return;
        color.set(node.id, 0);
        const q = [node.id];
        while (q.length > 0) {
          const u = q.shift();
          const c = color.get(u);
          for (const v of adj.get(u) || []) {
            if (!color.has(v)) {
              color.set(v, 1 - c);
              q.push(v);
            }
          }
        }
      });

      const left = [];
      const right = [];
      nodes.forEach((node, idx) => {
        const c = color.has(node.id) ? color.get(node.id) : idx % 2;
        if (c === 0) left.push(node.id);
        else right.push(node.id);
      });

      const placeCol = (ids, x) => {
        ids.forEach((id, idx) => {
          const y = ids.length === 1 ? VB_H / 2 : PAD + (idx / (ids.length - 1)) * (VB_H - 2 * PAD);
          positions[id] = { x: Math.round(x), y: Math.round(y) };
        });
      };
      placeCol(left, VB_W * 0.28);
      placeCol(right, VB_W * 0.72);
      return positions;
    }

    // Default: Fruchterman-Reingold force-directed layout
    const pos = new Map();
    const cx = VB_W / 2;
    const cy = VB_H / 2;
    nodes.forEach((node, i) => {
      const a = (2 * Math.PI * i) / n;
      pos.set(node.id, {
        x: cx + 220 * Math.cos(a),
        y: cy + 160 * Math.sin(a),
      });
    });

    const area = (VB_W - 2 * PAD) * (VB_H - 2 * PAD);
    const k = Math.sqrt(area / Math.max(1, n)) * 0.9;
    let temp = 140;
    const iterations = 110;

    for (let iter = 0; iter < iterations; iter++) {
      const disp = new Map();
      nodes.forEach((node) => disp.set(node.id, { x: 0, y: 0 }));

      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          const u = nodes[i].id;
          const v = nodes[j].id;
          const pu = pos.get(u);
          const pv = pos.get(v);
          const dx = pu.x - pv.x;
          const dy = pu.y - pv.y;
          const dist = Math.max(1, Math.hypot(dx, dy));
          const force = (k * k) / dist;
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          disp.get(u).x += fx;
          disp.get(u).y += fy;
          disp.get(v).x -= fx;
          disp.get(v).y -= fy;
        }
      }

      edges.forEach((e) => {
        if (e.source === e.target) return;
        const pu = pos.get(e.source);
        const pv = pos.get(e.target);
        if (!pu || !pv) return;
        const dx = pu.x - pv.x;
        const dy = pu.y - pv.y;
        const dist = Math.max(1, Math.hypot(dx, dy));
        const force = (dist * dist) / k;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        disp.get(e.source).x -= fx;
        disp.get(e.source).y -= fy;
        disp.get(e.target).x += fx;
        disp.get(e.target).y += fy;
      });

      nodes.forEach((node) => {
        const p = pos.get(node.id);
        const d = disp.get(node.id);
        d.x += (cx - p.x) * 0.04;
        d.y += (cy - p.y) * 0.04;
        const mag = Math.max(1, Math.hypot(d.x, d.y));
        const step = Math.min(mag, temp);
        p.x = Math.min(VB_W - PAD, Math.max(PAD, p.x + (d.x / mag) * step));
        p.y = Math.min(VB_H - PAD, Math.max(PAD, p.y + (d.y / mag) * step));
      });

      temp *= 0.96;
    }

    const xs = nodes.map((node) => pos.get(node.id).x);
    const ys = nodes.map((node) => pos.get(node.id).y);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1, maxY - minY);

    nodes.forEach((node) => {
      const p = pos.get(node.id);
      positions[node.id] = {
        x: Math.round(PAD + ((p.x - minX) / spanX) * (VB_W - 2 * PAD)),
        y: Math.round(PAD + ((p.y - minY) / spanY) * (VB_H - 2 * PAD)),
      };
    });

    return positions;
  }

  /**
   * Render a static (non-interactive) vector SVG of a graph — used by ExamBuilder and Exports.
   * Embeds inline styles so SVG is 100% self-contained.
   * @param {SVGSVGElement} svgEl
   * @param {object} graph
   * @param {object} [options] { step, prefix, background, highlightNodeId }
   */
  function renderStaticSVG(svgEl, graph, options = {}) {
    const prefix = options.prefix || "static";
    const step = options.step || null;
    const background = options.background || null;
    const highlightNodeId = options.highlightNodeId ? String(options.highlightNodeId) : null;

    svgEl.innerHTML = "";
    svgEl.setAttribute("viewBox", `0 0 ${VB_W} ${VB_H}`);
    svgEl.setAttribute("xmlns", SVG_NS);

    if (!graph || !graph.nodes) return;

    const nodes = graph.nodes.map((n) => Object.assign({}, n));
    ensureValidPositions(nodes);
    const edges = graph.edges || [];
    const nodeMap = new Map(nodes.map((n) => [String(n.id), n]));

    svgEl.appendChild(createDefs(prefix));

    if (background) {
      svgEl.appendChild(
        el("rect", { x: 0, y: 0, width: VB_W, height: VB_H, fill: background })
      );
    }

    const edgeLayer = el("g", { class: "layer-edges" });
    const nodeLayer = el("g", { class: "layer-nodes" });
    svgEl.appendChild(edgeLayer);
    svgEl.appendChild(nodeLayer);

    const geomMap = computeEdgeGeometry(edges, nodeMap, graph.directed);

    edges.forEach((edge) => {
      const geom = geomMap.get(edge.id);
      if (!geom) return;

      let state = "default";
      if (step) {
        if (matchEdgeInList(edge, step.accepted_edges, graph.directed)) state = "accepted";
        else if (matchEdgeInList(edge, step.active_edges, graph.directed)) state = "active";
        else if (matchEdgeInList(edge, step.rejected_edges, graph.directed)) state = "rejected";
      }

      const strokeColor =
        state === "accepted"
          ? COLORS.accepted
          : state === "active"
          ? COLORS.active
          : state === "rejected"
          ? COLORS.rejected
          : COLORS.defaultEdge;
      const strokeWidth = state === "accepted" ? 3.5 : state === "active" ? 3.2 : 2.2;

      const g = el("g");
      const pathAttrs = {
        d: geom.d,
        fill: "none",
        stroke: strokeColor,
        "stroke-width": strokeWidth,
        "stroke-linecap": "round",
      };
      if (state === "rejected") {
        pathAttrs["stroke-dasharray"] = "6 4";
        pathAttrs.opacity = "0.75";
      }
      if (graph.directed) {
        pathAttrs["marker-end"] = `url(#${prefix}-arrow-${state})`;
      }
      g.appendChild(el("path", pathAttrs));

      if (graph.weighted && edge.weight !== null && edge.weight !== undefined) {
        const textStr = String(edge.weight);
        const pillW = Math.max(24, textStr.length * 8 + 12);
        const pillH = 20;
        const bgFill =
          state === "accepted"
            ? COLORS.acceptedBg
            : state === "active"
            ? COLORS.activeBg
            : state === "rejected"
            ? COLORS.rejectedBg
            : COLORS.white;
        const bgStroke = state === "default" ? COLORS.pillStroke : strokeColor;

        g.appendChild(
          el("rect", {
            x: (geom.labelX - pillW / 2).toFixed(1),
            y: (geom.labelY - pillH / 2).toFixed(1),
            width: pillW,
            height: pillH,
            rx: 6,
            fill: bgFill,
            stroke: bgStroke,
            "stroke-width": 1.2,
          })
        );
        g.appendChild(
          el(
            "text",
            {
              x: geom.labelX.toFixed(1),
              y: geom.labelY.toFixed(1),
              "font-family": "ui-monospace, Menlo, Consolas, monospace",
              "font-size": 12,
              "font-weight": 700,
              fill: COLORS.ink,
              "text-anchor": "middle",
              "dominant-baseline": "central",
            },
            textStr
          )
        );
      }

      edgeLayer.appendChild(g);
    });

    const activeNodes = new Set((step && step.active_nodes ? step.active_nodes : []).map(String));
    const visitedNodes = new Set((step && step.visited_nodes ? step.visited_nodes : []).map(String));

    nodes.forEach((node) => {
      const nid = String(node.id);
      const isActive = activeNodes.has(nid) || activeNodes.has(String(node.label));
      const isVisited = visitedNodes.has(nid) || visitedNodes.has(String(node.label));
      const isFocus = highlightNodeId && (nid === highlightNodeId || String(node.label) === highlightNodeId);

      const fill = isActive
        ? COLORS.activeBg
        : isVisited
        ? COLORS.acceptedBg
        : isFocus
        ? COLORS.pefIceStrong
        : COLORS.white;
      const stroke = isActive
        ? COLORS.active
        : isVisited
        ? COLORS.accepted
        : isFocus
        ? COLORS.pefAccent
        : COLORS.pefBlue;

      const g = el("g");
      if (isFocus) {
        g.appendChild(
          el("circle", {
            cx: node.x,
            cy: node.y,
            r: NODE_R + 5,
            fill: "none",
            stroke: COLORS.pefAccent,
            "stroke-width": 3,
            "stroke-opacity": 0.45,
          })
        );
      }
      g.appendChild(
        el("circle", {
          cx: node.x,
          cy: node.y,
          r: NODE_R,
          fill,
          stroke,
          "stroke-width": isActive || isFocus ? 3.2 : 2.5,
        })
      );
      g.appendChild(
        el(
          "text",
          {
            x: node.x,
            y: node.y,
            "font-family": "Inter, -apple-system, Segoe UI, Arial, sans-serif",
            "font-size": 14,
            "font-weight": 700,
            fill: COLORS.ink,
            "text-anchor": "middle",
            "dominant-baseline": "central",
          },
          node.label || node.id
        )
      );
      nodeLayer.appendChild(g);
    });
  }

  /**
   * Interactive Studio SVG Graph Canvas class.
   */
  class GraphCanvas {
    constructor(svgElement, containerElement, callbacks = {}) {
      this.svg = svgElement;
      this.container = containerElement;
      this.callbacks = callbacks;

      this.graph = null;
      this.step = null;
      this.mode = "select"; // "select" | "add-node" | "add-edge" | "delete"
      this.edgeSourceId = null;
      this.selectedNodeId = null;

      this.vb = { x: 0, y: 0, w: VB_W, h: VB_H };

      this.draggingNode = null;
      this.panning = null;
      this.didDrag = false;
      this.saveTimer = null;

      this._bindEvents();
    }

    setGraph(graph) {
      this.graph = graph;
      this.step = null;
      this.edgeSourceId = null;
      if (this.graph && Array.isArray(this.graph.nodes)) {
        ensureValidPositions(this.graph.nodes);
        if (
          this.selectedNodeId &&
          !this.graph.nodes.some((n) => String(n.id) === String(this.selectedNodeId))
        ) {
          this.selectedNodeId = this.graph.nodes[0] ? String(this.graph.nodes[0].id) : null;
        }
      } else {
        this.selectedNodeId = null;
      }
      this.resetView();
      this.render();
    }

    setSelectedNode(nodeId) {
      this.selectedNodeId = nodeId ? String(nodeId) : null;
      this.render();
    }

    setStep(step) {
      this.step = step || null;
      this.render();
    }

    setMode(mode) {
      this.mode = mode || "select";
      this.edgeSourceId = null;
      this.container.classList.remove("mode-select", "mode-add-node", "mode-add-edge", "mode-delete");
      this.container.classList.add(`mode-${this.mode}`);
      this.render();
    }

    clearEdgeSource() {
      const hadSource = this.edgeSourceId !== null;
      this.edgeSourceId = null;
      if (hadSource) {
        this.render();
      }
      if (this.callbacks.onEdgeSourceSelected) {
        this.callbacks.onEdgeSourceSelected(null);
      }
    }

    applyLayout(layoutType) {
      if (!this.graph) return null;
      const positions = computeLayout(this.graph, layoutType);
      this.graph.nodes.forEach((n) => {
        if (positions[n.id]) {
          n.x = positions[n.id].x;
          n.y = positions[n.id].y;
        }
      });
      this.resetView();
      this.render();
      return positions;
    }

    getPositions() {
      const positions = {};
      if (!this.graph) return positions;
      this.graph.nodes.forEach((n) => {
        positions[n.id] = { x: Math.round(n.x * 10) / 10, y: Math.round(n.y * 10) / 10 };
      });
      return positions;
    }

    zoomIn() {
      this._zoomBy(0.84);
    }

    zoomOut() {
      this._zoomBy(1.18);
    }

    resetView() {
      this.vb = { x: 0, y: 0, w: VB_W, h: VB_H };
      this._applyViewBox();
    }

    _zoomBy(factor, cx = null, cy = null) {
      const newW = Math.min(VB_W * 2.2, Math.max(VB_W * 0.35, this.vb.w * factor));
      const newH = (newW / VB_W) * VB_H;
      const anchorX = cx !== null ? cx : this.vb.x + this.vb.w / 2;
      const anchorY = cy !== null ? cy : this.vb.y + this.vb.h / 2;
      const rx = (anchorX - this.vb.x) / this.vb.w;
      const ry = (anchorY - this.vb.y) / this.vb.h;
      this.vb.x = anchorX - rx * newW;
      this.vb.y = anchorY - ry * newH;
      this.vb.w = newW;
      this.vb.h = newH;
      this._applyViewBox();
    }

    _applyViewBox() {
      this.svg.setAttribute(
        "viewBox",
        `${this.vb.x.toFixed(1)} ${this.vb.y.toFixed(1)} ${this.vb.w.toFixed(1)} ${this.vb.h.toFixed(1)}`
      );
      if (this.callbacks.onZoomChange) {
        this.callbacks.onZoomChange(Math.round((VB_W / this.vb.w) * 100));
      }
    }

    _clientToSVG(clientX, clientY) {
      const rect = this.svg.getBoundingClientRect();
      if (!rect.width || !rect.height) return { x: 0, y: 0 };
      const scale = Math.min(rect.width / this.vb.w, rect.height / this.vb.h);
      const renderedW = this.vb.w * scale;
      const renderedH = this.vb.h * scale;
      const offsetX = rect.left + (rect.width - renderedW) / 2;
      const offsetY = rect.top + (rect.height - renderedH) / 2;
      return {
        x: this.vb.x + (clientX - offsetX) / scale,
        y: this.vb.y + (clientY - offsetY) / scale,
      };
    }

    render() {
      this.svg.innerHTML = "";
      this._applyViewBox();
      if (!this.graph) return;

      const nodes = this.graph.nodes || [];
      const edges = this.graph.edges || [];
      const nodeMap = new Map(nodes.map((n) => [String(n.id), n]));

      this.svg.appendChild(createDefs("studio"));

      const edgeLayer = el("g", { class: "layer-edges" });
      const nodeLayer = el("g", { class: "layer-nodes" });
      this.svg.appendChild(edgeLayer);
      this.svg.appendChild(nodeLayer);

      const geomMap = computeEdgeGeometry(edges, nodeMap, this.graph.directed);

      edges.forEach((edge) => {
        const geom = geomMap.get(edge.id);
        if (!geom) return;

        let state = "default";
        if (this.step) {
          if (matchEdgeInList(edge, this.step.accepted_edges, this.graph.directed)) state = "accepted";
          else if (matchEdgeInList(edge, this.step.active_edges, this.graph.directed)) state = "active";
          else if (matchEdgeInList(edge, this.step.rejected_edges, this.graph.directed)) state = "rejected";
        }

        const g = el("g", {
          class: `graph-edge-group${state !== "default" ? " edge-" + state : ""}`,
          "data-edge-id": edge.id,
        });

        const titleText = `${edge.label || edge.id}: ${edge.source} ${this.graph.directed ? "→" : "—"} ${edge.target}${
          this.graph.weighted && edge.weight !== null && edge.weight !== undefined ? ` (váha ${edge.weight})` : ""
        } — dvojklik pro úpravu váhy`;
        g.appendChild(el("title", {}, titleText));

        g.appendChild(el("path", { class: "graph-edge-hit", d: geom.d }));

        const pathAttrs = { class: "graph-edge-path", d: geom.d };
        if (this.graph.directed) {
          pathAttrs["marker-end"] = `url(#studio-arrow-${state})`;
        }
        g.appendChild(el("path", pathAttrs));

        if (this.graph.weighted && edge.weight !== null && edge.weight !== undefined) {
          const textStr = String(edge.weight);
          const pillW = Math.max(24, textStr.length * 8 + 12);
          const pillH = 20;
          g.appendChild(
            el("rect", {
              class: "edge-weight-bg",
              x: (geom.labelX - pillW / 2).toFixed(1),
              y: (geom.labelY - pillH / 2).toFixed(1),
              width: pillW,
              height: pillH,
              rx: 6,
            })
          );
          g.appendChild(
            el(
              "text",
              {
                class: "edge-weight-text",
                x: geom.labelX.toFixed(1),
                y: geom.labelY.toFixed(1),
              },
              textStr
            )
          );
        }

        edgeLayer.appendChild(g);
      });

      const activeNodes = new Set((this.step && this.step.active_nodes ? this.step.active_nodes : []).map(String));
      const visitedNodes = new Set((this.step && this.step.visited_nodes ? this.step.visited_nodes : []).map(String));

      nodes.forEach((node) => {
        const nid = String(node.id);
        const isActive = activeNodes.has(nid) || activeNodes.has(String(node.label));
        const isVisited = visitedNodes.has(nid) || visitedNodes.has(String(node.label));
        const isSelected =
          this.mode === "add-edge"
            ? this.edgeSourceId === nid
            : this.mode === "select" && this.selectedNodeId === nid;

        const classes = ["graph-node-group"];
        if (isActive) classes.push("node-active");
        else if (isVisited) classes.push("node-visited");
        if (isSelected) classes.push("is-selected");

        const g = el("g", {
          class: classes.join(" "),
          "data-node-id": nid,
        });

        g.appendChild(el("title", {}, `Uzel ${node.label || nid} — kliknutím otevřete Inspektor`));
        g.appendChild(el("circle", { class: "node-ring", cx: node.x, cy: node.y, r: NODE_R + 5 }));
        g.appendChild(el("circle", { class: "node-circle", cx: node.x, cy: node.y, r: NODE_R }));
        g.appendChild(el("text", { class: "node-label", x: node.x, y: node.y }, node.label || nid));

        nodeLayer.appendChild(g);
      });
    }

    _bindEvents() {
      this.svg.addEventListener("pointerdown", (e) => {
        if (!this.graph) return;
        const nodeGroup = e.target.closest(".graph-node-group");
        const edgeGroup = e.target.closest(".graph-edge-group");
        const pt = this._clientToSVG(e.clientX, e.clientY);

        if (this.mode === "delete") {
          if (nodeGroup) {
            const nodeId = nodeGroup.getAttribute("data-node-id");
            if (this.callbacks.onDeleteNode) this.callbacks.onDeleteNode(nodeId);
          } else if (edgeGroup) {
            const edgeId = edgeGroup.getAttribute("data-edge-id");
            if (this.callbacks.onDeleteEdge) this.callbacks.onDeleteEdge(edgeId);
          }
          return;
        }

        if (this.mode === "add-node") {
          if (!nodeGroup) {
            const x = Math.round(Math.max(24, Math.min(VB_W - 24, pt.x)));
            const y = Math.round(Math.max(24, Math.min(VB_H - 24, pt.y)));
            if (this.callbacks.onAddNode) this.callbacks.onAddNode(x, y);
          }
          return;
        }

        if (this.mode === "add-edge") {
          if (nodeGroup) {
            const nodeId = nodeGroup.getAttribute("data-node-id");
            if (!this.edgeSourceId) {
              this.edgeSourceId = nodeId;
              this.render();
              if (this.callbacks.onEdgeSourceSelected) this.callbacks.onEdgeSourceSelected(nodeId);
            } else {
              const sourceId = this.edgeSourceId;
              this.clearEdgeSource();
              if (this.callbacks.onAddEdge) this.callbacks.onAddEdge(sourceId, nodeId);
            }
          } else {
            this.clearEdgeSource();
          }
          return;
        }

        // Default "select" mode: drag/select node or pan canvas
        if (nodeGroup) {
          const nodeId = nodeGroup.getAttribute("data-node-id");
          const nodeObj = this.graph.nodes.find((n) => String(n.id) === nodeId);
          if (nodeObj) {
            this.draggingNode = {
              node: nodeObj,
              startX: nodeObj.x,
              startY: nodeObj.y,
              offsetX: nodeObj.x - pt.x,
              offsetY: nodeObj.y - pt.y,
            };
            this.didDrag = false;
            this.svg.setPointerCapture(e.pointerId);
          }
        } else if (!edgeGroup) {
          this.panning = {
            startClientX: e.clientX,
            startClientY: e.clientY,
            startVbX: this.vb.x,
            startVbY: this.vb.y,
          };
          this.svg.setPointerCapture(e.pointerId);
        }
      });

      this.svg.addEventListener("pointermove", (e) => {
        if (this.draggingNode) {
          const pt = this._clientToSVG(e.clientX, e.clientY);
          const nx = Math.round((pt.x + this.draggingNode.offsetX) * 10) / 10;
          const ny = Math.round((pt.y + this.draggingNode.offsetY) * 10) / 10;
          if (
            Math.abs(nx - this.draggingNode.startX) > 3 ||
            Math.abs(ny - this.draggingNode.startY) > 3
          ) {
            this.didDrag = true;
          }
          if (this.didDrag) {
            this.draggingNode.node.x = nx;
            this.draggingNode.node.y = ny;
            this.render();
          }
          return;
        }

        if (this.panning) {
          const rect = this.svg.getBoundingClientRect();
          const scale = Math.min(rect.width / this.vb.w, rect.height / this.vb.h) || 1;
          const dx = (e.clientX - this.panning.startClientX) / scale;
          const dy = (e.clientY - this.panning.startClientY) / scale;
          this.vb.x = this.panning.startVbX - dx;
          this.vb.y = this.panning.startVbY - dy;
          this._applyViewBox();
        }
      });

      const finishPointer = (e) => {
        if (this.draggingNode) {
          const moved = this.didDrag;
          const clickedNodeId = String(this.draggingNode.node.id);
          this.draggingNode = null;
          this.didDrag = false;
          if (this.svg.hasPointerCapture(e.pointerId)) {
            this.svg.releasePointerCapture(e.pointerId);
          }
          if (moved) {
            if (this.callbacks.onLayoutChange) {
              clearTimeout(this.saveTimer);
              this.saveTimer = setTimeout(() => {
                this.callbacks.onLayoutChange(this.getPositions());
              }, 450);
            }
          } else {
            // Pure click without drag -> select node & focus Inspector
            this.selectedNodeId = clickedNodeId;
            this.render();
            if (this.callbacks.onSelectNode) {
              this.callbacks.onSelectNode(clickedNodeId);
            }
          }
        }
        if (this.panning) {
          this.panning = null;
          if (this.svg.hasPointerCapture(e.pointerId)) {
            this.svg.releasePointerCapture(e.pointerId);
          }
        }
      };

      this.svg.addEventListener("pointerup", finishPointer);
      this.svg.addEventListener("pointercancel", finishPointer);

      // Double-click edge or weight pill -> quick weight edit (works in select/add-edge/add-node modes)
      this.svg.addEventListener("dblclick", (e) => {
        if (!this.graph || this.mode === "delete") return;
        const edgeGroup = e.target.closest(".graph-edge-group");
        if (edgeGroup) {
          e.preventDefault();
          const edgeId = edgeGroup.getAttribute("data-edge-id");
          if (edgeId && this.callbacks.onEditEdgeWeight) {
            this.callbacks.onEditEdgeWeight(edgeId);
          }
        }
      });

      // Wheel zoom
      this.svg.addEventListener(
        "wheel",
        (e) => {
          if (!this.graph) return;
          e.preventDefault();
          const pt = this._clientToSVG(e.clientX, e.clientY);
          const factor = e.deltaY < 0 ? 0.9 : 1.1;
          this._zoomBy(factor, pt.x, pt.y);
        },
        { passive: false }
      );
    }

    buildStandaloneSVGString() {
      const tempSvg = document.createElementNS(SVG_NS, "svg");
      renderStaticSVG(tempSvg, this.graph, {
        step: this.step,
        prefix: "export",
        background: "#ffffff",
      });
      tempSvg.setAttribute("width", String(VB_W));
      tempSvg.setAttribute("height", String(VB_H));
      return new XMLSerializer().serializeToString(tempSvg);
    }

    exportSVG(filename = "graf.svg") {
      if (!this.graph) return;
      const svgStr = this.buildStandaloneSVGString();
      const blob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
      global.API.triggerBlobDownload(blob, filename);
    }

    exportPNG(scale = 3, filename = "graf.png") {
      if (!this.graph) return Promise.resolve();
      const svgStr = this.buildStandaloneSVGString();
      const svgBlob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);

      return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement("canvas");
          canvas.width = VB_W * scale;
          canvas.height = VB_H * scale;
          const ctx = canvas.getContext("2d");
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
          URL.revokeObjectURL(url);
          canvas.toBlob((blob) => {
            if (blob) {
              global.API.triggerBlobDownload(blob, filename);
              resolve();
            } else {
              reject(new Error("Nepodařilo se vygenerovat PNG obrázek."));
            }
          }, "image/png");
        };
        img.onerror = () => {
          URL.revokeObjectURL(url);
          reject(new Error("Chyba při převodu SVG do PNG."));
        };
        img.src = url;
      });
    }
  }

  GraphCanvas.renderStaticSVG = renderStaticSVG;
  GraphCanvas.computeLayout = computeLayout;

  global.GraphUtils = {
    COLORS,
    ALGO_NEEDS,
    MATRIX_LABELS,
    escapeHTML,
    formatWeight,
    formatEdgeBrief,
    inspectNode,
    extractTenProperties,
    computeGlobalExtremes,
    getMatrixSkeleton,
  };
  global.GraphCanvas = GraphCanvas;
})(window);
