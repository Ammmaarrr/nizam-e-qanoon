"""
Run this script to verify your PostgreSQL connection is working.

Usage:
    cd backend
    python test_connection.py
"""

import asyncio
import asyncpg
import sys


async def test_connection():
    print("=" * 55)
    print("  Nizam-e-Qanoon -- Database Connection Test")
    print("=" * 55)

    # Try local Docker PostgreSQL first, then Supabase pooler, then direct
    configs = [
        {
            "label": "Local Docker PostgreSQL",
            "host": "localhost",
            "port": 5432,
            "user": "postgres",
            "password": "nizam_local_dev",
            "ssl": False,
        },
        {
            "label": "Supabase Session Pooler (IPv4)",
            "host": "aws-0-ap-southeast-1.pooler.supabase.com",
            "port": 5432,
            "user": "postgres.iitzwsblkntwtcflqcap",
            "password": "j/6#9adwdP9Et3+",
            "ssl": True,
        },
        {
            "label": "Supabase Direct (IPv6)",
            "host": "db.iitzwsblkntwtcflqcap.supabase.co",
            "port": 5432,
            "user": "postgres",
            "password": "j/6#9adwdP9Et3+",
            "ssl": True,
        },
    ]
    database = "postgres"

    conn = None
    for cfg in configs:
        print(f"\n  Trying: {cfg['label']}")
        print(f"  Host     : {cfg['host']}")
        print(f"  Port     : {cfg['port']}")
        print(f"  User     : {cfg['user']}")
        print(f"  Database : {database}")
        print(f"  SSL      : {'required' if cfg['ssl'] else 'off'}\n")

        try:
            print("  Connecting...")
            ssl_mode = "require" if cfg["ssl"] else False
            conn = await asyncpg.connect(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
                database=database,
                ssl=ssl_mode,
                timeout=10,
            )
            print(f"  -> Connected via {cfg['label']}!")
            break
        except Exception as e:
            ename = type(e).__name__
            msg = str(e)[:80]
            print(f"  -> {cfg['label']} failed: {ename}: {msg}")
            continue

    if conn is None:
        print("\n  FAILED: Could not connect via any method.")
        print("     Make sure Docker is running:")
        print("     docker compose up -d postgres")
        sys.exit(1)

    try:
        # 1. Confirm connected database
        db_name = await conn.fetchval("SELECT current_database()")
        print(f"  -> Connected to database: {db_name}")

        # 2. List all tables created by schema.sql
        tables = await conn.fetch(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
        table_names = [t["tablename"] for t in tables]
        print(f"  -> Tables found ({len(table_names)}): {table_names}")

        expected = {
            "users", "statutes", "judgments",
            "statute_judgment_citations", "judgment_judgment_citations",
            "procedural_guides", "document_templates",
        }
        missing = expected - set(table_names)
        if missing:
            print(f"\n  WARNING: Missing tables: {missing}")
            print("    Tables will be created when backend starts (SQLAlchemy create_all)")
        else:
            print("  -> All required tables exist")

        # 3. Check citation_type_enum exists
        enum_check = await conn.fetchval(
            "SELECT 1 FROM pg_type WHERE typname = 'citation_type_enum'"
        )
        if enum_check:
            print("  -> citation_type_enum exists")
        else:
            print("  NOTE: citation_type_enum not found (will be created by schema)")

        await conn.close()

        print("\n" + "=" * 55)
        print("  CONNECTION SUCCESSFUL -- ready to start backend!")
        print("=" * 55)
        print("\n  Next step:")
        print("  cd backend")
        print("  uvicorn app.main:app --reload --port 8000\n")

    except asyncpg.InvalidPasswordError:
        print("\n  FAILED: Wrong password -- check DATABASE_URL in .env")
        sys.exit(1)
    except OSError as e:
        print(f"\n  FAILED: Cannot reach database: {e}")
        print("     Check your internet connection or Docker status.")
        sys.exit(1)
    except Exception as e:
        print(f"\n  FAILED: {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(test_connection())
