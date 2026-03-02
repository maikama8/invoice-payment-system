"""Tests for Flask application factory and configuration."""
import pytest
from app import create_app, db


def test_app_creation():
    """Test that the app can be created."""
    app = create_app('testing')
    assert app is not None
    assert app.config['TESTING'] is True


def test_app_config_testing():
    """Test testing configuration."""
    app = create_app('testing')
    assert app.config['TESTING'] is True
    assert app.config['SQLALCHEMY_DATABASE_URI'] == 'sqlite:///:memory:'
    assert app.config['SCHEDULER_ENABLED'] is False


def test_app_config_development():
    """Test development configuration."""
    app = create_app('development')
    assert app.config['DEBUG'] is True


def test_database_initialization(app):
    """Test that database can be initialized."""
    with app.app_context():
        # Database should be created by the fixture
        inspector = db.inspect(db.engine)
        # At this point, no tables exist yet (models not created)
        # This just verifies the database connection works
        assert inspector is not None


def test_client_fixture(client):
    """Test that test client fixture works."""
    assert client is not None


def test_session_configuration(app):
    """Test that session is configured correctly."""
    assert app.config['SESSION_COOKIE_HTTPONLY'] is True
    assert app.config['SESSION_COOKIE_SAMESITE'] == 'Lax'
    assert app.config['PERMANENT_SESSION_LIFETIME'] == 3600
    # SESSION_COOKIE_SECURE is True when DEBUG is False (testing mode)
    assert app.config['SESSION_COOKIE_SECURE'] is True


def test_404_error_handler(client):
    """Test 404 error handler."""
    response = client.get('/nonexistent-page')
    assert response.status_code == 404
    assert b'404' in response.data
    assert b'Page Not Found' in response.data


def test_500_error_handler(app, client):
    """Test 500 error handler."""
    # Temporarily disable testing mode to allow error handler to catch exceptions
    original_testing = app.config['TESTING']
    app.config['TESTING'] = False
    
    @app.route('/test-500')
    def trigger_error():
        raise Exception("Test error")
    
    response = client.get('/test-500')
    
    # Restore testing mode
    app.config['TESTING'] = original_testing
    
    assert response.status_code == 500
    assert b'500' in response.data
    assert b'Internal Server Error' in response.data
