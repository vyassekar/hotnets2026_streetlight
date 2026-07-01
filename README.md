# SIGCOMM Topic Analysis (1990–2025)

Scrapes SIGCOMM paper metadata from DBLP, clusters titles into research topics using NMF, refines classifications with an LLM agent, and produces an interactive timeline visualization.

---

## End-to-End Flow

```
scraper.py  →  sigcomm_data/<year>.json
                        ↓
               topic_model.py  (NMF + topic_config.yaml)
                        ↓
               paper_topics.csv  ←──  manual_topic edits
                        ↓
               topic_agent.py  (LLM, guided by RULES.md)
                        ↓
               topic_plot.py
                        ↓
         sigcomm_topics.html  +  *.png
```

---

## Scripts

### `scraper.py` — Fetch paper metadata from DBLP

Fetches paper titles, authors, DOIs for SIGCOMM 1990–2025 from the DBLP API.

- Saves one JSON file per year to `sigcomm_data/<year>.json`
- Skips years already cached locally
- Sleeps 30 s between requests to avoid rate-limiting

```bash
python scraper.py
```

---

### `topic_model.py` — NMF topic modelling → editable CSV

Runs TF-IDF + Non-negative Matrix Factorization (28 latent topics) on paper titles. Parameters, topic labels, and merge rules all live in `topic_config.yaml` — edit there without touching the script.

```bash
python topic_model.py
```

Output: `paper_topics.csv`

| Column | Description |
|---|---|
| `year` | Publication year |
| `title` | Paper title |
| `auto_topics` | Pipe-separated NMF topics, up to 3 (e.g. `TCP and Congestion Control\|RDMA`) |
| `nmf_score` | Model confidence score for the primary topic (0–1) |
| `manual_topic` | Your override — pipe-separated; blank = defer to agent or NMF |
| `agent_topics` | Pipe-separated topics assigned by the LLM agent |

**Topic priority (first non-empty wins):** `manual_topic` → `agent_topics` → `auto_topics`

Re-running `topic_model.py` preserves existing `manual_topic` and `agent_topics` values.

---

### `topic_agent.py` — LLM re-classification

Sends papers to Claude for reclassification. By default only runs on low-confidence or rule-violating papers; `--all` processes every paper.

```bash
python topic_agent.py             # low-confidence papers only
python topic_agent.py --all       # every paper
python topic_agent.py --dry-run   # preview without API calls
```

Classification rules live in `RULES.md`: valid topic list, temporal constraints (e.g. SDN ≥ 2008), keyword inference rules, and anti-pattern rules (e.g. "NFV papers using TCP are not TCP and Congestion Control"). Edit `RULES.md` to teach the agent new rules — no code changes needed.

---

### `topic_plot.py` — Generate plots and interactive webpage

```bash
python topic_plot.py
```

Outputs:

| File | Description |
|---|---|
| `sigcomm_topics.html` | Interactive webpage (self-contained, ~260 KB) |
| `sigcomm_topic_heatmap.png` | Topic fraction heatmap over time |
| `sigcomm_topic_area.png` | Stacked area chart of paper counts |
| `sigcomm_topic_timelines.png` | Small-multiples grid, one panel per topic |

---

### `run_pipeline.py` — Full pipeline wrapper

```bash
python run_pipeline.py        # model → agent → plot (skips unchanged papers)
python run_pipeline.py --all  # model → agent --all → plot
```

Snapshots `paper_topics.csv` before and after the agent run for easy diffing.

---

## Interactive Webpage (`sigcomm_topics.html`)

Open in any browser — no server needed.

| Tab | What it shows |
|---|---|
| **Heatmap** | Fraction of each year's papers per topic; hover for counts |
| **Topic Totals** | Bar chart ranked by cumulative paper count (1990–2025) |
| **Topic Timeline** | Dropdown → bar+line chart of a topic's evolution; hover shows sample titles |

---

## Manual Override Workflow

1. Open `paper_topics.csv` in any spreadsheet or editor
2. Set `manual_topic` for the papers you want to correct (pipe-separate multiple topics, e.g. `Network Virtualization|Security & Privacy`)
3. Run `python topic_plot.py` to regenerate all outputs
4. If the same misclassification recurs across many papers, add a rule to `RULES.md` and re-run `topic_agent.py --all`

**Tip:** Set `manual_topic = EXCLUDE` to suppress poster papers, proceedings metadata rows, or off-topic entries from all charts.

---

## Configuration (`topic_config.yaml`)

All NMF parameters, raw topic labels, and merge rules are in `topic_config.yaml`:

| Key | Default | What it controls |
|---|---|---|
| `n_topics` | 28 | NMF topic count |
| `multi_topic_threshold` | 0.03 | Minimum absolute NMF score for a secondary/tertiary topic |
| `multi_topic_relative` | 0.25 | Secondary score must be ≥ this fraction of the primary score |
| `max_topics` | 3 | Maximum topics per paper from NMF |
| `topic_merges` | 14 entries | Map raw NMF label → canonical topic name |

---

## Current Topics (27)

Active Networks · ATM Networks · Link and Physical Layer · Optical Networks · Measurement & Troubleshooting · Routing, BGP, and Routing Security · Software-Defined Networking · Video Streaming · RDMA · TCP and Congestion Control · Programmable Switches · CDN & Web · Packet Classification and Processing · Sketches · Security & Privacy · P2P & Overlay · Network Virtualization · Mobile, Wireless, and Cellular · AI/ML for Networking · Networking for AI/ML · Multicast and Anycast · Datacenter Networking · Network Architecture · Satellite Networks · Quantum Networks · Testing & Verification · Miscellaneous

---

## Requirements

```bash
pip install scikit-learn numpy pandas matplotlib seaborn plotly anthropic pyyaml
```

Python 3.10+. An Anthropic API key is required for `topic_agent.py` (set `ANTHROPIC_API_KEY` in your environment). DBLP scraping is free.

---

## Data

`sigcomm_data/` contains one JSON file per year scraped from the [DBLP API](https://dblp.org/faq/How+to+use+the+dblp+search+API.html). 2012 has no data due to a DBLP gap for that year's proceedings.
