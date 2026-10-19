"""Generic, schema-driven CRUD engine.

An :class:`EntitySpec` describes one table (columns, validation rules,
foreign-key sources, how to list/search it). :class:`EntityService` turns a
spec into Create / Read / Update / Delete operations.

Safety notes
------------
* Table and column names come only from the spec constants defined in
  ``services/entities.py`` - never from user input.
* All user-supplied *values* (including search text) are bound as ``%s``
  parameters.
* Deletes first look up the rows that still reference the record (discovered
  from ``information_schema``) and refuse with an explanation instead of
  silently cascading; the database foreign keys remain the final guard.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from database.connection import execute, query, query_one, scalar
from database.errors import (BusinessRuleError, IntegrityViolation, NotFoundError,
                             ValidationError)
from services.validators import clean_fields


@dataclass(frozen=True)
class FkSource:
    """Where the choices of a foreign-key field come from."""
    table: str
    pk: str
    label_sql: str                    # SQL expression producing the display text


@dataclass(frozen=True)
class Field:
    name: str                         # column name
    label: str                        # label shown in forms
    kind: str = "text"                # text|textarea|email|phone|int|decimal|date|choice|fk
    required: bool = False
    max_len: int | None = None
    minimum: float | int | None = None
    maximum: int | None = None
    positive: bool = False            # decimal must be > 0
    choices: tuple[str, ...] = ()
    fk: FkSource | None = None
    unique: bool = False
    editable: bool = True             # False -> fixed after creation
    auto: str | None = None           # 'today' -> filled by the application
    in_form: bool = True
    help: str = ""


Hook = Callable[[dict[str, Any], dict[str, Any] | None], None]


@dataclass(frozen=True)
class EntitySpec:
    key: str
    title: str
    table: str
    pk: str
    fields: tuple[Field, ...]
    select_sql: str                   # column list for the readable listing
    from_sql: str                     # FROM clause (with joins) for the listing
    search_columns: tuple[str, ...]   # qualified expressions matched with LIKE
    order_columns: tuple[str, ...]    # aliases allowed in ORDER BY
    default_order: str
    label_sql: str                    # expression used in record pickers
    unique_together: tuple[tuple[str, ...], ...] = ()
    filter_columns: dict[str, str] = field(default_factory=dict)  # alias -> qualified column
    validate: Hook | None = None      # extra business validation
    allow_delete: bool = True


def _like_term(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def find_dependents(table: str, pk_value: Any) -> list[dict[str, Any]]:
    """Rows in other tables that reference ``table``/``pk_value`` (via FKs)."""
    refs = query(
        "SELECT TABLE_NAME AS t, COLUMN_NAME AS c FROM information_schema.KEY_COLUMN_USAGE "
        "WHERE REFERENCED_TABLE_SCHEMA = DATABASE() AND UPPER(REFERENCED_TABLE_NAME) = UPPER(%s)",
        (table,),
    )
    found = []
    for ref in refs:
        count = scalar(f"SELECT COUNT(*) FROM `{ref['t']}` WHERE `{ref['c']}` = %s", (pk_value,))
        if count:
            found.append({"table": ref["t"].upper(), "column": ref["c"], "count": int(count)})
    return found


class EntityService:
    def __init__(self, spec: EntitySpec):
        self.spec = spec

    # ------------------------------------------------------------------ read
    def list_records(self, search: str = "", order_by: str | None = None, descending: bool = False,
                     limit: int = 50, offset: int = 0,
                     filters: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], int]:
        """Return ``(rows, total_matching)`` for the readable listing."""
        s = self.spec
        where, params = [], []
        if search and search.strip():
            term = _like_term(search.strip())
            where.append("(" + " OR ".join(f"{col} LIKE %s" for col in s.search_columns) + ")")
            params.extend([term] * len(s.search_columns))
        for alias, value in (filters or {}).items():
            if value in (None, ""):
                continue
            if alias not in s.filter_columns:
                raise ValidationError(f"Unknown filter '{alias}'.")
            where.append(f"{s.filter_columns[alias]} = %s")
            params.append(value)
        where_sql = (" WHERE " + " AND ".join(where)) if where else ""
        order = order_by if order_by in s.order_columns else s.default_order
        direction = "DESC" if descending else "ASC"
        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))
        total = scalar(f"SELECT COUNT(*) FROM {s.from_sql}{where_sql}", params) or 0
        rows = query(
            f"SELECT {s.select_sql} FROM {s.from_sql}{where_sql} "
            f"ORDER BY `{order}` {direction} LIMIT %s OFFSET %s",
            [*params, limit, offset],
        )
        return rows, int(total)

    def get(self, pk_value: Any) -> dict[str, Any]:
        row = query_one(f"SELECT * FROM {self.spec.table} WHERE {self.spec.pk} = %s", (pk_value,))
        if row is None:
            raise NotFoundError(f"{self.spec.title} #{pk_value} was not found.")
        return row

    def exists(self, pk_value: Any) -> bool:
        return query_one(f"SELECT 1 AS x FROM {self.spec.table} WHERE {self.spec.pk} = %s", (pk_value,)) is not None

    def choices(self, field_name: str | None = None) -> list[tuple[Any, str]]:
        """Picker options. With ``field_name`` -> options of that FK field,
        without -> options for records of this entity itself."""
        if field_name is None:
            rows = query(f"SELECT {self.spec.pk} AS id, {self.spec.label_sql} AS label "
                         f"FROM {self.spec.from_sql} ORDER BY id")
        else:
            f = next(x for x in self.spec.fields if x.name == field_name)
            assert f.fk is not None
            rows = query(f"SELECT {f.fk.pk} AS id, {f.fk.label_sql} AS label FROM {f.fk.table} ORDER BY label")
        return [(r["id"], r["label"]) for r in rows]

    # ----------------------------------------------------------------- write
    def _prepare(self, raw: dict[str, Any], *, creating: bool,
                 existing: dict[str, Any] | None) -> dict[str, Any]:
        s = self.spec
        values = clean_fields(s.fields, raw, creating=creating)
        # Foreign keys must point at an existing parent row (friendly message first;
        # the database foreign key is still the last line of defence).
        problems = []
        for f in s.fields:
            if f.kind == "fk" and values.get(f.name) is not None:
                assert f.fk is not None
                if query_one(f"SELECT 1 AS x FROM {f.fk.table} WHERE {f.fk.pk} = %s", (values[f.name],)) is None:
                    problems.append(f"{f.label}: the selected record does not exist.")
        if problems:
            raise ValidationError(problems)
        self._check_unique(values, existing)
        if s.validate:
            merged = {**(existing or {}), **values}
            s.validate(merged, existing)
        for f in s.fields:
            if f.auto == "today":
                from datetime import date
                values[f.name] = date.today()
        return values

    def _check_unique(self, values: dict[str, Any], existing: dict[str, Any] | None) -> None:
        s = self.spec
        own_id = existing[s.pk] if existing else None
        problems = []
        for f in s.fields:
            if f.unique and values.get(f.name) is not None:
                sql = f"SELECT {s.pk} AS id FROM {s.table} WHERE {f.name} = %s"
                params: list[Any] = [values[f.name]]
                if own_id is not None:
                    sql += f" AND {s.pk} <> %s"
                    params.append(own_id)
                if query_one(sql, params):
                    problems.append(f"{f.label} '{values[f.name]}' is already in use.")
        for combo in s.unique_together:
            merged = {**(existing or {}), **values}
            if any(merged.get(c) is None for c in combo):
                continue
            sql = f"SELECT {s.pk} AS id FROM {s.table} WHERE " + " AND ".join(f"{c} = %s" for c in combo)
            params = [merged[c] for c in combo]
            if own_id is not None:
                sql += f" AND {s.pk} <> %s"
                params.append(own_id)
            if query_one(sql, params):
                labels = " + ".join(next(f.label for f in s.fields if f.name == c) for c in combo)
                problems.append(f"The {labels} combination already exists for another {s.title.lower()} record.")
        if problems:
            raise ValidationError(problems)

    def create(self, raw: dict[str, Any]) -> int:
        values = self._prepare(raw, creating=True, existing=None)
        cols = list(values)
        _, new_id = execute(
            f"INSERT INTO {self.spec.table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
            [values[c] for c in cols],
        )
        return new_id

    def update(self, pk_value: Any, raw: dict[str, Any]) -> None:
        existing = self.get(pk_value)
        values = self._prepare(raw, creating=False, existing=existing)
        if not values:
            return
        cols = list(values)
        execute(
            f"UPDATE {self.spec.table} SET {', '.join(f'{c} = %s' for c in cols)} WHERE {self.spec.pk} = %s",
            [*(values[c] for c in cols), pk_value],
        )

    def delete(self, pk_value: Any) -> None:
        if not self.spec.allow_delete:
            raise BusinessRuleError(f"{self.spec.title} records cannot be deleted here.")
        self.get(pk_value)  # NotFoundError if missing
        deps = find_dependents(self.spec.table, pk_value)
        if deps:
            raise IntegrityViolation(dependents_message(self.spec.title, deps))
        execute(f"DELETE FROM {self.spec.table} WHERE {self.spec.pk} = %s", (pk_value,))


def dependents_message(title: str, deps: list[dict[str, Any]]) -> str:
    parts = ", ".join(f"{d['count']} in {d['table']}" for d in deps)
    return (f"This {title.lower()} cannot be deleted because other records still refer to it "
            f"({parts}). Remove or reassign those records first - this protects referential integrity.")
