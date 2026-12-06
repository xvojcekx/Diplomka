/**
 * API client wrapper for MENDELU Graph Studio REST endpoints.
 */
(function (global) {
  "use strict";

  const BASE = "/api";

  /**
   * Extract a readable Czech/API error message from a failed Response.
   * @param {Response} response
   * @returns {Promise<string>}
   */
  async function extractErrorMessage(response) {
    try {
      const data = await response.json();
      if (typeof data.detail === "string" && data.detail.trim()) {
        return data.detail;
      }
      if (Array.isArray(data.detail) && data.detail.length > 0) {
        return data.detail
          .map((item) => {
            const msg = item.msg || String(item);
            return msg.replace(/^Value error,\s*/i, "");
          })
          .join(" ");
      }
      if (data.error) return String(data.error);
      if (data.message) return String(data.message);
    } catch (_) {
      // Fallback to status text
    }
    return `Chyba serveru (${response.status} ${response.statusText || ""})`.trim();
  }

  /**
   * Perform a JSON HTTP request.
   * @param {string} path
   * @param {RequestInit} [options]
   */
  async function requestJSON(path, options = {}) {
    const headers = Object.assign(
      { Accept: "application/json" },
      options.body ? { "Content-Type": "application/json" } : {},
      options.headers || {}
    );

    let response;
    try {
      response = await fetch(`${BASE}${path}`, Object.assign({}, options, { headers }));
    } catch (_) {
      throw new Error("Nelze se připojit k backend serveru. Zkontrolujte, že aplikace běží.");
    }

    if (!response.ok) {
      const message = await extractErrorMessage(response);
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }

    if (response.status === 204) return null;
    return response.json();
  }

  /**
   * Trigger a browser file download from a Blob.
   * @param {Blob} blob
   * @param {string} filename
   */
  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /**
   * Extract filename from Content-Disposition header if present.
   * @param {Response} response
   * @param {string} fallback
   */
  function getFilenameFromResponse(response, fallback) {
    const cd = response.headers.get("Content-Disposition") || "";
    const match = cd.match(/filename\*?=(?:UTF-8''|")?([^";\n]+)"?/i);
    if (match && match[1]) {
      try {
        return decodeURIComponent(match[1].trim());
      } catch (_) {
        return match[1].trim();
      }
    }
    return fallback;
  }

  /**
   * Download binary or text file from an endpoint.
   * @param {string} path
   * @param {RequestInit} options
   * @param {string} fallbackName
   */
  async function downloadFile(path, options, fallbackName) {
    const headers = Object.assign(
      {},
      options && options.body ? { "Content-Type": "application/json" } : {},
      (options && options.headers) || {}
    );
    let response;
    try {
      response = await fetch(`${BASE}${path}`, Object.assign({}, options, { headers }));
    } catch (_) {
      throw new Error("Nelze se připojit k backend serveru při exportu souboru.");
    }
    if (!response.ok) {
      throw new Error(await extractErrorMessage(response));
    }
    const blob = await response.blob();
    const filename = getFilenameFromResponse(response, fallbackName);
    triggerBlobDownload(blob, filename);
  }

  const API = {
    async getPresets() {
      const data = await requestJSON("/presets");
      return Array.isArray(data) ? data : data.presets || [];
    },

    async getSamples() {
      const data = await requestJSON("/samples");
      return Array.isArray(data) ? data : data.samples || [];
    },

    async getTags() {
      const data = await requestJSON("/tags");
      return Array.isArray(data) ? data : data.tags || [];
    },

    async listGraphs({ tag = "", q = "" } = {}) {
      const params = new URLSearchParams();
      if (tag) params.set("tag", tag);
      if (q) params.set("q", q);
      const qs = params.toString();
      const data = await requestJSON(`/graphs${qs ? "?" + qs : ""}`);
      return Array.isArray(data) ? data : data.graphs || [];
    },

    async getGraph(id) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}`);
    },

    async generateGraphs(config) {
      return requestJSON("/graphs/generate", {
        method: "POST",
        body: JSON.stringify(config),
      });
    },

    async createEmptyGraph({ title = "Vlastní graf", tag = "Ruční návrh", directed = false, weighted = true } = {}) {
      return requestJSON("/graphs/empty", {
        method: "POST",
        body: JSON.stringify({ title, tag, directed, weighted }),
      });
    },

    async createFromPreset(presetId) {
      return requestJSON(`/graphs/preset/${encodeURIComponent(presetId)}`, {
        method: "POST",
      });
    },

    async importTG({ tg_text, title, tag }) {
      return requestJSON("/graphs/import-tg", {
        method: "POST",
        body: JSON.stringify({ tg_text, title, tag }),
      });
    },

    async importSample(filename) {
      return requestJSON(`/graphs/import-sample/${encodeURIComponent(filename)}`, {
        method: "POST",
      });
    },

    async updateLayout(id, { positions, title, tag }) {
      const payload = { positions };
      if (title !== undefined) payload.title = title;
      if (tag !== undefined) payload.tag = tag;
      return requestJSON(`/graphs/${encodeURIComponent(id)}/layout`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    },

    async updateStructure(id, { nodes, edges, directed, weighted }) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}/structure`, {
        method: "PATCH",
        body: JSON.stringify({ nodes, edges, directed, weighted }),
      });
    },

    async deleteGraph(id) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}`, {
        method: "DELETE",
      });
    },

    async solveGraph(id, { algorithm, source = null, target = null }) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}/solve`, {
        method: "POST",
        body: JSON.stringify({ algorithm, source, target }),
      });
    },

    async queryMatrix(
      id,
      { matrix_type = "adjacency_binary", power = 3, row = null, col = null, search_value = null, min_walks = null } = {}
    ) {
      const payload = { matrix_type, power };
      if (row) payload.row = row;
      if (col) payload.col = col;
      if (search_value !== null && search_value !== undefined && String(search_value).trim() !== "") {
        payload.search_value = String(search_value).trim();
      }
      if (min_walks !== null && min_walks !== undefined && String(min_walks).trim() !== "") {
        payload.min_walks = Number(min_walks);
      }
      return requestJSON(`/graphs/${encodeURIComponent(id)}/matrix`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },

    async queryWalks(id, { source, target, length = 3, max_output = 20 }) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}/walks`, {
        method: "POST",
        body: JSON.stringify({ source, target, length, max_output }),
      });
    },

    async filterGraph(id, { degree_type = null, exact_degree = null, exact_weight = null } = {}) {
      const payload = {};
      if (degree_type) payload.degree_type = degree_type;
      if (exact_degree !== null && exact_degree !== undefined && String(exact_degree).trim() !== "") {
        payload.exact_degree = Number(exact_degree);
      }
      if (exact_weight !== null && exact_weight !== undefined && String(exact_weight).trim() !== "") {
        payload.exact_weight = Number(exact_weight);
      }
      return requestJSON(`/graphs/${encodeURIComponent(id)}/filter`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },

    async bstOperation(id, { operation, value = null }) {
      const payload = { operation };
      if (value !== null && value !== undefined && String(value).trim() !== "") {
        payload.value = String(value).trim();
      }
      return requestJSON(`/graphs/${encodeURIComponent(id)}/bst`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },

    async gradeAnswer(id, { task_type, answer, source = null, target = null }) {
      return requestJSON(`/graphs/${encodeURIComponent(id)}/grade`, {
        method: "POST",
        body: JSON.stringify({ task_type, answer, source, target }),
      });
    },

    async exportGraphTG(id, filename = "graf.tg") {
      return downloadFile(`/graphs/${encodeURIComponent(id)}/export/tg`, { method: "GET" }, filename);
    },

    async exportAnalysisTxt(id, filename = "analyza.txt") {
      return downloadFile(`/graphs/${encodeURIComponent(id)}/export/analysis`, { method: "GET" }, filename);
    },

    async exportMatricesZip(id, filename = "matice_csv.zip") {
      return downloadFile(`/graphs/${encodeURIComponent(id)}/export/matrices-zip`, { method: "GET" }, filename);
    },

    async exportExamPackage(id, payload, fallbackName = "pisemka_komplet.zip") {
      return downloadFile(
        `/graphs/${encodeURIComponent(id)}/export/exam-package`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
        fallbackName
      );
    },

    async exportBatch(format, graphIds) {
      const extMap = { zip: "grafy.zip", csv: "grafy_uis.csv", json: "grafy.json" };
      return downloadFile(
        `/export/${encodeURIComponent(format)}`,
        {
          method: "POST",
          body: JSON.stringify({ graph_ids: graphIds }),
        },
        extMap[format] || `export.${format}`
      );
    },

    triggerBlobDownload,
  };

  global.API = API;
})(window);
