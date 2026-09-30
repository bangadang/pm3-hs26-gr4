from pymongo import MongoClient

mongo_client: MongoClient | None = None


def init_mongo(app):
    """Attach a PyMongo client + default database to the Flask app."""
    global mongo_client
    mongo_client = MongoClient(app.config["MONGO_URI"])
    app.db = mongo_client[app.config["MONGO_DB_NAME"]]


def get_db(app=None):
    from flask import current_app

    app = app or current_app
    return app.db
