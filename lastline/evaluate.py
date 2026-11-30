"""Held-out eval: flat lookup vs graph knowledge vs graph + evidence, against lab AST on the test split."""
import sys
from collections import defaultdict
from pathlib import Path

from lastline.predict import Predictor, flat_lookup, neighbour_vote

OUT = Path(__file__).resolve().parent.parent / "eval" / "results.md"


def metrics(pairs):
    """pairs: [(truth_R, pred_R)]. Very major error = truly R called S (the dangerous miss)."""
    tp = sum(t and p for t, p in pairs)
    tn = sum(not t and not p for t, p in pairs)
    fn = sum(t and not p for t, p in pairs)
    fp = sum(not t and p for t, p in pairs)
    pct = lambda a, b: 100 * a / b if b else float("nan")
    return {"n": len(pairs), "accuracy": pct(tp + tn, len(pairs)), "sensitivity": pct(tp, tp + fn),
            "specificity": pct(tn, tn + fp), "very_major_error": pct(fn, tp + fn), "major_error": pct(fp, tn + fp)}


def main():
    p = Predictor()
    db = p.db
    tests, org = defaultdict(dict), {}
    for r in db.execute("""MATCH (i:Isolate {split: 'test'})-[t:TESTED]->(d:Antibiotic)
                           RETURN i.acc AS i, i.organism AS o, d.name AS d, t.result IN ['R', 'I'] AS r"""):
        tests[r["i"]][r["d"]] = r["r"]
        org[r["i"]] = r["o"]
    genes = defaultdict(set)
    for r in db.execute("MATCH (i:Isolate {split: 'test'})-[:CARRIES]->(g:Gene) RETURN i.acc AS i, g.symbol AS g"):
        genes[r["i"]].add(r["g"])

    # Fair no-graph baseline: per-gene resistance rate among all training carriers (co-carriage included).
    stats = {(r["g"], r["d"]): (r["r"], r["n"]) for r in db.execute(
        """MATCH (i:Isolate {split: 'train'})-[:CARRIES]->(g:Gene), (i)-[t:TESTED]->(d:Antibiotic)
           RETURN g.symbol AS g, d.name AS d, count(*) AS n, sum(CASE WHEN t.result IN ['R','I'] THEN 1 ELSE 0 END) AS r""")}

    def gene_stats(g, d):
        hit = lambda gene, drug: (lambda r, n: n >= 5 and r / n >= 0.5)(*stats.get((gene, drug), (0, 0)))
        return {drug: "R" if any(hit(gene, drug) for gene in g) else "S" for drug in d}

    cur = {}
    methods = {"gene statistics, no graph": gene_stats,
               "vector similarity, 15 nearest training isolates": lambda g, d: neighbour_vote(db, list(g), d, org[cur["i"]]),
               "flat lookup (NCBI class string match)": lambda g, d: flat_lookup(db, g, d),
               "graph knowledge paths": lambda g, d: {k: v["call"] for k, v in p.predict(g, d, "knowledge").items()},
               "graph paths + solo evidence": lambda g, d: {k: v["call"] for k, v in p.predict(g, d, "graph").items()}}
    overall, per_drug, per_org = {}, defaultdict(dict), defaultdict(dict)
    for name, fn in methods.items():
        allp, byd, byo = [], defaultdict(list), defaultdict(list)
        for iso, t in tests.items():
            cur["i"] = iso
            calls = fn(genes[iso], list(t))
            for d, truth in t.items():
                pair = (truth, calls.get(d) == "R")
                allp.append(pair)
                byd[d].append(pair)
                byo[org[iso]].append(pair)
        overall[name] = metrics(allp)
        for d, prs in byd.items():
            per_drug[d][name] = metrics(prs)
        for o, prs in byo.items():
            per_org[o][name] = metrics(prs)

    lines = [f"# Held-out evaluation\n", f"Test isolates: {len(tests)} (split by BioProject). "
             "Truth = lab AST; I counted as non-susceptible. Very major error = truly resistant called susceptible.\n",
             "| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error |",
             "|---|---|---|---|---|---|---|"]
    for name, m in overall.items():
        lines.append(f"| {name} | {m['n']} | {m['accuracy']:.1f}% | {m['sensitivity']:.1f}% | {m['specificity']:.1f}% "
                     f"| {m['very_major_error']:.1f}% | {m['major_error']:.1f}% |")
    n_iso = lambda o: sum(1 for i in tests if org[i] == o)
    lines += ["\n## Per species\n", "| Species | Isolates | Method | Accuracy | Sensitivity | Specificity | Very major error |",
              "|---|---|---|---|---|---|---|"]
    for o, ms in sorted(per_org.items()):
        for name, m in ms.items():
            lines.append(f"| *{o}* | {n_iso(o)} | {name} | {m['accuracy']:.1f}% | {m['sensitivity']:.1f}% "
                         f"| {m['specificity']:.1f}% | {m['very_major_error']:.1f}% |")
    lines += ["\n## Per antibiotic (accuracy, very major error), drugs with >= 30 test calls\n",
              "| Antibiotic | n | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for d, ms in sorted(per_drug.items(), key=lambda kv: -next(iter(kv[1].values()))["n"]):
        n = next(iter(ms.values()))["n"]
        if n >= 30:
            lines.append(f"| {d} | {n} | " + " | ".join(
                f"{ms[k]['accuracy']:.0f}% / {ms[k]['very_major_error']:.0f}%" for k in methods) + " |")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]), file=sys.stderr)


if __name__ == "__main__":
    main()
