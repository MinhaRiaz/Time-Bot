"""Copy Flask assets to Vercel's public directory before committing changes."""
from pathlib import Path
from shutil import copytree

ROOT = Path(__file__).resolve().parents[1]
copytree(ROOT / "app" / "static", ROOT / "public" / "static", dirs_exist_ok=True)
print("Synced app/static to public/static.")
