import httpx
from app.config import settings

async def query_llm(prompt: str, system: str = "") -> str:
    payload = {
        "model": "qwen2.5:7b",
        "prompt": prompt,
        "system": system,
        "stream": False
    }
    # Оптимизирован таймаут до 15 секунд для предотвращения зависания бота
    async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
        try:
            url = settings.OLLAMA_URL.replace("localhost", "127.0.0.1")
            response = await client.post(f"{url}/api/generate", json=payload)
            if response.status_code == 200:
                return response.json().get("response", "")
            return f"Error: Status {response.status_code} - {response.text}"
        except Exception as e:
            return f"Ollama Connection Error: {repr(e)}"
