
import cdsapi

print("Connecting to Copernicus Climate Data Store...")

try:
    client = cdsapi.Client()
    print("SUCCESS: Copernicus API credentials accepted!")
    print("Client created successfully.")

except Exception as e:
    print("ERROR: Connection failed.")
    print(e)
