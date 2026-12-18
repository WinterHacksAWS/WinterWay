"""Local stand-ins for the S3 bucket and DynamoDB table, using moto. Never touches real AWS.

`moto.mock_aws` intercepts every boto3 call in the block. Fake credentials are
set as well, so even a mistake could not use real ones.
"""

import contextlib
import os

import pytest

boto3 = pytest.importorskip("boto3", reason="install the dev extra to test the AWS adapters")
moto = pytest.importorskip("moto", reason="install the dev extra to test the AWS adapters")

REGION = "ap-southeast-2"
BUCKET = "winterway-test-bucket"
TABLE = "WinterWayMetaTest"
FAKE_ENV = {
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "AWS_DEFAULT_REGION": REGION,
    "AWS_REGION": REGION,
}


@contextlib.contextmanager
def aws(monkeypatch):
    """A moto-backed bucket and table, with the same names the Lambdas read from the environment."""
    for name, value in FAKE_ENV.items():
        monkeypatch.setenv(name, value)
    for name in ("AWS_PROFILE", "AWS_CONFIG_FILE", "AWS_SHARED_CREDENTIALS_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", os.devnull)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", os.devnull)
    monkeypatch.setenv("WW_BUCKET", BUCKET)
    monkeypatch.setenv("WW_TABLE", TABLE)
    with moto.mock_aws():
        s3 = boto3.client("s3", region_name=REGION)
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        dynamodb = boto3.client("dynamodb", region_name=REGION)
        dynamodb.create_table(
            TableName=TABLE, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        )
        yield s3, dynamodb
