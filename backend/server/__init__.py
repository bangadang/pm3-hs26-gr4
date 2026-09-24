from flask import Flask

from .config import load_config
from .database import MongoDatabase
from .routes import api


def create_app(test_config=None):
    app = Flask(
        __name__,
        template_folder="../../frontend/templates",
        static_folder="../../frontend/static",
    )
    app.config.from_mapping(load_config())
    if test_config:
        app.config.update(test_config)

    app.extensions["mongo_database"] = MongoDatabase(app.config)
    app.register_blueprint(api)

    @app.teardown_appcontext
    def close_database(_error=None):
        app.extensions["mongo_database"].close()

    @app.get("/")
    def index():
        from flask import render_template

        return render_template("index.html")

    return app
