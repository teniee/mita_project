#!/usr/bin/env python3
"""Compare two MITA databases row by row. Reads only, prints no row.

A production release needs this answer twice (docs/release/production-runbook.md):

* Is the backup good? FIRST is the live database, SECOND the one restored from
  the dump. A good backup is IDENTICAL: rows, structure, counters, money.
* What would restoring it destroy? FIRST is the restored backup, SECOND the
  live database. Every row that is only in SECOND, or changed there, was
  written after the backup and would be lost.

    FIRST_URL=postgresql://... SECOND_URL=postgresql://... \\
        python scripts/release/compare_databases.py [--rows rows.txt]

People go on writing while a backup is made. ``--hold`` keeps the moment of
FIRST, names it for ``pg_dump --snapshot``, and compares when you press Enter:
the backup is then held against exactly the moment it was taken of. Nobody has
to be locked out for it. End it before a migration: it holds what it read.

``--rows`` lists the rows that differ, one a line, by table and key. To bring
rows back from FIRST without touching anything else, keep in that file only the
lines of the rows that are really damaged and run it again with ``--take
rows.txt --sql repair.sql``: it writes the statements, a person reads them and
runs them in one transaction. Both files are readable by you alone; delete them
afterwards.

Exit status: 0 identical, 1 different, 2 could not compare.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import psycopg2
from psycopg2 import sql

# The same value has the same text on both servers
SESSION = """
    SET TimeZone = 'UTC'; SET DateStyle = 'ISO, YMD'; SET IntervalStyle = 'iso_8601';
    SET extra_float_digits = 1; SET bytea_output = 'hex'; SET statement_timeout = '15min'
"""
OURS = "NOT IN ('pg_catalog', 'information_schema') AND {0} NOT LIKE 'pg\\_%%'"
COLUMNS = f"""
    SELECT c.table_schema || '.' || c.table_name, c.column_name, c.data_type
      FROM information_schema.columns c
      JOIN information_schema.tables t USING (table_schema, table_name)
     WHERE t.table_type = 'BASE TABLE' AND c.table_schema {OURS.format('c.table_schema')}
     ORDER BY 1, c.ordinal_position"""
KEYS = f"""
    SELECT n.nspname || '.' || r.relname, a.attname
      FROM pg_index i JOIN pg_class r ON r.oid = i.indrelid
      JOIN pg_namespace n ON n.oid = r.relnamespace
      JOIN pg_attribute a ON a.attrelid = r.oid AND a.attnum = ANY (i.indkey)
     WHERE i.indisprimary AND n.nspname {OURS.format('n.nspname')}
     ORDER BY 1, array_position(i.indkey::int2[], a.attnum)"""
STRUCTURE = {
    "columns": f"""SELECT table_schema || '.' || table_name || '.' || column_name || ' '
        || data_type || ' ' || is_nullable || ' ' || coalesce(column_default, '')
        FROM information_schema.columns WHERE table_schema {OURS.format('table_schema')}""",
    "constraints": f"""SELECT conrelid::regclass || ' ' || conname || ' ' || pg_get_constraintdef(c.oid)
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = connamespace
        WHERE n.nspname {OURS.format('n.nspname')}""",
    "indexes": f"SELECT indexdef FROM pg_indexes WHERE schemaname {OURS.format('schemaname')}",
    "views": f"""SELECT schemaname || '.' || viewname || ' ' || definition
        FROM pg_views WHERE schemaname {OURS.format('schemaname')}""",
}
COUNTERS = f"""SELECT schemaname || '.' || sequencename, coalesce(last_value, 0)
    FROM pg_sequences WHERE schemaname {OURS.format('schemaname')}"""


class Database:
    def __init__(self, url: str):
        self.conn = psycopg2.connect(url)
        # One moment of the database, however long the reading takes
        self.conn.set_session(isolation_level="REPEATABLE READ", readonly=True)
        self.rows(SESSION, fetch=False)
        self.columns, self.keys = defaultdict(dict), defaultdict(list)
        for table, column, kind in self.rows(COLUMNS):
            self.columns[table][column] = kind
        for table, column in self.rows(KEYS):
            self.keys[table].append(column)
        self.structure = {
            kind: {same_text(line) for (line,) in self.rows(query)}
            for kind, query in STRUCTURE.items()
        }
        self.counters = dict(self.rows(COUNTERS))

    def rows(self, query, values=None, fetch=True):
        with self.conn.cursor() as cur:
            cur.execute(query, values)
            return cur.fetchall() if fetch else None

    def digests(self, table: str, key: list, columns: list):
        """(key, digest of the row) in the order of the key, a few at a time."""
        query = sql.SQL(
            'SELECT ROW({key})::text COLLATE "C", md5(ROW({all})::text) FROM {table}'
            " ORDER BY 1, 2"
        ).format(key=names(key), all=names(columns), table=named(table))
        with self.conn.cursor(name="digests") as cur:
            cur.itersize = 20_000
            cur.execute(query)
            yield from cur

    def checksum(self, table: str) -> tuple:
        """(rows, two sums over the digests of all of them). In no order, so the
        server has nothing to sort, and no row leaves it."""
        if table not in self.columns:
            return ("no",)
        query = sql.SQL(
            "SELECT count(*), sum(('x' || left(d, 16))::bit(64)::bigint),"
            " sum(('x' || right(d, 16))::bit(64)::bigint)"
            " FROM (SELECT md5(ROW({all})::text) AS d FROM {table}) AS digests"
        ).format(all=names(list(self.columns[table])), table=named(table))
        return self.rows(query)[0]

    def total(self, table: str, column: str):
        return self.rows(
            sql.SQL("SELECT coalesce(sum({c}), 0) FROM {t}").format(
                c=sql.Identifier(column), t=named(table)
            )
        )[0][0]

    def texts(self, table: str, key: list, columns: list, wanted: list):
        """The rows with these keys, each value as text."""
        query = sql.SQL(
            "SELECT ROW({key})::text, {all} FROM {table} WHERE ROW({key})::text = ANY(%s)"
        ).format(
            key=names(key),
            table=named(table),
            all=sql.SQL(", ").join(
                sql.SQL("{}::text").format(sql.Identifier(c)) for c in columns
            ),
        )
        return {row[0]: row[1:] for row in self.rows(query, (wanted,))}


def same_text(definition: str) -> str:
    """PostgreSQL writes the casts and brackets of a check or a view in another
    way after a restore, though it means the same."""
    return re.sub(r"::[a-z ]+(\[\])?|[()\s]", "", definition)


def named(table: str):
    return sql.Identifier(*table.split(".", 1))


def names(columns: list):
    return sql.SQL(", ").join(map(sql.Identifier, columns))


def differences(first, second):
    """Walk both in key order: ('-', key) only in the first, ('+', key) only in
    the second, ('~', key) in both and not the same, ('=', None) the same."""
    a, b = next(first, None), next(second, None)
    while a or b:
        if b is None or (a and a[0] < b[0]):
            yield "-", a[0]
            a = next(first, None)
        elif a is None or b[0] < a[0]:
            yield "+", b[0]
            b = next(second, None)
        else:
            yield ("=", None) if a[1] == b[1] else ("~", a[0])
            a, b = next(first, None), next(second, None)


def compare(first: Database, second: Database):
    """Lines to print, and the rows that differ as (table, kind, key)."""
    report, found = [], []
    for table in sorted(set(first.columns) | set(second.columns)):
        ours, theirs = first.columns.get(table), second.columns.get(table)
        if not ours or not theirs:
            side, where = (first, "FIRST") if ours else (second, "SECOND")
            count = side.rows(sql.SQL("SELECT count(*) FROM {}").format(named(table)))
            report.append(f"{table}: only in {where}, {count[0][0]} rows")
            # A new, empty table loses nothing
            found += [(table, "-" if ours else "+", "*")] * count[0][0]
            continue
        both = [c for c in ours if c in theirs]
        key = first.keys.get(table) or both
        kinds, changed = Counter(), []
        for kind, value in differences(
            first.digests(table, key, both), second.digests(table, key, both)
        ):
            kinds[kind] += 1
            if kind != "=":
                found.append((table, kind, value))
            if kind == "~":
                changed.append(value)
        money = [c for c in both if ours[c] == "numeric" and "amount" in c]
        totals = [(c, first.total(table, c), second.total(table, c)) for c in money]
        rows = (
            kinds["="] + kinds["-"] + kinds["~"],
            kinds["="] + kinds["+"] + kinds["~"],
        )
        line = f"{table}: {rows[0]} rows"
        if kinds["-"] or kinds["+"] or kinds["~"]:
            line += (
                f" and {rows[1]}: {kinds['-']} only in FIRST, {kinds['+']} only in"
                f" SECOND, {kinds['~']} changed"
            )
        if changed:
            sample = changed[:1000]
            a = first.texts(table, key, both, sample)
            b = second.texts(table, key, both, sample)
            where = {c for k in sample for c, x, y in zip(both, a[k], b[k]) if x != y}
            line += f" (in {', '.join(sorted(where))})"
        for column, x, y in totals:
            line += f"; sum of {column} {x}" + ("" if x == y else f" and {y}")
        report.append(line)
    return report, found


def unequal(first: Database, second: Database) -> list:
    """The tables that are not the same. compare() also finds the rows, but it
    sorts each table on both servers, and a sort of a large one needs room on the
    disk. The live database may have none to spare."""
    lines = []
    for table in sorted(set(first.columns) | set(second.columns)):
        here, there = first.checksum(table), second.checksum(table)
        if here == there:
            continue
        if here[0] == there[0]:
            lines.append(f"{table}: {here[0]} rows in both, but not the same")
        else:
            lines.append(f"{table}: {here[0]} rows and {there[0]}")
    return lines


def structure(first: Database, second: Database) -> list:
    lines = []
    for kind in STRUCTURE:
        a, b = first.structure[kind], second.structure[kind]
        if a != b:
            lines.append(
                f"{kind}: {len(a - b)} only in FIRST, {len(b - a)} only in SECOND"
            )
    # A counter runs on while a backup is made; only one that is behind is wrong
    behind = [
        name
        for name, value in first.counters.items()
        if second.counters.get(name, -1) < value
    ]
    if behind:
        lines.append(f"counters behind in SECOND: {', '.join(sorted(behind))}")
    return lines


def private(path: str, text: str) -> None:
    """A file only you can read; never over another one."""
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w") as out:
        out.write(text)


def repair(first: Database, second: Database, wanted) -> str:
    """Statements that put these rows of FIRST into SECOND, in one transaction."""
    # Also while writing is paused (docs/release/recovery.md), when nobody else does
    out, tables = ["BEGIN READ WRITE;"], defaultdict(list)
    for table, _, key in wanted:
        tables[table].append(key)
    # A row before the rows that point at it
    order = ["public.users", "public.goals"]
    with second.conn.cursor() as cur:
        for table in sorted(
            tables,
            key=lambda t: (t not in order, order.index(t) if t in order else 0, t),
        ):
            key = first.keys[table]
            columns = [c for c in first.columns[table] if c in second.columns[table]]
            kinds = dict(
                second.rows(
                    "SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute"
                    " WHERE attrelid = %s::regclass AND attnum > 0 AND NOT attisdropped",
                    (table,),
                )
            )
            rows = first.texts(table, key, columns, tables[table])
            missing = set(tables[table]) - set(rows)
            if missing:
                raise SystemExit(
                    f"{table}: {len(missing)} of these rows are not in FIRST"
                )
            out.append(f"-- {table}: {len(rows)} rows")
            statement = sql.SQL(
                "INSERT INTO {t} ({c}) VALUES ({v}) ON CONFLICT ({k}) DO UPDATE SET {u};"
            ).format(
                t=named(table),
                c=names(columns),
                k=names(key),
                v=sql.SQL(", ").join(sql.SQL("%s::" + kinds[c]) for c in columns),
                u=sql.SQL(", ").join(
                    sql.SQL("{0} = EXCLUDED.{0}").format(sql.Identifier(c))
                    for c in columns
                    if c not in key
                ),
            )
            out += [cur.mogrify(statement, rows[k]).decode() for k in sorted(rows)]
    return "\n".join([*out, "COMMIT;", ""])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--rows", help="write the keys of the differing rows here")
    parser.add_argument("--take", help="the rows to bring back from FIRST")
    parser.add_argument("--sql", help="write the statements that bring them back here")
    parser.add_argument(
        "--hold", action="store_true", help="keep FIRST's moment for pg_dump --snapshot"
    )
    options = parser.parse_args()
    if bool(options.take) != bool(options.sql):
        parser.error("--take and --sql go together")
    try:
        first = Database(os.environ["FIRST_URL"])
        if options.hold:
            ((moment,),) = first.rows("SELECT pg_export_snapshot()")
            print(f"pg_dump -Fc --snapshot={moment}")
            print("Restore that dump, then press Enter.", flush=True)
            sys.stdin.readline()
        second = Database(os.environ["SECOND_URL"])
    except (KeyError, psycopg2.Error) as error:
        # The message of a failed connection can hold the address
        print(f"Cannot compare: {type(error).__name__}", file=sys.stderr)
        return 2
    if options.take:
        chosen = [
            line.split("\t")
            for line in Path(options.take).read_text().splitlines()
            if line
        ]
        private(options.sql, repair(first, second, chosen))
        print(f"{options.sql} written. Read it before you run it.")
        return 0
    report, found = compare(first, second)
    report += structure(first, second)
    print("\n".join(report))
    if options.rows:
        private(options.rows, "".join("\t".join(row) + "\n" for row in found))
    same = not found and not structure(first, second)
    kinds = Counter(kind for _, kind, _ in found)
    print(
        "IDENTICAL"
        if same
        else f"DIFFERENT: {kinds['-']} rows only in FIRST, {kinds['+']} only in"
        f" SECOND, {kinds['~']} changed"
    )
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
