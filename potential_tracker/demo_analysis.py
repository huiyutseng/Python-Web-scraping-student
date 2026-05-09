"""
Self-contained demo — no external API keys required.
Run: python demo_analysis.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np
from analysis.potential_analyzer import PotentialAnalyzer

np.random.seed(42)

def make_fake_data(n: int) -> pd.DataFrame:
    """Generates synthetic activity records for testing."""
    tags = ["外語習得", "數據分析", "公開演講", "設計思考", "財務規劃"]
    weights = [0.30, 0.28, 0.22, 0.12, 0.08]

    rows = []
    start = pd.Timestamp("2024-01-01")
    for i in range(n):
        tag = np.random.choice(tags, p=weights)
        dt  = start + pd.Timedelta(days=i * 0.6)
        iso = dt.isocalendar()

        # Passion tags get higher scores; financial planning gets low scores
        perf_mean  = {"外語習得": 4.1, "數據分析": 4.3, "公開演講": 3.7,
                      "設計思考": 3.3, "財務規劃": 2.6}[tag]
        enjoy_mean = {"外語習得": 4.4, "數據分析": 3.9, "公開演講": 4.2,
                      "設計思考": 4.0, "財務規劃": 2.4}[tag]

        rows.append({
            "tag_name":          tag,
            "started_at":        dt,
            "week_number":       iso[1],
            "year":              iso[0],
            "performance_score": int(np.clip(np.random.normal(perf_mean, 0.7), 1, 5)),
            "enjoyment_score":   int(np.clip(np.random.normal(enjoy_mean, 0.7), 1, 5)),
        })
    return pd.DataFrame(rows)


def run_demo(n: int):
    print(f"\n{'='*55}")
    print(f"  模擬 {n} 筆紀錄")
    print(f"{'='*55}")

    df       = make_fake_data(n)
    analyzer = PotentialAnalyzer(df)
    report   = analyzer.build_report(user_id="demo_user")

    print(f"階段：{report.phase}")
    print(f"距下一里程碑：{report.next_milestone} 筆\n")

    if report.stable_tags:
        print("── 統計穩定標籤（CLT 驗證）──")
        for t in report.stable_tags:
            print(
                f"  {t.tag_name:<10}  "
                f"能力 {t.avg_perf:.2f} [{t.perf_ci[0]}–{t.perf_ci[1]}]  "
                f"熱情 {t.avg_enjoy:.2f} [{t.enjoy_ci[0]}–{t.enjoy_ci[1]}]  "
                f"n={t.n}  穩定={t.is_stable}  象限={t.quadrant}"
            )
    else:
        print("（數據量不足，尚無統計穩定標籤）")

    print()
    print(analyzer.format_line_message(report))

    if n >= 4:
        comp = analyzer.weekly_comparison(
            current_week = df["week_number"].iloc[-1],
            prev_week    = df["week_number"].iloc[-1] - 1,
            year         = df["year"].iloc[-1],
        )
        print(f"\n本週 vs 上週專注力：{comp}")


if __name__ == "__main__":
    for sample_size in [10, 20, 35, 120]:
        run_demo(sample_size)
