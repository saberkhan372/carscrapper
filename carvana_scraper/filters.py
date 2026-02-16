"""Vehicle filtering logic for price and mileage criteria."""

import logging
from typing import Optional

from .scraper import Vehicle

logger = logging.getLogger(__name__)


class VehicleFilter:
    """Filters a list of vehicles based on price and mileage thresholds."""

    def __init__(
        self,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        min_mileage: Optional[int] = None,
        max_mileage: Optional[int] = None,
    ):
        self.min_price = min_price
        self.max_price = max_price
        self.min_mileage = min_mileage
        self.max_mileage = max_mileage

    def apply(self, vehicles: list[Vehicle]) -> list[Vehicle]:
        """Apply all configured filters and return matching vehicles."""
        filtered = []
        for v in vehicles:
            if self._matches(v):
                filtered.append(v)

        removed = len(vehicles) - len(filtered)
        if removed > 0:
            logger.info(f"Filtered out {removed} vehicles, {len(filtered)} remaining")

        return filtered

    def _matches(self, vehicle: Vehicle) -> bool:
        """Check if a vehicle matches all filter criteria."""
        if self.min_price is not None and vehicle.price is not None:
            if vehicle.price < self.min_price:
                return False

        if self.max_price is not None and vehicle.price is not None:
            if vehicle.price > self.max_price:
                return False

        if self.min_mileage is not None and vehicle.mileage is not None:
            if vehicle.mileage < self.min_mileage:
                return False

        if self.max_mileage is not None and vehicle.mileage is not None:
            if vehicle.mileage > self.max_mileage:
                return False

        return True

    def describe(self) -> str:
        """Return a human-readable description of the active filters."""
        parts = []
        if self.min_price is not None:
            parts.append(f"min price: ${self.min_price:,}")
        if self.max_price is not None:
            parts.append(f"max price: ${self.max_price:,}")
        if self.min_mileage is not None:
            parts.append(f"min mileage: {self.min_mileage:,} mi")
        if self.max_mileage is not None:
            parts.append(f"max mileage: {self.max_mileage:,} mi")
        return ", ".join(parts) if parts else "no filters applied"
