"""Constanten voor de WarmteBaas-integratie."""

DOMAIN = "warmtebaas"
CONF_URL = "url"
CONF_TOKEN = "token"
CONF_CODE = "code"
DEFAULT_PORT = 8484
SCAN_INTERVAL_SECONDS = 10
MIN_TEMP = 5.0
MAX_TEMP = 35.0
TARGET_STEP = 0.5
CONF_SHARED = "shared_sensors"          # D-177: sensoren die WarmteBaas mag gebruiken (temperatuur en vocht)
