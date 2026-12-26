
"""
TrendScout AI - Data Collection Foundation

Standardized interface for collecting and validating
market intelligence from external data providers.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite
from typing import Optional


@dataclass
class MarketObservation:
    product_name: str
    source: str
    metric: str
    value: float
    unit: str
    geography: str
    observed_at: str
    source_url: Optional[str] = None

    def validate(self):
        required = {
            "product_name": self.product_name,
            "source": self.source,
            "metric": self.metric,
            "unit": self.unit,
            "geography": self.geography,
            "observed_at": self.observed_at,
        }

        for field, value in required.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} cannot be empty.")

        if isinstance(self.value, bool) or not isinstance(
            self.value, (int, float)
        ):
            raise ValueError("Observation value must be numeric.")

        if not isfinite(self.value):
            raise ValueError("Observation value must be finite.")

        try:
            datetime.fromisoformat(
                self.observed_at.replace("Z", "+00:00")
            )
        except ValueError as exc:
            raise ValueError(
                "observed_at must be a valid ISO 8601 timestamp."
            ) from exc

        return True


class DataProvider:
    """Base interface for external market data providers."""

    provider_name = "unknown"

    def fetch(self, query: str) -> list[MarketObservation]:
        raise NotImplementedError(
            "Each provider must implement fetch()."
        )

    def collect(self, query: str) -> list[MarketObservation]:
        observations = self.fetch(query)

        if not isinstance(observations, list):
            raise TypeError("Provider must return a list.")

        for observation in observations:
            if not isinstance(observation, MarketObservation):
                raise TypeError("Invalid observation returned.")

            observation.validate()

            if observation.source != self.provider_name:
                raise ValueError("Observation source mismatch.")

        return observations
