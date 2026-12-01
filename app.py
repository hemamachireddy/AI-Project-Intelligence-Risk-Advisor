"""
app.py
-------
Flask application factory for the AI Project Intelligence & Risk Advisor.

Creates and configures the Flask app:
  - Sets up logging
  - Ensures runtime directories exist
  - Registers blueprints (api_bp, ui_bp)

Usage:
  python app.py          → runs development server on http://localhost:5000
  from app import create_app  → import in tests / WSGI servers
"""
import logging
from flask import Flask
from config import Config


def create_app(config_object=Config) -> Flask:
    """
    Application factory.

    Parameters
    ----------
    config_object : class
        Config class (or object) to load settings from. Defaults to Config.

    Returns
    -------
    Flask application instance.
    """
    # Configure logging before anything else
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    app = Flask(__name__)
    app.config.from_object(config_object)

    # Ensure upload and vector store directories exist on startup
    from pipeline.ingest_pipeline import ensure_directories
    ensure_directories(app.config)
    logger.info("Application directories initialised.")

    # Register blueprints
    from routes.api import api_bp
    from routes.ui import ui_bp
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(ui_bp)
    logger.info("Blueprints registered: api_bp (/api), ui_bp (/)")

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
