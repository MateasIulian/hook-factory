"""Baza modelelor trimise ca schemă JSON către Claude (`--json-schema`)."""

from pydantic import BaseModel, ConfigDict


class SchemaStricta(BaseModel):
    """Fără câmpuri în plus (additionalProperties: false), cum cer schemele structurate."""

    model_config = ConfigDict(extra="forbid")
