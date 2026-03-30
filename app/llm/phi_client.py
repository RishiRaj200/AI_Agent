import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "phi"  # or "phi3" / "phi3:mini" depending on what you pulled


def ask_phi(prompt: str, system: str = "", num_predict: int = 200) -> str:
    """
    Send a prompt to the local Phi model via Ollama's /api/chat endpoint.
    Using the chat endpoint (with roles) gives much better instruction-following
    than the raw /api/generate endpoint.
    """
    messages = []

    if system:
        messages.append({"role": "system", "content": system})

    messages.append({"role": "user", "content": prompt})

    try:
        res = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": messages,
                "stream": False,
                "options": {
                    "num_predict": num_predict,
                    "temperature": 0.0,       # deterministic — critical for JSON output
                    "top_p": 1.0,
                    "repeat_penalty": 1.1,
                },
            },
            timeout=60,
        )
        res.raise_for_status()
        data = res.json()
        return data.get("message", {}).get("content", "").strip()

    except requests.exceptions.Timeout:
        print("Phi request timed out.")
        return ""
    except Exception as e:
        print(f"Phi request error: {e}")
        return ""