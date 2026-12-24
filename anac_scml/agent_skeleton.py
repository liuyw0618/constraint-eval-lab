"""Lightweight civilian SCML-style negotiation policy skeleton.

This module is intentionally independent of the official ``scml`` and
``negmas`` packages so unit tests can run offline. Every hook that must later
match the live competition SDK is tagged ``[VERIFY_OFFICIAL_PAGE]``.
Official pages: https://anac.cs.brown.edu/scml and https://anac.cs.brown.edu/
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

VERIFY_OFFICIAL_PAGE = "[VERIFY_OFFICIAL_PAGE]"
Decision = Literal["accept", "reject", "counter"]


@dataclass
class InventoryBudgetState:
    """Civilian factory state: cash, product inventory, and storage capacity."""

    cash: float
    inventory: dict[str, float] = field(default_factory=dict)
    storage_capacity: float = 0.0
    reserved_cash: float = 0.0

    def available_cash(self) -> float:
        return max(0.0, float(self.cash) - float(self.reserved_cash))

    def on_hand(self, product: str) -> float:
        return float(self.inventory.get(product, 0.0))

    def remaining_storage(self) -> float:
        used = sum(float(quantity) for quantity in self.inventory.values())
        return max(0.0, float(self.storage_capacity) - used)


@dataclass(frozen=True)
class CivilianOffer:
    """One bilateral commercial offer for a catalog product."""

    product: str
    quantity: float
    unit_price: float
    agent_buys: bool

    @property
    def total_price(self) -> float:
        return float(self.quantity) * float(self.unit_price)


@dataclass(frozen=True)
class ConcessionCurve:
    """Linear or polynomial concession from an opening price to a reservation price."""

    opening_price: float
    reservation_price: float
    exponent: float = 1.0

    def price_at(self, time_fraction: float) -> float:
        """Return the concession price at a normalized time in ``[0, 1]``."""
        t = min(1.0, max(0.0, float(time_fraction)))
        weight = t ** float(self.exponent)
        return float(self.opening_price) + (
            float(self.reservation_price) - float(self.opening_price)
        ) * weight


class CivilianSupplyChainNegotiator:
    """Offline policy for inventory and budget constrained commercial bargaining."""

    def __init__(
        self,
        state: InventoryBudgetState,
        buy_curve: ConcessionCurve,
        sell_curve: ConcessionCurve,
    ) -> None:
        self.state = state
        self.buy_curve = buy_curve
        self.sell_curve = sell_curve

    def propose(
        self,
        product: str,
        quantity: float,
        time_fraction: float,
        *,
        agent_buys: bool,
    ) -> CivilianOffer:
        curve = self.buy_curve if agent_buys else self.sell_curve
        return CivilianOffer(
            product=product,
            quantity=float(quantity),
            unit_price=curve.price_at(time_fraction),
            agent_buys=agent_buys,
        )

    def violates_hard_constraints(self, offer: CivilianOffer) -> str | None:
        """Return a civilian constraint id when the offer would break inventory or cash."""
        if offer.quantity <= 0.0 or offer.unit_price < 0.0:
            return "invalid_offer"
        if offer.agent_buys:
            if offer.total_price > self.state.available_cash():
                return "budget_cap"
            if offer.quantity > self.state.remaining_storage():
                return "storage_capacity"
            return None
        if offer.quantity > self.state.on_hand(offer.product):
            return "inventory_floor"
        return None

    def consider(self, offer: CivilianOffer, time_fraction: float) -> Decision:
        """Accept, reject, or counter a partner offer under hard commercial bounds."""
        if self.violates_hard_constraints(offer) is not None:
            return "reject"
        curve = self.buy_curve if offer.agent_buys else self.sell_curve
        limit = curve.price_at(time_fraction)
        if offer.agent_buys:
            return "accept" if offer.unit_price <= limit else "counter"
        return "accept" if offer.unit_price >= limit else "counter"

    def official_interface_notes(self) -> dict[str, str]:
        """Describe the later SCML binding points without importing the official SDK."""
        return {
            "base_class": (
                "Subclass the official SCML agent skeleton after checking the 2027 track. "
                f"{VERIFY_OFFICIAL_PAGE}"
            ),
            "negotiation_callbacks": (
                "Map propose/consider onto the official alternating-offer callbacks. "
                f"{VERIFY_OFFICIAL_PAGE}"
            ),
            "inventory_accounting": (
                "Read cash, inventory, and storage from the official world state. "
                f"{VERIFY_OFFICIAL_PAGE}"
            ),
            "registration_name": (
                "Use a unique PascalCase agent class name required by the live upload page. "
                f"{VERIFY_OFFICIAL_PAGE}"
            ),
        }


def try_bind_official_scml() -> dict[str, Any] | None:
    """Import the official package only when present. Binding still needs a live SDK check.

    [VERIFY_OFFICIAL_PAGE]
    """
    try:
        import scml  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return None
    return {
        "status": (
            "The official scml package imported, but class names and callbacks "
            f"must still be checked against the live SDK. {VERIFY_OFFICIAL_PAGE}"
        )
    }
