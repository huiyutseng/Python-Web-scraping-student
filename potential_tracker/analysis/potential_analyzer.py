"""
Potential Analyzer
──────────────────
三個階段：
  - n < 16   → 探索期：資料還太少，只看原始紀錄
  - 16 ≤ n < 30 → 規律期：開始看得到偏好輪廓
  - n ≥ 30   → 穩定期：樣本夠多，標籤趨於穩定
"""

import math
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import pandas as pd
from scipy import stats


# ── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class TagSummary:
    tag_name:    str
    n:           int
    avg_perf:    float          # mean performance score (1–5)
    avg_enjoy:   float          # mean enjoyment score   (1–5)
    std_perf:    float
    std_enjoy:   float
    perf_ci:     tuple[float, float]   # 95 % CI for performance
    enjoy_ci:    tuple[float, float]   # 95 % CI for enjoyment
    freq_trend:  float          # weekly frequency slope (+ = rising)
    pearson_r:   float          # correlation between perf & enjoy
    p_value:     float
    is_stable:   bool           # True when n≥30 & CI width < threshold
    quadrant:    str            # 'strength' | 'passion' | 'obligation' | 'avoid'


@dataclass
class PotentialReport:
    user_id:     str
    total_n:     int
    phase:       str                          # 'exploring' | 'patterning' | 'statistical'
    stable_tags: list[TagSummary] = field(default_factory=list)
    noisy_tags:  list[TagSummary] = field(default_factory=list)
    top_passion: Optional[TagSummary] = None
    top_strength: Optional[TagSummary] = None
    next_milestone: int = 0                  # entries needed to reach next phase


# ── Main analyzer ─────────────────────────────────────────────────────────────

class PotentialAnalyzer:
    """
    Turns raw activity rows into statistically grounded ability labels.

    Usage:
        df = load_activities_as_dataframe(user_id, session)
        analyzer = PotentialAnalyzer(df)
        report = analyzer.build_report(user_id)
    """

    PHASE_THRESHOLDS = {"exploring": 15, "patterning": 30}
    CI_WIDTH_STABILITY_THRESHOLD = 1.5  # a CI narrower than 1.5 pts is "stable"
    CENTRAL_SCORE = 3.0                 # midpoint of 1–5 scale

    def __init__(self, df: pd.DataFrame):
        """
        df must have columns:
            tag_name, started_at, performance_score,
            enjoyment_score, week_number, year
        """
        self.df = df.copy()
        self.df["started_at"] = pd.to_datetime(self.df["started_at"])
        self.df = self.df.sort_values("started_at")

    # ── Phase detection ──────────────────────────────────────────────────────

    def _detect_phase(self, n: int) -> str:
        if n <= self.PHASE_THRESHOLDS["exploring"]:
            return "exploring"
        if n <= self.PHASE_THRESHOLDS["patterning"]:
            return "patterning"
        return "statistical"

    def _next_milestone(self, n: int) -> int:
        if n < 15:  return 15 - n
        if n < 30:  return 30 - n
        if n < 100: return 100 - n
        return 0

    # ── Per-tag statistics ───────────────────────────────────────────────────

    def _confidence_interval(self, data: np.ndarray, confidence: float = 0.95) -> tuple:
        """計算均值的區間估計；n≥30 用 z-interval，否則用 t-interval。"""
        n    = len(data)
        mean = data.mean()

        if n < 2:
            return (round(float(data[0]), 3), round(float(data[0]), 3))

        se   = stats.sem(data)          # standard error = std / √n

        if n >= 30:
            z    = stats.norm.ppf((1 + confidence) / 2)
            half = z * se
        else:
            t    = stats.t.ppf((1 + confidence) / 2, df=n - 1)
            half = t * se

        return (round(mean - half, 3), round(mean + half, 3))

    def _frequency_trend(self, tag_df: pd.DataFrame) -> float:
        """
        Linear regression of weekly activity count over time.
        Positive slope → the user is doing this more often.
        """
        weekly = (
            tag_df.groupby(["year", "week_number"])
            .size()
            .reset_index(name="count")
        )
        if len(weekly) < 2:
            return 0.0

        x = np.arange(len(weekly), dtype=float)
        y = weekly["count"].values.astype(float)
        slope, *_ = np.polyfit(x, y, deg=1)
        return round(float(slope), 4)

    def _passion_skill_quadrant(self, avg_perf: float, avg_enjoy: float) -> str:
        """
        Maps the Passion-Skill matrix onto four quadrants.

              High Performance
                    │
         Strength   │  Passion
        (obligation)│  (zone of genius)
        ────────────┼────────────  score = 3.0
         Avoid      │  Hobby
        (low both)  │  (enjoy but weak)
                    │
               Low Performance
        """
        high_perf  = avg_perf  >= self.CENTRAL_SCORE
        high_enjoy = avg_enjoy >= self.CENTRAL_SCORE

        if high_perf and high_enjoy:   return "passion"      # 做得好 且 喜歡
        if high_perf and not high_enjoy: return "strength"   # 做得好 但 不喜歡
        if not high_perf and high_enjoy: return "hobby"      # 喜歡 但 還不擅長
        return "avoid"                                        # 兩者皆低

    def _analyze_tag(self, tag_name: str, tag_df: pd.DataFrame) -> TagSummary:
        perf  = tag_df["performance_score"].dropna().values.astype(float)
        enjoy = tag_df["enjoyment_score"].dropna().values.astype(float)
        n     = min(len(perf), len(enjoy))

        if n == 0:
            raise ValueError(f"Tag '{tag_name}' has no scored activities.")

        perf  = perf[:n]
        enjoy = enjoy[:n]

        avg_p, avg_e  = perf.mean(),  enjoy.mean()
        std_p, std_e  = perf.std(),   enjoy.std()
        perf_ci       = self._confidence_interval(perf)
        enjoy_ci      = self._confidence_interval(enjoy)
        freq_trend    = self._frequency_trend(tag_df)

        # Pearson correlation only meaningful with enough variance
        if n >= 3 and std_p > 0 and std_e > 0:
            r, p_val = stats.pearsonr(perf, enjoy)
        else:
            r, p_val = 0.0, 1.0

        # "Stable" = n≥30 (CLT applies) AND CI is narrow (low noise)
        ci_width_p = perf_ci[1]  - perf_ci[0]
        ci_width_e = enjoy_ci[1] - enjoy_ci[0]
        is_stable  = (n >= 30
                      and ci_width_p < self.CI_WIDTH_STABILITY_THRESHOLD
                      and ci_width_e < self.CI_WIDTH_STABILITY_THRESHOLD)

        return TagSummary(
            tag_name  = tag_name,
            n         = n,
            avg_perf  = round(avg_p, 3),
            avg_enjoy = round(avg_e, 3),
            std_perf  = round(std_p, 3),
            std_enjoy = round(std_e, 3),
            perf_ci   = perf_ci,
            enjoy_ci  = enjoy_ci,
            freq_trend = freq_trend,
            pearson_r  = round(r, 3),
            p_value    = round(p_val, 4),
            is_stable  = is_stable,
            quadrant   = self._passion_skill_quadrant(avg_p, avg_e),
        )

    # ── Report builder ───────────────────────────────────────────────────────

    def build_report(self, user_id: str) -> PotentialReport:
        total_n = len(self.df)
        phase   = self._detect_phase(total_n)

        stable_tags: list[TagSummary] = []
        noisy_tags:  list[TagSummary] = []

        for tag_name, group in self.df.groupby("tag_name"):
            try:
                summary = self._analyze_tag(str(tag_name), group)
            except ValueError:
                continue

            if summary.is_stable:
                stable_tags.append(summary)
            else:
                noisy_tags.append(summary)

        # Rank: passion tags by (avg_perf + avg_enjoy) desc, then freq_trend desc
        stable_tags.sort(key=lambda t: (t.avg_perf + t.avg_enjoy, t.freq_trend), reverse=True)

        top_passion  = next((t for t in stable_tags if t.quadrant == "passion"),  None)
        top_strength = next((t for t in stable_tags if t.quadrant == "strength"), None)

        return PotentialReport(
            user_id        = user_id,
            total_n        = total_n,
            phase          = phase,
            stable_tags    = stable_tags,
            noisy_tags     = noisy_tags,
            top_passion    = top_passion,
            top_strength   = top_strength,
            next_milestone = self._next_milestone(total_n),
        )

    # ── Weekly comparison ────────────────────────────────────────────────────

    def weekly_comparison(self, current_week: int, prev_week: int, year: int) -> dict:
        """Returns focus-score delta between two ISO weeks."""
        def week_focus(w):
            rows = self.df[(self.df["week_number"] == w) & (self.df["year"] == year)]
            if rows.empty:
                return 0.0
            return rows["performance_score"].mean() * rows["enjoyment_score"].mean()

        curr = week_focus(current_week)
        prev = week_focus(prev_week)
        return {
            "current_week_focus": round(curr, 2),
            "prev_week_focus":    round(prev, 2),
            "delta":              round(curr - prev, 2),
            "trend":              "up" if curr > prev else ("down" if curr < prev else "flat"),
        }

    # ── Human-readable summary ───────────────────────────────────────────────

    def format_line_message(self, report: PotentialReport) -> str:
        lines = []

        phase_labels = {
            "exploring":   "[探索期]",
            "patterning":  "[規律期]",
            "statistical": "[穩定期]",
        }
        lines.append(f"【潛能分析報告】{phase_labels[report.phase]}")
        lines.append(f"已累積 {report.total_n} 筆紀錄")

        if report.next_milestone > 0:
            lines.append(f"距離下一階段：還差 {report.next_milestone} 筆")

        if report.phase == "statistical" and report.stable_tags:
            lines.append("\n主要潛能標籤：")
            for t in report.stable_tags[:3]:
                trend = "上升" if t.freq_trend > 0 else "下降"
                lines.append(
                    f"  * {t.tag_name}  "
                    f"能力 {t.avg_perf:.1f}/5  熱情 {t.avg_enjoy:.1f}/5  "
                    f"趨勢 {trend}"
                )

        if report.top_passion:
            t = report.top_passion
            lines.append(f"\n天才區：{t.tag_name}")
            lines.append(f"   能力 {t.avg_perf:.1f}  熱情 {t.avg_enjoy:.1f}")

        if report.top_strength:
            t = report.top_strength
            lines.append(f"\n隱性專長（做得好但投入度下滑）：{t.tag_name}")

        return "\n".join(lines)


# ── Standalone helper ─────────────────────────────────────────────────────────

def load_activities_as_dataframe(user_id: str, session) -> pd.DataFrame:
    """
    Pulls all activities + their tags for a given user into a flat DataFrame
    suitable for PotentialAnalyzer.
    """
    from models.database import Activity, ActivityTag, Tag

    rows = (
        session.query(
            Activity.id,
            Activity.started_at,
            Activity.week_number,
            Activity.year,
            Activity.performance_score,
            Activity.enjoyment_score,
            Tag.name.label("tag_name"),
        )
        .join(ActivityTag, ActivityTag.activity_id == Activity.id)
        .join(Tag,         Tag.id == ActivityTag.tag_id)
        .filter(Activity.user_id == user_id)
        .all()
    )

    return pd.DataFrame(rows, columns=[
        "id", "started_at", "week_number", "year",
        "performance_score", "enjoyment_score", "tag_name",
    ])
