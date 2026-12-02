"""External storage, immutable evidence and case-scoped evaluations."""

from alembic import op

from echoscope.storage.relational_schema import metadata

revision = "p001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    metadata.create_all(op.get_bind())
    op.execute("""CREATE VIEW capturas AS
        SELECT s.id, s.source AS fuente, s.captured AS capturado_utc,
               s.metadata->>'kind' AS tipo, s.metadata->>'author' AS autor,
               v.body AS texto, s.metadata->>'url' AS enlace
        FROM message_sources s JOIN message_versions v ON v.id=s.version""")
    op.execute("""CREATE VIEW detecciones AS
        SELECT e.id, e.case_id AS caso, c.subject AS asunto, e.list_revision AS revision,
               e.mode AS modo, e.evaluated_at AS evaluado_utc, s.captured AS capturado_utc,
               a.severity AS severidad, r.definition->>'phrase' AS frase,
               m.term AS termino, m.method AS metodo, v.body AS texto
        FROM evaluations e LEFT JOIN cases c ON c.id=e.case_id
        JOIN message_sources s ON s.id=e.observation JOIN message_versions v ON v.id=s.version
        JOIN alerts a ON a.evaluation=e.id JOIN rule_versions r ON r.revision=a.rule
        JOIN match_occurrences m ON m.alert=a.id""")
    op.execute(
        "CREATE VIEW casos AS SELECT id,subject AS asunto,state AS estado,slot,created AS creado_utc FROM cases"
    )
    op.execute(
        "CREATE VIEW revisiones AS SELECT case_id AS caso,id AS revision,definition AS lista,created AS creado_utc FROM list_revisions"
    )


def downgrade():
    raise RuntimeError(
        "El historial externo se restaura desde un respaldo; no se destruye con downgrade."
    )
