"""Validated API inputs; monetary amounts remain decimal until converted to minor units."""
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator

class TransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=8,max_length=80,pattern=r"^[A-Za-z0-9_-]+$")
    kind: Literal["card","transfer"]
    name: str = Field(min_length=1,max_length=80)
    amount: Decimal = Field(gt=0,le=1_000_000_000,allow_inf_nan=False)
    currency: Literal["USD","LBP"]
    new_device: bool = False
    foreign_location: bool = False
    recent_attempts: int = Field(default=0,ge=0,le=8)
    late_night: bool = False

    @field_validator("name")
    @classmethod
    def clean_name(cls,value):
        cleaned=value.strip()
        if not cleaned or any(ord(c)<32 for c in cleaned):
            raise ValueError("Enter a valid merchant or recipient.")
        return cleaned

class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve","reject"]

class FreezeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frozen: bool

class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal["RESET_DEMO"]
