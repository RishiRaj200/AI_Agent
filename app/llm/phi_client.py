import requests
from app.core.config import settings

def ask_phi(prompt, num_predict=60):
    response = requests.post(
        settings.OLLAMA_URL,
        json={
            "model": "phi",
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0,
                "num_predict": num_predict
            }
        }
    )
    return response.json()["response"]