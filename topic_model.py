"""
Stage 1: NMF topic modelling → paper_topics.csv

Workflow:
  python topic_model.py          # generate paper_topics.csv
  # open paper_topics.csv, fill in manual_topic column where needed
  python topic_plot.py           # plot using manual_topic (falling back to auto_topics)

paper_topics.csv columns:
  year, title, auto_topics, nmf_score, manual_topic

auto_topics: pipe-separated list of up to 3 NMF topics (primary first).
manual_topic: leave blank to accept auto_topics, or write a pipe-separated list to override.
"""

import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF

warnings.filterwarnings("ignore")

PAPERS_CSV = Path("paper_topics.csv")

# ── 1. Load raw data ──────────────────────────────────────────────────────────

records = []
for f in sorted(Path("sigcomm_data").glob("*.json")):
    year = int(f.stem)
    raw = json.loads(f.read_text())
    papers = raw if isinstance(raw, list) else []
    for p in papers:
        if not isinstance(p, dict):
            continue
        title = p.get("title", "").strip().rstrip(".")
        if title:
            records.append({"year": year, "title": title})

df = pd.DataFrame(records)
print(f"Loaded {len(df)} papers from {df['year'].nunique()} years "
      f"({df['year'].min()}–{df['year'].max()})")

# ── 2. TF-IDF ─────────────────────────────────────────────────────────────────

EXTRA_STOPS = {
    "sigcomm", "acm", "conference", "proceedings", "poster", "demo",
    "august", "usa", "computer", "technologies", "workshop",
    "network", "networks", "networking", "internet", "protocol", "protocols",
    "system", "systems", "architecture", "framework", "mechanism", "mechanisms",
    "approach", "method", "methods", "model", "models",
    "measurement", "measurements", "evaluation", "performance",
    "application", "applications", "service", "services",
    "design", "support", "enabling", "improving", "improved",
    "adaptive", "distributed", "practical", "efficient", "scalable",
    "new", "high", "large", "fast", "real", "time", "based", "via",
    "towards", "toward", "study", "analysis", "paper", "case", "use",
    "making", "better", "aware", "level", "data", "scale", "multi",
    "joint", "online", "global", "local", "quality", "small", "end",
    "generation", "resilient", "apos", "communication",
}

def preprocess(title):
    return re.sub(r"[^a-z\s]", " ", title.lower())

texts = df["title"].map(preprocess).tolist()

vectorizer = TfidfVectorizer(max_df=0.80, min_df=3, ngram_range=(1, 2), stop_words="english")
tfidf_matrix = vectorizer.fit_transform(texts)
feature_names = np.array(vectorizer.get_feature_names_out())
for term, idx in vectorizer.vocabulary_.items():
    if any(p in EXTRA_STOPS for p in term.split()):
        tfidf_matrix[:, idx] = 0

# ── 3. NMF ───────────────────────────────────────────────────────────────────

N_TOPICS = 28
nmf = NMF(n_components=N_TOPICS, random_state=42, max_iter=600)
W = nmf.fit_transform(tfidf_matrix)
H = nmf.components_

# Threshold for including secondary/tertiary topics
MULTI_TOPIC_THRESHOLD = 0.03   # absolute minimum score
MULTI_TOPIC_RELATIVE  = 0.25   # must be ≥ this fraction of the top score
MAX_TOPICS            = 3

def top_terms(topic_vec, n=6):
    return ", ".join(feature_names[topic_vec.argsort()[::-1][:n]])

# Raw NMF labels — stable with random_state=42
RAW_LABELS = {
    0:  "Congestion Control",
    1:  "Routing & Policy",
    2:  "Traffic Engineering",
    3:  "Packet Classification",
    4:  "SDN / OpenFlow (early)",
    5:  "Software-Defined Networking",
    6:  "Low-Latency Transport",
    7:  "Video Streaming",
    8:  "Cloud & RDMA",
    9:  "TCP & Multipath",
    10: "Wireless & Interference",
    11: "Programmable Switches",
    12: "Wide-Area Networks",
    13: "SDN Programming",
    14: "BGP & Security",
    15: "CDN & Web",
    16: "IP Lookup",
    17: "Inter-domain Routing",
    18: "Load Balancing",
    19: "P2P & Overlay",
    20: "Network Virtualization",
    21: "Resource Management",
    22: "Mobile & Backscatter",
    23: "Control Plane",
    24: "ML & Scheduling (mixed)",
    25: "Cellular & Radio",
    26: "Multicast",
    27: "Datacenter Transport",
}

# ── 4. Merge rules: collapse NMF topics into cleaner topic names ───────────────
# Edit this dict to change how raw NMF topics are grouped.
# Multiple raw labels can map to the same final topic name.

TOPIC_MERGES = {
    # SDN consolidation
    "SDN / OpenFlow (early)":       "Software-Defined Networking",
    "SDN Programming":               "Software-Defined Networking",
    # Packet processing consolidation (IP Lookup + Packet Classification → one topic)
    "Packet Classification":         "Packet Classification and Processing",
    "IP Lookup":                     "Packet Classification and Processing",
    # keep Network Virtualization separate from SDN (NFV, VMs, slicing)
    # split ML & Scheduling via keyword heuristic below
}

ML_KEYWORDS    = {"learning", "neural", "deep", "inference", "training",
                  "prediction", "detection", "classification", "reinforcement",
                  "generative", "transformer", "llm", "ai", "ml"}
SCHED_KEYWORDS = {"scheduling", "coflow", "deadline", "fairness", "priority",
                  "preemption", "queue", "latency", "placement"}

def classify_ml_or_sched(title):
    words = set(title.lower().split())
    if words & ML_KEYWORDS:
        return "ML for Networking"
    if words & SCHED_KEYWORDS:
        return "Job Scheduling"
    return "ML for Networking"   # lean toward ML since NMF keywords lean that way

def resolve_raw_label(raw_label, title):
    """Resolve a single NMF raw label → final topic name."""
    if raw_label in TOPIC_MERGES:
        return TOPIC_MERGES[raw_label]
    if raw_label == "ML & Scheduling (mixed)":
        return classify_ml_or_sched(title)
    return raw_label

def get_paper_topics(scores_row, title):
    """Return list of up to MAX_TOPICS resolved topic names for one paper."""
    top_score = float(scores_row.max())
    topics = []
    seen = set()
    for idx in scores_row.argsort()[::-1]:
        if len(topics) >= MAX_TOPICS:
            break
        score = float(scores_row[idx])
        # Secondary/tertiary must clear both absolute and relative thresholds
        if len(topics) > 0:
            if score < MULTI_TOPIC_THRESHOLD or score < MULTI_TOPIC_RELATIVE * top_score:
                break
        topic = resolve_raw_label(RAW_LABELS[idx], title)
        if topic not in seen:
            seen.add(topic)
            topics.append(topic)
    return topics

# ── 5. Assign topics to papers ────────────────────────────────────────────────

all_topics_lists = [
    get_paper_topics(W[i], df.iloc[i]["title"]) for i in range(len(df))
]
df["auto_topics"] = ["|".join(t) for t in all_topics_lists]
df["nmf_score"]   = W.max(axis=1).round(4)

# ── 6. Print topic summary ────────────────────────────────────────────────────

print("\n── NMF raw topics (top terms) ──")
for i in range(N_TOPICS):
    merged_to = TOPIC_MERGES.get(RAW_LABELS[i], "")
    arrow = f"  →  {merged_to}" if merged_to else ""
    print(f"  T{i:02d} [{RAW_LABELS[i]}]{arrow}")
    print(f"       {top_terms(H[i])}")

# Primary topic = first entry in auto_topics
primary_topics = df["auto_topics"].str.split("|").str[0]
print("\n── Primary topic counts (after merges) ──")
counts = primary_topics.value_counts()
for topic, n in counts.items():
    print(f"  {n:4d}  {topic}")

multi_count = df["auto_topics"].str.contains(r"\|").sum()
print(f"\n  {multi_count} papers assigned 2+ topics")

# ── 7. Write / update paper_topics.csv ───────────────────────────────────────
# If a previous CSV exists, preserve any manual_topic entries already filled in.

if PAPERS_CSV.exists():
    existing = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
    # Handle old column names
    if "agent_topic" in existing.columns and "agent_topics" not in existing.columns:
        existing = existing.rename(columns={"agent_topic": "agent_topics"})
    existing["year"] = existing["year"].astype(str)
    existing_manual = {
        (r["year"], r["title"]): r.get("manual_topic", "")
        for _, r in existing.iterrows()
        if r.get("manual_topic", "").strip()
    }
    existing_agent = {
        (r["year"], r["title"]): r.get("agent_topics", "")
        for _, r in existing.iterrows()
        if r.get("agent_topics", "").strip()
    }
    print(f"\nPreserving {len(existing_manual)} manual overrides and "
          f"{len(existing_agent)} agent overrides from {PAPERS_CSV}")
else:
    existing_manual = {}
    existing_agent  = {}

df["year_str"] = df["year"].astype(str)
df["manual_topic"] = df.apply(
    lambda r: existing_manual.get((r["year_str"], r["title"]), ""), axis=1
)
df["agent_topics"] = df.apply(
    lambda r: existing_agent.get((r["year_str"], r["title"]), ""), axis=1
)

out = df[["year", "title", "auto_topics", "nmf_score", "manual_topic", "agent_topics"]].copy()
out = out.sort_values(["year", "auto_topics", "title"]).reset_index(drop=True)
out.to_csv(PAPERS_CSV, index=False)

total_manual = (out["manual_topic"].str.strip() != "").sum()
total_agent  = (out["agent_topics"].str.strip() != "").sum()
print(f"\nWrote {PAPERS_CSV}  ({len(out)} papers, {total_manual} manual, {total_agent} agent overrides)")
print("\nNext steps:")
print("  1. Open paper_topics.csv — inspect 'auto_topics' (pipe-separated), fill 'manual_topic' to override")
print("     (manual_topic also accepts pipe-separated values, e.g. 'TCP and Congestion Control|RDMA')")
print("  2. Run:  python topic_plot.py")
