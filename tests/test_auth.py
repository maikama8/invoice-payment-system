"""Tests for authentication system."""
import pytest
from app import create_app, db
from app.models import User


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
def test_user(app):
    """Create a test user."""
    with app.app_context():
        user = User(username='testuser', email='test@example.com')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        return user


def test_user_model_password_hashing(app):
    """Test that passwords are properly hashed."""
    with app.app_context():
        user = User(username='hashtest', email='hash@example.com')
        user.set_password('mypassword')
        
        # Password should be hashed, not stored as plain text
        assert user.password_hash != 'mypassword'
        assert len(user.password_hash) > 20
        
        # Should be able to verify correct password
        assert user.check_password('mypassword') is True
        
        # Should reject incorrect password
        assert user.check_password('wrongpassword') is False


def test_login_page_loads(client):
    """Test that login page loads successfully."""
    response = client.get('/auth/login')
    assert response.status_code == 200
    assert b'Login' in response.data
    assert b'Username' in response.data
    assert b'Password' in response.data


def test_register_page_loads(client):
    """Test that registration page loads successfully."""
    response = client.get('/auth/register')
    assert response.status_code == 200
    assert b'Register' in response.data
    assert b'Username' in response.data
    assert b'Email' in response.data


def test_user_registration(client, app):
    """Test user registration with valid data."""
    response = client.post('/auth/register', data={
        'username': 'newuser',
        'email': 'newuser@example.com',
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Registration successful' in response.data
    
    # Verify user was created in database
    with app.app_context():
        user = User.query.filter_by(username='newuser').first()
        assert user is not None
        assert user.email == 'newuser@example.com'
        assert user.check_password('password123')


def test_registration_password_mismatch(client):
    """Test that registration fails when passwords don't match."""
    response = client.post('/auth/register', data={
        'username': 'newuser',
        'email': 'newuser@example.com',
        'password': 'password123',
        'confirm_password': 'different'
    }, follow_redirects=True)
    
    assert b'Passwords do not match' in response.data


def test_registration_duplicate_username(client, test_user):
    """Test that registration fails with duplicate username."""
    response = client.post('/auth/register', data={
        'username': 'testuser',  # Already exists
        'email': 'different@example.com',
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)
    
    assert b'Username already exists' in response.data


def test_registration_duplicate_email(client, test_user):
    """Test that registration fails with duplicate email."""
    response = client.post('/auth/register', data={
        'username': 'differentuser',
        'email': 'test@example.com',  # Already exists
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)
    
    assert b'Email already registered' in response.data


def test_login_with_valid_credentials(client, test_user):
    """Test login with correct username and password."""
    response = client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Welcome back' in response.data


def test_login_with_invalid_password(client, test_user):
    """Test login fails with incorrect password."""
    response = client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'wrongpassword'
    }, follow_redirects=True)
    
    assert b'Invalid username or password' in response.data


def test_login_with_nonexistent_user(client):
    """Test login fails with non-existent username."""
    response = client.post('/auth/login', data={
        'username': 'nonexistent',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert b'Invalid username or password' in response.data


def test_logout(client, test_user):
    """Test logout functionality."""
    # First login
    client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'password123'
    })
    
    # Then logout
    response = client.get('/auth/logout', follow_redirects=True)
    assert response.status_code == 200
    assert b'logged out' in response.data


def test_protected_route_requires_login(client):
    """Test that protected routes redirect to login."""
    response = client.get('/', follow_redirects=False)
    assert response.status_code == 302
    assert '/auth/login' in response.location


def test_protected_route_accessible_when_logged_in(client, test_user):
    """Test that protected routes are accessible after login."""
    # Login first
    client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'password123'
    })
    
    # Access protected route
    response = client.get('/')
    assert response.status_code == 200


def test_login_redirects_if_already_logged_in(client, test_user):
    """Test that login page redirects if user is already logged in."""
    # Login first
    client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'password123'
    })
    
    # Try to access login page again
    response = client.get('/auth/login', follow_redirects=False)
    assert response.status_code == 302


def test_register_redirects_if_already_logged_in(client, test_user):
    """Test that register page redirects if user is already logged in."""
    # Login first
    client.post('/auth/login', data={
        'username': 'testuser',
        'password': 'password123'
    })
    
    # Try to access register page
    response = client.get('/auth/register', follow_redirects=False)
    assert response.status_code == 302
