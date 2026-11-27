"""Exception-safe publication of dedicated local snapshot directories.

This is not a distributed transaction with PostgreSQL or a power-loss journal.
A small exclusive lease prevents cooperating writers publishing over each other.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid


DATA_FILES = {'transactions.parquet', 'quarantine.parquet', 'customers.parquet', 'cohorts.csv',
              'daily.csv', 'backtest.csv', 'future.csv', 'manifest.json'}
REPORT_FILES = {'metrics.json', 'provenance.json', 'BUSINESS_INSIGHTS.md'}
STAR_FILES = {f'{name}.csv' for name in ('fact_sales', 'dim_customer', 'dim_product', 'dim_country', 'dim_date')}
HASHED_FILES = ('transactions.parquet', 'daily.csv', 'backtest.csv', 'future.csv')


def artifact_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_destination(path: Path, reports: bool) -> None:
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError('Snapshot destination must be a real directory')
    if not path.exists():
        return
    allowed = REPORT_FILES if reports else DATA_FILES | {'powerbi'}
    for child in path.iterdir():
        if child.is_symlink() or child.name not in allowed:
            raise ValueError(f'Snapshot destination contains unrelated files: {child.name}; use a dedicated directory')
        if child.is_dir():
            if reports or child.name != 'powerbi' or any(
                p.is_symlink() or not p.is_file() or p.name not in STAR_FILES for p in child.iterdir()
            ):
                raise ValueError('Snapshot destination contains an unrelated directory')


@contextmanager
def _lease(target: Path):
    lock = target.parent / ('.' + target.name + '.retailpulse.lock')
    token = uuid.uuid4().hex
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise RuntimeError(f'Snapshot writer lease exists: {lock.name}; verify its recorded process before removing a stale lease') from error
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump({'pid': os.getpid(), 'token': token}, stream)
        yield
    finally:
        if lock.exists() and json.loads(lock.read_text(encoding='utf-8')).get('token') == token:
            lock.unlink()


def _promote(pairs: list[tuple[Path, Path]]) -> None:
    backups: list[tuple[Path, Path]] = []
    promoted: list[Path] = []
    try:
        for stage, target in pairs:
            if target.exists():
                backup = target.parent / ('.' + target.name + '.backup-' + uuid.uuid4().hex)
                os.replace(target, backup)
                backups.append((backup, target))
            os.replace(stage, target)
            promoted.append(target)
    except BaseException:
        for target in reversed(promoted):
            shutil.rmtree(target)
        for backup, target in reversed(backups):
            os.replace(backup, target)
        raise
    else:
        for backup, _ in backups:
            shutil.rmtree(backup)


@contextmanager
def staged_snapshot(output: Path, reports: Path):
    if output == reports or output in reports.parents or reports in output.parents:
        raise ValueError('Output and report directories must be separate and non-overlapping')
    _validate_destination(output, False)
    _validate_destination(reports, True)
    output.parent.mkdir(parents=True, exist_ok=True)
    reports.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        for target in sorted((output, reports)):
            stack.enter_context(_lease(target))
        # Revalidate after obtaining the leases to avoid a check/write race.
        _validate_destination(output, False)
        _validate_destination(reports, True)
        stage_output = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='.' + output.name + '.stage-', dir=output.parent)))
        stage_reports = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='.' + reports.name + '.stage-', dir=reports.parent)))
        yield stage_output, stage_reports
        _promote([(stage_output, output), (stage_reports, reports)])
