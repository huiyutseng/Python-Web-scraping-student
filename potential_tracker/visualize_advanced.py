"""
進階視覺化：熱力圖、時序趨勢、箱型圖、直方圖、圓餅圖
"""
from pathlib import Path
from collections import defaultdict
from datetime import datetime

import openpyxl
import matplotlib
import matplotlib.pyplot as plt
import numpy as np

matplotlib.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False

REPORTS_DIR = Path(__file__).parent / "reports"
OUTPUT_DIR  = Path(__file__).parent / "charts"
OUTPUT_DIR.mkdir(exist_ok=True)

latest = sorted(REPORTS_DIR.glob("*.xlsx"), key=lambda p: p.stat().st_mtime)[-1]
print(f"Using: {latest.name}", flush=True)
wb = openpyxl.load_workbook(latest, data_only=True)

# 讀取活動紀錄
ws_act = wb["活動紀錄"]
activities = []
for row in ws_act.iter_rows(min_row=2, values_only=True):
    if row[0] is None:
        continue
    dt = row[1]
    if isinstance(dt, str):
        try:
            dt = datetime.strptime(dt, "%Y/%m/%d %H:%M")
        except ValueError:
            dt = None
    activities.append({
        "date":     dt,
        "title":    row[2],
        "perf":     row[3],
        "enjoy":    row[4],
        "duration": row[6],
    })

# ══════════════════════════════════════════════════════════════════════════════
# 圖 6：熱力圖 — 活動標籤 × 星期幾（出現次數）
# ══════════════════════════════════════════════════════════════════════════════
weekday_names = ["一", "二", "三", "四", "五", "六", "日"]
tag_names = sorted(set(a["title"] for a in activities if a["title"]))
heatmap_data = np.zeros((len(tag_names), 7), dtype=int)

for a in activities:
    if a["date"] and a["title"] in tag_names:
        heatmap_data[tag_names.index(a["title"])][a["date"].weekday()] += 1

fig, ax = plt.subplots(figsize=(10, max(4, len(tag_names)*0.7)))
im = ax.imshow(heatmap_data, cmap='YlOrRd', aspect='auto')
ax.set_xticks(range(7))
ax.set_xticklabels([f"週{d}" for d in weekday_names])
ax.set_yticks(range(len(tag_names)))
ax.set_yticklabels(tag_names)

for i in range(len(tag_names)):
    for j in range(7):
        v = heatmap_data[i][j]
        if v > 0:
            ax.text(j, i, str(v), ha='center', va='center',
                    color='white' if v > heatmap_data.max()/2 else 'black',
                    fontsize=12, fontweight='bold')

ax.set_title("活動熱力圖：標籤 × 星期幾（出現次數）", fontsize=15, fontweight='bold')
cbar = plt.colorbar(im, ax=ax, label='次數')
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "06_heatmap.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 06_heatmap.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 7：時序趨勢 — 累積投入分鐘隨時間變化（依標籤分線）
# ══════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(12, 6))
colors = plt.cm.tab10(np.linspace(0, 1, len(tag_names)))

for tag, color in zip(tag_names, colors):
    tag_acts = sorted(
        [a for a in activities if a["title"] == tag and a["date"] and a["duration"]],
        key=lambda x: x["date"]
    )
    if not tag_acts:
        continue
    dates = [a["date"] for a in tag_acts]
    cum   = np.cumsum([a["duration"] for a in tag_acts])
    ax.plot(dates, cum, marker='o', label=tag, color=color, linewidth=2, markersize=7)

ax.set_xlabel("日期", fontsize=12)
ax.set_ylabel("累積分鐘數", fontsize=12)
ax.set_title("累積時間投入趨勢（依標籤）", fontsize=15, fontweight='bold')
ax.legend(fontsize=11, loc='upper left')
ax.grid(alpha=0.3)
fig.autofmt_xdate()
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "07_time_trend.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 07_time_trend.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 8：箱型圖 — 各標籤單次時長分布
# ══════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(10, 6))
durations_by_tag = [
    [a["duration"] for a in activities if a["title"] == tag and a["duration"]]
    for tag in tag_names
]

bp = ax.boxplot(durations_by_tag, labels=tag_names, patch_artist=True,
                showmeans=True, meanprops={'marker': 'D', 'markerfacecolor': 'red',
                                            'markeredgecolor': 'red', 'markersize': 8})
for patch, color in zip(bp['boxes'], plt.cm.Set2(np.linspace(0, 1, len(tag_names)))):
    patch.set_facecolor(color)
    patch.set_alpha(0.7)

ax.set_xlabel("活動標籤", fontsize=12)
ax.set_ylabel("單次時長（分鐘）", fontsize=12)
ax.set_title("各標籤單次時長分布（箱型圖）", fontsize=15, fontweight='bold')
ax.grid(axis='y', alpha=0.3)

from matplotlib.patches import Patch
from matplotlib.lines import Line2D
legend_el = [
    Patch(facecolor='lightgray', edgecolor='black', label='四分位距 (IQR)'),
    Line2D([], [], color='red', marker='D', linestyle='None', markersize=8, label='平均值'),
    Line2D([], [], color='orange', linestyle='-', linewidth=2, label='中位數'),
]
ax.legend(handles=legend_el, loc='upper right', fontsize=10)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "08_boxplot.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 08_boxplot.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 9：直方圖 — 單次時長分布（全部活動）
# ══════════════════════════════════════════════════════════════════════════════
all_durations = [a["duration"] for a in activities if a["duration"]]

fig, ax = plt.subplots(figsize=(10, 6))
n, bins, patches = ax.hist(all_durations, bins=10, color='#4ECDC4',
                            edgecolor='#2C3E50', alpha=0.8)

mean_val = np.mean(all_durations)
median_val = np.median(all_durations)
ax.axvline(mean_val,   color='red',    linestyle='--', linewidth=2,
           label=f'平均：{mean_val:.0f} 分')
ax.axvline(median_val, color='orange', linestyle='--', linewidth=2,
           label=f'中位數：{median_val:.0f} 分')

# 標示每個 bin 的次數
for count, left, right in zip(n, bins[:-1], bins[1:]):
    if count > 0:
        ax.text((left+right)/2, count + 0.1, str(int(count)),
                ha='center', fontsize=10)

ax.set_xlabel("單次時長（分鐘）", fontsize=12)
ax.set_ylabel("次數", fontsize=12)
ax.set_title("單次活動時長分布（直方圖）", fontsize=15, fontweight='bold')
ax.legend(fontsize=11)
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "09_histogram.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 09_histogram.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 10：圓餅圖 — 活動次數佔比（相較於既有的時間佔比，這裡是次數佔比）
# ══════════════════════════════════════════════════════════════════════════════
count_by_tag = defaultdict(int)
for a in activities:
    if a["title"]:
        count_by_tag[a["title"]] += 1

items = sorted(count_by_tag.items(), key=lambda x: -x[1])
labels = [k for k, _ in items]
sizes  = [v for _, v in items]

fig, ax = plt.subplots(figsize=(9, 7))
colors_list = plt.cm.Pastel1(np.linspace(0, 1, len(labels)))
wedges, texts, autotexts = ax.pie(
    sizes, labels=labels, colors=colors_list,
    autopct=lambda p: f'{p:.1f}%\n({int(p*sum(sizes)/100)} 次)',
    startangle=90, textprops={'fontsize': 11}, pctdistance=0.72
)
for at in autotexts:
    at.set_fontweight('bold')
    at.set_fontsize(10)

ax.set_title("各活動次數佔比", fontsize=15, fontweight='bold', pad=20)
ax.text(0, -1.35, f"總次數：{sum(sizes)} 筆", ha='center', fontsize=12, fontweight='bold')
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "10_count_pie.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 10_count_pie.png")

print(f"\nAll saved to: {OUTPUT_DIR}")
