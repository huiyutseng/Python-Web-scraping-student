"""
Time-series database schema for the AI Potential Tracker.
Uses SQLAlchemy ORM — swap sqlite:/// for postgresql:/// in production.
"""

from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Float,
    SmallInteger, Boolean, DateTime, ForeignKey, CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    user_id       = Column(String(50), primary_key=True)   # LINE user ID
    display_name  = Column(String(100))
    gcal_token    = Column(Text)                            # encrypted OAuth2 token
    created_at    = Column(DateTime, default=datetime.utcnow)

    activities    = relationship("Activity", back_populates="user", cascade="all, delete")
    tags          = relationship("Tag",      back_populates="user", cascade="all, delete")


class Activity(Base):
    """
    Core time-series table. Every user action lives here.
    One row = one completed event with a self-assessment attached.
    """
    __tablename__ = "activities"

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    user_id             = Column(String(50), ForeignKey("users.user_id"), nullable=False, index=True)

    # Event metadata
    event_source        = Column(String(20), default="manual")   # 'calendar' | 'manual' | 'bot'
    calendar_event_id   = Column(String(200))                    # Google Calendar event ID (nullable)
    title               = Column(String(200), nullable=False)
    description         = Column(Text)

    # Time-series fields — essential for moving averages & trend analysis
    started_at          = Column(DateTime, nullable=False, index=True)
    ended_at            = Column(DateTime)
    duration_minutes    = Column(Integer)
    week_number         = Column(Integer, index=True)            # ISO week, pre-computed
    year                = Column(Integer, index=True)

    # User self-assessment (1–5 Likert scale)
    performance_score   = Column(SmallInteger)   # "做得好嗎？"
    enjoyment_score     = Column(SmallInteger)   # "喜歡做嗎？"
    reflection_text     = Column(Text)           # "這件事讓你學到了什麼？"

    created_at          = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("performance_score BETWEEN 1 AND 5", name="ck_perf_range"),
        CheckConstraint("enjoyment_score   BETWEEN 1 AND 5", name="ck_enjoy_range"),
    )

    user        = relationship("User",        back_populates="activities")
    tag_links   = relationship("ActivityTag", back_populates="activity", cascade="all, delete")

    @property
    def tags(self):
        return [link.tag for link in self.tag_links]


class Tag(Base):
    """
    Dynamic tagging system. AI merges similar tags over time.
    parent_tag_id enables the ability-tree hierarchy.
    """
    __tablename__ = "tags"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    user_id         = Column(String(50), ForeignKey("users.user_id"), nullable=False)
    name            = Column(String(100), nullable=False)
    parent_tag_id   = Column(Integer, ForeignKey("tags.id"))     # for tree branching
    color           = Column(String(7))                          # hex colour, e.g. "#4A90D9"
    created_at      = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_user_tag"),)

    user        = relationship("User", back_populates="tags")
    children    = relationship("Tag",  back_populates="parent")
    parent      = relationship("Tag",  back_populates="children", remote_side=[id])
    tag_links   = relationship("ActivityTag", back_populates="tag", cascade="all, delete")


class ActivityTag(Base):
    """Many-to-many bridge with an AI confidence score."""
    __tablename__ = "activity_tags"

    activity_id = Column(Integer, ForeignKey("activities.id"), primary_key=True)
    tag_id      = Column(Integer, ForeignKey("tags.id"),       primary_key=True)
    confidence  = Column(Float, default=1.0)    # 0.0–1.0; AI-assigned certainty

    activity    = relationship("Activity", back_populates="tag_links")
    tag         = relationship("Tag",      back_populates="tag_links")


class TagStatistics(Base):
    """
    Cached analytics per tag — recomputed whenever new activities arrive.
    Stores the CLT-derived summary so the LINE Bot can serve answers instantly.
    """
    __tablename__ = "tag_statistics"

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    user_id                     = Column(String(50), ForeignKey("users.user_id"), nullable=False)
    tag_id                      = Column(Integer,    ForeignKey("tags.id"),       nullable=False)
    computed_at                 = Column(DateTime, default=datetime.utcnow)

    # Descriptive stats
    sample_size                 = Column(Integer)
    avg_performance             = Column(Float)
    avg_enjoyment               = Column(Float)
    std_performance             = Column(Float)
    std_enjoyment               = Column(Float)

    # Trend (slope of weekly frequency — positive = growing interest)
    frequency_trend             = Column(Float)

    # Passion-Skill quadrant label
    passion_skill_quadrant      = Column(String(20))  # 'strength' | 'passion' | 'obligation' | 'avoid'

    # Pearson r between performance and enjoyment
    correlation_coefficient     = Column(Float)
    is_statistically_significant = Column(Boolean, default=False)

    # 95 % confidence intervals
    perf_ci_lower               = Column(Float)
    perf_ci_upper               = Column(Float)
    enjoy_ci_lower              = Column(Float)
    enjoy_ci_upper              = Column(Float)


class WeeklyReport(Base):
    """Cached weekly digest — avoids recomputing on every LINE message."""
    __tablename__ = "weekly_reports"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    user_id          = Column(String(50), nullable=False)
    year             = Column(Integer)
    week_number      = Column(Integer)
    total_activities = Column(Integer)
    focus_score      = Column(Float)
    report_text      = Column(Text)
    generated_at     = Column(DateTime, default=datetime.utcnow)


# ── Engine factory ────────────────────────────────────────────────────────────

def get_engine(db_url: str = "sqlite:///potential_tracker.db"):
    return create_engine(db_url, echo=False, future=True)


def init_db(db_url: str = "sqlite:///potential_tracker.db"):
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)
    return engine


def get_session(engine):
    Session = sessionmaker(bind=engine)
    return Session()
