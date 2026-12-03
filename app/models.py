from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class Item(BaseModel):
    description: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0, allow_inf_nan=False)

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Item description cannot be empty")
        return v.strip()


class ApplicationRequest(BaseModel):
    applicant_name: str = Field(..., min_length=1)
    address: Optional[str] = None
    application_date: str  # ISO format: YYYY-MM-DD
    is_priority: bool = False
    remarks: Optional[str] = None
    reference_number: Optional[str] = None
    currency: str = "BDT"
    items: List[Item] = Field(..., min_length=1)

    @field_validator("applicant_name")
    @classmethod
    def applicant_name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Applicant name cannot be empty")
        return v.strip()

    @field_validator("application_date")
    @classmethod
    def validate_application_date(cls, v: str) -> str:
        if len(v) != 10:
            raise ValueError("application_date must be in YYYY-MM-DD format")
        try:
            parsed = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("application_date must be a valid calendar date in YYYY-MM-DD format")
        if parsed > date.today():
            raise ValueError("application_date cannot be in the future")
        return v