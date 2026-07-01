"""
Stage 1: NMF topic modelling → paper_topics.csv

Topic labels, merges, and model parameters are loaded from topic_config.yaml.
Edit that file to rename or consolidate topics without touching this script.

paper_topics.csv columns:
  year, title, auto_topics, nmf_score, manual_topic, agent_topics

auto_topics: pipe-separated list of up to max_topics NMF topics (primary first).
manual_topic: blank = use auto/agent; pipe-separated values override all topics.
"""

import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

warnings.filterwarnings("ignore")

PAPERS_CSV  = Path("paper_topics.csv")
CONFIG_FILE = Path("topic_config.yaml")

# ── 0. Load config ────────────────────────────────────────────────────────────

if not CONFIG_FILE.exists():
    raise SystemExit(f"ERROR: {CONFIG_FILE} not found.")

with CONFIG_FILE.open() as _f:
    _cfg = yaml.safe_load(_f)

N_TOPICS              = int(_cfg["n_topics"])
MULTI_TOPIC_THRESHOLD = float(_cfg["multi_topic_threshold"])
MULTI_TOPIC_RELATIVE  = float(_cfg["multi_topic_relative"])
MAX_TOPICS            = int(_cfg["max_topics"])
RAW_LABELS            = {int(k): v for k, v in _cfg["raw_labels"].items()}
TOPIC_MERGES          = _cfg["topic_merges"]
ML_KEYWORDS           = set(_cfg["ml_keywords"])
ML_TOPIC              = _cfg.get("ml_topic", "AI/ML for Networking")
FALLBACK_TOPIC        = _cfg.get("fallback_topic", "Miscellaneous")

print(f"Loaded {CONFIG_FILE}  ({N_TOPICS} NMF topics, {len(TOPIC_MERGES)} merges)")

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
        if not title:
            continue
        # Skip proceedings/conference-name entries
        tl = title.lower()
        if tl.startswith("proceedings") or re.match(r"^(acm\s+)?sigcomm\s+\d{4}", tl):
            continue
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

nmf = NMF(n_components=N_TOPICS, random_state=42, max_iter=600)
W = nmf.fit_transform(tfidf_matrix)
H = nmf.components_

def top_terms(topic_vec, n=6):
    return ", ".join(feature_names[topic_vec.argsort()[::-1][:n]])

# ── 4. Topic assignment ───────────────────────────────────────────────────────

def classify_mixed(title):
    """Split the T24 ML & Scheduling (mixed) topic by title keywords."""
    words = set(title.lower().split())
    if words & ML_KEYWORDS:
        return ML_TOPIC
    return FALLBACK_TOPIC

def resolve_raw_label(raw_label, title):
    if raw_label in TOPIC_MERGES:
        return TOPIC_MERGES[raw_label]
    if raw_label == "ML & Scheduling (mixed)":
        return classify_mixed(title)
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
        if len(topics) > 0:
            if score < MULTI_TOPIC_THRESHOLD or score < MULTI_TOPIC_RELATIVE * top_score:
                break
        topic = resolve_raw_label(RAW_LABELS[idx], title)
        if topic not in seen:
            seen.add(topic)
            topics.append(topic)
    return topics

all_topics_lists = [get_paper_topics(W[i], df.iloc[i]["title"]) for i in range(len(df))]
df["auto_topics"] = ["|".join(t) for t in all_topics_lists]
df["nmf_score"]   = W.max(axis=1).round(4)

# ── 5. Print topic summary ────────────────────────────────────────────────────

print("\n── NMF raw topics (top terms) ──")
for i in range(N_TOPICS):
    merged_to = TOPIC_MERGES.get(RAW_LABELS[i], "")
    arrow = f"  →  {merged_to}" if merged_to else ""
    print(f"  T{i:02d} [{RAW_LABELS[i]}]{arrow}")
    print(f"       {top_terms(H[i])}")

primary_topics = df["auto_topics"].str.split("|").str[0]
print("\n── Primary topic counts (after merges) ──")
for topic, n in primary_topics.value_counts().items():
    print(f"  {n:4d}  {topic}")

multi_count = df["auto_topics"].str.contains(r"\|").sum()
print(f"\n  {multi_count} papers assigned 2+ topics")

# ── 6. Write / update paper_topics.csv ───────────────────────────────────────

if PAPERS_CSV.exists():
    existing = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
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

df["year_str"]    = df["year"].astype(str)
df["manual_topic"] = df.apply(lambda r: existing_manual.get((r["year_str"], r["title"]), ""), axis=1)
df["agent_topics"] = df.apply(lambda r: existing_agent.get((r["year_str"], r["title"]), ""), axis=1)

out = df[["year", "title", "auto_topics", "nmf_score", "manual_topic", "agent_topics"]].copy()
out = out.sort_values(["year", "auto_topics", "title"]).reset_index(drop=True)
out.to_csv(PAPERS_CSV, index=False)

total_manual = (out["manual_topic"].str.strip() != "").sum()
total_agent  = (out["agent_topics"].str.strip() != "").sum()
print(f"\nWrote {PAPERS_CSV}  ({len(out)} papers, {total_manual} manual, {total_agent} agent overrides)")
print("\nNext steps:")
print("  1. Open paper_topics.csv — inspect 'auto_topics', fill 'manual_topic' to override")
print("     (pipe-separated values accepted, e.g. 'TCP and Congestion Control|RDMA')")
print("  2. Run:  python topic_plot.py")
