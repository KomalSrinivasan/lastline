"""LLM alone vs LLM + Relate MCP vs graph predictor, on a held-out subset, via headless Claude Code.

Uses the local `claude` CLI. With ANTHROPIC_API_KEY set it runs in --bare mode (no user settings, hooks or memory).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import relate

from lastline.evaluate import metrics
from lastline.predict import Predictor

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "lastline.rl"
RUNS = ROOT / "eval" / "agent_runs.jsonl"
OUT = ROOT / "eval" / "agent_results.md"

ANSWER = ('Reply with only a JSON object mapping every listed antibiotic to "R" (resistant or intermediate) '
          'or "S" (susceptible), e.g. {"meropenem": "S"}.')

SYSTEM_ALONE = ("You are a clinical microbiologist. Given the resistance genes and point mutations AMRFinderPlus detected "
                "in a Klebsiella genome, predict the lab susceptibility result for each antibiotic. " + ANSWER)

SYSTEM_GRAPH = """You are a clinical microbiologist with read-only Cypher access (Relate, Cypher 25) to LastLine, a graph of
antibiotic resistance knowledge plus lab results from training isolates. Use the read_cypher tool before answering.

Schema:
(:Gene {symbol, ncbi_subclass})-[:IS_A]->(:GeneFamily {name, aro})-[:IS_A]->(:GeneFamily)   CARD family tree
(:GeneFamily)-[:CONFERS_RESISTANCE_TO]->(:DrugClass|:Antibiotic)   CARD knowledge
(:Gene)-[:NCBI_TARGETS]->(:DrugClass|:Antibiotic)                  NCBI knowledge
(:Antibiotic {name})-[:IN_CLASS]->(:DrugClass {name})-[:SUBCLASS_OF]->(:DrugClass)
(:Antibiotic)-[:HAS_PART]->(:Antibiotic)       combination parts, e.g. ceftazidime-avibactam
(:Antibiotic)-[:INHIBITS]->(:GeneFamily)        e.g. avibactam inhibits KPC-2
(:Gene)-[:SOLO_EVIDENCE {r, n}]->(:Antibiotic)   training isolates where this gene was the only explaining gene: r of n tested resistant
(:GeneFamily)-[:FAMILY_EVIDENCE {r, n}]->(:Antibiotic)   same, pooled over a family (use when a gene has little evidence)
(:GeneSet {key})-[:SET_EVIDENCE {r, n}]->(:Antibiotic)   same, for genes that travel together; key = sorted family names joined by '+'
(:Isolate {organism, country, year})-[:CARRIES]->(:Gene), (:Isolate)-[:TESTED {result}]->(:Antibiotic)   training isolates only

Useful pattern (gene to drug through the knowledge graph):
MATCH p = (g:Gene)-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(t)<-[:IN_CLASS|SUBCLASS_OF]-{0,6}(x)<-[:HAS_PART]-{0,1}(d:Antibiotic)
WHERE g.symbol IN [...] AND d.name IN [...] RETURN g.symbol, d.name, [n IN nodes(p) | coalesce(n.name, n.symbol)]

A knowledge path says a gene can matter; the evidence edges say whether carriers actually tested resistant. Weigh both.

Required workflow, never answer before finishing it:
1. Run the pattern above for all the isolate's genes and all listed antibiotics.
2. For every implicated gene, read its SOLO_EVIDENCE, its FAMILY_EVIDENCE (via IS_A{1,2}) and the SET_EVIDENCE of genes
   implicated together, for each drug and each component of a combination drug.
3. For combination drugs, check INHIBITS from the component to the implicated gene families.
Then decide every drug. A drug with no knowledge path from any gene is usually S. Treat a gene as harmless only when
its evidence is large and mostly susceptible; carbapenemases and weak evidence stay R.
""" + ANSWER


def blinded_copy(tmp):
    """Agent graph without held-out isolates, so it cannot look up the answers."""
    path = Path(tmp) / "blinded.rl"
    shutil.copy(DB, path)
    db = relate.connect(str(path))
    db.execute("MATCH (i:Isolate {split: 'test'}) DETACH DELETE i")
    db.commit()
    db.close()
    return path


def ask(system, prompt, model, cwd, mcp_db=None):
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", model, "--system-prompt", system,
           "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands", "--tools", ""]
    cmd += ["--bare"] if os.environ.get("ANTHROPIC_API_KEY") else ["--setting-sources", ""]
    if mcp_db:
        cfg = {"mcpServers": {"relate": {"command": "relate", "args": ["serve", "-d", str(mcp_db), "--mcp", "stdio", "--read-only"]}}}
        cmd += ["--mcp-config", json.dumps(cfg), "--allowedTools", "mcp__relate__read_cypher,mcp__relate__get_schema"]
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=900)
    d = json.loads(out.stdout)
    m = re.search(r"\{[^{}]*\}", d.get("result", ""), re.S)
    calls = {k: "R" if str(v).upper().startswith(("R", "I")) else "S" for k, v in json.loads(m.group()).items()} if m else {}
    return {"calls": calls, "cost": d.get("total_cost_usd"), "turns": d.get("num_turns"), "raw": d.get("result", "")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=200, help="held-out isolates to evaluate")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    p = Predictor()
    tests, genes = {}, {}
    # Klebsiella only: the prompts and the committed runs are for that genus.
    for r in p.db.execute("""MATCH (i:Isolate {split: 'test'})-[t:TESTED]->(d:Antibiotic) WHERE i.organism STARTS WITH 'Klebsiella'
                             RETURN i.acc AS i, collect([d.name, t.result IN ['R', 'I']]) AS t"""):
        tests[r["i"]] = dict(r["t"])
    for r in p.db.execute("MATCH (i:Isolate {split: 'test'})-[:CARRIES]->(g:Gene) RETURN i.acc AS i, collect(g.symbol) AS g"):
        genes[r["i"]] = sorted(r["g"])
    subset = sorted(tests, key=lambda acc: hashlib.sha1(acc.encode()).hexdigest())[:a.n]  # deterministic sample

    done = {}
    if RUNS.exists():
        for line in RUNS.read_text().splitlines():
            x = json.loads(line)
            done[(x["method"], x["acc"], x["model"])] = x
    lock = threading.Lock()

    with tempfile.TemporaryDirectory() as tmp:
        blind = blinded_copy(tmp)
        systems = {"LLM alone": (SYSTEM_ALONE, None), "LLM + Relate graph (MCP)": (SYSTEM_GRAPH, blind)}

        def run(job):
            method, acc = job
            system, mcp_db = systems[method]
            prompt = f"Genes detected: {', '.join(genes.get(acc, [])) or 'none'}\nAntibiotics: {', '.join(sorted(tests[acc]))}"
            try:
                res = ask(system, prompt, a.model, tmp, mcp_db)
            except Exception as e:  # keep going; a failed call is recorded and retried on the next run
                print(f"{method} {acc}: {e}", file=sys.stderr)
                return
            rec = {"method": method, "acc": acc, "model": a.model, **res}
            with lock:
                done[(method, acc, a.model)] = rec
                with RUNS.open("a") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"{len(done)} {method} {acc} turns={res['turns']} cost={res['cost']}", file=sys.stderr)

        jobs = [(m, acc) for m in systems for acc in subset if (m, acc, a.model) not in done]
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(run, jobs))

    rows = ["# Agent evaluation\n", f"{len(subset)} held-out isolates (deterministic sample), model `{a.model}`. "
            "The agent queries a copy of the graph with every held-out isolate removed. Unanswered drugs count as S. "
            "The cached LLM runs were recorded on the Klebsiella-only graph, before E. coli was added; the predictor row uses the current graph.\n",
            "| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error | Cost (USD) |",
            "|---|---|---|---|---|---|---|---|"]
    methods = {"Graph predictor (no LLM)": lambda acc: {k: v["call"] for k, v in p.predict(genes.get(acc, []), list(tests[acc])).items()}}
    methods.update({m: (lambda acc, m=m: done.get((m, acc, a.model), {}).get("calls", {})) for m in systems})
    for name, fn in methods.items():
        pairs = [(truth, fn(acc).get(d) == "R") for acc in subset for d, truth in tests[acc].items()]
        cost = sum(done.get((name, acc, a.model), {}).get("cost") or 0 for acc in subset)
        m = metrics(pairs)
        rows.append(f"| {name} | {m['n']} | {m['accuracy']:.1f}% | {m['sensitivity']:.1f}% | {m['specificity']:.1f}% "
                    f"| {m['very_major_error']:.1f}% | {m['major_error']:.1f}% | {cost:.2f} |")
    OUT.write_text("\n".join(rows) + "\n")
    print("\n".join(rows[2:]), file=sys.stderr)


if __name__ == "__main__":
    main()
