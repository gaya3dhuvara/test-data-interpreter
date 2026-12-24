import pandas as pd
from sqlalchemy import create_engine, text
from pathlib import Path
import os
import constants

class DBUpdater:
    def __init__(self):
        self.DB_USER = constants.DB_USER
        self.DB_PASSWORD = constants.DB_PASSWORD
        self.DB_HOST = constants.DB_HOST
        self.DB_PORT = constants.DB_PORT
        self.DB_NAME = constants.DB_NAME

        self.TABLE_NAME = "regression_test_results"
        connection_string = (
            f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

        self.engine = create_engine(
            connection_string,
            pool_pre_ping=True
        )

    def update_to_db(self, csv_file):
        csv_file = Path(csv_file)

        if not csv_file.exists():
            raise FileNotFoundError(f"CSV not found: {csv_file}")

        df = pd.read_csv(csv_file)

        # Remove leading/trailing spaces from column names
        df.columns = df.columns.str.strip()

        # Validate required CSV columns
        required_columns = [
            "time",
            "type",
            "command",
            "name",
            "value",
            "result",
            "low limit",
            "high limit",
            "temperature",
            "voltage"
        ]

        missing = set(required_columns) - set(df.columns)

        if missing:
            raise ValueError(f"Missing CSV columns: {missing}")

        # Keep the expected column order
        df = df[required_columns]

        commands = (
        df["command"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
    )

        # Every START_TEST indicates a new cycle
        start_flags = commands.eq("START_TEST")

        if not start_flags.any():
            raise ValueError(
                "No START_TEST command found. "
                "Cannot determine cycle IDs."
            )

        df["cycle_id"] = start_flags.cumsum()

        # Ensure no records appear before the first cycle
        if (df["cycle_id"] == 0).any():
            raise ValueError(
                "Found records before the first START_TEST command."
            )

        # --------------------------------------------------


        # Add filename as the LAST column
        df["filename"] = csv_file.name

        # Convert timestamp
        df["time"] = pd.to_datetime(
            df["time"],
            errors="raise"
        )

        # Convert numeric columns
        numeric_columns = [
            "value",
            "low limit",
            "high limit",
            "temperature",
            "voltage"
        ]

        for column in numeric_columns:
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

        # Convert NaN to SQL NULL
        df = df.astype(object).where(pd.notna(df), None)

        # Insert into MySQL
        with self.engine.begin() as connection:

            df.to_sql(
                name=self.TABLE_NAME,
                con=connection,
                if_exists="append",
                index=False,
                chunksize=500
            )

        print(f"Successfully uploaded: {csv_file.name}")
        print(f"Records inserted: {len(df)}")