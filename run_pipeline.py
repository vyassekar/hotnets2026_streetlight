#!/usr/bin/env python3
"""
Pipeline runner: topic_model.py → topic_agent.py → (learn_rules.py → topic_agent.py)

Full workflow:
  1. python run_pipeline.py          # NMF model + LLM agent
  2. Edit manual_topic in paper_topics.csv to fix remaining errors
  3. python learn_rules.py           # learn keyword rules from manual fixes, re-run agent
  4. python topic_plot.py            # regenerate charts

Usage:
  python run_pipeline.py                   # model + agent
  python run_pipeline.py --skip-agent      # model only (no API calls)
  python run_pipeline.py --all             # model + agent (re-classify every paper)
  python run_pipeline.py --dry-run         # model + agent dry-run (no API calls)
  python run_pipeline.py --threshold 0.10  # widen low-confidence window for agent
  python run_pipeline.py --learn           # also run learn_rules.py after the agent
  python run_pipeline.py --list-versions   # list saved CSV snapshots
  python run_pipeline.py --restore NAME    # restore a saved snapshot
"""

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PAPERS_CSV  = Path("paper_topics.csv")
VERSIONS_DIR = Path(".csv_versions")


# ── Version control helpers ───────────────────────────────────────────────────

def save_version(label: str) -> Path | None:
    """Copy paper_topics.csv into .csv_versions/ with a timestamp+label suffix."""
    if not PAPERS_CSV.exists():
        return None
    VERSIONS_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = VERSIONS_DIR / f"paper_topics_{ts}_{label}.csv"
    shutil.copy2(PAPERS_CSV, dest)
    return dest


def list_versions():
    if not VERSIONS_DIR.exists():
        print("No versions saved yet.")
        return
    versions = sorted(VERSIONS_DIR.glob("paper_topics_*.csv"))
    if not versions:
        print("No versions saved yet.")
        return
    print(f"{'File':<55}  {'Size':>8}  Labels")
    print("-" * 75)
    for v in versions:
        try:
            df = pd.read_csv(v, dtype=str).fillna("")
            n_m = (df.get("manual_topic", pd.Series(dtype=str)).str.strip() != "").sum()
            n_a = (df.get("agent_topics",  pd.Series(dtype=str)).str.strip() != "").sum()
            label = f"{n_m} manual, {n_a} agent"
        except Exception:
            label = "(unreadable)"
        size = v.stat().st_size // 1024
        print(f"  {v.name:<53}  {size:>5} KB  {label}")


def restore_version(name: str):
    """Restore a previously saved version to paper_topics.csv."""
    candidates = sorted(VERSIONS_DIR.glob(f"*{name}*")) if VERSIONS_DIR.exists() else []
    if not candidates:
        raise SystemExit(f"No version matching '{name}' found. Run with --list-versions to see available.")
    if len(candidates) > 1:
        raise SystemExit(f"Ambiguous match: {[c.name for c in candidates]}. Be more specific.")
    src = candidates[0]
    save_version("before_restore")
    shutil.copy2(src, PAPERS_CSV)
    print(f"Restored {src.name} → {PAPERS_CSV}")


# ── Label report ──────────────────────────────────────────────────────────────

def report_existing_labels() -> dict:
    if not PAPERS_CSV.exists():
        print("  No existing paper_topics.csv — starting fresh.")
        return {"manual": 0, "agent": 0}
    df = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
    n_manual = (df.get("manual_topic",  pd.Series(dtype=str)).str.strip() != "").sum()
    n_agent  = (df.get("agent_topics",  df.get("agent_topic", pd.Series(dtype=str))).str.strip() != "").sum()
    n_multi  = df.get("auto_topics", df.get("auto_topic", pd.Series(dtype=str))).str.contains("|", regex=False).sum()
    print(f"  {len(df)} papers · {n_manual} manual labels · {n_agent} agent labels · {n_multi} multi-topic (NMF)")
    return {"manual": int(n_manual), "agent": int(n_agent)}


# ── Subprocess runner ─────────────────────────────────────────────────────────

def run(script: str, extra_args: list[str] = ()):
    cmd = [sys.executable, script] + list(extra_args)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise SystemExit(f"\n{script} exited with code {result.returncode}. Pipeline stopped.")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Run the SIGCOMM topic analysis pipeline (model → agent).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--skip-agent", action="store_true",
                        help="Run topic_model.py only; skip the LLM agent step.")
    parser.add_argument("--threshold", type=float, default=None,
                        help="NMF confidence threshold passed to topic_agent.py (default 0.05).")
    parser.add_argument("--all", action="store_true", dest="rerun_all",
                        help="Ask the agent to re-classify every paper, not just candidates.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Run topic_agent.py in dry-run mode (no API calls).")
    parser.add_argument("--learn", action="store_true",
                        help="After the agent, run learn_rules.py to extract rules from manual overrides.")
    parser.add_argument("--list-versions", action="store_true",
                        help="List saved CSV versions and exit.")
    parser.add_argument("--restore", metavar="NAME",
                        help="Restore a previously saved CSV version (partial name match).")
    args = parser.parse_args()

    if args.list_versions:
        list_versions()
        return

    if args.restore:
        restore_version(args.restore)
        return

    print("── Existing labels ──────────────────────────────────────────────────")
    labels = report_existing_labels()

    # Save a snapshot before we touch anything
    if PAPERS_CSV.exists():
        snap = save_version("pre_run")
        print(f"  Snapshot saved → {snap.name}")

    print("\n── Stage 1: topic_model.py ─────────────────────────────────────────")
    run("topic_model.py")

    if args.skip_agent:
        print("\nSkipping agent (--skip-agent).")
        print("Next step:  python topic_plot.py")
        return

    print("\n── Stage 2: topic_agent.py ─────────────────────────────────────────")
    agent_args = []
    if args.threshold is not None:
        agent_args += ["--threshold", str(args.threshold)]
    if args.rerun_all:
        agent_args.append("--all")
    if args.dry_run:
        agent_args.append("--dry-run")
    run("topic_agent.py", agent_args)

    # Save a post-agent snapshot
    snap = save_version("post_agent")
    print(f"\nSnapshot saved → {snap.name}")

    if args.learn:
        print("\n── Stage 3: learn_rules.py ─────────────────────────────────────────")
        run("learn_rules.py", ["--no-agent"] if args.dry_run else [])

    print("\nPipeline complete.  Next step:  python topic_plot.py")


if __name__ == "__main__":
    main()
