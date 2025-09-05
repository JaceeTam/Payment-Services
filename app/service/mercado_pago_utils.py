"""THIS IS FOR US"""

import os
import mercadopago
from fastapi import HTTPException  # , Header, status


sdk = mercadopago.SDK(os.getenv("MP_ACCESS_TOKEN"))
API_SECRET_KEY = os.getenv("API_SECRET_KEY")


def create_preference(
    data: dict,
    # x_api_key: str = Header(None),
):
    """Funcion para crear una preferencia de pago"""
    # if x_api_key != API_SECRET_KEY:
    #     raise HTTPException(
    #         status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
    #     )

    user = data.get("user_snapshot", {})
    address = data.get("shipping_address", {})

    items = [
        {
            "title": item["snapshot"]["title"],
            "description": item["snapshot"]["description"],
            "picture_url": item["snapshot"]["picture_url"],
            "quantity": item["quantity"],
            "currency_id": "PEN",
            "unit_price": float(item["unit_price"]),
        }
        for item in data["items"]
    ]

    preference = {
        "items": items,
        "payer": {
            "name": user.get("name"),
            "surname": user.get("surname"),
            "email": user.get("email"),
            "phone": {
                "area_code": str(user.get("area_code", "51")),
                "number": int(user.get("phone_number")),
            },
            "identification": {
                "type": user.get("identification_type"),
                "number": user.get("identification_number"),
            },
            "address": {
                "zip_code": address.get("address_zip_code"),
                "street_name": address.get("address_street_name"),
                "street_number": address.get("address_street_number"),
            },
            # "date_created": "2024-04-01T00:00:00Z",
        },
        "payment_methods": {
            "excluded_payment_methods": [{"id": "amex"}],
            "installments": user.get("installments", 1),
        },
        "back_urls": {
            "success": os.getenv("MP_BACK_URL_SUCCESS"),
            "failure": os.getenv("MP_BACK_URL_FAILURE"),
            "pending": os.getenv("MP_BACK_URL_PENDING"),
        },
        "auto_return": "approved",
        "external_reference": str(data.get("id")),
        "notification_url": os.getenv("CALLBACK_URL"),
    }

    try:
        preference_response = sdk.preference().create(preference)
        response_body = preference_response["response"]
        return response_body
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
