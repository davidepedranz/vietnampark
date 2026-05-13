import asyncpg
import orjson


class PostgreSQL:
    """
    Thin wrapper around an asyncpg pool with orjson codecs for json and jsonb.
    """

    def __init__(self, dsn: str, *, min_size: int = 1, max_size: int = 10) -> None:
        self._dsn = dsn
        self._min_size = min_size
        self._max_size = max_size
        self._pool: asyncpg.Pool | None = None

    async def start(self) -> None:
        self._pool = await asyncpg.create_pool(
            self._dsn,
            min_size=self._min_size,
            max_size=self._max_size,
            init=self._init_connection,
        )

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @property
    def pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("PostgreSQL pool is not started")
        return self._pool

    @staticmethod
    async def _init_connection(connection: asyncpg.Connection) -> None:
        for type_name in ("json", "jsonb"):
            await connection.set_type_codec(
                type_name,
                encoder=_encode_json,
                decoder=orjson.loads,
                schema="pg_catalog",
            )


def _encode_json(value: object) -> str:
    return orjson.dumps(value).decode("utf-8")
