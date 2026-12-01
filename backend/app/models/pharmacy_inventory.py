"""SQLAlchemy model for Pharmacy medicine inventory and stock tracking."""
from sqlalchemy import Boolean, Column, Integer, String, Text, text

from app.database.base import Base
from app.models.base import TimeStampedModel


class PharmacyInventory(Base, TimeStampedModel):
    """Dispensary medicine catalog and live stock availability."""

    __tablename__ = "pharmacy_inventory"

    medicine_name = Column(String(200), nullable=False, unique=True, index=True)
    generic_name = Column(String(200), nullable=True, index=True)
    category = Column(String(120), nullable=False, index=True)
    dosage_form = Column(String(80), nullable=False)
    strength = Column(String(80), nullable=False)
    stock_quantity = Column(Integer, nullable=False, default=0, server_default=text("0"))
    unit = Column(String(40), nullable=False, default="units", server_default=text("'units'"))
    reorder_level = Column(Integer, nullable=False, default=20, server_default=text("20"))
    storage_instructions = Column(String(255), nullable=True)
    precautions = Column(Text, nullable=True)
    requires_prescription = Column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    is_active = Column(
        Boolean, nullable=False, default=True, server_default=text("true"), index=True
    )

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.reorder_level

    def __repr__(self) -> str:
        return (
            f"<PharmacyInventory(id={self.id}, medicine='{self.medicine_name}', "
            f"stock={self.stock_quantity} {self.unit})>"
        )
