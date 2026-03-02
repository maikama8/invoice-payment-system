"""Tests for dashboard routes."""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from app.models.invoice import Invoice, PaymentStatus
from app.models.client import Client


def test_dashboard_route_requires_login(client):
    """Test dashboard requires authentication."""
    response = client.get('/dashboard')
    assert response.status_code == 302  # Redirect to login


def test_dashboard_route_loads(client, auth_client):
    """Test dashboard page loads successfully."""
    response = auth_client.get('/dashboard')
    assert response.status_code == 200
    assert b'Dashboard' in response.data
    assert b'Total Revenue' in response.data
    assert b'Outstanding Payments' in response.data
    assert b'Total Invoices' in response.data


def test_dashboard_displays_statistics(client, auth_client, app):
    """Test dashboard displays correct statistics."""
    with app.app_context():
        from app import db
        
        # Create a test client
        test_client = Client(
            name='Test Client',
            email='test@example.com'
        )
        db.session.add(test_client)
        db.session.commit()
        
        # Create a paid invoice
        paid_invoice = Invoice(
            invoice_number='INV-0001',
            client_id=test_client.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=Decimal('1000.00'),
            tax_amount=Decimal('75.00'),
            total_amount=Decimal('1075.00'),
            status=PaymentStatus.PAID
        )
        db.session.add(paid_invoice)
        
        # Create an unpaid invoice
        unpaid_invoice = Invoice(
            invoice_number='INV-0002',
            client_id=test_client.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=Decimal('500.00'),
            tax_amount=Decimal('37.50'),
            total_amount=Decimal('537.50'),
            status=PaymentStatus.UNPAID
        )
        db.session.add(unpaid_invoice)
        db.session.commit()
    
    # Load dashboard
    response = auth_client.get('/dashboard')
    assert response.status_code == 200
    
    # Check that statistics are displayed
    assert b'1,075.00' in response.data  # Total revenue
    assert b'537.50' in response.data  # Outstanding payments


def test_dashboard_with_date_range(client, auth_client, app):
    """Test dashboard with custom date range."""
    with app.app_context():
        from app import db
        
        # Create a test client
        test_client = Client(
            name='Test Client',
            email='test@example.com'
        )
        db.session.add(test_client)
        db.session.commit()
        
        # Create an invoice
        invoice = Invoice(
            invoice_number='INV-0001',
            client_id=test_client.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=Decimal('1000.00'),
            tax_amount=Decimal('0'),
            total_amount=Decimal('1000.00'),
            status=PaymentStatus.PAID
        )
        db.session.add(invoice)
        db.session.commit()
    
    # Load dashboard with date range
    start_date = (date.today() - timedelta(days=7)).isoformat()
    end_date = date.today().isoformat()
    
    response = auth_client.get(f'/dashboard?start_date={start_date}&end_date={end_date}')
    assert response.status_code == 200
    assert b'Dashboard' in response.data


def test_dashboard_displays_charts(client, auth_client):
    """Test dashboard includes chart elements."""
    response = auth_client.get('/dashboard')
    assert response.status_code == 200
    
    # Check for chart canvases
    assert b'statusChart' in response.data
    assert b'revenueChart' in response.data
    
    # Check for Chart.js library
    assert b'chart.js' in response.data or b'Chart.js' in response.data


def test_dashboard_displays_top_clients(client, auth_client, app):
    """Test dashboard displays top clients table."""
    with app.app_context():
        from app import db
        
        # Create test clients with invoices
        client1 = Client(name='Client A', email='clienta@example.com')
        client2 = Client(name='Client B', email='clientb@example.com')
        db.session.add_all([client1, client2])
        db.session.commit()
        
        # Create invoices
        invoice1 = Invoice(
            invoice_number='INV-0001',
            client_id=client1.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=Decimal('5000.00'),
            tax_amount=Decimal('0'),
            total_amount=Decimal('5000.00'),
            status=PaymentStatus.PAID
        )
        invoice2 = Invoice(
            invoice_number='INV-0002',
            client_id=client2.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=Decimal('3000.00'),
            tax_amount=Decimal('0'),
            total_amount=Decimal('3000.00'),
            status=PaymentStatus.PAID
        )
        db.session.add_all([invoice1, invoice2])
        db.session.commit()
    
    # Load dashboard
    response = auth_client.get('/dashboard')
    assert response.status_code == 200
    
    # Check for top clients section
    assert b'Top Clients' in response.data
    assert b'Client A' in response.data
    assert b'Client B' in response.data
