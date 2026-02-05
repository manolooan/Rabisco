# Chama Rabisco (Discord Bot)

Bot completo de atendimento para comissões de ilustração do servidor **Studio Doodling**, com fluxo guiado por tickets via componentes do Discord (buttons/selects/modals), i18n PT/EN e persistência em JSON.

## 1) Estrutura de pastas

```txt
Rabisco/
├─ data/
│  └─ tickets.json                # criado automaticamente
├─ src/
│  ├─ cogs/
│  │  ├─ __init__.py
│  │  └─ tickets.py               # slash commands + lógica de ticket
│  ├─ models/
│  │  ├─ __init__.py
│  │  └─ ticket_state.py          # dataclass TicketState
│  ├─ services/
│  │  ├─ __init__.py
│  │  ├─ ticket_store.py          # persistência JSON + cache
│  │  └─ transcript.py            # transcript de fechamento
│  ├─ views/
│  │  ├─ __init__.py
│  │  └─ ticket_views.py          # views/buttons/selects/modals
│  ├─ __init__.py
│  ├─ config.py                   # leitura de variáveis .env
│  ├─ i18n.py                     # textos multilíngues centralizados
│  └─ main.py                     # entrypoint do bot
├─ .env.example
├─ requirements.txt
└─ README.md
```

## 2) Funcionalidades implementadas

- Slash commands:
  - `/painel-ticket` para publicar painel com botão **🎫 Abrir Ticket**
  - `/setup` para sincronizar comandos no servidor.
- 1 ticket ativo por usuário.
- Permissões do canal: apenas autor + suporte + bot.
- Fluxo completo de atendimento:
  - Etapa 0: idioma
  - Etapa A: tipo de arte
  - Etapa B: artista em mente?
  - Etapa C: escolher artista (se aplicável)
  - Etapa D: prazo
  - Etapa E: orçamento (+ modal quando "tenho orçamento")
  - Etapa F: modal final com descrição/referências/observações
- Resumo final em embed + pin + ping do suporte.
- Controles no ticket:
  - Editar respostas (reiniciar ou escolher etapa)
  - Finalizar e chamar equipe
  - Fechar ticket (autor ou suporte)
- Fechamento:
  - Log no canal de logs
  - Transcript das últimas 50 mensagens em `.txt`
  - Exclusão do canal após 10 segundos.
- Persistência local:
  - `data/tickets.json`
  - cache em memória via `TicketStore`.
- i18n central em `src/i18n.py`.

## 3) Instalação e execução

### Requisitos
- Python **3.11+**
- Um bot no Discord Developer Portal

### Passo a passo

1. Clone o projeto e entre na pasta.
2. Crie e ative ambiente virtual:

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate    # Windows PowerShell
```

3. Instale dependências:

```bash
pip install -r requirements.txt
```

4. Configure `.env`:

```bash
cp .env.example .env
```

Preencha:
- `TOKEN`
- `GUILD_ID`
- `SUPPORT_ROLE_ID`
- `TICKETS_CATEGORY_ID`
- `LOG_CHANNEL_ID`

5. Execute o bot:

```bash
python -m src.main
```

## 4) Como criar/configurar o bot no Discord Developer Portal

1. Acesse: <https://discord.com/developers/applications>
2. Clique em **New Application** e dê o nome `Chama Rabisco`.
3. Vá em **Bot** > **Add Bot**.
4. Em **Privileged Gateway Intents**, não é necessário habilitar intents privilegiadas para esta versão.
5. Copie o **Token** e coloque no `.env`.
6. Em **OAuth2 > URL Generator**:
   - Scopes: `bot`, `applications.commands`
   - Bot permissions sugeridas:
     - Manage Channels
     - View Channels
     - Send Messages
     - Manage Messages
     - Read Message History
     - Embed Links
     - Attach Files
7. Abra a URL gerada e convide o bot ao servidor.

## 5) Como obter IDs no Discord

1. Abra **Configurações > Avançado > Developer Mode**.
2. Clique com botão direito em servidor/canal/cargo > **Copiar ID**.
3. Use:
   - `GUILD_ID`: ID do servidor Studio Doodling
   - `SUPPORT_ROLE_ID`: ID do cargo da equipe
   - `TICKETS_CATEGORY_ID`: categoria onde tickets serão criados
   - `LOG_CHANNEL_ID`: canal de logs

## 6) Intents utilizados (mínimos)

- `guilds = True` (slash commands/interactions)
- `guild_messages = True` (histórico para transcript)

Sem `message_content` e sem intents privilegiadas.

## 7) Sugestão de deploy

Você pode rodar em:
- Railway
- Render
- VPS (Ubuntu + systemd)
- Docker

Recomendação: manter `data/tickets.json` em volume persistente se usar container.

## 8) Observações de UX/validação

- Componentes fora de ordem: resposta ephemeral pedindo para seguir etapa atual.
- Campos obrigatórios exigidos em select/modal.
- Timeout de view envia botão para retomar atendimento.

