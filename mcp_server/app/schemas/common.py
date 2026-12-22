from pydantic import BaseModel, ConfigDict, Field


class ToolError(BaseModel):
    code: str
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class ToolOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ok: bool = True
    error: ToolError | None = None
