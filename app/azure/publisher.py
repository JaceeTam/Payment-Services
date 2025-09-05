"""Publicador de eventos de pago en Azure Service Bus con reintentos y WebSockets"""

import os
import json
import uuid
import time
from datetime import datetime
from azure.servicebus import ServiceBusClient, ServiceBusMessage, TransportType
from azure.core.exceptions import (
    AzureError,
    HttpResponseError,
    ClientAuthenticationError,
    ResourceExistsError,
)
from requests.exceptions import RequestException
from app.utils.logger import logger

CONNECTION_STR = os.getenv("AZURE_SERVICE_BUS_CONNECTION")
TOPIC_NAME = os.getenv("TOPIC_NAME_PUBLISHER")
MAX_RETRIES = 3
RETRY_DELAY = 1.5


def serialize_dates(obj):
    """Serializa las fechas para que sea compatible con JSON"""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


def publish_payment_event(payment_data: dict) -> None:
    """
    Publica un evento de pago aprobado en Azure Service Bus.
    - Usa AmqpOverWebsocket para evitar bloqueos de puerto.
    - Reintenta hasta MAX_RETRIES veces en caso de fallo transitorio.
    """
    message_id = str(uuid.uuid4())
    attempts = 0

    # Construir el cuerpo simplificado
    body_dict = {
        "payment_id": payment_data.get("id"),
        "status": payment_data.get("status"),
        "amount": payment_data.get("transaction_amount"),
        "email": payment_data.get("payer", {}).get("email", "desconocido"),
        "order_id": payment_data.get("external_reference"),
        "date_approved": payment_data.get("date_approved"),
        "last_four_digits": payment_data.get("card", {}).get("last_four_digits"),
        "items": [
            {
                "title": item.get("title"),
                "description": item.get("description"),
                "unit_price": item.get("unit_price"),
                "quantity": item.get("quantity"),
                "picture_url": item.get("picture_url"),
            }
            for item in payment_data.get("additional_info", {}).get("items", [])
            if isinstance(item, dict)
        ],
    }

    # Serializamos una sola vez
    body_json = json.dumps(body_dict, default=serialize_dates)

    while attempts < MAX_RETRIES:
        try:
            # Cada intento crea su propio cliente (innecesario cerrar sender)
            with ServiceBusClient.from_connection_string(
                conn_str=CONNECTION_STR, transport_type=TransportType.AmqpOverWebsocket
            ) as client:
                sender = client.get_topic_sender(topic_name=TOPIC_NAME)
                with sender:
                    msg = ServiceBusMessage(
                        body=body_json,
                        message_id=message_id,
                        subject="payment_approved",
                        application_properties={
                            "event_type": "Payment",
                            "usuario_id": body_dict["email"],
                        },
                    )
                    sender.send_messages(msg)
            logger.info("✅ Evento de pago enviado ID : %s ", {message_id})
            return

        except (
            HttpResponseError,
            ClientAuthenticationError,
            ResourceExistsError,
            AzureError,
        ) as e:
            attempts += 1
            logger.warning("⚠️ AzureError intento %s / %s: %s", attempts, MAX_RETRIES, e)

            time.sleep(RETRY_DELAY)

        except (ConnectionError, TimeoutError, RequestException, OSError) as e:
            attempts += 1
            logger.warning(
                "⚠️ Conexión fallo intento %s / %s: %s", attempts, MAX_RETRIES, e
            )
            time.sleep(RETRY_DELAY)

        except (TypeError, json.JSONDecodeError) as e:
            logger.info("❌ Error en JSON, abortando : %s", {e})
            break

    # Si llegamos aquí, todos los reintentos fallaron
    logger.error(
        "❌ [FATAL] No se pudo enviar el evento de pago tras múltiples intentos."
    )
