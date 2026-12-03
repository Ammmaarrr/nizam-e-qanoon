"""The database as it stands: space, health, what it holds, and the full schema (docs/DATABASE-STATE.md).

    .venv/bin/python tools/db_state_report.py [--out docs/DATABASE-STATE.md]

Generated, never edited by hand. Everything is read from the live database's catalogue and statistics (read-only);
the prose about what each table means stays in docs/SCHEMA.md, which this file does not replace. Row counts in the
space table are the planner's estimates (pg_class.reltuples, refreshed by ANALYZE); the corpus figures are exact.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.storage.db import connect  # noqa: E402

MIGRATIONS = ROOT / "infra" / "postgres" / "migrations"
SETTINGS = ["server_version", "server_encoding", "shared_buffers", "effective_cache_size",
            "work_mem", "maintenance_work_mem", "max_connections", "max_wal_size", "wal_level", "random_page_cost",
            "max_parallel_workers_per_gather", "jit", "plan_cache_mode", "statement_timeout", "default_text_search_config",
            "shared_preload_libraries"]
KIND = {"r": "table", "p": "partitioned table", "m": "materialized view", "v": "view"}


def mb(n) -> str:
    if n is None:
        return ""
    n = float(n)
    for unit in ("B", "kB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:,.0f} {unit}" if unit in ("B", "kB") else f"{n:,.1f} {unit}"
        n /= 1024


def esc(s) -> str:
    return "" if s is None else str(s).replace("|", "\\|").replace("\n", " ")


def table(head: list[str], rows) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows]
    return out + [""]


def q(cur, sql, args=None):
    cur.execute(sql, args)
    return cur.fetchall()


def one(cur, sql, args=None):
    cur.execute(sql, args)
    return cur.fetchone()


def build(cur) -> list[str]:
    now = datetime.now(timezone.utc).astimezone()
    db, size = one(cur, "SELECT current_database(), pg_database_size(current_database())")
    L = [f"# The database as it stands — {db}", "",
         f"Generated {now:%d %b %Y %H:%M %Z} by `tools/db_state_report.py` from the live catalogue. **Never edit by hand**;"
         " rerun the tool. What each table *means* is in [SCHEMA.md](SCHEMA.md); this file is what is *there*.", ""]

    # ---- 1. Overview
    mig_n, mig_last, mig_at = one(cur, "SELECT count(*), max(version), max(applied_at)::timestamp(0) FROM schema_migration")
    applied = {r[0] for r in q(cur, "SELECT version FROM schema_migration")}
    files = sorted(p.stem for p in MIGRATIONS.glob("*.sql"))
    not_applied = [f for f in files if f not in applied]
    not_in_git = sorted(applied - set(files))
    wal = one(cur, "SELECT coalesce(sum(size),0), count(*) FROM pg_ls_waldir()")
    xid = one(cur, "SELECT max(age(datfrozenxid)) FROM pg_database")[0]
    kinds = q(cur, """SELECT c.relkind, count(*), coalesce(sum(pg_total_relation_size(c.oid)) FILTER (WHERE c.relkind IN ('r','m')),0)
                      FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                      WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','i','I','S') GROUP BY 1""")
    k = {r[0]: r[1] for r in kinds}
    parts = one(cur, "SELECT count(*) FROM pg_inherits i JOIN pg_class c ON c.oid=i.inhrelid WHERE c.relkind='r'")[0]
    L += ["## 1. Overview", ""]
    L += table(["", ""], [
        ("Database", f"`{db}` — {mb(size)} on disk"),
        ("Postgres", one(cur, "SELECT current_setting('server_version')")[0]),
        ("Collation / ctype", " / ".join(one(cur, "SELECT datcollate, datctype FROM pg_database WHERE datname=current_database()"))),
        ("Migrations applied", f"{mig_n} — last `{mig_last}`, applied {mig_at}"),
        ("Migration files in git", f"{len(files)}; not applied: {', '.join(not_applied) or 'none'}; applied but not in git: "
                                   f"{', '.join(not_in_git) or 'none'}"),
        ("Objects (schema public)", f"{k.get('r', 0) - parts} tables + {k.get('p', 0)} partitioned tables ({parts} partitions) · "
                                    f"{k.get('v', 0)} views · {k.get('m', 0)} materialized views · "
                                    f"{k.get('i', 0) + k.get('I', 0)} indexes · {k.get('S', 0)} sequences"),
        ("WAL", f"{mb(wal[0])} in {wal[1]} segments"),
        ("Oldest transaction-id age", f"{xid:,} (wraparound at ~2,000,000,000)"),
    ])
    L += ["### Extensions", ""]
    L += table(["Extension", "Version", "Schema"],
               q(cur, "SELECT e.extname, e.extversion, n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace ORDER BY 1"))
    L += ["### Server settings", ""]
    L += table(["Setting", "Value"], [(s, one(cur, "SELECT current_setting(%s, true)", (s,))[0]) for s in SETTINGS])
    L += ["### Databases on this server", ""]
    L += table(["Database", "Size"], q(cur, "SELECT datname, pg_size_pretty(pg_database_size(datname)) FROM pg_database "
                                            "WHERE NOT datistemplate ORDER BY pg_database_size(datname) DESC"))

    # ---- 2. Corpus figures (exact)
    L += ["## 2. What it holds (exact counts)", ""]
    laws = q(cur, "SELECT jurisdiction, count(*) FROM v_release_instrument GROUP BY 1 ORDER BY 2 DESC")
    cur_ = q(cur, "SELECT coalesce(currency,'(as-made text: served through its consolidated twin)'), count(*) FROM v_release_instrument r "
                  "LEFT JOIN mv_instrument_serving s ON s.instrument_id = r.id GROUP BY 1 ORDER BY 2 DESC")
    L += [f"**Laws released: {sum(n for _, n in laws):,}**", ""]
    L += table(["Place", "Released laws"], [(p, f"{n:,}") for p, n in laws])
    L += table(["Currency today", "Laws"], [(p, f"{n:,}") for p, n in cur_])
    figs = [
        ("Instruments active", "SELECT count(*) FROM instrument WHERE is_active"),
        ("Provisions released", "SELECT count(*) FROM v_release_provision"),
        ("Provisions active / retired", "SELECT to_char(count(*) FILTER (WHERE is_active),'FM999,999,999') || ' / ' || "
                                        "to_char(count(*) FILTER (WHERE NOT is_active),'FM999,999,999') FROM provision"),
        ("Provision versions", "SELECT count(*) FROM provision_version"),
        ("Source documents active", "SELECT count(*) FROM document WHERE is_active"),
        ("Pages", "SELECT count(*) FROM page"),
        ("Retrieval chunks (laws)", "SELECT count(*) FROM chunk"),
        ("Law chunks with a bge-m3 vector", "SELECT count(*) FROM chunk WHERE embedding IS NOT NULL"),
        ("Law chunks with an 8B vector", "SELECT count(*) FROM chunk_embedding_gpu"),
        ("Provision references / resolved", "SELECT to_char(count(*),'FM999,999,999') || ' / ' || "
                                            "to_char(count(*) FILTER (WHERE dst_unit_id IS NOT NULL OR (target='schedule' AND dst_instrument_id IS NOT NULL)),'FM999,999,999') "
                                            "FROM provision_reference"),
        ("Scoped definitions", "SELECT count(*) FROM provision_definition"),
        ("Law aliases", "SELECT count(*) FROM law_alias"),
        ("Judgments released", "SELECT count(*) FROM v_release_judgment"),
        ("Judgments released, undated", "SELECT count(*) FROM v_release_judgment WHERE decided_on_basis = 'undated'"),
        ("Judicial cases", "SELECT count(*) FROM judicial_case"),
        ("Judgment paragraphs", "SELECT count(*) FROM judgment_paragraph"),
        ("Judgment chunks / with an 8B vector", "SELECT to_char((SELECT count(*) FROM judgment_chunk),'FM999,999,999') || ' / ' || "
                                                "to_char((SELECT count(*) FROM judgment_chunk_embedding_gpu),'FM999,999,999')"),
        ("Judgment → statute citations / resolved", "SELECT to_char(count(*),'FM999,999,999') || ' / ' || "
                                                    "to_char(count(*) FILTER (WHERE resolution='resolved'),'FM999,999,999') FROM judgment_statute_reference"),
        ("Reporter citations indexed", "SELECT count(*) FROM reporter_citation"),
        ("Generation runs recorded (INV-3)", "SELECT count(*) FROM generation_run"),
    ]
    rows = []
    for label, sql in figs:
        try:
            cur.execute("SAVEPOINT f")
            v = one(cur, sql)[0]
            rows.append((label, f"{v:,}" if isinstance(v, int) else v))
        except Exception as e:  # a figure whose column moved is reported, not fatal
            cur.execute("ROLLBACK TO SAVEPOINT f")
            rows.append((label, f"(not read: {type(e).__name__}: {str(e).splitlines()[0]})"))
    L += table(["Figure", "Count"], rows)
    L += table(["Court", "Judgments released"], [(c_, f"{n:,}") for c_, n in
               q(cur, "SELECT j.court_code || ' — ' || c.name, count(*) FROM v_release_judgment j JOIN court c ON c.code=j.court_code "
                      "GROUP BY 1 ORDER BY 2 DESC")])
    L += table(["Embedding generation", "Model", "Dims", "Quantisation", "Active"],
               q(cur, "SELECT id, model, dims, quantization, active FROM embedding_generation ORDER BY id"))

    # ---- 3. Space
    rels = q(cur, """
        SELECT c.oid, c.relname, c.relkind, c.relispartition,
               pg_relation_size(c.oid), pg_indexes_size(c.oid),
               coalesce(pg_total_relation_size(c.reltoastrelid),0), pg_total_relation_size(c.oid),
               greatest(c.reltuples,0)::bigint, s.n_dead_tup, s.n_live_tup,
               coalesce(s.last_autovacuum, s.last_vacuum)::timestamp(0), coalesce(s.last_autoanalyze, s.last_analyze)::timestamp(0),
               (SELECT p.relname FROM pg_inherits i JOIN pg_class p ON p.oid=i.inhparent WHERE i.inhrelid=c.oid)
          FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          LEFT JOIN pg_stat_user_tables s ON s.relid=c.oid
         WHERE n.nspname='public' AND c.relkind IN ('r','m','p')
         ORDER BY pg_total_relation_size(c.oid) DESC""")
    heap = sum(r[4] for r in rels); idx = sum(r[5] for r in rels); toast = sum(r[6] for r in rels)
    L += ["## 3. Space", ""]
    L += table(["Part", "Size", "Share"], [
        ("Table data (heap)", mb(heap), f"{100 * heap / size:.1f}%"),
        ("Indexes", mb(idx), f"{100 * idx / size:.1f}%"),
        ("TOAST (long values)", mb(toast), f"{100 * toast / size:.1f}%"),
        ("Catalogue, free space map, other", mb(size - heap - idx - toast), f"{100 * (size - heap - idx - toast) / size:.1f}%"),
        ("**Database**", f"**{mb(size)}**", "100%"),
    ])
    # partitions rolled up under their parent
    roll = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for r in rels:
        if r[13]:
            a = roll[r[13]]
            for i, v in enumerate((r[4], r[5], r[6], r[7], r[8])):
                a[i] += v
            a[5] += 1
    L += ["### Every table and materialized view, largest first", "",
          "Rows are the planner's estimate. Partitioned tables are shown once with their partitions summed; the partitions "
          "follow in their own table. Dead % is dead rows over live + dead since the last vacuum.", ""]
    body = []
    for r in rels:
        if r[3]:
            continue
        name, kind = r[1], KIND[r[2]]
        if r[2] == "p":
            h, i_, t, tot, rows_, n = roll[name]
            body.append((f"`{name}`", f"{kind} ({n} partitions)", f"{rows_:,}", mb(h), mb(i_ + r[5]), mb(t), mb(tot + r[7]), "", "", ""))
            continue
        dead = f"{100 * r[9] / (r[9] + r[10]):.1f}" if r[9] is not None and (r[9] + r[10]) else ""
        body.append((f"`{name}`", kind, f"{r[8]:,}", mb(r[4]), mb(r[5]), mb(r[6]), mb(r[7]), dead, r[11] or "", r[12] or ""))
    body.sort(key=lambda b: -float(b[6].split()[0].replace(",", "")) * {"B": 1, "kB": 1e3, "MB": 1e6, "GB": 1e9}[b[6].split()[1]])
    L += table(["Relation", "Kind", "Rows", "Heap", "Indexes", "TOAST", "Total", "Dead %", "Vacuumed", "Analyzed"], body)
    prt = [(f"`{r[1]}`", f"`{r[13]}`", f"{r[8]:,}", mb(r[4]), mb(r[5]), mb(r[7])) for r in rels if r[3]]
    if prt:
        L += ["### Partitions", ""]
        L += table(["Partition", "Of", "Rows", "Heap", "Indexes", "Total"], sorted(prt, key=lambda x: x[0]))

    # ---- 4. Health
    L += ["## 4. Health", ""]
    inv = one(cur, "SELECT count(*) FILTER (WHERE NOT indisvalid), count(*) FILTER (WHERE NOT indisready), count(*) FROM pg_index")
    unval = q(cur, "SELECT conrelid::regclass::text, conname FROM pg_constraint WHERE NOT convalidated")
    act = q(cur, "SELECT pid, state, age(now(), xact_start)::text, left(regexp_replace(query,'\\s+',' ','g'),100) "
                 "FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND state<>'idle'")
    L += table(["Check", "Result"], [
        ("Indexes (all schemas, incl. catalogue)", f"{inv[2]:,}; invalid {inv[0]}, not ready {inv[1]}"),
        ("Constraints not validated", ", ".join(f"{a}.{b}" for a, b in unval) or "none"),
        ("Other sessions working", len(act)),
    ])
    if act:
        L += table(["pid", "State", "Transaction age", "Query"], act)
    dead = [(f"`{r[1]}`", f"{r[9]:,}", f"{100 * r[9] / (r[9] + r[10]):.1f}%", r[11] or "never")
            for r in rels if r[9] and r[9] > 50_000]
    L += ["Tables with more than 50,000 dead rows (autovacuum reclaims them; a VACUUM before an export makes it smaller):", ""]
    L += table(["Table", "Dead rows", "Dead %", "Last vacuum"], sorted(dead, key=lambda x: -int(x[1].replace(",", "")))) if dead else ["none", ""]
    unused = q(cur, """SELECT s.indexrelname || CASE WHEN am.amname = 'bm25' THEN ' (BM25: searched through pg_search''s own scan, '
                              || 'which this counter may not see)' ELSE '' END, s.relname, pg_relation_size(s.indexrelid)
                         FROM pg_stat_user_indexes s JOIN pg_index i ON i.indexrelid=s.indexrelid
                         JOIN pg_class ic ON ic.oid=s.indexrelid JOIN pg_am am ON am.oid=ic.relam
                        WHERE s.idx_scan = 0 AND NOT i.indisunique AND NOT i.indisprimary
                          AND pg_relation_size(s.indexrelid) > 50*1024*1024 ORDER BY 3 DESC""")
    reset = one(cur, "SELECT stats_reset::timestamp(0) FROM pg_stat_database WHERE datname=current_database()")[0]
    L += [f"Indexes over 50 MB never scanned since statistics were reset ({reset or 'never reset'}) — candidates to review, "
          "not to drop: an index serving a rare audit or a one-time rebuild reads as unused here:", ""]
    L += table(["Index", "Table", "Size"], [(f"`{a}`", f"`{b}`", mb(c)) for a, b, c in unused]) if unused else ["none", ""]
    rls = q(cur, """SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                           (SELECT count(*) FROM pg_policy p WHERE p.polrelid=c.oid)
                      FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                     WHERE n.nspname='public' AND (c.relrowsecurity OR c.relforcerowsecurity) ORDER BY 1""")
    L += ["Row-level security (docs/11: FORCE, not only ENABLE):", ""]
    L += table(["Table", "Enabled", "Forced", "Policies"], [(f"`{a}`", b, c, d) for a, b, c, d in rls]) if rls else ["none", ""]
    roles = q(cur, """SELECT r.rolname, r.rolsuper, r.rolcanlogin, r.rolbypassrls,
                             (SELECT count(DISTINCT table_name) FROM information_schema.role_table_grants g
                               WHERE g.grantee=r.rolname AND g.table_schema='public')
                        FROM pg_roles r WHERE r.rolname NOT LIKE 'pg\\_%' ORDER BY 1""")
    L += ["Roles:", ""]
    L += table(["Role", "Superuser", "Can log in", "Bypasses RLS", "Tables/views granted in public"], roles)

    # ---- 5. Migrations
    L += ["## 5. Migrations", "", f"{mig_n} applied, in order. File names are the migration's subject.", ""]
    mrows = q(cur, "SELECT version, left(sha256,12), applied_at::timestamp(0) FROM schema_migration ORDER BY version")
    L += ["<details><summary>All applied migrations</summary>", ""]
    L += table(["Version", "sha256 (first 12)", "Applied"], mrows)
    L += ["</details>", ""]

    # ---- 6. Full schema
    L += ["## 6. Full schema", "",
          "Every table in `public`: its columns, constraints, indexes, triggers and comment; then every view and "
          "materialized view with its columns and definition; then the functions. Partitions share their parent's "
          "columns and are listed in §3.", ""]
    comments = dict(q(cur, """SELECT c.relname, obj_description(c.oid,'pg_class') FROM pg_class c
                               JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'"""))
    cols = defaultdict(list)
    for rel, name, typ, notnull, default, num, com in q(cur, """
            SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                   pg_get_expr(d.adbin, d.adrelid), a.attnum, col_description(c.oid, a.attnum)
              FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace
              LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
             WHERE n.nspname='public' AND a.attnum>0 AND NOT a.attisdropped AND c.relkind IN ('r','p','v','m')
             ORDER BY c.relname, a.attnum"""):
        cols[rel].append((name, typ, notnull, default, com))
    cons = defaultdict(list)
    for rel, name, ctype, df in q(cur, """SELECT c.relname, k.conname, k.contype, pg_get_constraintdef(k.oid)
                                             FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
                                             JOIN pg_namespace n ON n.oid=c.relnamespace
                                            WHERE n.nspname='public' AND NOT c.relispartition ORDER BY 1, 3, 2"""):
        cons[rel].append((name, {"p": "primary key", "u": "unique", "f": "foreign key", "c": "check", "x": "exclusion",
                                 "t": "trigger", "n": "not null"}.get(ctype, ctype), df))
    idxs = defaultdict(list)
    for rel, name, df, sz, valid in q(cur, """SELECT c.relname, i.relname, pg_get_indexdef(x.indexrelid),
                                                     pg_relation_size(x.indexrelid), x.indisvalid
                                                FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid
                                                JOIN pg_class c ON c.oid=x.indrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                                               WHERE n.nspname='public' AND NOT c.relispartition ORDER BY 1, 2"""):
        idxs[rel].append((name, df, sz, valid))
    trg = defaultdict(list)
    for rel, name, df in q(cur, """SELECT c.relname, t.tgname, pg_get_triggerdef(t.oid) FROM pg_trigger t
                                     JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                                    WHERE n.nspname='public' AND NOT t.tgisinternal AND NOT c.relispartition ORDER BY 1, 2"""):
        trg[rel].append((name, df))
    pol = defaultdict(list)
    for rel, name, cmd, roles_, using, check in q(cur, """SELECT c.relname, p.polname, p.polcmd,
                                                             array_to_string(ARRAY(SELECT rolname FROM pg_roles WHERE oid = ANY(p.polroles)), ','),
                                                             pg_get_expr(p.polqual, p.polrelid), pg_get_expr(p.polwithcheck, p.polrelid)
                                                        FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid ORDER BY 1, 2"""):
        pol[rel].append((name, cmd, roles_, using, check))

    tables = sorted(r[1] for r in rels if r[2] in ("r", "p") and not r[3])
    L += [f"### Tables ({len(tables)})", ""]
    L += ["Index: " + " · ".join(f"[`{t}`](#table-{t.replace('_', '-')})" for t in tables), ""]
    for t in tables:
        L += [f"<a id=\"table-{t.replace('_', '-')}\"></a>", f"#### `{t}`", ""]
        if comments.get(t):
            L += [comments[t], ""]
        L += table(["Column", "Type", "Null", "Default", "Comment"],
                   [(f"`{n}`", ty, "not null" if nn else "", f"`{d}`" if d else "", c or "") for n, ty, nn, d, c in cols[t]])
        if cons[t]:
            L += table(["Constraint", "Kind", "Definition"], [(f"`{n}`", k_, f"`{d}`") for n, k_, d in cons[t]])
        if idxs[t]:
            L += table(["Index", "Size", "Definition"],
                       [(f"`{n}`" + ("" if v else " **INVALID**"), mb(s), f"`{d.split(' USING ', 1)[-1]}`") for n, d, s, v in idxs[t]])
        if trg[t]:
            L += table(["Trigger", "Definition"], [(f"`{n}`", f"`{d}`") for n, d in trg[t]])
        if pol[t]:
            L += table(["Policy", "Command", "Roles", "Using", "With check"],
                       [(f"`{a}`", {"r": "SELECT", "a": "INSERT", "w": "UPDATE", "d": "DELETE", "*": "ALL"}.get(b, b), c, d or "", e or "")
                        for a, b, c, d, e in pol[t]])

    views = q(cur, """SELECT c.relname, c.relkind, pg_get_viewdef(c.oid, true) FROM pg_class c
                       JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('v','m') ORDER BY 2 DESC, 1""")
    L += [f"### Views and materialized views ({len(views)})", ""]
    for name, kind, df in views:
        L += [f"#### `{name}` — {KIND[kind]}", ""]
        if comments.get(name):
            L += [comments[name], ""]
        L += ["Columns: " + ", ".join(f"`{n}` {ty}" for n, ty, *_ in cols[name]), ""]
        if kind == "m" and idxs[name]:
            L += table(["Index", "Size", "Definition"], [(f"`{n}`", mb(s), f"`{d.split(' USING ', 1)[-1]}`") for n, d, s, v in idxs[name]])
        L += ["<details><summary>Definition</summary>", "", "```sql", (df or "").strip(), "```", "", "</details>", ""]

    funcs = q(cur, """SELECT p.proname, pg_get_function_identity_arguments(p.oid), pg_get_function_result(p.oid), l.lanname,
                             obj_description(p.oid,'pg_proc')
                        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
                       WHERE n.nspname='public' AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid=p.oid AND d.deptype='e')
                       ORDER BY 1, 2""")
    L += [f"### Functions ({len(funcs)})", ""]
    L += table(["Function", "Arguments", "Returns", "Language", "Comment"], [(f"`{a}`", b, c, d, e or "") for a, b, c, d, e in funcs])
    enums = q(cur, """SELECT t.typname, string_agg(e.enumlabel, ' · ' ORDER BY e.enumsortorder)
                        FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid JOIN pg_namespace n ON n.oid=t.typnamespace
                       WHERE n.nspname='public' GROUP BY 1 ORDER BY 1""")
    L += [f"### Enum types ({len(enums)})", ""]
    L += table(["Type", "Values, in order"], [(f"`{a}`", b) for a, b in enums])
    seqs = q(cur, """SELECT s.sequencename, s.last_value, s.max_value FROM pg_sequences s WHERE s.schemaname='public' ORDER BY 1""")
    L += [f"### Sequences ({len(seqs)})", ""]
    L += table(["Sequence", "Last value", "Used of max"],
               [(f"`{a}`", f"{b:,}" if b is not None else "unused", f"{100 * (b or 0) / c:.6f}%") for a, b, c in seqs])
    return L


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "docs" / "DATABASE-STATE.md"))
    a = ap.parse_args()
    with connect() as c, c.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SET LOCAL statement_timeout = 0")
        lines = build(cur)
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(lines):,} lines, {Path(a.out).stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
