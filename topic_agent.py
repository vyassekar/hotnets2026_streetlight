"""
Stage 1.5: Agentic topic classifier → writes agent_topics column to paper_topics.csv

Candidates sent to the LLM:
  1. Papers with NMF score below CONFIDENCE_THRESHOLD (default: 0.05)
  2. Papers whose primary auto_topic violates a temporal rule in RULES.md

Priority in topic_plot.py:  manual_topic > agent_topics > auto_topics

The agent may assign 1–3 topics per paper (pipe-separated in agent_topics).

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

# Keyword triggers: surface papers likely belonging to niche/new topics even
# when NMF is confident.  Keys must match a Valid Topic in RULES.md exactly.
KEYWORD_TRIGGERS: dict[str, set[str]] = {
    "ATM Networks": {
        "atm network", "atm switch", "atm cell", "atm traffic",
        "asynchronous transfer mode", "cell relay", "cell switching",
        "atm-fddi", "native-mode atm", "atm scheduling",
    },
    "Link and Physical Layer": {
        "medium access", "mac protocol", "token ring", "token bus",
        "fddi", "frame relay", "arq protocol", "data link control", "dlc",
        "link access", "frame stripping", "burst erasure",
        "statistical multiplex", "channel multiplex",
    },
    "Testing & Verification": {
        "verification", "verif", "conformance", "model checking",
        "model-checking", "formal verification", "formal method",
        "reachability", "test generation", "protocol testing",
        "network verification", "symbolic execution",
    },
    "Sketches": {
        "sketch", "sketchvisor", "nitrosketch",
    },
    "Satellite Networks": {
        "satellite", "leo satellite", "non-terrestrial", "low-earth orbit",
        "low earth orbit", "starlink", "cubesat",
    },
    "Quantum Networks": {
        "quantum", "entanglement", "qubit", "qkd",
        "quantum key distribution", "quantum network",
    },
    "AI/ML for Networking": {
        "intent-driven", "intent-based", "multi-agent llm",
    },
    "Packet Classification and Processing": {
        "router buffer", "buffer sizing", "protocol processing",
    },
}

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

    low_conf = df["nmf_score"] < threshold

    # Check temporal constraints against ALL topics in auto_topics (not just primary).
    # This catches papers where a constrained topic appears as a secondary/tertiary label.
    rule_violates = pd.Series(False, index=df.index)
    for topic, min_year in constraints.items():
        topic_anywhere = df["auto_topics"].apply(
            lambda s: topic in [t.strip() for t in s.split("|")]
        )
        rule_violates |= topic_anywhere & (df["year"] < min_year)

    # Keyword triggers: surface papers that likely belong to a niche/new topic
    # even when NMF confidence is high and no temporal rule fires.
    keyword_mask = pd.Series(False, index=df.index)
    for topic_name, keywords in KEYWORD_TRIGGERS.items():
        already_correct = df["agent_topics"].str.contains(
            re.escape(topic_name), case=False, na=False
        )
        title_hit = df["title"].apply(
            lambda t: any(kw in t.lower() for kw in keywords)
        )
        keyword_mask |= title_hit & ~already_correct

    # Newly-added papers that have never been through the agent (blank
    # agent_topics) must be classified so a new data year doesn't silently
    # fall back to raw NMF labels. EXCLUDE rows are already handled upstream.
    unclassified = df["agent_topics"].str.strip() == ""

    mask = low_conf | rule_violates | keyword_mask | unclassified
    candidates = df[mask].copy()

    # Build human-readable reason tags (may combine multiple)
    reasons = []
    for idx in candidates.index:
        parts = []
        if low_conf[idx]:       parts.append("low_confidence")
        if rule_violates[idx]:  parts.append("rule_violation")
        if keyword_mask[idx]:   parts.append("keyword_trigger")
        if unclassified[idx]:   parts.append("unclassified")
        reasons.append("+".join(parts))
    candidates["_reason"] = reasons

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
  - nmf_topics: list of topics suggested by an NMF model (primary first; may be wrong)
  - nmf_score: NMF confidence for the primary topic (0–1; low values mean the model was uncertain)
  - reason: why this paper needs review (low_confidence | rule_violation | keyword_trigger | combinations)

For each paper:
1. Use nmf_topics as a starting hint, but override when needed.
2. Apply the temporal constraints strictly — a topic cannot appear before its listed year.
3. Assign 1 to 3 topics from the Valid Topics list. Multiple topics are appropriate when a paper
   genuinely spans two or three areas (e.g. a congestion control paper for RDMA should get both
   "TCP and Congestion Control" and "RDMA"; a BGP hijack detection paper should get both
   "BGP and Inter-domain Routing" and "Security & Privacy").
4. If no topic fits well, use ["Miscellaneous"] as a single-element list.
5. Do NOT assign a topic just because it is tangentially mentioned — secondary topics must be
   central to the paper's contribution.

Respond with a JSON array (no markdown, no explanation) in this exact format:
[
  {{"id": <int>, "topics": ["<topic1>", "<topic2>"], "reason": "<one short sentence>"}},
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

    # Normalize: accept both old {"topic": "X"} and new {"topics": ["X", "Y"]} formats
    valid_set = set(valid_topics) | {"EXCLUDE"}
    for r in results:
        # Normalize to list
        if "topics" not in r:
            single = r.get("topic", "")
            r["topics"] = [single] if single else []

        # Validate each topic; keep only known ones
        good = []
        for t in r["topics"]:
            if t in valid_set:
                good.append(t)
            else:
                print(f"  WARNING: unknown topic '{t}' for id {r['id']} — dropped")
        r["topics"] = good if good else None  # None → leave agent_topics blank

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

    # Handle old column names from CSV written by an older topic_model.py run
    if "auto_topic" in df.columns and "auto_topics" not in df.columns:
        df = df.rename(columns={"auto_topic": "auto_topics"})
    if "agent_topic" in df.columns and "agent_topics" not in df.columns:
        df = df.rename(columns={"agent_topic": "agent_topics"})

    # Ensure agent_topics column exists
    if "agent_topics" not in df.columns:
        df["agent_topics"] = ""

    # Mark poster and proceedings entries as EXCLUDE without an API call
    poster_mask = df["title"].str.contains(r"\bposter\b", case=False, na=False)
    proceedings_mask = (
        df["title"].str.contains(r"^proceedings\b", case=False, na=False) |
        df["title"].str.match(r"^(acm\s+)?sigcomm\s+\d{4}", case=False, na=False) |
        df["title"].str.match(r"^sigcomm\s+(&apos;|')\d{2}", case=False, na=False)
    )
    exclude_mask = poster_mask | proceedings_mask
    n_excluded = exclude_mask.sum()
    if n_excluded:
        df.loc[exclude_mask, "agent_topics"] = "EXCLUDE"
        print(f"  Marked {poster_mask.sum()} posters and "
              f"{proceedings_mask.sum()} proceedings entries as EXCLUDE")

    candidates = select_candidates(df, constraints, args.threshold, args.rerun_all)
    print(f"\nCandidates: {len(candidates)} / {len(df)} papers")
    if not args.rerun_all:
        # Count each reason tag independently (a paper may have multiple)
        from collections import Counter
        tag_counts: Counter = Counter()
        for reason in candidates["_reason"]:
            for tag in reason.split("+"):
                tag_counts[tag] += 1
        for tag, n in sorted(tag_counts.items()):
            print(f"  {tag}: {n}")

    if args.dry_run:
        print("\n── Candidate papers (dry run) ──")
        cols = ["year", "title", "auto_topics", "nmf_score"]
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
        nmf_topics = [t.strip() for t in row["auto_topics"].split("|") if t.strip()]
        rows.append({
            "id":         int(row.name),
            "year":       int(row["year"]),
            "title":      row["title"],
            "nmf_topics": nmf_topics,
            "nmf_score":  round(float(row["nmf_score"]), 4),
            "reason":     row.get("_reason", "rerun_all"),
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
        if result["topics"] is not None:
            df.at[row_id, "agent_topics"] = "|".join(result["topics"])
            updated += 1

    out_cols = ["year", "title", "auto_topics", "nmf_score", "manual_topic", "agent_topics"]
    df[out_cols].sort_values(["year", "auto_topics", "title"]).to_csv(PAPERS_CSV, index=False)

    print(f"\nUpdated agent_topics for {updated} papers → {PAPERS_CSV}")
    print("\nNext steps:")
    print("  1. Review paper_topics.csv — compare auto_topics vs agent_topics")
    print("  2. Add rules to RULES.md and re-run for remaining issues")
    print("  3. Run: python topic_plot.py")

if __name__ == "__main__":
    main()
