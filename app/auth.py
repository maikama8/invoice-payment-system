"""Authentication utilities and decorators."""
from functools import wraps
from flask import session, redirect, url_for, flash


def login_required(f):
    """Decorator to require authentication for a route.
    
    Usage:
        @app.route('/protected')
        @login_required
        def protected_route():
            return 'This requires login'
    
    Args:
        f: The view function to wrap
        
    Returns:
        Wrapped function that checks for authentication
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    """Get the currently logged-in user from the session.
    
    Returns:
        User object if logged in, None otherwise
    """
    from app.models import User
    user_id = session.get('user_id')
    if user_id:
        return User.query.get(user_id)
    return None
