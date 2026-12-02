
import requests
import os
import json
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("WTO_API_KEY")

if not API_KEY:
    print("ERROR: WTO_API_KEY not found in .env file")
    raise SystemExit

url = "https://api.wto.org/tfad/transparency/procedures_contacts_single_window"

headers = {
    "Ocp-Apim-Subscription-Key": API_KEY
}

params = {
    "countries[]": "356"
}

try:
    response = requests.get(
        url,
        headers=headers,
        params=params,
        timeout=30
    )

    print("WTO API TEST")
    print("--------------------")
    print("Status:", response.status_code)
    print("Response:")

    try:
        print(json.dumps(response.json(), indent=4))
    except ValueError:
        print(response.text)

except requests.exceptions.RequestException as error:
    print("Connection error:", error)
