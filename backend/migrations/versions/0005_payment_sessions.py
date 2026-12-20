from alembic import op
from app.models.ecommerce import PaymentSession

revision = "0005_payment_sessions"
down_revision = "0004_add_ecommerce_tables"


def upgrade():
    PaymentSession.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    op.drop_table("payment_sessions")
