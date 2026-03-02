"""Client management service for CRUD operations."""
from typing import Optional, List
from sqlalchemy.exc import IntegrityError
from app import db
from app.models.client import Client


class ClientManager:
    """Manages client CRUD operations with validation and search capabilities.
    
    Provides methods for creating, reading, updating, and deleting client records
    with email validation, uniqueness enforcement, and soft delete support.
    """
    
    def create_client(
        self,
        name: str,
        email: str,
        phone: str = "",
        address: str = "",
        tax_id: str = ""
    ) -> Client:
        """Create a new client with validation.
        
        Args:
            name: Client name (required)
            email: Client email address (required, must be unique)
            phone: Client phone number (optional)
            address: Client address (optional)
            tax_id: Client tax identification number (optional)
            
        Returns:
            Created Client instance
            
        Raises:
            ValueError: If validation fails or email is not unique
        """
        # Create client instance (validation happens in model)
        client = Client(
            name=name,
            email=email,
            phone=phone,
            address=address,
            tax_id=tax_id
        )
        
        try:
            db.session.add(client)
            db.session.commit()
            return client
        except IntegrityError as e:
            db.session.rollback()
            # Check if it's a unique constraint violation on email
            if 'email' in str(e.orig).lower() or 'unique' in str(e.orig).lower():
                raise ValueError(f"Email address '{email}' is already in use")
            raise ValueError(f"Database error: {str(e)}")
    
    def get_client(self, client_id: int) -> Optional[Client]:
        """Retrieve a client by ID.
        
        Args:
            client_id: Client ID to retrieve
            
        Returns:
            Client instance if found and not deleted, None otherwise
        """
        return Client.query.filter_by(id=client_id, is_deleted=False).first()
    
    def update_client(self, client_id: int, **kwargs) -> Client:
        """Update client information.
        
        Args:
            client_id: Client ID to update
            **kwargs: Fields to update (name, email, phone, address, tax_id)
            
        Returns:
            Updated Client instance
            
        Raises:
            ValueError: If client not found or validation fails
        """
        client = self.get_client(client_id)
        if not client:
            raise ValueError(f"Client with ID {client_id} not found")
        
        # Update allowed fields
        allowed_fields = {'name', 'email', 'phone', 'address', 'tax_id'}
        for field, value in kwargs.items():
            if field in allowed_fields:
                setattr(client, field, value)
        
        try:
            db.session.commit()
            return client
        except IntegrityError as e:
            db.session.rollback()
            # Check if it's a unique constraint violation on email
            if 'email' in str(e.orig).lower() or 'unique' in str(e.orig).lower():
                raise ValueError(f"Email address '{kwargs.get('email')}' is already in use")
            raise ValueError(f"Database error: {str(e)}")
        except ValueError as e:
            # Re-raise validation errors from model validators
            db.session.rollback()
            raise
    
    def delete_client(self, client_id: int) -> bool:
        """Soft delete a client to preserve historical invoice records.
        
        Args:
            client_id: Client ID to delete
            
        Returns:
            True if client was deleted, False if not found
        """
        client = self.get_client(client_id)
        if not client:
            return False
        
        client.is_deleted = True
        db.session.commit()
        return True
    
    def search_clients(self, query: str) -> List[Client]:
        """Search clients by name or email (case-insensitive).
        
        Args:
            query: Search query string
            
        Returns:
            List of matching Client instances (excluding deleted clients)
        """
        if not query or not query.strip():
            return []
        
        search_term = f"%{query.strip().lower()}%"
        
        return Client.query.filter(
            Client.is_deleted == False,
            db.or_(
                db.func.lower(Client.name).like(search_term),
                db.func.lower(Client.email).like(search_term)
            )
        ).all()
