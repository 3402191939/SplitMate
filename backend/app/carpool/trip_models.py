from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TripCreate(BaseModel):
    trip_date: date = Field(alias="tripDate")
    description: str = Field(min_length=1, max_length=1000)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value):
        return value.strip() if isinstance(value, str) else value


class UsageUpsert(BaseModel):
    pickup_location_id: int = Field(gt=0, alias="pickupLocationId")
    dropoff_location_id: int = Field(gt=0, alias="dropoffLocationId")

    model_config = ConfigDict(populate_by_name=True)


class TripCreated(BaseModel):
    id: int


class PassengerUsageRead(BaseModel):
    user_id: int = Field(alias="userId")
    user_name: str = Field(alias="userName")
    pickup_location_id: int = Field(alias="pickupLocationId")
    dropoff_location_id: int = Field(alias="dropoffLocationId")
    distance_meters: int = Field(alias="distanceMeters")

    model_config = ConfigDict(populate_by_name=True)


class TripRead(BaseModel):
    id: int
    group_id: int = Field(alias="groupId")
    trip_date: date = Field(alias="tripDate")
    description: str
    locked: bool
    passengers: list[PassengerUsageRead]

    model_config = ConfigDict(populate_by_name=True)
