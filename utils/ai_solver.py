import requests
from config import GROQ_API_KEY

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "llama-3.3-70b-versatile"


def test_api() -> bool:
    try:
        resp = requests.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={"model": MODEL, "messages": [{"role": "user", "content": "Responda apenas: OK"}], "max_tokens": 10},
            timeout=15,
        )
        if resp.status_code == 200:
            text = resp.json()["choices"][0]["message"]["content"]
            return "OK" in text.upper()
        else:
            print(f"  [✗] Erro {resp.status_code}: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"  [✗] Erro: {e}")
        return False


def solve_question(pergunta: str, alternativas: str) -> str:
    prompt = f"""Você é um assistente que responde questões de múltipla escolha de atividades escolares.

Pergunta: {pergunta}

Alternativas:
{alternativas}

Analise a pergunta e as alternativas. Responda APENAS com a letra da alternativa correta (A, B, C, D ou E). Nada mais, só a letra."""

    resp = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": 5, "temperature": 0.1},
        timeout=15,
    )
    if resp.status_code != 200:
        raise Exception(f"Groq erro {resp.status_code}: {resp.text[:200]}")
    return resp.json()["choices"][0]["message"]["content"].strip().upper()[0]
