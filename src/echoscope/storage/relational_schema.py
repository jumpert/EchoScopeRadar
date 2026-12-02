"""Version-one external database schema. Workspace isolation uses PostgreSQL schemas."""

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()
document = JSON().with_variant(JSONB(), "postgresql")


def table(name, *columns, constraints=()):
    return Table(name, metadata, *columns, *constraints)


def ident():
    return Column("id", Integer, primary_key=True)


configuration = table("configuration", ident(), Column("payload", Text, nullable=False))
runtime = table(
    "runtime",
    Column("job", String(64), primary_key=True),
    Column("enabled", Integer, nullable=False),
    Column("paused", Integer, nullable=False),
    Column("interval_s", __import__("sqlalchemy").Float, nullable=False),
    Column("state", Text, nullable=False),
    Column("availability", Text),
    Column("detail", Text),
    Column("last_at", Text),
    Column("next_at", Text),
    Column("checkpoint", Text),
    Column("coverage_gap", Integer, nullable=False, server_default="0"),
)
executions = table(
    "executions",
    ident(),
    Column("job", Text, nullable=False),
    Column("started", Text, nullable=False),
    Column("ended", Text),
    Column("outcome", Text, nullable=False),
)
messages = table(
    "messages",
    ident(),
    Column("origin", Text, nullable=False),
    Column("external_id", Text, nullable=False),
    Column("identity", String(64), nullable=False, unique=True),
    constraints=(UniqueConstraint("origin", "external_id"),),
)
message_aliases = table("message_aliases", Column("key", Text, primary_key=True),
    Column("message", ForeignKey("messages.id", ondelete="CASCADE"), nullable=False))
message_versions = table(
    "message_versions",
    ident(),
    Column("message", ForeignKey("messages.id"), nullable=False),
    Column("digest", String(64), nullable=False),
    Column("body", Text, nullable=False),
    constraints=(UniqueConstraint("message", "digest"),),
)
message_sources = table(
    "message_sources",
    ident(),
    Column("job", Text, nullable=False),
    Column("source", Text, nullable=False),
    Column("version", ForeignKey("message_versions.id"), nullable=False),
    Column("identity", String(64), nullable=False),
    Column("metadata", document, nullable=False),
    Column("captured", Text, nullable=False),
    Column("expires", Text, nullable=False),
)
cases = table(
    "cases",
    Column("id", String(64), primary_key=True),
    Column("subject", String(120), nullable=False),
    Column("slot", Integer, unique=True),
    Column("state", String(16), nullable=False),
    Column("created", Text, nullable=False),
    Column("changed", Text, nullable=False),
    constraints=(
        CheckConstraint("slot BETWEEN 1 AND 3"),
        CheckConstraint("state IN ('running','paused','archived')"),
        CheckConstraint(
            "(state = 'archived' AND slot IS NULL) OR (state <> 'archived' AND slot IS NOT NULL)"
        ),
    ),
)
case_history = table(
    "case_history",
    ident(),
    Column("case_id", ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
    Column("subject", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("at", Text, nullable=False),
)
white_lists = table(
    "white_lists",
    Column("case_id", ForeignKey("cases.id", ondelete="CASCADE"), primary_key=True),
    Column("name", Text, nullable=False),
)
list_revisions = table(
    "list_revisions",
    Column("id", String(64), primary_key=True),
    Column("case_id", ForeignKey("white_lists.case_id", ondelete="CASCADE"), nullable=False),
    Column("definition", document, nullable=False),
    Column("created", Text, nullable=False),
)
case_sources = table(
    "case_sources",
    Column("case_id", ForeignKey("cases.id", ondelete="CASCADE"), primary_key=True),
    Column("source", String(64), primary_key=True),
)
rule_versions = table(
    "rule_versions",
    Column("revision", String(64), primary_key=True),
    Column("rule_id", Text, nullable=False),
    Column("definition", document, nullable=False),
)
evaluations = table(
    "evaluations",
    ident(),
    Column("case_id", ForeignKey("cases.id", ondelete="CASCADE")),
    Column("observation", ForeignKey("message_sources.id"), nullable=False),
    Column("list_revision", ForeignKey("list_revisions.id", ondelete="CASCADE")),
    Column("mode", String(20), nullable=False),
    Column("evaluated_at", Text, nullable=False),
    Column("review_key", String(64), nullable=False, unique=True),
    constraints=(
        UniqueConstraint("case_id", "observation", "list_revision", "mode"),
        CheckConstraint("mode IN ('capture','retrospective','imported_unknown')"),
    ),
)
alerts = table(
    "alerts",
    ident(),
    Column("observation", ForeignKey("message_sources.id"), nullable=False),
    Column("evaluation", ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False),
    Column("rule", ForeignKey("rule_versions.revision"), nullable=False),
    Column("severity", Text, nullable=False),
    Column("priority", Integer, nullable=False),
    Column("confirmed", Integer, nullable=False),
    constraints=(UniqueConstraint("evaluation", "rule"),),
)
match_occurrences = table(
    "match_occurrences",
    Column("alert", ForeignKey("alerts.id", ondelete="CASCADE"), primary_key=True),
    Column("start", Integer, primary_key=True),
    Column("end", Integer, primary_key=True),
    Column("term", Text, nullable=False),
    Column("method", Text, nullable=False),
)
events = table(
    "events",
    ident(),
    Column("version", Integer, nullable=False, server_default="1"),
    Column("at", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("job", Text),
    Column("execution", Integer),
    Column("detail", Text),
    Column("observation", ForeignKey("message_sources.id")),
)
audit_events = table(
    "audit_events",
    ident(),
    Column("at", Text, nullable=False),
    Column("action", Text, nullable=False),
    Column("target", Text),
)
alert_reviews = table(
    "alert_reviews",
    Column("item", String(64), primary_key=True),
    Column("state", Text, nullable=False),
    Column("changed", Text, nullable=False),
    constraints=(CheckConstraint("state IN ('open','verified','threat','dismissed')"),),
)
review_history = table(
    "review_history",
    ident(),
    Column("item", String(64), nullable=False),
    Column("state", Text, nullable=False),
    Column("at", Text, nullable=False),
    Column("actor", Text, nullable=False),
)
desktop_settings = table(
    "desktop_settings", Column("key", Text, primary_key=True), Column("value", Text, nullable=False)
)
discarded_records = table("discarded_records", Column("identity", String(64), primary_key=True))
imports = table(
    "imports",
    Column("fingerprint", String(64), primary_key=True),
    Column("manifest", document, nullable=False),
    Column("at", Text, nullable=False),
)
analysis_drafts = table(
    "analysis_drafts",
    Column("id", String(64), primary_key=True),
    Column("case_id", ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
    Column("bundle", document, nullable=False),
    Column("response", document, nullable=False),
    Column("provider", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("prompt_version", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("created", Text, nullable=False),
    Column("approved_at", Text),
    Column("actor", Text),
    constraints=(CheckConstraint("status IN ('draft','approved','rejected')"),),
)
account = table(
    "account",
    Column("name", String(40), primary_key=True),
    Column("salt", LargeBinary, nullable=False),
    Column("digest", LargeBinary, nullable=False),
)

Index("captures_by_date", message_sources.c.captured, message_sources.c.id)
Index("evaluations_by_case", evaluations.c.case_id, evaluations.c.id)
Index("alerts_by_observation", alerts.c.observation)
Index("events_by_observation", events.c.observation)
Index("revisions_by_case", list_revisions.c.case_id, list_revisions.c.created)
