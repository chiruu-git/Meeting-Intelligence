"""Persist Notion page links for synced action items.

Revision ID: 20261103_01
Revises: 20261017_01
Create Date: 2026-11-03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261103_01"
down_revision = "20261017_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add nullable Notion page identity and URL fields to tasks."""
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("action_items")}
    if "notion_page_id" not in columns:
        op.add_column("action_items", sa.Column("notion_page_id", sa.String(length=64), nullable=True))
    if "notion_page_url" not in columns:
        op.add_column("action_items", sa.Column("notion_page_url", sa.String(length=2048), nullable=True))


def downgrade() -> None:
    """Remove only the Notion page fields."""
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("action_items")}
    if "notion_page_url" in columns:
        op.drop_column("action_items", "notion_page_url")
    if "notion_page_id" in columns:
        op.drop_column("action_items", "notion_page_id")
