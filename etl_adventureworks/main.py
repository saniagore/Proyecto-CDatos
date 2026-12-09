import logging
import os
from datetime import datetime
import pandas as pd

from .config import OLAP_SCHEMA, get_olap_engine
from .load import execute_sql_file, load_to_postgres, get_last_order_date
from .extract import (
    extract_sales_order_header,
    extract_sales_order_detail,
    extract_customer,
    extract_person,
    extract_store,
    extract_product,
    extract_product_subcategory,
    extract_product_category,
    extract_sales_territory,
    extract_address,
    extract_state_province,
    extract_country_region,
    extract_currency,
    extract_currency_rate,
    extract_special_offer,
    extract_employee,
    extract_sales_person,
    extract_sales_reason,
    extract_sales_order_header_sales_reason,
    extract_product_cost_history,
)
from .transform.dim_motivo import transform_dim_sales_reason
from .transform.dim_empleado import transform_dim_employee
from .transform.dim_moneda import transform_dim_currency
from .transform.dim_promocion import transform_dim_promotion
from .transform.dim_date import transform_dim_date
from .transform.dim_categorias import (
    transform_dim_product_category,
    transform_dim_product_subcategory
)
from .transform.dim_geografia import (
    transform_dim_sales_territory,
    transform_dim_geography
)
from .transform.dim_producto import transform_dim_producto
from .transform.dim_cliente import transform_dim_cliente
from .transform.dim_revendedor import transform_dim_revendedor
from .transform.hechos import (
    transform_fact_internet_sales,
    transform_fact_reseller_sales,
    transform_fact_internet_sales_reason,
)

os.makedirs("etl_adventureworks/logs", exist_ok=True)
log_file = f"etl_adventureworks/logs/etl_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    filename=log_file,
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)


def filtrar_fechas_nuevas(df_dim_date: pd.DataFrame) -> pd.DataFrame:
    """
    Evita duplicados en DimDate cuando se corre en modo incremental,
    filtrando únicamente los DateKey que aún no existen en PostgreSQL.
    """
    if df_dim_date.empty:
        return df_dim_date
    engine = get_olap_engine()
    try:
        existentes = pd.read_sql(f"SELECT datekey FROM {OLAP_SCHEMA}.dimdate", con=engine)
        return df_dim_date[~df_dim_date['DateKey'].isin(existentes['datekey'])]
    except Exception:
        return df_dim_date


def run_etl():
    print("Iniciando pipeline ETL para Datamarts de AdventureWorks...")
    logging.info("Inicio del proceso ETL")

    # 1. Crear tablas en PostgreSQL si no existen (DDL)
    ddl_path = os.path.join(os.path.dirname(__file__), "ddl", "crear_tablas.sql")
    if os.path.exists(ddl_path):
        print("-> Verificando/creando tablas DDL en PostgreSQL...")
        try:
            execute_sql_file(ddl_path)
            logging.info("DDL ejecutado exitosamente.")
        except Exception as e:
            logging.warning(f"Aviso en DDL: {e}")

    # Determinar fecha de corte incremental (Watermark o variable en .env)
    fecha_desde = os.getenv("ETL_FECHA_DESDE") or get_last_order_date()
    if fecha_desde:
        print(f"-> Modo INCREMENTAL activo: extrayendo ventas posteriores a {fecha_desde}")
        logging.info(f"Extracción incremental desde: {fecha_desde}")
    else:
        print("-> Modo CARGA INICIAL: extrayendo todo el histórico de ventas")
        logging.info("Extracción completa inicial")

    # 2. Extracción (Extract) con Pandas
    print("\n--- PASO 1: Extrayendo datos operacionales (SQL Server) ---")
    df_soh = extract_sales_order_header(fecha_desde)
    df_sod = extract_sales_order_detail(fecha_desde)
    df_header_reason = extract_sales_order_header_sales_reason(fecha_desde)

    # Si estamos en modo incremental y no hay órdenes nuevas, terminar sin tocar PostgreSQL
    if fecha_desde and df_soh.empty:
        print("\nOK: No se encontraron órdenes nuevas posteriores a la última carga. El Datamart ya está actualizado.")
        logging.info("Sin registros nuevos para procesar. Fin del ETL.")
        return

    # Tablas necesarias tanto en carga inicial como incremental
    df_cust = extract_customer()
    df_prod = extract_product()
    df_currency_rate = extract_currency_rate()
    df_currency = extract_currency()
    df_cost_history = extract_product_cost_history()

    # Dimensiones maestras (se extraen solo si es carga inicial)
    if not fecha_desde:
        df_person = extract_person()
        df_store = extract_store()
        df_subcat = extract_product_subcategory()
        df_cat = extract_product_category()
        df_territory = extract_sales_territory()
        df_address = extract_address()
        df_sp = extract_state_province()
        df_cr = extract_country_region()
        df_offer = extract_special_offer()
        df_employee = extract_employee()
        df_sales_person = extract_sales_person()
        df_reason = extract_sales_reason()

    logging.info("Extracción completada.")

    # 3. Transformación (Transform) con Pandas
    print("\n--- PASO 2: Transformando dimensiones y hechos con Pandas ---")

    df_dim_date = transform_dim_date(df_soh)
    df_dim_currency = transform_dim_currency(df_currency)

    if not fecha_desde:
        df_dim_territory = transform_dim_sales_territory(df_territory)
        df_dim_geo = transform_dim_geography(df_address, df_sp, df_cr)
        df_dim_cat = transform_dim_product_category(df_cat)
        df_dim_subcat = transform_dim_product_subcategory(df_subcat)
        df_dim_producto = transform_dim_producto(df_prod, df_subcat, df_cat)
        df_dim_cliente = transform_dim_cliente(df_cust, df_person)
        df_dim_revendedor = transform_dim_revendedor(df_cust, df_store)
        df_dim_promo = transform_dim_promotion(df_offer)
        df_dim_employee = transform_dim_employee(df_employee, df_person, df_sales_person)
        df_dim_reason = transform_dim_sales_reason(df_reason)

    # Hechos
    df_fact_internet = transform_fact_internet_sales(
        df_soh, df_sod, df_cost_history, df_currency_rate, df_dim_currency
    )
    df_fact_reseller = transform_fact_reseller_sales(
        df_soh, df_sod, df_cust, df_cost_history, df_currency_rate, df_dim_currency, df_prod
    )
    df_fact_internet_reason = transform_fact_internet_sales_reason(
        df_soh, df_sod, df_header_reason
    )
    logging.info("Transformación completada con éxito.")

    # 4. Carga (Load) a PostgreSQL en orden estricto de dependencias FK
    print("\n--- PASO 3: Cargando datos a PostgreSQL (OLAP) ---")

    if fecha_desde:
        df_dim_date_nuevas = filtrar_fechas_nuevas(df_dim_date)
        if not df_dim_date_nuevas.empty:
            load_to_postgres(df_dim_date_nuevas, "DimDate", if_exists='append')
        else:
            print("-> DimDate ya contiene todas las fechas necesarias.")
    else:
        load_to_postgres(df_dim_date, "DimDate", if_exists='truncate_first')
        load_to_postgres(df_dim_territory, "DimSalesTerritory", if_exists='truncate_first')
        load_to_postgres(df_dim_cat, "DimProductCategory", if_exists='truncate_first')
        load_to_postgres(df_dim_subcat, "DimProductSubcategory", if_exists='truncate_first')
        load_to_postgres(df_dim_geo, "DimGeography", if_exists='truncate_first')
        load_to_postgres(df_dim_producto, "DimProduct", if_exists='truncate_first')

        df_dim_cliente['GeographyKey'] = None
        df_dim_revendedor['GeographyKey'] = None
        load_to_postgres(df_dim_cliente, "DimCustomer", if_exists='truncate_first')
        load_to_postgres(df_dim_revendedor, "DimReseller", if_exists='truncate_first')

        load_to_postgres(df_dim_currency, "DimCurrency", if_exists='truncate_first')
        load_to_postgres(df_dim_promo, "DimPromotion", if_exists='truncate_first')
        load_to_postgres(df_dim_employee, "DimEmployee", if_exists='truncate_first')
        load_to_postgres(df_dim_reason, "DimSalesReason", if_exists='truncate_first')

    # Hechos: 'append' si es incremental, 'truncate_first' si es carga inicial
    modo_carga_hechos = 'append' if fecha_desde else 'truncate_first'

    if not df_fact_internet.empty:
        load_to_postgres(df_fact_internet, "FactInternetSales", if_exists=modo_carga_hechos)
    else:
        print("-> Sin registros nuevos para FactInternetSales.")

    if not df_fact_reseller.empty:
        load_to_postgres(df_fact_reseller, "FactResellerSales", if_exists=modo_carga_hechos)
    else:
        print("-> Sin registros nuevos para FactResellerSales.")

    if not df_fact_internet_reason.empty:
        load_to_postgres(df_fact_internet_reason, "FactInternetSalesReason", if_exists=modo_carga_hechos)
    else:
        print("-> Sin registros nuevos para FactInternetSalesReason.")

    logging.info("Carga de dimensiones y hechos finalizada.")
    print("\nOK: Pipeline ETL completado exitosamente!")


if __name__ == "__main__":
    run_etl()