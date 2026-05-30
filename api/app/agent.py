import json
from typing import Any

import httpx

from app.config import ALLOWED_RECIPIENTS, settings
from app.email_tool import EmailToolError, send_email


class AgentError(Exception):
    pass


SYSTEM_PROMPT = """
You are an AI email routing agent.

Your job is to analyze the user's message and route it to exactly one department.
You must call the available tool named send_email exactly once.
Do not answer with plain text. Use the tool call.

Allowed recipients:
- human-resources@example.com
- help-desk@example.com
- it@example.com
- kadry@example.com
- other@example.com

Routing rules:
- help-desk@example.com: end-user support issues, broken computer, laptop, printer, password reset, account access, Teams, VPN, workstation problems.
- it@example.com: technical/system/infrastructure topics, servers, APIs, integrations, production systems, deployments, application errors.
- kadry@example.com: vacation, leave requests, absence, payroll, employment documents, contracts, employee administration.
- human-resources@example.com: recruitment, onboarding, benefits, trainings, HR processes, candidate or hiring topics.
- other@example.com: use this only when the message is unclear or does not match any department.

The email subject should be short and useful.
The email body should contain:
- original sender email,
- original message,
- selected department,
- short routing reason.
The Reply-To value must be the original sender email from the request.
""".strip()


SEND_EMAIL_TOOL = {
    "type": "function",
    "function": {
        "name": "send_email",
        "description": "Send an email to the selected department after routing the user's message.",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {
                    "type": "string",
                    "description": "Target department email. Must be one of the allowed recipients.",
                    "enum": sorted(ALLOWED_RECIPIENTS),
                },
                "reply_to": {
                    "type": "string",
                    "description": "Original sender email used as the Reply-To header.",
                },
                "subject": {
                    "type": "string",
                    "description": "Short email subject.",
                },
                "body": {
                    "type": "string",
                    "description": "Email body with original message and routing reason.",
                },
            },
            "required": ["to", "reply_to", "subject", "body"],
        },
    },
}


def _parse_arguments(raw_arguments: Any) -> dict[str, Any]:
    if isinstance(raw_arguments, dict):
        return raw_arguments

    if isinstance(raw_arguments, str):
        try:
            parsed = json.loads(raw_arguments)
        except json.JSONDecodeError as exc:
            raise AgentError(f"Tool arguments are not valid JSON: {raw_arguments}") from exc

        if isinstance(parsed, dict):
            return parsed

    raise AgentError(f"Unsupported tool arguments format: {type(raw_arguments).__name__}")


def _extract_send_email_tool_call(ollama_response: dict[str, Any]) -> dict[str, Any]:
    message = ollama_response.get("message", {})
    tool_calls = message.get("tool_calls") or ollama_response.get("tool_calls") or []

    if not tool_calls:
        raise AgentError(f"Model did not call the required send_email tool. Response: {ollama_response}")

    for call in tool_calls:
        function_data = call.get("function", call)
        function_name = function_data.get("name")

        if function_name != "send_email":
            continue

        return _parse_arguments(function_data.get("arguments", {}))

    raise AgentError(f"Model returned tool calls, but none of them called send_email: {tool_calls}")


def _validate_tool_arguments(arguments: dict[str, Any], sender_email: str) -> tuple[str, str, str]:
    recipient = str(arguments.get("to", "")).strip()
    reply_to = str(arguments.get("reply_to", "")).strip()
    subject = str(arguments.get("subject", "")).strip()
    body = str(arguments.get("body", "")).strip()

    if recipient not in ALLOWED_RECIPIENTS:
        raise AgentError(f"Model selected an unsupported recipient: {recipient}")

    if not subject:
        raise AgentError("Model returned an empty email subject.")

    if not body:
        raise AgentError("Model returned an empty email body.")

    if reply_to.lower() != sender_email.lower():
        # Security guard: Reply-To must always be the sender from the original request.
        reply_to = sender_email

    return recipient, subject, body


async def route_message_with_agent(*, sender_email: str, user_message: str) -> dict[str, str]:
    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Original sender email: {sender_email}\n"
                    f"Original message: {user_message}"
                ),
            },
        ],
        "tools": [SEND_EMAIL_TOOL],
        "options": {
            "temperature": 0
        },
    }

    try:
        timeout = httpx.Timeout(
            timeout=600.0,
            connect=10.0,
            read=600.0,
            write=30.0,
            pool=10.0,
        )

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"{settings.ollama_url}/api/chat", json=payload)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AgentError(f"Failed to communicate with Ollama: {repr(exc)}") from exc

    ollama_response = response.json()
    arguments = _extract_send_email_tool_call(ollama_response)
    recipient, subject, body = _validate_tool_arguments(arguments, sender_email)

    try:
        send_email(
            to=recipient,
            reply_to=sender_email,
            subject=subject,
            body=body,
        )
    except EmailToolError as exc:
        raise AgentError(str(exc)) from exc

    return {
        "status": "sent",
        "recipient": recipient,
        "reply_to": sender_email,
        "subject": subject,
        "tool_called": "send_email",
    }