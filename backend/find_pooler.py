"""Find the correct Supabase pooler region for this project."""
import asyncio
import asyncpg

REGIONS = [
    "aws-0-ap-southeast-1",
    "aws-0-ap-south-1",
    "aws-0-us-east-1",
    "aws-0-us-west-1",
    "aws-0-eu-west-1",
    "aws-0-eu-central-1",
    "aws-0-ap-northeast-1",
    "aws-0-sa-east-1",
    "aws-0-ca-central-1",
    "aws-0-ap-southeast-2",
    "aws-0-us-east-2",
    "aws-0-us-west-2",
    "aws-0-eu-west-2",
    "aws-0-eu-west-3",
]

async def try_region(region):
    host = f"{region}.pooler.supabase.com"
    user = "postgres.iitzwsblkntwtcflqcap"
    try:
        conn = await asyncpg.connect(
            host=host, port=5432, user=user,
            password="j/6#9adwdP9Et3+",
            database="postgres", ssl="require", timeout=10,
        )
        db = await conn.fetchval("SELECT current_database()")
        await conn.close()
        print(f"  [OK] {region} -- CONNECTED! DB={db}")
        return region
    except Exception as e:
        ename = type(e).__name__
        msg = str(e)[:60]
        print(f"  [--] {region} -- {ename}: {msg}")
        return None

async def main():
    print("Scanning Supabase pooler regions...\n")
    tasks = [try_region(r) for r in REGIONS]
    results = await asyncio.gather(*tasks)
    winners = [r for r in results if r]
    if winners:
        print(f"\n  FOUND: {winners[0]}.pooler.supabase.com")
    else:
        print("\n  No working region found.")

asyncio.run(main())
