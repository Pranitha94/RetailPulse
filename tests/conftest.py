"""Destructive database acceptance is allowed only on the named test database."""
import os
from urllib.parse import urlsplit
import pytest


@pytest.fixture(autouse=True)
def guard_postgres_test_database(request):
    if request.node.get_closest_marker('postgres'):
        url = os.getenv('RETAILPULSE_DATABASE_URL')
        if url and urlsplit(url).path != '/retailpulse_test':
            pytest.fail('Refusing destructive PostgreSQL tests: use a dedicated retailpulse_test database')
