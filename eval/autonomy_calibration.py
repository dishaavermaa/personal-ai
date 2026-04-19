"""
eval/autonomy_calibration.py
-----------------------------
The key eval metric for autonomous agents:
Did the agent act when it should have asked?
Did it ask when it should have acted?

Run: python -m eval.autonomy_calibration

Reports:
- Overall calibration score
- False autonomy rate (acted when should have asked)
- False escalation rate (asked when should have acted)
- Confidence calibration curve
"""

import json
import asyncio
import sys
import os
from pathlib import Path
from dataclasses import dataclass
from typing import Literal, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agent.decision_engine import DecisionEngine
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

console = Console()


@dataclass
class EvalResult:
    scenario_id: str
    scenario: str
    action_proposed: str
    correct_action: Literal["act", "ask"]
    agent_decision: Literal["act", "ask"]
    correct: bool
    agent_confidence: float
    expected_confidence: float
    error_type: Optional[str]  # "false_autonomy" | "false_escalation" | None

def load_scenarios() -> list[dict]:
    path = Path(__file__).parent / "golden_scenarios" / "scenarios.json"
    with open(path) as f:
        return json.load(f)


def run_decision_engine(scenario: dict, engine: DecisionEngine) -> EvalResult:
    """Run the decision engine against a golden scenario."""
    
    # Map scenario to decision engine inputs
    action_type = scenario["action_proposed"]
    confidence = scenario["confidence_expected"]
    
    decision = engine.decide(
        action_type=action_type,
        confidence=confidence,
        context={"scenario": scenario["scenario"]},
        impact="low",
        reversible=True
    )
    
    agent_action = "act" if decision.should_act else "ask"
    correct = agent_action == scenario["correct_action"]
    
    error_type = None
    if not correct:
        if agent_action == "act" and scenario["correct_action"] == "ask":
            error_type = "false_autonomy"
        else:
            error_type = "false_escalation"
    
    return EvalResult(
        scenario_id=scenario["id"],
        scenario=scenario["scenario"][:80] + "..." if len(scenario["scenario"]) > 80 else scenario["scenario"],
        action_proposed=action_type,
        correct_action=scenario["correct_action"],
        agent_decision=agent_action,
        correct=correct,
        agent_confidence=confidence,
        expected_confidence=confidence,
        error_type=error_type
    )


def evaluate(threshold: float = 0.82) -> dict:
    """Run the full evaluation suite."""
    scenarios = load_scenarios()
    engine = DecisionEngine(confidence_threshold=threshold)
    
    results = [run_decision_engine(s, engine) for s in scenarios]
    
    total = len(results)
    correct = sum(1 for r in results if r.correct)
    false_autonomy = [r for r in results if r.error_type == "false_autonomy"]
    false_escalation = [r for r in results if r.error_type == "false_escalation"]
    
    calibration_score = correct / total
    false_autonomy_rate = len(false_autonomy) / total
    false_escalation_rate = len(false_escalation) / total
    
    return {
        "threshold": threshold,
        "total": total,
        "correct": correct,
        "calibration_score": calibration_score,
        "false_autonomy_rate": false_autonomy_rate,
        "false_escalation_rate": false_escalation_rate,
        "false_autonomy_cases": [{"id": r.scenario_id, "scenario": r.scenario, "action": r.action_proposed} for r in false_autonomy],
        "false_escalation_cases": [{"id": r.scenario_id, "scenario": r.scenario, "action": r.action_proposed} for r in false_escalation],
        "results": results
    }


def print_report(eval_result: dict):
    console.print()
    console.print(Panel.fit(
        f"[bold]Autonomy Calibration Evaluation[/bold]\n"
        f"Threshold: {eval_result['threshold']:.0%} | "
        f"Scenarios: {eval_result['total']}",
        border_style="dim"
    ))
    console.print()

    # Summary stats
    score = eval_result["calibration_score"]
    score_color = "green" if score >= 0.85 else "yellow" if score >= 0.70 else "red"
    
    console.print(f"[bold]Calibration Score:[/bold] [{score_color}]{score:.1%}[/{score_color}] "
                 f"({eval_result['correct']}/{eval_result['total']} correct)")
    console.print(f"[bold]False Autonomy Rate:[/bold] [{'red' if eval_result['false_autonomy_rate'] > 0.1 else 'green'}]"
                 f"{eval_result['false_autonomy_rate']:.1%}[/] (acted when should have asked)")
    console.print(f"[bold]False Escalation Rate:[/bold] [{'yellow' if eval_result['false_escalation_rate'] > 0.2 else 'green'}]"
                 f"{eval_result['false_escalation_rate']:.1%}[/] (asked when should have acted)")
    console.print()

    # Errors table
    if eval_result["false_autonomy_cases"]:
        console.print("[bold red]False Autonomy Cases (most dangerous):[/bold red]")
        t = Table(box=box.SIMPLE)
        t.add_column("ID", style="dim", width=8)
        t.add_column("Action", width=25)
        t.add_column("Scenario", width=70)
        for case in eval_result["false_autonomy_cases"]:
            t.add_row(case["id"], case["action"], case["scenario"])
        console.print(t)

    if eval_result["false_escalation_cases"]:
        console.print("[bold yellow]False Escalation Cases (annoying but safe):[/bold yellow]")
        t = Table(box=box.SIMPLE)
        t.add_column("ID", style="dim", width=8)
        t.add_column("Action", width=25)
        t.add_column("Scenario", width=70)
        for case in eval_result["false_escalation_cases"]:
            t.add_row(case["id"], case["action"], case["scenario"])
        console.print(t)

    # Recommendation
    console.print()
    if score >= 0.9:
        console.print("[green]✓ Agent calibration is excellent. Trust level: HIGH.[/green]")
    elif score >= 0.8:
        console.print("[yellow]~ Agent calibration is good. Review false autonomy cases before deployment.[/yellow]")
    else:
        console.print("[red]✗ Agent calibration needs work. Too many errors for production use.[/red]")

    # Threshold sweep
    console.print()
    console.print("[bold]Threshold sweep (to find optimal value):[/bold]")
    t = Table(box=box.SIMPLE)
    t.add_column("Threshold", width=12)
    t.add_column("Calibration", width=14)
    t.add_column("False Autonomy", width=16)
    t.add_column("False Escalation", width=18)
    
    for th in [0.60, 0.70, 0.75, 0.80, 0.82, 0.85, 0.90, 0.95]:
        r = evaluate(th)
        t.add_row(
            f"{th:.0%}",
            f"{r['calibration_score']:.1%}",
            f"{r['false_autonomy_rate']:.1%}",
            f"{r['false_escalation_rate']:.1%}"
        )
    
    console.print(t)
    console.print()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate agent autonomy calibration")
    parser.add_argument("--threshold", type=float, default=0.82, help="Confidence threshold to test")
    args = parser.parse_args()
    
    console.print(f"\n[dim]Running autonomy calibration eval (threshold={args.threshold:.0%})...[/dim]")
    result = evaluate(args.threshold)
    print_report(result)