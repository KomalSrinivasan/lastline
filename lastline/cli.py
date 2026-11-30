"""lastline demo | predict GENE... [--drugs ...] | build | eval | agent-eval | export-web"""
import argparse
import sys

COMMON = ["ampicillin", "amoxicillin-clavulanic acid", "piperacillin-tazobactam", "ceftriaxone", "ceftazidime",
          "ceftazidime-avibactam", "cefepime", "ertapenem", "meropenem", "ciprofloxacin", "gentamicin", "amikacin",
          "trimethoprim-sulfamethoxazole", "colistin"]
DEMO = ["blaKPC-2", "blaSHV-11", "blaTEM-1", "oqxA", "oqxB", "fosA", "aac(6')-Ib-cr5", "sul1"]


def show(genes, drugs):
    from lastline.predict import Predictor
    calls = Predictor().predict(genes, drugs)
    print(f"Genes: {', '.join(genes)}\n")
    for drug in drugs:
        c = calls[drug]
        print(f"{'RESISTANT  ' if c['call'] == 'R' else 'susceptible'}  {drug}")
        for x in c["reasons"]:
            r, n, via = x["evidence"]
            ev = f"{r}/{n} training carriers{' of ' + via if via else ''} tested resistant" if n else "no training evidence, knowledge path only"
            print(f"    {' -> '.join(x['path'])}  ({ev})")
        for g, why in c["rescued"].items():
            print(f"    {g} neutralised: {why}")
        for g, (r, n, via) in c["cleared"].items():
            print(f"    {g} set aside: only {r}/{n} training carriers{' (' + via + ')' if via else ''} tested resistant")
    print("\nResearch prototype, not clinical advice.")


def main():
    ap = argparse.ArgumentParser(prog="lastline", description="Which antibiotics will fail, and the graph path behind each call.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="predict for a sample KPC-producing Klebsiella")
    pr = sub.add_parser("predict", help="predict for your own gene list")
    pr.add_argument("genes", nargs="+")
    pr.add_argument("--drugs", nargs="+", default=COMMON)
    sub.add_parser("build", help="rebuild data/lastline.rl from data/ and data/raw/")
    sub.add_parser("eval", help="held-out evaluation, writes eval/results.md")
    sub.add_parser("export-web", help="write docs/graph.json + docs/examples.json for the browser explorer")
    sub.add_parser("agent-eval", help="LLM alone vs LLM + Relate MCP (needs the claude CLI)", add_help=False)
    a, rest = ap.parse_known_args()
    if a.cmd == "demo":
        show(DEMO, COMMON)
    elif a.cmd == "predict":
        show(a.genes, a.drugs)
    else:
        from lastline import agent_eval, build, evaluate, export_web
        sys.argv = [a.cmd] + rest
        {"build": build.main, "eval": evaluate.main, "agent-eval": agent_eval.main, "export-web": export_web.main}[a.cmd]()


if __name__ == "__main__":
    main()
