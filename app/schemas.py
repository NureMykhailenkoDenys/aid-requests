"""Схеми входу (docs/requirements.md, розділ 4): типи, обов'язковість, невідомі поля, довжини."""
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

Unit = Literal["pcs", "pack", "kg", "l", "set"]
Category = Literal["food", "medicine", "clothes", "equipment"]
Urgency = Literal["low", "medium", "high"]
Status = Literal["NEW", "APPROVED", "PACKED", "DELIVERED", "REJECTED"]


def check_volunteer(value):
    if value not in (1, 2, 3):
        raise ValueError("unknown volunteer, expected 1, 2 or 3")
    return value


def check_encodable(value):
    # JSON дозволяє "\ud800", але такий рядок не записати в UTF-8
    if any("\ud800" <= ch <= "\udfff" for ch in value):
        raise ValueError("text contains invalid Unicode characters")
    return value


VolunteerId = Annotated[int, AfterValidator(check_volunteer)]


def trimmed(low, high):
    """Рядок, довжину якого перевіряють після видалення крайніх пробілів."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=low, max_length=high),
                     AfterValidator(check_encodable)]


class StrictModel(BaseModel):
    # невідомі поля -> 422 (V-01); суворі типи: "2" чи true замість 2 -> 422 (V-02)
    model_config = ConfigDict(extra="forbid", strict=True)


class ItemCreate(StrictModel):
    name: trimmed(1, 120)
    quantity: int = Field(ge=1, le=100_000)
    unit: Unit


class RequestCreate(StrictModel):
    title: trimmed(3, 120)
    description: Annotated[str, Field(max_length=2000), AfterValidator(check_encodable)] = ""
    author_id: VolunteerId
    items: list[ItemCreate] = Field(min_length=1, max_length=50)


class RequestPatch(StrictModel):
    # типове None не перевіряється: пропущене поле допустиме, явний null -> 422 (розділ 6)
    category: Category = None
    urgency: Urgency = None
    responsible_id: VolunteerId | None = None

    @model_validator(mode="after")
    def check_not_empty(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        return self


class StatusChange(StrictModel):
    status: Status
    volunteer_id: VolunteerId


class CommentCreate(StrictModel):
    author_id: VolunteerId
    text: trimmed(1, 1000)
