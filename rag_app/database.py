import pandas as pd
from sqlalchemy import create_engine, text
from pathlib import Path
import os
import constants

DB_USER = constants.DB_USER
DB_PASSWORD = constants.DB_PASSWORD
DB_HOST = constants.DB_HOST
DB_PORT = constants.DB_PORT
DB_NAME = constants.DB_NAME

TABLE_NAME = "regression_test_results"

connection_string = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(
    connection_string,
    pool_pre_ping=True
)

def get_cycle_results(filename, cycle_id):

    query = text("""
        SELECT
            filename,
            cycle_id,
            time,
            command,
            name,
            value,
            result,
            `low limit`,
            `high limit`,
            temperature,
            voltage
        FROM regression_test_results
        WHERE filename = :filename
          AND cycle_id = :cycle_id
        ORDER BY time
    """)

    with engine.connect() as conn:
        rows = conn.execute(
            query,
            {
                "filename": filename,
                "cycle_id": cycle_id
            }
        ).mappings().all()

    return [dict(row) for row in rows]


def get_failed_cycles(filename):

    query = text("""
        SELECT
            filename,
            cycle_id,
            COUNT(*) AS total_records,
            SUM(
                CASE WHEN UPPER(result) = 'FAIL'
                THEN 1 ELSE 0 END
            ) AS failed_records
        FROM regression_test_results
        WHERE filename = :filename
        GROUP BY filename, cycle_id
        HAVING failed_records > 0
        ORDER BY cycle_id
    """)

    with engine.connect() as conn:
        rows = conn.execute(
            query,
            {"filename": filename}
        ).mappings().all()

    return [dict(row) for row in rows]


def get_test_filenames():

    query = text("""
        SELECT DISTINCT filename
        FROM regression_test_results
        ORDER BY filename
    """)

    with engine.connect() as conn:
        rows = conn.execute(query).scalars().all()

    return list(rows)

