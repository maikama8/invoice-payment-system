"""Main routes for the application."""
from flask import Blueprint, render_template, request
from datetime import date, timedelta
from app.auth import login_required
from app.services.dashboard import Dashboard

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
@login_required
def index():
    """Home page - redirects to dashboard or shows welcome page."""
    return render_template('index.html')


@main_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard page with business statistics and charts."""
    # Get date range from query parameters
    end_date_str = request.args.get('end_date')
    start_date_str = request.args.get('start_date')
    
    # Default to last 30 days if no dates provided
    if end_date_str:
        end_date = date.fromisoformat(end_date_str)
    else:
        end_date = date.today()
    
    if start_date_str:
        start_date = date.fromisoformat(start_date_str)
    else:
        start_date = end_date - timedelta(days=30)
    
    # Initialize dashboard service
    dashboard_service = Dashboard()
    
    # Get statistics for the selected date range
    stats = dashboard_service.get_statistics(start_date, end_date)
    
    # Get revenue trend for the past 12 months
    revenue_trend = dashboard_service.get_revenue_trend(months=12)
    
    # Get top 10 clients by revenue
    top_clients = dashboard_service.get_top_clients(limit=10)
    
    # Convert revenue trend to dictionaries for JSON serialization
    revenue_trend_data = [trend.to_dict() for trend in revenue_trend]
    
    return render_template(
        'dashboard.html',
        stats=stats,
        revenue_trend=revenue_trend_data,
        top_clients=top_clients,
        start_date=start_date,
        end_date=end_date
    )
