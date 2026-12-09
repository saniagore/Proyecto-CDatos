import os
import urllib.parse
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

# --- Configuración Base de Datos Origen (SQL Server OLTP) ---
OLTP_SERVER = os.getenv("OLTP_SERVER", "localhost")
OLTP_DB = os.getenv("OLTP_DB", "AdventureWorks2025")
OLTP_DRIVER = os.getenv("OLTP_DRIVER", "ODBC Driver 17 for SQL Server")
OLTP_TRUSTED = os.getenv("OLTP_TRUSTED", "yes")
OLTP_USER = os.getenv("OLTP_USER", "")
OLTP_PASSWORD = os.getenv("OLTP_PASSWORD", "")

# --- Configuración Base de Datos Destino (PostgreSQL DW / Datamart) ---
OLAP_HOST = os.getenv("OLAP_HOST", "localhost")
OLAP_PORT = os.getenv("OLAP_PORT", "5432")
OLAP_DB = os.getenv("OLAP_DB", "AdventureWorksDW2025")
OLAP_USER = os.getenv("OLAP_USER", "postgres")
OLAP_PASSWORD = os.getenv("OLAP_PASSWORD", "")
OLAP_SCHEMA = os.getenv("OLAP_SCHEMA", "public")

# --- Configuración Bodega Referencia Entrega 3 (PostgreSQL) ---
ENTREGA3_DB = os.getenv("ENTREGA3_DB", "datamart_ventas")
ENTREGA3_SCHEMA = os.getenv("ENTREGA3_SCHEMA", "ventas")


def get_oltp_engine():
    """Genera la conexión SQLAlchemy para SQL Server (OLTP)."""
    if OLTP_TRUSTED.lower() in ("yes", "true", "1"):
        conn_str = (
            f"DRIVER={{{OLTP_DRIVER}}};"
            f"SERVER={OLTP_SERVER};"
            f"DATABASE={OLTP_DB};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
    else:
        conn_str = (
            f"DRIVER={{{OLTP_DRIVER}}};"
            f"SERVER={OLTP_SERVER};"
            f"DATABASE={OLTP_DB};"
            f"UID={OLTP_USER};"
            f"PWD={OLTP_PASSWORD};"
            "TrustServerCertificate=yes;"
        )
    params = urllib.parse.quote_plus(conn_str)
    return create_engine(f"mssql+pyodbc:///?odbc_connect={params}")


def get_olap_engine():
    """Genera la conexión SQLAlchemy para PostgreSQL (OLAP)."""
    engine_url = f"postgresql+psycopg2://{OLAP_USER}:{OLAP_PASSWORD}@{OLAP_HOST}:{OLAP_PORT}/{OLAP_DB}"
    return create_engine(engine_url)


def get_entrega3_engine():
    """Genera la conexión SQLAlchemy hacia la bodega de Entrega 3 en PostgreSQL."""
    engine_url = f"postgresql+psycopg2://{OLAP_USER}:{OLAP_PASSWORD}@{OLAP_HOST}:{OLAP_PORT}/{ENTREGA3_DB}"
    return create_engine(engine_url)