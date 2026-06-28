"""
Stage 1.5: Agentic topic classifier → writes agent_topic column to paper_topics.csv

Candidates sent to the LLM:
  1. Papers with NMF score below CONFIDENCE_THRESHOLD (default: 0.05)
  2. Papers whose auto_topic violates a temporal rule in RULES.md

Priority in topic_plot.py:  manual_topic > agent_topic > auto_topic

Usage:
  python topic_agent.py                  # run with defaults
  python topic_agent.py --threshold 0.10 # widen low-confidence window
  python topic_agent.py --all            # re-classify every paper
  python topic_agent.py --dry-run        # print candidates, no API calls
"""

import argparse
import json
import re
import time
from pathlib import Path

import pandas as pd
import anthropic

# ── Config ────────────────────────────────────────────────────────────────────

PAPERS_CSV          = Path("paper_topics.csv")
RULES_MD            = Path("RULES.md")
CONFIDENCE_THRESHOLD = 0.05   # NMF scores below this are "low confidence"
BATCH_SIZE          = 30      # papers per API call
MODEL               = "claude-sonnet-4-6"

# ── Parse RULES.md ────────────────────────────────────────────────────────────

def load_rules() -> str:
    if not RULES_MD.exists():
        raise SystemExit(f"ERROR: {RULES_MD} not found.")
    return RULES_MD.read_text()

def parse_temporal_constraints(rules_text: str) -> dict[str, int]:
    """Return {topic_name: first_valid_year} from RULES.md temporal section."""
    constraints = {}
    pattern = re.compile(r"`([^`]+)`\s*:\s*not before\s*\*\*(\d{4})\*\*", re.IGNORECASE)
    for m in pattern.finditer(rules_text):
        constraints[m.group(1)] = int(m.group(2))
    return constraints

def parse_valid_topics(rules_text: str) -> list[str]:
    """Extract the topic list from the ## Valid Topics section."""
    topics = []
    in_section = False
    for line in rules_text.splitlines():
        if line.strip().startswith("## Valid Topics"):
            in_section = True
            continue
        if in_section and line.strip().startswith("## "):
            break
        m = re.match(r"^-\s+(.+)$", line.strip())
        if in_section and m:
            topics.append(m.group(1).strip())
    return topics

# ── Identify candidate papers ─────────────────────────────────────────────────

def select_candidates(df: pd.DataFrame, constraints: dict[str, int],
                      threshold: float, rerun_all: bool) -> pd.DataFrame:
    if rerun_all:
        return df.copy()

    low_conf     = df["nmf_score"] < threshold
    rule_violates = pd.Series(False, index=df.index)
    for topic, min_year in constraints.items():
        violates = (df["auto_topic"] == topic) & (df["year"] < min_year)
        rule_violates = rule_violates | violates

    mask = low_conf | rule_violates
    candidates = df[mask].copy()
    candidates["_reason"] = ""
    candidates.loc[low_conf & ~rule_violates, "_reason"] = "low_confidence"
    candidates.loc[~low_conf & rule_violates, "_reason"] = "rule_violation"
    candidates.loc[low_conf & rule_violates,  "_reason"] = "low_confidence+rule_violation"
    return candidates

# ── LLM classification ────────────────────────────────────────────────────────

SYSTEM_PROMPT_TEMPLATE = """You are an expert in computer networking research. \
Your task is to classify SIGCOMM research papers into topics.

{rules}

## Instructions

You will receive a batch of papers as a JSON array. Each entry has:
  - id: integer row identifier (preserve exactly)
  - year: publication year
  - title: paper title
  - nmf_topic: topic suggested by an NMF model (may be wrong)
  - nmf_score: NMF confidence (0–1; low values mean the model was uncertain)
  - reason: why this paper needs review (low_confidence | rule_violation | both)

For each paper:
1. Use nmf_topic as a starting hint, but override it when needed.
2. Apply the temporal constraints strictly — a topic cannot appear before its listed year.
3. If no topic fits well, use "Miscellaneous".
4. Assign exactly one topic from the Valid Topics list.

Respond with a JSON array (no markdown, no explanation) in this exact format:
[
  {{"id": <int>, "topic": "<topic string>", "reason": "<one short sentence>"}},
  ...
]
"""

def classify_batch(client: anthropic.Anthropic, batch: list[dict],
                   rules_text: str, valid_topics: list[str]) -> list[dict]:
    system = SYSTEM_PROMPT_TEMPLATE.format(rules=rules_text)
    user_msg = json.dumps(batch, ensure_ascii=False)

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": user_msg}],
        system=system,
    )
    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)

    results = json.loads(raw)

    # Validate topics against known list; EXCLUDE is a special sentinel for poster papers
    valid_set = set(valid_topics) | {"EXCLUDE"}
    for r in results:
        if r["topic"] not in valid_set:
            print(f"  WARNING: model returned unknown topic '{r['topic']}' — keeping auto_topic for id {r['id']}")
            r["topic"] = None  # will be left blank in output
    return results

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", type=float, default=CONFIDENCE_THRESHOLD,
                        help=f"NMF score threshold for low-confidence (default {CONFIDENCE_THRESHOLD})")
    parser.add_argument("--all", action="store_true", dest="rerun_all",
                        help="Re-classify every paper, not just candidates")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print candidates without calling the API")
    args = parser.parse_args()

    if not PAPERS_CSV.exists():
        raise SystemExit(f"ERROR: {PAPERS_CSV} not found — run topic_model.py first.")

    rules_text   = load_rules()
    constraints  = parse_temporal_constraints(rules_text)
    valid_topics = parse_valid_topics(rules_text)

    print(f"Loaded RULES.md")
    print(f"  Temporal constraints: {constraints}")
    print(f"  Valid topics ({len(valid_topics)}): {', '.join(valid_topics)}")

    df = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
    df["year"]      = df["year"].astype(int)
    df["nmf_score"] = df["nmf_score"].astype(float)

    # Ensure agent_topic column exists
    if "agent_topic" not in df.columns:
        df["agent_topic"] = ""

    # Mark poster papers immediately without an API call
    poster_mask = df["title"].str.contains(r"\bposter\b", case=False, na=False)
    n_posters = poster_mask.sum()
    if n_posters:
        df.loc[poster_mask, "agent_topic"] = "EXCLUDE"
        print(f"  Marked {n_posters} poster papers as EXCLUDE (no API call needed)")

    candidates = select_candidates(df, constraints, args.threshold, args.rerun_all)
    print(f"\nCandidates: {len(candidates)} / {len(df)} papers")
    if not args.rerun_all:
        reason_counts = candidates["_reason"].value_counts()
        for reason, n in reason_counts.items():
            print(f"  {reason}: {n}")

    if args.dry_run:
        print("\n── Candidate papers (dry run) ──")
        cols = ["year", "title", "auto_topic", "nmf_score"]
        if "_reason" in candidates.columns:
            cols.append("_reason")
        print(candidates[cols].to_string(index=False))
        return

    if len(candidates) == 0:
        print("No candidates — nothing to do.")
        return

    client = anthropic.Anthropic()

    # Build batch inputs
    rows = []
    for _, row in candidates.iterrows():
        rows.append({
            "id":        int(row.name),
            "year":      int(row["year"]),
            "title":     row["title"],
            "nmf_topic": row["auto_topic"],
            "nmf_score": round(float(row["nmf_score"]), 4),
            "reason":    row.get("_reason", "rerun_all"),
        })

    # Process in batches
    results_map = {}
    total_batches = -(-len(rows) // BATCH_SIZE)
    print(f"\nSending {len(rows)} papers in {total_batches} batches of {BATCH_SIZE}...")

    for i in range(0, len(rows), BATCH_SIZE):
        batch_num = i // BATCH_SIZE + 1
        batch = rows[i : i + BATCH_SIZE]
        print(f"  Batch {batch_num}/{total_batches} ({len(batch)} papers)...", end=" ", flush=True)
        try:
            results = classify_batch(client, batch, rules_text, valid_topics)
            for r in results:
                results_map[r["id"]] = r
            print(f"done")
        except Exception as e:
            print(f"ERROR: {e}")
            print(f"  Skipping batch {batch_num} — papers will keep auto_topic")
        # Small pause to avoid rate limits
        if batch_num < total_batches:
            time.sleep(0.5)

    # Write results back
    updated = 0
    for row_id, result in results_map.items():
        if result["topic"] is not None:
            df.at[row_id, "agent_topic"] = result["topic"]
            updated += 1

    out_cols = ["year", "title", "auto_topic", "nmf_score", "manual_topic", "agent_topic"]
    df[out_cols].sort_values(["year", "auto_topic", "title"]).to_csv(PAPERS_CSV, index=False)

    print(f"\nUpdated agent_topic for {updated} papers → {PAPERS_CSV}")
    print("\nNext steps:")
    print("  1. Review paper_topics.csv — compare auto_topic vs agent_topic")
    print("  2. Add rules to RULES.md and re-run for remaining issues")
    print("  3. Run: python topic_plot.py")

if __name__ == "__main__":
    main()
