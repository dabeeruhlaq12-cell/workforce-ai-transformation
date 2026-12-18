"""Command-line interface: ``wfai <command>``."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .assistant import PolicyAssistant, anthropic_client_from_env
from .guardrails import PROHIBITED_PURPOSES, ProhibitedUseError, check_purpose
from .opportunity import assess_all
from .pipeline import run
from .report import render, summary
from .scenarios import PRESETS, run_scenario
from .synthetic import export_csv, generate_workforce
from .taxonomy import ROLE_INDEX, validate_taxonomy


def _cmd_generate(args: argparse.Namespace) -> int:
    paths = export_csv(generate_workforce(args.n, args.seed), Path(args.out))
    for p in paths:
        print(p)
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    result = run(args.n, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(result), encoding="utf-8")
    if args.audit:
        result.audit.write_jsonl(Path(args.audit))
    print(json.dumps(summary(result), indent=2))
    print(f"\nReport written to {out}")
    return 0


def _cmd_assess(args: argparse.Namespace) -> int:
    assessments = assess_all()
    ids = [args.role] if args.role else list(assessments)
    for rid in ids:
        if rid not in assessments:
            print(f"unknown role {rid!r}; choose from: {', '.join(ROLE_INDEX)}", file=sys.stderr)
            return 2
        a = assessments[rid]
        print(f"\n{a.role.name} ({a.role.department}) - {a.hours_per_fte_week:.1f} h potential per person per week")
        for t in a.tasks:
            print(f"  [{t.classification:<26}] {t.task:<50} exposure {t.exposure:.2f}  saving {t.time_saving:.0%}")
            if args.explain:
                for line in t.rationale:
                    print(f"      - {line}")
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    client = anthropic_client_from_env() if args.llm else None
    if args.llm and client is None:
        print("Claude is not configured (install the 'llm' extra and set ANTHROPIC_API_KEY); using quoted answers.", file=sys.stderr)
    answer = PolicyAssistant(client=client).ask(args.question)
    print(answer.text)
    if answer.citations:
        print("\nSources: " + "; ".join(answer.citations))
    if answer.escalate_to_hr:
        print("Routed to: HR Business Partner")
    if answer.redacted:
        print("Removed from your question before processing: " + ", ".join(answer.redacted))
    return 0


def _cmd_scenario(args: argparse.Namespace) -> int:
    preset = PRESETS[args.preset]
    overrides = {
        k: v
        for k, v in (("adoption_target", args.adoption), ("realisation", args.realisation), ("reinvestment_share", args.reinvestment))
        if v is not None
    }
    scenario = replace(preset, **overrides) if overrides else preset
    result = run_scenario(generate_workforce(args.n, args.seed), scenario)
    if not args.monthly:
        result.pop("months")
    print(json.dumps(result, indent=2))
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    problems = validate_taxonomy()
    for p in problems:
        print(p)
    if args.purpose:
        try:
            check_purpose(args.purpose)
            print(f"'{args.purpose}' is a permitted purpose.")
        except ProhibitedUseError as exc:
            print(exc)
            return 3
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wfai", description="Workforce AI transformation toolkit (synthetic data).")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def sized(p: argparse.ArgumentParser) -> None:
        p.add_argument("--n", type=int, default=600, help="number of synthetic employees")
        p.add_argument("--seed", type=int, default=7)

    p = sub.add_parser("generate", help="write the synthetic workforce as CSV files")
    sized(p)
    p.add_argument("--out", default="data")
    p.set_defaults(func=_cmd_generate)

    p = sub.add_parser("report", help="build the HTML report and print a summary")
    sized(p)
    p.add_argument("--out", default="reports/workforce-ai-report.html")
    p.add_argument("--audit", help="optional path for the audit log (JSON lines)")
    p.set_defaults(func=_cmd_report)

    p = sub.add_parser("assess", help="show the task-level opportunity assessment")
    p.add_argument("--role", help="role id, e.g. support_agent")
    p.add_argument("--explain", action="store_true", help="print the rationale for each task")
    p.set_defaults(func=_cmd_assess)

    p = sub.add_parser("ask", help="ask the HR policy assistant a question")
    p.add_argument("question")
    p.add_argument("--llm", action="store_true", help="have Claude write the answer from the cited sections")
    p.set_defaults(func=_cmd_ask)

    p = sub.add_parser("scenario", help="run a productivity scenario")
    sized(p)
    p.add_argument("--preset", choices=sorted(PRESETS), default="base")
    p.add_argument("--adoption", type=float)
    p.add_argument("--realisation", type=float)
    p.add_argument("--reinvestment", type=float)
    p.add_argument("--monthly", action="store_true")
    p.set_defaults(func=_cmd_scenario)

    p = sub.add_parser("check", help="validate the taxonomy and, optionally, a declared purpose")
    p.add_argument("--purpose", help=f"e.g. development_planning (prohibited: {', '.join(sorted(PROHIBITED_PURPOSES))})")
    p.set_defaults(func=_cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
