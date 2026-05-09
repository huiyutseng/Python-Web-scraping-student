"""
讀取最新 Excel 報告並用 Matplotlib 產生視覺化圖表。
"""
import sys
from pathlib import Path
import openpyxl
import matplotlib.pyplot as plt
import matplotlib
import numpy as np

# 中文字型設定（Windows）
matplotlib.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False

REPORTS_DIR = Path(__file__).parent / "reports"
OUTPUT_DIR  = Path(__file__).parent / "charts"
OUTPUT_DIR.mkdir(exist_ok=True)

# 找最新的 Excel 報告
excel_files = sorted(REPORTS_DIR.glob("*.xlsx"), key=lambda p: p.stat().st_mtime)
if not excel_files:
    sys.exit("No report found")

latest = excel_files[-1]
print(f"Using: {latest.name}", flush=True)

wb = openpyxl.load_workbook(latest, data_only=True)

# ── 解析「活動紀錄」工作表 ────────────────────────────────────────────────
ws_act = wb["活動紀錄"]
activities = []
for row in ws_act.iter_rows(min_row=2, values_only=True):
    if row[0] is None:
        continue
    activities.append({
        "idx":    row[0],
        "date":   row[1],
        "title":  row[2],
        "perf":   row[3],
        "enjoy":  row[4],
        "reflection": row[5],
        "duration":   row[6],
    })

# ── 解析「潛能分析」工作表 ────────────────────────────────────────────────
ws_an = wb["潛能分析"]
tags_data = []
for row in ws_an.iter_rows(min_row=2, values_only=True):
    if row[0] is None:
        continue
    tags_data.append({
        "name":      row[0],
        "quadrant":  row[1],
        "n":         row[2],
        "avg_perf":  row[3],
        "avg_enjoy": row[5],
    })

# 色票
QUADRANT_COLORS = {
    "天才區": "#FF6B6B",
    "潛力區": "#4ECDC4",
    "興趣區": "#FFD93D",
    "低參與": "#CCCCCC",
}

# ══════════════════════════════════════════════════════════════════════════════
# 圖 1：四象限分布圓餅圖
# ══════════════════════════════════════════════════════════════════════════════
quad_count = {}
for t in tags_data:
    quad_count[t["quadrant"]] = quad_count.get(t["quadrant"], 0) + 1

if quad_count:
    fig, ax = plt.subplots(figsize=(8, 7))
    labels = list(quad_count.keys())
    sizes  = list(quad_count.values())
    colors = [QUADRANT_COLORS.get(q, "#CCCCCC") for q in labels]

    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct='%1.1f%%',
        startangle=90, textprops={'fontsize': 12}, pctdistance=0.75
    )
    for at in autotexts:
        at.set_color('white')
        at.set_fontweight('bold')
    ax.set_title("四象限分布", fontsize=16, fontweight='bold', pad=20)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "01_quadrant_pie.png", dpi=120, bbox_inches='tight')
    plt.close()
    print("[OK] 01_quadrant_pie.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 2：各標籤能力 vs 熱情對比長條圖
# ══════════════════════════════════════════════════════════════════════════════
if tags_data:
    fig, ax = plt.subplots(figsize=(10, 6))
    names = [t["name"] for t in tags_data]
    perfs = [t["avg_perf"] for t in tags_data]
    enjoys = [t["avg_enjoy"] for t in tags_data]

    x = np.arange(len(names))
    width = 0.35
    bars1 = ax.bar(x - width/2, perfs,  width, label='能力', color='#4ECDC4')
    bars2 = ax.bar(x + width/2, enjoys, width, label='熱情', color='#FF6B6B')

    ax.set_xlabel('活動標籤', fontsize=12)
    ax.set_ylabel('平均分數（1-5）', fontsize=12)
    ax.set_title('各活動標籤：能力 vs 熱情', fontsize=16, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=20, ha='right')
    ax.set_ylim(0, 5.5)
    ax.legend(fontsize=11, loc='upper right')
    ax.grid(axis='y', alpha=0.3)

    for bars in [bars1, bars2]:
        for b in bars:
            h = b.get_height()
            ax.annotate(f'{h:.1f}', xy=(b.get_x() + b.get_width()/2, h),
                        xytext=(0, 3), textcoords="offset points",
                        ha='center', fontsize=10)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "02_tags_bar.png", dpi=120, bbox_inches='tight')
    plt.close()
    print("[OK] 02_tags_bar.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 3：時間投入圓餅圖（依標籤）
# ══════════════════════════════════════════════════════════════════════════════
time_by_tag = {}
for a in activities:
    if a["duration"] and isinstance(a["duration"], (int, float)) and a["duration"] > 0:
        time_by_tag[a["title"]] = time_by_tag.get(a["title"], 0) + a["duration"]

if time_by_tag:
    fig, ax = plt.subplots(figsize=(9, 7))
    sorted_items = sorted(time_by_tag.items(), key=lambda x: -x[1])
    labels = [k for k, _ in sorted_items]
    sizes  = [v for _, v in sorted_items]
    colors_list = plt.cm.Set3(np.linspace(0, 1, len(labels)))

    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors_list, autopct='%1.1f%%',
        startangle=90, textprops={'fontsize': 11}, pctdistance=0.75
    )
    for at in autotexts:
        at.set_color('black')
        at.set_fontweight('bold')
    ax.set_title("時間投入分布（依活動標籤）", fontsize=16, fontweight='bold', pad=20)
    total_min = sum(sizes)
    ax.text(0, -1.4, f"總投入：{total_min // 60} 小時 {total_min % 60} 分鐘",
            ha='center', fontsize=12, fontweight='bold')
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "03_time_pie.png", dpi=120, bbox_inches='tight')
    plt.close()
    print("[OK] 03_time_pie.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 4：散點圖（能力 vs 熱情 2D 座標）
# ══════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(9, 8))

# 背景四象限
ax.axvspan(3, 5.5, ymin=0.5, ymax=1.0, alpha=0.15, color='#FF6B6B')
ax.axvspan(3, 5.5, ymin=0.0, ymax=0.5, alpha=0.15, color='#4ECDC4')
ax.axvspan(0.5, 3, ymin=0.5, ymax=1.0, alpha=0.15, color='#FFD93D')
ax.axvspan(0.5, 3, ymin=0.0, ymax=0.5, alpha=0.15, color='#CCCCCC')

# 象限標籤
ax.text(4.7, 4.7, '天才區',  ha='center', fontsize=14, fontweight='bold', color='#A02020')
ax.text(4.7, 1.3, '潛力區',  ha='center', fontsize=14, fontweight='bold', color='#208080')
ax.text(1.3, 4.7, '興趣區',  ha='center', fontsize=14, fontweight='bold', color='#A08020')
ax.text(1.3, 1.3, '低參與',  ha='center', fontsize=14, fontweight='bold', color='#606060')

# 中線
ax.axhline(3, color='black', lw=1, linestyle='--', alpha=0.4)
ax.axvline(3, color='black', lw=1, linestyle='--', alpha=0.4)

# 散點
for a in activities:
    if a["perf"] is not None and a["enjoy"] is not None:
        # 加點抖動避免重疊
        jx = a["perf"]  + np.random.uniform(-0.08, 0.08)
        jy = a["enjoy"] + np.random.uniform(-0.08, 0.08)
        ax.scatter(jx, jy, s=120, alpha=0.7, edgecolors='black', linewidth=0.8)

ax.set_xlabel('能力（Performance）1-5', fontsize=13)
ax.set_ylabel('熱情（Enjoyment）1-5', fontsize=13)
ax.set_title('活動分布：能力 × 熱情矩陣', fontsize=16, fontweight='bold')
ax.set_xlim(0.5, 5.5)
ax.set_ylim(0.5, 5.5)
ax.set_xticks(range(1, 6))
ax.set_yticks(range(1, 6))
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "04_scatter.png", dpi=120, bbox_inches='tight')
plt.close()
print("[OK] 04_scatter.png")

# ══════════════════════════════════════════════════════════════════════════════
# 圖 5：時長橫向條形圖
# ══════════════════════════════════════════════════════════════════════════════
if time_by_tag:
    fig, ax = plt.subplots(figsize=(10, max(4, len(time_by_tag)*0.6)))
    items = sorted(time_by_tag.items(), key=lambda x: x[1])
    names = [k for k, _ in items]
    mins  = [v for _, v in items]

    bars = ax.barh(names, mins, color='#4ECDC4', edgecolor='#2C3E50')
    ax.set_xlabel('投入分鐘數', fontsize=12)
    ax.set_title('各活動累積投入時間（分鐘）', fontsize=16, fontweight='bold')
    ax.grid(axis='x', alpha=0.3)

    for b, m in zip(bars, mins):
        ax.text(b.get_width() + 2, b.get_y() + b.get_height()/2,
                f'{m} 分', va='center', fontsize=11)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "05_time_hbar.png", dpi=120, bbox_inches='tight')
    plt.close()
    print("[OK] 05_time_hbar.png")

print(f"\nAll charts saved to: {OUTPUT_DIR}")
