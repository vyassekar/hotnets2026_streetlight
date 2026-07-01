#!/usr/bin/env python3
"""
Stage 1.6: Learn generalizable rules from manual overrides → update RULES.md,
then trigger topic_agent.py on papers that look similar.

Workflow:
  1. Reads paper_topics.csv — finds rows where manual_topic ≠ effective topic
  2. For each correction, extracts discriminating title keywords
  3. Proposes new keyword inference rules and appends them to RULES.md
  4. Re-runs topic_agent.py so similar papers get re-classified

Usage:
  python learn_rules.py               # propose + apply rules, then run agent
  python learn_rules.py --dry-run     # show proposed rules only, no writes
  python learn_rules.py --no-agent    # update RULES.md but skip agent re-run
"""

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

PAPERS_CSV = Path("paper_topics.csv")
RULES_MD   = Path("RULES.md")
LEARN_SECTION_HEADER = "## Learned Rules (auto-generated)"

# Common stop-words to exclude from keyword extraction
_STOPS = {
    "a", "an", "the", "of", "in", "on", "for", "to", "and", "or", "with",
    "using", "via", "based", "new", "fast", "high", "large", "low", "over",
    "from", "at", "by", "into", "is", "are", "its", "it", "be", "as",
    "network", "networks", "internet", "protocol", "protocols", "system",
    "systems", "data", "design", "paper", "approach", "method", "towards",
    "toward", "performance", "efficient", "scalable", "practical",
}

# Minimum number of manual corrections to a target topic before we emit a rule
MIN_CORRECTIONS = 2


def resolve_effective(row) -> str:
    """The topic that was actually being used before the manual override."""
    for col in ("agent_topics", "auto_topics"):
        val = row.get(col, "").strip()
        if val and val != "EXCLUDE":
            topics = [t.strip() for t in val.split("|") if t.strip()]
            if topics:
                return topics[0]
    return ""


def extract_keywords(titles: list[str], n: int = 6) -> list[str]:
    """Return the most discriminating content words across a list of titles."""
    freq: dict[str, int] = defaultdict(int)
    for title in titles:
        words = re.findall(r"[a-z]+", title.lower())
        seen = set()
        for w in words:
            if w not in _STOPS and len(w) > 3 and w not in seen:
                freq[w] += 1
                seen.add(w)
    # Return words that appear in at least 40% of titles
    threshold = max(1, len(titles) * 0.4)
    candidates = [(w, c) for w, c in freq.items() if c >= threshold]
    candidates.sort(key=lambda x: -x[1])
    return [w for w, _ in candidates[:n]]


def load_corrections(df: pd.DataFrame) -> list[dict]:
    """
    Find rows where manual_topic is set and differs from what the pipeline
    would have assigned automatically (agent or NMF).
    Returns list of dicts: {title, year, from_topic, to_topic}.
    """
    corrections = []
    for _, row in df.iterrows():
        manual = row.get("manual_topic", "").strip()
        if not manual or manual == "EXCLUDE":
            continue
        effective = resolve_effective(row)
        manual_primary = [t.strip() for t in manual.split("|") if t.strip()][0]
        if effective and effective != manual_primary:
            corrections.append({
                "title":      row["title"],
                "year":       int(row["year"]),
                "from_topic": effective,
                "to_topic":   manual_primary,
                "manual_full": manual,
            })
    return corrections


def propose_rules(corrections: list[dict]) -> list[dict]:
    """
    Group corrections by (from_topic → to_topic) and propose keyword rules
    when the pattern is repeated enough times.
    Returns list of rule dicts: {from_topic, to_topic, keywords, examples}.
    """
    groups: dict[tuple, list[str]] = defaultdict(list)
    for c in corrections:
        groups[(c["from_topic"], c["to_topic"])].append(c["title"])

    rules = []
    for (from_t, to_t), titles in groups.items():
        if len(titles) < MIN_CORRECTIONS:
            continue
        keywords = extract_keywords(titles)
        rules.append({
            "from_topic": from_t,
            "to_topic":   to_t,
            "keywords":   keywords,
            "examples":   titles[:3],
            "count":      len(titles),
        })
    return rules


def format_rule_block(rules: list[dict]) -> str:
    """Format proposed rules as a RULES.md section."""
    lines = [
        f"\n{LEARN_SECTION_HEADER}",
        "",
        "These rules were inferred from manual overrides in paper_topics.csv.",
        "Review and move any that look correct into the relevant keyword sections above.",
        "",
    ]
    for r in rules:
        kw_str = ", ".join(f"**{k}**" for k in r["keywords"]) if r["keywords"] else "(no clear keywords)"
        lines.append(f"### {r['to_topic']} (from {r['from_topic']}, {r['count']} corrections)")
        lines.append(f"- If the title contains {kw_str} → `{r['to_topic']}`")
        lines.append(f"  - Inferred from: {'; '.join(r['examples'][:2])}")
        lines.append("")
    return "\n".join(lines)


def update_rules_md(rules: list[dict], dry_run: bool) -> bool:
    """Append (or replace) the learned-rules section in RULES.md."""
    if not rules:
        print("No repeated patterns found — no rules to add.")
        return False

    block = format_rule_block(rules)

    if dry_run:
        print("\n── Proposed rule additions ──────────────────────────────────────")
        print(block)
        return False

    current = RULES_MD.read_text()
    if LEARN_SECTION_HEADER in current:
        # Replace existing learned section
        current = re.sub(
            rf"\n{re.escape(LEARN_SECTION_HEADER)}.*",
            block,
            current,
            flags=re.DOTALL,
        )
    else:
        current = current.rstrip() + "\n" + block + "\n"

    RULES_MD.write_text(current)
    print(f"Updated {RULES_MD} with {len(rules)} learned rule(s).")
    return True


def run_agent(extra_args: list[str] = ()):
    cmd = [sys.executable, "topic_agent.py"] + list(extra_args)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise SystemExit(f"topic_agent.py exited with code {result.returncode}")


def main():
    parser = argparse.ArgumentParser(
        description="Learn keyword rules from manual overrides and re-run the agent."
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Show proposed rules without writing to RULES.md or calling the agent.")
    parser.add_argument("--no-agent", action="store_true",
                        help="Update RULES.md but skip the agent re-run.")
    parser.add_argument("--threshold", type=float, default=None,
                        help="NMF confidence threshold to pass to topic_agent.py.")
    args = parser.parse_args()

    if not PAPERS_CSV.exists():
        raise SystemExit(f"ERROR: {PAPERS_CSV} not found — run topic_model.py first.")
    if not RULES_MD.exists():
        raise SystemExit(f"ERROR: {RULES_MD} not found.")

    df = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")

    corrections = load_corrections(df)
    print(f"Found {len(corrections)} manual correction(s) in {PAPERS_CSV}:")
    from_counts: dict[str, int] = defaultdict(int)
    to_counts:   dict[str, int] = defaultdict(int)
    for c in corrections:
        from_counts[c["from_topic"]] += 1
        to_counts[c["to_topic"]]     += 1
    for topic, n in sorted(from_counts.items(), key=lambda x: -x[1]):
        print(f"  {n:3d} corrections away from '{topic}'")
    print()
    for topic, n in sorted(to_counts.items(), key=lambda x: -x[1]):
        print(f"  {n:3d} corrections toward '{topic}'")

    rules = propose_rules(corrections)
    print(f"\nProposed {len(rules)} generalizable rule(s) "
          f"(≥{MIN_CORRECTIONS} corrections per pattern):")
    for r in rules:
        print(f"  [{r['count']} papers] {r['from_topic']} → {r['to_topic']}: {r['keywords']}")

    changed = update_rules_md(rules, dry_run=args.dry_run)

    if args.dry_run or args.no_agent:
        if not args.dry_run:
            print("\nSkipping agent re-run (--no-agent).")
            print("Run:  python topic_agent.py")
        return

    print("\n── Re-running topic_agent.py ─────────────────────────────────────")
    agent_args = []
    if args.threshold is not None:
        agent_args += ["--threshold", str(args.threshold)]
    run_agent(agent_args)

    print("\nDone. Next step: python topic_plot.py")


if __name__ == "__main__":
    main()
