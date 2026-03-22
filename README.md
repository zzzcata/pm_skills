# Personal knowledge archive (Flask)

## Local prototype

1. **Neon** — Create a project/database. Copy the connection string (use `sslmode=require` if offered).

2. **Schema** — In Neon **SQL Editor**, paste and run the entire [`schema.sql`](schema.sql) file.  
   Or, if `psql` is on your `PATH`:  
   `python scripts/apply_schema.py`

3. **Environment** — Copy `.env.example` to `.env` and set `DATABASE_URL`.

4. **Install & run**

   ```bash
   pip install -r requirements.txt
   flask --app app run --debug
   ```

   Or: `set FLASK_APP=app` and `flask run` (Windows).

5. Open **http://127.0.0.1:5000**

`python-dotenv` loads `.env` automatically when the app starts.

## Deploy (optional)

See [`RENDER.md`](RENDER.md).
