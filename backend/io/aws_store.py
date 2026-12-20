"""The AWS IngestionStore: S3 for immutable snapshot objects, DynamoDB for the pointer and status.

Implements backend/io/store.py's `IngestionStore` exactly, so `backend.jobs.ingest.ingest`
runs unchanged against AWS. The layout and item shapes are those in
docs/AWS_INGESTION_HANDOFF.md §6 and §7.

boto3 is imported only when a client is created, not at module import, so the
package, its checks and the local tests do not depend on it. The Lambda Python
runtime provides boto3.

No AWS error text, request ID or credential ever leaves this module: every
failure becomes a `StoreError` with a short fixed code (see `_CODES` below), and
the original exception is dropped (`from None`) so it cannot reach a log.
"""

import os
import re
from collections.abc import Mapping
from dataclasses import MISSING

from .store import AttemptStatus, ObjectConflict, Pointer, StoreError

POINTER_KEY = "LIVE#POINTER"
ATTEMPT_KEY = "LIVE#ATTEMPT"
AREA_ID = re.compile(r"[a-z][a-z0-9-]{1,30}")


def area_keys(area_id: str) -> tuple[str, str]:
    """An area forecast's pointer and attempt items (E6): kept apart from the five-point forecast's."""
    return f"AREA#{area_id}#POINTER", f"AREA#{area_id}#ATTEMPT"

MAX_OBJECT_BYTES = 5 * 1024 * 1024  # A forecast payload is about 25 KB; anything near this is wrong.
_NOT_FOUND = {"NoSuchKey", "404", "NotFound"}
_POINTER_FIELDS = tuple(Pointer.__dataclass_fields__)
_ATTEMPT_FIELDS = tuple(AttemptStatus.__dataclass_fields__)

# Codes a caller may see. They are recorded as the attempt's error_code and logged.
S3_ERROR = "S3_ERROR"
DYNAMODB_ERROR = "DYNAMODB_ERROR"
AWS_UNAVAILABLE = "AWS_UNAVAILABLE"  # Network, timeout or missing credentials before AWS answered.
POINTER_CORRUPT = "POINTER_CORRUPT"
STATUS_CORRUPT = "STATUS_CORRUPT"
OBJECT_TOO_LARGE = "OBJECT_TOO_LARGE"


def _client_config():
    """Bounded SDK retries and timeouts, so one call cannot use up the Lambda's time."""
    from botocore.config import Config

    return Config(retries={"total_max_attempts": 3, "mode": "standard"}, connect_timeout=5, read_timeout=10)


class S3DynamoStore:
    """IngestionStore backed by one private S3 bucket and one DynamoDB table.

    `s3` and `dynamodb` are low-level boto3 clients. They are created on first
    use when not given; tests pass moto-backed clients.
    """

    def __init__(
        self, bucket: str, table: str, *, s3=None, dynamodb=None, region: str | None = None,
        pointer_key: str = POINTER_KEY, attempt_key: str = ATTEMPT_KEY,
    ):
        if not bucket or not table:
            raise ValueError("a bucket and a table are required")
        self.bucket, self.table, self._region = bucket, table, region
        self._s3, self._dynamodb = s3, dynamodb
        self.pointer_key, self.attempt_key = pointer_key, attempt_key

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] = os.environ) -> "S3DynamoStore":
        """WW_BUCKET and WW_TABLE, as the SAM template will set them (Task 4)."""
        try:
            return cls(environ["WW_BUCKET"], environ["WW_TABLE"])
        except KeyError as missing:
            raise ValueError(f"environment variable {missing.args[0]} is not set") from None

    @classmethod
    def for_area(cls, area_id: str, environ: Mapping[str, str] = os.environ) -> "S3DynamoStore":
        """The same bucket and table, with an area's own two items (E6, AP-14). Its objects go under areas/."""
        if not AREA_ID.fullmatch(area_id):
            raise ValueError("not an area ID")
        store = cls.from_environment(environ)
        store.pointer_key, store.attempt_key = area_keys(area_id)
        return store

    # --- Clients ------------------------------------------------------------------

    @property
    def s3(self):
        if self._s3 is None:
            import boto3

            self._s3 = boto3.client("s3", region_name=self._region, config=_client_config())
        return self._s3

    @property
    def dynamodb(self):
        if self._dynamodb is None:
            import boto3

            self._dynamodb = boto3.client("dynamodb", region_name=self._region, config=_client_config())
        return self._dynamodb

    # --- Immutable objects (S3) -------------------------------------------------------

    def put_object_if_absent(self, key: str, data: bytes) -> bool:
        """S3 PutObject with If-None-Match: *. On 412, compare with what is stored."""
        try:
            self.s3.put_object(
                Bucket=self.bucket, Key=key, Body=data, IfNoneMatch="*",
                ContentType="application/json", ServerSideEncryption="AES256",
            )
            return True
        except Exception as error:
            code = _error_code(error)
            if code not in ("PreconditionFailed", "412", "ConditionalRequestConflict", "409"):
                raise StoreError(_classify(error, S3_ERROR), "put_object") from None
        # The key exists (or a concurrent conditional write is in flight): never overwrite.
        existing = self.get_object(key)
        if existing is None:
            raise StoreError(S3_ERROR, "put_object raced with a write that is not readable yet") from None
        if existing != data:
            raise ObjectConflict(key)
        return False

    def get_object(self, key: str) -> bytes | None:
        try:
            response = self.s3.get_object(Bucket=self.bucket, Key=key)
        except Exception as error:
            if _error_code(error) in _NOT_FOUND:
                return None
            raise StoreError(_classify(error, S3_ERROR), "get_object") from None
        try:
            if int(response.get("ContentLength", 0)) > MAX_OBJECT_BYTES:
                raise StoreError(OBJECT_TOO_LARGE, key)
            body = response["Body"].read(MAX_OBJECT_BYTES + 1)
        except StoreError:
            raise
        except Exception as error:
            raise StoreError(_classify(error, S3_ERROR), "get_object body") from None
        if len(body) > MAX_OBJECT_BYTES:
            raise StoreError(OBJECT_TOO_LARGE, key)
        return body

    # --- Pointer and status (DynamoDB) -----------------------------------------------

    def read_pointer(self) -> Pointer | None:
        item = self._get(self.pointer_key)
        return None if item is None else _decode(item, Pointer, _POINTER_FIELDS, POINTER_CORRUPT)

    def publish_pointer_if_newer(self, pointer: Pointer) -> bool:
        """One conditional PutItem equal to store.is_newer (handoff §7)."""
        values = {":slot": {"S": pointer.slot_id}}
        if pointer.model_run_started_utc is None:
            condition = "attribute_not_exists(pk) OR slot_id < :slot"
        else:
            condition = (
                "attribute_not_exists(pk) OR (slot_id < :slot AND (attribute_not_exists(model_run_started_utc)"
                " OR attribute_type(model_run_started_utc, :null_type) OR model_run_started_utc <= :run))"
            )
            values |= {":run": {"S": pointer.model_run_started_utc}, ":null_type": {"S": "NULL"}}
        return self._put(self.pointer_key, pointer.as_item(), condition, values)

    def read_status(self) -> AttemptStatus | None:
        item = self._get(self.attempt_key)
        return None if item is None else _decode(item, AttemptStatus, _ATTEMPT_FIELDS, STATUS_CORRUPT)

    def record_attempt(self, status: AttemptStatus) -> bool:
        return self._put(
            self.attempt_key, status.as_item(),
            "attribute_not_exists(pk) OR slot_id <= :slot", {":slot": {"S": status.slot_id}},
        )

    def _get(self, key: str) -> dict | None:
        try:
            response = self.dynamodb.get_item(TableName=self.table, Key={"pk": {"S": key}}, ConsistentRead=True)
        except Exception as error:
            raise StoreError(_classify(error, DYNAMODB_ERROR), "get_item") from None
        return response.get("Item")

    def _put(self, key: str, fields: dict, condition: str, values: dict) -> bool:
        item = {"pk": {"S": key}} | {name: _encode(value) for name, value in fields.items()}
        try:
            self.dynamodb.put_item(
                TableName=self.table, Item=item,
                ConditionExpression=condition, ExpressionAttributeValues=values,
            )
            return True
        except Exception as error:
            if _error_code(error) == "ConditionalCheckFailedException":
                return False
            raise StoreError(_classify(error, DYNAMODB_ERROR), "put_item") from None


# --- Helpers ---------------------------------------------------------------------


def _encode(value: str | None) -> dict:
    if value is None:
        return {"NULL": True}
    if not isinstance(value, str):
        raise StoreError(DYNAMODB_ERROR, "only text and null attributes are stored")
    return {"S": value}


def _decode(item: dict, kind, names: tuple[str, ...], corrupt: str):
    """Rebuild a Pointer or AttemptStatus; anything unexpected is a safe CORRUPT code."""
    values = {}
    try:
        for name in names:
            attribute = item.get(name)
            if attribute is None:
                if kind.__dataclass_fields__[name].default is MISSING:
                    raise KeyError(name)
                continue  # An optional field that was never written keeps its default.
            if attribute.get("NULL") is True:
                values[name] = None
            elif isinstance(attribute.get("S"), str):
                values[name] = attribute["S"]
            else:
                raise TypeError(name)
        return kind(**values)
    except (KeyError, TypeError, AttributeError):
        raise StoreError(corrupt) from None


def _error_code(error: Exception) -> str | None:
    """The AWS error code of a botocore ClientError, or None for anything else."""
    response = getattr(error, "response", None)
    if not isinstance(response, dict):
        return None
    code = response.get("Error", {}).get("Code")
    return str(code) if code is not None else None


def _classify(error: Exception, service_code: str) -> str:
    """AWS answered with an error -> the service code; no answer at all -> AWS_UNAVAILABLE."""
    if _error_code(error) is not None:
        return service_code
    return AWS_UNAVAILABLE  # botocore.exceptions.BotoCoreError: endpoint, timeout, credentials.
