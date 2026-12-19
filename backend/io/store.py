"""Where the forecast ingestion keeps snapshots, the active pointer and its status (PRD 10.1, 10.2).

The ingestion job (backend/jobs/ingest.py) talks only to the `IngestionStore`
interface below, so the same code runs against:

* `MemoryStore`: an in-memory store for tests and local runs, and
* a future AWS store: S3 for the immutable objects, DynamoDB for the pointer
  and the status (Task 3/4; not implemented here, see docs/AWS_INGESTION_HANDOFF.md).

Every method states the AWS call it maps to, so the AWS store can be written
without changing the job. Nothing here imports an AWS library.

Two records are kept apart, as PRD 10.1 asks:

* the *pointer*: the last valid published snapshot. It changes only through
  `publish_pointer_if_newer`, a single conditional write, so an older slot
  can never replace a newer one, even when two runs race.
* the *attempt status*: what the latest scheduled slot tried and how it ended.
  A failure here never touches the pointer.
"""

import threading
from dataclasses import asdict, dataclass
from typing import Protocol


class StoreError(RuntimeError):
    """The store could not complete a write or read. Safe to log: carries no data."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


class ObjectConflict(StoreError):
    """An immutable key already holds different bytes."""

    def __init__(self, key: str):
        super().__init__("OBJECT_CONFLICT", key)


@dataclass(frozen=True)
class Pointer:
    """The active LIVE snapshot. Compatible with data/live/current.json.

    `folder` and `manifest_sha256` are exactly the two fields that
    `backend.io.snapshot.current_snapshot` reads, so a pointer can be written
    out as a current.json and loaded by the existing context code.

    Ordering is by `slot_id` (sortable ISO text), then by the model run, which
    must never go backwards when both runs are known.
    """

    folder: str  # "<snapshot_id>/<fetched_utc without colons>", relative to the live prefix
    manifest_sha256: str
    slot_id: str  # e.g. "2026-12-19T03:00:00Z"; sortable as text
    snapshot_id: str
    model_id: str
    fetched_utc: str
    model_run_started_utc: str | None
    coverage_start_utc: str
    coverage_end_utc: str
    invocation_id: str
    correlation_id: str
    published_utc: str

    def as_current_json(self) -> dict:
        return {"folder": self.folder, "manifest_sha256": self.manifest_sha256}

    def as_item(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class AttemptStatus:
    """What the latest slot attempted. Never describes replay data."""

    slot_id: str
    status: str  # "IN_PROGRESS", "SUCCEEDED" or "FAILED" (contract LivePipelineHealth.last_attempt_status)
    attempt_utc: str  # When this invocation started.
    invocation_id: str
    correlation_id: str
    error_code: str | None = None  # A safe code only, e.g. "WRONG_LOCATION_COUNT", never provider text.
    snapshot_id: str | None = None

    def as_item(self) -> dict:
        return asdict(self)


class IngestionStore(Protocol):
    """Everything the ingestion job needs from storage. See the module docstring."""

    def put_object_if_absent(self, key: str, data: bytes) -> bool:
        """Write an immutable object. True if written, False if the same bytes were already there.

        Raises ObjectConflict if the key holds different bytes. Never overwrites.
        AWS: S3 PutObject with `If-None-Match: *`; on 412, GetObject and compare.
        """

    def get_object(self, key: str) -> bytes | None:
        """Read an object back, or None if it does not exist. AWS: S3 GetObject (404 -> None)."""

    def read_pointer(self) -> Pointer | None:
        """The active pointer, read consistently. AWS: DynamoDB GetItem, ConsistentRead=True."""

    def publish_pointer_if_newer(self, pointer: Pointer) -> bool:
        """Replace the pointer only if `pointer` is newer. True if it was written.

        Newer means: no pointer exists, or the stored slot_id is strictly older,
        and the model run does not go backwards when both runs are known.
        Must be a single atomic conditional write.
        AWS: DynamoDB PutItem with a ConditionExpression equal to `is_newer`
        (both variants are written out in docs/AWS_INGESTION_HANDOFF.md).
        ConditionalCheckFailedException -> False.
        """

    def read_status(self) -> AttemptStatus | None:
        """The latest attempt status. AWS: DynamoDB GetItem, ConsistentRead=True."""

    def record_attempt(self, status: AttemptStatus) -> bool:
        """Record an attempt, unless a later slot has already been recorded. True if written.

        An attempt for the same slot may update the record (IN_PROGRESS -> FAILED or SUCCEEDED,
        or a retry of a failed slot). An older slot never overwrites a newer one.
        AWS: DynamoDB PutItem, ConditionExpression = attribute_not_exists(pk) OR slot_id <= :slot.
        """


def is_newer(candidate: Pointer, current: Pointer | None) -> bool:
    """The publication condition, in one place, for stores that cannot express it natively."""
    if current is None:
        return True
    if not candidate.slot_id > current.slot_id:
        return False
    old_run, new_run = current.model_run_started_utc, candidate.model_run_started_utc
    return old_run is None or new_run is None or new_run >= old_run


class MemoryStore:
    """In-memory IngestionStore for tests and local runs. Thread-safe within one process.

    `fail_on_put` makes the n-th object write raise, to simulate an
    interrupted upload. Keys are listed by `keys()` for assertions.
    """

    def __init__(self, fail_on_put: set[int] | None = None):
        self._lock = threading.Lock()
        self._objects: dict[str, bytes] = {}
        self._pointer: Pointer | None = None
        self._status: AttemptStatus | None = None
        self._puts = 0
        self._fail_on_put = set(fail_on_put or ())
        self.pointer_writes = 0

    def put_object_if_absent(self, key: str, data: bytes) -> bool:
        with self._lock:
            self._puts += 1
            if self._puts in self._fail_on_put:
                raise StoreError("OBJECT_WRITE_FAILED", key)
            existing = self._objects.get(key)
            if existing is not None:
                if existing != data:
                    raise ObjectConflict(key)
                return False
            self._objects[key] = bytes(data)
            return True

    def get_object(self, key: str) -> bytes | None:
        with self._lock:
            return self._objects.get(key)

    def read_pointer(self) -> Pointer | None:
        with self._lock:
            return self._pointer

    def publish_pointer_if_newer(self, pointer: Pointer) -> bool:
        with self._lock:
            if not is_newer(pointer, self._pointer):
                return False
            self._pointer = pointer
            self.pointer_writes += 1
            return True

    def read_status(self) -> AttemptStatus | None:
        with self._lock:
            return self._status

    def record_attempt(self, status: AttemptStatus) -> bool:
        with self._lock:
            if self._status is not None and status.slot_id < self._status.slot_id:
                return False
            self._status = status
            return True

    # Test helpers, not part of the interface.

    def keys(self) -> list[str]:
        with self._lock:
            return sorted(self._objects)

    def corrupt(self, key: str, data: bytes) -> None:
        with self._lock:
            self._objects[key] = data
