"""The engine's SQLite store: <JARVIS_HOME>\\data\\jarvis.db, opened only through the data-root guard.

Contract (Phase 0 f.5, D24 Step 2 item 6): WAL journal, synchronous=FULL, integrity_check (a failure
refuses to open), a schema_version table, ordered migrations in one transaction, and every connection
closed by its user (Store.connect() is a context manager).
v1.1.32 (D146, speed): integrity_check runs at the first open of the file in each process, again whenever
the database file changed on disk (identity, size or modified time) and at least every INTEGRITY_MAX_AGE_S;
a failure still refuses the open and is never remembered as verified. The full check (CHECK constraints too)
runs at the first open, for a replaced file (new identity) and at the maximum age; the same file changed only
in size or time since (a WAL checkpoint) gets the structure check (pages, b-trees, indexes; ~0.09 s instead
of ~0.6 s), with the constraints enforced again before the connection is used. (It cost about 0.63 s per open on
CJ's 30 MB database and did not overlap: every dashboard GET paid it.) migrate() reads the schema version
without a lock first and takes BEGIN IMMEDIATE only when a migration is due, so an open no longer waits
for another writer; the WAL switch is skipped when the file is already WAL. Every guard check below
still runs on every open.

The action log is append-only at the application/SQL level (triggers refuse UPDATE, DELETE and an
INSERT that reuses an existing id, so INSERT OR REPLACE, REPLACE and upserts are refused; every
connection sets recursive_triggers). A same-user program controlling the DB file (dropping the
triggers, or replacing the file) is out of scope (D27).
The guard runs before the data folder is created and again right before sqlite3.connect, and it
checks the database file and its sidecars too (audit S2-1, see Store.open).
"""
import contextlib
import sqlite3
import os
import threading
import time

from . import dataroot

DB_NAME = "jarvis.db"
OUTCOMES = ("in_flight", "ok", "timeout", "network_error", "auth_error", "rate_limited", "http_error",
            "bad_response", "spawn_error", "nonzero_exit", "abandoned", "refused_paused", "refused_config",
            "refused_class", "refused_disabled", "refused_spend", "refused_no_key", "refused_cap",
            "key_present_blocked")

_OUTCOME_SQL = ", ".join("'%s'" % o for o in OUTCOMES)
# Step 3 action log (STEP3_DESIGN section 5): fixed kinds and actors; 'invalid' marks a refused label.
# Migration 2 keeps the Step 3 lists; migration 5 rebuilds the table once with the Step 4 additions.
_KINDS_V2 = ("core_start", "core_stop", "start", "stop", "exit", "restart", "refuse", "failed", "pause", "resume",
             "held", "policy_denial", "job_run", "job_skip", "health", "watch", "run", "alert")
_ACTORS_V2 = ("core", "supervisor", "scheduler", "cj_cli", "cj_gui", "service", "invalid")
_KINDS_V5 = _KINDS_V2 + ("deliver", "ack", "escalate", "setting", "task", "heartbeat", "digest")
ACTION_KINDS = _KINDS_V5 + ("approval",)  # migration 6 (Step 5): approval-queue state changes and refusals
ACTION_ACTORS = _ACTORS_V2[:-1] + ("cj_phone", "alerts", "invalid")
APPROVAL_STATES = ("new", "waiting_for_ai", "ready_for_review", "approved", "rejected", "held")
_APPROVAL_ACTIONS_V6 = ("outreach_draft",)
APPROVAL_ACTIONS = _APPROVAL_ACTIONS_V6 + ("research_idea",)  # migration 11 (D33 part 9)
CJ_ACTORS = ("cj_cli", "cj_gui")
GRANT_TOOLS = ("read_folders", "write_output", "notify_cj", "create_task", "create_approval", "fetch_public_url",
               "web_search", "web_fetch", "use_ai", "manage_agents", "gmail", "memory_query",
               "mcp",  # v1.1.37 (D154): tools on CJ-registered MCP servers, one scope entry per server/tool
               "memory_propose")  # v1.1.38 (D154 / D155): an agent PROPOSES a fact; only CJ's click on a card makes it one
# What a gmail grant's scope may allow: reads, a bounded classify scan, proposing a batch CJ reviews,
# and (v1.1.20, D99 rows 7-8, D96) four reversible ops a granted agent runs itself, journaled with
# undo: label / unlabel a fixed JARVIS/* label, archive, mark read. v1.1.26 (D128) adds move_spam: ONLY spam-filter,
# ONLY in the fixed spam sweep, add SPAM + remove INBOX (permissions.SPAM_MOVE_*), exact undo. mark_spam and trash are
# propose-only (Gmail purges Spam and Trash): they make a preview that only CJ's click executes.
# v1.1.36 (D153) adds send_to_me: an email to CJ's OWN Gmail address only (self_send.py), on a grant CJ gives.
# v1.1.42 (D169) adds send_to_trusted: ONE address on CJ's trusted list (freedoms.py), held 2 minutes with Undo
# (trusted_send.py), on a grant CJ gives. There is no send to anyone else, forward or delete op.
GMAIL_READ_OPS = ("status", "search", "read", "thread", "classify", "scan")
GMAIL_CHANGE_OPS = ("label", "unlabel", "archive", "mark_read", "move_spam")
GMAIL_PROPOSE_OPS = ("propose", "mark_spam", "trash")
GMAIL_OPS = GMAIL_READ_OPS + ("propose",) + GMAIL_CHANGE_OPS + ("mark_spam", "trash") + ("draft", "propose_send") + ("send_to_me",) + ("send_to_trusted",)
DELIVERY_CHANNELS = ("email", "push")
_DELIVERY_OUTCOMES_V5 = ("sent", "failed", "network_error", "auth_error", "http_error", "timeout", "bad_response",
                         "refused_recipient", "no_secret", "no_channel", "held_quiet", "held_live", "held_rate")
_DELIVERY_OUTCOMES_V12 = _DELIVERY_OUTCOMES_V5 + ("certificate_error",)
DELIVERY_OUTCOMES = _DELIVERY_OUTCOMES_V12 + ('held_muted',)


def _sql_list(items):
    return ", ".join("'%s'" % k for k in items)


def _action_log_table(name, kinds, actors):
    return """CREATE TABLE %s (
          id           INTEGER PRIMARY KEY,
          ts           TEXT    NOT NULL,
          kind         TEXT    NOT NULL CHECK (kind IN (%s)),
          node         TEXT    NOT NULL,
          actor        TEXT    NOT NULL CHECK (actor IN (%s)),
          code         TEXT    NOT NULL DEFAULT '',
          detail       TEXT    NOT NULL DEFAULT '',
          exit_code    INTEGER,
          duration_ms  INTEGER,
          count        INTEGER
        )""" % (name, _sql_list(kinds), _sql_list(actors))


def _append_only(table):
    """Triggers: no UPDATE, no DELETE, and no INSERT that reuses an id (REPLACE / upsert, audit S3-3)."""
    return ["CREATE TRIGGER %s_no_update BEFORE UPDATE ON %s BEGIN SELECT RAISE(ABORT, '%s is append-only'); END"
            % (table, table, table),
            "CREATE TRIGGER %s_no_delete BEFORE DELETE ON %s BEGIN SELECT RAISE(ABORT, '%s is append-only'); END"
            % (table, table, table),
            "CREATE TRIGGER %s_no_replace BEFORE INSERT ON %s WHEN EXISTS (SELECT 1 FROM %s WHERE id = NEW.id) "
            "BEGIN SELECT RAISE(ABORT, '%s is append-only'); END" % (table, table, table, table)]
MIGRATIONS = [
    (1, [
        """CREATE TABLE call_log (
          id             INTEGER PRIMARY KEY,
          call_id        TEXT    NOT NULL,
          attempt_no     INTEGER NOT NULL,
          ts_start       TEXT    NOT NULL,
          ts_end         TEXT,
          day            TEXT    NOT NULL,
          agent          TEXT    NOT NULL,
          ancestors      TEXT    NOT NULL DEFAULT '',
          lane           TEXT    NOT NULL,
          data_class     TEXT    NOT NULL CHECK (data_class IN ('public', 'sensitive')),
          purpose        TEXT    NOT NULL,
          caller         TEXT    NOT NULL,
          provider       TEXT,
          provider_kind  TEXT,
          model          TEXT,
          outcome        TEXT    NOT NULL CHECK (outcome IN (%s)),
          spawned        INTEGER NOT NULL DEFAULT 0 CHECK (spawned IN (0, 1)),
          http_status    INTEGER,
          latency_ms     INTEGER,
          tokens_in      INTEGER,
          tokens_out     INTEGER,
          cost_usd       REAL,
          prompt_chars   INTEGER,
          prompt_sha256  TEXT
        )""" % _OUTCOME_SQL,
        "CREATE INDEX call_log_cap ON call_log (day, agent, lane)",
        "CREATE INDEX call_log_call ON call_log (call_id)",
        "CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT NOT NULL, ts TEXT NOT NULL)",
    ]),
    (2, [  # Step 3: action log (append-only), held approvals, alert records, runtime status
        _action_log_table("action_log", _KINDS_V2, _ACTORS_V2),
        "CREATE INDEX action_log_node ON action_log (node, id)",
        "CREATE TRIGGER action_log_no_update BEFORE UPDATE ON action_log BEGIN SELECT RAISE(ABORT, 'action_log is append-only'); END",
        "CREATE TRIGGER action_log_no_delete BEFORE DELETE ON action_log BEGIN SELECT RAISE(ABORT, 'action_log is append-only'); END",
        """CREATE TABLE held_approval (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, node TEXT NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL,
          fingerprint TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'held' CHECK (state IN ('held'))
        )""",
        """CREATE TABLE alert (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, node TEXT NOT NULL, code TEXT NOT NULL,
          level TEXT NOT NULL CHECK (level IN ('info', 'warn', 'critical')), delivered INTEGER NOT NULL DEFAULT 0
        )""",
        """CREATE TABLE runtime_status (
          node TEXT PRIMARY KEY, state TEXT NOT NULL, pid INTEGER, restarts INTEGER NOT NULL DEFAULT 0,
          last_exit INTEGER, ts TEXT NOT NULL
        )""",
    ]),
    (3, [  # Step 3: scheduler state (STEP3_DESIGN section 6); times are Unix seconds
        """CREATE TABLE schedule_state (
          job TEXT PRIMARY KEY, next_due REAL NOT NULL, last_run REAL, runs INTEGER NOT NULL DEFAULT 0,
          failures INTEGER NOT NULL DEFAULT 0, skipped INTEGER NOT NULL DEFAULT 0, total_ms INTEGER NOT NULL DEFAULT 0,
          last_outcome TEXT
        )""",
    ]),
    (4, [  # audit S3-3: INSERT OR REPLACE / REPLACE / upsert must not overwrite an existing log row
        "CREATE TRIGGER action_log_no_replace BEFORE INSERT ON action_log "
        "WHEN EXISTS (SELECT 1 FROM action_log WHERE id = NEW.id) "
        "BEGIN SELECT RAISE(ABORT, 'action_log is append-only'); END",
    ]),
    (5, [  # Step 4 (STEP4_DESIGN section 2): new log kinds/actors (one rebuild, every row and id kept),
           # alert delivery state, the delivery record and proposed-fix tasks
        _action_log_table("action_log_v5", _KINDS_V5, ACTION_ACTORS),
        "INSERT INTO action_log_v5 (id, ts, kind, node, actor, code, detail, exit_code, duration_ms, count) "
        "SELECT id, ts, kind, node, actor, code, detail, exit_code, duration_ms, count FROM action_log ORDER BY id",
        "DROP TABLE action_log",  # its triggers go first, so the copy above is the only change to its rows
        "ALTER TABLE action_log_v5 RENAME TO action_log",
        "CREATE INDEX action_log_node ON action_log (node, id)",
    ] + _append_only("action_log") + [
        "ALTER TABLE alert ADD COLUMN key TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE alert ADD COLUMN state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'acked', 'closed'))",
        "ALTER TABLE alert ADD COLUMN count INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE alert ADD COLUMN last_ts TEXT",
        "ALTER TABLE alert ADD COLUMN tried TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE alert ADD COLUMN ack_hash TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE alert ADD COLUMN acked_ts TEXT",
        "ALTER TABLE alert ADD COLUMN acked_by TEXT",
        "ALTER TABLE alert ADD COLUMN email_ts TEXT",
        "ALTER TABLE alert ADD COLUMN push_ts TEXT",
        "ALTER TABLE alert ADD COLUMN escalations INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE alert ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE alert ADD COLUMN held TEXT NOT NULL DEFAULT ''",
        "CREATE INDEX alert_key ON alert (key, id)",
        """CREATE TABLE alert_delivery (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, alert_id INTEGER NOT NULL,
          channel TEXT NOT NULL CHECK (channel IN (%s)), outcome TEXT NOT NULL CHECK (outcome IN (%s)),
          detail TEXT NOT NULL DEFAULT ''
        )""" % (_sql_list(DELIVERY_CHANNELS), _sql_list(_DELIVERY_OUTCOMES_V5)),
        "CREATE INDEX alert_delivery_channel ON alert_delivery (channel, ts)",
    ] + _append_only("alert_delivery") + [
        """CREATE TABLE task (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, node TEXT NOT NULL,
          kind TEXT NOT NULL CHECK (kind IN ('proposed_fix')), title TEXT NOT NULL, body TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'done')), alert_id INTEGER, closed_ts TEXT
        )""",
    ]),
    (6, [  # Step 5 (STEP5_DESIGN): the "approval" log kind (one more rebuild, every row and id kept), the
           # approval queue with its append-only history, the team's prospects, work orders and AI budget
        _action_log_table("action_log_v6", ACTION_KINDS, ACTION_ACTORS),
        "INSERT INTO action_log_v6 (id, ts, kind, node, actor, code, detail, exit_code, duration_ms, count) "
        "SELECT id, ts, kind, node, actor, code, detail, exit_code, duration_ms, count FROM action_log ORDER BY id",
        "DROP TABLE action_log",
        "ALTER TABLE action_log_v6 RENAME TO action_log",
        "CREATE INDEX action_log_node ON action_log (node, id)",
    ] + _append_only("action_log") + [
        """CREATE TABLE prospect (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, key TEXT NOT NULL UNIQUE, name TEXT NOT NULL, url TEXT NOT NULL,
          area TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '', score INTEGER NOT NULL DEFAULT 0,
          reasons TEXT NOT NULL DEFAULT '[]', facts TEXT NOT NULL DEFAULT '{}',
          state TEXT NOT NULL CHECK (state IN ('flagged', 'not_weak', 'unreachable')), work_id INTEGER
        )""",
        """CREATE TABLE approval_item (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, prospect_id INTEGER, node TEXT NOT NULL,
          action TEXT NOT NULL CHECK (action IN (%s)), destination TEXT NOT NULL,
          payload TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
          state TEXT NOT NULL CHECK (state IN (%s)), hold_reason TEXT NOT NULL DEFAULT '',
          ai_tries INTEGER NOT NULL DEFAULT 0, ready_ts TEXT, expires_ts TEXT, decided_ts TEXT, decided_by TEXT,
          updated_ts TEXT NOT NULL
        )""" % (_sql_list(_APPROVAL_ACTIONS_V6), _sql_list(APPROVAL_STATES)),
        "CREATE UNIQUE INDEX approval_item_prospect ON approval_item (prospect_id)",
        "CREATE INDEX approval_item_state ON approval_item (state, id)",
        # a decided item never changes again, and only CJ (CLI or GUI) can decide one
        "CREATE TRIGGER approval_item_final BEFORE UPDATE ON approval_item WHEN OLD.state IN ('approved', 'rejected') "
        "BEGIN SELECT RAISE(ABORT, 'a decided approval item is final'); END",
        "CREATE TRIGGER approval_item_cj_only BEFORE UPDATE OF state ON approval_item "
        "WHEN NEW.state IN ('approved', 'rejected') AND (NEW.decided_by IS NULL OR NEW.decided_by NOT IN (%s)) "
        "BEGIN SELECT RAISE(ABORT, 'only CJ decides an approval item'); END" % _sql_list(CJ_ACTORS),
        "CREATE TRIGGER approval_item_born_new BEFORE INSERT ON approval_item WHEN NEW.state != 'new' "
        "BEGIN SELECT RAISE(ABORT, 'an approval item starts as new'); END",
        """CREATE TABLE approval_history (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, item_id INTEGER NOT NULL, from_state TEXT NOT NULL,
          to_state TEXT NOT NULL, actor TEXT NOT NULL, code TEXT NOT NULL DEFAULT '', payload_sha256 TEXT NOT NULL DEFAULT ''
        )""",
        "CREATE INDEX approval_history_item ON approval_history (item_id, id)",
    ] + _append_only("approval_history") + [
        """CREATE TABLE team_work (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, team TEXT NOT NULL, worker TEXT NOT NULL,
          kind TEXT NOT NULL CHECK (kind IN ('search', 'build')), args TEXT NOT NULL DEFAULT '{}',
          state TEXT NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'claimed', 'done', 'failed')),
          attempts INTEGER NOT NULL DEFAULT 0, claimed_ts TEXT, finished_ts TEXT, result TEXT NOT NULL DEFAULT ''
        )""",
        "CREATE INDEX team_work_worker ON team_work (worker, state, id)",
        """CREATE TABLE team_ai_use (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, day TEXT NOT NULL, node TEXT NOT NULL, chain TEXT NOT NULL,
          outcome TEXT NOT NULL DEFAULT 'reserved'
        )""",
        "CREATE INDEX team_ai_use_day ON team_ai_use (day, node)",
    ]),
    (7, [  # D33 part 1, hardening H2: an approval item is kept for good (a REPLACE's delete is refused too)
        "CREATE TRIGGER approval_item_no_delete BEFORE DELETE ON approval_item "
        "BEGIN SELECT RAISE(ABORT, 'approval items are kept'); END",
    ]),
    (8, [  # D33 part 4: memory, import staging and a plain token index (FTS5 is added by memory.ensure_index)
        """CREATE TABLE memory (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, updated_ts TEXT NOT NULL, source TEXT NOT NULL,
          data_class TEXT NOT NULL CHECK (data_class IN ('public', 'sensitive')), title TEXT NOT NULL DEFAULT '',
          text TEXT NOT NULL, staging_id INTEGER
        )""",
        """CREATE TABLE memory_staging (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, source TEXT NOT NULL,
          data_class TEXT NOT NULL CHECK (data_class IN ('public', 'sensitive')), title TEXT NOT NULL DEFAULT '',
          text TEXT NOT NULL, findings TEXT NOT NULL DEFAULT '[]', preview TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'staged' CHECK (state IN ('staged', 'merged', 'rejected')),
          decided_by TEXT, decided_ts TEXT, decision TEXT
        )""",
        "CREATE INDEX memory_staging_state ON memory_staging (state, id)",
        "CREATE TABLE memory_terms (term TEXT NOT NULL, memory_id INTEGER NOT NULL, PRIMARY KEY (term, memory_id))",
        # a staged item is merged or rejected by CJ only, once
        "CREATE TRIGGER memory_staging_final BEFORE UPDATE ON memory_staging WHEN OLD.state != 'staged' "
        "BEGIN SELECT RAISE(ABORT, 'a decided staging item is final'); END",
        "CREATE TRIGGER memory_staging_cj_only BEFORE UPDATE OF state ON memory_staging WHEN NEW.state != 'staged' "
        "AND (NEW.decided_by IS NULL OR NEW.decided_by NOT IN (%s)) "
        "BEGIN SELECT RAISE(ABORT, 'only CJ decides a staging item'); END" % _sql_list(CJ_ACTORS),
    ]),
    (9, [  # D33 part 5: the skills library; imported files live only in the guarded DB, never on disk
        """CREATE TABLE skill (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT NOT NULL, source TEXT NOT NULL,
          tree_sha256 TEXT NOT NULL, reviewed_sha256 TEXT NOT NULL DEFAULT '', findings TEXT NOT NULL DEFAULT '{}',
          state TEXT NOT NULL DEFAULT 'quarantined' CHECK (state IN ('quarantined', 'enabled', 'disabled')),
          imported_ts TEXT NOT NULL, decided_by TEXT, decided_ts TEXT, files INTEGER NOT NULL, bytes INTEGER NOT NULL
        )""",
        """CREATE TABLE skill_file (
          skill_id INTEGER NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL, size INTEGER NOT NULL, content BLOB NOT NULL,
          PRIMARY KEY (skill_id, path)
        )""",
        # enabled only by CJ, and only for exactly the content CJ reviewed
        "CREATE TRIGGER skill_enable_rules BEFORE UPDATE ON skill WHEN NEW.state = 'enabled' AND "
        "(NEW.decided_by IS NULL OR NEW.decided_by NOT IN (%s) OR NEW.reviewed_sha256 != NEW.tree_sha256) "
        "BEGIN SELECT RAISE(ABORT, 'only CJ enables a skill, and only the reviewed content'); END" % _sql_list(CJ_ACTORS),
        "CREATE TRIGGER skill_born_quarantined BEFORE INSERT ON skill WHEN NEW.state != 'quarantined' "
        "BEGIN SELECT RAISE(ABORT, 'an imported skill starts quarantined'); END",
    ]),
    (10, [  # D33 part 6: training runs, versioned, append-only (rollback is a new row)
        """CREATE TABLE training_run (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, node TEXT NOT NULL, version INTEGER,
          state TEXT NOT NULL CHECK (state IN ('refused', 'done', 'rollback')), actor TEXT NOT NULL,
          detail TEXT NOT NULL DEFAULT '', provider TEXT
        )""",
        "CREATE INDEX training_run_node ON training_run (node, id)",
    ] + _append_only("training_run")),
    (11, [  # D33 part 9: research ideas join the approval queue (one rebuild; every row, index and trigger kept)
        """CREATE TABLE approval_item_v11 (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, prospect_id INTEGER, node TEXT NOT NULL,
          action TEXT NOT NULL CHECK (action IN (%s)), destination TEXT NOT NULL,
          payload TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
          state TEXT NOT NULL CHECK (state IN (%s)), hold_reason TEXT NOT NULL DEFAULT '',
          ai_tries INTEGER NOT NULL DEFAULT 0, ready_ts TEXT, expires_ts TEXT, decided_ts TEXT, decided_by TEXT,
          updated_ts TEXT NOT NULL
        )""" % (_sql_list(APPROVAL_ACTIONS), _sql_list(APPROVAL_STATES)),
        "INSERT INTO approval_item_v11 SELECT id, ts, prospect_id, node, action, destination, payload, payload_sha256, "
        "state, hold_reason, ai_tries, ready_ts, expires_ts, decided_ts, decided_by, updated_ts FROM approval_item ORDER BY id",
        "DROP TABLE approval_item",  # its triggers go with it; the copy above is the only change to its rows
        "ALTER TABLE approval_item_v11 RENAME TO approval_item",
        "CREATE UNIQUE INDEX approval_item_prospect ON approval_item (prospect_id)",
        "CREATE INDEX approval_item_state ON approval_item (state, id)",
        "CREATE TRIGGER approval_item_final BEFORE UPDATE ON approval_item WHEN OLD.state IN ('approved', 'rejected') "
        "BEGIN SELECT RAISE(ABORT, 'a decided approval item is final'); END",
        "CREATE TRIGGER approval_item_cj_only BEFORE UPDATE OF state ON approval_item "
        "WHEN NEW.state IN ('approved', 'rejected') AND (NEW.decided_by IS NULL OR NEW.decided_by NOT IN (%s)) "
        "BEGIN SELECT RAISE(ABORT, 'only CJ decides an approval item'); END" % _sql_list(CJ_ACTORS),
        "CREATE TRIGGER approval_item_born_new BEFORE INSERT ON approval_item WHEN NEW.state != 'new' "
        "BEGIN SELECT RAISE(ABORT, 'an approval item starts as new'); END",
        "CREATE TRIGGER approval_item_no_delete BEFORE DELETE ON approval_item "
        "BEGIN SELECT RAISE(ABORT, 'approval items are kept'); END",
    ]),
    (12, [  # A107-02b: a certificate that does not verify is its own delivery outcome (one rebuild;
            # every row and id kept, the index and the append-only triggers re-created)
        """CREATE TABLE alert_delivery_v12 (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, alert_id INTEGER NOT NULL,
          channel TEXT NOT NULL CHECK (channel IN (%s)), outcome TEXT NOT NULL CHECK (outcome IN (%s)),
          detail TEXT NOT NULL DEFAULT ''
        )""" % (_sql_list(DELIVERY_CHANNELS), _sql_list(_DELIVERY_OUTCOMES_V12)),
        "INSERT INTO alert_delivery_v12 SELECT id, ts, alert_id, channel, outcome, detail FROM alert_delivery ORDER BY id",
        "DROP TABLE alert_delivery",  # its index and triggers go with it (a drop fires no delete trigger)
        "ALTER TABLE alert_delivery_v12 RENAME TO alert_delivery",
        "CREATE INDEX alert_delivery_channel ON alert_delivery (channel, ts)",
    ] + _append_only("alert_delivery")),
    (13, [  # D48/D49 (sphere round): standing grants, tool use (rate caps), agent tasks, agents' cards for CJ,
            # and Jarvis Chat's history. New tables only; nothing older changes.
        """CREATE TABLE agent_grant (
          id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)),
          scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL,
          given_by TEXT NOT NULL CHECK (given_by IN (%s)), given_ts TEXT NOT NULL,
          revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), revoked_ts TEXT
        )""" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
        """CREATE TABLE agent_tool_use (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, tool TEXT NOT NULL,
          ok INTEGER NOT NULL CHECK (ok IN (0, 1)), why TEXT NOT NULL DEFAULT ''
        )""",
        "CREATE INDEX agent_tool_use_at ON agent_tool_use (agent, tool, ts)",
        """CREATE TABLE agent_task (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, text TEXT NOT NULL,
          source TEXT NOT NULL CHECK (source IN ('cj_cli', 'cj_gui', 'schedule', 'chat')),
          state TEXT NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'running', 'done', 'failed', 'refused',
                                                                'cancelled', 'dropped')),
          priority INTEGER NOT NULL DEFAULT 0, result TEXT, why TEXT NOT NULL DEFAULT '', started_ts TEXT,
          finished_ts TEXT, steps INTEGER NOT NULL DEFAULT 0
        )""",
        "CREATE INDEX agent_task_state ON agent_task (state, priority, id)",
        """CREATE TABLE agent_card (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('task', 'approval')),
          title TEXT NOT NULL, body TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'done', 'accepted', 'declined')),
          decided_by TEXT, decided_ts TEXT
        )""",
        "CREATE TRIGGER agent_card_cj_decides BEFORE UPDATE ON agent_card WHEN NEW.state != OLD.state AND "
        "(NEW.decided_by IS NULL OR NEW.decided_by NOT IN (%s)) "
        "BEGIN SELECT RAISE(ABORT, 'only CJ decides an agent card'); END" % _sql_list(CJ_ACTORS),
        """CREATE TABLE chat_message (
          id INTEGER PRIMARY KEY, ts TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('user', 'jarvis')),
          text TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'done' CHECK (state IN ('pending', 'done', 'refused')),
          reply_to INTEGER, draft TEXT, draft_state TEXT CHECK (draft_state IS NULL OR draft_state IN
                                                               ('waiting', 'done', 'dismissed', 'refused'))
        )""",
    ]),
    (14, [
        "CREATE TABLE agent_task_v14 (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, text TEXT NOT NULL, "
        "source TEXT NOT NULL CHECK(source IN ('cj_cli','cj_gui','schedule','chat','delegation')), "
        "state TEXT NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','done','failed','refused','cancelled','dropped')), "
        "priority INTEGER NOT NULL DEFAULT 0,result TEXT,why TEXT NOT NULL DEFAULT '',started_ts TEXT,finished_ts TEXT,steps INTEGER NOT NULL DEFAULT 0)",
        "INSERT INTO agent_task_v14 SELECT * FROM agent_task",
        "DROP TABLE agent_task",
        "ALTER TABLE agent_task_v14 RENAME TO agent_task",
        "CREATE INDEX agent_task_state ON agent_task(state,priority,id)",
        "ALTER TABLE agent_grant RENAME TO agent_grant_old",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_old",
        "DROP TABLE agent_grant_old",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
        "CREATE TABLE agent_lifecycle (name TEXT PRIMARY KEY, state TEXT NOT NULL CHECK (state IN ('active','archived','trash')), "
        "created_by TEXT, updated TEXT NOT NULL)",
        "CREATE TABLE agent_link (id INTEGER PRIMARY KEY AUTOINCREMENT, parent TEXT NOT NULL, child TEXT NOT NULL, "
        "active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), created TEXT NOT NULL, owner TEXT NOT NULL, "
        "CHECK(parent != child))",
        "CREATE UNIQUE INDEX agent_link_live ON agent_link(parent,child) WHERE active=1",
        "CREATE TABLE agent_management_policy (parent TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0, "
        "max_children INTEGER NOT NULL DEFAULT 5, max_depth INTEGER NOT NULL DEFAULT 3, max_jobs_day INTEGER NOT NULL DEFAULT 20, "
        "max_queue INTEGER NOT NULL DEFAULT 20, max_calls INTEGER NOT NULL DEFAULT 2)",
        "CREATE TABLE agent_delegation (task_id INTEGER PRIMARY KEY REFERENCES agent_task(id), parent TEXT NOT NULL, "
        "child TEXT NOT NULL, link_id INTEGER NOT NULL REFERENCES agent_link(id), created TEXT NOT NULL, actor TEXT NOT NULL, "
        "max_calls INTEGER NOT NULL, calls INTEGER NOT NULL DEFAULT 0, cancelled INTEGER NOT NULL DEFAULT 0)",
        "CREATE INDEX agent_delegation_parent ON agent_delegation(parent,created)",
        "CREATE TABLE agent_task_control (task_id INTEGER PRIMARY KEY REFERENCES agent_task(id),cancelled INTEGER NOT NULL DEFAULT 0)",
    ]),
    (15, [
        "CREATE TABLE managed_approval (id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL,sha256 TEXT NOT NULL, "
        "created REAL NOT NULL,expires REAL NOT NULL,state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN "
        "('pending','approved','rejected','consumed','expired')),decided_by TEXT,grant_id TEXT)",
        "CREATE TABLE project_dispatch_job (id TEXT PRIMARY KEY,approval_id TEXT NOT NULL UNIQUE REFERENCES managed_approval(id), "
        "payload TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'queued',created REAL NOT NULL,started REAL,finished REAL, "
        "owner TEXT,pid INTEGER,result TEXT,stop_requested INTEGER NOT NULL DEFAULT 0)",
    ]),
    (16, [
        "CREATE TABLE alert_delivery_v16 (id INTEGER PRIMARY KEY,ts TEXT NOT NULL,alert_id INTEGER NOT NULL, "
        "channel TEXT NOT NULL CHECK(channel IN (%s)),outcome TEXT NOT NULL CHECK(outcome IN (%s)),detail TEXT NOT NULL DEFAULT '')" % (_sql_list(DELIVERY_CHANNELS),_sql_list(DELIVERY_OUTCOMES)),
        "INSERT INTO alert_delivery_v16 SELECT * FROM alert_delivery ORDER BY id",
        "DROP TABLE alert_delivery",
        "ALTER TABLE alert_delivery_v16 RENAME TO alert_delivery",
        "CREATE INDEX alert_delivery_channel ON alert_delivery(channel,ts)",
    ] + _append_only('alert_delivery')),
    (17, [
        "CREATE TABLE agent_job_retry (task_id INTEGER PRIMARY KEY REFERENCES agent_task(id),attempts INTEGER NOT NULL DEFAULT 0,not_before REAL NOT NULL DEFAULT 0)",
        "CREATE TABLE agent_job_attempt (id INTEGER PRIMARY KEY,task_id INTEGER NOT NULL REFERENCES agent_task(id),ts REAL NOT NULL,reason TEXT NOT NULL,steps INTEGER NOT NULL)",
    ] + _append_only('agent_job_attempt')),
    (18, ["CREATE TABLE pilot_visit (id INTEGER PRIMARY KEY,day TEXT NOT NULL,url TEXT NOT NULL,ts REAL NOT NULL)",
          "CREATE INDEX pilot_visit_day ON pilot_visit(day)"] + _append_only('pilot_visit')),
    (19, [
        "CREATE TABLE memory_original (id INTEGER PRIMARY KEY,ts TEXT NOT NULL,source TEXT NOT NULL,sha256 TEXT NOT NULL,content BLOB NOT NULL)",
        "ALTER TABLE memory_staging ADD COLUMN import_id INTEGER REFERENCES memory_original(id)",
        "CREATE TABLE memory_revision (id INTEGER PRIMARY KEY,memory_id INTEGER NOT NULL,ts TEXT NOT NULL,actor TEXT NOT NULL,title TEXT NOT NULL,text TEXT NOT NULL)",
    ] + _append_only('memory_original') + _append_only('memory_revision')),
    (20, [
        "CREATE TABLE connected_account (id TEXT PRIMARY KEY,label TEXT NOT NULL,client_id TEXT NOT NULL,permissions TEXT NOT NULL,revision INTEGER NOT NULL,status TEXT NOT NULL,token_ref TEXT)",
        "CREATE TABLE google_connection (state_hash TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES connected_account(id),revision INTEGER NOT NULL,verifier TEXT NOT NULL,redirect_uri TEXT NOT NULL,scopes TEXT NOT NULL,expires REAL NOT NULL,used INTEGER NOT NULL)",
    ]),
    (21, ["CREATE TABLE agent_job_checkpoint(task_id INTEGER PRIMARY KEY REFERENCES agent_task(id),spec_hash TEXT NOT NULL,transcript TEXT NOT NULL,steps INTEGER NOT NULL,tagged TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN ('prompt','planned','tool_pending','complete')),plan TEXT)"]),
    (22, ["CREATE TABLE agent_job_source(id INTEGER PRIMARY KEY,task_id INTEGER NOT NULL REFERENCES agent_task(id),url TEXT NOT NULL,ts REAL NOT NULL)"] + _append_only('agent_job_source')),
    (23, [
        "CREATE TABLE personal_task (id TEXT PRIMARY KEY, title TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', source_type TEXT NOT NULL, source_reference TEXT, due_utc TEXT, timezone TEXT NOT NULL, priority TEXT NOT NULL CHECK(priority IN ('low','normal','high')), status TEXT NOT NULL CHECK(status IN ('open','snoozed','completed','dismissed')), created_at TEXT NOT NULL, updated_at TEXT NOT NULL, reminder_utc TEXT, snoozed_until TEXT, reminder_dismissed INTEGER NOT NULL DEFAULT 0, active_dedupe TEXT)",
        "CREATE UNIQUE INDEX personal_task_active_dedupe ON personal_task(active_dedupe) WHERE active_dedupe IS NOT NULL",
        "CREATE INDEX personal_task_due ON personal_task(status,due_utc)",
        "CREATE TABLE personal_task_delivery (task_id TEXT NOT NULL REFERENCES personal_task(id), reminder_utc TEXT NOT NULL, delivered_at TEXT NOT NULL, PRIMARY KEY(task_id,reminder_utc))",
        "CREATE TABLE personal_task_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    ]),
    (24, ["CREATE TABLE local_context_settings (id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL,updated_at TEXT NOT NULL)" ]),
    (25, [
        "CREATE TABLE notification (id TEXT PRIMARY KEY, priority TEXT NOT NULL CHECK(priority IN ('low','normal','high','critical')), category TEXT NOT NULL, source TEXT NOT NULL, source_key TEXT NOT NULL, title TEXT NOT NULL, explanation TEXT NOT NULL, source_state TEXT NOT NULL CHECK(source_state IN ('current','stale','unavailable','resolved','error')), created_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, read_at TEXT, snoozed_until TEXT, dismissed_at TEXT, resolved_at TEXT, duplicate_count INTEGER NOT NULL DEFAULT 1)",
        "CREATE INDEX notification_feed ON notification(dismissed_at,created_at DESC)",
        "CREATE INDEX notification_source ON notification(source,source_key,source_state)",
        "CREATE TABLE notification_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)",
        "INSERT INTO notification(id,priority,category,source,source_key,title,explanation,source_state,created_at,last_seen_at,read_at,duplicate_count) SELECT 'legacy-alert-'||id,CASE level WHEN 'critical' THEN 'critical' WHEN 'warn' THEN 'high' ELSE 'normal' END,'system','system_monitor','legacy-alert-'||id,'System alert: '||code,'Existing '||level||' alert for '||node,'current',ts,COALESCE(last_ts,ts),NULL,count FROM alert WHERE state='open'",
    ]),
    (26, [
        "CREATE TABLE command_palette_settings (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL, updated_at TEXT NOT NULL)",
        "INSERT INTO command_palette_settings(id,value,updated_at) VALUES(1,'{}',strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
    ]),
    (27, [
        "CREATE TABLE knowledge_library_root (id TEXT PRIMARY KEY,path TEXT NOT NULL UNIQUE,label TEXT NOT NULL,state TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE TABLE knowledge_library_exclusion (path TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('file','folder')),created_at TEXT NOT NULL)",
        "CREATE TABLE knowledge_document (path TEXT PRIMARY KEY,root_id TEXT NOT NULL REFERENCES knowledge_library_root(id) ON DELETE CASCADE,relative_path TEXT NOT NULL,name TEXT NOT NULL,size_bytes INTEGER NOT NULL,modified_ns INTEGER NOT NULL,sha256 TEXT NOT NULL,content TEXT NOT NULL,indexed_at TEXT NOT NULL)",
        "CREATE INDEX knowledge_document_root ON knowledge_document(root_id,relative_path)",
    ]),
    (28, [
        "CREATE TABLE file_inbox_root(id TEXT PRIMARY KEY,path TEXT NOT NULL UNIQUE,label TEXT NOT NULL,created_at TEXT NOT NULL)",
        "CREATE TABLE file_inbox_exclusion(root_id TEXT NOT NULL REFERENCES file_inbox_root(id) ON DELETE CASCADE,path TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('file','folder')),PRIMARY KEY(root_id,path))",
        "CREATE TABLE file_inbox_preview(id TEXT PRIMARY KEY,digest TEXT NOT NULL,payload TEXT NOT NULL,expires_at REAL NOT NULL)",
        "CREATE TABLE file_inbox_operation(id TEXT PRIMARY KEY,digest TEXT NOT NULL,source TEXT NOT NULL,destination TEXT NOT NULL,sha256 TEXT NOT NULL,state TEXT NOT NULL,created_at TEXT NOT NULL,undone_at TEXT)",
        "CREATE INDEX file_inbox_operations ON file_inbox_operation(created_at)",
    ]),
    (29, [
        "CREATE TABLE automation_recipe(id TEXT PRIMARY KEY,name TEXT NOT NULL,trigger TEXT NOT NULL,action TEXT NOT NULL,conditions TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE TABLE automation_history(id TEXT PRIMARY KEY,recipe_id TEXT NOT NULL REFERENCES automation_recipe(id) ON DELETE CASCADE,trigger_key TEXT NOT NULL,state TEXT NOT NULL,detail TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(recipe_id,trigger_key))",
        "CREATE INDEX automation_history_recent ON automation_history(created_at)",
    ]),
    (30, [
        "CREATE TABLE capture_item(id TEXT PRIMARY KEY,content TEXT NOT NULL,category TEXT NOT NULL CHECK(category IN ('idea','task','commitment','contact','customer_observation','expense_reminder','problem')),status TEXT NOT NULL CHECK(status IN ('captured','active','done','dismissed')),source TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,project TEXT NOT NULL DEFAULT '',contact TEXT NOT NULL DEFAULT '',linked_task_id TEXT REFERENCES personal_task(id))",
        "CREATE INDEX capture_item_recent ON capture_item(status,created_at DESC)",
    ]),
    (31, [
        "CREATE TABLE commitment(id TEXT PRIMARY KEY,text TEXT NOT NULL,direction TEXT NOT NULL CHECK(direction IN ('owed','waiting')),owner TEXT NOT NULL,contact TEXT NOT NULL DEFAULT '',source TEXT NOT NULL,due_at TEXT,last_activity TEXT NOT NULL,next_followup TEXT,status TEXT NOT NULL CHECK(status IN ('open','fulfilled','cancelled')),created_at TEXT NOT NULL,updated_at TEXT NOT NULL,linked_task_id TEXT REFERENCES personal_task(id))",
        "CREATE INDEX commitment_open ON commitment(status,direction,due_at)",
    ]),
    (32, [
        "CREATE TABLE contact(id TEXT PRIMARY KEY,name TEXT NOT NULL,organization TEXT NOT NULL DEFAULT '',notes TEXT NOT NULL DEFAULT '',last_interaction TEXT,follow_up TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE INDEX contact_name ON contact(name)",
        "ALTER TABLE commitment ADD COLUMN contact_id TEXT REFERENCES contact(id)",
        "ALTER TABLE capture_item ADD COLUMN contact_id TEXT REFERENCES contact(id)",
        "ALTER TABLE personal_task ADD COLUMN contact_id TEXT REFERENCES contact(id)",
    ]),
    (33, [
        "CREATE TABLE reply_draft(id TEXT PRIMARY KEY,account_id TEXT NOT NULL,fixture_id TEXT NOT NULL,thread_id TEXT NOT NULL,recipients TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,attachments TEXT NOT NULL,tone TEXT NOT NULL CHECK(tone IN ('friendly','professional','brief')),state TEXT NOT NULL CHECK(state IN ('proposed','edited','approved')),created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE INDEX reply_draft_recent ON reply_draft(updated_at DESC)",
    ]),
    (34, [
        "CREATE TABLE idea_path(id TEXT PRIMARY KEY,title TEXT NOT NULL,stage TEXT NOT NULL CHECK(stage IN ('captured','researching','validated','planned','building','released','measured')),capture_id TEXT UNIQUE REFERENCES capture_item(id),contact_id TEXT REFERENCES contact(id),task_id TEXT REFERENCES personal_task(id),evidence TEXT NOT NULL DEFAULT '',decision TEXT NOT NULL DEFAULT '',outcome TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE INDEX idea_path_stage ON idea_path(stage,updated_at DESC)",
    ]),
    (35, ["ALTER TABLE reply_draft ADD COLUMN contact_id TEXT REFERENCES contact(id)"]),
    (36, [
        "ALTER TABLE idea_path RENAME TO idea_path_v34",
        "CREATE TABLE idea_path(id TEXT PRIMARY KEY,title TEXT NOT NULL,stage TEXT NOT NULL CHECK(stage IN ('captured','researching','validated','planned','building','released','measured','rejected','archived')),capture_id TEXT UNIQUE REFERENCES capture_item(id),contact_id TEXT REFERENCES contact(id),task_id TEXT REFERENCES personal_task(id),commitment_id TEXT REFERENCES commitment(id),problem TEXT NOT NULL DEFAULT '',expected_value TEXT NOT NULL DEFAULT '',evidence TEXT NOT NULL DEFAULT '',decision TEXT NOT NULL DEFAULT '',milestone TEXT NOT NULL DEFAULT '',outcome TEXT NOT NULL DEFAULT '',next_action TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "INSERT INTO idea_path(id,title,stage,capture_id,contact_id,task_id,evidence,decision,outcome,created_at,updated_at) SELECT id,title,stage,capture_id,contact_id,task_id,evidence,decision,outcome,created_at,updated_at FROM idea_path_v34",
        "DROP TABLE idea_path_v34",
        "CREATE INDEX idea_path_stage ON idea_path(stage,updated_at DESC)",
        "CREATE TABLE idea_stage_journal(id INTEGER PRIMARY KEY AUTOINCREMENT,idea_id TEXT NOT NULL REFERENCES idea_path(id) ON DELETE CASCADE,from_stage TEXT,to_stage TEXT NOT NULL,changed_at TEXT NOT NULL)",
    ]),
    (37, ["ALTER TABLE commitment ADD COLUMN capture_id TEXT REFERENCES capture_item(id)"]),
    (38, [
        "CREATE TABLE contact_interaction(id TEXT PRIMARY KEY,contact_id TEXT NOT NULL REFERENCES contact(id),occurred_at TEXT NOT NULL,kind TEXT NOT NULL,summary TEXT NOT NULL,source TEXT NOT NULL,source_reference TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL)",
        "CREATE INDEX contact_interaction_recent ON contact_interaction(contact_id,occurred_at DESC)",
    ]),
    (39, [
        "ALTER TABLE reply_draft RENAME TO reply_draft_v35",
        "CREATE TABLE reply_draft(id TEXT PRIMARY KEY,account_id TEXT NOT NULL,fixture_id TEXT NOT NULL,thread_id TEXT NOT NULL,recipients TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,attachments TEXT NOT NULL,tone TEXT NOT NULL CHECK(tone IN ('friendly','professional','brief')),state TEXT NOT NULL CHECK(state IN ('proposed','edited','ready_for_review','approved','discarded')),created_at TEXT NOT NULL,updated_at TEXT NOT NULL,contact_id TEXT REFERENCES contact(id),commitment_id TEXT REFERENCES commitment(id),task_id TEXT REFERENCES personal_task(id))",
        "INSERT INTO reply_draft(id,account_id,fixture_id,thread_id,recipients,subject,body,attachments,tone,state,created_at,updated_at,contact_id) SELECT id,account_id,fixture_id,thread_id,recipients,subject,body,attachments,tone,state,created_at,updated_at,contact_id FROM reply_draft_v35",
        "DROP TABLE reply_draft_v35",
        "CREATE INDEX reply_draft_recent ON reply_draft(updated_at DESC)",
        "CREATE TABLE reply_draft_revision(id INTEGER PRIMARY KEY AUTOINCREMENT,draft_id TEXT NOT NULL REFERENCES reply_draft(id) ON DELETE CASCADE,body TEXT NOT NULL,tone TEXT NOT NULL,contact_id TEXT REFERENCES contact(id),commitment_id TEXT REFERENCES commitment(id),task_id TEXT REFERENCES personal_task(id),created_at TEXT NOT NULL)",
    ]),
    (40, [
        "CREATE TABLE weekly_reality_review(id TEXT PRIMARY KEY,generated_at TEXT NOT NULL,payload TEXT NOT NULL)",
        "CREATE INDEX weekly_reality_review_recent ON weekly_reality_review(generated_at DESC)",
        "CREATE TABLE weekly_reality_settings(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "INSERT INTO weekly_reality_settings(id,payload,updated_at) VALUES(1,'{\"enabled\":false,\"weekday\":0,\"time\":\"09:00\",\"last_date\":\"\"}',strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
    ]),
    (41, [  # the gmail tool joins the grant catalog: rebuild agent_grant's CHECK for existing
            # databases (rows and ids kept; fresh databases already get the current catalog,
            # because migrations 13 and 14 interpolate GRANT_TOOLS at migration time)
        "ALTER TABLE agent_grant RENAME TO agent_grant_v40",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_v40",
        "DROP TABLE agent_grant_v40",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
    ]),
    (42, [
        "CREATE TABLE research_report(id TEXT PRIMARY KEY,question TEXT NOT NULL,generated_at TEXT NOT NULL,payload TEXT NOT NULL)",
        "CREATE INDEX research_report_recent ON research_report(generated_at DESC)",
        "CREATE TABLE research_watchlist(id TEXT PRIMARY KEY,topic TEXT NOT NULL,query TEXT NOT NULL,cadence_hours INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),next_due TEXT,failures INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
        "CREATE TABLE research_watch_run(id INTEGER PRIMARY KEY AUTOINCREMENT,watchlist_id TEXT NOT NULL REFERENCES research_watchlist(id),started_at TEXT NOT NULL,query TEXT NOT NULL,model TEXT NOT NULL,provider TEXT NOT NULL,sources TEXT NOT NULL,result TEXT NOT NULL,state TEXT NOT NULL,reason TEXT NOT NULL DEFAULT '')",
        "CREATE INDEX research_watch_run_recent ON research_watch_run(watchlist_id,started_at DESC)",
        "ALTER TABLE agent_grant RENAME TO agent_grant_v41",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_v41",
        "DROP TABLE agent_grant_v41",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
    ]),
    # v1.1.20 s3 F1 (D108): the persistent task record. The record, not model context, is the source of
    # truth for a multi-step agent run: its plan (numbered steps, each with an expected output and a code
    # check), each step's pass/fail with structured evidence, and the provider/model that served it.
    (43, [
        "CREATE TABLE task_record (task_id INTEGER PRIMARY KEY, agent TEXT NOT NULL, mode TEXT NOT NULL "
        "CHECK (mode IN ('planned','incremental')), goal TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN "
        "('planned','running','done','failed','waiting')), taint TEXT NOT NULL DEFAULT '[]', created TEXT NOT NULL, "
        "updated TEXT NOT NULL)",
        "CREATE TABLE task_step (task_id INTEGER NOT NULL, step_no INTEGER NOT NULL, agent TEXT NOT NULL, "
        "parent_step INTEGER, origin TEXT NOT NULL CHECK (origin IN ('plan','added','answer')), tool TEXT NOT NULL, "
        "op TEXT, args TEXT, expect TEXT NOT NULL DEFAULT '', check_kind TEXT NOT NULL, check_arg TEXT, "
        "state TEXT NOT NULL CHECK (state IN ('pending','running','pass','fail','uncertain')), evidence TEXT, "
        "provider TEXT, model TEXT, ts_start TEXT, ts_end TEXT, PRIMARY KEY (task_id, step_no))",
        "CREATE INDEX task_step_state ON task_step (task_id, state)",
    ]),
    # v1.1.20 s3 item 6: agents PROPOSE a send; only CJ's click on the local PC executes the exact preview once.
    (44, [
        "CREATE TABLE send_proposal (id TEXT PRIMARY KEY, agent TEXT NOT NULL, task_id INTEGER, account_id TEXT, "
        "draft_id TEXT NOT NULL, preview TEXT NOT NULL, digest TEXT NOT NULL, expires REAL NOT NULL, state TEXT NOT NULL "
        "CHECK (state IN ('pending','sending','sent','failed','rejected','expired')), card INTEGER, created REAL NOT NULL, "
        "decided_by TEXT, outcome TEXT)",
        "CREATE INDEX send_proposal_state ON send_proposal (state, created)",
    ]),
    # v1.1.20 s3 F2 skeleton (D108): personal memory (read via a grant, written only from CJ's approval card)
    # and the event loop (rules as data, cursors, once-only decisions, loop-started tasks marked).
    (45, [
        "CREATE TABLE personal_memory (id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN "
        "('person','project','preference','routine')), key TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL, "
        "created REAL NOT NULL, updated REAL NOT NULL, UNIQUE (kind, key))",
        "CREATE TABLE personal_memory_proposal (id TEXT PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, "
        "proposed_by TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL "
        "CHECK (state IN ('pending','approved','rejected','expired')), decided_by TEXT)",
        "CREATE TABLE event_rule (id INTEGER PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL, action TEXT NOT NULL "
        "CHECK (action IN ('ignore','log','notify','start_task')), agent TEXT, task_text TEXT, max_per_day INTEGER NOT NULL "
        "DEFAULT 3, enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)), created_by TEXT NOT NULL CHECK (created_by IN (%s)))"
        % _sql_list(CJ_ACTORS),
        "CREATE TABLE event_cursor (source TEXT PRIMARY KEY, cursor INTEGER NOT NULL)",
        "CREATE TABLE event_seen (source TEXT NOT NULL, key TEXT NOT NULL, rule_id INTEGER, decision TEXT NOT NULL, "
        "ts TEXT NOT NULL, PRIMARY KEY (source, key))",
        "CREATE TABLE event_task (task_id INTEGER PRIMARY KEY REFERENCES agent_task(id), rule_id INTEGER NOT NULL, day TEXT NOT NULL)",
        "ALTER TABLE agent_grant RENAME TO agent_grant_v44",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_v44",
        "DROP TABLE agent_grant_v44",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
    ]),
    # v1.1.20 s3: a memory proposal that CJ accepted is "written" (the outbound inventory keeps the word
    # "approved" to the approval queue alone). No other table references this one.
    (46, [
        "ALTER TABLE personal_memory_proposal RENAME TO personal_memory_proposal_v45",
        "CREATE TABLE personal_memory_proposal (id TEXT PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, "
        "proposed_by TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL "
        "CHECK (state IN ('pending','written','rejected','expired')), decided_by TEXT)",
        "INSERT INTO personal_memory_proposal SELECT id, kind, key, value, proposed_by, created, expires, digest, "
        "CASE state WHEN 'pending' THEN 'pending' WHEN 'rejected' THEN 'rejected' WHEN 'expired' THEN 'expired' "
        "ELSE 'written' END, decided_by FROM personal_memory_proposal_v45",
        "DROP TABLE personal_memory_proposal_v45",
    ]),
    # v1.1.28 (D137) Part B: how long each local AI call waited for the model (the one-at-a-time local queue), in
    # milliseconds. Measurement only; NULL on cloud calls and on rows written before this version.
    (47, ["ALTER TABLE call_log ADD COLUMN queue_wait_ms INTEGER"]),
    # v1.1.35 (D152 item 2): why a call skipped a provider, as one fixed code (trace.ROUTE_REASONS; never prompt text).
    # NULL on attempts and on rows written before this version.
    (48, ["ALTER TABLE call_log ADD COLUMN route_reason TEXT"]),
    # v1.1.36 (D153): the auto-send journal. One row per email Jarvis sent to CJ's OWN address without a click
    # (self_send.py): time, agent, task, kind, subject, size and the ids Gmail returned. Never the body.
    (49, [
        "CREATE TABLE auto_send (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, task_id INTEGER, "
        "kind TEXT NOT NULL CHECK (kind IN ('agent','mail_notice')), subject TEXT NOT NULL, size INTEGER NOT NULL, "
        "status TEXT NOT NULL CHECK (status IN ('sending','sent','uncertain')), gmail_id TEXT NOT NULL DEFAULT '', "
        "message_id_header TEXT NOT NULL DEFAULT '')",
        "CREATE INDEX auto_send_task ON auto_send (task_id)",
    ]),
    # v1.1.37 (D154, R1 MCP client): CJ-registered MCP servers (a removed server is a state, never a deleted row), the
    # tools each one listed (pinned by digest; a change blocks the tool until CJ approves it again), the append-only
    # call journal (timing, lane, code; never arguments or results), and the grant catalog gains "mcp".
    (50, [
        "CREATE TABLE mcp_server (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, transport TEXT NOT NULL CHECK "
        "(transport IN ('stdio','http')), config TEXT NOT NULL, private_ok INTEGER NOT NULL DEFAULT 0 CHECK (private_ok IN "
        "(0,1)), timeout INTEGER NOT NULL DEFAULT 30, state TEXT NOT NULL DEFAULT 'active' CHECK (state IN "
        "('active','removed')), added_by TEXT NOT NULL CHECK (added_by IN (%s)), added_ts TEXT NOT NULL, changed_by TEXT, "
        "changed_ts TEXT)" % _sql_list(CJ_ACTORS),
        "CREATE TRIGGER mcp_server_no_delete BEFORE DELETE ON mcp_server BEGIN SELECT RAISE(ABORT, 'mcp_server rows are "
        "kept'); END",
        "CREATE TABLE mcp_tool (id INTEGER PRIMARY KEY, server TEXT NOT NULL, name TEXT NOT NULL, title TEXT NOT NULL "
        "DEFAULT '', description TEXT NOT NULL DEFAULT '', input_schema TEXT NOT NULL DEFAULT '{}', args TEXT NOT NULL "
        "DEFAULT '[]', kind TEXT NOT NULL CHECK (kind IN ('read','send','delete','spend','write','code')), digest TEXT NOT "
        "NULL, status TEXT NOT NULL CHECK (status IN ('new','allowed','changed','gone')), approved_digest TEXT, "
        "approved_by TEXT, approved_ts TEXT, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, UNIQUE (server, name))",
        "CREATE TRIGGER mcp_tool_no_delete BEFORE DELETE ON mcp_tool BEGIN SELECT RAISE(ABORT, 'mcp_tool rows are kept'); "
        "END",
        "CREATE TABLE mcp_call (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, agent TEXT NOT NULL, task_id INTEGER, server "
        "TEXT NOT NULL, tool TEXT NOT NULL, ok INTEGER NOT NULL CHECK (ok IN (0,1)), why TEXT NOT NULL, ms INTEGER NOT "
        "NULL, lane TEXT NOT NULL, bytes_out INTEGER NOT NULL DEFAULT 0, bytes_in INTEGER NOT NULL DEFAULT 0)",
        "CREATE INDEX mcp_call_use ON mcp_call (agent, server, tool, ts)",
        "CREATE INDEX mcp_call_server ON mcp_call (server, ts)",
    ] + _append_only("mcp_call") + [
        "ALTER TABLE agent_grant RENAME TO agent_grant_v49",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_v49",
        "DROP TABLE agent_grant_v49",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
    ]),
    # v1.1.38 (D154 / D155, F2 memory): facts with dates, never deleted. A proposal is a row with status "proposed" that
    # nothing uses; CJ's click on its card makes it "accepted" (valid_from) or "rejected"; a change closes the old fact
    # (valid_to, status "closed") and adds the new one. The database itself refuses deletes, an accepted row that did
    # not come from a CJ actor, illegal status moves and edits of what was proposed. memory_fact_terms is the keyword
    # fallback (the FTS5 index is made at run time like memory_fts), memory_fact_vec an optional derived cache, and
    # memory_fact_use the append-only record of which facts a chat answer, a planned run or an agent tool used.
    (51, [
        "CREATE TABLE memory_fact (id INTEGER PRIMARY KEY, proposed_text TEXT NOT NULL CHECK (length(proposed_text) BETWEEN "
        "1 AND 1000), text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 1000), source TEXT NOT NULL CHECK (source IN "
        "('chat','agent','cj')), proposer TEXT NOT NULL, origin_ref TEXT NOT NULL DEFAULT '', status TEXT NOT NULL CHECK "
        "(status IN ('proposed','accepted','rejected','closed')), decision TEXT NOT NULL CHECK (decision IN "
        "('add','update','delete','noop')), target_id INTEGER REFERENCES memory_fact(id), supersedes INTEGER REFERENCES "
        "memory_fact(id), edited INTEGER NOT NULL DEFAULT 0 CHECK (edited IN (0,1)), digest TEXT NOT NULL, created REAL "
        "NOT NULL, valid_from REAL, valid_to REAL, decided_by TEXT CHECK (decided_by IS NULL OR decided_by IN (%s)), "
        "closed_by TEXT CHECK (closed_by IS NULL OR closed_by IN (%s)), decided_ts REAL, "
        "CHECK ((status = 'proposed' AND valid_from IS NULL AND valid_to IS NULL AND decided_by IS NULL AND closed_by IS NULL) "
        "OR (status = 'accepted' AND valid_from IS NOT NULL AND valid_to IS NULL AND decided_by IS NOT NULL AND closed_by IS NULL) "
        "OR (status = 'rejected' AND valid_from IS NULL AND valid_to IS NULL AND decided_by IS NOT NULL AND closed_by IS NULL) "
        "OR (status = 'closed' AND valid_from IS NOT NULL AND valid_to IS NOT NULL AND valid_to >= valid_from AND "
        "decided_by IS NOT NULL AND closed_by IS NOT NULL)))" % (_sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "CREATE INDEX memory_fact_status ON memory_fact (status, valid_to)",
        "CREATE INDEX memory_fact_target ON memory_fact (target_id)",
        "CREATE TRIGGER memory_fact_no_delete BEFORE DELETE ON memory_fact BEGIN SELECT RAISE(ABORT, 'memory facts are "
        "kept'); END",
        "CREATE TRIGGER memory_fact_insert BEFORE INSERT ON memory_fact WHEN NOT (NEW.edited = 0 AND NEW.text = "
        "NEW.proposed_text AND (NEW.status = 'proposed' OR (NEW.source = 'cj' AND NEW.status = 'accepted' AND "
        "NEW.decided_by IN (%s)))) BEGIN SELECT RAISE(ABORT, 'a memory fact starts as a proposal, or as CJ own'); END"
        % _sql_list(CJ_ACTORS),
        "CREATE TRIGGER memory_fact_fixed BEFORE UPDATE ON memory_fact WHEN NEW.id IS NOT OLD.id OR NEW.proposed_text IS "
        "NOT OLD.proposed_text OR NEW.source IS NOT OLD.source OR NEW.proposer IS NOT OLD.proposer OR NEW.origin_ref IS "
        "NOT OLD.origin_ref OR NEW.decision IS NOT OLD.decision OR NEW.target_id IS NOT OLD.target_id OR NEW.supersedes "
        "IS NOT OLD.supersedes OR NEW.digest IS NOT OLD.digest OR NEW.created IS NOT OLD.created BEGIN SELECT "
        "RAISE(ABORT, 'what was proposed never changes'); END",
        "CREATE TRIGGER memory_fact_status BEFORE UPDATE ON memory_fact WHEN NOT ((OLD.status = 'proposed' AND NEW.status "
        "IN ('accepted','rejected')) OR (OLD.status = 'accepted' AND NEW.status = 'closed' AND NEW.valid_from IS "
        "OLD.valid_from AND NEW.decided_by IS OLD.decided_by) OR (OLD.status = 'proposed' AND OLD.decision = 'delete' "
        "AND NEW.status = 'closed')) BEGIN SELECT RAISE(ABORT, 'that status move is not allowed'); END",
        "CREATE TRIGGER memory_fact_text BEFORE UPDATE ON memory_fact WHEN (NEW.text IS NOT OLD.text OR NEW.edited IS NOT "
        "OLD.edited) AND NOT (OLD.status = 'proposed' AND NEW.status = 'accepted') BEGIN SELECT RAISE(ABORT, 'the text "
        "moves only when a card is accepted'); END",
        "CREATE TABLE memory_fact_terms (term TEXT NOT NULL, fact_id INTEGER NOT NULL REFERENCES memory_fact(id), PRIMARY "
        "KEY (term, fact_id))",
        "CREATE INDEX memory_fact_terms_fact ON memory_fact_terms (fact_id)",
        "CREATE TABLE memory_fact_vec (fact_id INTEGER PRIMARY KEY REFERENCES memory_fact(id), model TEXT NOT NULL, dim "
        "INTEGER NOT NULL, vec BLOB NOT NULL, ts REAL NOT NULL)",
        "CREATE TABLE memory_fact_use (id INTEGER PRIMARY KEY, ts REAL NOT NULL, fact_id INTEGER NOT NULL REFERENCES "
        "memory_fact(id), used_by TEXT NOT NULL CHECK (used_by IN ('chat','planner','agent_tool')), ref TEXT NOT NULL, "
        "call_id TEXT, provider TEXT)",
        "CREATE INDEX memory_fact_use_ref ON memory_fact_use (used_by, ref)",
    ] + _append_only("memory_fact_use") + [
        "ALTER TABLE agent_grant RENAME TO agent_grant_v50",
        "DROP INDEX agent_grant_agent",
        "CREATE TABLE agent_grant (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, tool TEXT NOT NULL CHECK (tool IN (%s)), "
        "scope TEXT NOT NULL DEFAULT '{}', per_hour INTEGER NOT NULL, per_day INTEGER NOT NULL, given_by TEXT NOT NULL "
        "CHECK (given_by IN (%s)), given_ts TEXT NOT NULL, revoked_by TEXT CHECK (revoked_by IS NULL OR revoked_by IN (%s)), "
        "revoked_ts TEXT)" % (_sql_list(GRANT_TOOLS), _sql_list(CJ_ACTORS), _sql_list(CJ_ACTORS)),
        "INSERT INTO agent_grant SELECT * FROM agent_grant_v50",
        "DROP TABLE agent_grant_v50",
        "CREATE INDEX agent_grant_agent ON agent_grant (agent, tool)",
    ]),
    # D156 (B1/B2): a task CJ started from a chat card, and the ONE report written back into chat for it.
    (52, [
        "CREATE TABLE chat_task (task_id INTEGER PRIMARY KEY REFERENCES agent_task(id), qid TEXT NOT NULL, question_id INTEGER, "
        "reply_id INTEGER, reported_ts TEXT, report_id INTEGER, memory INTEGER NOT NULL DEFAULT 0 CHECK (memory IN (0, 1)))",
        "CREATE INDEX chat_task_open ON chat_task (reported_ts)",
        "CREATE TRIGGER chat_task_no_delete BEFORE DELETE ON chat_task BEGIN SELECT RAISE(ABORT, 'a chat task link is kept'); END",
        "CREATE TRIGGER chat_task_fixed BEFORE UPDATE ON chat_task WHEN NEW.task_id IS NOT OLD.task_id OR NEW.qid IS NOT OLD.qid "
        "OR NEW.question_id IS NOT OLD.question_id OR NEW.reply_id IS NOT OLD.reply_id OR NEW.memory IS NOT OLD.memory OR (OLD.reported_ts IS NOT NULL AND "
        "(NEW.reported_ts IS NOT OLD.reported_ts OR NEW.report_id IS NOT OLD.report_id)) BEGIN SELECT RAISE(ABORT, "
        "'a chat task link changes only when its one report is written'); END",
    ]),
    # v1.1.42 (D167/D169): a trusted-list email is HELD here, with Undo, before the core job sends it; and where each chat
    # message was typed (pc / phone / phone_verified), set by the server, so the cardless path can refuse phone chat.
    (53, [
        "CREATE TABLE trusted_hold (id INTEGER PRIMARY KEY, created TEXT NOT NULL, release_at REAL NOT NULL, agent TEXT NOT NULL, "
        "task_id INTEGER, account TEXT NOT NULL, to_addr TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL "
        "DEFAULT 'held' CHECK (state IN ('held','undone','sending','sent','uncertain','refused')), state_ts TEXT, "
        "why TEXT NOT NULL DEFAULT '', gmail_id TEXT)",
        "CREATE INDEX trusted_hold_due ON trusted_hold (state, release_at)",
        "CREATE TRIGGER trusted_hold_new BEFORE INSERT ON trusted_hold WHEN NEW.state IS NOT 'held' OR NEW.gmail_id IS NOT NULL "
        "OR NEW.release_at IS NULL OR NEW.release_at < 1000000000 OR length(NEW.agent) < 1 OR (NEW.task_id IS NOT NULL AND "
        "typeof(NEW.task_id) IS NOT 'integer') OR length(NEW.to_addr) < 3 OR instr(NEW.to_addr, '@') = 0 OR "
        "NEW.to_addr GLOB '*[^a-z0-9.@%+_-]*' OR length(NEW.account) < 3 OR instr(NEW.account, '@') = 0 OR NEW.account GLOB '*[<>, ]*' "
        "BEGIN SELECT RAISE(ABORT, 'a held send starts held'); END",
        "CREATE TRIGGER trusted_hold_no_delete BEFORE DELETE ON trusted_hold BEGIN SELECT RAISE(ABORT, 'a held send is kept'); END",
        "CREATE TRIGGER trusted_hold_fixed BEFORE UPDATE ON trusted_hold WHEN NEW.id IS NOT OLD.id OR NEW.created IS NOT OLD.created OR NEW.release_at IS NOT "
        "OLD.release_at OR NEW.agent IS NOT OLD.agent OR NEW.task_id IS NOT OLD.task_id OR NEW.account IS NOT OLD.account OR "
        "NEW.to_addr IS NOT OLD.to_addr OR NEW.subject IS NOT OLD.subject OR (NEW.body IS NOT OLD.body AND NOT (NEW.body = '' AND "
        "OLD.state IN ('undone','sent','uncertain','refused') AND NEW.state IS OLD.state)) OR (OLD.state IN "
        "('undone','sent','uncertain','refused') AND (NEW.why IS NOT OLD.why OR NEW.state_ts IS NOT OLD.state_ts)) BEGIN SELECT RAISE(ABORT, "
        "'a held send never changes (its body may only be blanked once final)'); END",
        "CREATE TRIGGER trusted_hold_gmail_id BEFORE UPDATE OF gmail_id ON trusted_hold WHEN NEW.gmail_id IS NOT OLD.gmail_id AND NOT "
        "(OLD.gmail_id IS NULL AND OLD.state = 'sending' AND NEW.state = 'sent') BEGIN SELECT RAISE(ABORT, "
        "'the Gmail id is set once, on the move to sent'); END",
        "CREATE TRIGGER trusted_hold_state BEFORE UPDATE OF state ON trusted_hold WHEN NEW.state IS NOT OLD.state AND NOT ("
        "(OLD.state = 'held' AND NEW.state IN ('undone','sending','refused')) OR (OLD.state = 'sending' AND NEW.state IN "
        "('sent','uncertain'))) BEGIN SELECT RAISE(ABORT, 'that held-send move is not allowed'); END",
        "ALTER TABLE chat_message ADD COLUMN origin TEXT CHECK (origin IS NULL OR origin IN ('pc','phone','phone_verified'))",
        "CREATE TRIGGER chat_message_origin_fixed BEFORE UPDATE OF origin ON chat_message WHEN NEW.origin IS NOT OLD.origin "
        "BEGIN SELECT RAISE(ABORT, 'where a message was typed never changes'); END",    ]),
]
SCHEMA_VERSION = MIGRATIONS[-1][0]
# Switching a brand-new file to WAL fails at once with "database is locked" while another opener
# (the core and the CLI at the same instant) is inside its first write: SQLite does not wait on the
# busy timeout for that switch. It is retried for this long, then refused (the CLI flake, 2026-10-19).
WAL_SWITCH_WAIT_S = 30.0


class DbRefused(Exception):
    """The database is not opened (integrity, version or contract problem)."""


def _version_without_lock(conn):
    """MAX(schema_version) read outside any transaction (a WAL snapshot read takes no write lock), or None
    when it cannot be read that way (no table yet, a brand-new file): the caller then takes the locked path."""
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] or 0


def migrate(conn):
    """Bring the schema up to SCHEMA_VERSION in one IMMEDIATE transaction. Refuses a newer DB.
    v1.1.32 (D146): a current schema is confirmed by a lock-free read and returns at once; the write
    lock is taken only when a migration is due (and the version is read again under it)."""
    seen = _version_without_lock(conn)
    if seen is not None:
        if seen > SCHEMA_VERSION:
            raise DbRefused("the database is newer (%d) than this engine (%d)" % (seen, SCHEMA_VERSION))
        if seen == SCHEMA_VERSION:
            return SCHEMA_VERSION
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL, applied TEXT NOT NULL)")
        row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
        current = row[0] or 0
        if current > SCHEMA_VERSION:
            raise DbRefused("the database is newer (%d) than this engine (%d)" % (current, SCHEMA_VERSION))
        for version, statements in MIGRATIONS:
            if version > current:
                for sql in statements:
                    conn.execute(sql)
                conn.execute("INSERT INTO schema_version (version, applied) VALUES (?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                             (version,))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return SCHEMA_VERSION


# v1.1.32 (D146): integrity_check once per file per process (see the module docstring).
INTEGRITY_MAX_AGE_S = 1800.0
_verified = {}  # normalised DB path -> (file identity when a check passed, time.monotonic() of the last FULL check)
_verified_lock = threading.Lock()
_check_locks = {}  # one lock per DB path: concurrent first openers wait for one check instead of each running it


def forget_verified():
    """Drop every remembered check (tests; a new process starts empty)."""
    with _verified_lock:
        _verified.clear()


def _identity(path):
    st = os.stat(path)
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def _integrity_ok(conn):
    return conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def _structure_ok(conn):
    """integrity_check without its CHECK-constraint pass (v1.1.32, D146): b-trees, pages, indexes and free list are
    still checked (damaged pages are found); SQLite enforces CHECK constraints on every write anyway. Used only for a
    file that passed the full check in this process and has since changed on disk in size or time (a WAL checkpoint).
    The constraints are on again before the connection is used, or the open is refused."""
    conn.execute("PRAGMA ignore_check_constraints=ON")
    try:
        return _integrity_ok(conn)
    finally:
        conn.execute("PRAGMA ignore_check_constraints=OFF")
        if conn.execute("PRAGMA ignore_check_constraints").fetchone()[0] != 0:
            raise DbRefused("CHECK constraints could not be enforced again")


def _verify_integrity(conn, path):
    """Run integrity_check unless this file, unchanged on disk, passed it in this process within
    INTEGRITY_MAX_AGE_S. Raises DbRefused on a failed check (and forgets any earlier pass)."""
    key = os.path.normcase(os.path.abspath(path))

    def fresh(hit, ident):
        return hit is not None and hit[0] == ident and time.monotonic() - hit[1] < INTEGRITY_MAX_AGE_S

    with _verified_lock:
        hit = _verified.get(key)
        lock = _check_locks.setdefault(key, threading.Lock())
    if fresh(hit, _identity(path)):
        return
    with lock:
        ident = _identity(path)  # taken BEFORE the check: a change during it makes the next open check again
        with _verified_lock:
            hit = _verified.get(key)
        if fresh(hit, ident):
            return
        # the same file (identity) that passed the full check, only grown or touched since (a checkpoint): structure
        same_file = (hit is not None and hit[0][:2] == ident[:2]
                     and time.monotonic() - hit[1] < INTEGRITY_MAX_AGE_S)
        check = _structure_ok if same_file else _integrity_ok
        if not check(conn):
            with _verified_lock:
                _verified.pop(key, None)
            raise DbRefused("integrity check failed")
        with _verified_lock:
            # the time kept is the last FULL check's: checkpoints never postpone the next full check
            _verified[key] = (ident, hit[1] if same_file else time.monotonic())


class Store:
    """Opens connections to the guarded DB. Each thread uses its own connection."""

    def __init__(self, home, allowed_base=dataroot.ALLOWED_BASE, resolver=None):
        self.home = home
        self.allowed_base = allowed_base
        self.resolver = resolver
        self.path = None

    def open(self):
        # Closing SQLite's last connection removes its transient sidecars. A simultaneous
        # opener can observe one between lstat and realpath. Retry only opening, never a
        # caller's transaction, and repeat EVERY path/handle/sidecar check on each attempt.
        for attempt in range(3):
            try:
                return self._open_once()
            except dataroot.DataRootRefused as ex:
                transient_name = any(DB_NAME + suffix in str(ex) for suffix in ("-wal", "-shm"))
                if attempt == 2 or ex.category not in ("redirected", "unreadable") or not transient_name:
                    raise
                time.sleep(0.01 * (attempt + 1))

    def _open_once(self):
        """A new connection (autocommit mode; transactions are explicit). The caller closes it.

        Audit S2-1: before sqlite3.connect the guard checks the data folder, the database file and
        every existing sidecar, and holds the checked file open, so SQLite's open by name reaches
        that same file. After connecting, the held handle's real path is checked again; after the
        pragmas and migrations, the sidecars SQLite has made are checked too. Any failure closes the
        connection and refuses. Not covered (D27, R7-1 accepted risk): a sidecar link planted by a
        process running as CJ during the open itself; see STEP2_DESIGN section 3."""
        # An interrupted offline manager restore can leave database/files from different
        # snapshots. Refuse every caller until the retained restore is resolved.
        dataroot.check(self.home,self.allowed_base,self.resolver)
        if os.path.lexists(os.path.join(self.home,'manager-restore.json')):
            raise DbRefused('An interrupted manager restore requires recovery before startup')
        data = dataroot.ensure_dir(self.home, "data", self.allowed_base, self.resolver)
        pin = dataroot.pin_file(data, DB_NAME, self.allowed_base, self.resolver, sidecars=dataroot.SQLITE_SIDECARS)
        try:
            dataroot.check(self.home, self.allowed_base, self.resolver)  # again, right before the open
            conn = sqlite3.connect(pin.path, timeout=30, isolation_level=None, check_same_thread=True)
            try:
                pin.verify()
                self._prepare(conn, pin.path)
                pin.verify()
                dataroot.check_entries(data, [DB_NAME + s for s in dataroot.SQLITE_SIDECARS],
                                       self.allowed_base, self.resolver)
            except BaseException:
                conn.close()
                raise
        finally:
            pin.close()
        self.path = pin.path
        return conn

    @staticmethod
    def _switch_to_wal(conn):
        """PRAGMA journal_mode=WAL, retried with a short backoff while the file is locked, for at most
        WAL_SWITCH_WAIT_S. Any other error, or the deadline, raises."""
        deadline, delay = time.monotonic() + WAL_SWITCH_WAIT_S, 0.02
        while True:
            try:
                return conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            except sqlite3.OperationalError as ex:
                if not ("locked" in str(ex) or "busy" in str(ex)) or time.monotonic() >= deadline:
                    raise
            time.sleep(delay)
            delay = min(delay * 2, 0.5)

    @staticmethod
    def _prepare(conn, path=None):
        """WAL, synchronous=FULL, integrity check, migrations. Raises DbRefused.
        v1.1.32 (D146): with the pinned `path`, the integrity check follows _verify_integrity (once per
        unchanged file per process); without it, it runs every time. The WAL switch runs only when the
        file is not WAL already."""
        try:
            try:
                mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            except sqlite3.OperationalError:  # a brand-new file another opener is creating: the retried switch
                mode = None
            if str(mode).lower() != "wal":
                mode = Store._switch_to_wal(conn)
            if str(mode).lower() != "wal":
                raise DbRefused("WAL mode is not available (%s)" % mode)
            conn.execute("PRAGMA synchronous=FULL")
            if conn.execute("PRAGMA synchronous").fetchone()[0] != 2:
                raise DbRefused("synchronous=FULL could not be set")
            conn.execute("PRAGMA busy_timeout=30000")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA recursive_triggers=ON")  # S3-3: a REPLACE's implicit delete fires the delete guard too
            if conn.execute("PRAGMA recursive_triggers").fetchone()[0] != 1:
                raise DbRefused("recursive_triggers could not be set")
            if path is None:
                if not _integrity_ok(conn):
                    raise DbRefused("integrity check failed")
            else:
                _verify_integrity(conn, path)
            migrate(conn)
        except sqlite3.DatabaseError as ex:  # not a database, malformed, locked past the timeout
            raise DbRefused("the database could not be opened safely (%s)" % type(ex).__name__)

    @contextlib.contextmanager
    def connect(self):
        conn = self.open()
        try:
            yield conn
        finally:
            conn.close()
