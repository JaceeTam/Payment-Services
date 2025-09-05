"""Archivo principal, Servicio API REST Payment Service"""

from sqlalchemy import inspect
from fastapi import FastAPI
from app.database import engine
from app.routes import webhook
from app.models import Base
from app.utils.logger import logger


inspector = inspect(engine)
tables = set(inspector.get_table_names())

for name, table in Base.metadata.tables.items():
    if name in tables:
        logger.info("La tabla '%s' ya existe. Se omite su creación.", name)
    else:
        logger.info("Creando la tabla '%s'...", name)
        table.create(bind=engine)

app = FastAPI(title="API de Servicio de Pagos", version="1.0.0")

app.include_router(
    webhook.router,
    prefix="/payment",
    tags=["Pagos"],
    responses={404: {"description": "No encontrado"}},
)
