"""Database initialization script.

This script creates all database tables and can optionally seed with sample data.
Run with: python init_db.py
"""
import sys
from app import create_app, db


def init_database(drop_existing=False):
    """Initialize the database.
    
    Args:
        drop_existing: If True, drop all existing tables before creating new ones
    """
    app = create_app()
    
    with app.app_context():
        if drop_existing:
            print("Dropping existing tables...")
            db.drop_all()
        
        print("Creating database tables...")
        db.create_all()
        print("Database tables created successfully!")
        
        # Verify tables were created
        inspector = db.inspect(db.engine)
        tables = inspector.get_table_names()
        print(f"\nCreated tables: {', '.join(tables) if tables else 'None'}")


def seed_database():
    """Seed the database with sample data (optional)."""
    app = create_app()
    
    with app.app_context():
        print("Seeding database with sample data...")
        # Sample data will be added in later tasks when models are implemented
        print("Seeding complete!")


if __name__ == '__main__':
    # Check command line arguments
    drop = '--drop' in sys.argv
    seed = '--seed' in sys.argv
    
    if drop:
        response = input("This will drop all existing tables. Are you sure? (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted.")
            sys.exit(0)
    
    init_database(drop_existing=drop)
    
    if seed:
        seed_database()
