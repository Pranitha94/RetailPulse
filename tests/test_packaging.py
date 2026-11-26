"""Installed-layout and local deployment contracts; never print credentials."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_ci_database_service_password_matches_test_url():
    import re
    from urllib.parse import urlsplit

    text = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    password = re.search(r'^\s*POSTGRES_PASSWORD:\s*([^\r\n]+)', text, re.MULTILINE)
    url = re.search(r'^\s*RETAILPULSE_DATABASE_URL:\s*([^\r\n]+)', text, re.MULTILINE)
    assert password is not None and url is not None, 'CI must explicitly configure its isolated service and client'
    matches = urlsplit(url.group(1).strip().strip('\"\'')).password == password.group(1).strip().strip('\"\'')
    assert matches, 'CI database service and test URL must agree (values intentionally not printed)'


def test_compose_database_url_uses_same_password_interpolation():
    import re

    text = (ROOT / 'compose.yaml').read_text(encoding='utf-8')
    service = re.search(r'^\s*POSTGRES_PASSWORD:\s*([^\r\n]+)', text, re.MULTILINE)
    url = re.search(r'^\s*RETAILPULSE_DATABASE_URL:\s*([^\r\n]+)', text, re.MULTILINE)
    assert service is not None and url is not None, 'Compose must configure its database and app'
    interpolation = '${RETAILPULSE_DB_PASSWORD:-local-development-only}'
    matches = service.group(1).strip().strip('\"\'') == interpolation and interpolation in url.group(1)
    assert matches, 'Compose service and app must share password interpolation (values intentionally not printed)'


def test_installed_layout_bootstraps_compose_sample_exactly_once(monkeypatch, tmp_path):
    from retailpulse import cli

    installed = tmp_path / "venv/lib/site-packages/retailpulse/dashboard.py"
    installed.parent.mkdir(parents=True)
    installed.write_text((ROOT / "src/retailpulse/dashboard.py").read_text(encoding="utf-8"), encoding="utf-8")
    project = tmp_path / "app"
    project.mkdir()
    monkeypatch.chdir(project)
    monkeypatch.delenv("RETAILPULSE_PROJECT_ROOT", raising=False)
    sample = project / "data/processed/sample"
    monkeypatch.setenv("RETAILPULSE_DATA_DIR", str(sample))
    calls = []
    original = cli.run_pipeline

    def counted(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(cli, "run_pipeline", counted)
    app = AppTest.from_string(f"import runpy\nrunpy.run_path({str(installed)!r})['main']()", default_timeout=60).run()
    assert not app.exception
    assert sample.joinpath("transactions.parquet").exists()
    assert any("SYNTHETIC SAMPLE" in caption.value for caption in app.caption)
    assert len(calls) == 1
    app.run()
    assert not app.exception
    assert len(calls) == 1
    assert calls[0] == ("sample", sample, project / "reports/sample")
    assert not (tmp_path / "venv/lib/site-packages/data").exists()
