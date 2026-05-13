from datetime import date, datetime
from importlib.resources import files

import asyncpg

from core.shared.db.postgresql import PostgreSQL
from core.shared.models.event import Event
from core.shared.models.gate_entry_attempt import GateEntryAttempt
from core.shared.models.gate_exit import GateExit
from core.shared.models.reservation import Reservation
from core.shared.models.session import Session
from core.shared.models.user import User


class Repository:
    """
    Owns all SQL access for the api and worker; one method per query.
    """

    def __init__(self, postgresql: PostgreSQL) -> None:
        self._postgresql = postgresql

    @property
    def _pool(self) -> asyncpg.Pool:
        return self._postgresql.pool

    async def migrate(self) -> None:
        schema = files("core.shared.db").joinpath("schema.sql").read_text(encoding="utf-8")
        async with self._pool.acquire() as connection:
            await connection.execute(schema)

    # ---- users ----

    async def get_user_by_id(self, user_id: int) -> User | None:
        record = await self._pool.fetchrow(
            "SELECT id, username, plate FROM users WHERE id = $1",
            user_id,
        )
        return User.parse_optional_record(record)

    async def get_user_by_username(self, username: str) -> User | None:
        record = await self._pool.fetchrow(
            "SELECT id, username, plate FROM users WHERE username = $1",
            username,
        )
        return User.parse_optional_record(record)

    async def get_user_by_plate(self, plate: str) -> User | None:
        record = await self._pool.fetchrow(
            "SELECT id, username, plate FROM users WHERE plate = $1",
            plate,
        )
        return User.parse_optional_record(record)

    async def create_user(self, username: str) -> User:
        record = await self._pool.fetchrow(
            "INSERT INTO users (username) VALUES ($1) RETURNING id, username, plate",
            username,
        )
        assert record is not None
        return User.parse_record(record)

    async def set_user_plate(self, user_id: int, plate: str | None) -> User | None:
        record = await self._pool.fetchrow(
            "UPDATE users SET plate = $2 WHERE id = $1 RETURNING id, username, plate",
            user_id,
            plate,
        )
        return User.parse_optional_record(record)

    async def get_users_by_plates(self, plates: list[str]) -> dict[str, User]:
        if not plates:
            return {}
        records = await self._pool.fetch(
            "SELECT id, username, plate FROM users WHERE plate = ANY($1::text[])",
            plates,
        )
        return {row["plate"]: User.parse_record(row) for row in records}

    async def list_random_users_with_plate(self, limit: int) -> tuple[User, ...]:
        records = await self._pool.fetch(
            """
            SELECT id, username, plate FROM users
            WHERE plate IS NOT NULL
            ORDER BY random()
            LIMIT $1
            """,
            limit,
        )
        return User.parse_records(records)

    # ---- sessions ----

    async def create_session(self, session: Session) -> None:
        await self._pool.execute(
            """
            INSERT INTO sessions (token, user_id, created_at, expires_at)
            VALUES ($1, $2, $3, $4)
            """,
            session.token,
            session.user_id,
            session.created_at,
            session.expires_at,
        )

    async def get_user_for_valid_token(self, token: str, now: datetime) -> User | None:
        record = await self._pool.fetchrow(
            """
            SELECT u.id, u.username, u.plate
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = $1 AND s.expires_at > $2
            """,
            token,
            now,
        )
        return User.parse_optional_record(record)

    async def delete_session(self, token: str) -> None:
        await self._pool.execute("DELETE FROM sessions WHERE token = $1", token)

    # ---- reservations ----

    async def list_user_reservations(self, user_id: int) -> tuple[Reservation, ...]:
        records = await self._pool.fetch(
            """
            SELECT id, user_id, date, created_at, expired_at
            FROM reservations
            WHERE user_id = $1
            ORDER BY date DESC
            """,
            user_id,
        )
        return Reservation.parse_records(records)

    async def get_user_reservation(self, user_id: int, reservation_id: int) -> Reservation | None:
        record = await self._pool.fetchrow(
            """
            SELECT id, user_id, date, created_at, expired_at
            FROM reservations
            WHERE id = $1 AND user_id = $2
            """,
            reservation_id,
            user_id,
        )
        return Reservation.parse_optional_record(record)

    async def active_reservation_exists(self, user_id: int, day: date) -> bool:
        return await self._pool.fetchval(
            """
            SELECT EXISTS(
                SELECT 1 FROM reservations
                WHERE user_id = $1 AND date = $2 AND expired_at IS NULL
            )
            """,
            user_id,
            day,
        )

    async def try_create_reservation(
        self,
        reservation: Reservation,
        *,
        monthly_limit: int,
    ) -> Reservation | None:
        """
        Insert a reservation atomically, enforcing the monthly cap.

        Takes a row-level lock on the user before counting and inserting so
        concurrent attempts cannot both pass the cap check. Returns the
        inserted row on success, `None` if the user is already at the cap,
        and propagates `asyncpg.UniqueViolationError` if an active
        reservation for the same day already exists.
        """
        async with self._pool.acquire() as connection, connection.transaction():
            await connection.execute(
                "SELECT 1 FROM users WHERE id = $1 FOR UPDATE",
                reservation.user_id,
            )
            count: int = await connection.fetchval(
                """
                SELECT COUNT(*)::int FROM reservations
                WHERE user_id = $1
                  AND date_trunc('month', date) = date_trunc('month', $2::date)
                """,
                reservation.user_id,
                reservation.date,
            )
            if count >= monthly_limit:
                return None
            record = await connection.fetchrow(
                """
                INSERT INTO reservations (user_id, date, created_at)
                VALUES ($1, $2, $3)
                RETURNING id, user_id, date, created_at, expired_at
                """,
                reservation.user_id,
                reservation.date,
                reservation.created_at,
            )
            assert record is not None
            return Reservation.parse_record(record)

    async def delete_reservation_if_unused(
        self, user_id: int, reservation_id: int
    ) -> Reservation | None:
        # "Used" means the user already entered with this reservation:
        # a gate_entry_attempts row exists for the user's plate on the
        # reservation's date with decision=allow_reservation.
        record = await self._pool.fetchrow(
            """
            DELETE FROM reservations r
            WHERE r.id = $1
              AND r.user_id = $2
              AND r.expired_at IS NULL
              AND NOT EXISTS (
                  SELECT 1
                  FROM gate_entry_attempts a
                  JOIN users u ON u.plate = a.plate
                  WHERE u.id = r.user_id
                    AND a.decision = 'allow_reservation'
                    AND a.timestamp::date = r.date
              )
            RETURNING id, user_id, date, created_at, expired_at
            """,
            reservation_id,
            user_id,
        )
        return Reservation.parse_optional_record(record)

    async def expire_stale_reservations(self, today: date) -> int:
        return await self._pool.fetchval(
            """
            WITH expired AS (
                UPDATE reservations
                SET expired_at = now()
                WHERE date < $1 AND expired_at IS NULL
                RETURNING id
            )
            SELECT COUNT(*)::int FROM expired
            """,
            today,
        )

    async def count_active_reservations_for_date(self, day: date) -> int:
        return await self._pool.fetchval(
            """
            SELECT COUNT(*)::int FROM reservations
            WHERE date = $1 AND expired_at IS NULL
            """,
            day,
        )

    async def count_unused_reservations_for_date(self, day: date) -> int:
        """
        Active reservations for `day` whose holder is not currently in the
        lot. These are committed spots that no one has claimed yet, so
        /api/stats subtracts them from `free` to keep walkup availability
        honest against the reservation guarantee.
        """
        return await self._pool.fetchval(
            """
            WITH latest_entry AS (
                SELECT plate, MAX(timestamp) AS at
                FROM gate_entry_attempts
                WHERE decision IN ('allow_reservation', 'allow_walkup')
                  AND plate IS NOT NULL
                GROUP BY plate
            ),
            latest_exit AS (
                SELECT plate, MAX(timestamp) AS at
                FROM gate_exits
                GROUP BY plate
            ),
            inside AS (
                SELECT e.plate
                FROM latest_entry e
                LEFT JOIN latest_exit x ON x.plate = e.plate
                WHERE x.at IS NULL OR e.at > x.at
            )
            SELECT COUNT(*)::int
            FROM reservations r
            JOIN users u ON u.id = r.user_id
            WHERE r.date = $1
              AND r.expired_at IS NULL
              AND (u.plate IS NULL OR u.plate NOT IN (SELECT plate FROM inside))
            """,
            day,
        )

    async def reservations_per_day(self, start: date, end: date) -> dict[date, int]:
        records = await self._pool.fetch(
            """
            SELECT date, COUNT(*)::int AS reserved
            FROM reservations
            WHERE date BETWEEN $1 AND $2 AND expired_at IS NULL
            GROUP BY date
            """,
            start,
            end,
        )
        return {row["date"]: row["reserved"] for row in records}

    async def active_reservation_for_plate_on(self, plate: str, day: date) -> bool:
        return await self._pool.fetchval(
            """
            SELECT EXISTS(
                SELECT 1
                FROM reservations r
                JOIN users u ON u.id = r.user_id
                WHERE u.plate = $1
                  AND r.date = $2
                  AND r.expired_at IS NULL
            )
            """,
            plate,
            day,
        )

    # ---- gate ----

    async def insert_gate_entry_attempt(self, attempt: GateEntryAttempt) -> None:
        await self._pool.execute(
            """
            INSERT INTO gate_entry_attempts (plate, decision, timestamp)
            VALUES ($1, $2, $3)
            """,
            attempt.plate,
            attempt.decision.value,
            attempt.timestamp,
        )

    async def insert_gate_exit(self, gate_exit: GateExit) -> None:
        await self._pool.execute(
            """
            INSERT INTO gate_exits (plate, timestamp)
            VALUES ($1, $2)
            """,
            gate_exit.plate,
            gate_exit.timestamp,
        )

    async def count_currently_inside(self) -> int:
        # Derived from gate_entry_attempts and gate_exits per features.md
        # section 5. Indexes intentionally missing - this is a teaching
        # surface. See schema.sql.
        return await self._pool.fetchval(
            """
            WITH latest_entry AS (
                SELECT plate, MAX(timestamp) AS at
                FROM gate_entry_attempts
                WHERE decision IN ('allow_reservation', 'allow_walkup')
                  AND plate IS NOT NULL
                GROUP BY plate
            ),
            latest_exit AS (
                SELECT plate, MAX(timestamp) AS at
                FROM gate_exits
                GROUP BY plate
            )
            SELECT COUNT(*)::int
            FROM latest_entry e
            LEFT JOIN latest_exit x ON e.plate = x.plate
            WHERE x.at IS NULL OR e.at > x.at
            """,
        )

    async def is_plate_currently_inside(self, plate: str) -> bool:
        record = await self._pool.fetchrow(
            """
            SELECT
                (
                    SELECT MAX(timestamp) FROM gate_entry_attempts
                    WHERE plate = $1
                      AND decision IN ('allow_reservation', 'allow_walkup')
                ) AS last_entry,
                (
                    SELECT MAX(timestamp) FROM gate_exits WHERE plate = $1
                ) AS last_exit
            """,
            plate,
        )
        if record is None or record["last_entry"] is None:
            return False
        last_exit = record["last_exit"]
        return last_exit is None or record["last_entry"] > last_exit

    async def list_currently_inside_plates_among(self, plates: list[str]) -> set[str]:
        if not plates:
            return set()
        records = await self._pool.fetch(
            """
            WITH targets AS (SELECT unnest($1::text[]) AS plate),
            latest_entry AS (
                SELECT a.plate, MAX(a.timestamp) AS at
                FROM gate_entry_attempts a
                JOIN targets t ON t.plate = a.plate
                WHERE a.decision IN ('allow_reservation', 'allow_walkup')
                GROUP BY a.plate
            ),
            latest_exit AS (
                SELECT x.plate, MAX(x.timestamp) AS at
                FROM gate_exits x
                JOIN targets t ON t.plate = x.plate
                GROUP BY x.plate
            )
            SELECT e.plate
            FROM latest_entry e
            LEFT JOIN latest_exit x ON e.plate = x.plate
            WHERE x.at IS NULL OR e.at > x.at
            """,
            plates,
        )
        return {row["plate"] for row in records}

    async def list_gate_history_for_plate(self, plate: str, limit: int) -> list[asyncpg.Record]:
        # Slow-query demo target (features.md section 11). Missing indexes on
        # (plate, timestamp) make this a full scan + sort.
        return await self._pool.fetch(
            """
            SELECT 'entry'::text AS kind, plate, decision, timestamp
            FROM gate_entry_attempts WHERE plate = $1
            UNION ALL
            SELECT 'exit'::text AS kind, plate, NULL::text AS decision, timestamp
            FROM gate_exits WHERE plate = $1
            ORDER BY timestamp DESC
            LIMIT $2
            """,
            plate,
            limit,
        )

    # ---- events ----

    async def insert_event(self, event: Event) -> None:
        await self._pool.execute(
            "INSERT INTO events (timestamp, source, type, payload) VALUES ($1, $2, $3, $4)",
            event.timestamp,
            event.source,
            event.type,
            event.payload,
        )

    # ---- demo ----

    async def reset_all(self) -> None:
        async with self._pool.acquire() as connection:
            await connection.execute(
                """
                TRUNCATE TABLE
                    events,
                    gate_exits,
                    gate_entry_attempts,
                    reservations,
                    sessions,
                    users
                RESTART IDENTITY CASCADE
                """
            )
