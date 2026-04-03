import datetime as dt

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class DatasetCatalog(SQLModel, table=True):
    __tablename__ = "dataset_catalog"

    table_name: str = Field(primary_key=True)
    display_name: str
    description: str
    owner_role: str = Field(default="financial_data_engineer")
    business_domain: str = Field(default="market_data")
    field_descriptions: dict[str, str] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
    )
    default_time_column: str = Field(default="date")
    default_entity_column: str = Field(default="ticker")
    created_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)
    updated_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)


class DatasetCatalogSummaryRead(SQLModel):
    table_name: str
    display_name: str
    description: str
    owner_role: str
    business_domain: str
    row_count: int
    latest_date: str | None = None
    freshness_status: str
    days_since_update: int | None = None


class DatasetColumnRead(SQLModel):
    name: str
    type: str
    nullable: bool
    default: str | None = None
    description: str | None = None


class TickerCoverageRead(SQLModel):
    ticker: str
    days: int
    from_date: str | None = None
    to_date: str | None = None
    coverage_pct: float | None = None
    missing_count: int | None = None
    anomaly_count: int | None = None


class DatasetProfileRead(SQLModel):
    table_name: str
    display_name: str
    description: str
    owner_role: str
    business_domain: str
    default_time_column: str
    default_entity_column: str
    row_count: int
    latest_date: str | None = None
    freshness_status: str
    days_since_update: int | None = None
    stale_threshold_days: int | None = None
    columns: list[DatasetColumnRead]
    ticker_coverage: list[TickerCoverageRead]
    sample_rows: list[dict]
    data_quality_summary: dict
