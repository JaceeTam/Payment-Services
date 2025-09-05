"""Ruta para recibir y procesar webhooks de Mercado Pago."""

from datetime import datetime
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.service.payment_service import (
    actualizar_estado_pago,
    auditar_integridad,
    eliminar_pago,
    listar_pagos,
    pagos_por_order,
    process_payment_webhook,
    retrieve_transaction_url,
)
from app.utils.logger import logger

router = APIRouter()


def get_db():
    """Genera una sesión de base de datos por solicitud."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/webhook")
def webhook(event: Dict[str, Any]):
    """Recibe eventos de Mercado Pago (webhook) y lo procesa"""
    try:
        return process_payment_webhook(event)
    except Exception as e:
        logger.error("❌ Error procesando webhook: %s", e)
        raise HTTPException(status_code=500, detail="Webhook processing failed") from e


@router.get("/transaction-url")
def get_transaction_url(order_id: str):
    """Endpoint para obtener la URL de pago y estado por order_id"""
    return retrieve_transaction_url(order_id)


# TO ADMINS

@router.get("/", summary="Listar todos los pagos con filtros opcionales")
def get_all_payments(
    status: str = Query(None),
    order_id: str = Query(None),
    desde: datetime = Query(None),
    hasta: datetime = Query(None),
    db: Session = Depends(get_db),
):
    return listar_pagos(db, status=status, order_id=order_id, desde=desde, hasta=hasta)


@router.patch("/{pago_id}/status", summary="Actualizar estado de un pago")
def update_payment_status(
    pago_id: str, nuevo_estado: str, db: Session = Depends(get_db)
):
    return actualizar_estado_pago(db, pago_id, nuevo_estado)


@router.delete("/{pago_id}", summary="Eliminar un pago por ID")
def delete_payment(pago_id: str, db: Session = Depends(get_db)):
    return eliminar_pago(db, pago_id)


@router.get("/order/{order_id}", summary="Obtener pagos por order_id")
def get_payments_by_order(order_id: str, db: Session = Depends(get_db)):
    return pagos_por_order(db, order_id)


@router.get("/audit", summary="Auditar integridad de pagos")
def audit_payments(db: Session = Depends(get_db)):
    return auditar_integridad(db)
