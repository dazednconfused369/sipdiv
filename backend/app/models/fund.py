from datetime import date

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.postgres import Base


class Fund(Base):
    __tablename__ = "funds"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    amfi_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)

    holdings: Mapped[list["Holding"]] = relationship(
        back_populates="fund", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_funds_category_name", "category", "name"),)


class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(primary_key=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id", ondelete="CASCADE"), nullable=False)
    stock_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ticker: Mapped[str | None] = mapped_column(String(50), nullable=True)
    isin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    weight_percentage: Mapped[float] = mapped_column(Numeric(6, 3), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)

    fund: Mapped["Fund"] = relationship(back_populates="holdings")

    __table_args__ = (
        UniqueConstraint("fund_id", "stock_name", "as_of_date", name="uq_holding_fund_stock_date"),
        Index("ix_holdings_fund_date", "fund_id", "as_of_date"),
    )
