"""Import every legacy capture without collapsing its original metadata."""

from alembic import op
from sqlalchemy import inspect

revision = "p003"
down_revision = "p002"
branch_labels = None
depends_on = None


def upgrade():
    for constraint in inspect(op.get_bind()).get_unique_constraints("message_sources"):
        if set(constraint["column_names"]) == {"source", "version"}:
            op.drop_constraint(constraint["name"], "message_sources", type_="unique")


def downgrade():
    raise RuntimeError(
        "Restaurá un respaldo; consolidar capturas eliminaría procedencia histórica."
    )
