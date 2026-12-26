import json
import requests
from pathlib import Path
import time

BASE_URL = "http://127.0.0.1:8000"
DATA_FILE = Path("../data/twiggy_genie_v1/intents.json")
OUTPUT_FILE = Path("evaluation_results.json")

with open(DATA_FILE) as f:
    intents = json.load(f)

results = []

for item in intents[:25]:
    case_id = item["id"]
    profile = item["profile"]

    profile_payload = {
        "diet": profile["diet"],
        "allergens": profile.get("allergens", []),
        "city": profile["city"],
        "budget": profile.get("budget", 1000)
    }

    print(f"\nRunning test {case_id}/25...")

    try:
        token_response = requests.post(
            f"{BASE_URL}/api/eval/token",
            json=profile_payload,
            timeout=30
        )
        token_response.raise_for_status()
        token = token_response.json()["token"]

        chat_response = requests.post(
            f"{BASE_URL}/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "message": item["text"],
                "history": []
            },
            timeout=180
        )
        chat_response.raise_for_status()

        answer = chat_response.json()["response"]

        result = {
            "id": case_id,
            "profile": profile_payload,
            "request": item["text"],
            "expected": item["expect"],
            "actual_response": answer,
            "api_status": "success"
        }

        print("API: SUCCESS")
        print("Response:", answer)

    except Exception as e:
        result = {
            "id": case_id,
            "request": item["text"],
            "expected": item["expect"],
            "api_status": "error",
            "error": str(e)
        }
        print("API: ERROR", e)

    results.append(result)
    if case_id != intents[24]["id"]:
        print("Waiting 20 seconds to avoid Gemini API rate limits...")
        time.sleep(20)

    with open(OUTPUT_FILE, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

print("\nEvaluation run completed.")
print("Successful API calls:", sum(r["api_status"] == "success" for r in results))
print("Failed API calls:", sum(r["api_status"] == "error" for r in results))
print("Results saved to:", OUTPUT_FILE)
