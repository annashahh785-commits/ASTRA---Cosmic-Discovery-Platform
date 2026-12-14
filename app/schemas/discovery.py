from datetime import date as DateType
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class DiscoverySource(str, Enum):
    NASA = "NASA"
    ESA = "ESA"


class DiscoverySchema(BaseModel):
    id: str
    title: str
    description: str
    image_url: Optional[str] = None
    source: DiscoverySource
    date: Optional[DateType] = None
    source_url: Optional[str] = None
    image_credit: Optional[str] = None
    media_type: str = "image"
