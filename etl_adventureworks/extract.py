import pandas as pd
from sqlalchemy import text
from .config import get_oltp_engine

def extract_table(query_or_table_name: str, params: dict = None) -> pd.DataFrame:
    """
    Ejecuta una consulta SQL en la base de datos operacional (SQL Server)
    y retorna un DataFrame de Pandas. Soporta parámetros seguros.
    """
    engine = get_oltp_engine()
    with engine.connect() as connection:
        if " " in query_or_table_name.strip():
            query = text(query_or_table_name)
        else:
            query = text(f"SELECT * FROM {query_or_table_name}")
        df = pd.read_sql(query, con=connection, params=params)
    return df

def extract_sales_order_header(fecha_desde: str = None) -> pd.DataFrame:
    if fecha_desde:
        query = """
            SELECT * FROM Sales.SalesOrderHeader
            WHERE OrderDate > :fecha_desde
        """
        return extract_table(query, params={"fecha_desde": fecha_desde})
    return extract_table("Sales.SalesOrderHeader")

def extract_sales_order_detail(fecha_desde: str = None) -> pd.DataFrame:
    if fecha_desde:
        query = """
            SELECT d.*
            FROM Sales.SalesOrderDetail d
            INNER JOIN Sales.SalesOrderHeader h ON d.SalesOrderID = h.SalesOrderID
            WHERE h.OrderDate > :fecha_desde
        """
        return extract_table(query, params={"fecha_desde": fecha_desde})
    return extract_table("Sales.SalesOrderDetail")

def extract_sales_order_header_sales_reason(fecha_desde: str = None) -> pd.DataFrame:
    if fecha_desde:
        query = """
            SELECT r.*
            FROM Sales.SalesOrderHeaderSalesReason r
            INNER JOIN Sales.SalesOrderHeader h ON r.SalesOrderID = h.SalesOrderID
            WHERE h.OrderDate > :fecha_desde
        """
        return extract_table(query, params={"fecha_desde": fecha_desde})
    return extract_table("Sales.SalesOrderHeaderSalesReason")

def extract_customer() -> pd.DataFrame:
    return extract_table("Sales.Customer")

def extract_person() -> pd.DataFrame:
    return extract_table("Person.Person")

def extract_store() -> pd.DataFrame:
    return extract_table("Sales.Store")

def extract_product() -> pd.DataFrame:
    return extract_table("Production.Product")

def extract_product_subcategory() -> pd.DataFrame:
    return extract_table("Production.ProductSubcategory")

def extract_product_category() -> pd.DataFrame:
    return extract_table("Production.ProductCategory")

def extract_address():
    return extract_table("""
        SELECT AddressID, AddressLine1, AddressLine2, City, StateProvinceID, PostalCode
        FROM Person.Address
    """)

def extract_state_province() -> pd.DataFrame:
    return extract_table("Person.StateProvince")

def extract_country_region() -> pd.DataFrame:
    return extract_table("Person.CountryRegion")

def extract_sales_territory() -> pd.DataFrame:
    return extract_table("Sales.SalesTerritory")

def extract_employee():
    return extract_table("""
        SELECT BusinessEntityID, NationalIDNumber, LoginID, JobTitle, BirthDate,
               MaritalStatus, Gender, HireDate, SalariedFlag, VacationHours,
               SickLeaveHours, CurrentFlag
        FROM HumanResources.Employee
    """)

def extract_sales_person() -> pd.DataFrame:
    return extract_table("Sales.SalesPerson")

def extract_special_offer() -> pd.DataFrame:
    return extract_table("Sales.SpecialOffer")

def extract_currency() -> pd.DataFrame:
    return extract_table("Sales.Currency")

def extract_currency_rate() -> pd.DataFrame:
    return extract_table("Sales.CurrencyRate")

def extract_sales_reason() -> pd.DataFrame:
    return extract_table("Sales.SalesReason")

def extract_product_cost_history() -> pd.DataFrame:
    return extract_table("Production.ProductCostHistory")