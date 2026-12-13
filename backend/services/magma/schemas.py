from pydantic import BaseModel, Field


class MagmaAuthResponse(BaseModel):
    """Response schema untuk POST /api/login/stakeholder sesuai kontrak MAGMA Open API v2."""

    token: str = Field(..., min_length=1)
    type: str = Field(default="Bearer")
    days_remaining: int | None = None
    expired_at: str = Field(..., min_length=1)
