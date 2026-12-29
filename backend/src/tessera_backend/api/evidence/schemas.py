"""Transport contracts for the native evidence HTTP API."""

from typing import Literal

from pydantic import BaseModel

from tessera_backend.domains.evidence.ingestion_contract import IngestBatch

INGEST_PATH = "/api/v1/projects/{project_id}/evidence/ingest"
MAX_BATCH_BYTES = 262144


class IngestResponse(BaseModel):
    status: Literal["accepted"] = "accepted"


def ingestion_request_schema() -> dict[str, object]:
    # The bounded streaming adapter validates manually. Inline Pydantic's
    # definitions so references resolve when embedded in the request body.
    schema = IngestBatch.model_json_schema()
    definitions = schema.pop("$defs", {})

    def inline(value: object) -> object:
        if isinstance(value, dict):
            if "discriminator" in value:
                value = {key: item for key, item in value.items() if key != "discriminator"}
            if "$ref" in value:
                name = str(value["$ref"]).removeprefix("#/$defs/")
                return inline(definitions[name])
            return {key: inline(item) for key, item in value.items()}
        if isinstance(value, list):
            return [inline(item) for item in value]
        return value

    return {
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": inline(schema)}},
        }
    }
