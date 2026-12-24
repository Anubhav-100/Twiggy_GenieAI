from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence

ORDER_STATUSES: tuple[str, ...] = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
)

VALID_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "PLACED": ("ACCEPTED", "CANCELLED"),
    "ACCEPTED": ("PREPARING", "CANCELLED"),
    "PREPARING": ("OUT_FOR_DELIVERY",),
    "OUT_FOR_DELIVERY": ("DELIVERED",),
    "DELIVERED": (),
    "CANCELLED": (),
}

LIFECYCLE_NEXT: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}

CANCELLABLE_STATUSES: frozenset[str] = frozenset({"PLACED", "ACCEPTED"})


def can_transition(current_status: str, target_status: str) -> bool:
    """Return True if transitioning from current_status to target_status is allowed."""
    return target_status in VALID_TRANSITIONS.get(current_status, ())


def next_lifecycle_status(current_status: str) -> str | None:
    """Return the next automated delivery lifecycle status, or None if terminal."""
    return LIFECYCLE_NEXT.get(current_status)


def compute_cart_fingerprint(
    cart_id: uuid.UUID,
    restaurant_id: str,
    items: Sequence[tuple[str, int, int]],
) -> str:
    """Compute a deterministic SHA-256 fingerprint of cart ID, restaurant, and priced items."""
    canonical_items = sorted(items, key=lambda entry: entry[0])
    payload = json.dumps(
        {
            "cart_id": str(cart_id),
            "restaurant_id": restaurant_id,
            "items": canonical_items,
        },
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
