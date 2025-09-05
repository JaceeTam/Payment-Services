"""Esquemas para el manejo de información para la base de datos"""

import uuid
from datetime import datetime
from pydantic import BaseModel, field_validator


class PaymentCreate(BaseModel):
    """Esquema para crear un nuevo pago"""

    order_id: str
    status: str = "pending"
    amount: float
    url_payment: str

    @field_validator("order_id")
    @classmethod
    def validar_uuid(cls, v: str) -> str:
        """Valida que el order_id sea un UUID válido"""
        try:
            uuid.UUID(v)
        except ValueError as e:
            raise ValueError("order_id debe ser un UUID válido") from e
        return v

    model_config = {"from_attributes": True}


class PaymentOut(BaseModel):
    """Esquema de salida para un pago"""

    id: str
    order_id: str
    status: str
    amount: float
    url_payment: str
    created_at: datetime

    model_config = {"from_attributes": True}
