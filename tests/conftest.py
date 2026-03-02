"""Pytest configuration and fixtures."""
import pytest
from app import create_app, db


@pytest.fixture
def app():
    """Create application for testing."""
    app = create_app('testing')
    
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Create test CLI runner."""
    return app.test_cli_runner()


@pytest.fixture
def db_session(app):
    """Create database session for testing."""
    with app.app_context():
        yield db.session


@pytest.fixture
def auth_client(client, app):
    """Create authenticated test client."""
    with app.app_context():
        # Create a test user
        from app.models.user import User
        test_user = User(username='testuser', email='test@example.com')
        test_user.set_password('testpass123')
        db.session.add(test_user)
        db.session.commit()
        user_id = test_user.id
        username = test_user.username
    
    # Log in the test user
    with client.session_transaction() as session:
        session['user_id'] = user_id
        session['username'] = username
    
    return client
