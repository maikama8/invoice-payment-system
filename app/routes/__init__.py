"""Routes package for Flask blueprints and view handlers."""
from app.routes.auth import auth_bp
from app.routes.main import main_bp
from app.routes.clients import clients_bp
from app.routes.invoices import invoices_bp
from app.routes.payments import payments_bp
from app.routes.recurring import recurring_bp
from app.routes.exports import exports_bp

__all__ = ['auth_bp', 'main_bp', 'clients_bp', 'invoices_bp', 'payments_bp', 'recurring_bp', 'exports_bp']
