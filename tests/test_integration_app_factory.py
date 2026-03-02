"""Integration tests for Flask app factory."""
import pytest
from app import create_app, db


def test_app_factory_complete_setup():
    """Test that app factory creates a fully configured application."""
    app = create_app('testing')
    
    # Verify app is created
    assert app is not None
    
    # Verify configuration is loaded
    assert app.config['TESTING'] is True
    assert app.config['SQLALCHEMY_DATABASE_URI'] == 'sqlite:///:memory:'
    
    # Verify session configuration
    assert app.config['SESSION_COOKIE_HTTPONLY'] is True
    assert app.config['SESSION_COOKIE_SAMESITE'] == 'Lax'
    assert app.config['PERMANENT_SESSION_LIFETIME'] == 3600
    
    # Verify database is initialized
    with app.app_context():
        assert db.engine is not None
    
    # Verify error handlers are registered
    assert 404 in app.error_handler_spec[None]
    assert 500 in app.error_handler_spec[None]


def test_storage_directories_created():
    """Test that storage directories are created on app initialization."""
    app = create_app('testing')
    
    # Verify directories exist
    assert app.config['PDF_STORAGE_PATH'].exists()
    assert app.config['UPLOAD_FOLDER'].exists()


def test_templates_render_correctly(client):
    """Test that error templates render without errors."""
    # Test 404 template
    response = client.get('/nonexistent-route')
    assert response.status_code == 404
    assert b'<!DOCTYPE html>' in response.data
    assert b'404' in response.data
    
    # Verify Bootstrap CSS is linked
    assert b'bootstrap' in response.data
