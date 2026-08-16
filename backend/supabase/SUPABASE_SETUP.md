# Supabase Setup for Nizam-e-Qanoon

## Step 1: Create Supabase Project

1. Go to https://supabase.com and create a free account
2. Click "New Project"
3. Name it: `nizam-e-qanoon`
4. Set a strong database password (save it!)
5. Choose region: Southeast Asia (Singapore) for lowest latency from Pakistan

## Step 2: Run the Schema

1. In Supabase dashboard, go to **SQL Editor**
2. Click "New query"
3. Paste the entire contents of `schema.sql`
4. Click "Run"

## Step 3: Get Your Connection Strings

From Supabase dashboard → Settings → Database:

- **Direct URL** (for SQLAlchemy async):
  ```
  postgresql+asyncpg://postgres:[PASSWORD]@db.[PROJECT_REF].supabase.co:5432/postgres
  ```

- **Supabase URL** (for REST API):
  ```
  https://[PROJECT_REF].supabase.co
  ```

- **Anon Key**: Found in Settings → API

## Step 4: Update .env File

```env
DATABASE_URL=postgresql+asyncpg://postgres:[PASSWORD]@db.[PROJECT_REF].supabase.co:5432/postgres
SUPABASE_URL=https://[PROJECT_REF].supabase.co
SUPABASE_ANON_KEY=[YOUR_ANON_KEY]
```

## Step 5: Run Database Seeding

```bash
cd backend
python -m app.db.seed
```

This will populate:
- 8 procedural guides (FIR, habeas corpus, divorce, property, etc.)
- 4 document templates (rental agreement, affidavit, POA, nikah deed)

## Step 6: Trigger Data Ingestion

After starting the backend:
```bash
# Scrape Pakistan Code statutes
curl -X POST http://localhost:8000/api/v1/admin/scrape/pakistan-code \
  -H "Authorization: Bearer [ADMIN_TOKEN]"

# Index all statutes
curl -X POST http://localhost:8000/api/v1/admin/index/statutes \
  -H "Authorization: Bearer [ADMIN_TOKEN]"
```
