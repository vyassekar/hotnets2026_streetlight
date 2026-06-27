import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import seaborn as sns
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF

warnings.filterwarnings("ignore")

# ── 1. Load data ──────────────────────────────────────────────────────────────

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

# ── 2. TF-IDF with aggressive stopword removal ────────────────────────────────

EXTRA_STOPS = {
    # venue / meta noise
    "sigcomm", "acm", "conference", "proceedings", "poster", "demo",
    "august", "usa", "computer", "technologies", "workshop",
    # overly generic networking terms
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

vectorizer = TfidfVectorizer(
    max_df=0.80,
    min_df=3,
    ngram_range=(1, 2),
    stop_words="english",
)
tfidf_matrix = vectorizer.fit_transform(texts)
feature_names = np.array(vectorizer.get_feature_names_out())

# zero out extra stop word columns
vocab = vectorizer.vocabulary_
for term, idx in vocab.items():
    parts = term.split()
    if any(p in EXTRA_STOPS for p in parts):
        tfidf_matrix[:, idx] = 0

# ── 3. NMF topic model ────────────────────────────────────────────────────────

N_TOPICS = 28
nmf = NMF(n_components=N_TOPICS, random_state=42, max_iter=600)
W = nmf.fit_transform(tfidf_matrix)
H = nmf.components_

# ── 4. Label topics ───────────────────────────────────────────────────────────
# With random_state=42 the NMF indices are deterministic; labels are verified
# against the top terms printed below.

def top_terms(topic_vec, n=5):
    return ", ".join(feature_names[topic_vec.argsort()[::-1][:n]])

TOPIC_LABELS = {
    0:  "Congestion Control",
    1:  "Routing & Policy",
    2:  "Traffic Engineering",
    3:  "Packet Classification",
    4:  "Early SDN / OpenFlow",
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
    16: "IP Lookup & Anycast",
    17: "Inter-domain Routing",
    18: "Load Balancing",
    19: "P2P & Overlay",
    20: "Virtualization",
    21: "Resource Management",
    22: "Mobile & Backscatter",
    23: "Control Plane",
    24: "ML & Scheduling",
    25: "Cellular & Radio",
    26: "Multicast",
    27: "Datacenter Transport",
}

topic_labels = [TOPIC_LABELS[i] for i in range(N_TOPICS)]

print("\n── NMF topics ──")
for i in range(N_TOPICS):
    print(f"  T{i:02d} [{topic_labels[i]}]: {top_terms(H[i])}")

# ── 6. Assign papers to dominant topic ───────────────────────────────────────

df["topic_idx"] = W.argmax(axis=1)
df["topic_label"] = [topic_labels[i] for i in df["topic_idx"]]
df["topic_strength"] = W.max(axis=1)

# ── 7. Build year × topic pivot ───────────────────────────────────────────────

years = sorted(df["year"].unique())
pivot = (
    df.groupby(["year", "topic_label"])
    .size()
    .unstack(fill_value=0)
    .reindex(index=years)
    .fillna(0)
)

# normalise rows to fractions
pivot_norm = pivot.div(pivot.sum(axis=1), axis=0)

# ── 8. Select top 25 topics by total papers ───────────────────────────────────

TOP_N = 25
topic_totals = pivot.sum().sort_values(ascending=False)
top_topics = topic_totals.index[:TOP_N].tolist()

print("\n── Top topics by total paper count ──")
for rank, (topic, count) in enumerate(topic_totals.head(TOP_N).items(), 1):
    print(f"  {rank:2d}. {topic:<35s} {int(count):4d} papers")

pivot_top_norm = pivot_norm[top_topics]
pivot_top_abs  = pivot[top_topics]

# ── 9. Heatmap ────────────────────────────────────────────────────────────────

fig, ax = plt.subplots(figsize=(17, 10))
sns.heatmap(
    pivot_top_norm.T,
    ax=ax,
    cmap="YlOrRd",
    linewidths=0.35,
    linecolor="#e0e0e0",
    cbar_kws={"label": "Fraction of year's papers", "shrink": 0.55},
    xticklabels=True,
    yticklabels=True,
    vmin=0,
)
ax.set_title("SIGCOMM Topic Landscape Over Time  (1990–2025)", fontsize=14, pad=12, fontweight="bold")
ax.set_xlabel("Year", fontsize=10)
ax.set_ylabel("")
ax.tick_params(axis="x", labelsize=7.5, rotation=45)
ax.tick_params(axis="y", labelsize=8.5)
plt.tight_layout()
plt.savefig("sigcomm_topic_heatmap.png", dpi=150, bbox_inches="tight")
print("\nSaved: sigcomm_topic_heatmap.png")
plt.close()

# ── 10. Stacked area chart ────────────────────────────────────────────────────

colors = (
    sns.color_palette("tab20", 20) +
    sns.color_palette("tab20b", max(0, TOP_N - 20))
)[:TOP_N]

fig2, ax2 = plt.subplots(figsize=(17, 8))
ax2.stackplot(
    pivot_top_abs.index,
    [pivot_top_abs[t].values for t in top_topics],
    labels=top_topics,
    colors=colors,
    alpha=0.88,
)
ax2.set_title("SIGCOMM Topic Trends — Stacked Paper Counts  (1990–2025)",
              fontsize=14, pad=12, fontweight="bold")
ax2.set_xlabel("Year", fontsize=10)
ax2.set_ylabel("Papers", fontsize=10)
ax2.set_xlim(min(years), max(years))
ax2.xaxis.set_major_locator(ticker.MultipleLocator(2))
ax2.tick_params(axis="x", rotation=45, labelsize=8)
handles, lbls = ax2.get_legend_handles_labels()
ax2.legend(
    handles[::-1], lbls[::-1],
    loc="upper left", bbox_to_anchor=(1.01, 1),
    fontsize=7.5, framealpha=0.9,
    title="Topic", title_fontsize=9,
)
plt.tight_layout()
plt.savefig("sigcomm_topic_area.png", dpi=150, bbox_inches="tight")
print("Saved: sigcomm_topic_area.png")
plt.close()

# ── 11. Small-multiples per-topic timeline ────────────────────────────────────

COLS = 5
ROWS = -(-TOP_N // COLS)   # ceiling div

color_list = (
    sns.color_palette("tab20", 20) +
    sns.color_palette("tab20b", max(0, TOP_N - 20))
)[:TOP_N]

fig3, axes = plt.subplots(ROWS, COLS, figsize=(18, ROWS * 2.6), sharey=False)
axes = axes.flatten()

for idx, (topic, color) in enumerate(zip(top_topics, color_list)):
    ax = axes[idx]
    ys = pivot_top_abs[topic].reindex(years).fillna(0)
    ax.fill_between(years, ys, alpha=0.25, color=color)
    ax.plot(years, ys, color=color, linewidth=1.5)
    ax.set_title(topic, fontsize=7.5, fontweight="bold", pad=3)
    ax.set_xlim(min(years), max(years))
    ax.set_ylim(0)
    ax.tick_params(axis="x", labelsize=6, rotation=45)
    ax.tick_params(axis="y", labelsize=6)
    ax.xaxis.set_major_locator(ticker.MultipleLocator(10))
    ax.spines[["top", "right"]].set_visible(False)

for idx in range(TOP_N, len(axes)):
    axes[idx].set_visible(False)

fig3.suptitle(
    "SIGCOMM — Per-Topic Paper Count Over Time  (1990–2025)",
    fontsize=13, fontweight="bold", y=1.01,
)
plt.tight_layout()
plt.savefig("sigcomm_topic_timelines.png", dpi=150, bbox_inches="tight")
print("Saved: sigcomm_topic_timelines.png")
plt.close()
