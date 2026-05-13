"""
Seed PostgreSQL with realistic demo data.

Two scales:

- NORMAL_SCALE (default): ~200 users + a few thousand gate events.
  Seeds in a few seconds; the slow-query demo for /api/me/gate-history
  is *not* noticeably slow.
- BIG_SCALE: ~1000 users + ~4M gate events. Seeds in ~10s; large
  enough that /api/me/gate-history needs the missing indexes and
  visibly latencies the frontend (~80-100 ms per call).

The seed always reserves four named users so the sign-in overlay
shortcuts on the frontend land on a known state. All four get a
manifest plate, so the Simulate tool can drive entry/exit events
for any of them:

- `mario.rossi`: registered student, currently INSIDE, with
  reservations across the upcoming weeks.
- `giulia.bianchi`: registered student, currently INSIDE, with a
  couple of upcoming reservations.
- `luca.conti`: registered student, currently OUTSIDE, with a
  couple of upcoming reservations.
- `paolo.verdi`: registered student, currently OUTSIDE, with a
  couple of upcoming reservations.

Idempotent: truncates first, then re-inserts. The `/api/demo/seed`
handler calls this `seed` function; the demo button always seeds at
the normal scale.
"""

import json
import random
import string
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from core.shared.db.postgresql import PostgreSQL
from core.shared.db.repository import Repository
from core.shared.models.gate_decision import GateDecision
from core.shared.settings import Settings

REPO_DIR = Path(__file__).resolve().parents[6]
FRONTEND_MANIFEST = REPO_DIR / "frontend" / "src" / "lib" / "plates.json"

PLATE_LETTERS = "".join(c for c in string.ascii_uppercase if c not in {"I", "O", "Q", "U"})

# Special users that the sign-in overlay shortcuts target. The seed
# guarantees their state regardless of scale so the demo is repeatable.
TEST_USER_MARIO = "mario.rossi"
TEST_USER_LUCA = "luca.conti"
TEST_USER_GIULIA = "giulia.bianchi"
TEST_USER_PAOLO = "paolo.verdi"

# Test users that must be inside the parking after seeding.
_INSIDE_TEST_USERS = (TEST_USER_MARIO, TEST_USER_GIULIA)
# Test users that must be outside the parking after seeding.
_OUTSIDE_TEST_USERS = (TEST_USER_LUCA, TEST_USER_PAOLO)
_ALL_TEST_USERS = _INSIDE_TEST_USERS + _OUTSIDE_TEST_USERS

# Pools for procedural username generation. 60+ firsts and 100+ lasts =
# 6000+ unique combinations; collisions are disambiguated with a numeric
# suffix, so the generator scales beyond that.
_FIRST_NAMES = [
    "mario",
    "giulia",
    "luca",
    "sofia",
    "francesco",
    "chiara",
    "matteo",
    "alessia",
    "andrea",
    "martina",
    "davide",
    "elena",
    "simone",
    "giorgia",
    "leonardo",
    "sara",
    "lorenzo",
    "anna",
    "tommaso",
    "valentina",
    "gabriele",
    "beatrice",
    "edoardo",
    "alice",
    "filippo",
    "noemi",
    "riccardo",
    "ilaria",
    "stefano",
    "camilla",
    "alberto",
    "francesca",
    "marco",
    "laura",
    "paolo",
    "silvia",
    "alessandro",
    "federica",
    "giovanni",
    "monica",
    "antonio",
    "claudia",
    "michele",
    "veronica",
    "stefania",
    "roberto",
    "giulio",
    "irene",
    "emanuele",
    "rebecca",
    "fabio",
    "elisa",
    "nicola",
    "francesco",
    "alessio",
    "rachele",
    "samuele",
    "linda",
    "tiziano",
    "greta",
    "manuel",
    "viola",
    "cristian",
    "carlotta",
]

_LAST_NAMES = [
    "rossi",
    "bianchi",
    "romano",
    "ferrari",
    "esposito",
    "ricci",
    "marino",
    "greco",
    "bruno",
    "gallo",
    "conti",
    "deluca",
    "costa",
    "giordano",
    "mancini",
    "rizzo",
    "lombardi",
    "moretti",
    "barbieri",
    "fontana",
    "santoro",
    "mariani",
    "rinaldi",
    "caruso",
    "ferrara",
    "galli",
    "benedetti",
    "colombo",
    "vitale",
    "serra",
    "longo",
    "gentile",
    "martinelli",
    "vitali",
    "carbone",
    "leone",
    "marchetti",
    "barone",
    "valenti",
    "messina",
    "pellegrini",
    "rossini",
    "neri",
    "battaglia",
    "monti",
    "milani",
    "amato",
    "silvestri",
    "gatti",
    "valentini",
    "sala",
    "ferri",
    "ferraro",
    "fiore",
    "guerra",
    "morelli",
    "donati",
    "bernardi",
    "santini",
    "sanna",
    "farina",
    "russo",
    "marini",
    "grasso",
    "parisi",
    "villa",
    "giuliani",
    "benedetto",
    "deangelis",
    "demarco",
    "moro",
    "olivieri",
    "palumbo",
    "pace",
    "pagano",
    "piras",
    "puglisi",
    "sartori",
    "testa",
    "valli",
    "vinci",
    "zanetti",
]


@dataclass(frozen=True)
class SeedScale:
    name: str
    user_count: int
    plated_user_pct: float
    days_back: int
    days_forward: int
    full_day_chance: float
    # Number of days in the window that must hit exactly `capacity`
    # reservations, so the UI's "fully booked" state is always demoable.
    fully_booked_days: int
    gate_entry_count: int
    gate_exit_count: int
    client_event_count: int
    # Upper bound on `count_currently_inside` after the post-cap pass.
    # Sized so taken + unused-today-reservations stays below capacity.
    target_inside_today: int


NORMAL_SCALE = SeedScale(
    name="normal",
    user_count=200,
    plated_user_pct=0.85,
    days_back=14,
    days_forward=14,
    full_day_chance=0.08,
    fully_booked_days=3,
    gate_entry_count=2_000,
    gate_exit_count=1_500,
    client_event_count=2_000,
    target_inside_today=30,
)

# Tuned so /api/me/gate-history visibly latencies the frontend without
# being expensive to seed: ~2.5M entries + ~1.5M exits = ~4M rows to
# scan per call, ballpark 80-100 ms wall time on a laptop without the
# (deliberately omitted) (plate, timestamp) indexes. Seeds in ~10s.
BIG_SCALE = SeedScale(
    name="big",
    user_count=1_000,
    plated_user_pct=0.85,
    days_back=90,
    days_forward=14,
    full_day_chance=0.06,
    fully_booked_days=6,
    gate_entry_count=2_500_000,
    gate_exit_count=1_500_000,
    client_event_count=100_000,
    target_inside_today=40,
)

_PAGE_PATHS = ["/", "/login", "/me", "/demo/simulate", "/demo/settings"]
_CLIENT_EVENT_TYPES = ["page_view", "reservation_attempt", "simulate_entry", "error"]
_MASTER_SEED = 20260510


async def seed(
    *,
    postgresql: PostgreSQL,
    repository: Repository,
    settings: Settings,
    scale: SeedScale = NORMAL_SCALE,
) -> None:
    rng = random.Random(_MASTER_SEED)
    student_plates = _load_student_plates()
    walkup_plates = _load_walkup_plates()

    print(f"[seed:{scale.name}] resetting tables")
    await repository.reset_all()

    pool = postgresql.pool
    async with pool.acquire() as conn:
        async with conn.transaction():
            print(f"[seed:{scale.name}] inserting {scale.user_count} users")
            users = await _seed_users(
                conn,
                rng=rng,
                scale=scale,
                student_plates=student_plates,
            )

            print(f"[seed:{scale.name}] inserting reservations")
            await _seed_reservations(
                conn,
                rng=rng,
                scale=scale,
                users=users,
                settings=settings,
            )

            print(
                f"[seed:{scale.name}] inserting ~{scale.gate_entry_count:,} "
                "gate entries (this is the big one)"
            )
            await _seed_gate_events(
                conn,
                rng=rng,
                scale=scale,
                users=users,
                walkup_plates=walkup_plates,
            )

            print(f"[seed:{scale.name}] inserting ~{scale.client_event_count:,} client events")
            await _seed_client_events(conn, rng=rng, scale=scale)

    print(f"[seed:{scale.name}] done")


@dataclass(frozen=True)
class _SeededUser:
    user_id: int
    username: str
    plate: str | None


async def _seed_users(
    conn: Any,
    *,
    rng: random.Random,
    scale: SeedScale,
    student_plates: list[str],
) -> list[_SeededUser]:
    """
    Build the user list and insert it.

    The first four slots are reserved for the sign-in overlay
    shortcuts. Each one gets a distinct manifest plate so the
    Simulate tool can drive entry/exit events for any of them.

    Remaining slots are filled with procedurally generated Italian
    usernames; ~85% of the non-test users get a unique random plate so
    the table feels populated. Those plates do NOT match any manifest
    image, but they make /me lookups, gate-history per-plate filters,
    and reservation joins behave realistically at scale.
    """
    if len(student_plates) < len(_ALL_TEST_USERS):
        raise RuntimeError(
            "frontend/src/lib/plates.json needs at least "
            f"{len(_ALL_TEST_USERS)} student plates - run "
            "`mise run generate-plates` before seeding."
        )

    # Assign one manifest plate per test user, in declaration order.
    test_user_plates: dict[str, str] = dict(zip(_ALL_TEST_USERS, student_plates, strict=False))

    other_count = scale.user_count - len(_ALL_TEST_USERS)
    other_usernames = _generate_usernames(
        rng,
        count=other_count,
        reserved=set(_ALL_TEST_USERS),
    )

    plated_other_count = int(other_count * scale.plated_user_pct)
    other_plates = _generate_unique_plates(
        rng,
        count=plated_other_count,
        reserved={*test_user_plates.values(), *student_plates},
    )
    # Pad with None so every "other" user has a plate slot.
    other_plate_assignments: list[str | None] = list(other_plates) + [None] * (
        other_count - plated_other_count
    )
    rng.shuffle(other_plate_assignments)

    rows: list[tuple[str, str | None]] = [
        (username, test_user_plates[username]) for username in _ALL_TEST_USERS
    ]
    rows.extend(zip(other_usernames, other_plate_assignments, strict=True))

    inserted = await conn.fetch(
        """
        INSERT INTO users (username, plate)
        SELECT * FROM unnest($1::text[], $2::text[])
        RETURNING id, username, plate
        """,
        [u for u, _ in rows],
        [p for _, p in rows],
    )
    by_username = {r["username"]: r for r in inserted}

    return [
        _SeededUser(
            user_id=by_username[u]["id"],
            username=u,
            plate=by_username[u]["plate"],
        )
        for u, _ in rows
    ]


async def _seed_reservations(
    conn: Any,
    *,
    rng: random.Random,
    scale: SeedScale,
    users: list[_SeededUser],
    settings: Settings,
) -> None:
    """
    Per-day occupancy targets shape most reservations. On top of that,
    pin specific reservations on each test user so the sign-in
    shortcuts always show populated data on /me.
    """
    today = datetime.now(UTC).date()
    capacity = settings.capacity
    monthly_limit = settings.monthly_reservation_limit
    now = datetime.now(UTC)

    # (user_id, date) pairs already used; both for the unique partial
    # index in schema.sql and for our own monthly-cap accounting.
    seen_pairs: set[tuple[int, date]] = set()
    per_user_per_month: dict[tuple[int, tuple[int, int]], int] = {}
    rows: list[tuple[int, date, datetime, datetime | None]] = []

    def _try_add(user_id: int, day: date) -> bool:
        month_key = (user_id, (day.year, day.month))
        if (user_id, day) in seen_pairs:
            return False
        if per_user_per_month.get(month_key, 0) >= monthly_limit:
            return False
        seen_pairs.add((user_id, day))
        per_user_per_month[month_key] = per_user_per_month.get(month_key, 0) + 1
        expired_at = (
            datetime.combine(day, datetime.min.time(), tzinfo=UTC) + timedelta(days=1)
            if day < today
            else None
        )
        rows.append((user_id, day, now, expired_at))
        return True

    # 1. Reserved test users get fixed upcoming reservations. Mario
    # and Giulia (the two pinned-inside users) get a reservation for
    # today so their `allow_reservation` entry is consistent.
    by_username = {u.username: u for u in users}
    mario = by_username[TEST_USER_MARIO]
    giulia = by_username[TEST_USER_GIULIA]
    luca = by_username[TEST_USER_LUCA]
    paolo = by_username[TEST_USER_PAOLO]
    for offset in (0, 2, 5, 9):  # today and a spread across the next ~10 days
        _try_add(mario.user_id, today + timedelta(days=offset))
    for offset in (0, 4, 8):
        _try_add(giulia.user_id, today + timedelta(days=offset))
    for offset in (3, 7):
        _try_add(luca.user_id, today + timedelta(days=offset))
    for offset in (1, 6):
        _try_add(paolo.user_id, today + timedelta(days=offset))

    # 2. Pick a handful of days that must be fully booked (target ==
    # capacity) so the "day is full" UI state is always demoable.
    # Spread them across past and future so both /me history and the
    # reservation picker show the state.
    user_ids = [u.user_id for u in users]
    window_offsets = list(range(-scale.days_back, scale.days_forward + 1))
    fully_booked_offsets: set[int] = set(
        rng.sample(window_offsets, k=min(scale.fully_booked_days, len(window_offsets)))
    )

    # 3. Random fill across the whole window. Each day picks a target
    # occupancy and bursts users at it, respecting the per-day uniqueness
    # and per-month rate limit.
    for offset in window_offsets:
        day = today + timedelta(days=offset)
        if offset in fully_booked_offsets:
            target = capacity
        else:
            target_pct = rng.choice([0.30, 0.40, 0.50, 0.60])
            if rng.random() < scale.full_day_chance:
                target_pct = rng.uniform(0.85, 0.98)
            target = int(capacity * target_pct)
        # Count what's already on this day (test-user pins) so we don't
        # over- or under-fill.
        already_on_day = sum(1 for (_, d) in seen_pairs if d == day)
        added = already_on_day
        # Fully-booked days get more attempts since we must exhaust the
        # eligible user pool to actually reach capacity.
        max_attempts = max(target * 4, len(user_ids) * 4)
        attempts = 0
        while added < target and attempts < max_attempts:
            attempts += 1
            user_id = rng.choice(user_ids)
            if _try_add(user_id, day):
                added += 1

    await conn.copy_records_to_table(
        "reservations",
        records=rows,
        columns=["user_id", "date", "created_at", "expired_at"],
    )


async def _seed_gate_events(
    conn: Any,
    *,
    rng: random.Random,
    scale: SeedScale,
    users: list[_SeededUser],
    walkup_plates: list[str],
) -> None:
    """
    Stream `scale.gate_entry_count` entries and `scale.gate_exit_count`
    exits via COPY. At big scale that's 2.5M + 1.5M rows; we never
    materialize either list (memory stays flat) but we sacrifice strict
    pairing between an entry and "its" exit. The currently-inside
    derivation in the api still works because exits only insert when
    a plate has had a recent allow_* entry on the same day window.

    The plates of the test users that must remain inside (mario.rossi,
    giulia.bianchi) are excluded from the exit pool entirely so the
    pinned `allow_reservation` entries we emit for them today keep
    them inside. The outside test users (luca.conti, paolo.verdi) get
    a closing exit after their pinned entry so they end up outside.
    """
    now = datetime.now(UTC)
    decisions = [
        GateDecision.ALLOW_RESERVATION.value,
        GateDecision.ALLOW_WALKUP.value,
        GateDecision.DENY_FULL.value,
        GateDecision.DENY_UNRECOGNIZED.value,
        GateDecision.DENY_RECOGNIZER_ERROR.value,
        GateDecision.DENY_ALREADY_INSIDE.value,
    ]
    weights = [0.45, 0.30, 0.05, 0.13, 0.02, 0.05]

    user_plates = [u.plate for u in users if u.plate is not None]
    if not user_plates:
        raise RuntimeError("at least one seeded user must have a plate")

    by_username = {u.username: u for u in users}
    inside_users = [by_username[u] for u in _INSIDE_TEST_USERS]
    outside_users = [by_username[u] for u in _OUTSIDE_TEST_USERS]
    for u in (*inside_users, *outside_users):
        assert u.plate is not None, f"test user {u.username} must have a plate"
    # Narrow `plate` from `str | None` to `str`: the asserts above
    # already enforce non-None, but the type checker can't see through.
    inside_plates: set[str] = {p for u in inside_users if (p := u.plate) is not None}
    outside_plates: set[str] = {p for u in outside_users if (p := u.plate) is not None}

    def _pick_plate(decision: str) -> str | None:
        if decision == GateDecision.DENY_RECOGNIZER_ERROR.value:
            return None
        if decision == GateDecision.DENY_UNRECOGNIZED.value and rng.random() < 0.6:
            return None
        if decision in {
            GateDecision.ALLOW_WALKUP.value,
            GateDecision.DENY_FULL.value,
        }:
            pool = user_plates + walkup_plates
        else:
            pool = user_plates
        return rng.choice(pool)

    # Pinned entry timestamps per test user. Inside users get the most
    # recent entry on their plate (no following exit). Outside users
    # also get a pinned entry, but we emit a follow-up exit further
    # below so their derived state is "outside". Outside entries are
    # placed further back than inside entries so the closing exit
    # still fits strictly before `now` (see `_exits_stream`).
    pinned_entries: list[tuple[str, datetime]] = []
    for u in inside_users:
        assert u.plate is not None
        pinned_entries.append((u.plate, now - timedelta(hours=rng.randint(1, 4))))
    for u in outside_users:
        assert u.plate is not None
        pinned_entries.append((u.plate, now - timedelta(hours=rng.randint(4, 8))))
    pinned_by_plate = dict(pinned_entries)

    def _entries_stream() -> Iterator[tuple[str | None, str, datetime]]:
        for plate, ts in pinned_entries:
            yield (plate, GateDecision.ALLOW_RESERVATION.value, ts)

        for _ in range(scale.gate_entry_count):
            decision = rng.choices(decisions, weights=weights, k=1)[0]
            ts = now - timedelta(
                days=rng.randint(0, max(scale.days_back - 1, 0)),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            yield (_pick_plate(decision), decision, ts)

    await _copy_records(
        conn,
        table="gate_entry_attempts",
        columns=["plate", "decision", "timestamp"],
        records=_entries_stream(),
    )

    # Exits draw from a separate pool that excludes the inside test
    # users, so their pinned entries are the most recent events on
    # their plates -> derived state is "inside".
    exit_pool = [p for p in user_plates + walkup_plates if p not in inside_plates]
    if not exit_pool:
        raise RuntimeError("exit pool is empty - inside test users can't be the only plates")

    def _exits_stream() -> Iterator[tuple[str, datetime]]:
        # Pinned closing exits for the outside test users, dated just
        # after their pinned entries so they end up outside. Clamped
        # to land strictly before `now`, otherwise a subsequent live
        # entry (e.g. from the Simulate page) would still be earlier
        # than this exit and the plate would stay "outside".
        exit_floor = now - timedelta(minutes=1)
        for plate in outside_plates:
            entry_ts = pinned_by_plate[plate]
            candidate = entry_ts + timedelta(minutes=rng.randint(15, 90))
            yield (plate, min(candidate, exit_floor))

        for _ in range(scale.gate_exit_count):
            plate = rng.choice(exit_pool)
            ts = now - timedelta(
                days=rng.randint(0, max(scale.days_back - 1, 0)),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            yield (plate, ts)

    await _copy_records(
        conn,
        table="gate_exits",
        columns=["plate", "timestamp"],
        records=_exits_stream(),
    )

    await _cap_currently_inside(
        conn,
        now=now,
        target_count=max(scale.target_inside_today, 1),
        keep_plates=inside_plates,
    )


async def _cap_currently_inside(
    conn: Any,
    *,
    now: datetime,
    target_count: int,
    keep_plates: set[str],
) -> None:
    """
    Random entry/exit history leaves an unbounded number of plates with
    `latest_entry > latest_exit`, which the stats endpoint reports as
    "currently inside". Clamp that count by writing closing exits for
    every inside-plate beyond `target_count`. `keep_plates` (the
    inside test users') are always retained so the simulate-page demos
    stay deterministic.
    """
    inside_rows = await conn.fetch(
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
        SELECT e.plate
        FROM latest_entry e
        LEFT JOIN latest_exit x ON x.plate = e.plate
        WHERE x.at IS NULL OR e.at > x.at
        """,
    )
    closable_plates = [r["plate"] for r in inside_rows if r["plate"] not in keep_plates]
    excess = max(len(closable_plates) - (target_count - len(keep_plates)), 0)
    if excess <= 0:
        return

    # Deterministic slice; the seed RNG already shuffled history so picking
    # a prefix is fine, no extra shuffle needed.
    to_close = closable_plates[:excess]
    closing_ts = now - timedelta(seconds=30)
    await conn.copy_records_to_table(
        "gate_exits",
        records=[(p, closing_ts) for p in to_close],
        columns=["plate", "timestamp"],
    )


async def _seed_client_events(
    conn: Any,
    *,
    rng: random.Random,
    scale: SeedScale,
) -> None:
    """
    Inserts client events via executemany rather than COPY: the payload
    column is jsonb and we register only a text codec on the asyncpg
    connection (orjson encoder), so COPY's binary protocol can't
    encode it. executemany batches well enough that even 200k rows
    finish in under a minute.
    """
    now = datetime.now(UTC)
    rows: list[tuple[datetime, str, str, dict[str, Any]]] = []
    for _ in range(scale.client_event_count):
        event_type = rng.choices(_CLIENT_EVENT_TYPES, weights=[0.7, 0.15, 0.10, 0.05], k=1)[0]
        ts = now - timedelta(
            days=rng.randint(0, max(scale.days_back - 1, 0)),
            hours=rng.randint(0, 23),
            minutes=rng.randint(0, 59),
        )
        rows.append((ts, "client", event_type, _client_payload(event_type, rng)))

    await conn.executemany(
        """
        INSERT INTO events (timestamp, source, type, payload)
        VALUES ($1, $2, $3, $4)
        """,
        rows,
    )


def _client_payload(event_type: str, rng: random.Random) -> dict[str, Any]:
    if event_type == "page_view":
        return {
            "type": "page_view",
            "path": rng.choice(_PAGE_PATHS),
            "referrer": None,
        }
    if event_type == "reservation_attempt":
        return {
            "type": "reservation_attempt",
            "date": (datetime.now(UTC).date() + timedelta(days=rng.randint(0, 13))).isoformat(),
            "outcome": rng.choices(
                ["success", "rate_limited", "duplicate"],
                weights=[0.85, 0.10, 0.05],
                k=1,
            )[0],
        }
    if event_type == "simulate_entry":
        return {
            "type": "simulate_entry",
            "decision": rng.choice([d.value for d in GateDecision]),
        }
    return {
        "type": "error",
        "message": "TypeError: cannot read property 'foo' of undefined",
        "url": rng.choice(_PAGE_PATHS),
    }


async def _copy_records(
    conn: Any,
    *,
    table: str,
    columns: list[str],
    records: Iterable[tuple[Any, ...]],
) -> None:
    """
    Thin wrapper over asyncpg.copy_records_to_table that accepts any
    iterable (including generators). Avoids materializing millions of
    rows in memory for the big seed.
    """
    await conn.copy_records_to_table(table, records=records, columns=columns)


def _generate_usernames(
    rng: random.Random,
    *,
    count: int,
    reserved: set[str],
) -> list[str]:
    """
    Deterministic Italian-style usernames. Disambiguates collisions
    with a numeric suffix so the generator scales beyond the cartesian
    product of the name pools.
    """
    seen: set[str] = set(reserved)
    out: list[str] = []
    while len(out) < count:
        first = rng.choice(_FIRST_NAMES)
        last = rng.choice(_LAST_NAMES)
        base = f"{first}.{last}"
        candidate = base
        n = 2
        while candidate in seen:
            candidate = f"{base}.{n}"
            n += 1
        seen.add(candidate)
        out.append(candidate)
    return out


def _generate_unique_plates(
    rng: random.Random,
    *,
    count: int,
    reserved: set[str],
) -> list[str]:
    """
    Generates `count` unique Italian-format plates ({_PLATE_FORMAT_DESC})
    that do not collide with the manifest plates already in use.
    """
    seen: set[str] = set(reserved)
    out: list[str] = []
    while len(out) < count:
        candidate = (
            "".join(rng.choice(PLATE_LETTERS) for _ in range(2))
            + "".join(rng.choice(string.digits) for _ in range(3))
            + "".join(rng.choice(PLATE_LETTERS) for _ in range(2))
        )
        if candidate in seen:
            continue
        seen.add(candidate)
        out.append(candidate)
    return out


def _load_student_plates() -> list[str]:
    if not FRONTEND_MANIFEST.exists():
        return []
    manifest = json.loads(FRONTEND_MANIFEST.read_text(encoding="utf-8"))
    return [m["plate"] for m in manifest if m.get("role") == "student"]


def _load_walkup_plates() -> list[str]:
    if not FRONTEND_MANIFEST.exists():
        return []
    manifest = json.loads(FRONTEND_MANIFEST.read_text(encoding="utf-8"))
    return [m["plate"] for m in manifest if m.get("role") == "walkup"]
