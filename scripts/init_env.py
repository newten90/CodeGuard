"""Buat konfigurasi lokal dengan kredensial acak pada penggunaan pertama."""

from pathlib import Path
from secrets import token_urlsafe

root = Path(__file__).resolve().parents[1]
config = (
    (root / ".env.example")
    .read_text(encoding="utf-8")
    .replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={token_urlsafe(32)}\n")
    .replace("JWT_SECRET=\n", f"JWT_SECRET={token_urlsafe(48)}\n")
)
try:
    with (root / ".env").open("x", encoding="utf-8") as output:
        output.write(config)
    print("Konfigurasi lokal dibuat di .env")
except FileExistsError:
    env_file = root / ".env"
    if not any(
        line.startswith("JWT_SECRET=")
        for line in env_file.read_text(encoding="utf-8").splitlines()
    ):
        with env_file.open("a", encoding="utf-8") as output:
            output.write(f"\nJWT_SECRET={token_urlsafe(48)}\n")
    print("Konfigurasi lokal tersedia di .env")
