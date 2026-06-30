# SIGCOMM Topic Analysis — Codebase Guide

## What this project does

Scrapes SIGCOMM paper titles (1990–2025) and produces topic-trend plots showing how networking research has evolved over 35 years. Three stages:

1. **topic_model.py** — NMF topic modelling → `paper_topics.csv`
2. **topic_agent.py** — LLM re-classification for low-confidence / rule-violating papers → adds `agent_topics` column
3. **topic_plot.py** — reads CSV → static PNGs + interactive `sigcomm_topics.html`

## Data

- **`sigcomm_data/*.json`** — one file per year, e.g. `2024.json`. Each is a JSON list of paper dicts; only the `title` field is used.
- **`paper_topics.csv`** — the hand-off file between stages. Edit `manual_topic` here to override classifications without re-running the model.
- **`RULES.md`** — rules loaded at runtime by `topic_agent.py`: valid topic list, temporal constraints, keyword inference rules.

## paper_topics.csv schema

| Column | Description |
|---|---|
| `year` | Publication year |
| `title` | Paper title |
| `auto_topics` | Pipe-separated NMF topics, up to 3 (e.g. `"TCP and Congestion Control\|RDMA"`) |
| `nmf_score` | NMF confidence score for the primary topic (0–1) |
| `manual_topic` | Manual override; pipe-separated for multiple topics; blank = use auto/agent |
| `agent_topics` | Pipe-separated topics from the LLM agent; blank if not yet run |

**Topic priority (first non-empty wins):** `manual_topic` → `agent_topics` → `auto_topics`

Papers with multiple topics count independently in each assigned topic's charts.

## How to run

```bash
# Full pipeline from scratch:
python topic_model.py        # generates paper_topics.csv
python topic_agent.py        # optional: LLM re-classification for low-confidence papers
python topic_plot.py         # generates PNGs + sigcomm_topics.html

# After editing manual_topic in paper_topics.csv:
python topic_plot.py

# Agent dry-run (no API calls):
python topic_agent.py --dry-run

# Re-classify every paper through the agent (not just low-confidence):
python topic_agent.py --all
```

## Key parameters to tune

| Parameter | File | Default | What it controls |
|---|---|---|---|
| `N_TOPICS` | topic_model.py | 28 | NMF topic count; changing this requires re-labelling `RAW_LABELS` |
| `MULTI_TOPIC_THRESHOLD` | topic_model.py | 0.03 | Minimum absolute NMF score for a secondary/tertiary topic |
| `MULTI_TOPIC_RELATIVE` | topic_model.py | 0.25 | Secondary score must be ≥ this fraction of the primary score |
| `MAX_TOPICS` | topic_model.py | 3 | Maximum topics per paper from NMF |
| `EXTRA_STOPS` | topic_model.py | ~50 words | Generic words zeroed out after TF-IDF |
| `TOPIC_MERGES` | topic_model.py | 2 merges | Map raw NMF labels → consolidated topic names |
| `CONFIDENCE_THRESHOLD` | topic_agent.py | 0.05 | NMF score below this triggers agent review |
| `TOP_N` | topic_plot.py | 25 | Topics shown in all charts |

## NMF raw topic labels (stable with random_state=42)

T00 Congestion Control · T01 Routing & Policy · T02 Traffic Engineering · T03 Packet Classification · T04 SDN/OpenFlow (early) → SDN · T05 Software-Defined Networking · T06 Low-Latency Transport · T07 Video Streaming · T08 Cloud & RDMA · T09 TCP & Multipath · T10 Wireless & Interference · T11 Programmable Switches · T12 Wide-Area Networks · T13 SDN Programming → SDN · T14 BGP & Security · T15 CDN & Web · T16 IP Lookup · T17 Inter-domain Routing · T18 Load Balancing · T19 P2P & Overlay · T20 Network Virtualization · T21 Resource Management · T22 Mobile & Backscatter · T23 Control Plane · T24 ML & Scheduling (mixed) [split by keyword heuristic] · T25 Cellular & Radio · T26 Multicast · T27 Datacenter Transport

## Valid topics (from RULES.md)

Active Networks, Optical Networks, Measurement & Troubleshooting, Routing & Traffic Engineering, Software-Defined Networking, Video Streaming, RDMA, TCP and Congestion Control, Wireless & Interference, Programmable Switches, Wide-Area Networks, BGP and Inter-domain Routing, CDN & Web, IP Lookup / Packet Classification / Packet Processing, Sketches, Security & Privacy, P2P & Overlay, Network Virtualization, Mobile and Cellular, AI/ML for Networking, Networking for AI/ML, Multicast, Datacenter Networking, Miscellaneous

Note: the NMF model uses slightly different internal label names (e.g. "Cloud & RDMA" vs. "RDMA"). The agent maps to the RULES.md valid topics list.

## Adding or changing topics

1. Edit `TOPIC_MERGES` in `topic_model.py` to consolidate NMF topics.
2. Edit `RAW_LABELS` to rename a raw NMF topic.
3. Add keyword rules or temporal constraints in `RULES.md`.
4. Re-run `topic_model.py`, then optionally `topic_agent.py`, then `topic_plot.py`.

## Multi-topic design notes

- The NMF assigns up to 3 topics per paper when secondary topics score above both `MULTI_TOPIC_THRESHOLD` (absolute) and `MULTI_TOPIC_RELATIVE × primary_score`.
- The agent can also return 1–3 topics per paper; instructions in `SYSTEM_PROMPT_TEMPLATE` say to only add secondary topics when they are *central* to the paper's contribution.
- In `topic_plot.py`, each paper contributes 1 to each of its assigned topics (full counting, not fractional). The heatmap y-axis shows "share of year's papers that touch this topic" (can exceed 100% in aggregate when summed).
- The stacked area chart y-axis counts paper-topic assignment pairs, not unique papers.
