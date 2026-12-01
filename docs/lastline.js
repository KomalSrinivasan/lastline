// LastLine predictor on Relate WASM: the same Cypher and rules as lastline/predict.py.

export const MIN_N = 5, MIN_RATE = 0.5;

export const Q = {
  paths: `MATCH p = (g:Gene)-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(t)
      <-[:IN_CLASS|SUBCLASS_OF]-{0,6}(x)<-[:HAS_PART]-{0,1}(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN g.symbol AS gene, d.name AS drug, [n IN nodes(p) | coalesce(n.name, n.symbol)] AS path`,
  rescues: `MATCH (d:Antibiotic)-[:HAS_PART]->(i:Antibiotic)-[:INHIBITS]->(f)<-[:IS_A]-{0,6}(g:Gene)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN DISTINCT g.symbol AS gene, d.name AS drug, i.name AS inhibitor, f.name AS target`,
  parts: `MATCH (d:Antibiotic)-[:HAS_PART]->(p:Antibiotic) WHERE d.name IN $drugs
RETURN d.name AS d, collect(p.name) AS p`,
  evidence: `MATCH (g:Gene)-[e:SOLO_EVIDENCE]->(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN g.symbol AS gene, d.name AS drug, e.n AS n, e.r AS r`,
  family: `MATCH p = (g:Gene)-[:IS_A]->{1,2}(f:GeneFamily)-[e:FAMILY_EVIDENCE]->(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs AND e.n >= $min_n
RETURN g.symbol AS gene, d.name AS drug, f.name AS family, e.n AS n, e.r AS r, size(nodes(p)) AS hops
ORDER BY hops`,
  units: `MATCH (g:Gene) WHERE g.symbol IN $genes
OPTIONAL MATCH (g)-[:IS_A]->(f:GeneFamily)
RETURN g.symbol AS g, coalesce(min(f.name), g.symbol) AS u`,
  sets: `MATCH (s:GeneSet)-[e:SET_EVIDENCE]->(d:Antibiotic)
WHERE s.key IN $keys AND d.name IN $drugs
RETURN s.key AS key, d.name AS drug, e.n AS n, e.r AS r`,
};

// The subgraph behind one drug's call: knowledge paths, inhibitor links and lab evidence, as raw nodes and relationships.
export const SUB = {
  paths: `MATCH p = (g:Gene)-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(t)
      <-[:IN_CLASS|SUBCLASS_OF]-{0,6}(x)<-[:HAS_PART]-{0,1}(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name = $drug
UNWIND relationships(p) AS r WITH DISTINCT r
RETURN id(startNode(r)) AS s, id(endNode(r)) AS e, type(r) AS t, null AS er, null AS en`,
  inhibitors: `MATCH p = (d:Antibiotic {name: $drug})-[:HAS_PART]->(i:Antibiotic)-[:INHIBITS]->(f)<-[:IS_A]-{0,6}(g:Gene)
WHERE g.symbol IN $genes
UNWIND relationships(p) AS r WITH DISTINCT r
RETURN id(startNode(r)) AS s, id(endNode(r)) AS e, type(r) AS t, null AS er, null AS en`,
  evidence: `MATCH (d:Antibiotic {name: $drug})-[:HAS_PART]->{0,1}(x:Antibiotic)<-[e:SOLO_EVIDENCE]-(g:Gene)
WHERE g.symbol IN $genes
RETURN id(g) AS s, id(x) AS e, 'SOLO_EVIDENCE' AS t, e.r AS er, e.n AS en`,
  nodes: `MATCH (n) WHERE id(n) IN $ids RETURN id(n) AS i, [x IN labels(n) WHERE x <> 'N'][0] AS l, coalesce(n.name, n.symbol) AS name`,
};

export function subgraph(db, genes, drug, log) {
  const edges = [SUB.paths, SUB.inhibitors, SUB.evidence].flatMap((q) => run(db, q, { genes, drug }, log));
  const ids = [...new Set(edges.flatMap((x) => [x.s, x.e]))];
  return { edges, nodes: ids.length ? run(db, SUB.nodes, { ids }, log) : [] };
}

export function run(db, query, params, log) {
  const res = JSON.parse(db.execute(query, params ? JSON.stringify(params) : null));
  if (res.error) throw new Error(res.error);
  log?.({ query, params, rows: res.rows.length, ms: res.elapsed_ms });
  return res.rows;
}

// Load docs/graph.json ({nodes: [[id, labels, props]], rels: {TYPE: [[src, dst, props]]}}) into an in-memory store.
export function load(db, graph, onProgress) {
  const B = 4000;
  run(db, "CREATE INDEX IF NOT EXISTS FOR (n:N) ON (n._id)");
  for (const [l, k] of [["Gene", "symbol"], ["Antibiotic", "name"], ["GeneSet", "key"], ["GeneFamily", "aro"]])
    run(db, `CREATE INDEX IF NOT EXISTS FOR (n:${l}) ON (n.${k})`);
  const byLabels = {};
  for (const [i, labels, p] of graph.nodes) (byLabels[labels.join(":")] ??= []).push({ i, p });
  for (const [labels, rows] of Object.entries(byLabels))
    for (let s = 0; s < rows.length; s += B)
      run(db, `UNWIND $rows AS r CREATE (n:N:${labels}) SET n = r.p, n._id = r.i`, { rows: rows.slice(s, s + B) });
  onProgress?.("relationships");
  for (const [type, rows] of Object.entries(graph.rels))
    for (let s = 0; s < rows.length; s += B)
      run(db, `UNWIND $rows AS r MATCH (a:N {_id: r[0]}), (b:N {_id: r[1]})
               CREATE (a)-[e:${type}]->(b) SET e += coalesce(r[2], {})`, { rows: rows.slice(s, s + B) });
}

// Training isolates: resistome vectors (IDF-weighted gene presence) + TESTED edges, then a Relate vector index.
let VOCAB = null;
export function loadIsolates(db, graph) {
  const v = graph.nodes.find(([, labels]) => labels.includes("Vocab"))[2];
  VOCAB = { ix: Object.fromEntries(v.genes.map((g, k) => [g, k])), w: v.weights };
  const D = v.genes.length, { drugs, rows } = graph.isolates;
  const dense = (idx) => { const out = new Array(D).fill(0); for (const k of idx) out[k] = v.weights[k]; return out; };
  for (let s = 0; s < rows.length; s += 400)
    run(db, `UNWIND $rows AS r CREATE (i:N:Isolate {acc: r.a, organism: r.o, split: 'train'})
             SET i.resistome = vector(r.v, ${D}, FLOAT32)
             WITH i, r UNWIND r.t AS t MATCH (d:Antibiotic {name: t[0]}) CREATE (i)-[:TESTED {result: t[1]}]->(d)`,
      { rows: rows.slice(s, s + 400).map(([a, o, g, t]) => ({ a, o, v: dense(g), t: t.map(([d, res]) => [drugs[d], res]) })) });
  run(db, `CREATE VECTOR INDEX resistome IF NOT EXISTS FOR (i:Isolate) ON (i.resistome) WITH [i.organism]
           OPTIONS {indexConfig: {\`vector.dimensions\`: ${D}, \`vector.similarity_function\`: 'cosine'}}`);
  return rows.length;
}

export const NEIGHBOURS = `MATCH (i:Isolate) SEARCH i IN (VECTOR INDEX resistome FOR $q WHERE i.organism = $org LIMIT 15) SCORE AS score
MATCH (i)-[t:TESTED]->(d:Antibiotic) WHERE d.name IN $drugs
RETURN d.name AS drug, sum(CASE WHEN t.result IN ['R', 'I'] THEN 1 ELSE 0 END) AS r, count(*) AS n, round(avg(score), 2) AS sim`;

export function neighbours(db, genes, drugs, org, log) {
  const q = new Array(VOCAB.w.length).fill(0);
  for (const g of genes) if (g in VOCAB.ix) q[VOCAB.ix[g]] = VOCAB.w[VOCAB.ix[g]];
  if (!q.some(Boolean)) return {};
  return Object.fromEntries(run(db, NEIGHBOURS, { q, org, drugs }, log).map((x) => [x.drug, x]));
}

export function safe(r, n, z = 1.96) {
  if (n < MIN_N) return false;
  const p = r / n;
  return (p + z * z / (2 * n) + z * Math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / (1 + z * z / n) < MIN_RATE;
}

const setKey = (units) => [...new Set(units)].sort().join("+");

export function predict(db, genes, drugs, log) {
  const q = (query, extra = {}, d = drugs) => run(db, query, { genes, drugs: d, ...extra }, log);
  const ex = Object.fromEntries(drugs.map((d) => [d, { paths: {}, rescued: {}, evidence: {}, parts: [] }]));
  for (const r of q(Q.paths)) {
    const ps = (ex[r.drug].paths[r.gene] ??= []);
    if (!ps.some((p) => p.join() === r.path.join())) ps.push(r.path);
  }
  for (const r of q(Q.rescues)) ex[r.drug].rescued[r.gene] = `${r.inhibitor} inhibits ${r.target}`;
  for (const r of q(Q.parts)) ex[r.d].parts = r.p;
  const all = [...new Set([...drugs, ...drugs.flatMap((d) => ex[d].parts)])];
  const ev = {}, fam = {};
  for (const r of q(Q.evidence, {}, all)) ev[`${r.gene}|${r.drug}`] = [r.r, r.n, null];
  for (const r of q(Q.family, { min_n: MIN_N }, all)) fam[`${r.gene}|${r.drug}`] ??= [r.r, r.n, r.family];
  const units = Object.fromEntries(q(Q.units).map((r) => [r.g, r.u]));

  const calls = {}, pending = {};
  for (const d of drugs) {
    const e = ex[d], reasons = [], cleared = {};
    for (const [g, paths] of Object.entries(e.paths)) {
      if (e.rescued[g]) continue;
      const cands = [d, ...e.parts].flatMap((k) => [ev[`${g}|${k}`], fam[`${g}|${k}`]]).filter(Boolean);
      const own = [d, ...e.parts].map((k) => ev[`${g}|${k}`]).find(Boolean);
      // A gene whose own carriers mostly tested resistant is never cleared on its family's say-so.
      const [r, n, via] = (own && own[1] && 2 * own[0] >= own[1] ? own : null) ?? cands.find((c) => c[1] >= MIN_N) ?? cands[0] ?? [0, 0, null];
      if (safe(r, n)) cleared[g] = [r, n, via];
      else reasons.push({ gene: g, path: paths.reduce((a, b) => (b.length < a.length ? b : a)), evidence: [r, n, via] });
    }
    calls[d] = { call: reasons.length ? "R" : "S", reasons, cleared, rescued: e.rescued };
    if (reasons.length > 1) pending[d] = setKey(reasons.map((x) => units[x.gene]));
  }
  const pd = Object.keys(pending);
  if (pd.length) {
    const sd = [...new Set([...pd, ...pd.flatMap((d) => ex[d].parts)])];
    const sev = {};
    for (const r of run(db, Q.sets, { keys: [...new Set(Object.values(pending))], drugs: sd }, log)) sev[`${r.key}|${r.drug}`] = [r.r, r.n];
    for (const d of pd) {
      const key = pending[d];
      const hit = [d, ...ex[d].parts].map((k) => sev[`${key}|${k}`]).find(Boolean);
      if (hit && safe(...hit)) {
        const c = calls[d];
        for (const x of c.reasons) c.cleared[x.gene] = [hit[0], hit[1], key];
        c.reasons = [];
        c.call = "S";
      }
    }
  }
  return calls;
}
