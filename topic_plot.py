"""
Stage 2: Read paper_topics.csv → generate plots + interactive HTML.

Topic priority (first non-empty wins):
  manual_topic  →  agent_topics  →  auto_topics

Each column may contain pipe-separated topic lists (e.g. "TCP and Congestion Control|RDMA").
Papers with multiple topics are counted in each assigned topic independently.

Run after topic_model.py / topic_agent.py (and any manual edits to paper_topics.csv).
"""

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px

warnings.filterwarnings("ignore")

PAPERS_CSV = Path("paper_topics.csv")
TOP_N      = 25

# ── 1. Load & resolve topics ──────────────────────────────────────────────────

if not PAPERS_CSV.exists():
    raise SystemExit(f"ERROR: {PAPERS_CSV} not found — run topic_model.py first.")

raw = pd.read_csv(PAPERS_CSV, dtype=str).fillna("")
raw["year"] = raw["year"].astype(int)
raw["nmf_score"] = raw["nmf_score"].astype(float)

# Handle old single-column names from older CSV files
if "auto_topic" in raw.columns and "auto_topics" not in raw.columns:
    raw = raw.rename(columns={"auto_topic": "auto_topics"})
if "agent_topic" in raw.columns and "agent_topics" not in raw.columns:
    raw = raw.rename(columns={"agent_topic": "agent_topics"})

def resolve_topics(r) -> list[str]:
    """Return list of effective topics. Returns [] for excluded/empty papers."""
    for col in ("manual_topic", "agent_topics", "auto_topics"):
        val = r.get(col, "").strip()
        if not val:
            continue
        if val == "EXCLUDE":
            return []
        topics = [t.strip() for t in val.split("|") if t.strip() and t.strip() != "EXCLUDE"]
        if topics:
            return topics
    return []

raw["topics_list"] = raw.apply(resolve_topics, axis=1)

# Papers with at least one topic (excludes posters / blanks)
df = raw[raw["topics_list"].map(len) > 0].copy()
years = sorted(df["year"].unique())

# Explode so each (paper, topic) pair is one row — used for pivot tables
df_exp = df.explode("topics_list").rename(columns={"topics_list": "topic"})
df_exp = df_exp[df_exp["topic"] != ""]

n_manual  = (raw["manual_topic"].str.strip() != "").sum()
agent_col = "agent_topics" if "agent_topics" in raw.columns else None
n_agent   = (raw[agent_col].str.strip() != "").sum() if agent_col else 0

def _is_excluded(r):
    for col in ("agent_topics", "agent_topic", "manual_topic"):
        if r.get(col, "").strip() == "EXCLUDE":
            return True
    return False

n_exclude   = raw.apply(_is_excluded, axis=1).sum()
n_multitopic = (df["topics_list"].map(len) > 1).sum()
print(f"Loaded {len(df)} papers · {n_exclude} excluded (posters) · "
      f"{n_manual} manual overrides · {n_agent} agent overrides · "
      f"{n_multitopic} multi-topic papers · {df_exp['topic'].nunique()} distinct topics")

# ── 2. Pivot tables ───────────────────────────────────────────────────────────
# Each paper counts once per topic it is assigned to (full counting, not fractional).

pivot = (
    df_exp.groupby(["year", "topic"])
    .size()
    .unstack(fill_value=0)
    .reindex(index=years)
    .fillna(0)
)

# Normalise by unique paper count per year (not by topic-assignment sum)
papers_per_year = df.groupby("year").size().reindex(years).fillna(1)
pivot_norm = pivot.div(papers_per_year, axis=0)

topic_totals = pivot.sum().sort_values(ascending=False)
top_topics   = topic_totals.index[:TOP_N].tolist()   # for static PNGs only
all_topics   = topic_totals.index.tolist()            # all topics for interactive HTML

pivot_top_norm = pivot_norm[top_topics]
pivot_top_abs  = pivot[top_topics]
pivot_all_norm = pivot_norm[all_topics]
pivot_all_abs  = pivot[all_topics]

print(f"\n── All {len(all_topics)} topics ──")
for rank, (t, n) in enumerate(topic_totals.items(), 1):
    manual_n = (df[df["topics_list"].apply(lambda ts: t in ts)]["manual_topic"].str.strip() != "").sum()
    flag = f"  [{manual_n} manual]" if manual_n else ""
    print(f"  {rank:2d}. {t:<40s} {int(n):4d} paper-topic pairs{flag}")

# ── 3. Colour palette ─────────────────────────────────────────────────────────

COLORS = px.colors.qualitative.Dark24 + px.colors.qualitative.Light24
colors = {t: COLORS[i % len(COLORS)] for i, t in enumerate(all_topics)}
mpl_colors = (
    sns.color_palette("tab20", 20) +
    sns.color_palette("tab20b", max(0, TOP_N - 20))
)[:TOP_N]

# ── 4. Static: heatmap ───────────────────────────────────────────────────────

fig, ax = plt.subplots(figsize=(17, 10))
sns.heatmap(
    pivot_top_norm.T,
    ax=ax, cmap="YlOrRd",
    linewidths=0.35, linecolor="#e0e0e0",
    cbar_kws={"label": "Fraction of year's papers", "shrink": 0.55},
    xticklabels=True, yticklabels=True, vmin=0,
)
ax.set_title("SIGCOMM Topic Landscape Over Time  (1990–2025)",
             fontsize=14, pad=12, fontweight="bold")
ax.set_xlabel("Year", fontsize=10)
ax.tick_params(axis="x", labelsize=7.5, rotation=45)
ax.tick_params(axis="y", labelsize=8.5)
plt.tight_layout()
plt.savefig("sigcomm_topic_heatmap.png", dpi=150, bbox_inches="tight")
print("\nSaved: sigcomm_topic_heatmap.png")
plt.close()

# ── 5. Static: stacked area ──────────────────────────────────────────────────

fig2, ax2 = plt.subplots(figsize=(17, 8))
ax2.stackplot(
    pivot_top_abs.index,
    [pivot_top_abs[t].values for t in top_topics],
    labels=top_topics, colors=mpl_colors, alpha=0.88,
)
ax2.set_title("SIGCOMM Topic Trends — Stacked Paper Counts  (1990–2025)",
              fontsize=14, pad=12, fontweight="bold")
ax2.set_xlabel("Year", fontsize=10)
ax2.set_ylabel("Papers", fontsize=10)
ax2.set_xlim(min(years), max(years))
ax2.xaxis.set_major_locator(ticker.MultipleLocator(2))
ax2.tick_params(axis="x", rotation=45, labelsize=8)
handles, lbls = ax2.get_legend_handles_labels()
ax2.legend(handles[::-1], lbls[::-1], loc="upper left",
           bbox_to_anchor=(1.01, 1), fontsize=7.5,
           framealpha=0.9, title="Topic", title_fontsize=9)
plt.tight_layout()
plt.savefig("sigcomm_topic_area.png", dpi=150, bbox_inches="tight")
print("Saved: sigcomm_topic_area.png")
plt.close()

# ── 6. Static: per-topic small multiples ─────────────────────────────────────

COLS = 5
ROWS = -(-TOP_N // COLS)
fig3, axes = plt.subplots(ROWS, COLS, figsize=(18, ROWS * 2.6), sharey=False)
axes = axes.flatten()
for idx, (topic, color) in enumerate(zip(top_topics, mpl_colors)):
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
fig3.suptitle("SIGCOMM — Per-Topic Paper Count  (1990–2025)",
              fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig("sigcomm_topic_timelines.png", dpi=150, bbox_inches="tight")
print("Saved: sigcomm_topic_timelines.png")
plt.close()

# ── 7. Interactive HTML ───────────────────────────────────────────────────────

# Paper title lookup per topic per year (top 5 by nmf_score)
# Uses the original df (not exploded) so each title appears once per topic.
title_lookup = {}
for topic in all_topics:
    title_lookup[topic] = {}
    sub = df[df["topics_list"].apply(lambda ts: topic in ts)]
    for year in years:
        yr_sub = sub[sub["year"] == year].nlargest(5, "nmf_score")
        title_lookup[topic][year] = yr_sub["title"].tolist()

# Plotly: heatmap
hover_text = []
for topic in all_topics:
    row = []
    for year in years:
        frac = float(pivot_all_norm.loc[year, topic]) if year in pivot_all_norm.index else 0
        cnt  = int(pivot_all_abs.loc[year, topic]) if year in pivot_all_abs.index else 0
        row.append(f"<b>{topic}</b><br>Year: {year}<br>Papers: {cnt} ({frac:.1%})")
    hover_text.append(row)

heatmap_height = max(680, len(all_topics) * 22)
fig_heat = go.Figure(go.Heatmap(
    z=pivot_all_norm[all_topics].T.values,
    x=[str(y) for y in years], y=all_topics,
    text=hover_text, hovertemplate="%{text}<extra></extra>",
    colorscale="YlOrRd",
    colorbar=dict(title="Fraction of<br>year's papers", thickness=14, len=0.7),
    zmin=0,
))
fig_heat.update_layout(
    title=dict(text="SIGCOMM Topic Landscape Over Time (1990–2025)", font_size=18, x=0.5),
    xaxis=dict(title="Year", tickangle=45, tickfont_size=11),
    yaxis=dict(autorange="reversed", tickfont_size=11),
    height=heatmap_height, margin=dict(l=220, r=120, t=70, b=80), plot_bgcolor="white",
)

# Plotly: stacked area
totals = pivot.sum(axis=1).reindex(years).fillna(0).values
area_traces = []
for topic in reversed(all_topics):
    ys    = pivot_all_abs[topic].reindex(years).fillna(0).values
    norms = pivot_all_norm[topic].reindex(years).fillna(0).values
    hover = [
        f"<b>{topic}</b><br>Year: {yr}<br>Papers: {int(y)} / {int(tot)} ({n:.1%})"
        for yr, y, n, tot in zip(years, ys, norms, totals)
    ]
    area_traces.append(go.Scatter(
        x=years, y=ys, name=topic, stackgroup="one", mode="lines",
        line=dict(width=0.5, color=colors[topic]), fillcolor=colors[topic],
        text=hover, hovertemplate="%{text}<extra></extra>",
    ))
fig_area = go.Figure(area_traces)
fig_area.update_layout(
    title=dict(text="SIGCOMM Topic Trends — Stacked Paper Counts (1990–2025)", font_size=18, x=0.5),
    xaxis=dict(title="Year", tickangle=45, tickfont_size=11, dtick=2),
    yaxis=dict(title="Number of Papers", tickfont_size=11),
    height=620,
    legend=dict(orientation="v", x=1.01, y=1, xanchor="left",
                font_size=10, bgcolor="rgba(255,255,255,0.85)",
                bordercolor="#ccc", borderwidth=1),
    hovermode="x unified", margin=dict(l=60, r=220, t=70, b=80), plot_bgcolor="white",
)
fig_area.update_xaxes(showgrid=True, gridcolor="#eeeeee")
fig_area.update_yaxes(showgrid=True, gridcolor="#eeeeee")

# Plotly: bar (all topics)
bar_height = max(680, len(all_topics) * 26)
fig_bar = go.Figure(go.Bar(
    x=topic_totals.values[::-1],
    y=topic_totals.index[::-1],
    orientation="h",
    marker_color=[colors[t] for t in topic_totals.index[::-1]],
    text=[f"{int(v)}" for v in topic_totals.values[::-1]],
    textposition="outside",
    hovertemplate="<b>%{y}</b><br>Papers: %{x}<extra></extra>",
))
fig_bar.update_layout(
    title=dict(text="All Topics by Total Paper Count (1990–2025)", font_size=18, x=0.5),
    xaxis=dict(title="Total Papers", tickfont_size=11),
    yaxis=dict(tickfont_size=11),
    height=bar_height, margin=dict(l=220, r=60, t=70, b=60), plot_bgcolor="white",
)
fig_bar.update_xaxes(showgrid=True, gridcolor="#eeeeee")

# Timeline data for JS (all topics)
timeline_data = {}
for topic in all_topics:
    counts = [int(pivot_all_abs.loc[y, topic]) if y in pivot_all_abs.index else 0 for y in years]
    fracs  = [round(float(pivot_all_norm.loc[y, topic]), 4) if y in pivot_all_norm.index else 0.0 for y in years]
    timeline_data[topic] = {
        "years":  [int(y) for y in years],
        "counts": counts, "fracs": fracs,
        "titles": {str(y): title_lookup[topic].get(y, []) for y in years},
        "color":  colors[topic],
        "total":  int(topic_totals[topic]),
    }
timeline_json = json.dumps(timeline_data)

heat_html = fig_heat.to_html(full_html=False, include_plotlyjs=False)
area_html = fig_area.to_html(full_html=False, include_plotlyjs=False)
bar_html  = fig_bar.to_html(full_html=False, include_plotlyjs=False)

# Table rows (all topics)
table_rows = []
for rank, (topic, count) in enumerate(topic_totals.items(), 1):
    manual_n = (df[df["topics_list"].apply(lambda ts: topic in ts)]["manual_topic"].str.strip() != "").sum()
    badge = f' <span class="badge">✎ {manual_n}</span>' if manual_n else ""
    table_rows.append(f"""
      <tr onclick="selectTopic('{topic}')" style="cursor:pointer">
        <td>{rank}</td>
        <td><span class="dot" style="background:{colors[topic]}"></span>{topic}{badge}</td>
        <td>{int(count)}</td>
      </tr>""")
table_html = "".join(table_rows)

topic_options = "\n".join(
    f'<option value="{t}"{" selected" if i == 0 else ""}>{t}</option>'
    for i, t in enumerate(all_topics)
)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SIGCOMM Topic Analysis (1990–2025)</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: #f8f9fa; color: #222; }}
  header {{ background: #1a1a2e; color: #eee; padding: 24px 40px 18px; }}
  header h1 {{ font-size: 1.65rem; font-weight: 700; }}
  header p  {{ margin-top: 6px; font-size: 0.9rem; color: #aab; }}
  nav {{ background: #16213e; display: flex; gap: 2px; padding: 0 40px; }}
  nav a {{ color: #aab; text-decoration: none; padding: 10px 18px; font-size: 0.88rem;
           border-bottom: 3px solid transparent; transition: color .2s, border-color .2s; }}
  nav a:hover, nav a.active {{ color: #fff; border-color: #e94560; }}
  .section {{ display: none; padding: 28px 40px; }}
  .section.active {{ display: block; }}
  .section h2 {{ font-size: 1.1rem; font-weight: 600; margin-bottom: 8px; color: #333; }}
  .desc {{ font-size: 0.87rem; color: #666; margin-bottom: 16px;
           max-width: 820px; line-height: 1.55; }}
  .chart-wrap {{ background: #fff; border-radius: 8px;
                  box-shadow: 0 1px 6px rgba(0,0,0,.10);
                  padding: 16px; margin-bottom: 24px; }}
  /* Timeline */
  .tl-controls {{ display: flex; align-items: center; gap: 16px;
                   margin-bottom: 14px; flex-wrap: wrap; }}
  .tl-controls label {{ font-size: 0.9rem; font-weight: 600; color: #333; }}
  #topicSelect {{ font-size: 0.9rem; padding: 7px 12px;
                  border: 1.5px solid #ccc; border-radius: 6px;
                  background: #fff; min-width: 280px; cursor: pointer; }}
  #topicSelect:focus {{ outline: none; border-color: #e94560; }}
  .view-btns {{ display: flex; gap: 6px; }}
  .view-btn {{ padding: 6px 14px; font-size: 0.82rem;
               border: 1.5px solid #ccc; border-radius: 5px;
               background: #fff; cursor: pointer; transition: all .15s; }}
  .view-btn.active, .view-btn:hover {{ background: #1a1a2e; color: #fff; border-color: #1a1a2e; }}
  #topicMeta {{ background: #f0f2f8; border-radius: 8px;
                padding: 12px 18px; margin-bottom: 14px;
                font-size: 0.86rem; line-height: 1.6; }}
  #topicMeta strong {{ color: #1a1a2e; font-size: 1rem; }}
  /* Table */
  table {{ border-collapse: collapse; width: 100%; font-size: 0.85rem; }}
  th {{ background: #1a1a2e; color: #eee; padding: 9px 12px;
        text-align: left; font-weight: 600; }}
  td {{ padding: 7px 12px; border-bottom: 1px solid #eee; vertical-align: middle; }}
  tr:hover td {{ background: #f4f6fb; }}
  .dot {{ display: inline-block; width: 11px; height: 11px;
          border-radius: 50%; margin-right: 7px; vertical-align: middle; }}
  .badge {{ display: inline-block; background: #e94560; color: #fff;
            font-size: 0.72rem; padding: 1px 6px; border-radius: 10px;
            margin-left: 6px; vertical-align: middle; }}
</style>
</head>
<body>

<header>
  <h1>SIGCOMM Research Topic Analysis — 1990 to 2025</h1>
  <p>{len(df)} papers · {df['year'].nunique()} years · {len(all_topics)} topics
     · {n_manual} manual overrides applied · {n_multitopic} multi-topic papers · Hover charts for detail</p>
</header>

<nav>
  <a href="#" class="active" onclick="show('heatmap',this);return false">Heatmap</a>
  <a href="#" onclick="show('area',this);return false">Stacked Area</a>
  <a href="#" onclick="show('bar',this);return false">Topic Totals</a>
  <a href="#" onclick="show('timeline',this);return false">Topic Timeline ▾</a>
  <a href="#" onclick="show('table',this);return false">Table</a>
</nav>

<div id="heatmap" class="section active">
  <h2>Topic Heatmap</h2>
  <p class="desc">Share of each year's papers that are assigned to each topic.
    Darker = higher share. Papers with multiple topics count once per topic, so shares can exceed 100% in aggregate.
    Hover for exact counts.</p>
  <div class="chart-wrap">{heat_html}</div>
</div>

<div id="area" class="section">
  <h2>Stacked Area</h2>
  <p class="desc">Paper-topic assignment counts stacked by topic. Multi-topic papers count once per assigned topic, so the total may exceed the raw paper count.</p>
  <div class="chart-wrap">{area_html}</div>
</div>

<div id="bar" class="section">
  <h2>Topic Totals</h2>
  <p class="desc">Cumulative paper count per topic across all years.</p>
  <div class="chart-wrap">{bar_html}</div>
</div>

<div id="timeline" class="section">
  <h2>Per-Topic Timeline</h2>
  <p class="desc">Select a topic to explore its year-by-year evolution.
    Hover bars to see paper count, share, and representative titles.</p>
  <div class="tl-controls">
    <label for="topicSelect">Topic:</label>
    <select id="topicSelect" onchange="renderTimeline()">
      {topic_options}
    </select>
    <div class="view-btns">
      <button class="view-btn active" id="btn-count" onclick="setView('count')">Paper Count</button>
      <button class="view-btn" id="btn-frac"  onclick="setView('frac')">Share of Year</button>
    </div>
  </div>
  <div id="topicMeta"></div>
  <div class="chart-wrap">
    <div id="timelineChart" style="height:440px"></div>
  </div>
</div>

<div id="table" class="section">
  <h2>Topic Summary Table</h2>
  <p class="desc">All {len(all_topics)} topics by paper-topic assignment count. Multi-topic papers appear in multiple rows.
    ✎ badge = manual overrides applied. Click a row to jump to its timeline.</p>
  <div class="chart-wrap">
    <table>
      <thead><tr><th>#</th><th>Topic</th><th>Total Papers</th></tr></thead>
      <tbody>{table_html}</tbody>
    </table>
  </div>
</div>

<script>
const DATA = {timeline_json};
let currentView = 'count';

function show(id, link) {{
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  link.classList.add('active');
  if (id === 'timeline') renderTimeline();
}}

function setView(v) {{
  currentView = v;
  document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('btn-' + v).classList.add('active');
  renderTimeline();
}}

function selectTopic(topic) {{
  document.getElementById('topicSelect').value = topic;
  show('timeline', document.querySelectorAll('nav a')[3]);
}}

function renderTimeline() {{
  const topic = document.getElementById('topicSelect').value;
  const d = DATA[topic];
  if (!d) return;

  const yVals = currentView === 'count' ? d.counts : d.fracs;

  const hoverTexts = d.years.map((yr, i) => {{
    const cnt   = d.counts[i];
    const frac  = (d.fracs[i] * 100).toFixed(1);
    const titles = (d.titles[String(yr)] || []);
    const titleStr = titles.length
      ? '<br><br><b>Sample papers:</b><br>• ' + titles.join('<br>• ')
      : '';
    return `<b>${{topic}}</b><br>Year: ${{yr}}<br>Papers: ${{cnt}} (${{frac}}%)${{titleStr}}`;
  }});

  Plotly.react('timelineChart', [
    {{
      x: d.years, y: yVals, type: 'bar',
      marker: {{ color: d.color, opacity: 0.85, line: {{ color: d.color, width: 1 }} }},
      text: hoverTexts, hovertemplate: '%{{text}}<extra></extra>', name: topic,
    }},
    {{
      x: d.years, y: yVals, type: 'scatter',
      mode: 'lines+markers',
      line: {{ color: '#333', width: 1.5, dash: 'dot' }},
      marker: {{ size: 5, color: '#333' }},
      hoverinfo: 'skip', showlegend: false,
    }}
  ], {{
    xaxis: {{ title: 'Year', tickmode: 'linear', dtick: 2, tickangle: -45,
              tickfont: {{ size: 11 }}, showgrid: true, gridcolor: '#eeeeee' }},
    yaxis: {{ title: currentView === 'count' ? 'Papers' : "Share of year's papers",
              tickfont: {{ size: 11 }}, showgrid: true, gridcolor: '#eeeeee',
              tickformat: currentView === 'frac' ? '.1%' : '' }},
    margin: {{ l: 60, r: 30, t: 20, b: 70 }},
    plot_bgcolor: 'white', showlegend: false, hovermode: 'closest',
  }}, {{responsive: true}});

  document.getElementById('topicMeta').innerHTML =
    `<strong>${{topic}}</strong> &nbsp;|&nbsp; ${{d.total}} papers total (1990–2025)`;
}}
</script>
</body>
</html>
"""

out = Path("sigcomm_topics.html")
out.write_text(html)
print(f"Saved: {out}  ({out.stat().st_size // 1024} KB)")
