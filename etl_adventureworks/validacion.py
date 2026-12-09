import logging
import math
import os
from decimal import Decimal

import pandas as pd

from .config import OLAP_SCHEMA, get_olap_engine

TOLERANCE = float(os.getenv("VALIDATION_TOLERANCE", "0.01"))


def get_row_count(engine, table_name: str, schema: str = None) -> int:
    qualified_table = f'"{schema}"."{table_name}"' if schema else table_name
    query = f"SELECT COUNT(*) FROM {qualified_table};"
    df = pd.read_sql(query, con=engine)
    return int(df.iloc[0, 0])


def _get_metric_postgres(engine, table_name: str, column_name: str, schema: str) -> Decimal:
    query = (
        f'SELECT COALESCE(SUM("{column_name.lower()}"), 0) '
        f'FROM "{schema}"."{table_name.lower()}";'
    )
    value = pd.read_sql(query, con=engine).iloc[0, 0]
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _is_within_tolerance(actual: Decimal, expected: Decimal) -> bool:
    return math.isclose(
        float(actual),
        float(expected),
        rel_tol=0,
        abs_tol=TOLERANCE,
    )


def _print_validation(label: str, actual: Decimal, expected: Decimal) -> bool:
    difference = actual - expected
    passed = _is_within_tolerance(actual, expected)
    status = "PASS" if passed else "FAIL"
    print(
        f"[{status}] {label}: datamart={actual} | "
        f"esperado={expected} | diferencia={difference}"
    )
    if passed:
        logging.info("%s PASS: actual=%s esperado=%s diferencia=%s",
                     label, actual, expected, difference)
    else:
        logging.error("%s FAIL: actual=%s esperado=%s diferencia=%s",
                      label, actual, expected, difference)
    return passed


def validate_etl() -> bool:
    """Valida conteos y totales de control en el Datamart PostgreSQL."""
    olap_engine = get_olap_engine()
    print("==========================================")
    print("VALIDACIÓN DE DATAMARTS (CONTROL DE CALIDAD)")
    print("==========================================")

    all_passed = True
    expected_counts = {
        "dimproduct": 504,
        "dimcustomer": 19119,
        "dimreseller": 701,
        "dimdate": 1139,
        "factinternetsales": 60398,
        "factresellersales": 60919,
        "factinternetsalesreason": 64515,
    }

    for table, expected_count in expected_counts.items():
        try:
            count = get_row_count(olap_engine, table, OLAP_SCHEMA)
            passed = count == expected_count
            status = "PASS" if passed else "FAIL"
            print(f"[{status}] {table}: cargados={count} | esperado={expected_count}")
            all_passed = passed and all_passed
        except Exception:
            logging.exception("Error validando conteo de %s", table)
            print(f"[FAIL] {table}: no fue posible validar el conteo")
            all_passed = False

    print("------------------------------------------")
    metric_checks = [
        ("Internet SalesAmount", "factinternetsales", "SalesAmount", Decimal("29358677.22")),
        ("Reseller SalesAmount", "factresellersales", "SalesAmount", Decimal("80487704.20")),
        ("Internet OrderQuantity", "factinternetsales", "OrderQuantity", Decimal("60398.00")),
        ("Reseller OrderQuantity", "factresellersales", "OrderQuantity", Decimal("214516.00")),
    ]
    
    for label, olap_table, column, expected_val in metric_checks:
        try:
            actual = _get_metric_postgres(olap_engine, olap_table, column, OLAP_SCHEMA)
            all_passed = _print_validation(label, actual, expected_val) and all_passed
        except Exception:
            logging.exception("Error validando %s", label)
            print(f"[FAIL] {label}: error consultando métrica")
            all_passed = False

    print(f"\nResultado general: {'PASS' if all_passed else 'FAIL'}")
    return all_passed


if __name__ == "__main__":
    validate_etl()