import pytest
from botocore.stub import Stubber
import boto3

from tests.conftest import CUSTOMER_ACCOUNT, ROLE_ARN
from went_live import db as dbm, intake, roles

STACK = "arn:aws:cloudformation:us-east-2:123456789012:stack/wentlive-demo-a/11111111-2222-3333-4444-555555555555"


@pytest.fixture
def db(settings):
    return dbm.Db(settings.data_dir)


def notify(db, **over):
    args = dict(opportunity_id="O16579400", customer_account=CUSTOMER_ACCOUNT, stack_id=STACK,
                region="us-east-2", run_id="run-42")
    args.update(over)
    return intake.notify(db, **args)


def cfn_client():
    return boto3.client("cloudformation", region_name="us-east-2", aws_access_key_id="fakekeyid0000",
                        aws_secret_access_key="fake-secret")


def describe(status, stamp="2026-12-22T11:00:00Z", **extra):
    from datetime import datetime, timezone
    when = datetime(2026, 12, 22, 11, 0, 0, tzinfo=timezone.utc)
    stack = {"StackId": STACK, "StackName": "wentlive-demo-a", "CreationTime": when, "StackStatus": status}
    stack.update(extra)
    return {"Stacks": [stack]}


def test_notify_checks_ids(db):
    with pytest.raises(ValueError, match="opportunity"):
        notify(db, opportunity_id="X123")
    with pytest.raises(ValueError, match="opportunity"):
        notify(db, opportunity_id="O" + "1" * 20)
    with pytest.raises(ValueError, match="account"):
        notify(db, customer_account="1234")
    with pytest.raises(ValueError, match="stack"):
        notify(db, stack_id="")
    assert db.list() == []


def test_notify_stores_a_noticed_launch(db, now):
    launch_id = notify(db)
    row = db.get(launch_id)
    assert row["state"] == "noticed"
    assert row["opportunity_id"] == "O16579400"
    assert row["noticed_utc"] == now().isoformat()


def test_notify_same_stack_is_one_launch(db):
    first = notify(db)
    second = notify(db, run_id="run-43")
    assert first == second
    assert len(db.list()) == 1
    assert db.get(first)["run_id"] == "run-42"


def test_watch_complete_stack_sets_live_time(settings, db):
    launch_id = notify(db)
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        stub.add_response("describe_stacks", describe("CREATE_IN_PROGRESS"))
        stub.add_response("describe_stacks", describe("CREATE_COMPLETE"))
        sleeps = []
        state = intake.watch_stack(settings, db, launch_id, ROLE_ARN, poll_seconds=15, cfn=cfn, sleep=sleeps.append)
    assert state == "noticed"
    row = db.get(launch_id)
    assert row["live_utc"] == "2026-12-22T11:00:00+00:00"
    assert sleeps == [15]


def test_watch_update_complete_is_live(settings, db):
    launch_id = notify(db)
    cfn = cfn_client()
    from datetime import datetime, timezone
    updated = datetime(2026, 12, 22, 11, 30, 0, tzinfo=timezone.utc)
    with Stubber(cfn) as stub:
        stub.add_response("describe_stacks", describe("UPDATE_COMPLETE", LastUpdatedTime=updated))
        intake.watch_stack(settings, db, launch_id, ROLE_ARN, cfn=cfn, sleep=lambda s: None)
    assert db.get(launch_id)["live_utc"] == "2026-12-22T11:30:00+00:00"


def test_watch_failed_stack_is_not_live(settings, db):
    launch_id = notify(db)
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        stub.add_response("describe_stacks", describe("ROLLBACK_COMPLETE", StackStatusReason="A resource failed."))
        intake.watch_stack(settings, db, launch_id, ROLE_ARN, cfn=cfn, sleep=lambda s: None)
    row = db.get(launch_id)
    assert row["state"] == "not_live"
    assert row["live_utc"] is None
    assert "ROLLBACK_COMPLETE" in row["note"]
    assert "A resource failed." in row["note"]


def test_watch_gives_up_after_max_seconds(settings, db):
    launch_id = notify(db)
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        for _ in range(5):
            stub.add_response("describe_stacks", describe("CREATE_IN_PROGRESS"))
        intake.watch_stack(settings, db, launch_id, ROLE_ARN, poll_seconds=10, max_seconds=30, cfn=cfn, sleep=lambda s: None)
    row = db.get(launch_id)
    assert row["state"] == "not_live"
    assert "30 seconds" in row["note"]


def test_assume_asks_for_the_given_role(settings):
    sts = boto3.client("sts", region_name="us-east-1", aws_access_key_id="fakekeyid0000",
                       aws_secret_access_key="fake-secret")
    from datetime import datetime, timezone
    with Stubber(sts) as stub:
        stub.add_response("assume_role", {"Credentials": {"AccessKeyId": "fakesessionkeyid0000", "SecretAccessKey": "s",
                                                           "SessionToken": "t", "Expiration": datetime(2027, 1, 1, tzinfo=timezone.utc)}},
                          {"RoleArn": ROLE_ARN, "RoleSessionName": stub_any(), "DurationSeconds": 3600})
        session = roles.assume(settings, ROLE_ARN, sts=sts)
    assert session.get_credentials().access_key == "fakesessionkeyid0000"


def stub_any():
    from botocore.stub import ANY
    return ANY


def test_watch_again_after_a_failed_deploy_makes_it_live(settings, db):
    launch_id = notify(db)
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        stub.add_response("describe_stacks", describe("UPDATE_ROLLBACK_COMPLETE"))
        intake.watch_stack(settings, db, launch_id, ROLE_ARN, cfn=cfn, sleep=lambda s: None)
        stub.add_response("describe_stacks", describe("UPDATE_COMPLETE"))
        intake.watch_stack(settings, db, launch_id, ROLE_ARN, cfn=cfn, sleep=lambda s: None)
    row = db.get(launch_id)
    assert row["state"] == "noticed" and row["live_utc"] and row["note"] is None
