"""Flask application factory."""
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()


def create_app(config_name='default'):
    """Create and configure the Flask application.
    
    Args:
        config_name: Configuration name ('development', 'testing', 'production')
        
    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)
    
    # Load configuration
    from config import config
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    
    # Configure session management
    app.config['SESSION_COOKIE_SECURE'] = not app.config.get('DEBUG', False)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour
    
    # Create storage directories
    app.config['PDF_STORAGE_PATH'].mkdir(parents=True, exist_ok=True)
    app.config['UPLOAD_FOLDER'].mkdir(parents=True, exist_ok=True)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Initialize scheduler for recurring invoices
    with app.app_context():
        from app.scheduler import init_scheduler
        init_scheduler(app)
    
    # Register blueprints
    from app.routes import auth_bp, main_bp, clients_bp, invoices_bp, payments_bp, recurring_bp, exports_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(clients_bp)
    app.register_blueprint(invoices_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(recurring_bp)
    app.register_blueprint(exports_bp)
    
    return app


def register_error_handlers(app):
    """Register error handlers for the application.
    
    Args:
        app: Flask application instance
    """
    import logging
    from flask import request
    
    # Configure error logging
    if not app.debug:
        file_handler = logging.FileHandler('error.log')
        file_handler.setLevel(logging.ERROR)
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        app.logger.addHandler(file_handler)
        app.logger.setLevel(logging.INFO)
    
    @app.errorhandler(400)
    def bad_request_error(error):
        """Handle 400 Bad Request errors."""
        app.logger.error(f'Bad Request: {request.url} - {error}')
        return render_template('errors/400.html'), 400
    
    @app.errorhandler(403)
    def forbidden_error(error):
        """Handle 403 Forbidden errors."""
        app.logger.warning(f'Forbidden access: {request.url} - User: {request.remote_addr}')
        return render_template('errors/403.html'), 403
    
    @app.errorhandler(404)
    def not_found_error(error):
        """Handle 404 Not Found errors."""
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        """Handle 500 Internal Server errors."""
        db.session.rollback()
        app.logger.error(f'Server Error: {request.url} - {error}', exc_info=True)
        return render_template('errors/500.html'), 500
