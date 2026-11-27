"""A mistaken environment URL must not permit destructive integration tests."""
import os
from pathlib import Path
import subprocess
import sys


def test_postgres_tests_refuse_non_test_database_before_connecting():
    environment = dict(os.environ, RETAILPULSE_DATABASE_URL='postgresql://invalid@127.0.0.1:1/retailpulse?connect_timeout=1')
    result = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--tb=short',
        'tests/test_warehouse.py::test_real_postgres_repeat_load_and_sql'],
        cwd=Path(__file__).resolve().parents[1], env=environment,
        text=True, capture_output=True, timeout=30)
    assert result.returncode != 0
    assert 'Refusing destructive PostgreSQL tests' in result.stdout + result.stderr
    assert 'connection refused' not in (result.stdout + result.stderr).lower()
