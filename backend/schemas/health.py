from datetime import datetime
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Schema respons untuk endpoint health check."""

    status: str = Field(..., examples=["ok"])
    app_name: str = Field(..., examples=["Volcanic Ash Prediction API"])
    version: str = Field(..., examples=["0.1.0"])
    environment: str = Field(..., examples=["development"])
    timestamp: datetime
