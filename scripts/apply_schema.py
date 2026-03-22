"""
Apply schema.sql using psql (PostgreSQL client) if installed.
Otherwise prints instructions to paste schema.sql into Neon SQL editor.

Usage (from repo root): python scripts/apply_schema.py
"""
import os
import shutil
import subprocess
import sys

from dotenv import load_dotenv

load_dotenv()

def main():
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        sys.exit(1)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "schema.sql")
    if not os.path.isfile(path):
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)

    psql = shutil.which("psql")
    if not psql:
        print(
            "psql not found on PATH. Open Neon → SQL Editor → paste the contents of schema.sql and run.\n"
            f"Or install PostgreSQL client tools and retry.\nFile: {path}",
            file=sys.stderr,
        )
        sys.exit(1)

    subprocess.run([psql, url, "-v", "ON_ERROR_STOP=1", "-f", path], check=True)
    print("schema.sql applied successfully.")

if __name__ == "__main__":
    main()
