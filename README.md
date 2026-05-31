# Automação Portal Goiás - Sagres Educa

Script que completa automaticamente as atividades do Portal Net Escola (Sagres Educa) — Desafio Crescer, Estudos Básicos, Letramento Digital, Pensamento Computacional e todas as outras seções.

## Como funciona

1. Faz login no portal automaticamente
2. Navega até a seção escolhida (Desafio Crescer, Estudos Básicos, etc)
3. Mapeia todas as matérias e identifica atividades pendentes
4. Pula os vídeos/aulas instantaneamente
5. Extrai as respostas corretas direto do JSON embutido na página (H5P)
6. Marca as alternativas e avança até concluir cada atividade
7. Ao terminar uma seção, mostra menu pra escolher a próxima

## Requisitos

- Python 3.11+
- Conexão com internet

## Instalação

```bash
pip install -r requirements.txt
playwright install chromium
```

## Configuração

Copie `.env.example` para `.env` e preencha:

```env
PORTAL_USER=seu_usuario_ou_cpf
PORTAL_PASS=sua_senha
```

Opcional — se quiser usar IA (Groq) como fallback pra questões sem JSON:

```env
GROQ_API_KEY=sua_key_do_groq
```

## Uso

```bash
python main.py
```

O script abre o navegador, faz login, completa o Desafio Crescer e depois pergunta qual seção fazer em seguida.

## Observações

- Não mexa no navegador enquanto o script estiver rodando
- As respostas vêm do próprio HTML da página, sem depender de serviço externo
- Funciona pra qualquer seção da barra lateral do portal
