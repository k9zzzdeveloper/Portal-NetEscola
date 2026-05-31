import os
from dotenv import load_dotenv

load_dotenv()

PORTAL_USER = os.getenv("PORTAL_USER", "")
PORTAL_PASS = os.getenv("PORTAL_PASS", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

PORTAL_URL = "https://portalnetescola.educacao.go.gov.br"
