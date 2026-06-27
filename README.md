# SIGCOMM Topic Analysis (1990–2025)

Scrapes SIGCOMM paper metadata from DBLP, clusters titles into research topics using NMF, and produces an interactive timeline visualization.

---

## End-to-End Flow

```
scraper.py  →  sigcomm_data/<year>.json  →  topic_model.py  →  paper_topics.csv
                                                                       ↓
                                                              (manual editing)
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

Output: `sigcomm_data/1990.json` … `sigcomm_data/2025.json`

---

### `topic_model.py` — NMF topic modelling → editable CSV

Runs TF-IDF + Non-negative Matrix Factorization (28 latent topics) on paper titles, applies explicit merge rules to consolidate related topics (e.g. SDN variants), and writes every paper with its assigned topic to a CSV.

```bash
python topic_model.py
```

Output: `paper_topics.csv` with columns:

| Column | Description |
|---|---|
| `year` | Publication year |
| `title` | Paper title |
| `auto_topic` | Topic assigned by the model |
| `nmf_score` | Model confidence score |
| `manual_topic` | **Your override** — leave blank to accept `auto_topic` |

**Topic merge rules** live in `TOPIC_MERGES` at the top of the script — edit there to combine or rename topics without re-running NMF.

**Keyword-based splits** (e.g. separating "ML for Networking" from "Job Scheduling" within a mixed NMF cluster) are in `ML_KEYWORDS` / `SCHED_KEYWORDS`.

Re-running `topic_model.py` after editing `paper_topics.csv` preserves your `manual_topic` overrides.

---

### `topic_plot.py` — Generate plots and interactive webpage

Reads `paper_topics.csv`, uses `manual_topic` where filled in (falling back to `auto_topic`), and produces all outputs.

```bash
python topic_plot.py
```

Outputs:

| File | Description |
|---|---|
| `sigcomm_topics.html` | Interactive webpage (self-contained, ~500 KB) |
| `sigcomm_topic_heatmap.png` | Topic fraction heatmap over time |
| `sigcomm_topic_area.png` | Stacked area chart of paper counts |
| `sigcomm_topic_timelines.png` | Small-multiples grid, one panel per topic |

---

## Interactive Webpage (`sigcomm_topics.html`)

Open in any browser — no server needed.

| Tab | What it shows |
|---|---|
| **Heatmap** | Fraction of each year's papers per topic; hover for counts |
| **Stacked Area** | Absolute counts stacked; shows total growth + topic mix |
| **Topic Totals** | Bar chart ranked by cumulative paper count |
| **Topic Timeline** | Dropdown to select a topic → bar+line chart of its evolution; hover shows sample paper titles |
| **Table** | Ranked list; click a row to jump to that topic's timeline |

---

## Manual Topic Override Workflow

1. Run `python topic_model.py` to generate `paper_topics.csv`
2. Open `paper_topics.csv` in Excel / Numbers / any editor
3. Filter to papers you want to reclassify
4. Type the correct topic name in the `manual_topic` column and save
5. Run `python topic_plot.py` to regenerate all plots with your corrections
6. Repeat as needed — re-running `topic_model.py` will not overwrite your overrides

---

## Requirements

```bash
pip install scikit-learn numpy pandas matplotlib seaborn plotly
```

Python 3.10+. No API key required (DBLP is free).

---

## Data

`sigcomm_data/` contains one JSON file per year scraped from the [DBLP API](https://dblp.org/faq/How+to+use+the+dblp+search+API.html). 2012 has no data due to a DBLP API error for that year's index.
