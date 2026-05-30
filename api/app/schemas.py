from pydantic import BaseModel, EmailStr, Field


class RouteMessageRequest(BaseModel):
    email: EmailStr = Field(
        ...,
        description="Original sender email. It will be used as the Reply-To header.",
        examples=["jan.nowak@example.com"],
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Unstructured message that should be routed by the AI agent.",
        examples=["Nie działa mi komputer"],
    )


class RouteMessageResponse(BaseModel):
    status: str
    recipient: str
    reply_to: str
    subject: str
    tool_called: str