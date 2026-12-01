"""Predict antibiotic failure from an isolate's genes, with the graph path behind every call."""
from collections import defaultdict
from pathlib import Path

import relate

# Gene -> (CARD family chain | NCBI class) -> drug class tree -> antibiotic (or a combination containing it).
PATHS = """
MATCH p = (g:Gene)-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(t)
          <-[:IN_CLASS|SUBCLASS_OF]-{0,6}(x)<-[:HAS_PART]-{0,1}(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN g.symbol AS gene, d.name AS drug, [n IN nodes(p) | coalesce(n.name, n.symbol)] AS path
"""

# Combination drug carries an inhibitor of the gene's enzyme (e.g. avibactam inhibits KPC-2).
RESCUES = """
MATCH (d:Antibiotic)-[:HAS_PART]->(i:Antibiotic)-[:INHIBITS]->(f)<-[:IS_A]-{0,6}(g:Gene)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN DISTINCT g.symbol AS gene, d.name AS drug, i.name AS inhibitor, f.name AS target
"""

# Derived at build time: how training isolates tested when this gene was the only unexplained path to the drug.
EVIDENCE = """
MATCH (g:Gene)-[e:SOLO_EVIDENCE]->(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN g.symbol AS gene, d.name AS drug, e.n AS n, e.r AS r
"""

# Thin allele evidence backs off up the CARD family tree (blaSHV-28 -> SHV-28 -> SHV beta-lactamase).
FAMILY_EVIDENCE = """
MATCH p = (g:Gene)-[:IS_A]->{1,2}(f:GeneFamily)-[e:FAMILY_EVIDENCE]->(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs AND e.n >= $min_n
RETURN g.symbol AS gene, d.name AS drug, f.name AS family, e.n AS n, e.r AS r, size(nodes(p)) AS hops
ORDER BY hops
"""

# Genes that always travel together (oqxA + oqxB) are never solo, so score the set.
SET_EVIDENCE = """
MATCH (s:GeneSet)-[e:SET_EVIDENCE]->(d:Antibiotic)
WHERE s.key IN $keys AND d.name IN $drugs
RETURN s.key AS key, d.name AS drug, e.n AS n, e.r AS r
"""

UNITS = """
MATCH (g:Gene) WHERE g.symbol IN $genes
OPTIONAL MATCH (g)-[:IS_A]->(f:GeneFamily)
RETURN g.symbol AS g, coalesce(min(f.name), g.symbol) AS u
"""

PAIRS = """
MATCH (g:Gene)-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(t)
      <-[:IN_CLASS|SUBCLASS_OF]-{0,6}(x)<-[:HAS_PART]-{0,1}(d:Antibiotic)
WHERE g.symbol IN $genes AND d.name IN $drugs
RETURN DISTINCT g.symbol AS gene, d.name AS drug
"""

MIN_N, MIN_RATE = 5, 0.5


def safe(r, n, z=1.96):
    """Clear a path only if we are 95% sure most carriers test susceptible (Wilson upper bound < MIN_RATE)."""
    if n < MIN_N:
        return False
    p = r / n
    return (p + z * z / (2 * n) + z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5) / (1 + z * z / n) < MIN_RATE


def set_key(units):
    return "+".join(sorted(set(units)))


class Predictor:
    def __init__(self, path=str(Path(__file__).resolve().parent.parent / "data" / "lastline.rl")):
        self.db = relate.connect(path, read_only=True)

    def _rows(self, q, genes, drugs, **kw):
        return self.db.execute(q, {"genes": list(genes), "drugs": list(drugs), **kw}).fetchall()

    def explain(self, genes, drugs):
        """Per drug: knowledge paths, inhibitor rescues and training evidence for each implicated gene."""
        out = {d: {"paths": defaultdict(list), "rescued": {}, "evidence": {}} for d in drugs}
        for r in self._rows(PATHS, genes, drugs):
            paths = out[r["drug"]]["paths"][r["gene"]]
            if r["path"] not in paths:
                paths.append(r["path"])
        for r in self._rows(RESCUES, genes, drugs):
            out[r["drug"]]["rescued"][r["gene"]] = f'{r["inhibitor"]} inhibits {r["target"]}'
        # Evidence for the drug itself, else a component (a combo inherits its base drug's evidence).
        parts = {r["d"]: r["p"] for r in self._rows(
            "MATCH (d:Antibiotic)-[:HAS_PART]->(p:Antibiotic) WHERE d.name IN $drugs RETURN d.name AS d, collect(p.name) AS p",
            genes, drugs)}
        alld = set(drugs) | {p for ps in parts.values() for p in ps}
        ev = {(r["gene"], r["drug"]): (r["r"], r["n"], None) for r in self._rows(EVIDENCE, genes, alld)}
        fam = {}
        for r in self._rows(FAMILY_EVIDENCE, genes, alld, min_n=MIN_N):
            fam.setdefault((r["gene"], r["drug"]), (r["r"], r["n"], r["family"]))
        for d in drugs:
            for g in out[d]["paths"]:
                cands = [x for k in [d] + parts.get(d, []) for x in (ev.get((g, k)), fam.get((g, k))) if x]
                own = next((ev[(g, k)] for k in [d] + parts.get(d, []) if (g, k) in ev), None)
                # A gene whose own carriers mostly tested resistant is never cleared on its family's say-so.
                pick = own if own and own[1] and 2 * own[0] >= own[1] else None
                out[d]["evidence"][g] = pick or next((c for c in cands if c[1] >= MIN_N), cands[0] if cands else (0, 0, None))
        out_units = {r["g"]: r["u"] for r in self._rows(UNITS, genes, [])}
        for d in drugs:
            out[d]["units"], out[d]["parts"] = out_units, parts.get(d, [])
        return out

    def predict(self, genes, drugs, method="graph"):
        """method: 'knowledge' (paths only) or 'graph' (paths weighed by how training carriers actually tested)."""
        calls, ex = {}, self.explain(genes, drugs)
        pending = {}
        for drug, e in ex.items():
            reasons, cleared = [], {}
            for gene, paths in e["paths"].items():
                if gene in e["rescued"]:
                    continue
                r, n, via = e["evidence"][gene]
                if method == "graph" and safe(r, n):
                    cleared[gene] = (r, n, via)  # path exists but training carriers mostly tested susceptible
                    continue
                reasons.append({"gene": gene, "path": min(paths, key=len), "evidence": (r, n, via)})
            calls[drug] = {"call": "R" if reasons else "S", "reasons": reasons, "cleared": cleared, "rescued": e["rescued"]}
            if method == "graph" and len(reasons) > 1:
                pending[drug] = set_key(e["units"][x["gene"]] for x in reasons)
        if pending:
            alld = set(pending) | {p for d in pending for p in ex[d]["parts"]}
            sev = {(r["key"], r["drug"]): (r["r"], r["n"]) for r in self._rows(SET_EVIDENCE, [], alld, keys=list(set(pending.values())))}
            for drug, key in pending.items():
                r, n = next((sev[(key, k)] for k in [drug] + ex[drug]["parts"] if (key, k) in sev), (0, 0))
                if safe(r, n):
                    c = calls[drug]
                    c["cleared"].update({x["gene"]: (r, n, key) for x in c["reasons"]})
                    c["reasons"], c["call"] = [], "S"
        return calls


def derive_solo_evidence(db, rounds=3):
    """Write SOLO_EVIDENCE (gene), FAMILY_EVIDENCE (CARD family) and SET_EVIDENCE (co-carried genes) from the train split.

    Co-carried genes confound per-gene counts (SHV-11 rides with KPC), so count only isolates where the gene
    is the sole implicated one; genes cleared as mostly-susceptible drop out and the next round re-counts.
    """
    iso = defaultdict(lambda: {"genes": set(), "tests": {}})
    for r in db.execute("""MATCH (i:Isolate {split: 'train'})-[:CARRIES]->(g:Gene) RETURN i.acc AS i, g.symbol AS g"""):
        iso[r["i"]]["genes"].add(r["g"])
    for r in db.execute("""MATCH (i:Isolate {split: 'train'})-[t:TESTED]->(d:Antibiotic)
                           RETURN i.acc AS i, d.name AS d, t.result IN ['R', 'I'] AS r"""):
        iso[r["i"]]["tests"][r["d"]] = r["r"]
    genes = sorted({g for v in iso.values() for g in v["genes"]})
    drugs = sorted({d for v in iso.values() for d in v["tests"]})
    args = {"genes": genes, "drugs": drugs}
    pairs = {(r["gene"], r["drug"]) for r in db.execute(PAIRS, args)}
    pairs -= {(r["gene"], r["drug"]) for r in db.execute(RESCUES, args)}
    units = {r["g"]: r["u"] for r in db.execute(UNITS, args)}

    cleared, final = set(), {}
    for last in [False] * (rounds - 1) + [True]:
        solo, sets = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
        for v in iso.values():
            for d, res in v["tests"].items():
                imp = [g for g in v["genes"] if (g, d) in pairs and (g, d) not in cleared]
                tgt = solo[(imp[0], d)] if len(imp) == 1 else sets[(set_key(units[g] for g in imp), d)] if imp else None
                if tgt is not None:
                    tgt[0] += res
                    tgt[1] += 1
        final.update(solo)  # cleared pairs keep the counts that cleared them
        if not last:
            cleared |= {k for k, (r, n) in solo.items() if safe(r, n)}

    fam = defaultdict(lambda: [0, 0])
    anc = defaultdict(set)
    for r in db.execute("MATCH (g:Gene)-[:IS_A]->{1,2}(f:GeneFamily) WHERE g.symbol IN $genes RETURN g.symbol AS g, f.aro AS f", args):
        anc[r["g"]].add(r["f"])
    for (g, d), (r, n) in final.items():
        for f in anc[g]:
            fam[(f, d)][0] += r
            fam[(f, d)][1] += n

    db.execute("MATCH ()-[e:SOLO_EVIDENCE|FAMILY_EVIDENCE]->() DELETE e")
    db.execute("MATCH (s:GeneSet) DETACH DELETE s")
    writes = [("MATCH (g:Gene {symbol: r.g})", "g", [{"g": g, "d": d, "r": r, "n": n} for (g, d), (r, n) in final.items()], "SOLO_EVIDENCE"),
              ("MATCH (g:GeneFamily {aro: r.g})", "g", [{"g": f, "d": d, "r": r, "n": n} for (f, d), (r, n) in fam.items()], "FAMILY_EVIDENCE"),
              ("MERGE (g:GeneSet {key: r.g})", "g", [{"g": k, "d": d, "r": r, "n": n} for (k, d), (r, n) in sets.items() if n >= MIN_N], "SET_EVIDENCE")]
    for head, var, rows, rel in writes:
        for i in range(0, len(rows), 2000):
            db.execute(f"""UNWIND $rows AS r {head} WITH r, {var} MATCH (d:Antibiotic {{name: r.d}})
                           MERGE ({var})-[e:{rel}]->(d) SET e.r = r.r, e.n = r.n""", {"rows": rows[i:i + 2000]})
    return len(final), len(cleared), len(fam), sum(1 for v in sets.values() if v[1] >= MIN_N)


def build_resistome(db, min_n=5):
    """IDF-weighted gene-presence vector on every training isolate, plus a Relate vector index over them."""
    import math
    df = {r["g"]: r["n"] for r in db.execute("""MATCH (i:Isolate {split: 'train'})-[:CARRIES]->(g:Gene)
        WITH g, count(DISTINCT i) AS n WHERE n >= $m RETURN g.symbol AS g, n""", {"m": min_n})}
    total = db.execute("MATCH (i:Isolate {split: 'train'}) RETURN count(i) AS n").fetchall()[0]["n"]
    vocab = sorted(df)
    db.execute("MATCH (v:Vocab) DETACH DELETE v")
    db.execute("CREATE (:Vocab {name: 'resistome', genes: $g, weights: $w})",
               {"g": vocab, "w": [math.log(total / df[g]) for g in vocab]})
    rows = []
    for r in db.execute("MATCH (i:Isolate {split: 'train'})-[:CARRIES]->(g:Gene) RETURN i.acc AS a, collect(g.symbol) AS g"):
        v = resistome_vector(db, r["g"])
        if any(v):
            rows.append({"a": r["a"], "v": v})
    for s in range(0, len(rows), 500):
        db.execute(f"UNWIND $rows AS r MATCH (i:Isolate {{acc: r.a}}) SET i.resistome = vector(r.v, {len(vocab)}, FLOAT32)",
                   {"rows": rows[s:s + 500]})
    db.execute("DROP INDEX resistome IF EXISTS")
    db.execute(f"""CREATE VECTOR INDEX resistome IF NOT EXISTS FOR (i:Isolate) ON (i.resistome) WITH [i.organism]
        OPTIONS {{indexConfig: {{`vector.dimensions`: {len(vocab)}, `vector.similarity_function`: 'cosine'}}}}""")
    db.commit()
    return len(vocab), len(rows)


_VOCAB = {}


def resistome_vector(db, genes):
    if id(db) not in _VOCAB:
        v = db.execute("MATCH (v:Vocab {name: 'resistome'}) RETURN v.genes AS g, v.weights AS w").fetchall()[0]
        _VOCAB[id(db)] = ({g: k for k, g in enumerate(v["g"])}, v["w"])
    ix, w = _VOCAB[id(db)]
    out = [0.0] * len(w)
    for g in genes:
        if g in ix:
            out[ix[g]] = w[ix[g]]
    return out


NEIGHBOURS = """MATCH (i:Isolate) SEARCH i IN (VECTOR INDEX resistome FOR $q WHERE i.organism = $org LIMIT $k) SCORE AS score
MATCH (i)-[t:TESTED]->(d:Antibiotic) WHERE d.name IN $drugs
RETURN d.name AS drug, sum(CASE WHEN t.result IN ['R', 'I'] THEN 1 ELSE 0 END) AS r, count(*) AS n"""


def neighbour_vote(db, genes, drugs, organism, k=15):
    """Baseline: majority lab result among the k most similar training isolates (Relate vector search)."""
    q = resistome_vector(db, genes)
    if not any(q):
        return {d: "S" for d in drugs}
    votes = {x["drug"]: x["r"] / x["n"] >= 0.5 for x in db.execute(NEIGHBOURS, {"q": q, "org": organism, "k": k, "drugs": drugs})}
    return {d: "R" if votes.get(d) else "S" for d in drugs}


def flat_lookup(db, genes, drugs):
    """Baseline: string-match the drug or its direct class against each gene's NCBI class/subclass."""
    rows = db.execute("""MATCH (d:Antibiotic) WHERE d.name IN $drugs
                         OPTIONAL MATCH (d)-[:HAS_PART]->{0,1}(:Antibiotic)-[:IN_CLASS]->(c)
                         RETURN d.name AS d, collect(DISTINCT toUpper(c.name)) + [toUpper(d.name)] AS names""",
                      {"drugs": list(drugs)}).fetchall()
    sub = {r["g"]: r["s"] for r in db.execute(
        "MATCH (g:Gene) WHERE g.symbol IN $genes RETURN g.symbol AS g, g.ncbi_subclass AS s", {"genes": list(genes)})}
    calls = {}
    for r in rows:
        names = {n.replace(" ANTIBIOTIC", "") for n in r["names"]}
        hit = any(tok in names for s in sub.values() if s for tok in s.split("/"))
        calls[r["d"]] = "R" if hit else "S"
    return calls


if __name__ == "__main__":
    p = Predictor()
    demo = ["blaKPC-2", "blaSHV-11", "oqxA", "oqxB", "fosA"]
    for drug, c in p.predict(demo, ["meropenem", "ceftazidime-avibactam", "ampicillin", "amikacin", "ciprofloxacin"]).items():
        print(drug, c["call"], [(x["gene"], " -> ".join(x["path"]), x["evidence"]) for x in c["reasons"]], "rescued", c["rescued"], "cleared", c["cleared"])
