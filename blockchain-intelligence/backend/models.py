from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel

SAT_PER_BTC = 1e8


def to_btc(sat: int | None) -> float:
    return round((sat or 0) / SAT_PER_BTC, 8)


class FlagOut(BaseModel):
    flag_type: str
    confidence: float
    detail: str
    created_at: datetime


class WalletProfile(BaseModel):
    address: str
    total_inflow_sat: int
    total_inflow_btc: float
    total_outflow_sat: int
    total_outflow_btc: float
    net_flow_sat: int
    net_flow_btc: float
    tx_count: int
    unique_counterparties: int
    risk_score: float
    label: str | None
    category: str | None
    first_seen_block: int | None
    last_seen_block: int | None
    flags: list[FlagOut]


class TimelinePoint(BaseModel):
    block_number: int
    block_timestamp: datetime
    inflow_sat: int
    inflow_btc: float
    outflow_sat: int
    outflow_btc: float


class TraceHop(BaseModel):
    from_address: str
    to_address: str
    value_sat: int
    value_btc: float
    block_number: int
    tx_hash: str


class TraceResult(BaseModel):
    origin: str
    hops: list[TraceHop]


class BlockSummary(BaseModel):
    block_number: int
    block_timestamp: datetime
    tx_count: int
    total_volume_sat: int
    total_volume_btc: float
    unique_wallets: int
    whale_dominance: float


class BlockWalletRow(BaseModel):
    address: str
    inflow_sat: int
    inflow_btc: float
    outflow_sat: int
    outflow_btc: float
    risk_score: float
    label: str | None


class HotspotWallet(BaseModel):
    address: str
    total_volume_sat: int
    total_volume_btc: float
    total_inflow_sat: int
    total_outflow_sat: int
    tx_count: int
    risk_score: float
    label: str | None


class FlaggedWallet(BaseModel):
    address: str
    risk_score: float
    tx_count: int
    total_inflow_sat: int
    total_outflow_sat: int
    label: str | None
    flag_count: int
    top_flags: list[FlagOut]
