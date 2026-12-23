import hashlib
from datetime import datetime, timezone

import boto3
import pytest
from botocore.stub import Stubber

from pckit import documents
from tests.conftest import CUSTOMER_ACCOUNT, ROLE_ARN
from went_live import db as dbm, evidence, intake

STACK_NAME = "wentlive-demo-a"
STACK_ID = "arn:aws:cloudformation:us-east-2:123456789012:stack/wentlive-demo-a/11111111-2222-3333-4444-555555555555"
WHEN = datetime(2026, 12, 22, 11, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def db(settings):
    return dbm.Db(settings.data_dir)


@pytest.fixture
def launch(db):
    launch_id = intake.notify(db, "O16579400", CUSTOMER_ACCOUNT, STACK_NAME, "us-east-2", "run-42")
    db.update(launch_id, live_utc=WHEN.isoformat())
    return launch_id


def cfn_with_answers(events=3):
    cfn = boto3.client("cloudformation", region_name="us-east-2", aws_access_key_id="fakekeyid0000",
                       aws_secret_access_key="fake-secret")
    stub = Stubber(cfn)
    stub.add_response("describe_stacks", {"Stacks": [{
        "StackId": STACK_ID, "StackName": STACK_NAME, "CreationTime": WHEN, "StackStatus": "CREATE_COMPLETE",
        "Parameters": [{"ParameterKey": "ReleaseVersion", "ParameterValue": "1.0.0"}]}]})
    stub.add_response("describe_stack_events", {"StackEvents": [
        {"StackId": STACK_ID, "EventId": f"e{i}", "StackName": STACK_NAME, "Timestamp": WHEN,
         "ResourceStatus": "CREATE_COMPLETE", "ResourceType": "AWS::SSM::Parameter",
         "ResourceProperties": "{\"Value\":\"secret-looking\"}"} for i in range(events)]})
    stub.add_response("describe_stack_resources", {"StackResources": [
        {"StackName": STACK_NAME, "LogicalResourceId": "ReleaseMarker", "ResourceType": "AWS::SSM::Parameter",
         "Timestamp": WHEN, "ResourceStatus": "CREATE_COMPLETE"}]})
    stub.activate()
    return cfn, stub


def make(settings, db, launch, tmp_path, name="Harbour Loom Foods (fictional)"):
    cfn, stub = cfn_with_answers()
    try:
        return evidence.build(settings, db, launch, ROLE_ARN, name, out_dir=tmp_path / "ev", cfn=cfn)
    finally:
        stub.deactivate()


def test_record_has_every_line(settings, db, launch, tmp_path):
    path = make(settings, db, launch, tmp_path)
    lines = path.read_text(encoding="utf-8").splitlines()
    text = "\n".join(lines)
    assert len(lines) < 20
    for needle in ("Harbour Loom Foods (fictional)", "O16579400", CUSTOMER_ACCOUNT, "2026-12-22 11:00:00",
                   STACK_NAME, "CREATE_COMPLETE", "1 (AWS::SSM::Parameter)", "run-42", "SHA-256"):
        assert needle in text, needle
    assert db.get(launch)["state"] == "evidence_ready"


def test_record_under_document_limit(settings, db, launch, tmp_path):
    path = make(settings, db, launch, tmp_path)
    assert path.stat().st_size < documents.DOCUMENT_LIMIT * documents.MB
    assert path.with_suffix(".json").stat().st_size < documents.DOCUMENT_LIMIT * documents.MB
    documents.check_file(path)  # the agent accepts this type and size


def test_record_hash_is_stable(settings, db, launch, tmp_path):
    first = make(settings, db, launch, tmp_path)
    sha_first = db.get(launch)["evidence_sha256"]
    second = make(settings, db, launch, tmp_path)
    assert db.get(launch)["evidence_sha256"] == sha_first
    assert sha_first == hashlib.sha256(first.with_suffix(".json").read_bytes()).hexdigest()
    assert sha_first in second.read_text(encoding="utf-8")


def test_record_leaves_out_parameter_values_and_resource_properties(settings, db, launch, tmp_path):
    path = make(settings, db, launch, tmp_path)
    raw = path.with_suffix(".json").read_text(encoding="utf-8")
    assert "secret-looking" not in raw
    assert "1.0.0" not in raw
    assert "ReleaseVersion" in raw
    assert "ResponseMetadata" not in raw


def test_only_the_last_20_events_are_kept(settings, db, launch, tmp_path):
    cfn, stub = cfn_with_answers(events=30)
    evidence.build(settings, db, launch, ROLE_ARN, "Harbour Loom Foods (fictional)", out_dir=tmp_path / "ev", cfn=cfn)
    import json
    raw = json.loads((tmp_path / "ev" / f"launch-{launch}.json").read_text(encoding="utf-8"))
    assert len(raw["events"]) == 20


def test_no_record_before_the_stack_is_live(settings, db, tmp_path):
    other = intake.notify(db, "O16579401", CUSTOMER_ACCOUNT, "wentlive-demo-b", "us-east-2", "run-1")
    with pytest.raises(ValueError, match="not live"):
        evidence.build(settings, db, other, ROLE_ARN, "x", out_dir=tmp_path)
