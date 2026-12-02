import json
from types import SimpleNamespace

from alembic import op
from sqlalchemy import text

from echoscope.domain.identity import alert_identity, record_identity

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE message_sources ADD COLUMN identity TEXT")
    op.execute("CREATE TABLE discarded_records (identity TEXT PRIMARY KEY)")
    conn = op.get_bind()
    rows = conn.execute(text("SELECT id,metadata,job FROM message_sources ORDER BY id DESC")).all()
    discarded = set(
        conn.execute(text("SELECT item FROM alert_reviews WHERE state='dismissed'")).scalars()
    )
    seen = set()
    for identifier, metadata, job in rows:
        key = record_identity(SimpleNamespace(**json.loads(metadata)))
        body = conn.execute(
            text(
                "SELECT v.body FROM message_sources s JOIN message_versions v ON v.id=s.version WHERE s.id=:id"
            ),
            {"id": identifier},
        ).scalar()
        data = json.loads(metadata)
        rejected = alert_identity(job, data["origin"], data["external_id"], body) in discarded
        if rejected:
            conn.execute(text("INSERT OR IGNORE INTO discarded_records VALUES(:key)"), {"key": key})
        if key in seen or rejected:
            conn.execute(text("DELETE FROM message_sources WHERE id=:id"), {"id": identifier})
        else:
            conn.execute(
                text("UPDATE message_sources SET identity=:key WHERE id=:id"),
                {"id": identifier, "key": key},
            )
            seen.add(key)
    op.execute(
        "DELETE FROM message_sources WHERE identity IN (SELECT identity FROM discarded_records)"
    )
    op.execute("DELETE FROM alert_reviews WHERE state='dismissed'")
    op.execute("CREATE UNIQUE INDEX unique_publication ON message_sources(identity)")
    # Alembic's migration connection does not enable SQLite foreign keys.
    op.execute(
        "DELETE FROM match_occurrences WHERE alert IN (SELECT id FROM alerts WHERE observation NOT IN (SELECT id FROM message_sources))"
    )
    op.execute("DELETE FROM alerts WHERE observation NOT IN (SELECT id FROM message_sources)")
    op.execute(
        "DELETE FROM events WHERE observation IS NOT NULL AND observation NOT IN (SELECT id FROM message_sources)"
    )
    op.execute("DELETE FROM message_versions WHERE id NOT IN (SELECT version FROM message_sources)")
    op.execute("DELETE FROM messages WHERE id NOT IN (SELECT message FROM message_versions)")


def downgrade():
    op.execute("DROP INDEX unique_publication")
    op.execute("DROP TABLE discarded_records")
    op.execute("ALTER TABLE message_sources DROP COLUMN identity")
