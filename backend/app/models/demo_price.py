import datetime as dt
from sqlmodel import SQLModel, Field


class DemoPrice(SQLModel, table=True):
    __tablename__ = "demo_prices"

    date: dt.date = Field(primary_key=True)
    ticker: str = Field(primary_key=True)
    close: float
    returns: float
    pnl: float


class DemoPriceRead(SQLModel):
    date: dt.date
    ticker: str
    close: float
    returns: float
    pnl: float
