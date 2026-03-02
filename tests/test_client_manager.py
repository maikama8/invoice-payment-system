"""Unit tests for ClientManager service."""
import pytest
from app.services.client_manager import ClientManager
from app.models.client import Client


@pytest.fixture
def client_manager(app):
    """Create ClientManager instance for testing."""
    with app.app_context():
        yield ClientManager()


class TestClientManagerCreate:
    """Tests for create_client method."""
    
    def test_create_client_with_all_fields(self, app, client_manager):
        """Test creating a client with all fields provided."""
        with app.app_context():
            client = client_manager.create_client(
                name="John Doe",
                email="john@example.com",
                phone="+1234567890",
                address="123 Main St, City, Country",
                tax_id="TAX123456"
            )
            
            assert client.id is not None
            assert client.name == "John Doe"
            assert client.email == "john@example.com"
            assert client.phone == "+1234567890"
            assert client.address == "123 Main St, City, Country"
            assert client.tax_id == "TAX123456"
            assert client.is_deleted is False
    
    def test_create_client_with_minimal_fields(self, app, client_manager):
        """Test creating a client with only required fields."""
        with app.app_context():
            client = client_manager.create_client(
                name="Jane Smith",
                email="jane@example.com"
            )
            
            assert client.id is not None
            assert client.name == "Jane Smith"
            assert client.email == "jane@example.com"
            assert client.phone == ""
            assert client.address == ""
            assert client.tax_id == ""
            assert client.is_deleted is False
    
    def test_create_client_normalizes_email(self, app, client_manager):
        """Test that email is normalized to lowercase."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="Test@EXAMPLE.COM"
            )
            
            assert client.email == "test@example.com"
    
    def test_create_client_with_duplicate_email_raises_error(self, app, client_manager):
        """Test that creating a client with duplicate email raises ValueError."""
        with app.app_context():
            client_manager.create_client(
                name="First User",
                email="duplicate@example.com"
            )
            
            with pytest.raises(ValueError, match="already in use"):
                client_manager.create_client(
                    name="Second User",
                    email="duplicate@example.com"
                )
    
    def test_create_client_with_invalid_email_raises_error(self, app, client_manager):
        """Test that invalid email format raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invalid email format"):
                client_manager.create_client(
                    name="Test User",
                    email="invalid-email"
                )
    
    def test_create_client_with_empty_name_raises_error(self, app, client_manager):
        """Test that empty name raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="name is required"):
                client_manager.create_client(
                    name="",
                    email="test@example.com"
                )
    
    def test_create_client_with_whitespace_name_raises_error(self, app, client_manager):
        """Test that whitespace-only name raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="name is required"):
                client_manager.create_client(
                    name="   ",
                    email="test@example.com"
                )


class TestClientManagerGet:
    """Tests for get_client method."""
    
    def test_get_existing_client(self, app, client_manager):
        """Test retrieving an existing client by ID."""
        with app.app_context():
            created_client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            
            retrieved_client = client_manager.get_client(created_client.id)
            
            assert retrieved_client is not None
            assert retrieved_client.id == created_client.id
            assert retrieved_client.name == "Test User"
            assert retrieved_client.email == "test@example.com"
    
    def test_get_nonexistent_client_returns_none(self, app, client_manager):
        """Test that getting a non-existent client returns None."""
        with app.app_context():
            client = client_manager.get_client(99999)
            assert client is None
    
    def test_get_deleted_client_returns_none(self, app, client_manager):
        """Test that getting a soft-deleted client returns None."""
        with app.app_context():
            created_client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            client_id = created_client.id
            
            # Soft delete the client
            client_manager.delete_client(client_id)
            
            # Try to retrieve deleted client
            retrieved_client = client_manager.get_client(client_id)
            assert retrieved_client is None


class TestClientManagerUpdate:
    """Tests for update_client method."""
    
    def test_update_client_name(self, app, client_manager):
        """Test updating client name."""
        with app.app_context():
            client = client_manager.create_client(
                name="Original Name",
                email="test@example.com"
            )
            
            updated_client = client_manager.update_client(
                client.id,
                name="Updated Name"
            )
            
            assert updated_client.name == "Updated Name"
            assert updated_client.email == "test@example.com"
    
    def test_update_client_email(self, app, client_manager):
        """Test updating client email."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="old@example.com"
            )
            
            updated_client = client_manager.update_client(
                client.id,
                email="new@example.com"
            )
            
            assert updated_client.email == "new@example.com"
    
    def test_update_multiple_fields(self, app, client_manager):
        """Test updating multiple client fields at once."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            
            updated_client = client_manager.update_client(
                client.id,
                name="Updated Name",
                phone="+9876543210",
                address="New Address",
                tax_id="NEWTAX123"
            )
            
            assert updated_client.name == "Updated Name"
            assert updated_client.phone == "+9876543210"
            assert updated_client.address == "New Address"
            assert updated_client.tax_id == "NEWTAX123"
    
    def test_update_nonexistent_client_raises_error(self, app, client_manager):
        """Test that updating a non-existent client raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="not found"):
                client_manager.update_client(99999, name="New Name")
    
    def test_update_client_with_duplicate_email_raises_error(self, app, client_manager):
        """Test that updating to a duplicate email raises ValueError."""
        with app.app_context():
            client1 = client_manager.create_client(
                name="User 1",
                email="user1@example.com"
            )
            client2 = client_manager.create_client(
                name="User 2",
                email="user2@example.com"
            )
            
            with pytest.raises(ValueError, match="already in use"):
                client_manager.update_client(
                    client2.id,
                    email="user1@example.com"
                )
    
    def test_update_client_with_invalid_email_raises_error(self, app, client_manager):
        """Test that updating to an invalid email raises ValueError."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            
            with pytest.raises(ValueError, match="Invalid email format"):
                client_manager.update_client(
                    client.id,
                    email="invalid-email"
                )


class TestClientManagerDelete:
    """Tests for delete_client method."""
    
    def test_delete_existing_client(self, app, client_manager):
        """Test soft deleting an existing client."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            client_id = client.id
            
            result = client_manager.delete_client(client_id)
            
            assert result is True
            
            # Verify client is marked as deleted
            from app import db
            deleted_client = db.session.get(Client, client_id)
            assert deleted_client.is_deleted is True
    
    def test_delete_nonexistent_client_returns_false(self, app, client_manager):
        """Test that deleting a non-existent client returns False."""
        with app.app_context():
            result = client_manager.delete_client(99999)
            assert result is False
    
    def test_delete_already_deleted_client_returns_false(self, app, client_manager):
        """Test that deleting an already deleted client returns False."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="test@example.com"
            )
            client_id = client.id
            
            # First deletion
            client_manager.delete_client(client_id)
            
            # Second deletion attempt
            result = client_manager.delete_client(client_id)
            assert result is False
    
    def test_deleted_client_preserves_data(self, app, client_manager):
        """Test that soft delete preserves client data."""
        with app.app_context():
            client = client_manager.create_client(
                name="Test User",
                email="test@example.com",
                phone="+1234567890"
            )
            client_id = client.id
            
            client_manager.delete_client(client_id)
            
            # Verify data is still in database
            from app import db
            deleted_client = db.session.get(Client, client_id)
            assert deleted_client.name == "Test User"
            assert deleted_client.email == "test@example.com"
            assert deleted_client.phone == "+1234567890"
            assert deleted_client.is_deleted is True


class TestClientManagerSearch:
    """Tests for search_clients method."""
    
    def test_search_clients_by_name(self, app, client_manager):
        """Test searching clients by name."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            client_manager.create_client(name="Jane Smith", email="jane@example.com")
            client_manager.create_client(name="Bob Johnson", email="bob@example.com")
            
            results = client_manager.search_clients("john")
            
            assert len(results) == 2
            names = [c.name for c in results]
            assert "John Doe" in names
            assert "Bob Johnson" in names
    
    def test_search_clients_by_email(self, app, client_manager):
        """Test searching clients by email."""
        with app.app_context():
            client_manager.create_client(name="User 1", email="user1@example.com")
            client_manager.create_client(name="User 2", email="user2@test.com")
            client_manager.create_client(name="User 3", email="user3@example.com")
            
            results = client_manager.search_clients("example.com")
            
            assert len(results) == 2
            emails = [c.email for c in results]
            assert "user1@example.com" in emails
            assert "user3@example.com" in emails
    
    def test_search_clients_case_insensitive(self, app, client_manager):
        """Test that search is case-insensitive."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            
            results_lower = client_manager.search_clients("john")
            results_upper = client_manager.search_clients("JOHN")
            results_mixed = client_manager.search_clients("JoHn")
            
            assert len(results_lower) == 1
            assert len(results_upper) == 1
            assert len(results_mixed) == 1
            assert results_lower[0].name == "John Doe"
    
    def test_search_clients_excludes_deleted(self, app, client_manager):
        """Test that search excludes soft-deleted clients."""
        with app.app_context():
            client1 = client_manager.create_client(name="John Doe", email="john@example.com")
            client_manager.create_client(name="John Smith", email="johnsmith@example.com")
            
            # Delete first client
            client_manager.delete_client(client1.id)
            
            results = client_manager.search_clients("john")
            
            assert len(results) == 1
            assert results[0].name == "John Smith"
    
    def test_search_clients_with_empty_query_returns_empty_list(self, app, client_manager):
        """Test that empty search query returns empty list."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            
            results = client_manager.search_clients("")
            assert len(results) == 0
    
    def test_search_clients_with_whitespace_query_returns_empty_list(self, app, client_manager):
        """Test that whitespace-only search query returns empty list."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            
            results = client_manager.search_clients("   ")
            assert len(results) == 0
    
    def test_search_clients_with_no_matches_returns_empty_list(self, app, client_manager):
        """Test that search with no matches returns empty list."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            
            results = client_manager.search_clients("nonexistent")
            assert len(results) == 0
    
    def test_search_clients_partial_match(self, app, client_manager):
        """Test that search supports partial matching."""
        with app.app_context():
            client_manager.create_client(name="John Doe", email="john@example.com")
            
            results = client_manager.search_clients("Jo")
            
            assert len(results) == 1
            assert results[0].name == "John Doe"
