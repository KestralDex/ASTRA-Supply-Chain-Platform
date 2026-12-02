
import requests
import json

url = "https://api.gleif.org/api/v1/lei-records"

params = {
    "filter[entity.legalName]": "Reliance Industries Limited",
    "page[size]": 5
}

try:
    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    print("GLEIF API TEST")
    print("--------------------")
    print("Status:", response.status_code)

    response.raise_for_status()

    data = response.json()
    records = data.get("data", [])

    print("Records received:", len(records))
    print(json.dumps(data, indent=4))

except requests.exceptions.RequestException as error:
    print("Connection error:", error)

except ValueError:
    print("Could not read JSON response.")
