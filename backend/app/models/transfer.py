"""Transfer job and audit log models."""

from datetime import datetime, timezone
from sqlalchemy import String, DateTime, Integer, ForeignKey, Text, Enum as SAEnum, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.core.database import Base


class TransferStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TransferJob(Base):
    __tablename__ = "transfer_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    source_connection_id: Mapped[int] = mapped_column(ForeignKey("connections.id"), nullable=False)
    destination_connection_id: Mapped[int] = mapped_column(ForeignKey("connections.id"), nullable=False)

    source_table: Mapped[str] = mapped_column(String(255), nullable=False)
    source_schema: Mapped[str | None] = mapped_column(String(255), nullable=True)
    destination_table: Mapped[str] = mapped_column(String(255), nullable=False)
    destination_schema: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # JSON: column mappings, filters
    column_mapping: Mapped[str | None] = mapped_column(Text, nullable=True)
    filter_clause: Mapped[str | None] = mapped_column(Text, nullable=True)
    create_table_if_missing: Mapped[bool] = mapped_column(default=True)
    truncate_destination: Mapped[bool] = mapped_column(default=False)

    status: Mapped[TransferStatus] = mapped_column(
        SAEnum(TransferStatus), default=TransferStatus.PENDING, index=True
    )
    rows_transferred: Mapped[int] = mapped_column(BigInteger, default=0)
    rows_failed: Mapped[int] = mapped_column(BigInteger, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    created_by_user: Mapped["User"] = relationship("User", back_populates="transfer_jobs")  # noqa: F821
    logs: Mapped[list["TransferLog"]] = relationship(
        "TransferLog", back_populates="job", cascade="all, delete-orphan"
    )


class TransferLog(Base):
    __tablename__ = "transfer_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("transfer_jobs.id"), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(20), default="INFO")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    job: Mapped["TransferJob"] = relationship("TransferJob", back_populates="logs")
