"""
Ability Tree Visualizer
────────────────────────
Generates a skill tree that grows with data:
  n ≥  15 → root node (user identity) sprouts
  n ≥  30 → first-level branches (major domains) appear
  n ≥ 100 → second-level branches (sub-skills) appear
  n ≥ 200 → leaf nodes (micro-competencies) appear

Output: a Plotly figure (interactive HTML) or a static PNG via matplotlib.
"""

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch


# ── Tree data structures ──────────────────────────────────────────────────────

@dataclass
class TreeNode:
    name:      str
    level:     int          # 0 = root, 1 = domain, 2 = sub-skill, 3 = micro
    score:     float        # combined passion+skill score (0–10)
    n:         int          # number of supporting activities
    quadrant:  str          # 'passion' | 'strength' | 'hobby' | 'avoid'
    children:  list         = field(default_factory=list)
    x:         float        = 0.0
    y:         float        = 0.0

    @property
    def radius(self) -> float:
        """Node visual size grows with evidence."""
        base = {0: 0.12, 1: 0.09, 2: 0.065, 3: 0.045}
        return base.get(self.level, 0.045)

    @property
    def color(self) -> str:
        palette = {
            "passion":  "#FF6B6B",   # warm red — Zone of Genius
            "strength": "#4ECDC4",   # teal — latent talent
            "hobby":    "#FFD93D",   # gold — growing interest
            "avoid":    "#C9C9C9",   # grey — low engagement
        }
        return palette.get(self.quadrant, "#AAAAAA")


# ── Tree builder ──────────────────────────────────────────────────────────────

class AbilityTreeBuilder:
    """
    Converts PotentialAnalyzer output into a tree structure,
    respecting the data-volume-based unlock thresholds.
    """

    UNLOCK_THRESHOLDS = {
        1: 30,    # domain branches unlock at n=30
        2: 100,   # sub-skill branches unlock at n=100
        3: 200,   # micro-competency leaves unlock at n=200
    }

    def __init__(self, tag_summaries: list, total_n: int, user_display_name: str = "You"):
        self.summaries  = tag_summaries
        self.total_n    = total_n
        self.user_name  = user_display_name

    def _score(self, t) -> float:
        return round(t.avg_perf + t.avg_enjoy, 2)   # 2–10 range

    def build(self) -> TreeNode:
        root = TreeNode(
            name     = self.user_name,
            level    = 0,
            score    = 10.0,
            n        = self.total_n,
            quadrant = "passion",
        )

        if self.total_n < 15:
            return root   # no branches until exploring phase is over

        # Group tags by quadrant to form domain clusters
        by_quadrant: dict[str, list] = {
            "passion": [], "strength": [], "hobby": [], "avoid": []
        }
        for t in self.summaries:
            by_quadrant.get(t.quadrant, by_quadrant["avoid"]).append(t)

        for quadrant, tags in by_quadrant.items():
            if not tags:
                continue

            domain_score = round(np.mean([self._score(t) for t in tags]), 2)
            domain_name  = {
                "passion":  "🔥 天才區",
                "strength": "💪 潛力區",
                "hobby":    "✨ 興趣區",
                "avoid":    "⬇ 低參與",
            }[quadrant]

            domain_node = TreeNode(
                name     = domain_name,
                level    = 1,
                score    = domain_score,
                n        = sum(t.n for t in tags),
                quadrant = quadrant,
            )

            # Level-2: individual skill tags (unlocks at n=100)
            if self.total_n >= self.UNLOCK_THRESHOLDS[2]:
                for t in sorted(tags, key=self._score, reverse=True):
                    skill_node = TreeNode(
                        name     = t.tag_name,
                        level    = 2,
                        score    = self._score(t),
                        n        = t.n,
                        quadrant = quadrant,
                    )

                    # Level-3: micro competencies derived from reflection text (n≥200)
                    # In a real system these come from NLP/RAG on reflection_text.
                    # Here we generate placeholders based on trend direction.
                    if self.total_n >= self.UNLOCK_THRESHOLDS[3] and t.freq_trend > 0:
                        micro = TreeNode(
                            name     = f"↑ 上升趨勢中",
                            level    = 3,
                            score    = self._score(t),
                            n        = t.n,
                            quadrant = quadrant,
                        )
                        skill_node.children.append(micro)

                    domain_node.children.append(skill_node)

            root.children.append(domain_node)

        return root


# ── Layout engine ─────────────────────────────────────────────────────────────

def _assign_positions(node: TreeNode, x: float, y: float,
                      x_span: float, level_gap: float = 0.22) -> None:
    """Recursive Reingold–Tilford-style layout (simplified)."""
    node.x = x
    node.y = y

    if not node.children:
        return

    n_children = len(node.children)
    step        = x_span / n_children
    start_x     = x - x_span / 2 + step / 2

    for i, child in enumerate(node.children):
        child_x = start_x + i * step
        child_y = y - level_gap
        child_span = step * 0.85
        _assign_positions(child, child_x, child_y, child_span, level_gap)


# ── Renderer ──────────────────────────────────────────────────────────────────

def render_ability_tree(
    root:      TreeNode,
    total_n:   int,
    save_path: Optional[str] = None,
    figsize:   tuple         = (14, 9),
) -> plt.Figure:
    """
    Draws the ability tree with matplotlib.
    Returns the Figure so callers can display or save it.
    """
    _assign_positions(root, x=0.5, y=0.95, x_span=0.85)

    fig, ax = plt.subplots(figsize=figsize, facecolor="#1A1A2E")
    ax.set_facecolor("#1A1A2E")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Title
    unlock_msg = ""
    thresholds = AbilityTreeBuilder.UNLOCK_THRESHOLDS
    if total_n < thresholds[1]:
        unlock_msg = f"（再累積 {thresholds[1] - total_n} 筆解鎖技能分支）"
    elif total_n < thresholds[2]:
        unlock_msg = f"（再累積 {thresholds[2] - total_n} 筆解鎖子技能）"
    elif total_n < thresholds[3]:
        unlock_msg = f"（再累積 {thresholds[3] - total_n} 筆解鎖微能力葉片）"

    ax.set_title(
        f"🌳 能力樹  ·  {total_n} 筆紀錄  {unlock_msg}",
        color="white", fontsize=13, pad=12,
        fontproperties=_cjk_font(),
    )

    _draw_nodes(ax, root)

    # Legend
    legend_items = [
        mpatches.Patch(color="#FF6B6B", label="天才區 — 高能力 × 高熱情"),
        mpatches.Patch(color="#4ECDC4", label="潛力區 — 高能力 × 低熱情"),
        mpatches.Patch(color="#FFD93D", label="興趣區 — 低能力 × 高熱情"),
        mpatches.Patch(color="#C9C9C9", label="低參與 — 兩者皆低"),
    ]
    ax.legend(
        handles=legend_items, loc="lower left",
        facecolor="#2E2E4E", labelcolor="white",
        fontsize=9, framealpha=0.8,
        prop=_cjk_font(size=9),
    )

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"Saved: {save_path}")

    return fig


def _draw_nodes(ax: plt.Axes, node: TreeNode) -> None:
    """DFS draw: edges first, then circles, then labels."""
    for child in node.children:
        ax.plot(
            [node.x, child.x], [node.y, child.y],
            color="#4A4A7A", linewidth=1.2, zorder=1,
        )
        _draw_nodes(ax, child)

    circle = plt.Circle(
        (node.x, node.y), node.radius,
        color=node.color, zorder=2,
        alpha=0.92,
    )
    ax.add_patch(circle)

    font_size = max(6, 10 - node.level * 1.5)
    ax.text(
        node.x, node.y, node.name,
        ha="center", va="center",
        fontsize=font_size, color="white", zorder=3,
        fontproperties=_cjk_font(size=font_size),
        wrap=True,
    )

    # Show score badge on level-1+ nodes
    if node.level >= 1:
        ax.text(
            node.x + node.radius * 0.6,
            node.y + node.radius * 0.6,
            f"{node.score:.1f}",
            fontsize=6, color="#FFDD99", zorder=4,
        )


def _cjk_font(size: int = 10):
    """Returns a FontProperties that supports CJK characters if available."""
    from matplotlib.font_manager import FontProperties
    # Try common CJK fonts; fall back gracefully
    for font in ["Microsoft JhengHei", "PingFang TC", "Noto Sans CJK TC", "DejaVu Sans"]:
        try:
            fp = FontProperties(family=font, size=size)
            return fp
        except Exception:
            continue
    return FontProperties(size=size)


# ── Demo ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from analysis.potential_analyzer import TagSummary

    # Fake tag summaries for demo
    demo_tags = [
        TagSummary("外語習得",   35, 4.2, 4.5, 0.4, 0.5, (3.9,4.5), (4.2,4.8),  0.3, 0.6, 0.01, True, "passion"),
        TagSummary("數據分析",   42, 4.5, 3.8, 0.5, 0.6, (4.2,4.8), (3.5,4.1), -0.1, 0.3, 0.08, True, "strength"),
        TagSummary("公開演講",   31, 3.6, 4.3, 0.7, 0.6, (3.2,4.0), (4.0,4.6),  0.4, 0.5, 0.03, True, "passion"),
        TagSummary("專案管理",   28, 3.8, 3.2, 0.8, 0.8, (3.3,4.3), (2.7,3.7),  0.0, 0.2, 0.20, False,"strength"),
        TagSummary("設計思考",   18, 3.2, 4.0, 0.9, 0.7, (2.7,3.7), (3.5,4.5),  0.2, 0.4, 0.15, False,"hobby"),
        TagSummary("財務規劃",   12, 2.8, 2.5, 1.0, 0.9, (2.1,3.5), (1.9,3.1), -0.1, 0.1, 0.50, False,"avoid"),
    ]

    builder = AbilityTreeBuilder(demo_tags, total_n=120, user_display_name="Alex")
    root    = builder.build()
    fig     = render_ability_tree(root, total_n=120, save_path="ability_tree_demo.png")
    plt.show()
