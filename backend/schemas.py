"""Pydantic models for API request validation and response serialization."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EquipmentStatus = Literal["Available", "In Use", "Maintenance", "Faulty"]

EQUIPMENT_TYPES = (
    "ROV Unit",
    "Camera",
    "Sonar",
    "Thruster",
    "Sensor",
    "Tether",
    "Power / Battery",
    "Other",
)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserInfo(BaseModel):
    username: str
    role: str


class LoginResponse(BaseModel):
    token: str
    user: UserInfo


class EquipmentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(..., min_length=1, max_length=50)
    status: EquipmentStatus = "Available"


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(EquipmentBase):
    pass


class EquipmentStatusUpdate(BaseModel):
    status: EquipmentStatus


class EquipmentItem(EquipmentBase):
    id: int
    created_at: str
    updated_at: str
