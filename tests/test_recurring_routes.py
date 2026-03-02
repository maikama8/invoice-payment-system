"""Tests for recurring schedule routes."""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from app.models.recurring_schedule import RecurringSchedule, RecurringFrequency
from app.models.client import Client
from app.services.recurring_invoice_scheduler import RecurringInvoiceScheduler


def test_list_schedules_route(client, auth_client):
    """Test recurring schedules list page loads."""
    response = auth_client.get('/recurring/')
    assert response.status_code == 200
    assert b'Recurring Schedules' in response.data


def test_list_schedules_requires_login(client):
    """Test recurring schedules list requires authentication."""
    response = client.get('/recurring/')
    assert response.status_code == 302  # Redirect to login


def test_create_schedule_form_loads(client, auth_client):
    """Test recurring schedule creation form loads."""
    response = auth_client.get('/recurring/new')
    assert response.status_code == 200
    assert b'New Recurring Schedule' in response.data


def test_create_schedule_with_valid_data(client, auth_client, app):
    """Test creating a recurring schedule with valid data."""
    with app.app_context():
        # Create a test client
        test_client = Client(
            name='Test Client',
            email='test@example.com',
            phone='1234567890'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        client_id = test_client.id
    
    # Submit schedule creation form
    response = auth_client.post('/recurring/new', data={
        'client_id': client_id,
        'frequency': 'monthly',
        'start_date': date.today().strftime('%Y-%m-%d'),
        'end_date': '',
        'max_occurrences': '12',
        'notes': 'Test recurring schedule',
        'item_description_0': 'Monthly Service',
        'item_quantity_0': '1',
        'item_unit_price_0': '1000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'created successfully' in response.data or b'Recurring' in response.data


def test_create_schedule_requires_client(client, auth_client):
    """Test creating schedule without client fails."""
    response = auth_client.post('/recurring/new', data={
        'frequency': 'monthly',
        'start_date': date.today().strftime('%Y-%m-%d'),
        'item_description_0': 'Monthly Service',
        'item_quantity_0': '1',
        'item_unit_price_0': '1000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Client is required' in response.data


def test_create_schedule_requires_line_items(client, auth_client, app):
    """Test creating schedule without line items fails."""
    with app.app_context():
        # Create a test client
        test_client = Client(
            name='Test Client',
            email='test@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        client_id = test_client.id
    
    response = auth_client.post('/recurring/new', data={
        'client_id': client_id,
        'frequency': 'monthly',
        'start_date': date.today().strftime('%Y-%m-%d')
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'At least one line item is required' in response.data


def test_edit_schedule_form_loads(client, auth_client, app):
    """Test recurring schedule edit form loads."""
    with app.app_context():
        # Create test client and schedule
        test_client = Client(
            name='Edit Test Client',
            email='edit@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        scheduler = RecurringInvoiceScheduler()
        schedule = scheduler.create_schedule(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Service',
                'quantity': 1,
                'unit_price': 100
            }],
            frequency='monthly',
            start_date=date.today()
        )
        schedule_id = schedule.id
    
    response = auth_client.get(f'/recurring/{schedule_id}/edit')
    assert response.status_code == 200
    assert b'Edit Recurring Schedule' in response.data


def test_edit_schedule_updates_data(client, auth_client, app):
    """Test editing a recurring schedule updates the data."""
    with app.app_context():
        # Create test client and schedule
        test_client = Client(
            name='Update Test Client',
            email='update@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        scheduler = RecurringInvoiceScheduler()
        schedule = scheduler.create_schedule(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Service',
                'quantity': 1,
                'unit_price': 100
            }],
            frequency='monthly',
            start_date=date.today()
        )
        schedule_id = schedule.id
    
    # Update schedule
    response = auth_client.post(f'/recurring/{schedule_id}/edit', data={
        'end_date': (date.today() + timedelta(days=365)).strftime('%Y-%m-%d'),
        'max_occurrences': '12',
        'notes': 'Updated notes'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'updated successfully' in response.data


def test_pause_schedule(client, auth_client, app):
    """Test pausing a recurring schedule."""
    with app.app_context():
        # Create test client and schedule
        test_client = Client(
            name='Pause Test Client',
            email='pause@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        scheduler = RecurringInvoiceScheduler()
        schedule = scheduler.create_schedule(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Service',
                'quantity': 1,
                'unit_price': 100
            }],
            frequency='monthly',
            start_date=date.today()
        )
        schedule_id = schedule.id
    
    response = auth_client.post(f'/recurring/{schedule_id}/pause', follow_redirects=True)
    assert response.status_code == 200
    assert b'paused successfully' in response.data


def test_resume_schedule(client, auth_client, app):
    """Test resuming a paused recurring schedule."""
    with app.app_context():
        # Create test client and schedule
        test_client = Client(
            name='Resume Test Client',
            email='resume@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        scheduler = RecurringInvoiceScheduler()
        schedule = scheduler.create_schedule(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Service',
                'quantity': 1,
                'unit_price': 100
            }],
            frequency='monthly',
            start_date=date.today()
        )
        schedule_id = schedule.id
        
        # Pause it first
        scheduler.pause_schedule(schedule_id)
    
    response = auth_client.post(f'/recurring/{schedule_id}/resume', follow_redirects=True)
    assert response.status_code == 200
    assert b'resumed successfully' in response.data


def test_delete_schedule(client, auth_client, app):
    """Test deleting a recurring schedule."""
    with app.app_context():
        # Create test client and schedule
        test_client = Client(
            name='Delete Test Client',
            email='delete@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        scheduler = RecurringInvoiceScheduler()
        schedule = scheduler.create_schedule(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Service',
                'quantity': 1,
                'unit_price': 100
            }],
            frequency='monthly',
            start_date=date.today()
        )
        schedule_id = schedule.id
    
    response = auth_client.post(f'/recurring/{schedule_id}/delete', follow_redirects=True)
    assert response.status_code == 200
    assert b'deleted successfully' in response.data


def test_create_schedule_with_end_date(client, auth_client, app):
    """Test creating a recurring schedule with an end date."""
    with app.app_context():
        # Create a test client
        test_client = Client(
            name='End Date Test Client',
            email='enddate@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        client_id = test_client.id
    
    # Submit schedule creation form with end date
    response = auth_client.post('/recurring/new', data={
        'client_id': client_id,
        'frequency': 'weekly',
        'start_date': date.today().strftime('%Y-%m-%d'),
        'end_date': (date.today() + timedelta(days=90)).strftime('%Y-%m-%d'),
        'notes': 'Test with end date',
        'item_description_0': 'Weekly Service',
        'item_quantity_0': '1',
        'item_unit_price_0': '500'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'created successfully' in response.data


def test_create_schedule_with_multiple_line_items(client, auth_client, app):
    """Test creating a recurring schedule with multiple line items."""
    with app.app_context():
        # Create a test client
        test_client = Client(
            name='Multi Item Test Client',
            email='multiitem@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        client_id = test_client.id
    
    # Submit schedule creation form with multiple line items
    response = auth_client.post('/recurring/new', data={
        'client_id': client_id,
        'frequency': 'monthly',
        'start_date': date.today().strftime('%Y-%m-%d'),
        'item_description_0': 'Service A',
        'item_quantity_0': '1',
        'item_unit_price_0': '1000',
        'item_description_1': 'Service B',
        'item_quantity_1': '2',
        'item_unit_price_1': '500'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'created successfully' in response.data


def test_invalid_frequency_rejected(client, auth_client, app):
    """Test that invalid frequency is rejected."""
    with app.app_context():
        # Create a test client
        test_client = Client(
            name='Invalid Freq Test Client',
            email='invalidfreq@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        client_id = test_client.id
    
    # Submit schedule creation form with invalid frequency
    response = auth_client.post('/recurring/new', data={
        'client_id': client_id,
        'frequency': 'invalid_frequency',
        'start_date': date.today().strftime('%Y-%m-%d'),
        'item_description_0': 'Service',
        'item_quantity_0': '1',
        'item_unit_price_0': '1000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Invalid frequency' in response.data
