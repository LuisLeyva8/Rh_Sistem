from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class JobApplicationStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class JobApplication(TimestampMixin, Base):
    """Postulación pública (sin cuenta), pendiente de revisión por un
    miembro del tenant. Al aprobar se convierte en un `Candidate` real (ver
    `JobApplicationService.approve`); el candidato jamás se crea directo."""

    __tablename__ = "job_application"
    __table_args__ = (
        UniqueConstraint("vacancy_id", "email", name="uq_job_application_vacancy_email"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="RESTRICT"))

    full_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)

    cv_object_key: Mapped[str] = mapped_column(Text)
    cv_file_name: Mapped[str] = mapped_column(Text)
    cv_content_type: Mapped[str] = mapped_column(Text)
    cv_size_bytes: Mapped[int] = mapped_column(BigInteger)

    status: Mapped[JobApplicationStatus] = mapped_column(
        SAEnum(
            JobApplicationStatus,
            name="job_application_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        default=JobApplicationStatus.PENDING,
        server_default="pending",
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    candidate_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("candidate.id", ondelete="SET NULL")
    )
