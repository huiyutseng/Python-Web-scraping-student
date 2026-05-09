"""
Excel 報告產生器
產出三個工作表：
  1. 總覽     — 階段、里程碑、Top 3 潛能標籤
  2. 活動紀錄  — 所有活動的完整列表
  3. 潛能分析  — 每個標籤的統計數字 + 象限分類
"""

import os
import uuid
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side
)
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.series import DataPoint
from openpyxl.utils import get_column_letter

REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

# ── 色票 ──────────────────────────────────────────────────────────────────────
C_HEADER_BG  = "2C3E50"
C_HEADER_FG  = "FFFFFF"
C_PASSION    = "FF6B6B"
C_STRENGTH   = "4ECDC4"
C_HOBBY      = "FFD93D"
C_AVOID      = "CCCCCC"
C_ALT_ROW    = "F5F7FA"
C_BORDER     = "BDC3C7"

QUADRANT_COLORS = {
    "passion":  C_PASSION,
    "strength": C_STRENGTH,
    "hobby":    C_HOBBY,
    "avoid":    C_AVOID,
}
QUADRANT_LABELS = {
    "passion":  "天才區",
    "strength": "潛力區",
    "hobby":    "興趣區",
    "avoid":    "低參與",
}


def _thin_border():
    s = Side(style="thin", color=C_BORDER)
    return Border(left=s, right=s, top=s, bottom=s)


def _header_cell(ws, row, col, value, width=None):
    cell = ws.cell(row=row, column=col, value=value)
    cell.fill      = PatternFill("solid", fgColor=C_HEADER_BG)
    cell.font      = Font(color=C_HEADER_FG, bold=True, size=11)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border    = _thin_border()
    if width:
        ws.column_dimensions[get_column_letter(col)].width = width
    return cell


def _data_cell(ws, row, col, value, color=None, bold=False, align="left"):
    cell = ws.cell(row=row, column=col, value=value)
    if color:
        cell.fill = PatternFill("solid", fgColor=color)
    elif row % 2 == 0:
        cell.fill = PatternFill("solid", fgColor=C_ALT_ROW)
    cell.font      = Font(bold=bold, size=10)
    cell.alignment = Alignment(horizontal=align, vertical="center")
    cell.border    = _thin_border()
    return cell


# ── Sheet 1：總覽 ─────────────────────────────────────────────────────────────

def _write_overview(ws, report, user_id: str):
    ws.title = "總覽"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 40

    phase_zh = {"exploring": "探索期", "patterning": "規律期", "statistical": "穩定期"}

    # 標題列
    ws.merge_cells("A1:F1")
    title = ws["A1"]
    title.value     = f"潛能追蹤報告  ·  {datetime.now().strftime('%Y/%m/%d')}"
    title.fill      = PatternFill("solid", fgColor=C_HEADER_BG)
    title.font      = Font(color=C_HEADER_FG, bold=True, size=16)
    title.alignment = Alignment(horizontal="center", vertical="center")

    # 基本資訊
    info = [
        ("目前階段",   phase_zh.get(report.phase, report.phase)),
        ("累積紀錄",   f"{report.total_n} 筆"),
        ("距下一里程碑", f"還差 {report.next_milestone} 筆" if report.next_milestone else "已達最高里程碑"),
        ("主要標籤數", f"{len(report.stable_tags) or len(report.noisy_tags)} 個"),
    ]
    for i, (label, value) in enumerate(info, start=3):
        ws.cell(row=i, column=1, value=label).font = Font(bold=True, size=11)
        ws.cell(row=i, column=2, value=value).font = Font(size=11)

    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 22

    # Top 潛能標籤
    tags_to_show = report.stable_tags or report.noisy_tags
    if tags_to_show:
        ws.cell(row=8, column=1, value="Top 標籤排行").font = Font(bold=True, size=12)
        headers = ["標籤", "象限", "能力平均", "熱情平均", "能力範圍", "熱情範圍"]
        widths  = [18, 10, 10, 10, 18, 18]
        for c, (h, w) in enumerate(zip(headers, widths), 1):
            _header_cell(ws, 9, c, h, width=w)

        for r, t in enumerate(tags_to_show[:10], start=10):
            q_color = QUADRANT_COLORS.get(t.quadrant, C_AVOID)
            _data_cell(ws, r, 1, t.tag_name)
            _data_cell(ws, r, 2, QUADRANT_LABELS.get(t.quadrant, t.quadrant), color=q_color)
            _data_cell(ws, r, 3, round(t.avg_perf,  2), align="center")
            _data_cell(ws, r, 4, round(t.avg_enjoy, 2), align="center")
            _data_cell(ws, r, 5, f"{t.perf_ci[0]}  –  {t.perf_ci[1]}", align="center")
            _data_cell(ws, r, 6, f"{t.enjoy_ci[0]}  –  {t.enjoy_ci[1]}", align="center")

    # 四象限分布圓餅圖 + Top 標籤能力對比長條圖
    all_tags = report.stable_tags + report.noisy_tags
    if all_tags:
        quadrant_counts = {"passion": 0, "strength": 0, "hobby": 0, "avoid": 0}
        for t in all_tags:
            if t.quadrant in quadrant_counts:
                quadrant_counts[t.quadrant] += 1

        pie_start_row = 22
        ws.cell(pie_start_row, 1, "象限").font = Font(bold=True)
        ws.cell(pie_start_row, 2, "標籤數").font = Font(bold=True)
        for i, (q, cnt) in enumerate(quadrant_counts.items(), start=1):
            ws.cell(pie_start_row + i, 1, QUADRANT_LABELS[q])
            ws.cell(pie_start_row + i, 2, cnt)

        from openpyxl.chart import PieChart, BarChart, Reference
        from openpyxl.chart.label import DataLabelList

        pie = PieChart()
        pie.title  = "四象限分布"
        pie.style  = 10
        pie.width  = 14
        pie.height = 10
        pie_data = Reference(ws, min_col=2, min_row=pie_start_row, max_row=pie_start_row + 4)
        pie_cats = Reference(ws, min_col=1, min_row=pie_start_row + 1, max_row=pie_start_row + 4)
        pie.add_data(pie_data, titles_from_data=True)
        pie.set_categories(pie_cats)
        pie.dataLabels = DataLabelList(showPercent=True, showCatName=True)
        ws.add_chart(pie, "H3")   # 放在右上角，與基本資訊並排

        # Top 標籤能力 vs 熱情長條圖（用總覽頁既有的 Top 排行資料）
        if tags_to_show:
            n_bar = min(len(tags_to_show), 8)
            bar = BarChart()
            bar.type         = "col"
            bar.title        = "Top 標籤：能力 vs 熱情"
            bar.style        = 10
            bar.y_axis.title = "平均分數"
            bar.width        = 20
            bar.height       = 10

            perf_ref  = Reference(ws, min_col=3, min_row=9, max_row=9 + n_bar)
            enjoy_ref = Reference(ws, min_col=4, min_row=9, max_row=9 + n_bar)
            cats_ref  = Reference(ws, min_col=1, min_row=10, max_row=9 + n_bar)
            bar.add_data(perf_ref,  titles_from_data=True)
            bar.add_data(enjoy_ref, titles_from_data=True)
            bar.set_categories(cats_ref)
            ws.add_chart(bar, "H22")


# ── Sheet 2：活動紀錄 ─────────────────────────────────────────────────────────

def _write_activities(ws, activities: list):
    ws.title = "活動紀錄"
    ws.sheet_view.showGridLines = False

    headers = ["#", "日期", "活動名稱", "表現分(1-5)", "熱情分(1-5)", "反思筆記", "持續時間(分)"]
    widths  = [5,   14,    30,         12,           12,            40,          14]

    for c, (h, w) in enumerate(zip(headers, widths), 1):
        _header_cell(ws, 1, c, h, width=w)
        ws.row_dimensions[1].height = 28

    for r, a in enumerate(activities, start=2):
        dt_str = a.started_at.strftime("%Y/%m/%d %H:%M") if a.started_at else ""
        _data_cell(ws, r, 1, r - 1, align="center")
        _data_cell(ws, r, 2, dt_str)
        _data_cell(ws, r, 3, a.title)
        _data_cell(ws, r, 4, a.performance_score, align="center")
        _data_cell(ws, r, 5, a.enjoyment_score,   align="center")
        _data_cell(ws, r, 6, a.reflection_text or "")
        _data_cell(ws, r, 7, a.duration_minutes,  align="center")
        ws.row_dimensions[r].height = 22


# ── Sheet 3：潛能分析 ─────────────────────────────────────────────────────────

def _write_analysis(ws, report):
    ws.title = "潛能分析"
    ws.sheet_view.showGridLines = False

    all_tags = report.stable_tags + report.noisy_tags
    if not all_tags:
        ws["A1"] = "資料量不足，尚無分析結果"
        return

    headers = ["標籤", "象限", "紀錄數", "能力平均", "能力波動",
               "熱情平均", "熱情波動", "週頻率趨勢", "能力熱情相關", "是否穩定"]
    widths  = [18, 10, 10, 10, 12, 10, 12, 12, 10, 10]

    for c, (h, w) in enumerate(zip(headers, widths), 1):
        _header_cell(ws, 1, c, h, width=w)
    ws.row_dimensions[1].height = 28

    for r, t in enumerate(all_tags, start=2):
        q_color = QUADRANT_COLORS.get(t.quadrant, C_AVOID)
        _data_cell(ws, r, 1, t.tag_name)
        _data_cell(ws, r, 2, QUADRANT_LABELS.get(t.quadrant), color=q_color)
        _data_cell(ws, r, 3, t.n,            align="center")
        _data_cell(ws, r, 4, t.avg_perf,     align="center")
        _data_cell(ws, r, 5, t.std_perf,     align="center")
        _data_cell(ws, r, 6, t.avg_enjoy,    align="center")
        _data_cell(ws, r, 7, t.std_enjoy,    align="center")
        _data_cell(ws, r, 8, round(t.freq_trend, 3), align="center")
        _data_cell(ws, r, 9, round(t.pearson_r, 3),  align="center")
        _data_cell(ws, r, 10, "是" if t.is_stable else "否", align="center",
                   color="C8E6C9" if t.is_stable else None)
        ws.row_dimensions[r].height = 22

    # 長條圖：能力 vs 熱情
    n_rows  = len(all_tags)
    chart   = BarChart()
    chart.type          = "col"
    chart.title         = "能力 vs 熱情 對比"
    chart.y_axis.title  = "平均分數 (1–5)"
    chart.x_axis.title  = "活動標籤"
    chart.style         = 10
    chart.width         = 22
    chart.height        = 14

    perf_data  = Reference(ws, min_col=4, min_row=1, max_row=1 + n_rows)
    enjoy_data = Reference(ws, min_col=6, min_row=1, max_row=1 + n_rows)
    cats       = Reference(ws, min_col=1, min_row=2, max_row=1 + n_rows)

    chart.add_data(perf_data,  titles_from_data=True)
    chart.add_data(enjoy_data, titles_from_data=True)
    chart.set_categories(cats)
    chart.series[0].graphicalProperties.solidFill = C_STRENGTH
    chart.series[1].graphicalProperties.solidFill = C_PASSION

    ws.add_chart(chart, f"A{n_rows + 5}")


# ── Sheet 4：時間投入分析 ──────────────────────────────────────────────────────

def _write_time_analysis(ws, activities: list):
    ws.title = "時間投入分析"
    ws.sheet_view.showGridLines = False

    # 計算每個活動的時間統計
    from collections import defaultdict
    time_by_tag: dict[str, list[int]] = defaultdict(list)
    for a in activities:
        try:
            dur = int(a.duration_minutes) if a.duration_minutes else 0
        except (TypeError, ValueError):
            dur = 0
        if dur > 0:
            time_by_tag[a.title].append(dur)

    if not time_by_tag:
        ws["A1"] = "尚無時長紀錄，記錄時請填寫時長（例如：45分）"
        ws["A1"].font = Font(size=12, color="E74C3C")
        return

    # 彙總統計
    rows_data = []
    for tag, mins_list in sorted(time_by_tag.items(), key=lambda x: -sum(x[1])):
        total   = sum(mins_list)
        avg     = total / len(mins_list)
        sessions = len(mins_list)
        rows_data.append((tag, sessions, total, round(avg, 1),
                          f"{total // 60}h {total % 60}m"))

    # 標題
    ws.merge_cells("A1:F1")
    title = ws["A1"]
    title.value     = "時間投入分析"
    title.fill      = PatternFill("solid", fgColor=C_HEADER_BG)
    title.font      = Font(color=C_HEADER_FG, bold=True, size=14)
    title.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 36

    headers = ["活動標籤", "紀錄次數", "總投入(分鐘)", "平均每次(分鐘)", "總投入時長", "佔比(%)"]
    widths  = [22,         10,          14,             15,              14,          10]
    for c, (h, w) in enumerate(zip(headers, widths), 1):
        _header_cell(ws, 2, c, h, width=w)
    ws.row_dimensions[2].height = 26

    grand_total = sum(r[2] for r in rows_data)
    for r, (tag, sessions, total_min, avg_min, total_str) in enumerate(rows_data, start=3):
        pct = round(total_min / grand_total * 100, 1) if grand_total else 0
        _data_cell(ws, r, 1, tag)
        _data_cell(ws, r, 2, sessions,  align="center")
        _data_cell(ws, r, 3, total_min, align="center")
        _data_cell(ws, r, 4, avg_min,   align="center")
        _data_cell(ws, r, 5, total_str, align="center")
        _data_cell(ws, r, 6, pct,       align="center")
        ws.row_dimensions[r].height = 22

    # 合計列
    total_row = len(rows_data) + 3
    ws.cell(total_row, 1, "合計").font = Font(bold=True)
    ws.cell(total_row, 2, sum(r[1] for r in rows_data)).font = Font(bold=True)
    ws.cell(total_row, 3, grand_total).font = Font(bold=True)
    h = grand_total // 60
    m = grand_total % 60
    ws.cell(total_row, 5, f"{h}h {m}m").font = Font(bold=True)
    ws.cell(total_row, 6, "100%").font = Font(bold=True)

    # 圓餅圖：時間佔比
    from openpyxl.chart import PieChart, Reference
    pie = PieChart()
    pie.title  = "各活動時間佔比"
    pie.style  = 10
    pie.width  = 18
    pie.height = 14

    data = Reference(ws, min_col=3, min_row=2, max_row=2 + len(rows_data))
    cats = Reference(ws, min_col=1, min_row=3, max_row=2 + len(rows_data))
    pie.add_data(data, titles_from_data=True)
    pie.set_categories(cats)
    ws.add_chart(pie, f"A{total_row + 3}")

    # 折線圖：每週投入時間趨勢
    from collections import defaultdict as dd
    weekly: dict[str, int] = dd(int)
    for a in activities:
        try:
            dur = int(a.duration_minutes) if a.duration_minutes else 0
        except (TypeError, ValueError):
            dur = 0
        if dur > 0 and a.week_number and a.year:
            key = f"{int(a.year)}-W{int(a.week_number):02d}"
            weekly[key] += dur

    if len(weekly) >= 2:
        from openpyxl.chart import LineChart
        trend_start_row = total_row + 3 + 22
        ws.cell(trend_start_row, 1, "週").font = Font(bold=True)
        ws.cell(trend_start_row, 2, "投入分鐘").font = Font(bold=True)
        for i, (week, mins) in enumerate(sorted(weekly.items()), start=1):
            ws.cell(trend_start_row + i, 1, week)
            ws.cell(trend_start_row + i, 2, int(mins))

        line = LineChart()
        line.title          = "每週投入時間趨勢（分鐘）"
        line.y_axis.title   = "分鐘"
        line.x_axis.title   = "週次"
        line.style          = 10
        line.width          = 22
        line.height         = 12

        n_weeks   = len(weekly)
        line_data = Reference(ws, min_col=2, min_row=trend_start_row,
                              max_row=trend_start_row + n_weeks)
        line_cats = Reference(ws, min_col=1, min_row=trend_start_row + 1,
                              max_row=trend_start_row + n_weeks)
        line.add_data(line_data, titles_from_data=True)
        line.set_categories(line_cats)
        ws.add_chart(line, f"D{trend_start_row}")


# ── Sheet 5：教練回饋 ──────────────────────────────────────────────────────────

def _generate_feedback_sections(report, activities: list) -> list[tuple[str, str]]:
    """根據資料產生量身訂做的建議段落，回傳 (標題, 內文) 列表。"""
    sections = []
    all_tags = report.stable_tags + report.noisy_tags
    total_minutes = sum(
        int(a.duration_minutes) for a in activities
        if a.duration_minutes and str(a.duration_minutes).isdigit()
    )

    # ── 階段定位 ──
    phase_msg = {
        "exploring": (
            f"你目前處於【探索期】（{report.total_n}/15 筆）。\n"
            "這個階段先廣泛嘗試不同活動，累積足夠紀錄後才能看出規律。\n"
            "現在的判斷還不穩定，不要太快給自己貼標籤。"
        ),
        "patterning": (
            f"你已進入【規律期】（{report.total_n}/30 筆）。\n"
            "開始看得到偏好輪廓了，請繼續穩定記錄往 30 筆邁進。"
        ),
        "statistical": (
            f"你已進入【穩定期】（{report.total_n} 筆）。\n"
            "樣本量足夠，標籤趨勢穩定，可以開始信任數據給出的方向。"
        ),
    }
    sections.append(("1. 你目前的階段", phase_msg.get(report.phase, "")))

    # ── 天才區 ──
    if report.top_passion:
        t = report.top_passion
        sections.append((
            "2. 你的天才區",
            f"最突出的是「{t.tag_name}」\n"
            f"  能力 {t.avg_perf:.1f}/5，熱情 {t.avg_enjoy:.1f}/5（{t.n} 筆紀錄）\n\n"
            "建議：這是你應該加倍投入的領域——做得好而且享受。\n"
            "思考：能否把這件事變成你的主業、副業、或長期投資？"
        ))
    else:
        sections.append((
            "2. 你的天才區",
            "目前還沒有同時在「能力」與「熱情」都高於 3 分的明顯標籤。\n"
            "建議繼續累積紀錄，特別留意：\n"
            "  - 哪些活動讓你感到『心流』（時間飛逝）\n"
            "  - 哪些活動結束後你覺得『還想再做』"
        ))

    # ── 隱性專長 ──
    if report.top_strength:
        t = report.top_strength
        sections.append((
            "3. 隱性專長（做得好但不夠享受）",
            f"「{t.tag_name}」表現 {t.avg_perf:.1f}/5，但熱情僅 {t.avg_enjoy:.1f}/5。\n\n"
            "這通常有兩個原因：\n"
            "  (a) 職責所在，不得不做（義務感）\n"
            "  (b) 本來有趣但環境／對象讓它失去樂趣\n\n"
            "建議：思考能否改變做這件事的『方式』或『場景』，\n"
            "把它從義務變成有意義的挑戰。"
        ))

    # ── 需警覺的象限 ──
    avoid_tags = [t for t in all_tags if t.quadrant == "avoid" and t.n >= 3]
    if avoid_tags:
        avoid_lines = []
        for t in avoid_tags[:3]:
            avoid_lines.append(f"  • {t.tag_name}（能力 {t.avg_perf:.1f}，熱情 {t.avg_enjoy:.1f}，n={t.n}）")
        sections.append((
            "4. 需要警覺的活動",
            "以下活動你能力與熱情都偏低：\n"
            + "\n".join(avoid_lines) +
            "\n\n建議三選一：\n"
            "  (a) 外包 / 委派\n"
            "  (b) 設定停損，避免繼續投入\n"
            "  (c) 重新框架——如果非做不可，找出它的意義"
        ))

    # ── 興趣區（熱情高能力弱）──
    hobby_tags = [t for t in all_tags if t.quadrant == "hobby" and t.n >= 3]
    if hobby_tags:
        hobby_lines = []
        for t in hobby_tags[:3]:
            hobby_lines.append(f"  • {t.tag_name}（熱情 {t.avg_enjoy:.1f}，能力 {t.avg_perf:.1f}）")
        sections.append((
            "5. 潛在興趣區（熱情 > 能力）",
            "你很喜歡但還不擅長的事：\n"
            + "\n".join(hobby_lines) +
            "\n\n這是潛力股！刻意練習 + 找教練／導師，\n"
            "這些標籤很可能在 30 筆紀錄後進入天才區。"
        ))

    # ── 時間洞察 ──
    if total_minutes > 0:
        h = total_minutes // 60
        m = total_minutes % 60
        avg_per_entry = total_minutes / len([a for a in activities if a.duration_minutes])
        sections.append((
            "6. 時間投入洞察",
            f"累積總時長：{h} 小時 {m} 分鐘\n"
            f"平均每筆活動：{avg_per_entry:.0f} 分鐘\n\n"
            "回想一下：\n"
            "  - 你花最多時間的活動，是否也是你最看重的？\n"
            "  - 有沒有『時間小偷』——花了不少時間但回報不高？"
        ))

    # ── 下一步行動建議 ──
    actions = []
    if report.phase == "exploring":
        actions.append(f"本週目標：再記 {max(1, 15 - report.total_n)} 筆，解鎖規律期分析")
        actions.append("嘗試記錄至少 3 種不同類型的活動")
    elif report.phase == "patterning":
        actions.append(f"本週目標：再記 {max(1, 30 - report.total_n)} 筆，進入穩定期")
        actions.append("重點關注熱情 ≥ 4 的活動，觀察是否持續高分")
    else:
        actions.append("每週預留時間給你的天才區活動")
        if report.top_strength:
            actions.append(f"重新設計「{report.top_strength.tag_name}」的做法，讓它變有趣")
        actions.append("開始做『不做清單』——列出你決定少做或停做的事")

    if report.top_passion:
        actions.append(f"深耕「{report.top_passion.tag_name}」——找相關書籍、社群、專案")

    sections.append((
        "7. 下一步行動",
        "\n".join(f"  □ {a}" for a in actions)
    ))

    # ── 結語 ──
    closing = (
        "記住：潛能分析的目的不是給自己貼標籤，\n"
        "而是『看見自己重複在哪些事情上投入熱情與能量』。\n\n"
        "持續記錄，讓數據替你說話。"
    )
    sections.append(("結語", closing))

    return sections


def _try_ai_feedback(report, activities: list) -> str | None:
    """如有設定 OPENAI_API_KEY，呼叫 gpt-4o-mini 產生個人化回饋。失敗回傳 None。"""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI
    except ImportError:
        return None

    # 準備摘要資料
    all_tags = report.stable_tags + report.noisy_tags
    tag_lines = []
    for t in sorted(all_tags, key=lambda x: -(x.avg_perf + x.avg_enjoy))[:8]:
        tag_lines.append(
            f"- {t.tag_name}：能力 {t.avg_perf:.1f}/5, 熱情 {t.avg_enjoy:.1f}/5, "
            f"紀錄 {t.n} 筆, 象限 {QUADRANT_LABELS.get(t.quadrant, t.quadrant)}"
        )

    total_min = sum(
        int(a.duration_minutes) for a in activities
        if a.duration_minutes and str(a.duration_minutes).isdigit()
    )
    phase_zh = {"exploring": "探索期", "patterning": "規律期", "statistical": "穩定期"}

    prompt = f"""你是一位溫暖但誠實的個人成長教練。請根據以下使用者的活動紀錄資料，給出個人化的潛能分析回饋。

【階段】{phase_zh.get(report.phase, report.phase)}（累積 {report.total_n} 筆紀錄）
【總投入時間】{total_min // 60} 小時 {total_min % 60} 分鐘
【標籤表現】
{chr(10).join(tag_lines) if tag_lines else '（尚無足夠標籤）'}

象限定義：
- 天才區：能力高且熱情高
- 潛力區：能力高但熱情低
- 興趣區：熱情高但能力低
- 低參與：兩者皆低

請用繁體中文寫出 5-7 個段落的回饋，每段一個小標題，涵蓋：
1. 對目前狀態的觀察
2. 最值得投入的活動（為什麼）
3. 需要警覺的活動
4. 具體可執行的下一步（3-5 個動作）
5. 一句鼓勵結語

口吻要自然、具體、有建設性，不要太說教。避免使用統計術語，用生活化的語言。"""

    try:
        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "你是專業但親切的個人成長教練，擅長從資料中看見使用者的潛能模式。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1500,
            temperature=0.7,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        print(f"[AI feedback] 失敗：{e}")
        return None


def _write_coach_feedback(ws, report, activities: list):
    ws.title = "教練回饋"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 90

    # 主標題
    ws.merge_cells("A1:B1")
    main = ws["A1"]
    main.value     = "潛能分析 · 教練回饋"
    main.fill      = PatternFill("solid", fgColor=C_HEADER_BG)
    main.font      = Font(color=C_HEADER_FG, bold=True, size=16)
    main.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 40

    # 先嘗試 AI 回饋
    ai_text = _try_ai_feedback(report, activities)
    if ai_text:
        ws.cell(row=3, column=2, value="【AI 教練回饋】").font = Font(bold=True, size=13, color=C_HEADER_BG)
        ws.row_dimensions[3].height = 24
        content_cell = ws.cell(row=4, column=2, value=ai_text)
        content_cell.font      = Font(size=11)
        content_cell.alignment = Alignment(wrap_text=True, vertical="top")
        lines = ai_text.count("\n") + 1
        ws.row_dimensions[4].height = max(40, lines * 18)
        return

    sections = _generate_feedback_sections(report, activities)

    row = 3
    for title_text, content in sections:
        # 章節標題
        title_cell = ws.cell(row=row, column=2, value=title_text)
        title_cell.font = Font(bold=True, size=13, color=C_HEADER_BG)
        title_cell.fill = PatternFill("solid", fgColor=C_ALT_ROW)
        ws.row_dimensions[row].height = 24
        row += 1

        # 內文
        content_cell = ws.cell(row=row, column=2, value=content)
        content_cell.font      = Font(size=11)
        content_cell.alignment = Alignment(wrap_text=True, vertical="top")
        # 估算列高
        lines = content.count("\n") + 1
        ws.row_dimensions[row].height = max(40, lines * 16)
        row += 2


# ── 主函數 ────────────────────────────────────────────────────────────────────

def generate_excel_report(user_id: str, report, activities: list) -> Path:
    """
    產生 Excel 報告並回傳檔案路徑。
    report     : PotentialReport (from PotentialAnalyzer)
    activities : list of Activity ORM objects
    """
    wb = openpyxl.Workbook()

    _write_overview(wb.active, report, user_id)
    _write_activities(wb.create_sheet(), activities)
    _write_analysis(wb.create_sheet(), report)
    _write_time_analysis(wb.create_sheet(), activities)

    filename = REPORTS_DIR / f"report_{user_id[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(filename)
    return filename
