
import requests
import os
from dotenv import load_dotenv

load_dotenv()

MAP_KEY = os.getenv("NASA_FIRMS_MAP_KEY")

if not MAP_KEY:
    print("ERROR: NASA_FIRMS_MAP_KEY not found in .env")
    raise SystemExit

url = "https://firms.modaps.eosdis.nasa.gov/mapserver/mapkey_status/"

params = {
    "MAP_KEY": MAP_KEY
}

try:
    response = requests.get(url, params=params, timeout=30)

    print("NASA FIRMS API TEST")
    print("-------------------------")
    print("HTTP Status:", response.status_code)

    response.raise_for_status()

    data = response.json()

    print("Transaction limit:", data.get("transaction_limit"))
    print("Current transactions:", data.get("current_transactions"))
    print("Transaction interval:", data.get("transaction_interval"))

    print("\nNASA FIRMS API key test completed.")

except requests.exceptions.RequestException as error:
    print("Connection error:", error)

except ValueError:
    print("Invalid response. Check your MAP_KEY.")
    print(response.text)
