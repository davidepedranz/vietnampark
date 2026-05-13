from typing import Self

import asyncpg
from pydantic import BaseModel, ConfigDict


class ImmutableModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    @classmethod
    def parse_record(cls, record: asyncpg.Record) -> Self:
        return cls.model_validate(dict(record))

    @classmethod
    def parse_optional_record(cls, record: asyncpg.Record | None) -> Self | None:
        return cls.parse_record(record) if record is not None else None

    @classmethod
    def parse_records(cls, records: list[asyncpg.Record]) -> tuple[Self, ...]:
        return tuple(cls.parse_record(r) for r in records)
