"""Dashboard service for business metrics and statistics."""
from typing import List, Optional, Dict, Any
from decimal import Decimal
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from sqlalchemy import func, case, extract
from app import db
from app.models.invoice import Invoice, PaymentStatus
from app.models.payment import Payment
from app.models.client import Client


class DashboardStats:
    """Data class for comprehensive dashboard statistics.
    
    Attributes:
        total_revenue: Total revenue from paid invoices
        outstanding_payments: Total amount of unpaid/partially paid invoices
        invoice_count: Total number of invoices
        paid_count: Number of paid invoices
        unpaid_count: Number of unpaid invoices
        partially_paid_count: Number of partially paid invoices
        overdue_count: Number of overdue invoices
        paid_amount: Total amount from paid invoices
        unpaid_amount: Total amount from unpaid invoices
        partially_paid_amount: Total amount from partially paid invoices
        overdue_amount: Total amount from overdue invoices
    """
    
    def __init__(
        self,
        total_revenue: Decimal,
        outstanding_payments: Decimal,
        invoice_count: int,
        paid_count: int,
        unpaid_count: int,
        partially_paid_count: int,
        overdue_count: int,
        paid_amount: Decimal,
        unpaid_amount: Decimal,
        partially_paid_amount: Decimal,
        overdue_amount: Decimal
    ):
        self.total_revenue = total_revenue
        self.outstanding_payments = outstanding_payments
        self.invoice_count = invoice_count
        self.paid_count = paid_count
        self.unpaid_count = unpaid_count
        self.partially_paid_count = partially_paid_count
        self.overdue_count = overdue_count
        self.paid_amount = paid_amount
        self.unpaid_amount = unpaid_amount
        self.partially_paid_amount = partially_paid_amount
        self.overdue_amount = overdue_amount
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert statistics to dictionary format.
        
        Returns:
            Dictionary representation of statistics
        """
        return {
            'total_revenue': float(self.total_revenue),
            'outstanding_payments': float(self.outstanding_payments),
            'invoice_count': self.invoice_count,
            'payment_status_breakdown': {
                'paid': {
                    'count': self.paid_count,
                    'amount': float(self.paid_amount)
                },
                'unpaid': {
                    'count': self.unpaid_count,
                    'amount': float(self.unpaid_amount)
                },
                'partially_paid': {
                    'count': self.partially_paid_count,
                    'amount': float(self.partially_paid_amount)
                },
                'overdue': {
                    'count': self.overdue_count,
                    'amount': float(self.overdue_amount)
                }
            }
        }


class MonthlyRevenue:
    """Data class for monthly revenue information.
    
    Attributes:
        year: Year of the revenue period
        month: Month of the revenue period (1-12)
        revenue: Total revenue for the month
        invoice_count: Number of invoices for the month
    """
    
    def __init__(self, year: int, month: int, revenue: Decimal, invoice_count: int):
        self.year = year
        self.month = month
        self.revenue = revenue
        self.invoice_count = invoice_count
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert monthly revenue to dictionary format.
        
        Returns:
            Dictionary representation of monthly revenue
        """
        return {
            'year': self.year,
            'month': self.month,
            'revenue': float(self.revenue),
            'invoice_count': self.invoice_count
        }


class ClientRevenue:
    """Data class for client revenue information.
    
    Attributes:
        client_id: Client ID
        client_name: Client name
        client_email: Client email
        total_revenue: Total revenue from client
        invoice_count: Number of invoices for client
    """
    
    def __init__(
        self,
        client_id: int,
        client_name: str,
        client_email: str,
        total_revenue: Decimal,
        invoice_count: int
    ):
        self.client_id = client_id
        self.client_name = client_name
        self.client_email = client_email
        self.total_revenue = total_revenue
        self.invoice_count = invoice_count
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert client revenue to dictionary format.
        
        Returns:
            Dictionary representation of client revenue
        """
        return {
            'client_id': self.client_id,
            'client_name': self.client_name,
            'client_email': self.client_email,
            'total_revenue': float(self.total_revenue),
            'invoice_count': self.invoice_count
        }


class Dashboard:
    """Dashboard service for calculating and displaying business metrics.
    
    Provides methods for retrieving comprehensive business statistics,
    revenue trends, and top client rankings with optimized database queries.
    """
    
    def get_statistics(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None
    ) -> DashboardStats:
        """Return comprehensive business statistics.
        
        Calculates total revenue, outstanding payments, invoice counts,
        and payment status breakdown for the specified date range.
        
        Args:
            start_date: Start date for filtering (inclusive, optional)
            end_date: End date for filtering (inclusive, optional)
            
        Returns:
            DashboardStats instance with comprehensive statistics
        """
        # Build base query with optional date filtering
        query = db.session.query(Invoice)
        
        if start_date:
            query = query.filter(Invoice.invoice_date >= start_date)
        if end_date:
            query = query.filter(Invoice.invoice_date <= end_date)
        
        # Get total invoice count
        invoice_count = query.count()
        
        # Calculate payment status breakdown using a single optimized query
        status_breakdown = db.session.query(
            Invoice.status,
            func.count(Invoice.id).label('count'),
            func.coalesce(func.sum(Invoice.total_amount), 0).label('amount')
        )
        
        if start_date:
            status_breakdown = status_breakdown.filter(Invoice.invoice_date >= start_date)
        if end_date:
            status_breakdown = status_breakdown.filter(Invoice.invoice_date <= end_date)
        
        status_breakdown = status_breakdown.group_by(Invoice.status).all()
        
        # Initialize counters
        paid_count = 0
        unpaid_count = 0
        partially_paid_count = 0
        overdue_count = 0
        paid_amount = Decimal('0')
        unpaid_amount = Decimal('0')
        partially_paid_amount = Decimal('0')
        overdue_amount = Decimal('0')
        
        # Process status breakdown results
        for status, count, amount in status_breakdown:
            amount = Decimal(str(amount))
            
            if status == PaymentStatus.PAID:
                paid_count = count
                paid_amount = amount
            elif status == PaymentStatus.UNPAID:
                unpaid_count = count
                unpaid_amount = amount
            elif status == PaymentStatus.PARTIALLY_PAID:
                partially_paid_count = count
                partially_paid_amount = amount
            elif status == PaymentStatus.OVERDUE:
                overdue_count = count
                overdue_amount = amount
        
        # Calculate total revenue (from paid invoices)
        total_revenue = paid_amount
        
        # Calculate outstanding payments (unpaid + partially paid + overdue)
        outstanding_payments = unpaid_amount + partially_paid_amount + overdue_amount
        
        return DashboardStats(
            total_revenue=total_revenue,
            outstanding_payments=outstanding_payments,
            invoice_count=invoice_count,
            paid_count=paid_count,
            unpaid_count=unpaid_count,
            partially_paid_count=partially_paid_count,
            overdue_count=overdue_count,
            paid_amount=paid_amount,
            unpaid_amount=unpaid_amount,
            partially_paid_amount=partially_paid_amount,
            overdue_amount=overdue_amount
        )
    
    def get_revenue_trend(self, months: int = 12) -> List[MonthlyRevenue]:
        """Return monthly revenue for specified number of months.
        
        Calculates revenue trends by aggregating paid invoice amounts
        grouped by month, going back the specified number of months
        from the current date.
        
        Args:
            months: Number of months to retrieve (default: 12)
            
        Returns:
            List of MonthlyRevenue instances ordered chronologically
        """
        # Calculate start date (N months ago from today)
        today = date.today()
        start_date = today - relativedelta(months=months)
        
        # Query for monthly revenue from paid invoices
        monthly_data = db.session.query(
            extract('year', Invoice.invoice_date).label('year'),
            extract('month', Invoice.invoice_date).label('month'),
            func.coalesce(func.sum(Invoice.total_amount), 0).label('revenue'),
            func.count(Invoice.id).label('invoice_count')
        ).filter(
            Invoice.invoice_date >= start_date,
            Invoice.status == PaymentStatus.PAID
        ).group_by(
            extract('year', Invoice.invoice_date),
            extract('month', Invoice.invoice_date)
        ).order_by(
            extract('year', Invoice.invoice_date).asc(),
            extract('month', Invoice.invoice_date).asc()
        ).all()
        
        # Convert to MonthlyRevenue objects
        revenue_trend = []
        for year, month, revenue, invoice_count in monthly_data:
            revenue_trend.append(MonthlyRevenue(
                year=int(year),
                month=int(month),
                revenue=Decimal(str(revenue)),
                invoice_count=invoice_count
            ))
        
        # Fill in missing months with zero revenue
        filled_trend = self._fill_missing_months(revenue_trend, start_date, today)
        
        return filled_trend
    
    def get_top_clients(self, limit: int = 10) -> List[ClientRevenue]:
        """Return top clients by total revenue.
        
        Ranks clients by their total revenue from paid invoices,
        returning the top N clients.
        
        Args:
            limit: Maximum number of clients to return (default: 10)
            
        Returns:
            List of ClientRevenue instances ordered by revenue (descending)
        """
        # Query for top clients by revenue
        top_clients = db.session.query(
            Client.id,
            Client.name,
            Client.email,
            func.coalesce(func.sum(Invoice.total_amount), 0).label('total_revenue'),
            func.count(Invoice.id).label('invoice_count')
        ).join(
            Invoice, Client.id == Invoice.client_id
        ).filter(
            Invoice.status == PaymentStatus.PAID,
            Client.is_deleted == False
        ).group_by(
            Client.id,
            Client.name,
            Client.email
        ).order_by(
            func.sum(Invoice.total_amount).desc()
        ).limit(limit).all()
        
        # Convert to ClientRevenue objects
        client_revenues = []
        for client_id, name, email, revenue, invoice_count in top_clients:
            client_revenues.append(ClientRevenue(
                client_id=client_id,
                client_name=name,
                client_email=email,
                total_revenue=Decimal(str(revenue)),
                invoice_count=invoice_count
            ))
        
        return client_revenues
    
    def _fill_missing_months(
        self,
        revenue_data: List[MonthlyRevenue],
        start_date: date,
        end_date: date
    ) -> List[MonthlyRevenue]:
        """Fill in missing months with zero revenue.
        
        Ensures the revenue trend has an entry for every month in the
        date range, filling gaps with zero revenue.
        
        Args:
            revenue_data: List of existing MonthlyRevenue data
            start_date: Start date of the range
            end_date: End date of the range
            
        Returns:
            Complete list of MonthlyRevenue with all months filled
        """
        # Create a dictionary for quick lookup
        revenue_dict = {
            (mr.year, mr.month): mr
            for mr in revenue_data
        }
        
        # Generate all months in the range
        filled_data = []
        current = start_date.replace(day=1)
        end = end_date.replace(day=1)
        
        while current <= end:
            year = current.year
            month = current.month
            
            if (year, month) in revenue_dict:
                filled_data.append(revenue_dict[(year, month)])
            else:
                filled_data.append(MonthlyRevenue(
                    year=year,
                    month=month,
                    revenue=Decimal('0'),
                    invoice_count=0
                ))
            
            # Move to next month
            current = current + relativedelta(months=1)
        
        return filled_data
