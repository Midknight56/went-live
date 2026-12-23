from pathlib import Path

import boto3
import pytest
import yaml
from botocore.stub import ANY, Stubber

from went_live import demo_deploy

STACK_ID = "arn:aws:cloudformation:us-east-2:123456789012:stack/wentlive-a/11111111-2222-3333-4444-555555555555"
TEMPLATE = Path(__file__).resolve().parents[2] / "demo" / "customer-stack.yaml"


def cfn_client():
    return boto3.client("cloudformation", region_name="us-east-2", aws_access_key_id="fakekeyid0000",
                        aws_secret_access_key="fake-secret")


def missing(stub):
    stub.add_client_error("describe_stacks", "ValidationError", "Stack with id wentlive-a does not exist", 400,
                          expected_params={"StackName": "wentlive-a"})


def present(stub, status="CREATE_COMPLETE"):
    stub.add_response("describe_stacks", {"Stacks": [{"StackId": STACK_ID, "StackName": "wentlive-a",
                                                      "CreationTime": __import__("datetime").datetime(2026, 12, 22),
                                                      "StackStatus": status}]}, {"StackName": "wentlive-a"})


def test_the_stack_file_is_the_one_written_for_the_demo():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "!Sub \"/wentlive/${AWS::StackName}/release\"" in text
    assert text.count("AWS::SSM::Parameter") == 1
    assert "ReleaseVersion" in text


def test_role_arn_uses_the_account_given():
    assert demo_deploy.role_arn("123456789012") == "arn:aws:iam::123456789012:role/WentLiveDemoDeployer"
    with pytest.raises(ValueError, match="12 digits"):
        demo_deploy.role_arn("1234")


def test_stack_names_stay_in_the_wentlive_prefix():
    assert demo_deploy.stack_name("A") == "wentlive-a"
    assert demo_deploy.stack_name("b") == "wentlive-b"
    with pytest.raises(ValueError, match="A or B"):
        demo_deploy.stack_name("C")


def test_deploy_creates_the_stack_when_it_is_missing(settings):
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        missing(stub)
        stub.add_response("create_stack", {"StackId": STACK_ID},
                          {"StackName": "wentlive-a", "TemplateBody": ANY,
                           "Parameters": [{"ParameterKey": "ReleaseVersion", "ParameterValue": "1.0.0"}]})
        present(stub)
        result = demo_deploy.deploy(settings, "A", "1.0.0", "123456789012", cfn=cfn)
    assert result["action"] == "create" and result["stack_id"] == STACK_ID and result["region"] == "us-east-2"


def test_deploy_updates_the_stack_when_it_exists(settings):
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        present(stub)
        stub.add_response("update_stack", {"StackId": STACK_ID},
                          {"StackName": "wentlive-a", "TemplateBody": ANY,
                           "Parameters": [{"ParameterKey": "ReleaseVersion", "ParameterValue": "1.1.0"}]})
        present(stub, "UPDATE_COMPLETE")
        result = demo_deploy.deploy(settings, "A", "1.1.0", "123456789012", cfn=cfn)
    assert result["action"] == "update"


def test_an_update_with_no_changes_is_not_an_error(settings):
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        present(stub)
        stub.add_client_error("update_stack", "ValidationError", "No updates are to be performed.", 400)
        present(stub)
        result = demo_deploy.deploy(settings, "A", "1.0.0", "123456789012", cfn=cfn)
    assert result["action"] == "none"


def test_a_version_with_odd_characters_is_refused(settings):
    with pytest.raises(ValueError, match="version"):
        demo_deploy.deploy(settings, "A", "1.0.0; drop", "123456789012", cfn=cfn_client())


def test_teardown_deletes_the_demo_stack(settings):
    cfn = cfn_client()
    with Stubber(cfn) as stub:
        stub.add_response("delete_stack", {}, {"StackName": "wentlive-a"})
        demo_deploy.teardown(settings, "A", "123456789012", cfn=cfn)
        stub.assert_no_pending_responses()


def test_no_stack_name_or_parameter_path_holds_the_word_demo():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "demo" not in text.lower()
    assert demo_deploy.STACK_PREFIX == "wentlive-"
    assert "demo" not in demo_deploy.stack_name("A")


def test_the_role_notes_name_the_wider_pattern():
    notes = (Path(__file__).resolve().parents[2] / "demo" / "roles.md").read_text(encoding="utf-8")
    assert "stack/wentlive-*/*" in notes and "parameter/wentlive/*" in notes
    assert "parameter/wentlive-demo/*" in notes   # the old path stays allowed, it is named as still fitting


def test_the_picture_tool_does_not_crop_the_stack_name():
    """The real stack is named wentlive-a. Its name is shown whole, so the crop guard must not look for it."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import live_shots
    assert not any(w.startswith("wentlive") for w in live_shots.BANNED)
    source = (Path(__file__).resolve().parents[2] / "tools" / "live_shots.py").read_text(encoding="utf-8")
    assert "wentlive-demo" not in source
    assert "demo_deploy.stack_name(" in source
