from datetime import datetime, timedelta, timezone

import pytest

from pckit import clock, config

START = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)

# Made up numbers only. These are not real accounts.
CUSTOMER_ACCOUNT = "123456789012"
OTHER_ACCOUNT = "210987654321"
ROLE_ARN = "arn:aws:iam::123456789012:role/WentLiveDemoDeployer"


class Now:
    """A clock the test moves by hand."""

    def __init__(self, start=START):
        self.t = start

    def __call__(self):
        return self.t

    def advance(self, **kw):
        self.t = self.t + timedelta(**kw)


@pytest.fixture
def now():
    fixed = Now()
    clock.set_clock(fixed)
    yield fixed
    clock.reset_clock()


@pytest.fixture
def settings(tmp_path):
    return config.Settings(key_file=None, profile=None, data_dir=tmp_path / "data", source_product="Went Live")
