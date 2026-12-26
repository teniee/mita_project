"""A preview describes both future routing and any change to existing spend."""

from collections import defaultdict
from decimal import Decimal

from app.mcp.categories import label
from app.mcp.errors import ValidationError
from app.mcp.queries import ledger
from app.mcp.queries.periods import month_days
from app.services.expense_lines import line_map, month_rules
from app.services.financial_features import enabled


def resolve(db, ctx, first, lines, request, replaces, notes, existing):
    active = enabled("MONTH_RULES", ctx)
    if not active and (request.counts or request.apply_existing):
        raise ValidationError("Separate expense rules are disabled for this account.")
    previous = month_rules(db, ctx.user_id, first, inherit=True) if lines else {}
    explicit = {
        " ".join(name.split()).casefold(): tuple(sorted(set(codes)))
        for name, codes in request.counts
    }
    counts = {}
    for line in sorted(lines):
        hidden = replaces.get(line, ())
        old = previous.get(line)
        name = line.removeprefix("my:").casefold()
        if name in explicit:
            choices = explicit[name]
        elif old and old[1] is not None:
            choices = old[1]
        elif (
            not active
            or (old and old[0] == hidden)
            or (not old and existing.get(line) == hidden)
        ):
            choices = None
        else:
            # No implicit link for an occasion, even when it hides a broad category.
            choices = ()
            if hidden:
                notes.append(
                    f"{label(line)} hides {', '.join(label(c) for c in hidden)}. Should every purchase in those categories count here? No automatic link until confirmed. Preview again with counts after confirmation."
                )
        counts[line] = choices
        if active and choices is not None and choices:
            notes.append(
                f"{label(line)} automatically counts {', '.join(label(c) for c in choices)}."
            )
    return counts


def changes(db, ctx, year, month, view, allocation, replaces, counts, notes):
    if not enabled("MONTH_RULES", ctx):
        return ()
    present = set(allocation.allocations)
    owners = {}
    for line in sorted(allocation.manual):
        codes = counts.get(line)
        inherited = codes is None
        for code in replaces.get(line, ()) if inherited else codes:
            if code in present and not inherited:
                raise ValidationError(
                    f"{label(code)} is already a budget. Keep it separate or remove its duplicate with replaces first."
                )
            if code in owners and not (inherited and counts.get(owners[code]) is None):
                raise ValidationError(
                    f"Two budgets claim {label(code)}. Choose one line or set counts to []."
                )
            owners[code] = line
    next_map = line_map(present, replaces, counts)
    affected = defaultdict(lambda: Decimal("0.00"))
    for (_, code), amount in ledger.unlinked_daily_totals(
        db, ctx, *month_days(year, month)
    ).items():
        before, after = view.lines.line_of(code), next_map.line_of(code)
        if before != after and (before.startswith("my:") or after.startswith("my:")):
            affected[before, after] += amount
    result = tuple((a, b, format(n, ".2f")) for (a, b), n in sorted(affected.items()))
    for before, after, amount in result:
        notes.append(
            f"Saving changes where {ctx.currency} {amount} of existing spending counts, from {label(before)} to {label(after)}. Monthly spending stays the same. Ask before setting apply_existing."
        )
    return result
