"""
Script to create and populate the test PostgreSQL database.

Usage:
    python scripts/setup_test_db.py

Requirements:
    - PostgreSQL running locally or accessible
    - psycopg2 or asyncpg installed
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import asyncpg


# Default connection settings - override with environment variables
DB_HOST = os.getenv("TEST_DB_HOST", "localhost")
DB_PORT = int(os.getenv("TEST_DB_PORT", "5432"))
DB_USER = os.getenv("TEST_DB_USER", "postgres")
DB_PASSWORD = os.getenv("TEST_DB_PASSWORD", "postgres")
DB_NAME = os.getenv("TEST_DB_NAME", "edubuddy_test")


async def create_database():
    """Create the database if it doesn't exist."""
    print(f"Connecting to PostgreSQL at {DB_HOST}:{DB_PORT}...")

    # Connect to default postgres database to create our test database
    try:
        conn = await asyncpg.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database="postgres",
        )
    except Exception as e:
        print(f"Error connecting to PostgreSQL: {e}")
        print("\nMake sure PostgreSQL is running and credentials are correct.")
        print("You can set these environment variables:")
        print("  TEST_DB_HOST, TEST_DB_PORT, TEST_DB_USER, TEST_DB_PASSWORD, TEST_DB_NAME")
        sys.exit(1)

    try:
        # Check if database exists
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            DB_NAME
        )

        if exists:
            print(f"Database '{DB_NAME}' already exists. Dropping and recreating...")
            # Terminate existing connections
            await conn.execute(f"""
                SELECT pg_terminate_backend(pg_stat_activity.pid)
                FROM pg_stat_activity
                WHERE pg_stat_activity.datname = '{DB_NAME}'
                AND pid <> pg_backend_pid()
            """)
            await conn.execute(f"DROP DATABASE {DB_NAME}")

        print(f"Creating database '{DB_NAME}'...")
        await conn.execute(f"CREATE DATABASE {DB_NAME}")
        print(f"Database '{DB_NAME}' created successfully!")

    finally:
        await conn.close()


async def run_sql_script():
    """Run the initialization SQL script."""
    print(f"\nConnecting to '{DB_NAME}' database...")

    conn = await asyncpg.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )

    try:
        # Read the SQL script
        script_path = Path(__file__).parent / "init_test_db.sql"
        print(f"Reading SQL script from {script_path}...")

        with open(script_path, "r") as f:
            sql_script = f.read()

        print("Executing SQL script...")
        await conn.execute(sql_script)

        # Print summary
        print("\n" + "="*50)
        print("Database populated successfully!")
        print("="*50)

        # Get counts
        tables = [
            ("departments", "Departments"),
            ("instructors", "Instructors"),
            ("students", "Students"),
            ("courses", "Courses"),
            ("enrollments", "Enrollments"),
            ("assignments", "Assignments"),
            ("grades", "Grades"),
        ]

        print("\nTable counts:")
        for table, label in tables:
            count = await conn.fetchval(f"SELECT COUNT(*) FROM {table}")
            print(f"  {label}: {count}")

        print("\n" + "="*50)
        print("Connection details for your .env file:")
        print("="*50)
        print(f"""
# Add a connection with these details in the app:
Host: {DB_HOST}
Port: {DB_PORT}
Database: {DB_NAME}
Username: {DB_USER}
Password: {DB_PASSWORD}
Dialect: postgresql
""")

    finally:
        await conn.close()


async def main():
    """Main entry point."""
    print("="*50)
    print("EduBuddy Test Database Setup")
    print("="*50 + "\n")

    await create_database()
    await run_sql_script()

    print("\nSetup complete! You can now:")
    print("1. Start the backend: cd backend && uvicorn app.main:app --reload")
    print("2. Create a user account via the API or frontend")
    print("3. Add a database connection with the details above")
    print("4. Start chatting with your database!")


if __name__ == "__main__":
    asyncio.run(main())
