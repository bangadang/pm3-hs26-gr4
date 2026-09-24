import os

from dotenv import load_dotenv

load_dotenv()


def load_config():
    return {
        "MONGODB_URI": os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
        "MONGODB_DATABASE": os.getenv("MONGODB_DATABASE", "osm_drinking_water"),
        "JSON_SORT_KEYS": False,
    }
