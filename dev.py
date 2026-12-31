"""Run both local development servers in this terminal. Stop with Ctrl+C."""
import os
from pathlib import Path
from subprocess import Popen, run
import sys
from time import sleep
from urllib.parse import urlsplit

from dotenv import dotenv_values

root = Path(__file__).resolve().parent
backend = root / "backend"
frontend = root / "frontend"


def main():
    settings = dotenv_values(backend / ".env")
    database = urlsplit(os.getenv("DATABASE_URL") or settings.get("DATABASE_URL", ""))
    if (database.hostname not in ("localhost", "127.0.0.1") or database.port != 5434
            or database.path != "/vidyadron" or os.getenv("APP_ENV", settings.get("APP_ENV")) != "development"):
        sys.exit("This launcher only runs against the local Compose database. See README.md.")
    if not (frontend / "node_modules/next/dist/bin/next").is_file():
        sys.exit("Run npm ci inside frontend first.")
    if run(["docker", "info"], capture_output=True).returncode:
        run(["docker", "desktop", "start"], check=True)
    run(["docker", "compose", "up", "-d", "--wait"], cwd=root, check=True)
    run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, check=True,
        env={**os.environ, "DATABASE_URL": database.geturl()})
    servers = []
    try:
        servers.append(Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000",
                              "--env-file", ".env"], cwd=backend))
        servers.append(Popen(["node", "node_modules/next/dist/bin/next", "dev",
                              "--hostname", "localhost", "--port", "3000"], cwd=frontend))
        while all(server.poll() is None for server in servers):
            sleep(1)
        sys.exit("A server stopped. Check the output above and local ports 3000 and 8000.")
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            if server.poll() is None:
                server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
