"""Servicio para procesar pagos recibidos por webhook."""

# import json
import os
from fastapi import HTTPException
import mercadopago
from datetime import datetime
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select
from app.models import Pago
from app.database import SessionLocal
from app.azure.publisher import publish_payment_event
from app.utils.logger import logger

sdk = mercadopago.SDK(os.getenv("MP_ACCESS_TOKEN"))


def process_payment_webhook(event: dict):
    """Procesa el pago recibido desde el webhook."""

    if event.get("type") != "payment":
        return JSONResponse(content={"status": "ignored"}, status_code=200)

    payment_id = event["data"]["id"]
    logger.info("📦 Pago recibido - ID %s ", payment_id)

    try:
        payment_info = sdk.payment().get(payment_id)["response"]
        # print("🔎 payment_info =", json.dumps(payment_info, indent=2))

    except Exception as e:
        logger.exception("❌ Error al obtener información de pago : %s", e)
        raise

    order_id = payment_info.get("external_reference")
    status_mp = payment_info.get("status")

    if not order_id:
        logger.info("⚠️ No se encontró 'external_reference' en el pago")
        return JSONResponse(content={"status": "missing_reference"}, status_code=400)

    with SessionLocal() as db:
        result = db.execute(select(Pago).where(Pago.order_id == order_id))
        pago = result.scalar_one_or_none()

        if not pago:
            logger.info("⚠️ No se encontró pago local para order_id =  %s", order_id)
            return JSONResponse(content={"status": "not_found"}, status_code=404)

        pago.status = status_mp
        db.commit()
        logger.info("[✔] Pago local actualizado a  %s", status_mp)

        if status_mp == "approved":
            publish_payment_event(payment_info)

    return JSONResponse(content={"status": "processed"}, status_code=200)


def retrieve_transaction_url(order_id: str):
    """Obtiene la URL de pago y estado desde la base de datos"""

    with SessionLocal() as db:
        pago = db.query(Pago).filter(Pago.order_id == order_id).first()

        if not pago:
            return JSONResponse(content={"status": "not_found"}, status_code=404)

        return {
            "order_id": order_id,
            "url_payment": pago.url_payment,
            "status": pago.status,
        }


# TO ADMINS

def listar_pagos(
    db,
    status: str = None,
    order_id: str = None,
    desde: datetime = None,
    hasta: datetime = None,
):
    query = db.query(Pago)
    if status:
        query = query.filter(Pago.status == status)
    if order_id:
        query = query.filter(Pago.order_id == order_id)
    if desde:
        query = query.filter(Pago.created_at >= desde)
    if hasta:
        query = query.filter(Pago.created_at <= hasta)
    return query.all()


def actualizar_estado_pago(db, pago_id: str, nuevo_estado: str):
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    pago.status = nuevo_estado
    db.commit()
    db.refresh(pago)
    return pago


def eliminar_pago(db, pago_id: str):
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    db.delete(pago)
    db.commit()
    return {"message": f"Pago {pago_id} eliminado correctamente"}


def pagos_por_order(db, order_id: str):
    return db.query(Pago).filter(Pago.order_id == order_id).all()


def reporte_financiero(
    db, desde: datetime = None, hasta: datetime = None, status: str = None
):
    query = db.query(
        func.count(Pago.id).label("total_pagos"),
        func.sum(Pago.amount).label("monto_total"),
    )
    if status:
        query = query.filter(Pago.status == status)
    if desde:
        query = query.filter(Pago.created_at >= desde)
    if hasta:
        query = query.filter(Pago.created_at <= hasta)
    return query.one()


def auditar_integridad(db):
    """Auditar integridad de pagos"""
    pagos_invalidos = (
        db.query(Pago)
        .filter(
            or_(Pago.url_payment == None, Pago.amount == None, Pago.order_id == None)
        )
        .all()
    )
    return pagos_invalidos
