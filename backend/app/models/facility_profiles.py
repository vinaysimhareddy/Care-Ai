"""Laboratory and Pharmacy facility profile and approval models."""
import enum
from sqlalchemy import Column, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base
from app.models.base import TimeStampedModel


class FacilityApprovalStatus(str, enum.Enum):
    """Approval status for Laboratory and Pharmacy registrations reviewed by Admin."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class LabProfile(Base, TimeStampedModel):
    """Laboratory registration profile and admin verification details."""

    __tablename__ = "lab_profiles"

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    lab_name = Column(String(255), nullable=False)
    license_number = Column(String(100), unique=True, nullable=False)
    address = Column(Text, nullable=False)
    approval_status = Column(
        String(20),
        default=FacilityApprovalStatus.PENDING.value,
        nullable=False,
        index=True,
    )
    rejection_reason = Column(Text, nullable=True)

    user = relationship("User", back_populates="lab_profile")

    def __repr__(self) -> str:
        return f"<LabProfile(id={self.id}, lab_name='{self.lab_name}', status='{self.approval_status}')>"


class PharmacyProfile(Base, TimeStampedModel):
    """Pharmacy registration profile and admin verification details."""

    __tablename__ = "pharmacy_profiles"

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    pharmacy_name = Column(String(255), nullable=False)
    license_number = Column(String(100), unique=True, nullable=False)
    address = Column(Text, nullable=False)
    approval_status = Column(
        String(20),
        default=FacilityApprovalStatus.PENDING.value,
        nullable=False,
        index=True,
    )
    rejection_reason = Column(Text, nullable=True)

    user = relationship("User", back_populates="pharmacy_profile")

    def __repr__(self) -> str:
        return f"<PharmacyProfile(id={self.id}, pharmacy_name='{self.pharmacy_name}', status='{self.approval_status}')>"
