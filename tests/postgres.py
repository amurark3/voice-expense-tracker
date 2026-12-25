"""A throwaway Postgres for the tests. It listens only on a socket in its own temporary folder."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import psycopg

HOMEBREW = Path("/opt/homebrew/bin")


def _tool(name):
    here = HOMEBREW / name
    return str(here) if here.exists() else shutil.which(name)


INSTALLED = bool(_tool("initdb") and _tool("pg_ctl"))


class Server:
    def __init__(self):
        # Directly in /tmp, because the path of a socket has to be short.
        self.folder = tempfile.mkdtemp(prefix="pg-", dir="/tmp")
        self.data = f"{self.folder}/data"
        self.url = f"postgresql://postgres@/postgres?host={self.folder}"
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith("PG")}, "LC_ALL": "C"}
        self._run("initdb", "-U", "postgres", "-A", "trust", "-E", "UTF8", "--no-sync")
        self.start()
        self.run("CREATE ROLE anon LOGIN; CREATE ROLE authenticated LOGIN")

    def _run(self, tool, *args):
        subprocess.run([_tool(tool), "-D", self.data, *args], env=self.env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)

    def start(self):
        options = f"-c listen_addresses='' -c unix_socket_directories={self.folder} -c fsync=off"
        self._run("pg_ctl", "-w", "-o", options, "-l", f"{self.folder}/log", "start")

    def stop(self):
        self._run("pg_ctl", "-w", "-m", "immediate", "stop")

    def remove(self):
        try:
            self.stop()
        finally:
            shutil.rmtree(self.folder)

    def run(self, sql, user="postgres"):
        """Like another program would, with its own connection."""
        with psycopg.connect(self.url, user=user, autocommit=True) as db:
            result = db.execute(sql)
            return result.fetchall() if result.description else None

    def cut_connections(self):
        self.run("SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity"
                 " WHERE pid<>pg_backend_pid() AND backend_type='client backend'")
