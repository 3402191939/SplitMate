from pydantic import BaseModel, ConfigDict, Field


def to_camel(name: str) -> str:
    first, *rest = name.split("_")
    return first + "".join(word.capitalize() for word in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


class LocationRead(ApiModel):
    id: int
    name: str


class EdgeRead(ApiModel):
    from_stop_id: int
    to_stop_id: int
    distance_meters: int


class RouteStopRead(ApiModel):
    stop_id: int
    name: str
    position: int


class RoutePreviewRead(ApiModel):
    stops: list[RouteStopRead]
    segments: list[EdgeRead]
    total_distance_meters: int


class RouteCreate(ApiModel):
    start_id: int = Field(gt=0)
    end_id: int = Field(gt=0)


class RouteSavedRead(RoutePreviewRead):
    route_id: int
    group_id: int
