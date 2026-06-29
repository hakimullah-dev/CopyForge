"""Initial schema — all CopyForge tables.

Revision ID: 0001
Revises:
Create Date: 2026-06-26 00:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # tenants — top-level account boundary
    # ------------------------------------------------------------------
    op.create_table(
        "tenants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("api_key_hash", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )

    # ------------------------------------------------------------------
    # brand_voices
    # ------------------------------------------------------------------
    op.create_table(
        "brand_voices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("profile_json", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index("ix_brand_voices_tenant_id", "brand_voices", ["tenant_id"])

    # ------------------------------------------------------------------
    # projects
    # ------------------------------------------------------------------
    op.create_table(
        "projects",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index("ix_projects_tenant_id", "projects", ["tenant_id"])

    # ------------------------------------------------------------------
    # copy_jobs
    # ------------------------------------------------------------------
    op.create_table(
        "copy_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.String(36),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("content_type", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default="pending"),
        sa.Column("request_json", sa.Text, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index("ix_copy_jobs_tenant_id", "copy_jobs", ["tenant_id"])

    # ------------------------------------------------------------------
    # copy_results
    # ------------------------------------------------------------------
    op.create_table(
        "copy_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("copy_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("final_content", sa.Text, nullable=False),
        sa.Column("blueprint_json", sa.Text, nullable=False),
        sa.Column("eval_score", sa.Float, nullable=True),
        sa.Column("versions_json", sa.Text, nullable=False),
        sa.Column("cost_usd", sa.Float, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index("ix_copy_results_job_id", "copy_results", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_copy_results_job_id", table_name="copy_results")
    op.drop_table("copy_results")

    op.drop_index("ix_copy_jobs_tenant_id", table_name="copy_jobs")
    op.drop_table("copy_jobs")

    op.drop_index("ix_projects_tenant_id", table_name="projects")
    op.drop_table("projects")

    op.drop_index("ix_brand_voices_tenant_id", table_name="brand_voices")
    op.drop_table("brand_voices")

    op.drop_table("tenants")
