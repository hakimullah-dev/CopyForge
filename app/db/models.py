"""
SQLAlchemy 2.0 ORM models for CopyForge.

Every tenant-scoped table carries a tenant_id column indexed so that
all queries can filter by tenant without a full-table scan.  Cross-tenant
queries must never be issued — the repository layer enforces this.
"""
import uuid
from datetime import UTC, datetime
from enum import Enum

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)  # naive UTC for SQLite compat


def _uuid() -> str:
    return str(uuid.uuid4())


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    """Top-level account boundary. Every other row belongs to exactly one Tenant."""

    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=_now, nullable=False)

    brand_voices: Mapped[list["BrandVoiceRow"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    projects: Mapped[list["Project"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["CopyJob"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )


class BrandVoiceRow(Base):
    """Persisted BrandVoice profile, scoped to a tenant."""

    __tablename__ = "brand_voices"
    __table_args__ = (sa.Index("ix_brand_voices_tenant_id", "tenant_id"),)

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(
        sa.String(36), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    profile_json: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=_now, nullable=False)

    tenant: Mapped["Tenant"] = relationship(back_populates="brand_voices")


class Project(Base):
    """Logical grouping of CopyJobs within a tenant."""

    __tablename__ = "projects"
    __table_args__ = (sa.Index("ix_projects_tenant_id", "tenant_id"),)

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(
        sa.String(36), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=_now, nullable=False)

    tenant: Mapped["Tenant"] = relationship(back_populates="projects")
    jobs: Mapped[list["CopyJob"]] = relationship(back_populates="project")


class CopyJob(Base):
    """A single copy-generation request with its lifecycle status."""

    __tablename__ = "copy_jobs"
    __table_args__ = (sa.Index("ix_copy_jobs_tenant_id", "tenant_id"),)

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(
        sa.String(36), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str | None] = mapped_column(
        sa.String(36), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    content_type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(
        sa.Text, nullable=False, default=JobStatus.PENDING.value
    )
    request_json: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=_now, nullable=False)

    tenant: Mapped["Tenant"] = relationship(back_populates="jobs")
    project: Mapped["Project | None"] = relationship(back_populates="jobs")
    result: Mapped["CopyResult | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class CopyResult(Base):
    """Final output stored after a CopyJob finishes successfully."""

    __tablename__ = "copy_results"
    __table_args__ = (sa.Index("ix_copy_results_job_id", "job_id"),)

    id: Mapped[str] = mapped_column(sa.String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(
        sa.String(36), sa.ForeignKey("copy_jobs.id", ondelete="CASCADE"), nullable=False
    )
    final_content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    blueprint_json: Mapped[str] = mapped_column(sa.Text, nullable=False)
    eval_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    versions_json: Mapped[str] = mapped_column(sa.Text, nullable=False)
    cost_usd: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=_now, nullable=False)

    job: Mapped["CopyJob"] = relationship(back_populates="result")
