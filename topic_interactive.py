"""
Generate interactive HTML with:
  Tab 1 — Heatmap
  Tab 2 — Stacked area
  Tab 3 — Topic totals bar
  Tab 4 — Per-topic timeline selector
  Tab 5 — Summary table
"""

import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF

warnings.filterwarnings("ignore")

# ── Load data ─────────────────────────────────────────────────────────────────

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
print(f"Loaded {len(df)} papers")

# ── TF-IDF ────────────────────────────────────────────────────────────────────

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

# ── NMF ───────────────────────────────────────────────────────────────────────

N_TOPICS = 28
nmf = NMF(n_components=N_TOPICS, random_state=42, max_iter=600)
W = nmf.fit_transform(tfidf_matrix)
H = nmf.components_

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

def top_terms(topic_vec, n=6):
    return ", ".join(feature_names[topic_vec.argsort()[::-1][:n]])

topic_labels = [TOPIC_LABELS[i] for i in range(N_TOPICS)]
topic_top_terms = [top_terms(H[i]) for i in range(N_TOPICS)]

df["topic_idx"] = W.argmax(axis=1)
df["topic_label"] = [topic_labels[i] for i in df["topic_idx"]]
df["topic_strength"] = W.max(axis=1)

# ── Pivot tables ──────────────────────────────────────────────────────────────

years = sorted(df["year"].unique())
pivot = (
    df.groupby(["year", "topic_label"])
    .size()
    .unstack(fill_value=0)
    .reindex(index=years)
    .fillna(0)
)
pivot_norm = pivot.div(pivot.sum(axis=1), axis=0)

TOP_N = 25
topic_totals = pivot.sum().sort_values(ascending=False)
top_topics = topic_totals.index[:TOP_N].tolist()

pivot_top_norm = pivot_norm[top_topics]
pivot_top_abs  = pivot[top_topics]

label_to_terms = {topic_labels[i]: topic_top_terms[i] for i in range(N_TOPICS)}

# ── Build per-topic-per-year paper title lookup (top 5 titles by strength) ───

title_lookup = {}   # topic -> year -> [title, ...]
for topic in top_topics:
    title_lookup[topic] = {}
    sub = df[df["topic_label"] == topic]
    for year in years:
        yr_sub = sub[sub["year"] == year].nlargest(5, "topic_strength")
        title_lookup[topic][year] = yr_sub["title"].tolist()

# ── Colour palette ────────────────────────────────────────────────────────────

COLORS = px.colors.qualitative.Dark24 + px.colors.qualitative.Light24
colors = {t: COLORS[i % len(COLORS)] for i, t in enumerate(top_topics)}

# ── Chart 1: Heatmap ──────────────────────────────────────────────────────────

hover_abs = pivot[top_topics].reindex(index=years).fillna(0)
hover_text = []
for topic in top_topics:
    row = []
    for year in years:
        frac = pivot_top_norm.loc[year, topic] if year in pivot_top_norm.index else 0
        cnt  = int(hover_abs.loc[year, topic]) if year in hover_abs.index else 0
        terms = label_to_terms.get(topic, "")
        row.append(f"<b>{topic}</b><br>Year: {year}<br>Papers: {cnt} ({frac:.1%})<br><i>{terms}</i>")
    hover_text.append(row)

fig_heat = go.Figure(go.Heatmap(
    z=pivot_top_norm[top_topics].T.values,
    x=[str(y) for y in years],
    y=top_topics,
    text=hover_text,
    hovertemplate="%{text}<extra></extra>",
    colorscale="YlOrRd",
    colorbar=dict(title="Fraction of<br>year's papers", thickness=14, len=0.7),
    zmin=0,
))
fig_heat.update_layout(
    title=dict(text="SIGCOMM Topic Landscape Over Time (1990–2025)", font_size=18, x=0.5),
    xaxis=dict(title="Year", tickangle=45, tickfont_size=11),
    yaxis=dict(autorange="reversed", tickfont_size=11),
    height=680,
    margin=dict(l=200, r=120, t=70, b=80),
    plot_bgcolor="white",
)

# ── Chart 2: Stacked area ─────────────────────────────────────────────────────

area_traces = []
totals = pivot.sum(axis=1).reindex(years).fillna(0).values
for topic in reversed(top_topics):
    ys    = pivot_top_abs[topic].reindex(years).fillna(0).values
    norms = pivot_top_norm[topic].reindex(years).fillna(0).values
    hover = [
        f"<b>{topic}</b><br>Year: {yr}<br>Papers: {int(y)} / {int(tot)} ({n:.1%})<br><i>{label_to_terms.get(topic,'')}</i>"
        for yr, y, n, tot in zip(years, ys, norms, totals)
    ]
    area_traces.append(go.Scatter(
        x=years, y=ys, name=topic, stackgroup="one", mode="lines",
        line=dict(width=0.5, color=colors[topic]),
        fillcolor=colors[topic],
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
    hovermode="x unified",
    margin=dict(l=60, r=220, t=70, b=80),
    plot_bgcolor="white",
)
fig_area.update_xaxes(showgrid=True, gridcolor="#eeeeee")
fig_area.update_yaxes(showgrid=True, gridcolor="#eeeeee")

# ── Chart 3: Bar ──────────────────────────────────────────────────────────────

fig_bar = go.Figure(go.Bar(
    x=topic_totals.head(TOP_N).values[::-1],
    y=topic_totals.head(TOP_N).index[::-1],
    orientation="h",
    marker_color=[colors[t] for t in topic_totals.head(TOP_N).index[::-1]],
    text=[f"{int(v)}" for v in topic_totals.head(TOP_N).values[::-1]],
    textposition="outside",
    hovertemplate="<b>%{y}</b><br>Papers: %{x}<extra></extra>",
))
fig_bar.update_layout(
    title=dict(text="Top 25 Topics by Total Paper Count (1990–2025)", font_size=18, x=0.5),
    xaxis=dict(title="Total Papers", tickfont_size=11),
    yaxis=dict(tickfont_size=11),
    height=680,
    margin=dict(l=200, r=60, t=70, b=60),
    plot_bgcolor="white",
)
fig_bar.update_xaxes(showgrid=True, gridcolor="#eeeeee")

# ── Chart 4: Per-topic timeline (built via JS from embedded JSON) ─────────────
# We embed the full data as JSON and render with Plotly JS so the dropdown
# updates the chart without a Python round-trip.

timeline_data = {}
for topic in top_topics:
    counts = [int(pivot_top_abs.loc[y, topic]) if y in pivot_top_abs.index else 0 for y in years]
    fracs  = [float(f"{pivot_top_norm.loc[y, topic]:.4f}") if y in pivot_top_norm.index else 0.0 for y in years]
    titles_by_year = {str(y): title_lookup[topic].get(y, []) for y in years}
    timeline_data[topic] = {
        "years":  [int(y) for y in years],
        "counts": counts,
        "fracs":  fracs,
        "titles": titles_by_year,
        "color":  colors[topic],
        "terms":  label_to_terms.get(topic, ""),
        "total":  int(topic_totals[topic]),
    }

timeline_json = json.dumps(timeline_data)

# ── Render HTML snippets ──────────────────────────────────────────────────────

heat_html = fig_heat.to_html(full_html=False, include_plotlyjs=False)
area_html = fig_area.to_html(full_html=False, include_plotlyjs=False)
bar_html  = fig_bar.to_html(full_html=False, include_plotlyjs=False)

# Summary table
table_rows = []
for rank, (topic, count) in enumerate(topic_totals.head(TOP_N).items(), 1):
    terms = label_to_terms.get(topic, "")
    table_rows.append(f"""
      <tr onclick="selectTopic('{topic}')" style="cursor:pointer" title="Click to view timeline">
        <td>{rank}</td>
        <td><span class="dot" style="background:{colors[topic]}"></span>{topic}</td>
        <td>{int(count)}</td>
        <td class="terms">{terms}</td>
      </tr>""")

table_html = "".join(table_rows)

# Dropdown options
topic_options = "\n".join(
    f'<option value="{t}"{" selected" if i==0 else ""}>{t}</option>'
    for i, t in enumerate(top_topics)
)

# ── Full HTML ─────────────────────────────────────────────────────────────────

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SIGCOMM Topic Analysis (1990–2025)</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: #f8f9fa; color: #222;
  }}
  header {{
    background: #1a1a2e; color: #eee;
    padding: 24px 40px 18px;
  }}
  header h1 {{ font-size: 1.65rem; font-weight: 700; }}
  header p  {{ margin-top: 6px; font-size: 0.9rem; color: #aab; }}
  nav {{
    background: #16213e;
    display: flex; gap: 2px; padding: 0 40px;
  }}
  nav a {{
    color: #aab; text-decoration: none;
    padding: 10px 18px; font-size: 0.88rem;
    border-bottom: 3px solid transparent;
    transition: color .2s, border-color .2s;
  }}
  nav a:hover, nav a.active {{ color: #fff; border-color: #e94560; }}
  .section {{ display: none; padding: 28px 40px; }}
  .section.active {{ display: block; }}
  .section h2 {{
    font-size: 1.1rem; font-weight: 600;
    margin-bottom: 8px; color: #333;
  }}
  .section p.desc {{
    font-size: 0.87rem; color: #666;
    margin-bottom: 16px; max-width: 820px; line-height: 1.55;
  }}
  .chart-wrap {{
    background: #fff; border-radius: 8px;
    box-shadow: 0 1px 6px rgba(0,0,0,.10);
    padding: 16px; margin-bottom: 24px;
  }}
  /* Timeline tab controls */
  .timeline-controls {{
    display: flex; align-items: center; gap: 16px;
    margin-bottom: 18px; flex-wrap: wrap;
  }}
  .timeline-controls label {{
    font-size: 0.9rem; font-weight: 600; color: #333;
  }}
  #topicSelect {{
    font-size: 0.9rem; padding: 7px 12px;
    border: 1.5px solid #ccc; border-radius: 6px;
    background: #fff; min-width: 260px; cursor: pointer;
  }}
  #topicSelect:focus {{ outline: none; border-color: #e94560; }}
  .view-btns {{ display: flex; gap: 6px; }}
  .view-btn {{
    padding: 6px 14px; font-size: 0.82rem;
    border: 1.5px solid #ccc; border-radius: 5px;
    background: #fff; cursor: pointer; transition: all .15s;
  }}
  .view-btn.active, .view-btn:hover {{
    background: #1a1a2e; color: #fff; border-color: #1a1a2e;
  }}
  #topicMeta {{
    background: #f0f2f8; border-radius: 8px;
    padding: 12px 18px; margin-bottom: 16px;
    font-size: 0.86rem; line-height: 1.6;
  }}
  #topicMeta strong {{ color: #1a1a2e; font-size: 1rem; }}
  /* Table */
  table {{ border-collapse: collapse; width: 100%; font-size: 0.85rem; }}
  th {{
    background: #1a1a2e; color: #eee;
    padding: 9px 12px; text-align: left; font-weight: 600;
  }}
  td {{ padding: 7px 12px; border-bottom: 1px solid #eee; vertical-align: middle; }}
  tr:hover td {{ background: #f4f6fb; }}
  .dot {{
    display: inline-block; width: 11px; height: 11px;
    border-radius: 50%; margin-right: 7px; vertical-align: middle;
  }}
  .terms {{ color: #777; font-size: 0.8rem; }}
</style>
</head>
<body>

<header>
  <h1>SIGCOMM Research Topic Analysis — 1990 to 2025</h1>
  <p>NMF topic modelling on {len(df)} paper titles across {df['year'].nunique()} years
     &nbsp;·&nbsp; Top {TOP_N} topics &nbsp;·&nbsp; Hover charts for detail</p>
</header>

<nav>
  <a href="#" class="active" onclick="show('heatmap',this);return false">Heatmap</a>
  <a href="#" onclick="show('area',this);return false">Stacked Area</a>
  <a href="#" onclick="show('bar',this);return false">Topic Totals</a>
  <a href="#" onclick="show('timeline',this);return false">Topic Timeline</a>
  <a href="#" onclick="show('table',this);return false">Table</a>
</nav>

<!-- Tab: Heatmap -->
<div id="heatmap" class="section active">
  <h2>Topic Heatmap</h2>
  <p class="desc">Each cell shows what fraction of that year's papers belong to a topic.
    Darker = higher share. Hover a cell for exact counts and top NMF keywords.</p>
  <div class="chart-wrap">{heat_html}</div>
</div>

<!-- Tab: Stacked Area -->
<div id="area" class="section">
  <h2>Stacked Area Chart</h2>
  <p class="desc">Absolute paper counts stacked by topic. Shows how total volume grew
    and how individual topics rose or fell over time.</p>
  <div class="chart-wrap">{area_html}</div>
</div>

<!-- Tab: Bar -->
<div id="bar" class="section">
  <h2>Topic Totals (all years)</h2>
  <p class="desc">Cumulative paper count per topic across 1990–2025, ranked by popularity.</p>
  <div class="chart-wrap">{bar_html}</div>
</div>

<!-- Tab: Per-topic timeline -->
<div id="timeline" class="section">
  <h2>Per-Topic Timeline</h2>
  <p class="desc">Select a topic to see its year-by-year evolution.
    Hover bars for paper count, share, and representative titles.</p>

  <div class="timeline-controls">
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

<!-- Tab: Table -->
<div id="table" class="section">
  <h2>Topic Summary Table</h2>
  <p class="desc">Top {TOP_N} topics with NMF keyword signatures.
    Click a row to jump to its timeline.</p>
  <div class="chart-wrap">
    <table>
      <thead>
        <tr><th>#</th><th>Topic</th><th>Total Papers</th><th>Top NMF Keywords</th></tr>
      </thead>
      <tbody>{table_html}</tbody>
    </table>
  </div>
</div>

<script>
// ── Navigation ─────────────────────────────────────────────────────────────
function show(id, link) {{
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  link.classList.add('active');
  if (id === 'timeline') renderTimeline();
}}

// ── Timeline data (embedded from Python) ──────────────────────────────────
const DATA = {timeline_json};

let currentView = 'count';

function setView(v) {{
  currentView = v;
  document.querySelectorAll('.view-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('btn-' + v).classList.add('active');
  renderTimeline();
}}

function selectTopic(topic) {{
  document.getElementById('topicSelect').value = topic;
  // Switch to timeline tab
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
  document.getElementById('timeline').classList.add('active');
  document.querySelectorAll('nav a')[3].classList.add('active');
  renderTimeline();
}}

function renderTimeline() {{
  const topic = document.getElementById('topicSelect').value;
  const d = DATA[topic];
  if (!d) return;

  const yVals  = currentView === 'count' ? d.counts : d.fracs;
  const yLabel = currentView === 'count' ? 'Papers' : 'Share of year\'s papers';
  const yFmt   = currentView === 'frac'
    ? v => (v * 100).toFixed(1) + '%'
    : v => String(v);

  // Build hover text including sample paper titles
  const hoverTexts = d.years.map((yr, i) => {{
    const cnt   = d.counts[i];
    const frac  = (d.fracs[i] * 100).toFixed(1);
    const titles = (d.titles[String(yr)] || []);
    const titleList = titles.length
      ? '<br><br><b>Sample papers:</b><br>• ' + titles.join('<br>• ')
      : '';
    return `<b>${{topic}}</b><br>Year: ${{yr}}<br>Papers: ${{cnt}} (${{frac}}%)<br><i>${{d.terms}}</i>${{titleList}}`;
  }});

  const trace = {{
    x: d.years,
    y: yVals,
    type: 'bar',
    marker: {{
      color: d.color,
      opacity: 0.85,
      line: {{ color: d.color, width: 1 }}
    }},
    text: hoverTexts,
    hovertemplate: '%{{text}}<extra></extra>',
    name: topic,
  }};

  // Overlay line for trend
  const line = {{
    x: d.years,
    y: yVals,
    type: 'scatter',
    mode: 'lines+markers',
    line: {{ color: '#333', width: 1.5, dash: 'dot' }},
    marker: {{ size: 5, color: '#333' }},
    hoverinfo: 'skip',
    showlegend: false,
  }};

  const layout = {{
    xaxis: {{
      title: 'Year', tickmode: 'linear', dtick: 2,
      tickangle: -45, tickfont: {{ size: 11 }},
      showgrid: true, gridcolor: '#eeeeee',
    }},
    yaxis: {{
      title: yLabel, tickfont: {{ size: 11 }},
      showgrid: true, gridcolor: '#eeeeee',
      tickformat: currentView === 'frac' ? '.1%' : '',
    }},
    margin: {{ l: 60, r: 30, t: 20, b: 70 }},
    plot_bgcolor: 'white',
    showlegend: false,
    hovermode: 'closest',
  }};

  Plotly.react('timelineChart', [trace, line], layout, {{responsive: true}});

  // Update metadata panel
  document.getElementById('topicMeta').innerHTML =
    `<strong>${{topic}}</strong> &nbsp;|&nbsp; ${{d.total}} papers total (1990–2025)<br>
     <span style="color:#555">Top keywords: <i>${{d.terms}}</i></span>`;
}}

// Init timeline on first load of that tab
document.addEventListener('DOMContentLoaded', () => {{
  // pre-render so it's ready when user clicks
}});
</script>
</body>
</html>
"""

out = Path("sigcomm_topics.html")
out.write_text(html)
print(f"Saved: {out}  ({out.stat().st_size // 1024} KB)")
