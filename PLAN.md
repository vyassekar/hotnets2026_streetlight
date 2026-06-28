# SIGCOMM Topic Analysis — Pipeline Plan

## Overview

Two-stage pipeline: **topic_model.py** (model + CSV) → **topic_plot.py** (plots + HTML).
The CSV is the hand-off point where manual corrections can be inserted between the two stages.

---

## Stage 1 — topic_model.py

### 1. Data loading
- Source: `sigcomm_data/*.json` — one file per year, named `<year>.json`
- Each file is a JSON list of paper objects; only the `title` field is used
- Years currently covered: **1990–2025** (35 years, 1 642 papers)

### 2. Text preprocessing
- Lowercase + strip all non-alpha characters (regex `[^a-z\s]` → space)
- sklearn TF-IDF with:
  - `ngram_range = (1, 2)` — unigrams and bigrams
  - `min_df = 3` — term must appear in ≥ 3 papers
  - `max_df = 0.80` — term must appear in < 80 % of papers
  - `stop_words = "english"` — sklearn built-in list
- After vectorisation, zero out any column whose term contains a word in `EXTRA_STOPS`

**`EXTRA_STOPS` rationale** — removes two classes of noise:
| Class | Examples |
|---|---|
| Venue / meta words | sigcomm, acm, proceedings, poster, demo, august |
| Overly generic networking words | network, protocol, system, architecture, measurement, performance, design |

> **Edit point:** add or remove words from `EXTRA_STOPS` in `topic_model.py` to tune what the model sees.

### 3. NMF topic model
- Algorithm: **Non-negative Matrix Factorization** (sklearn)
- `N_TOPICS = 28`, `random_state = 42` (deterministic), `max_iter = 600`
- Outputs:
  - **W** — paper × topic weight matrix (1 642 × 28)
  - **H** — topic × term weight matrix (28 × vocab)
- Each paper is assigned its **dominant topic** (`argmax` of its W row)
- The NMF score (`max` of W row) is saved as `nmf_score` — a proxy for how confidently the paper belongs to its topic

> **Edit point:** change `N_TOPICS` to get coarser or finer topic granularity. Re-run and re-verify `RAW_LABELS` against printed top terms, since indices will shift.

### 4. Raw topic labels (`RAW_LABELS`)
Manual strings verified against the top-6 TF-IDF terms printed at runtime.
With `random_state=42` these indices are stable across runs on the same data.

| Index | Label |
|---|---|
| 0 | Congestion Control |
| 1 | Routing & Policy |
| 2 | Traffic Engineering |
| 3 | Packet Classification |
| 4 | SDN / OpenFlow (early) |
| 5 | Software-Defined Networking |
| 6 | Low-Latency Transport |
| 7 | Video Streaming |
| 8 | Cloud & RDMA |
| 9 | TCP & Multipath |
| 10 | Wireless & Interference |
| 11 | Programmable Switches |
| 12 | Wide-Area Networks |
| 13 | SDN Programming |
| 14 | BGP & Security |
| 15 | CDN & Web |
| 16 | IP Lookup |
| 17 | Inter-domain Routing |
| 18 | Load Balancing |
| 19 | P2P & Overlay |
| 20 | Network Virtualization |
| 21 | Resource Management |
| 22 | Mobile & Backscatter |
| 23 | Control Plane |
| 24 | ML & Scheduling (mixed) |
| 25 | Cellular & Radio |
| 26 | Multicast |
| 27 | Datacenter Transport |

> **Edit point:** change the string for any index in `RAW_LABELS` to rename that topic everywhere downstream.

### 5. Topic merging (`TOPIC_MERGES`)
A dict that collapses multiple raw NMF topics into a single final label.

Current merges:
- `SDN / OpenFlow (early)` → `Software-Defined Networking`
- `SDN Programming` → `Software-Defined Networking`

Special case — `ML & Scheduling (mixed)` is split by keyword heuristic:
- If title words intersect `ML_KEYWORDS` → `ML for Networking`
- If title words intersect `SCHED_KEYWORDS` → `Job Scheduling`
- Default (neither set matches) → `ML for Networking`

> **Edit point:** add entries to `TOPIC_MERGES` to merge more topics, or remove entries to keep them separate. Adjust `ML_KEYWORDS` / `SCHED_KEYWORDS` sets to re-tune the split heuristic.

### 6. Output — paper_topics.csv
Columns: `year`, `title`, `auto_topic`, `nmf_score`, `manual_topic`

- `auto_topic` — fully automatic label after merges
- `nmf_score` — confidence score (higher = cleaner assignment)
- `manual_topic` — **leave blank** to accept auto, or write any string to override

Re-running `topic_model.py` preserves any existing `manual_topic` entries.

---

## Stage 2 — topic_plot.py

Reads `paper_topics.csv`. For each row, uses `manual_topic` if non-empty, else `auto_topic`.

### 7. Topic selection
Ranks all final topics by total paper count; takes top `TOP_N = 25` for all charts.

### 8. Pivot tables
- **pivot** — `year × topic` absolute paper counts
- **pivot_norm** — row-normalised to fractions (each year sums to 1.0)

### 9. Outputs

| File | Type | What it shows |
|---|---|---|
| `sigcomm_topic_heatmap.png` | Static PNG | Fraction of each year's papers per topic (seaborn heatmap) |
| `sigcomm_topic_area.png` | Static PNG | Stacked absolute paper counts over time |
| `sigcomm_topic_timelines.png` | Static PNG | 5×5 small-multiples, one panel per topic |
| `sigcomm_topics.html` | Interactive | Plotly: heatmap + stacked area + bar + per-topic timeline with paper titles on hover |

The interactive HTML embeds Plotly from CDN and the full timeline data as a JSON blob.

> **Edit point:** change `TOP_N` in `topic_plot.py` to show more or fewer topics in all charts.

---

## How to re-run after edits

```
# After editing EXTRA_STOPS, N_TOPICS, RAW_LABELS, or TOPIC_MERGES:
python topic_model.py        # regenerates paper_topics.csv

# After editing manual_topic in paper_topics.csv:
python topic_plot.py         # regenerates all plots and HTML
```

---

## Key parameters to tune

| Parameter | File | Default | Effect |
|---|---|---|---|
| `N_TOPICS` | topic_model.py | 28 | More topics = finer granularity, but requires re-labelling `RAW_LABELS` |
| `EXTRA_STOPS` | topic_model.py | ~50 words | Wider set → cleaner topics, but risks losing signal |
| `min_df` | topic_model.py | 3 | Lower = more rare terms visible to model |
| `max_df` | topic_model.py | 0.80 | Lower = filter more common terms |
| `TOPIC_MERGES` | topic_model.py | 2 merges | Add pairs to consolidate related NMF topics |
| `TOP_N` | topic_plot.py | 25 | Topics shown in all charts |
| `manual_topic` | paper_topics.csv | (blank) | Per-paper override; survives re-runs of topic_model.py |
