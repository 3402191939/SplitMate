"""Clients supply payment details; the server derives the date and shares."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TripExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1, max_length=1000)
    amountCents: Annotated[int, Field(strict=True, gt=0, le=2147483647)]
    payerId: Annotated[int, Field(strict=True, gt=0, le=2147483647)]

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value):
        return value.strip() if isinstance(value, str) else value
