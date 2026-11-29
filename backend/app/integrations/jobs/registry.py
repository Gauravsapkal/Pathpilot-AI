from app.integrations.jobs.adzuna import AdzunaAdapter
from app.integrations.jobs.base import BaseJobAdapter
from app.integrations.jobs.greenhouse import GreenhouseAdapter
from app.integrations.jobs.himalayas import HimalayasAdapter
from app.integrations.jobs.lever import LeverAdapter

_ADAPTER_MAP: dict[str, type[BaseJobAdapter]] = {
    "himalayas": HimalayasAdapter,
    "greenhouse": GreenhouseAdapter,
    "lever": LeverAdapter,
    "adzuna": AdzunaAdapter,
}


def get_job_adapter(provider_key: str) -> BaseJobAdapter:
    """Instantiate a registered job provider adapter by key."""
    adapter_cls = _ADAPTER_MAP.get(provider_key)
    if adapter_cls is None:
        raise ValueError(f"Unsupported job provider key: {provider_key}")
    return adapter_cls()
