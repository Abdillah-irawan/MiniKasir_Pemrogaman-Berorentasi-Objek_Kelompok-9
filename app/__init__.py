from pathlib import Path
from flask import Flask
from .db import init_app


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="minikasir-local-development-key-change-before-deployment",
        DATABASE=str(Path(app.instance_path) / "minikasir.sqlite3"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        UPLOAD_FOLDER=str(Path(app.static_folder) / "uploads"),
    )
    if test_config:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    from . import routes
    app.register_blueprint(routes.bp)
    init_app(app)
    return app
