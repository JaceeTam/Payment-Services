"""Modelo del servicio de pagos para la base de datos"""

# pylint: disable=not-callable

import uuid
from sqlalchemy import (
    Column,
    DateTime,
    String,
    Float,
    func,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def generar_uuid():
    """Genera un UUID único como cadena"""
    return str(uuid.uuid4())


class Pago(Base):
    """Representa el pago de un pedido"""

    __tablename__ = "payments"

    id = Column(String(40), primary_key=True, default=generar_uuid)
    order_id = Column(String(40), nullable=False)
    status = Column(String(40), default="pendiente")
    amount = Column(Float, nullable=False)
    url_payment = Column(String(250), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
