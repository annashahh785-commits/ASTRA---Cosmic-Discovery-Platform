"""NASA APOD Basic API client."""
import requests

NASA_APOD_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic/"


def get_apod_data() -> list[dict]:
    """Fetch the newest APOD records from NASA's public APOD Basic endpoint."""
    try:
        response = requests.get(
            NASA_APOD_URL,
            params={"per_page": 25, "page": 1},
            headers={"User-Agent": "ASTRA-Cosmic-Discovery/1.0"},
            timeout=(5, 20),
        )
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("NASA request timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError("Could not connect to NASA.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("NASA returned an unsuccessful HTTP response.") from exc
    except ValueError as exc:
        raise RuntimeError("NASA returned invalid JSON data.") from exc

    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
        raise RuntimeError("NASA returned an unexpected APOD response format.")
    return payload
