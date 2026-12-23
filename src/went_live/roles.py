"""Work as a customer's deploy role, for a short time. Read only use of the customer's stack."""
from __future__ import annotations

import uuid

import boto3

from pckit import aws
from pckit.config import Settings


def assume(settings: Settings, role_arn: str, sts=None) -> boto3.Session:
    """A session that holds the role's temporary key."""
    sts = sts if sts is not None else aws.client(settings, "sts")
    reply = sts.assume_role(RoleArn=role_arn, RoleSessionName="wentlive-" + uuid.uuid4().hex[:8], DurationSeconds=3600)
    creds = reply["Credentials"]
    return boto3.Session(aws_access_key_id=creds["AccessKeyId"], aws_secret_access_key=creds["SecretAccessKey"],
                         aws_session_token=creds["SessionToken"])


def cloudformation(settings: Settings, role_arn: str, region: str, sts=None):
    """A CloudFormation client that works as the role."""
    return aws.client(settings, "cloudformation", region=region, session=assume(settings, role_arn, sts=sts))
