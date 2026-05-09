"""
Web Dashboard — 讀取資料庫產生互動式圖表網頁。
掛載在 app.py 的 Flask 上，存取路徑：/dashboard
"""
from flask import render_template_string

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ══════════════════════════════════════════════════════════════════════════════
# 專業配色系統（Tableau 10 + 自訂和諧色）
# ══════════════════════════════════════════════════════════════════════════════
# Tableau 10 — 業界公認最舒適的資料視覺化配色
TABLEAU10 = [
    "#4E79A7",  # 沉穩藍
    "#F28E2B",  # 暖橙
    "#E15759",  # 磚紅
    "#76B7B2",  # 青綠
    "#59A14F",  # 草綠
    "#EDC948",  # 柔黃
    "#B07AA1",  # 茄紫
    "#FF9DA7",  # 珊瑚粉
    "#9C755F",  # 泥棕
    "#BAB0AC",  # 霧灰
]

# 四象限配色（柔和但可辨識）
QUADRANT_COLORS = {
    "天才區": "#D4686E",   # 柔磚紅
    "潛力區": "#5A8FA8",   # 靛藍
    "興趣區": "#E0B550",   # 琥珀
    "低參與": "#9DA7B3",   # 冷灰
}

# Plotly 圖表通用樣式（鎖定互動：使用者無法拖拉或縮放）
CHART_LAYOUT = dict(
    font=dict(family='Inter, "Noto Sans TC", "Microsoft JhengHei", sans-serif',
              size=12, color="#1f2937"),
    paper_bgcolor="white",
    plot_bgcolor="#fafaf7",
    margin=dict(t=10, b=40, l=50, r=20),
    colorway=TABLEAU10,
    dragmode=False,
    hoverlabel=dict(bgcolor="white", font_size=13, bordercolor="#e5e7eb"),
    xaxis=dict(gridcolor="#f3f4f6", linecolor="#d1d5db", zerolinecolor="#e5e7eb",
               fixedrange=True),
    yaxis=dict(gridcolor="#f3f4f6", linecolor="#d1d5db", zerolinecolor="#e5e7eb",
               fixedrange=True),
)


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>潛能追蹤 · Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+TC:wght@400;500;700&display=swap" rel="stylesheet">
  <style>
    * { box-sizing: border-box; }
    :root {
      --bg:       #fafaf7;
      --surface:  #ffffff;
      --ink:      #1f2937;
      --ink-2:    #4b5563;
      --ink-3:    #9ca3af;
      --line:     #e5e7eb;
      --accent:   #4E79A7;
      --shadow:   0 1px 3px rgba(15, 23, 42, 0.04), 0 6px 20px rgba(15, 23, 42, 0.06);
    }
    body {
      font-family: 'Inter', 'Noto Sans TC', 'Microsoft JhengHei', 'PingFang TC', sans-serif;
      margin: 0; padding: 32px 20px;
      background: var(--bg); color: var(--ink);
      letter-spacing: 0.01em;
      -webkit-font-smoothing: antialiased;
    }
    .container { max-width: 1400px; margin: 0 auto; }
    header { margin-bottom: 36px; text-align: center; }
    header h1 {
      font-size: 30px; font-weight: 700; letter-spacing: -0.02em;
      margin: 0 0 6px; color: var(--ink);
    }
    header .sub {
      color: var(--ink-3); font-size: 12px; font-weight: 600;
      text-transform: uppercase; letter-spacing: 0.15em;
    }
    .stats {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 16px; margin-bottom: 28px;
    }
    .card {
      background: var(--surface);
      padding: 22px 26px; border-radius: 14px;
      box-shadow: var(--shadow);
      border: 1px solid var(--line);
      transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .card:hover {
      transform: translateY(-2px);
      box-shadow: 0 6px 12px rgba(15, 23, 42, 0.06), 0 16px 36px rgba(15, 23, 42, 0.08);
    }
    .card .lbl {
      font-size: 11px; color: var(--ink-3); margin-bottom: 10px;
      text-transform: uppercase; letter-spacing: 0.12em; font-weight: 600;
    }
    .card .num {
      font-size: 32px; font-weight: 700; color: var(--ink);
      line-height: 1; letter-spacing: -0.02em;
    }
    .card .unit {
      font-size: 13px; color: var(--ink-3); font-weight: 500;
      margin-left: 4px; letter-spacing: 0;
    }
    .charts {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr));
      gap: 20px;
    }
    .chart-box {
      background: var(--surface);
      padding: 22px 24px 18px; border-radius: 14px;
      box-shadow: var(--shadow); border: 1px solid var(--line);
    }
    .chart-box h3 {
      margin: 0 0 18px; font-size: 15px; font-weight: 600;
      color: var(--ink); letter-spacing: -0.005em;
      display: flex; align-items: center; gap: 10px;
    }
    .chart-box h3::before {
      content: ''; width: 3px; height: 15px;
      background: var(--accent); border-radius: 2px;
    }
    .wide { grid-column: 1 / -1; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 11px 14px; text-align: left; }
    th {
      background: #f9fafb; color: var(--ink-2); font-weight: 600;
      border-bottom: 2px solid var(--line); position: sticky; top: 0;
      text-transform: uppercase; letter-spacing: 0.06em; font-size: 11px;
    }
    td { border-bottom: 1px solid var(--line); color: var(--ink-2); }
    tr:hover td { background: #fafaf7; color: var(--ink); }
    footer {
      text-align: center; margin-top: 40px;
      color: var(--ink-3); font-size: 12px; letter-spacing: 0.05em;
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>潛能追蹤 Dashboard</h1>
      <div class="sub">Personal Potential Analytics</div>
    </header>

    <div class="stats">
      <div class="card"><div class="lbl">累積紀錄</div><div class="num">{{ total_n }}<span class="unit">筆</span></div></div>
      <div class="card"><div class="lbl">累積時間</div><div class="num">{{ total_hours }}<span class="unit">小時</span></div></div>
      <div class="card"><div class="lbl">活動標籤</div><div class="num">{{ tag_count }}<span class="unit">個</span></div></div>
      <div class="card"><div class="lbl">目前階段</div><div class="num" style="font-size:26px;">{{ phase }}</div></div>
    </div>

    <div class="charts">
      <div class="chart-box"><h3>四象限分布</h3><div id="c1"></div></div>
      <div class="chart-box"><h3>各活動次數佔比</h3><div id="c2"></div></div>
      <div class="chart-box wide"><h3>各標籤能力 vs 熱情</h3><div id="c3"></div></div>
      <div class="chart-box wide"><h3>熱力圖 · 標籤 × 星期幾</h3><div id="c4"></div></div>
      <div class="chart-box"><h3>時間投入分布</h3><div id="c5"></div></div>
      <div class="chart-box"><h3>單次時長直方圖</h3><div id="c6"></div></div>
      <div class="chart-box wide"><h3>時序趨勢 · 累積時間投入</h3><div id="c7"></div></div>
      <div class="chart-box wide"><h3>箱型圖 · 各標籤時長分布</h3><div id="c8"></div></div>
      <div class="chart-box wide"><h3>活動分布 · 能力 × 熱情矩陣</h3><div id="c9"></div></div>
      <div class="chart-box wide">
        <h3>活動紀錄</h3>
        <div style="max-height:440px; overflow-y:auto; border-radius: 10px;">{{ table|safe }}</div>
      </div>
    </div>

    <footer>Potential Tracker · 資料即時更新於資料庫</footer>
  </div>

  <script>
    const config = {
      responsive: true,
      displayModeBar: false,
      scrollZoom: false,
      doubleClick: false,
      showAxisDragHandles: false,
      showAxisRangeEntryBoxes: false,
      staticPlot: false
    };
    {{ scripts|safe }}
  </script>
</body>
</html>
"""


EMPTY_HTML = """
<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="UTF-8"><title>Dashboard</title>
<style>body{font-family:'Inter','Noto Sans TC',sans-serif;background:#fafaf7;
  text-align:center;padding:120px 20px;color:#1f2937;}
  h1{font-size:24px;font-weight:600;margin:0 0 12px;}
  p{color:#9ca3af;font-size:15px;margin:0;}</style>
</head>
<body><h1>還沒有任何紀錄</h1>
<p>在 LINE 輸入「記錄」開始追蹤你的潛能吧</p></body></html>
"""


def _apply_layout(fig, **overrides):
    """套用全域一致樣式。軸線設定採合併（確保 fixedrange 不被覆蓋）。"""
    base = CHART_LAYOUT.copy()
    for axis_key in ("xaxis", "yaxis"):
        if axis_key in overrides:
            overrides[axis_key] = {**base[axis_key], **overrides[axis_key]}
    base.update(overrides)
    fig.update_layout(**base)
    return fig


def render_dashboard(user_id: str) -> str:
    """產生完整 Dashboard HTML。"""
    from models.database import init_db, get_session, Activity

    engine     = init_db()
    session    = get_session(engine)
    activities = session.query(Activity).filter_by(user_id=user_id).order_by(Activity.started_at).all()
    session.close()

    if not activities:
        return EMPTY_HTML

    df = pd.DataFrame([{
        "date":       a.started_at,
        "title":      a.title,
        "perf":       a.performance_score,
        "enjoy":      a.enjoyment_score,
        "duration":   a.duration_minutes or 0,
        "reflection": a.reflection_text or "",
    } for a in activities])

    total_min   = int(df["duration"].sum())
    total_hours = f"{total_min // 60}.{(total_min % 60) * 10 // 60}"

    n = len(df)
    if n <= 15:   phase = "探索期"
    elif n <= 30: phase = "規律期"
    else:         phase = "穩定期"

    # 依標籤彙總
    agg = df.groupby("title").agg(
        n         = ("title",    "count"),
        avg_perf  = ("perf",     "mean"),
        avg_enjoy = ("enjoy",    "mean"),
        total_dur = ("duration", "sum"),
    ).reset_index()

    scripts = []
    hoverbg = dict(bgcolor="white", font_size=13, bordercolor="#e5e7eb")

    # ── 1. 四象限圓餅圖 ─────────────────────────────────────────────────────
    def quadrant(p, e):
        if p >= 3 and e >= 3: return "天才區"
        if p >= 3 and e < 3:  return "潛力區"
        if p < 3  and e >= 3: return "興趣區"
        return "低參與"

    agg["quadrant"] = agg.apply(lambda r: quadrant(r["avg_perf"], r["avg_enjoy"]), axis=1)
    qc = agg["quadrant"].value_counts()
    fig1 = go.Figure(data=[go.Pie(
        labels=qc.index, values=qc.values,
        marker=dict(colors=[QUADRANT_COLORS.get(q, "#CCCCCC") for q in qc.index],
                    line=dict(color='white', width=2)),
        textinfo='percent+label', textfont=dict(size=13),
        hole=0.35,
    )])
    _apply_layout(fig1, height=340, showlegend=False, margin=dict(t=10, b=10, l=10, r=10))
    scripts.append(f"Plotly.newPlot('c1', {fig1.to_json()}.data, {fig1.to_json()}.layout, config);")

    # ── 2. 活動次數圓餅圖 ───────────────────────────────────────────────────
    cc = df["title"].value_counts()
    fig2 = go.Figure(data=[go.Pie(
        labels=cc.index, values=cc.values,
        marker=dict(colors=TABLEAU10[:len(cc)], line=dict(color='white', width=2)),
        textinfo='percent+label', textfont=dict(size=13),
        hole=0.35,
    )])
    _apply_layout(fig2, height=340, showlegend=False, margin=dict(t=10, b=10, l=10, r=10))
    scripts.append(f"Plotly.newPlot('c2', {fig2.to_json()}.data, {fig2.to_json()}.layout, config);")

    # ── 3. 能力 vs 熱情長條圖 ───────────────────────────────────────────────
    fig3 = go.Figure()
    fig3.add_trace(go.Bar(
        x=agg["title"], y=agg["avg_perf"], name="能力",
        marker=dict(color="#4E79A7", line=dict(width=0)),
        text=[f"{v:.1f}" for v in agg["avg_perf"]], textposition='outside',
    ))
    fig3.add_trace(go.Bar(
        x=agg["title"], y=agg["avg_enjoy"], name="熱情",
        marker=dict(color="#E15759", line=dict(width=0)),
        text=[f"{v:.1f}" for v in agg["avg_enjoy"]], textposition='outside',
    ))
    _apply_layout(fig3, height=400, barmode='group',
                  yaxis=dict(range=[0, 5.8], gridcolor="#f3f4f6", title="平均分數"),
                  xaxis=dict(title=None), bargap=0.25, bargroupgap=0.08,
                  legend=dict(orientation="h", y=1.1, x=0.5, xanchor='center'))
    scripts.append(f"Plotly.newPlot('c3', {fig3.to_json()}.data, {fig3.to_json()}.layout, config);")

    # ── 4. 熱力圖：標籤 × 星期幾 ───────────────────────────────────────────
    weekday_names = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]
    df["weekday"] = pd.to_datetime(df["date"]).dt.dayofweek
    pivot = df.pivot_table(index="title", columns="weekday", values="perf",
                            aggfunc="count", fill_value=0)
    for wd in range(7):
        if wd not in pivot.columns:
            pivot[wd] = 0
    pivot = pivot[sorted(pivot.columns)]
    fig4 = go.Figure(data=go.Heatmap(
        z=pivot.values, x=weekday_names, y=pivot.index.tolist(),
        colorscale=[[0, "#f7f3ed"], [0.3, "#f5b88a"], [0.7, "#d17861"], [1, "#8b3e3a"]],
        text=pivot.values, texttemplate="%{text}",
        textfont={"size": 13, "color": "#1f2937"},
        hovertemplate="%{y} · %{x}<br>次數：%{z}<extra></extra>",
        showscale=True,
        colorbar=dict(thickness=12, len=0.7, title=dict(text="次數", font=dict(size=11))),
    ))
    _apply_layout(fig4, height=380, margin=dict(t=10, b=40, l=120, r=20),
                  xaxis=dict(side='bottom', showgrid=False),
                  yaxis=dict(showgrid=False))
    scripts.append(f"Plotly.newPlot('c4', {fig4.to_json()}.data, {fig4.to_json()}.layout, config);")

    # ── 5. 時間投入分布圓餅圖 ───────────────────────────────────────────────
    sorted_agg = agg.sort_values("total_dur", ascending=False)
    fig5 = go.Figure(data=[go.Pie(
        labels=sorted_agg["title"], values=sorted_agg["total_dur"],
        marker=dict(colors=TABLEAU10[:len(sorted_agg)], line=dict(color='white', width=2)),
        textinfo='percent+label', textfont=dict(size=13),
        hole=0.35,
    )])
    _apply_layout(fig5, height=340, showlegend=False, margin=dict(t=10, b=10, l=10, r=10))
    scripts.append(f"Plotly.newPlot('c5', {fig5.to_json()}.data, {fig5.to_json()}.layout, config);")

    # ── 6. 時長直方圖 ───────────────────────────────────────────────────────
    durs = df[df["duration"] > 0]["duration"].tolist()
    fig6 = go.Figure(data=[go.Histogram(
        x=durs, nbinsx=10,
        marker=dict(color="#76B7B2", line=dict(color='white', width=1)),
        hovertemplate="時長：%{x} 分<br>次數：%{y}<extra></extra>",
    )])
    if durs:
        fig6.add_vline(x=np.mean(durs), line_dash="dash", line_color="#E15759",
                        annotation_text=f"平均 {np.mean(durs):.0f} 分",
                        annotation_position="top")
    _apply_layout(fig6, height=340,
                   xaxis=dict(title="單次時長（分鐘）"),
                   yaxis=dict(title="次數"),
                   bargap=0.05)
    scripts.append(f"Plotly.newPlot('c6', {fig6.to_json()}.data, {fig6.to_json()}.layout, config);")

    # ── 7. 時序趨勢 ─────────────────────────────────────────────────────────
    fig7 = go.Figure()
    for idx, (tag, group) in enumerate(df[df["duration"] > 0].sort_values("date").groupby("title")):
        cum = group["duration"].cumsum()
        color = TABLEAU10[idx % len(TABLEAU10)]
        fig7.add_trace(go.Scatter(
            x=group["date"], y=cum, mode='lines+markers', name=tag,
            line=dict(width=2.5, color=color, shape='spline'),
            marker=dict(size=8, color=color, line=dict(color='white', width=1.5)),
            hovertemplate=f"<b>{tag}</b><br>日期：%{{x|%Y-%m-%d}}<br>累積：%{{y}} 分<extra></extra>",
        ))
    _apply_layout(fig7, height=420,
                   xaxis=dict(title="日期"), yaxis=dict(title="累積分鐘"),
                   legend=dict(orientation="h", y=1.1, x=0.5, xanchor='center'))
    scripts.append(f"Plotly.newPlot('c7', {fig7.to_json()}.data, {fig7.to_json()}.layout, config);")

    # ── 8. 箱型圖 ───────────────────────────────────────────────────────────
    fig8 = go.Figure()
    for idx, tag in enumerate(agg["title"]):
        tag_durs = df[(df["title"] == tag) & (df["duration"] > 0)]["duration"].tolist()
        fig8.add_trace(go.Box(
            y=tag_durs, name=tag, boxpoints='all', jitter=0.4, pointpos=0,
            marker=dict(color=TABLEAU10[idx % len(TABLEAU10)], size=7,
                        line=dict(color='white', width=1)),
            line=dict(color=TABLEAU10[idx % len(TABLEAU10)], width=2),
            fillcolor=TABLEAU10[idx % len(TABLEAU10)],
            opacity=0.55,
        ))
    _apply_layout(fig8, height=420,
                   xaxis=dict(title=None), yaxis=dict(title="單次時長（分鐘）"),
                   showlegend=False)
    scripts.append(f"Plotly.newPlot('c8', {fig8.to_json()}.data, {fig8.to_json()}.layout, config);")

    # ── 9. 散點矩陣 ─────────────────────────────────────────────────────────
    np.random.seed(0)
    jx = df["perf"]  + np.random.uniform(-0.18, 0.18, len(df))
    jy = df["enjoy"] + np.random.uniform(-0.18, 0.18, len(df))
    fig9 = go.Figure()
    # 四象限底色
    fig9.add_shape(type="rect", x0=3, y0=3, x1=5.5, y1=5.5,
                    fillcolor=QUADRANT_COLORS["天才區"], opacity=0.08, line_width=0, layer="below")
    fig9.add_shape(type="rect", x0=3, y0=0.5, x1=5.5, y1=3,
                    fillcolor=QUADRANT_COLORS["潛力區"], opacity=0.08, line_width=0, layer="below")
    fig9.add_shape(type="rect", x0=0.5, y0=3, x1=3, y1=5.5,
                    fillcolor=QUADRANT_COLORS["興趣區"], opacity=0.08, line_width=0, layer="below")
    fig9.add_shape(type="rect", x0=0.5, y0=0.5, x1=3, y1=3,
                    fillcolor=QUADRANT_COLORS["低參與"], opacity=0.08, line_width=0, layer="below")
    fig9.add_shape(type="line", x0=3, y0=0.5, x1=3, y1=5.5,
                    line=dict(color="#cbd5e1", dash="dash", width=1.5))
    fig9.add_shape(type="line", x0=0.5, y0=3, x1=5.5, y1=3,
                    line=dict(color="#cbd5e1", dash="dash", width=1.5))
    fig9.add_trace(go.Scatter(
        x=jx, y=jy, mode='markers',
        marker=dict(size=14, color="#4E79A7", opacity=0.75,
                    line=dict(color='white', width=1.5)),
        text=df["title"],
        hovertemplate="<b>%{text}</b><br>能力：%{x:.1f}<br>熱情：%{y:.1f}<extra></extra>",
    ))
    for x, y, label, color in [
        (4.3, 4.7, "天才區", "#8f3a3e"),
        (1.7, 4.7, "興趣區", "#8c6a18"),
        (4.3, 1.3, "潛力區", "#355e73"),
        (1.7, 1.3, "低參與", "#5a6472"),
    ]:
        fig9.add_annotation(x=x, y=y, text=f"<b>{label}</b>", showarrow=False,
                             font=dict(size=13, color=color))
    _apply_layout(fig9, height=500,
                   xaxis=dict(range=[0.5, 5.5], title="能力（Performance）",
                              gridcolor="#f3f4f6", zeroline=False, tickmode='linear', dtick=1),
                   yaxis=dict(range=[0.5, 5.5], title="熱情（Enjoyment）",
                              gridcolor="#f3f4f6", zeroline=False, tickmode='linear', dtick=1),
                   showlegend=False)
    scripts.append(f"Plotly.newPlot('c9', {fig9.to_json()}.data, {fig9.to_json()}.layout, config);")

    # ── 資料表 ──────────────────────────────────────────────────────────────
    df_show = df.copy()
    df_show["date"] = pd.to_datetime(df_show["date"]).dt.strftime("%Y/%m/%d %H:%M")
    df_show = df_show.rename(columns={
        "date": "時間", "title": "活動", "perf": "能力", "enjoy": "熱情",
        "duration": "時長(分)", "reflection": "反思"
    })
    df_show = df_show[["時間", "活動", "能力", "熱情", "時長(分)", "反思"]]
    table_html = df_show.to_html(index=False, border=0)

    return render_template_string(
        HTML_TEMPLATE,
        total_n=n,
        total_hours=total_hours,
        tag_count=len(agg),
        phase=phase,
        scripts="\n".join(scripts),
        table=table_html,
    )
