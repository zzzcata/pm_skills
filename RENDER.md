# Deploy on Render (Python Web Service)

1. Push this repo to GitHub (or connect Render to your Git host).

2. In [Render Dashboard](https://dashboard.render.com): **New** → **Web Service** → connect the repo.

3. Settings:
   - **Runtime**: Python
   - **Build command**: `pip install -r requirements.txt`
   - **Start command**: `gunicorn app:app` (or use the included `Procfile` if Render detects it)

4. **Environment** → add:
   - `DATABASE_URL` — paste your Neon connection string (include `?sslmode=require` if Neon shows it).

   The app loads `.env` locally via `python-dotenv`; on Render, set `DATABASE_URL` in the dashboard (no `.env` file).

5. **Before first deploy**: run `schema.sql` in the Neon SQL editor so tables and seeds exist.

6. Deploy. Open the Render URL; you should see the home page.

Optional: set `FLASK_DEBUG=0` in production (default is unset).
