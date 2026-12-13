"""End-to-end smoke test for a deployed public ASTRA Astronaut Studio Space.

Run from any directory:
    python smoke_test.py --space-url https://YOUR-SPACE.hf.space --image ./photo.jpg

The chosen image is uploaded to the Space for inference. Use only a photograph
you own or have explicit permission to process.
"""
import argparse
import sys

from gradio_client import Client


STYLES = ("Classic Astronaut", "Mars Explorer", "Orbital Mission")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--space-url", required=True, help="Public HTTPS Hugging Face Space URL")
    parser.add_argument("--image", required=True, help="Local photo path; it will be uploaded for processing")
    parser.add_argument("--style", choices=STYLES, default="Classic Astronaut")
    args = parser.parse_args()

    if not args.space_url.startswith("https://") or not args.space_url.endswith(".hf.space"):
        parser.error("--space-url must be the public HTTPS *.hf.space host")

    try:
        client = Client(args.space_url, verbose=False)
        result = client.predict(
            image=args.image,
            style=args.style,
            consent=True,
            api_name="/transform",
        )
    except Exception as exc:
        print(f"FAIL  Astronaut Studio inference: {type(exc).__name__}: {exc}")
        return 1

    if not isinstance(result, list) or len(result) < 2:
        print("FAIL  The Space did not return both the original and generated portrait.")
        return 1

    print(f"PASS  {args.style}: original and generated portrait returned.")
    print("Review the generated face manually; exact identity preservation is not guaranteed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
