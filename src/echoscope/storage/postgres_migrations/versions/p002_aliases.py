"""Keep stable platform identity when a publication's canonical URL changes."""

from alembic import op

from echoscope.storage.relational_schema import message_aliases

revision = "p002"
down_revision = "p001"
branch_labels = None
depends_on = None


def upgrade():
    message_aliases.create(op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Restaurá un respaldo para revertir sin perder trazabilidad.")
