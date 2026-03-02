"""Unit tests for Dashboard service."""
import pytest
from decimal import Decimal
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from app.services.dashboard import Dashboard, DashboardStats, MonthlyRevenue, ClientRevenue
from app.models.client import Client
from app.models.invoice import Invoice, LineItem, PaymentStatus
from app.models.payment import Payment


class TestDashboard:
    """Test suite for Dashboard service."""
    
    def test_get_statistics_empty_database(self, app):
        """Test statistics with no invoices."""
        with app.app_context():
            dashboard = Dashboard()
            stats = dashboard.get_statistics()
            
            assert stats.total_revenue == Decimal('0')
            assert stats.outstanding_payments == Decimal('0')
            assert stats.invoice_count == 0
            assert stats.paid_count == 0
            assert stats.unpaid_count == 0
    
    def test_get_statistics_with_invoices(self, app, db_session):
        """Test statistics calculation with various invoice statuses."""
        with app.app_context():
            # Create test client
            client = Client(
                name="Test Client",
                email="test@example.com"
            )
            db_session.add(client)
            db_session.commit()
            
            # Create paid invoice
            paid_invoice = Invoice(
                invoice_number="INV-0001",
                client_id=client.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('1000.00'),
                tax_amount=Decimal('100.00'),
                total_amount=Decimal('1100.00'),
                status=PaymentStatus.PAID
            )
            db_session.add(paid_invoice)
            
            # Create unpaid invoice
            unpaid_invoice = Invoice(
                invoice_number="INV-0002",
                client_id=client.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('500.00'),
                tax_amount=Decimal('50.00'),
                total_amount=Decimal('550.00'),
                status=PaymentStatus.UNPAID
            )
            db_session.add(unpaid_invoice)
            
            # Create overdue invoice
            overdue_invoice = Invoice(
                invoice_number="INV-0003",
                client_id=client.id,
                invoice_date=date.today() - timedelta(days=60),
                due_date=date.today() - timedelta(days=30),
                subtotal=Decimal('750.00'),
                tax_amount=Decimal('75.00'),
                total_amount=Decimal('825.00'),
                status=PaymentStatus.OVERDUE
            )
            db_session.add(overdue_invoice)
            
            db_session.commit()
            
            # Get statistics
            dashboard = Dashboard()
            stats = dashboard.get_statistics()
            
            # Verify calculations
            assert stats.total_revenue == Decimal('1100.00')
            assert stats.outstanding_payments == Decimal('1375.00')  # 550 + 825
            assert stats.invoice_count == 3
            assert stats.paid_count == 1
            assert stats.unpaid_count == 1
            assert stats.overdue_count == 1
            assert stats.paid_amount == Decimal('1100.00')
            assert stats.unpaid_amount == Decimal('550.00')
            assert stats.overdue_amount == Decimal('825.00')
    
    def test_get_statistics_with_date_range(self, app, db_session):
        """Test statistics with date range filtering."""
        with app.app_context():
            # Create test client
            client = Client(
                name="Test Client",
                email="test@example.com"
            )
            db_session.add(client)
            db_session.commit()
            
            # Create invoice from last month
            old_invoice = Invoice(
                invoice_number="INV-0001",
                client_id=client.id,
                invoice_date=date.today() - timedelta(days=60),
                due_date=date.today() - timedelta(days=30),
                subtotal=Decimal('1000.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('1000.00'),
                status=PaymentStatus.PAID
            )
            db_session.add(old_invoice)
            
            # Create invoice from this month
            new_invoice = Invoice(
                invoice_number="INV-0002",
                client_id=client.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('500.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('500.00'),
                status=PaymentStatus.PAID
            )
            db_session.add(new_invoice)
            
            db_session.commit()
            
            # Get statistics for this month only
            dashboard = Dashboard()
            start_date = date.today().replace(day=1)
            stats = dashboard.get_statistics(start_date=start_date)
            
            # Should only include new invoice
            assert stats.total_revenue == Decimal('500.00')
            assert stats.invoice_count == 1
    
    def test_get_revenue_trend(self, app, db_session):
        """Test monthly revenue trend calculation."""
        with app.app_context():
            # Create test client
            client = Client(
                name="Test Client",
                email="test@example.com"
            )
            db_session.add(client)
            db_session.commit()
            
            # Create invoices for different months
            today = date.today()
            
            # Invoice from 2 months ago
            invoice1 = Invoice(
                invoice_number="INV-0001",
                client_id=client.id,
                invoice_date=today - relativedelta(months=2),
                due_date=today - relativedelta(months=2) + timedelta(days=30),
                subtotal=Decimal('1000.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('1000.00'),
                status=PaymentStatus.PAID
            )
            db_session.add(invoice1)
            
            # Invoice from last month
            invoice2 = Invoice(
                invoice_number="INV-0002",
                client_id=client.id,
                invoice_date=today - relativedelta(months=1),
                due_date=today - relativedelta(months=1) + timedelta(days=30),
                subtotal=Decimal('1500.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('1500.00'),
                status=PaymentStatus.PAID
            )
            db_session.add(invoice2)
            
            db_session.commit()
            
            # Get revenue trend for last 3 months
            dashboard = Dashboard()
            trend = dashboard.get_revenue_trend(months=3)
            
            # Should have entries for all 3 months (including current with 0)
            assert len(trend) >= 2  # At least the 2 months with data
            
            # Verify data structure
            for monthly_revenue in trend:
                assert isinstance(monthly_revenue, MonthlyRevenue)
                assert isinstance(monthly_revenue.year, int)
                assert isinstance(monthly_revenue.month, int)
                assert isinstance(monthly_revenue.revenue, Decimal)
                assert isinstance(monthly_revenue.invoice_count, int)
    
    def test_get_top_clients(self, app, db_session):
        """Test top clients by revenue ranking."""
        with app.app_context():
            # Create test clients
            client1 = Client(name="Client A", email="clienta@example.com")
            client2 = Client(name="Client B", email="clientb@example.com")
            client3 = Client(name="Client C", email="clientc@example.com")
            
            db_session.add_all([client1, client2, client3])
            db_session.commit()
            
            # Create invoices with different revenues
            # Client A: 3000 total
            invoice1 = Invoice(
                invoice_number="INV-0001",
                client_id=client1.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('3000.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('3000.00'),
                status=PaymentStatus.PAID
            )
            
            # Client B: 5000 total
            invoice2 = Invoice(
                invoice_number="INV-0002",
                client_id=client2.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('5000.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('5000.00'),
                status=PaymentStatus.PAID
            )
            
            # Client C: 1000 total
            invoice3 = Invoice(
                invoice_number="INV-0003",
                client_id=client3.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal('1000.00'),
                tax_amount=Decimal('0'),
                total_amount=Decimal('1000.00'),
                status=PaymentStatus.PAID
            )
            
            db_session.add_all([invoice1, invoice2, invoice3])
            db_session.commit()
            
            # Get top clients
            dashboard = Dashboard()
            top_clients = dashboard.get_top_clients(limit=3)
            
            # Verify ranking (Client B > Client A > Client C)
            assert len(top_clients) == 3
            assert top_clients[0].client_name == "Client B"
            assert top_clients[0].total_revenue == Decimal('5000.00')
            assert top_clients[1].client_name == "Client A"
            assert top_clients[1].total_revenue == Decimal('3000.00')
            assert top_clients[2].client_name == "Client C"
            assert top_clients[2].total_revenue == Decimal('1000.00')
    
    def test_get_top_clients_with_limit(self, app, db_session):
        """Test top clients respects limit parameter."""
        with app.app_context():
            # Create 5 clients with invoices
            for i in range(5):
                client = Client(
                    name=f"Client {i}",
                    email=f"client{i}@example.com"
                )
                db_session.add(client)
                db_session.commit()
                
                invoice = Invoice(
                    invoice_number=f"INV-000{i+1}",
                    client_id=client.id,
                    invoice_date=date.today(),
                    due_date=date.today() + timedelta(days=30),
                    subtotal=Decimal(str((i + 1) * 1000)),
                    tax_amount=Decimal('0'),
                    total_amount=Decimal(str((i + 1) * 1000)),
                    status=PaymentStatus.PAID
                )
                db_session.add(invoice)
            
            db_session.commit()
            
            # Get top 3 clients
            dashboard = Dashboard()
            top_clients = dashboard.get_top_clients(limit=3)
            
            # Should only return 3 clients
            assert len(top_clients) == 3
    
    def test_dashboard_stats_to_dict(self):
        """Test DashboardStats to_dict conversion."""
        stats = DashboardStats(
            total_revenue=Decimal('1000.00'),
            outstanding_payments=Decimal('500.00'),
            invoice_count=10,
            paid_count=5,
            unpaid_count=3,
            partially_paid_count=1,
            overdue_count=1,
            paid_amount=Decimal('1000.00'),
            unpaid_amount=Decimal('300.00'),
            partially_paid_amount=Decimal('100.00'),
            overdue_amount=Decimal('100.00')
        )
        
        result = stats.to_dict()
        
        assert result['total_revenue'] == 1000.00
        assert result['outstanding_payments'] == 500.00
        assert result['invoice_count'] == 10
        assert 'payment_status_breakdown' in result
        assert result['payment_status_breakdown']['paid']['count'] == 5
    
    def test_monthly_revenue_to_dict(self):
        """Test MonthlyRevenue to_dict conversion."""
        monthly = MonthlyRevenue(
            year=2024,
            month=1,
            revenue=Decimal('5000.00'),
            invoice_count=10
        )
        
        result = monthly.to_dict()
        
        assert result['year'] == 2024
        assert result['month'] == 1
        assert result['revenue'] == 5000.00
        assert result['invoice_count'] == 10
    
    def test_client_revenue_to_dict(self):
        """Test ClientRevenue to_dict conversion."""
        client_rev = ClientRevenue(
            client_id=1,
            client_name="Test Client",
            client_email="test@example.com",
            total_revenue=Decimal('10000.00'),
            invoice_count=5
        )
        
        result = client_rev.to_dict()
        
        assert result['client_id'] == 1
        assert result['client_name'] == "Test Client"
        assert result['client_email'] == "test@example.com"
        assert result['total_revenue'] == 10000.00
        assert result['invoice_count'] == 5
