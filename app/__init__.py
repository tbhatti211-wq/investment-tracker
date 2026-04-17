# app/__init__.py
# ---------------------------------------------------------
# Flask Application Factory.
# Creates and configures the Flask app, then registers
# all route blueprints.
# ---------------------------------------------------------

from flask import Flask
from config import Config


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register blueprints (route groups)
    from app.auth.routes import auth_bp
    app.register_blueprint(auth_bp)

    from app.dashboard.routes import dashboard_bp
    app.register_blueprint(dashboard_bp)

    from app.holdings.routes import holdings_bp
    app.register_blueprint(holdings_bp)

    from app.categories.routes import categories_bp
    app.register_blueprint(categories_bp)

    return app
