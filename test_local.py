"""
Quick local smoke test.

1. Run the server locally:
   ANTHROPIC_API_KEY=sk-... uvicorn app:app --reload

2. In another terminal, run this script against a real image file:
   python3 test_local.py path/to/receipt.png "What is the grand total on the receipt?"
"""
import base64
import sys
import requests

def main():
    if len(sys.argv) != 3:
        print("Usage: python3 test_local.py <image_path> <question>")
        sys.exit(1)

    image_path, question = sys.argv[1], sys.argv[2]

    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")

    resp = requests.post(
        "http://127.0.0.1:8000/answer-image",
        json={"image_base64": b64, "question": question},
        timeout=60,
    )
    print("Status:", resp.status_code)
    print("Response:", resp.json())

if __name__ == "__main__":
    main()
