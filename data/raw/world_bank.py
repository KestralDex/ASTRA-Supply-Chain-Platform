
import requests
import pandas as pd
import os

# ==========================================
# ASTRA SUPPLY CHAIN PLATFORM
# WORLD BANK DATA INTEGRATION
# ==========================================

# 1. API configuration

BASE_URL = "https://api.worldbank.org/v2"

COUNTRY = "IND"
INDICATOR = "NY.GDP.MKTP.CD"

PARAMS = {
    "format": "json",
    "per_page": 100
}

URL = f"{BASE_URL}/country/{COUNTRY}/indicator/{INDICATOR}"

# 2. Create data storage directory

OUTPUT_DIR = "data"
os.makedirs(OUTPUT_DIR, exist_ok=True)

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "world_bank_india_gdp.csv"
)

# 3. Connect to World Bank API

try:

    response = requests.get(
        URL,
        params=PARAMS,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    # 4. Extract and clean dataset

    if len(data) > 1 and data[1]:

        records = []

        for item in data[1]:

            records.append({
                "country": item["country"]["value"],
                "country_code": item["countryiso3code"],
                "year": int(item["date"]),
                "indicator": INDICATOR,
                "indicator_name": item["indicator"]["value"],
                "gdp_usd": item["value"]
            })

        # 5. Convert into clean DataFrame

        df = pd.DataFrame(records)

        df["gdp_usd"] = pd.to_numeric(
            df["gdp_usd"],
            errors="coerce"
        )

        df = df.dropna(subset=["gdp_usd"])

        df = df.sort_values(
            by="year",
            ascending=True
        )

        df = df.reset_index(drop=True)

        # 6. Export dataset to CSV

        df.to_csv(
            OUTPUT_FILE,
            index=False,
            encoding="utf-8"
        )

        # 7. Display results

        print("WORLD BANK DATA INTEGRATION")
        print("--------------------------------")

        print("API connection: SUCCESS")
        print("Dataset cleaning: SUCCESS")
        print("CSV export: SUCCESS")

        print("\nTotal records:", len(df))

        print("\nClean GDP Dataset:")
        print(df.to_string(index=False))

        print("\nCSV saved at:", OUTPUT_FILE)

    else:

        print("No GDP records returned by World Bank.")

except requests.exceptions.RequestException as error:

    print("API connection error:", error)

except (ValueError, KeyError, TypeError) as error:

    print("Data processing error:", error)
