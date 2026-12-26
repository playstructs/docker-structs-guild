"""Render the shipped Compose files without local overrides or running services."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / ".env.example"


class PostgresPortsTest(unittest.TestCase):
    def check_config(self, filename, env_file, value, host, port):
        env = {"PATH": os.environ["PATH"], "HOME": str(Path.home())}
        if value is not None:
            env["DIRECT_POSTGRES_PORT"] = value
        result = subprocess.run(
            ["docker", "compose", "-p", "guild-port-test", "-f", filename,
             "--env-file", str(env_file), "config", "--format", "json"],
            cwd=ROOT, env=env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        ports = services["structs-pg"]["ports"]
        self.assertEqual(len(ports), 1)
        self.assertEqual(ports[0]["target"], 5432)
        self.assertEqual(ports[0].get("host_ip"), host)
        self.assertEqual(ports[0].get("published"), port)
        self.assertIn("@structs-pg:5432/", services["structs-webapp"]["environment"]["DATABASE_URL"])

    def test_host_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            unset = Path(directory) / "test.env"
            unset.write_text("".join(
                line for line in EXAMPLE.read_text().splitlines(keepends=True)
                if not line.startswith("DIRECT_POSTGRES_PORT=")
            ))
            for filename, fallback in (("compose.yaml", "5432"), ("compose-discord.yaml", None)):
                with self.subTest(compose=filename, template=True):
                    self.check_config(filename, EXAMPLE, None, "127.0.0.1", "5432")
                for value, host, port in (
                    (None, "127.0.0.1", fallback),
                    ("", "127.0.0.1", fallback),
                    ("5432", None, "5432"),
                    ("15432", None, "15432"),
                    ("127.0.0.1:55432", "127.0.0.1", "55432"),
                    ("192.0.2.1:15432", "192.0.2.1", "15432"),
                    ("[::1]:15432", "::1", "15432"),
                ):
                    with self.subTest(compose=filename, value=value):
                        self.check_config(filename, unset, value, host, port)


if __name__ == "__main__":
    unittest.main()
