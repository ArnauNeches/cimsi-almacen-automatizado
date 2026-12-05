from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class SimulatedError(StrEnum):
    NONE = "none"
    TRANSIENT = "transient"
    PERMANENT = "permanent"


class Order(BaseModel):
    order_id: UUID = Field(default_factory=uuid4)
    processing_ms: int = Field(default=1000, ge=50, le=30000)
    simulate_error: SimulatedError = SimulatedError.NONE


class BatchRequest(BaseModel):
    count: int = Field(default=10, ge=1, le=1000)
    processing_ms: int = Field(default=1000, ge=50, le=30000)
    error_every: int = Field(default=0, ge=0, le=1000)
