"""add ecommerce products reviews orders and returns tables

Revision ID: 0004_add_ecommerce_tables
Revises: 0003_add_support_tables
Create Date: 2026-11-27 00:45:00
"""
from typing import Sequence, Union
from alembic import op

revision: str = "0004_add_ecommerce_tables"
down_revision: Union[str, None] = "0003_add_support_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    from app.models.ecommerce import Order, OrderItem, Product, ProductReview, ReturnRequest

    Product.__table__.create(bind=bind, checkfirst=True)
    ProductReview.__table__.create(bind=bind, checkfirst=True)
    Order.__table__.create(bind=bind, checkfirst=True)
    OrderItem.__table__.create(bind=bind, checkfirst=True)
    ReturnRequest.__table__.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    from app.models.ecommerce import Order, OrderItem, Product, ProductReview, ReturnRequest

    ReturnRequest.__table__.drop(bind=bind, checkfirst=True)
    OrderItem.__table__.drop(bind=bind, checkfirst=True)
    Order.__table__.drop(bind=bind, checkfirst=True)
    ProductReview.__table__.drop(bind=bind, checkfirst=True)
    Product.__table__.drop(bind=bind, checkfirst=True)
