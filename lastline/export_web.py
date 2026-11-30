"""Export the knowledge + evidence subgraph (no isolates) and a few held-out isolates for the browser explorer."""
import csv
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
    write_sample_amrfinder(examples[0]["genes"])
    (OUT / "graph.json").write_text(json.dumps({"nodes": nodes, "rels": rels}, separators=(",", ":")))
    (OUT / "examples.json").write_text(json.dumps(examples, indent=1))
    print(f"{len(nodes)} nodes, {sum(map(len, rels.values()))} rels, {len(examples)} examples -> {OUT}")


def write_sample_amrfinder(genes):
    """AMRFinderPlus v4-style table for the first example, so the browser upload has a real-shaped file to try."""
    cat = {}
    with open(ROOT / "data" / "raw" / "ReferenceGeneCatalog.txt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            cat.setdefault(r["allele"] or r["gene_family"], r)
    cols = ["Protein id", "Contig id", "Start", "Stop", "Strand", "Element symbol", "Element name", "Scope", "Type",
            "Subtype", "Class", "Subclass", "Method", "% Coverage of reference", "% Identity to reference"]
    rows = []
    for g in genes + ["iucA"]:  # iucA: a virulence row, to show non-AMR rows are skipped
        c = cat.get(g, {})
        point = "_" in g and not c
        rows.append(["NA", "contig_1", "NA", "NA", "+", g, c.get("product_name", "point mutation" if point else "NA"),
                     c.get("scope", "core"), c.get("type", "AMR"), c.get("subtype", "POINT" if point else "AMR"),
                     c.get("class", "NA"), c.get("subclass", "NA"), "POINTX" if point else "EXACTX", "100.00", "100.00"])
    (OUT / "sample-amrfinder.tsv").write_text("\n".join("\t".join(r) for r in [cols] + rows) + "\n")


if __name__ == "__main__":
    main()
