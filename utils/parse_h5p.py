"""Script temporário para analisar o HTML do H5P e encontrar as respostas."""
import re
import json

with open('debug_pages/no_h5p_Fase_1_-_Tese_n.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Abordagem: encontra "jsonContent":" e pega tudo até a próxima " não escapada
idx = html.find('"jsonContent":"')
if idx < 0:
    print("No jsonContent found")
    exit()

start = idx + len('"jsonContent":"')

# Percorre char a char procurando o fim da string
i = start
while i < len(html):
    if html[i] == '\\' and i + 1 < len(html):
        i += 2  # pula escape
        continue
    if html[i] == '"':
        break
    i += 1

raw = html[start:i]
print(f"Raw jsonContent length: {len(raw)}")

# Decode unicode escapes
decoded = raw.encode('utf-8').decode('unicode_escape')
print(f"Decoded length: {len(decoded)}")

# Parse como JSON
try:
    data = json.loads(decoded)
    print(f"Top keys: {list(data.keys())[:15]}")

    if 'answers' in data:
        print(f"\n=== ANSWERS ({len(data['answers'])}) ===")
        for i, a in enumerate(data['answers']):
            text = re.sub(r'<[^>]+>', '', a.get('text', '')).strip()
            correct = a.get('correct', False)
            print(f"  {chr(65+i)}) {text} {'<-- CORRETA' if correct else ''}")

    if 'question' in data:
        q = re.sub(r'<[^>]+>', '', data['question']).strip()
        q = re.sub(r'\s+', ' ', q)
        print(f"\n=== QUESTION ===\n  {q[:400]}")

    if 'behaviour' in data:
        print(f"\n=== BEHAVIOUR ===")
        print(f"  {data['behaviour']}")

except json.JSONDecodeError as e:
    print(f"JSON parse error: {e}")
    print(f"First 500 chars: {decoded[:500]}")
