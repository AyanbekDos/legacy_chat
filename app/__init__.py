from flask import Flask

from . import db
from .config import BASE_DIR
from .routes import api
from .main import main


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )

    db.init_db()
    app.register_blueprint(api)
    app.register_blueprint(main)

    @app.route("/health")
    def health():
        return {"status": "ok"}

    return app
