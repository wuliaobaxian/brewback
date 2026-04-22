import json
from datetime import date
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    # Stored as a JSON-encoded list, e.g. '["IPA", "Stout"]'
    favorite_styles = Column(Text, nullable=False, default="[]")
    last_visit_date = Column(Date, nullable=True)
    average_spend = Column(Float, nullable=False, default=0.0)
    total_visits = Column(Integer, nullable=False, default=0)

    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")

    # ---------- helpers ----------

    def get_favorite_styles(self) -> list[str]:
        return json.loads(self.favorite_styles)

    def set_favorite_styles(self, styles: list[str]) -> None:
        self.favorite_styles = json.dumps(styles)

    @property
    def segment(self) -> str:
        """Derived segment label — not stored, computed on the fly."""
        if self.last_visit_date is None:
            return "Unknown"
        days_ago = (date.today() - self.last_visit_date).days
        return "Churning" if days_ago > 14 else "Loyalist"

    def __repr__(self) -> str:
        return f"<User id={self.id} name={self.name!r} segment={self.segment}>"


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False)
    beer_name = Column(String, nullable=False)
    style = Column(String, nullable=False)
    price = Column(Float, nullable=False)

    user = relationship("User", back_populates="orders")

    def __repr__(self) -> str:
        return f"<Order id={self.id} user_id={self.user_id} beer={self.beer_name!r}>"


class CampaignResult(Base):
    __tablename__ = "campaign_results"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    # Matches Strategy.strategy_type: new_arrival_alert | exclusive_experience |
    # frequency_reward | discovery_offer
    strategy_type = Column(String, nullable=False)
    message_sent_at = Column(DateTime, nullable=False)
    converted = Column(Boolean, nullable=False, default=False)
    coupon_redeemed = Column(Boolean, nullable=False, default=False)
    subsequent_7d_visit = Column(Boolean, nullable=False, default=False)

    user = relationship("User")

    def __repr__(self) -> str:
        return (
            f"<CampaignResult id={self.id} user_id={self.user_id} "
            f"strategy={self.strategy_type!r} converted={self.converted}>"
        )
