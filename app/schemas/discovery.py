from datetime import date as DateType
from typing import Optional

from pydantic import BaseModel, ConfigDict


class DiscoverySchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str
    description: str = ""
    image_url: Optional[str] = None
    source: str
    date: Optional[DateType] = None
    source_url: Optional[str] = None
    image_credit: Optional[str] = None
    category: str = "general"
    content_type: str = "news"
    publisher_type: str = "official"
