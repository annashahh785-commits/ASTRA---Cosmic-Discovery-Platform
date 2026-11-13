import requests


def get_apod_data():
    try:
        response = requests.get(
            "https://science.nasa.gov/wp-json/wp/v2/apod-basic/",
            timeout=15
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.Timeout:
        raise RuntimeError("NASA request timed out.")

    except requests.exceptions.ConnectionError:
        raise RuntimeError("Could not connect to NASA.")

    except requests.exceptions.HTTPError:
        raise RuntimeError("NASA returned an unsuccessful HTTP response.")

    except requests.exceptions.JSONDecodeError:
        raise RuntimeError("NASA returned invalid JSON data.")