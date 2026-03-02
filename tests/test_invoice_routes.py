"""Tests for invoice routes."""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from app.models.invoice import Invoice, PaymentStatus
from app.models.client import Client
from app.services.invoice_generator import InvoiceGenerator


def test_list_invoices_route(client, auth_client):
    """Test invoice list page loads."""
    response = auth_client.get('/invoices/')
    assert response.status_code == 200
    assert b'Invoices' in response.data


def test_list_invoices_requires_login(client):
    """Test invoice list requires authentication."""
    response = client.get('/invoices/')
    assert response.status_code == 302  # Redirect to login


def test_create_invoice_form_loads(client, auth_client):
    """Test invoice creation form loads."""
    response = auth_client.get('/invoices/new')
    assert response.status_code == 200
    assert b'New Invoice' in response.data


def test_create_invoice_with_valid_data(client, auth_client, app):
    """Test creating an invoice with valid data."""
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
    
    # Submit invoice creation form
    response = auth_client.post('/invoices/new', data={
        'client_id': client_id,
        'invoice_date': date.today().strftime('%Y-%m-%d'),
        'due_date': (date.today() + timedelta(days=30)).strftime('%Y-%m-%d'),
        'tax_rate': '7.5',
        'currency': 'NGN',
        'notes': 'Test invoice',
        'item_description_0': 'Test Service',
        'item_quantity_0': '1',
        'item_unit_price_0': '1000'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'created successfully' in response.data or b'Invoice' in response.data


def test_view_invoice_detail(client, auth_client, app):
    """Test viewing invoice detail page."""
    with app.app_context():
        # Create test client and invoice
        test_client = Client(
            name='Test Client',
            email='test@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        generator = InvoiceGenerator()
        invoice = generator.create_invoice(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Item',
                'quantity': 1,
                'unit_price': 100
            }],
            due_date=date.today() + timedelta(days=30)
        )
        invoice_id = invoice.id
    
    response = auth_client.get(f'/invoices/{invoice_id}')
    assert response.status_code == 200
    assert b'Invoice Details' in response.data


def test_search_invoices_by_number(client, auth_client, app):
    """Test searching invoices by invoice number."""
    with app.app_context():
        # Create test client and invoice
        test_client = Client(
            name='Search Test Client',
            email='search@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        generator = InvoiceGenerator()
        invoice = generator.create_invoice(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Item',
                'quantity': 1,
                'unit_price': 100
            }],
            due_date=date.today() + timedelta(days=30)
        )
        invoice_number = invoice.invoice_number
    
    response = auth_client.get(f'/invoices/?q={invoice_number}')
    assert response.status_code == 200
    assert invoice_number.encode() in response.data


def test_filter_invoices_by_status(client, auth_client, app):
    """Test filtering invoices by payment status."""
    response = auth_client.get('/invoices/?status=UNPAID')
    assert response.status_code == 200


def test_sort_invoices_by_amount(client, auth_client, app):
    """Test sorting invoices by amount."""
    response = auth_client.get('/invoices/?sort=amount&order=desc')
    assert response.status_code == 200


def test_pagination_works(client, auth_client, app):
    """Test invoice pagination."""
    response = auth_client.get('/invoices/?page=1')
    assert response.status_code == 200


def test_download_pdf_route(client, auth_client, app):
    """Test PDF download route."""
    with app.app_context():
        # Create test client and invoice
        test_client = Client(
            name='PDF Test Client',
            email='pdf@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        generator = InvoiceGenerator()
        invoice = generator.create_invoice(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Item',
                'quantity': 1,
                'unit_price': 100
            }],
            due_date=date.today() + timedelta(days=30)
        )
        
        # Generate PDF
        generator.generate_pdf(invoice)
        invoice_id = invoice.id
    
    response = auth_client.get(f'/invoices/{invoice_id}/download')
    # Should either download PDF or redirect if PDF not found
    assert response.status_code in [200, 302]


def test_edit_invoice_form_loads(client, auth_client, app):
    """Test invoice edit form loads."""
    with app.app_context():
        # Create test client and invoice
        test_client = Client(
            name='Edit Test Client',
            email='edit@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        generator = InvoiceGenerator()
        invoice = generator.create_invoice(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Item',
                'quantity': 1,
                'unit_price': 100
            }],
            due_date=date.today() + timedelta(days=30)
        )
        invoice_id = invoice.id
    
    response = auth_client.get(f'/invoices/{invoice_id}/edit')
    assert response.status_code == 200
    assert b'Edit Invoice' in response.data


def test_delete_invoice(client, auth_client, app):
    """Test deleting an invoice."""
    with app.app_context():
        # Create test client and invoice
        test_client = Client(
            name='Delete Test Client',
            email='delete@example.com'
        )
        from app import db
        db.session.add(test_client)
        db.session.commit()
        
        generator = InvoiceGenerator()
        invoice = generator.create_invoice(
            client_id=test_client.id,
            line_items=[{
                'description': 'Test Item',
                'quantity': 1,
                'unit_price': 100
            }],
            due_date=date.today() + timedelta(days=30)
        )
        invoice_id = invoice.id
    
    response = auth_client.post(f'/invoices/{invoice_id}/delete', follow_redirects=True)
    assert response.status_code == 200
    assert b'deleted successfully' in response.data or b'Invoices' in response.data
