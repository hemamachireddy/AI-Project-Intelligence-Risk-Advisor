"""
routes/ui.py
-------------
UI Blueprint — serves the single-page dashboard HTML.
Requirement 8.1
"""
from flask import Blueprint, render_template

ui_bp = Blueprint("ui", __name__)


@ui_bp.route("/")
def index():
    """Serve the single-page dashboard."""
    return render_template("index.html")
