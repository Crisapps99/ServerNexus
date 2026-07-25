# ══════════════════════════════════════════════════════════════════════════════
# schemas.py  —  Modelos de datos Pydantic y caché
# ══════════════════════════════════════════════════════════════════════════════

import re
from typing import Optional, List
from pydantic import BaseModel
from cachetools import TTLCache


class ElementoDetallado(BaseModel):
    id: str = ""; text: str = ""; content_description: str = ""
    view_id: str = ""; class_name: str = ""
    x: int = 0; y: int = 0; bounds: dict = {}
    clickable: bool = False; editable: bool = False; scrollable: bool = False
    checkable: bool = False; checked: bool = False; long_clickable: bool = False
    type: str = "unknown"; importance: int = 0; actions: list = []
    parent_text: Optional[str] = None; sibling_texts: list = []
    visibility: str = "visible"


class JarvisRequest(BaseModel):
    texto: str
    contexto: List[str] = []
    contexto_detallado: List[ElementoDetallado] = []
    metadata: dict = {}


class JarvisAndroidResponse(BaseModel):
    success: bool
    mode: str
    action: Optional[str] = None
    response_text: str
    payload: Optional[List[dict]] = None
    confidence: Optional[float] = None


response_cache = TTLCache(maxsize=2000, ttl=600)


def normalize_text(text: str) -> str:
    normalized = re.sub(r'[^\w\s]', '', text.lower())
    return re.sub(r'\s+', ' ', normalized).strip()