from flask import Flask
from pymongo import MongoClient
from pymongo.database import Database

mongo_client: MongoClient | None = None


def init_mongo(app: Flask) -> None:
    """Attach a PyMongo client and default database to the Flask app."""
    global mongo_client
    # Short server-selection timeout keeps gunicorn workers from hanging
    # indefinitely when Mongo is unreachable.
    mongo_client = MongoClient(
        app.config["MONGO_URI"],
        serverSelectionTimeoutMS=app.config.get("MONGO_TIMEOUT_MS", 2000),
    )
    app.db = mongo_client[app.config["MONGO_DB_NAME"]]


def get_db(app: Flask | None = None) -> Database:
    """Return the database instance attached to the current Flask app."""
    from flask import current_app

    app = app or current_app
    return app.db
