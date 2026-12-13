"""Live, read-only smoke test for ASTRA's NASA and ESA discovery providers.

Run from the repository root:
    python scripts/smoke_discovery_providers.py

This script fetches provider data but does not write to the ASTRA database.
"""
from collections.abc import Callable
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.discovery.esa_client import get_esa_data
from app.modules.discovery.nasa_client import get_apod_data
from app.modules.discovery.service import normalize_discovery, normalize_esa_discovery


def check_provider(
    name: str,
    fetch: Callable[[], list[dict]],
    normalize: Callable[[dict], object],
) -> bool:
    try:
        records = fetch()
        normalized = [normalize(record) for record in records]
        if not normalized:
            print(f"FAIL  {name}: provider returned no usable records")
            return False

        print(f"PASS  {name}: {len(normalized)} records received")
        for record in normalized[:3]:
            print(f"      - {record.title} ({record.date or 'date unavailable'})")
            print(f"        image: {'yes' if record.image_url else 'no'} | source: {'yes' if record.source_url else 'no'}")
        return True
    except Exception as exc:
        print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
        return False


def main() -> int:
    results = [
        check_provider("NASA APOD", get_apod_data, normalize_discovery),
        check_provider("ESA/Hubble", get_esa_data, normalize_esa_discovery),
    ]
    if all(results):
        print("\nBoth live discovery providers are responding.")
        return 0
    print("\nAt least one provider needs attention. The feed can still use its cached records.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
