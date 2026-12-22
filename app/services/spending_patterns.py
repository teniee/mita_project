"""The user's stated spending patterns (``spending_patterns``, migration 0042).

Read by the reviewed budget (ChatGPT) and the month rollover, so a new month
keeps how the user buys — groceries every Wednesday, coffee as a flexible
budget, no medical insurance — instead of copying how many dates last month
happened to have. Written only from a user's statement (``source`` is
``user_confirmed``); MITA never infers one.

One purchase is one line (``line_patterns``, owner brief 2026-12-22, §3A): a
line of the user's own that takes the place of one of MITA's lines speaks for
that spending on every surface.

Dependency-free (SQLAlchemy only): the MCP image and the API both import it.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import McpWindowDecision
from app.db.models import SpendingPattern as PatternRow
from app.services.core.engine.spending_schedule import (
    KIND_FLEXIBLE,
    KIND_NOT_APPLICABLE,
    KIND_PLANNED,
    SpendingPattern,
    dates_are_stated,
)


def pattern_of(row: PatternRow) -> SpendingPattern:
    return SpendingPattern(
        kind=row.kind,
        frequency=row.frequency,
        weekdays=tuple(int(d) for d in (row.weekdays or [])),
        days_of_month=tuple(int(d) for d in (row.days_of_month or [])),
        times_per_month=row.times_per_month,
        anchor_date=row.anchor_date,
        typical_amount=(
            Decimal(str(row.typical_amount)) if row.typical_amount is not None else None
        ),
    )


def stored_patterns(db: Session, user_id: UUID) -> Dict[str, SpendingPattern]:
    """``{line key: pattern}`` for every line the user described."""
    rows = db.execute(select(PatternRow).where(PatternRow.user_id == user_id)).scalars()
    return {row.line_key: pattern_of(row) for row in rows}


@dataclass(frozen=True)
class Statement:
    """What the user said about one line, and when they last said it."""

    pattern: SpendingPattern
    said_at: datetime


def stored_statements(db: Session, user_id: UUID) -> Dict[str, Statement]:
    """``{line key: Statement}`` for every line the user described."""
    rows = db.execute(select(PatternRow).where(PatternRow.user_id == user_id)).scalars()
    return {row.line_key: Statement(pattern_of(row), row.confirmed_at) for row in rows}


def period_answers(db: Session, user_id: UUID) -> Dict[str, datetime]:
    """``{line: when}``: the user's latest answer for a line's periods —
    their own periods, MITA's kept, or a limit with no dates
    (``mcp_window_decisions``; a reset leaves no row). Refusing MITA's
    periods says nothing about when they buy, so it is no such answer."""
    found: Dict[str, datetime] = {}
    for line, at in db.execute(
        select(McpWindowDecision.line, McpWindowDecision.updated_at).where(
            McpWindowDecision.user_id == user_id,
            McpWindowDecision.decision != "rejected",
        )
    ).all():
        if line not in found or at > found[line]:
            found[line] = at
    return found


@dataclass(frozen=True)
class LinePatterns:
    """How each line of a month is bought: the one rule every surface reads
    (the preview, the saved plan's calendar, setup, the rollover).

    1. What the user said about their own line stands, "no dates" included.
    2. Said nothing about it, it keeps what they said for the MITA line it
       takes the place of ("groceries every Wednesday", then "my groceries
       are $200").
    3. A later answer about the line's periods — a limit with no dates, their
       own periods — stands against an older schedule that was never applied:
       MITA does not bring it back by itself (``overridden``).
    4. Two different schedules behind one line, one number of purchases
       behind two of their lines, or a later statement kept on the replaced
       line (before this rule): a question, never MITA's pick.
    """

    patterns: Dict[str, SpendingPattern] = field(default_factory=dict)
    # own line -> the MITA line it replaces whose pattern it keeps
    kept_from: Dict[str, str] = field(default_factory=dict)
    # line -> the schedule a later answer for its periods stands against
    overridden: Dict[str, SpendingPattern] = field(default_factory=dict)
    # own line -> the replaced lines whose different schedules MITA cannot
    # choose between
    unclear: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    # own line -> the replaced line the user described differently, later
    newer_elsewhere: Dict[str, str] = field(default_factory=dict)
    # MITA lines one of the user's own lines takes the place of: no line of
    # their own on any surface
    replaced: FrozenSet[str] = frozenset()

    @property
    def said(self) -> Dict[str, SpendingPattern]:
        """What the user said of each line's schedule, a later answer for its
        periods or not: what describes a plan already laid out by it."""
        return {**self.patterns, **self.overridden}


def line_patterns(
    statements: Mapping[str, Statement],
    replaces: Mapping[str, Iterable[str]],
    answered: Optional[Mapping[str, datetime]] = None,
) -> LinePatterns:
    """``statements`` as the lines of a month use them. ``replaces``: the
    month's own lines and the MITA lines each takes the place of;
    ``answered``: when the user last answered for a line's periods."""
    answers = dict(answered or {})
    owners = Counter(code for codes in replaces.values() for code in set(codes))
    replaced = frozenset(owners)
    patterns = {
        line: said.pattern
        for line, said in statements.items()
        # a replaced line's "does not apply" is kept: it says nothing about
        # the user's own line, and MITA's line stays out if theirs goes
        if line not in replaced or said.pattern.kind == KIND_NOT_APPLICABLE
    }
    said_at = {
        line: said.said_at for line, said in statements.items() if line in patterns
    }
    kept_from: Dict[str, str] = {}
    unclear: Dict[str, Tuple[str, ...]] = {}
    newer: Dict[str, str] = {}
    for key, codes in replaces.items():
        behind: List[str] = sorted(
            code
            for code in set(codes)
            if code in statements
            and statements[code].pattern.kind != KIND_NOT_APPLICABLE
        )
        if not behind:
            continue
        if key in statements:
            later = [
                code
                for code in behind
                if statements[code].said_at > statements[key].said_at
                and statements[code].pattern != statements[key].pattern
            ]
            if later:
                newer[key] = max(later, key=lambda code: statements[code].said_at)
            continue
        if len(behind) == 1 and owners[behind[0]] == 1:
            patterns[key] = statements[behind[0]].pattern
        else:
            # the usual amount was said for another set of purchases
            days = {
                replace(statements[code].pattern, typical_amount=None)
                for code in behind
            }
            if len(days) > 1 or not _on_named_dates(*days):
                unclear[key] = tuple(behind)
                continue
            patterns[key] = days.pop()
        kept_from[key] = behind[0]
        said_at[key] = max(statements[code].said_at for code in behind)
        # an answer about the replaced line's periods was about this spending
        about = [answers[line] for line in (key, *behind) if line in answers]
        if about:
            answers[key] = max(about)
    overridden: Dict[str, SpendingPattern] = {}
    for line, at in answers.items():
        pattern = patterns.get(line)
        if pattern is not None and pattern.kind == KIND_PLANNED and at > said_at[line]:
            overridden[line] = pattern
            patterns[line] = SpendingPattern(
                KIND_FLEXIBLE, typical_amount=pattern.typical_amount
            )
    return LinePatterns(patterns, kept_from, overridden, unclear, newer, replaced)


def _on_named_dates(pattern: SpendingPattern) -> bool:
    """The same days said for two lines are one set of dates ("both every
    Saturday"); the same number of purchases ("each about once a week") is
    not one number for both."""
    return pattern.kind == KIND_FLEXIBLE or dates_are_stated(pattern)


def confirmed_at(db: Session, user_id: UUID) -> Dict[str, datetime]:
    rows = db.execute(
        select(PatternRow.line_key, PatternRow.confirmed_at).where(
            PatternRow.user_id == user_id
        )
    ).all()
    return {key: at for key, at in rows}


def not_applicable(patterns: Mapping[str, SpendingPattern]) -> frozenset:
    """MITA's lines the user said do not apply to them."""
    return frozenset(k for k, p in patterns.items() if p.kind == KIND_NOT_APPLICABLE)


def save_pattern(
    db: Session,
    user_id: UUID,
    line_key: str,
    pattern: SpendingPattern,
    now: datetime,
) -> bool:
    """Insert or overwrite one line's pattern; True when anything changed.
    Said again in the same words it is said now (``confirmed_at``): the later
    choice wins over an answer given in between. Does not commit."""
    pattern = pattern.validated()
    row = db.get(PatternRow, (user_id, line_key))
    values = dict(
        kind=pattern.kind,
        frequency=pattern.frequency,
        weekdays=list(pattern.weekdays),
        days_of_month=list(pattern.days_of_month),
        times_per_month=pattern.times_per_month,
        anchor_date=pattern.anchor_date,
        typical_amount=pattern.typical_amount,
        source="user_confirmed",
    )
    if row is None:
        db.add(
            PatternRow(
                user_id=user_id,
                line_key=line_key,
                confirmed_at=now,
                created_at=now,
                updated_at=now,
                **values,
            )
        )
        return True
    if pattern_of(row) == pattern:
        row.confirmed_at = now
        return False
    for name, value in values.items():
        setattr(row, name, value)
    row.confirmed_at = now
    row.updated_at = now
    return True


def forget_pattern(db: Session, user_id: UUID, line_key: str) -> bool:
    """Drop one line's pattern: the user said the line is for one month only,
    so how it is bought is that month's plan's, no habit. Does not commit."""
    row = db.get(PatternRow, (user_id, line_key))
    if row is None:
        return False
    db.delete(row)
    db.flush()
    return True


def anchor_or_none(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None
