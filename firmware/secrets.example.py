# Copy to secrets.py and fill in. Upload to the Pico:  mpremote cp secrets.py :secrets.py
# The PC tools (ota_send.py, sp_test.py) read the same file from their own folder.
WIFI_SSID = "your-2.4GHz-ssid"
WIFI_PASS = "your-wifi-password"

MQTT_HOST = "192.168.x.x"      # Home Assistant / Mosquitto broker
MQTT_PORT = 1883
MQTT_USER = "your-ha-mqtt-user"
MQTT_PASS = "your-ha-mqtt-password"
