"""Island Morning configuration. Secrets come from environment variables (.env)."""
import os
from pathlib import Path

# --- Place -----------------------------------------------------------------
PLACE_NAME = "Vineyard Haven"
LAT, LON = 41.4543, -70.6036          # Vineyard Haven harbor
TZ = "America/New_York"

# --- NWS (api.weather.gov) -------------------------------------------------
NWS_BASE = "https://api.weather.gov"
NWS_OFFICE = "BOX"                    # Boston/Norton forecast office
OBS_STATION = "KMVY"                  # Martha's Vineyard Airport
OUTLOOK_ZONE = "ANZ233"               # Vineyard Sound: basis for the boat outlook
OUTLOOK_ZONE_NAME = "Vineyard Sound"
# Zones watched for alert Stories. Run `python -m islandmorning check` to confirm names.
ALERT_ZONES = [
    "ANZ233",  # Vineyard Sound
    "ANZ232",  # Nantucket Sound
    "ANZ234",  # Buzzards Bay
    "ANZ255",  # Coastal waters south of Martha's Vineyard / Nantucket
    "MAZ023",  # Dukes County (land: coastal flood, high wind, etc.)
]
# Only these NWS event types trigger a Story (case-insensitive substring match).
ALERT_EVENTS = [
    "Small Craft Advisory", "Gale", "Storm Warning", "Storm Watch",
    "Hurricane", "Tropical Storm", "Special Marine Warning",
    "Coastal Flood", "Storm Surge", "High Surf", "Dense Fog Advisory",
    "Hazardous Seas", "Freezing Spray", "High Wind", "Blizzard",
]
MAX_ALERT_STORIES_PER_RUN = 3

# --- NOAA CO-OPS tides ----------------------------------------------------
TIDE_STATIONS = {"Vineyard Haven": "8448157", "Oak Bluffs": "8448208"}
TIDE_PRIMARY = "Vineyard Haven"
TIDES_BASE = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"

# --- NDBC buoy -------------------------------------------------------------
BUOY_ID = "44020"                     # Nantucket Sound
BUOY_URL = f"https://www.ndbc.noaa.gov/data/realtime2/{BUOY_ID}.txt"
BUOY_MAX_AGE_HOURS = 4

# --- Boat outlook thresholds (unofficial heuristics; tune with experience) --
ROUGH = {"wind_kt": 30, "gust_kt": 40, "seas_ft": 7}
CHOPPY = {"wind_kt": 20, "gust_kt": 28, "seas_ft": 4}
ROUGH_EVENTS = ["Gale", "Storm Warning", "Hurricane", "Tropical Storm", "Special Marine Warning"]
CHOPPY_EVENTS = ["Small Craft Advisory", "Hazardous Seas", "Dense Fog"]

# --- Brand -----------------------------------------------------------------
NAVY = "#042C53"
SAND = "#FAEEDA"
BLUE = "#378ADD"
ACCENT = "#EF9F27"
ROUGH_RED = "#D2553A"
HANDLE = "@islandmorning.mv"
BRAND = "Island Morning"
TAGLINE = "Martha's Vineyard"   # under the wordmark on every image

# --- Paths -----------------------------------------------------------------
PKG = Path(__file__).resolve().parent
FONTS = PKG / "fonts"
FIXTURES = PKG / "fixtures"
ROOT = Path(os.environ.get("IM_HOME", PKG.parent))
OUT_DIR = ROOT / "out"
STATE_FILE = ROOT / "state.json"

# --- Secrets / deployment (env) -------------------------------------------
USER_AGENT = os.environ.get("IM_USER_AGENT") or "IslandMorning/1.0 (set IM_USER_AGENT to include a contact email)"
IG_USER_ID = os.environ.get("IG_USER_ID", "")
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
IG_GRAPH_HOST = os.environ.get("IG_GRAPH_HOST", "https://graph.facebook.com")  # or https://graph.instagram.com
IG_API_VERSION = os.environ.get("IG_API_VERSION", "v23.0")

# Image hosting: "s3" (S3, Cloudflare R2, Backblaze B2...) or "local" (copy to a web-served folder)
HOST_MODE = os.environ.get("IM_HOST_MODE", "s3")
PUBLIC_BASE_URL = os.environ.get("IM_PUBLIC_BASE_URL", "").rstrip("/")
S3_BUCKET = os.environ.get("IM_S3_BUCKET", "")
S3_ENDPOINT_URL = os.environ.get("IM_S3_ENDPOINT_URL") or None   # e.g. https://<acct>.r2.cloudflarestorage.com
S3_PREFIX = os.environ.get("IM_S3_PREFIX", "posts")
LOCAL_WEBROOT = os.environ.get("IM_LOCAL_WEBROOT", "")
