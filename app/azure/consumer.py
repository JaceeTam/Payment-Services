"""Consumidor de evento (Azure Bus Service) en Payment Service."""

import os
import json
from dotenv import load_dotenv

from azure.servicebus import ServiceBusClient, ServiceBusMessage, ServiceBusReceiveMode
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Pago
from app.service.mercado_pago_utils import create_preference
from app.utils.logger import logger

load_dotenv()

SERVICE_BUS_CONNECTION = os.getenv("AZURE_SERVICE_BUS_CONNECTION")
TOPIC_NAME = os.getenv("TOPIC_NAME_CONSUMER")
SUBSCRIPTION_NAME = os.getenv("SUBSCRIPTION_NAME_CONSUMER")


def process_order_event(order_data: dict):
    """
    Procesa un evento de orden recibido:
    1) Busca la orden por ID, estado y el total.
    """

    order_id = order_data.get("id")
    estado_pago = order_data.get("status")
    total = order_data.get("total_amount")

    if not order_id or not estado_pago or total is None:
        logger.info("[!] Evento inválido: faltan campos clave.")
        return

    # Aquí decides qué hacer con esos datos.
    with SessionLocal() as db:
        result = db.execute(select(Pago).where(Pago.order_id == order_id))
        pago = result.scalar_one_or_none()

        if pago:
            logger.info("[!] Ya existe un pago con order_id = %s ", order_id)
        else:

            responde = create_preference(data=order_data)
            init_point = responde.get("init_point")
            sandbox_point = responde.get("sandbox_init_point")

            if not init_point:
                logger.error("[✖] No se generó correctamente la URL de pago.")
                return

            # Creamos el nuevo Pago con estado "pending"
            nuevo_pago = Pago(
                order_id=order_id,
                status="pending",
                amount=total,
                url_payment=init_point,
            )
            db.add(nuevo_pago)
            db.commit()
            db.refresh(nuevo_pago)
            logger.info("✅ Pago creado (pendiente) para order_id = %s ", {order_id})

            # Aquí puedes:
            # - Guardar esa URL en el registro Pago (si agregas un campo `payment_url`)
            # - O bien enviarla por correo / retornar la URL a algún frontend
            logger.info("[🔗] URL de pago generada : %s ", {init_point})
            logger.info("[🔗] URL de prueba generada : %s ", {sandbox_point})


def handle_message(message: ServiceBusMessage):
    """
    Decodifica el mensaje recibido desde 'orders-topic' y
    llama a `process_order_event()` para crearlo en la BD + generar URL.
    """
    try:
        # El body viene en bytes, así que lo decodificamos:
        body_bytes = b"".join(message.body)
        body = json.loads(body_bytes.decode("utf-8"))
        logger.info("[📥] OrderCreated recibido")
        process_order_event(body)
    except (json.JSONDecodeError, AttributeError) as e:
        logger.error("[✖] Error decodificando mensaje : %s ", {e})
    except TypeError as e:
        logger.error("[✖] Error de tipo en mensaje : %s ", {e})


def consume_events():
    """
    Bucle infinito que escucha eventos en orders-topic → payments-sub.
    Para cada mensaje, ejecuta handle_message() y marca el mensaje como completado.
    """
    with ServiceBusClient.from_connection_string(SERVICE_BUS_CONNECTION) as client:
        receiver = client.get_subscription_receiver(
            topic_name=TOPIC_NAME,
            subscription_name=SUBSCRIPTION_NAME,
            receive_mode=ServiceBusReceiveMode.PEEK_LOCK,
        )
        with receiver:
            logger.info("[🔄] Payment Service esperando eventos de órdenes ...")
            while True:
                received_msgs = receiver.receive_messages(
                    max_message_count=1, max_wait_time=5
                )
                for msg in received_msgs:
                    try:
                        handle_message(msg)
                        receiver.complete_message(msg)
                    except Exception as e:  # pylint: disable=broad-exception-caught
                        logger.error("[✖] Fallo al procesar mensaje: %s", str(e))
                        receiver.abandon_message(msg)


if __name__ == "__main__":
    consume_events()
