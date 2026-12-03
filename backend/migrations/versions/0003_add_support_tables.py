"""add customer support tickets and ticket messages tables

Revision ID: 0003_add_support_tables
Revises: 0002_update_embedding_dim_384
Create Date: 2026-11-27 00:30:00
"""
from typing import Sequence, Union
from alembic import op

revision: str = "0003_add_support_tables"
down_revision: Union[str, None] = "0002_update_embedding_dim_384"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    from app.models.support import SupportTicket, TicketMessage
    SupportTicket.__table__.create(bind=bind, checkfirst=True)
    TicketMessage.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    from app.models.support import SupportTicket, TicketMessage
    TicketMessage.__table__.drop(bind=bind, checkfirst=True)
    SupportTicket.__table__.drop(bind=bind, checkfirst=True)
