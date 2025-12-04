from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional, List
from datetime import datetime


class OperatorBase(BaseModel):
    name: str
    email: EmailStr
    is_active: bool = True
    max_load: int = 10


class OperatorCreate(OperatorBase):
    pass


class Operator(OperatorBase):
    id: int
    current_load: int

    model_config = ConfigDict(from_attributes=True)  # Заменяем class Config


class SourceBase(BaseModel):
    name: str
    description: Optional[str] = None


class SourceCreate(SourceBase):
    pass


class Source(SourceBase):
    id: int

    model_config = ConfigDict(from_attributes=True)  # Заменяем class Config


class OperatorSourceWeightBase(BaseModel):
    operator_id: int
    source_id: int
    weight: int = 1


class OperatorSourceWeightCreate(OperatorSourceWeightBase):
    pass


class OperatorSourceWeight(OperatorSourceWeightBase):
    id: int

    model_config = ConfigDict(from_attributes=True)  # Заменяем class Config


class LeadBase(BaseModel):
    phone: str
    email: Optional[EmailStr] = None
    name: Optional[str] = None


class LeadCreate(LeadBase):
    pass


class Lead(LeadBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)  # Заменяем class Config


class ContactBase(BaseModel):
    lead_phone: str
    source_id: int
    message: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class Contact(ContactBase):
    id: int
    lead_id: int
    operator_id: Optional[int] = None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)  # Заменяем class Config


class DistributionStats(BaseModel):
    source_id: int
    operator_id: int
    weight: int
    assigned_count: int
    percentage: float