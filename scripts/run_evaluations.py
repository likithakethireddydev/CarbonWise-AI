"""Run the full evaluation suite from the command line."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.evaluation.experiments import run_experiment
import json

result = run_experiment("carbonwise_eval", "baseline")
print("\n" + "=" * 60)
print("CARBONWISE AI — EVALUATION RESULTS")
print("=" * 60)
print(f"Source      : {result['source']}")
print(f"Scenarios   : {result['scenarios_run']}")
print(f"\nAggregate Scores:")
for k, v in result["aggregate_scores"].items():
    print(f"  {k:<35} {v:.3f}")
print("=" * 60)
print("\nFull results written to evaluation_results.json")
with open("evaluation_results.json", "w") as f:
    json.dump(result, f, indent=2)
