# SIGCOMM Topic Analysis — Codebase Guide

## What this project does

Scrapes SIGCOMM paper titles (1990–2025) and produces topic-trend plots showing how networking research has evolved over 35 years. Three stages:

1. **topic_model.py** — NMF topic modelling → `paper_topics.csv`
2. **topic_agent.py** — LLM re-classification guided by `RULES.md` → adds/updates `agent_topics` column
3. **topic_plot.py** — reads CSV → static PNGs + interactive `sigcomm_topics.html`

## Data

- **`sigcomm_data/*.json`** — one file per year, e.g. `2024.json`. Each is a JSON list of paper dicts; only the `title` field is used.
- **`paper_topics.csv`** — the hand-off file between stages. Edit `manual_topic` here to override classifications without re-running the model.
- **`RULES.md`** — rules loaded at runtime by `topic_agent.py`: valid topic list, temporal constraints, keyword inference rules, anti-pattern rules.
- **`topic_config.yaml`** — NMF parameters, raw topic labels, and merge rules. Edit here instead of the script.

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
Set `manual_topic = EXCLUDE` to suppress posters, proceedings metadata rows, or off-topic entries.

## How to run

```bash
# Full pipeline from scratch:
python topic_model.py        # generates paper_topics.csv
python topic_agent.py        # LLM re-classification for low-confidence papers
python topic_plot.py         # generates PNGs + sigcomm_topics.html

# Pipeline wrapper (model → agent → plot):
python run_pipeline.py
python run_pipeline.py --all  # re-classify every paper through the agent

# After editing manual_topic in paper_topics.csv only:
python topic_plot.py

# Agent dry-run (no API calls):
python topic_agent.py --dry-run

# Re-classify every paper through the agent:
python topic_agent.py --all
```

## Key parameters to tune

| Parameter | File | Default | What it controls |
|---|---|---|---|
| `n_topics` | topic_config.yaml | 28 | NMF topic count; changing requires re-labelling raw_labels |
| `multi_topic_threshold` | topic_config.yaml | 0.03 | Minimum absolute NMF score for a secondary/tertiary topic |
| `multi_topic_relative` | topic_config.yaml | 0.25 | Secondary score must be ≥ this fraction of the primary score |
| `max_topics` | topic_config.yaml | 3 | Maximum topics per paper from NMF |
| `topic_merges` | topic_config.yaml | 14 entries | Map raw NMF labels → consolidated topic names |
| `CONFIDENCE_THRESHOLD` | topic_agent.py | 0.05 | NMF score below this triggers agent review |
| `TOP_N` | topic_plot.py | 25 | Topics shown in heatmap and bar chart |

## NMF raw topic labels (stable with random_state=42)

T00 Congestion Control · T01 Routing & Policy → Routing, BGP, and Routing Security · T02 Traffic Engineering · T03 Packet Classification → Packet Classification and Processing · T04 SDN/OpenFlow (early) → Software-Defined Networking · T05 Software-Defined Networking · T06 Low-Latency Transport · T07 Video Streaming · T08 Cloud & RDMA · T09 TCP & Multipath · T10 Wireless & Interference → Mobile, Wireless, and Cellular · T11 Programmable Switches · T12 Wide-Area Networks → Miscellaneous · T13 SDN Programming → Software-Defined Networking · T14 BGP & Security → Routing, BGP, and Routing Security · T15 CDN & Web · T16 IP Lookup → Packet Classification and Processing · T17 Inter-domain Routing → Routing, BGP, and Routing Security · T18 Load Balancing · T19 P2P & Overlay · T20 Network Virtualization · T21 Resource Management → Miscellaneous · T22 Mobile & Backscatter → Mobile, Wireless, and Cellular · T23 Control Plane → Miscellaneous · T24 ML & Scheduling (mixed) [split by keyword heuristic] · T25 Cellular & Radio → Mobile, Wireless, and Cellular · T26 Multicast → Multicast and Anycast · T27 Datacenter Transport

## Valid topics (from RULES.md)

Active Networks, ATM Networks, Link and Physical Layer, Optical Networks, Measurement & Troubleshooting, Routing, BGP, and Routing Security, Software-Defined Networking, Video Streaming, RDMA, TCP and Congestion Control, Programmable Switches, CDN & Web, Packet Classification and Processing, Sketches, Security & Privacy, P2P & Overlay, Network Virtualization, Mobile, Wireless, and Cellular, AI/ML for Networking, Networking for AI/ML, Multicast and Anycast, Datacenter Networking, Network Architecture, Satellite Networks, Quantum Networks, Testing & Verification, Miscellaneous

## Adding or changing topics

1. Add the new topic name to the valid topics list in `RULES.md`.
2. Add keyword inference rules and anti-pattern rules in `RULES.md`.
3. Add temporal constraints if appropriate (e.g. topic X not before year Y).
4. Edit `topic_merges` in `topic_config.yaml` if an NMF raw topic should map to the new name.
5. Set `manual_topic` overrides in `paper_topics.csv` for the seed papers you know belong there.
6. Re-run `topic_agent.py --all`, then `topic_plot.py`.

## RULES.md structure

`RULES.md` is the agent's instruction document. It contains:

- **Valid Topics** — the only labels the agent may assign
- **Exclusions** — poster papers and proceedings metadata → `EXCLUDE`
- **Temporal Constraints** — topics with year floors (SDN ≥ 2008, Programmable Switches ≥ 2014, Datacenter Networking ≥ 2008, RDMA ≥ 2010)
- **Keyword-Based Inference Rules** — when a title keyword forces a specific topic
- **Anti-Pattern Rules** — "NOT X" sections documenting common misclassifications and correct alternatives; these are learned from iterative audits and prevent recurrence
- **Semantic Rules** — general guidance on topic boundaries and multi-topic assignment

Key anti-patterns codified:
- Service chaining / NFV papers that use TCP → `Network Virtualization`, not TCP
- ABR video papers built on HTTP → `Video Streaming`, not TCP
- Protocol conformance testing → `Testing & Verification`, not the tested protocol's topic
- Wireless MAC-layer papers → `Mobile, Wireless, and Cellular`, not TCP
- Video analytics / inference pipelines → `AI/ML for Networking`, not Video Streaming
- Internet architecture / future internet papers → `Network Architecture`, not Routing or Miscellaneous
- Emulation testbeds (Mininet, VINI) → `Miscellaneous`, not Testing & Verification
- ICN/NDN: forwarding → Packet Classification, caching → CDN & Web, transport → TCP, architecture → Network Architecture or Miscellaneous

## Multi-topic design notes

- The NMF assigns up to 3 topics per paper when secondary topics score above both `multi_topic_threshold` (absolute) and `multi_topic_relative × primary_score`.
- The agent can also return 1–3 topics per paper; instructions in `SYSTEM_PROMPT_TEMPLATE` say to only add secondary topics when they are *central* to the paper's contribution.
- In `topic_plot.py`, each paper contributes 1 to each of its assigned topics (full counting, not fractional). The heatmap y-axis shows "share of year's papers that touch this topic" (can exceed 100% in aggregate when summed).
