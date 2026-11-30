"""Export the knowledge + evidence subgraph (no isolates) and a few held-out isolates for the browser explorer."""
import json
from pathlib import Path

import relate

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
# One held-out isolate per marker gene, so the examples cover the main resistance stories.
MARKERS = ["blaKPC", "blaNDM", "blaOXA-48", "blaOXA-181", "blaCTX-M-15", "mcr-", "mgrB", "blaSHV-1", "qnrB", "armA", "ompK36", "blaVIM"]


def main():
    db = relate.connect(str(ROOT / "data" / "lastline.rl"), read_only=True)
    nodes = [[r["i"], r["l"], r["p"]] for r in db.execute(
        "MATCH (n) WHERE NOT n:Isolate RETURN id(n) AS i, labels(n) AS l, properties(n) AS p")]
    rels: dict[str, list] = {}
    for r in db.execute("""MATCH (a)-[e]->(b) WHERE NOT a:Isolate
                           RETURN type(e) AS t, id(a) AS s, id(b) AS d, properties(e) AS p"""):
        rels.setdefault(r["t"], []).append([r["s"], r["d"], r["p"] or None])

    iso = {r["i"]: r for r in db.execute(
        """MATCH (i:Isolate {split: 'test'})-[t:TESTED]->(d:Antibiotic) WITH i, collect([d.name, t.result]) AS tests
           WHERE size(tests) >= 10 MATCH (i)-[:CARRIES]->(g:Gene)
           RETURN i.acc AS i, i.country AS country, i.year AS year, collect(g.symbol) AS genes, tests ORDER BY i.acc""")}
    examples, used = [], set()
    for m in MARKERS:
        hit = next((x for a, x in iso.items() if a not in used and any(g.startswith(m) for g in x["genes"])), None)
        if hit:
            used.add(hit["i"])
            examples.append({"acc": hit["i"], "label": m.rstrip("-"), "country": hit["country"], "year": hit["year"],
                             "genes": sorted(hit["genes"]), "lab": dict(hit["tests"])})

    OUT.mkdir(exist_ok=True)
    (OUT / "graph.json").write_text(json.dumps({"nodes": nodes, "rels": rels}, separators=(",", ":")))
    (OUT / "examples.json").write_text(json.dumps(examples, indent=1))
    print(f"{len(nodes)} nodes, {sum(map(len, rels.values()))} rels, {len(examples)} examples -> {OUT}")


if __name__ == "__main__":
    main()
