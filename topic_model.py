"""
Stage 1: NMF topic modelling → paper_topics.csv

Workflow:
  python topic_model.py          # generate paper_topics.csv
  # open paper_topics.csv, fill in manual_topic column where needed
  python topic_plot.py           # plot using manual_topic (falling back to auto_topic)

paper_topics.csv columns:
  year, title, auto_topic, nmf_topic_score, manual_topic

manual_topic: leave blank to accept auto_topic, or write any string to override.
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

# ── 5. Assign topics to papers ────────────────────────────────────────────────

raw_labels = [RAW_LABELS[i] for i in range(N_TOPICS)]
df["nmf_idx"]        = W.argmax(axis=1)
df["nmf_score"]      = W.max(axis=1).round(4)
df["nmf_raw_label"]  = [raw_labels[i] for i in df["nmf_idx"]]

def resolve_topic(row):
    label = row["nmf_raw_label"]
    if label in TOPIC_MERGES:
        return TOPIC_MERGES[label]
    if label == "ML & Scheduling (mixed)":
        return classify_ml_or_sched(row["title"])
    return label

df["auto_topic"] = df.apply(resolve_topic, axis=1)

# ── 6. Print topic summary ────────────────────────────────────────────────────

print("\n── NMF raw topics (top terms) ──")
for i in range(N_TOPICS):
    merged_to = TOPIC_MERGES.get(RAW_LABELS[i], "")
    arrow = f"  →  {merged_to}" if merged_to else ""
    print(f"  T{i:02d} [{RAW_LABELS[i]}]{arrow}")
    print(f"       {top_terms(H[i])}")

print("\n── Final topic counts (after merges) ──")
counts = df["auto_topic"].value_counts()
for topic, n in counts.items():
    print(f"  {n:4d}  {topic}")

# ── 7. Write / update paper_topics.csv ───────────────────────────────────────
# If a previous CSV exists, preserve any manual_topic entries already filled in.

if PAPERS_CSV.exists():
    existing = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
    # build lookup: (year, title) → manual_topic
    existing["year"] = existing["year"].astype(str)
    existing_map = {
        (r["year"], r["title"]): r.get("manual_topic", "")
        for _, r in existing.iterrows()
        if r.get("manual_topic", "").strip()
    }
    print(f"\nPreserving {len(existing_map)} existing manual overrides from {PAPERS_CSV}")
else:
    existing_map = {}

df["year_str"] = df["year"].astype(str)
df["manual_topic"] = df.apply(
    lambda r: existing_map.get((r["year_str"], r["title"]), ""), axis=1
)

out = df[["year", "title", "auto_topic", "nmf_score", "manual_topic"]].copy()
out = out.sort_values(["year", "auto_topic", "title"]).reset_index(drop=True)
out.to_csv(PAPERS_CSV, index=False)

total_manual = (out["manual_topic"].str.strip() != "").sum()
print(f"\nWrote {PAPERS_CSV}  ({len(out)} papers, {total_manual} manual overrides)")
print("\nNext steps:")
print("  1. Open paper_topics.csv — inspect 'auto_topic', fill 'manual_topic' to override")
print("  2. Run:  python topic_plot.py")
