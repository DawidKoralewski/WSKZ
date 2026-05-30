# AI Message Router PoC

Proof of Concept microservice that accepts an unstructured user message, sends it to a local Ollama LLM, lets the AI agent choose the correct department, and sends an email through a dedicated `send_email` tool.

The project is fully containerized and can be started with:

```bash
docker compose up -d --build
```

## Goal

The application acts as an intelligent message router.

It receives a request containing:

- the original sender email,
- an unstructured text message.

Then it uses a local LLM running in Ollama to decide which department should receive the message. The AI agent must use a dedicated tool/function call named `send_email` to send the routed email.

The email is captured by MailHog, so no real emails are sent.

## Architecture

The project runs fully in Docker Compose.

Services:

- `api` - Python/FastAPI service exposing the HTTP API and Swagger documentation.
- `ollama` - local LLM engine.
- `ollama-pull` - one-shot container that downloads the configured Ollama model.
- `mailhog` - SMTP test server and web UI for captured emails.

Flow:

```text
User
  |
  | POST /api/v1/messages/route
  v
FastAPI API
  |
  | Request to Ollama with tool definition
  v
Ollama LLM
  |
  | Tool call: send_email(...)
  v
FastAPI executes the tool
  |
  | SMTP
  v
MailHog
```

## Technology choices

### Python + FastAPI

FastAPI was selected because it provides:

- simple HTTP API implementation,
- Pydantic-based request validation,
- automatic OpenAPI generation,
- easy Swagger UI exposure under `/api/v1/docs`.

### Ollama

Ollama is used as the local LLM runtime. The model runs inside a container and is downloaded automatically by the `ollama-pull` service.

The default model is:

```text
qwen3:4b
```

The model can be changed in `docker-compose.yml`.

### MailHog

MailHog is used as a local SMTP testing tool. It captures outgoing emails and exposes them through a web interface.

No real emails are sent.

## Project structure

```text
.
├── docker-compose.yml
├── README.md
└── api
    ├── Dockerfile
    ├── requirements.txt
    └── app
        ├── __init__.py
        ├── main.py
        ├── schemas.py
        ├── config.py
        ├── agent.py
        └── email_tool.py
```

## Requirements

- Docker
- Docker Compose

## Running the project

Start all services:

```bash
docker compose up -d --build
```

The first startup may take longer because the `ollama-pull` container downloads the configured LLM model.

Check service status:

```bash
docker compose ps
```

Expected services:

```text
ai-router-api
ai-router-ollama
ai-router-mailhog
ai-router-ollama-pull
```

The `ai-router-ollama-pull` container should finish successfully and exit with code `0`.

## Available URLs

API:

```text
http://localhost:8000
```

Swagger/OpenAPI documentation:

```text
http://localhost:8000/api/v1/docs
```

MailHog web UI:

```text
http://localhost:8025
```

Ollama API:

```text
http://localhost:11434
```

## API endpoint

### Route message

```http
POST /api/v1/messages/route
```

Request body:

```json
{
  "email": "jan.nowak@example.com",
  "message": "Nie działa mi komputer"
}
```

Fields:

- `email` - original sender email address. It is used as the `Reply-To` header.
- `message` - unstructured message that should be analyzed and routed by the AI agent.

Example response:

```json
{
  "status": "sent",
  "recipient": "help-desk@example.com",
  "reply_to": "jan.nowak@example.com",
  "subject": "Problem with computer access",
  "tool_called": "send_email"
}
```

## Example cURL request

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "jan.nowak@example.com",
    "message": "Nie działa mi komputer i nie mogę zalogować się do VPN"
  }'
```

After sending the request, open MailHog:

```text
http://localhost:8025
```

The captured email should contain:

- correct `To` department address,
- `Reply-To` equal to the original request email,
- body with the original message and routing reason.

## Routing rules

Allowed recipients:

```text
human-resources@example.com
help-desk@example.com
it@example.com
kadry@example.com
other@example.com
```

Routing meaning:

### `help-desk@example.com`

Used for end-user support issues, for example:

- broken computer,
- laptop problems,
- printer problems,
- password reset,
- account access,
- VPN issues,
- Teams issues,
- workstation problems.

Example:

```text
Nie działa mi komputer i nie mogę zalogować się do VPN.
```

Expected recipient:

```text
help-desk@example.com
```

### `it@example.com`

Used for technical, system, infrastructure or application topics, for example:

- servers,
- APIs,
- integrations,
- production systems,
- deployments,
- application errors,
- infrastructure incidents.

Example:

```text
Integracja API zwraca błąd 500 na produkcji.
```

Expected recipient:

```text
it@example.com
```

### `kadry@example.com`

Used for employee administration topics, for example:

- vacation,
- leave requests,
- absence,
- payroll,
- employment documents,
- contracts.

Example:

```text
Chciałabym zgłosić urlop na jutro.
```

Expected recipient:

```text
kadry@example.com
```

### `human-resources@example.com`

Used for HR-related process topics, for example:

- recruitment,
- onboarding,
- benefits,
- training,
- candidate communication,
- hiring process.

Example:

```text
Chciałbym zapytać o status rekrutacji.
```

Expected recipient:

```text
human-resources@example.com
```

### `other@example.com`

Used as a fallback when the message is unclear or does not match any department.

Example:

```text
Mam pytanie o parking dla gości.
```

Expected recipient:

```text
other@example.com
```

## Manual test scenarios

### Help desk

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "jan.nowak@example.com",
    "message": "Nie działa mi komputer i nie mogę zalogować się do VPN"
  }'
```

Expected recipient:

```text
help-desk@example.com
```

### IT

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "dev@example.com",
    "message": "Integracja API zwraca błąd 500 na produkcji"
  }'
```

Expected recipient:

```text
it@example.com
```

### Employee administration

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "anna@example.com",
    "message": "Chciałabym zgłosić urlop na jutro"
  }'
```

Expected recipient:

```text
kadry@example.com
```

### Human resources

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "candidate@example.com",
    "message": "Chciałbym zapytać o status rekrutacji"
  }'
```

Expected recipient:

```text
human-resources@example.com
```

### Fallback

```bash
curl -X POST http://localhost:8000/api/v1/messages/route \
  -H "Content-Type: application/json" \
  -d '{
    "email": "random@example.com",
    "message": "Mam pytanie o parking dla gości"
  }'
```

Expected recipient:

```text
other@example.com
```

## Important implementation details

The AI agent is instructed to call the `send_email` tool exactly once.

The API validates the tool arguments before sending the email:

- the selected recipient must be one of the allowed department addresses,
- the email subject cannot be empty,
- the email body cannot be empty,
- the final `Reply-To` header is forced to match the original sender email from the request.

This means the model can choose the route, but the API still protects the system from unsupported or unsafe recipients.

## Environment variables

Configured in `docker-compose.yml`:

```text
OLLAMA_URL=http://ollama:11434
OLLAMA_MODEL=qwen3:4b
SMTP_HOST=mailhog
SMTP_PORT=1025
APP_FROM_EMAIL=router@example.com
```

## Checking logs

API logs:

```bash
docker compose logs api
```

Ollama logs:

```bash
docker compose logs ollama
```

Model download logs:

```bash
docker compose logs ollama-pull
```

MailHog logs:

```bash
docker compose logs mailhog
```

## Stopping the project

Stop containers:

```bash
docker compose down
```

Stop containers and remove the Ollama model volume:

```bash
docker compose down -v
```

## Troubleshooting

### API does not start

Check logs:

```bash
docker compose logs api
```

Common causes:

- Ollama model was not downloaded yet,
- Ollama service is still starting,
- Python dependencies failed to install.

### Ollama model download takes a long time

The first startup downloads the configured model. This is expected.

Check download logs:

```bash
docker compose logs ollama-pull
```

### No email appears in MailHog

Check:

- API response status,
- MailHog UI at `http://localhost:8025`,
- API logs,
- whether `SMTP_HOST` is set to `mailhog`,
- whether `SMTP_PORT` is set to `1025`.

### Model selected a wrong department

This is possible in a PoC because routing is done by a local LLM.

The prompt in `api/app/agent.py` contains the routing rules and can be adjusted with more examples if needed.

## Acceptance criteria coverage

This PoC covers the required acceptance criteria:

- `docker compose up -d --build` starts the API, MailHog and Ollama.
- The API exposes Swagger documentation under `/api/v1/docs`.
- The repository contains this `README.md` with setup and testing instructions.
- Sending a request to the API triggers LLM-based message analysis.
- The AI agent uses a dedicated `send_email` tool call.
- The email is captured in MailHog.
- The captured email is addressed to one of the allowed departments.
- The captured email contains the correct `Reply-To` header.