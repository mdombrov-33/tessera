import pytest
from pydantic import ValidationError

from tessera_backend.domains.evidence.ingestion_contract import IngestBatch


def test_accepts_metadata_with_unresolved_parent() -> None:
    batch = IngestBatch.model_validate(
        {"spans": [{"id": "child", "trace_id": "trace", "name": "retrieve", "parent_id": "parent"}]}
    )
    assert batch.spans[0].parent_id == "parent"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"traces": [{"id": "trace", "prompt": "do not capture"}]},
        {"spans": [{"id": "s", "trace_id": "t", "name": "op", "attributes": {}}]},
        {"traces": [{"id": "t"}, {"id": "t"}]},
        {"spans": [{"id": "s", "trace_id": "t", "name": "op", "parent_id": "s"}]},
        {"traces": [{"id": str(i)} for i in range(101)]},
        {"traces": [{"id": "t", "revision": 0}]},
        {"traces": [{"id": "t", "revision": "2"}]},
        {"traces": [{"id": "t", "revision": True}]},
        {"traces": [{"id": "bad\x00id"}]},
        {"spans": [{"id": "child", "trace_id": "bad\x00id", "name": "op"}]},
    ],
)
def test_rejects_invalid_batches(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        IngestBatch.model_validate(payload)
