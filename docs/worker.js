// Relate WASM in a dedicated worker: loads the graph once, then answers predict and free Cypher requests.
import init, { RelateDb } from "https://cdn.jsdelivr.net/npm/@relate/relate-wasm@1.4.0/relate.js";
import { load, loadIsolates, neighbours, predict, run, subgraph } from "./lastline.js";

let db;
const log = (entry) => postMessage({ type: "log", entry });

onmessage = async ({ data: m }) => {
  try {
    if (m.type === "load") {
      const t0 = performance.now();
      await init();
      db = new RelateDb();
      const graph = await (await fetch("graph.json")).json();
      postMessage({ type: "progress", text: "building graph" });
      load(db, graph, (text) => postMessage({ type: "progress", text }));
      postMessage({ type: "progress", text: "training isolates and vector index" });
      const isolates = loadIsolates(db, graph);
      postMessage({ type: "ready", nodes: graph.nodes.length,
        rels: Object.values(graph.rels).reduce((a, r) => a + r.length, 0), isolates, ms: performance.now() - t0 });
    } else if (m.type === "predict") {
      const known = run(db, "MATCH (g:Gene) WHERE g.symbol IN $genes RETURN collect(g.symbol) AS k", { genes: m.genes })[0].k;
      postMessage({ type: "calls", id: m.id, calls: predict(db, m.genes, m.drugs, log), known,
        near: neighbours(db, m.genes, m.drugs, m.org, log) });
    } else if (m.type === "subgraph") {
      postMessage({ type: "graph", id: m.id, ...subgraph(db, m.genes, m.drug, log) });
    } else if (m.type === "query") {
      postMessage({ type: "rows", id: m.id, rows: run(db, m.query, null, log) });
    }
  } catch (e) {
    postMessage({ type: "error", id: m.id, error: String(e.message || e) });
  }
};
