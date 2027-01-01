"""Constants for the MeshCanopy integration."""

from datetime import timedelta

DOMAIN = "meshcanopy"
CONF_DRIVER = "driver"
DRIVER_TENDA_NOVA = "tenda_nova"
SCAN_INTERVAL = timedelta(seconds=60)
# dBm. A Wi-Fi client with this signal strength or less counts as weak.
WEAK_SIGNAL = -75
