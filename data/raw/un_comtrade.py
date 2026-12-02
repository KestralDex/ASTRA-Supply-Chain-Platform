
import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("UN_COMTRADE_API_KEY")

if not API_KEY:
    raise ValueError("API key missing. Check your .env file.")

API_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"

headers = {
    "Ocp-Apim-Subscription-Key": API_KEY
}

params = {
    "reporterCode": 356,
    "period": "2023",
    "partnerCode": 0,
    "cmdCode": "TOTAL",
    "flowCode": "X",
    "maxRecords": 10
}

try:
    print("Connecting to UN Comtrade...")

    response = requests.get(
        API_URL,
        headers=headers,
        params=params,
        timeout=60
    )

    print("HTTP Status:", response.status_code)

    response.raise_for_status()

    result = response.json()

    print("API count:", result.get("count"))
    print("API error:", result.get("error"))

    records = result.get("data", [])

    if records:
        df = pd.DataFrame(records)

        print("\nSUCCESS! Trade data received.")
        print(df.head())

        df.to_csv("un_trade_data.csv", index=False)

        print("\nSaved as un_trade_data.csv")

    else:
        print("\nNo records received.")
        print("Full API response:")
        print(result)

except requests.exceptions.HTTPError as e:
    print("HTTP ERROR:", e)
    print(response.text[:2000])

except requests.exceptions.RequestException as e:
    print("CONNECTION ERROR:", e)

except Exception as e:
    print("ERROR:", e)
