# ══════════════════════════════════════════════════════════════════════════════
# jarvis_master_classifier.py — JARVIS como Orquestador Maestro
# CAPA 1: Clasificación única y autorizada por Jarvis
# ══════════════════════════════════════════════════════════════════════════════

import asyncio
import aiohttp
import json
import time
import os

JARVIS_API_KEY = os.environ.get("JARVIS_API_KEY", "")

class JarvisMasterClassifier:
    """
    JARVIS es el ÚNICO clasificador y orquestador.
    Retorna: {
        "categoria": "CONVERSACION|BUSQUEDA|COMANDO|NAVEGACION|UBICACION",
        "intent": "send_message|make_call|navigate|...",
        "params_sugeridos": {...},
        "requires_validation": True/False,
        "rescate_clave": "send_message_jarvis|make_call_jarvis|...",
        "confianza": 0.85,
        "razon": "jarvis_classification"
    }
    """

    def __init__(self):
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "meta-llama/llama-4-scout-17b-16e-instruct"  # Fast y confiable
        self.max_retries = 2

    async def _call_api(self, system: str, user_prompt: str, json_mode: bool = True) -> str:
        """Llamada única a Jarvis con manejo de errores."""
        if not JARVIS_API_KEY or not JARVIS_API_KEY.strip().startswith("gsk_"):
            return ""

        headers = {
            "Authorization": f"Bearer {JARVIS_API_KEY.strip()}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": 500,
            "temperature": 0.1,
            "top_p": 1.0,
        }

        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(self.api_url, headers=headers, json=payload, timeout=10) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            return data["choices"][0]["message"]["content"].strip()
                        elif resp.status == 429:  # Rate limit
                            await asyncio.sleep(2 ** attempt)
                            continue
                        else:
                            return ""
            except asyncio.TimeoutError:
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
                    continue
                return ""
            except Exception as e:
                print(f"[Jarvis] Error: {e}")
                return ""
        return ""

    async def classify(self, texto: str, metadata: dict = None, history: list = None) -> dict:
        """
        CAPA 1: JARVIS clasifica y retorna intent + parámetros sugeridos.
        
        Responde con JSON con estructura:
        {
            "categoria": "CONVERSACION",
            "intent": "send_message",
            "params": {"contact": "Juan", "message": "Hola"},
            "requires_validation": True,
            "confianza": 0.95,
            "razon": "patron_claro"
        }
        """
        metadata = metadata or {}
        texto_lower = texto.lower()

        # ─── CONTEXT ───────────────────────────────────────────────────────────
        historial_ctx = ""
        if history:
            historial_ctx = "\n".join([f"{m.get('role','')}: {m.get('content','')[:50]}" for m in history[-5:]])

        system_prompt = """Eres el CLASIFICADOR MAESTRO de Nexus. Tu única responsabilidad es:

1. Analizar el texto del usuario
2. Retornar SOLO JSON válido (sin markdown, sin explicaciones)
3. Clasificar en UNA categoría real (CONVERSACION, BUSQUEDA, COMANDO, NAVEGACION, UBICACION)
4. Extraer el INTENT específico (send_message, make_call, navigate, etc.)
5. Extraer PARÁMETROS iniciales si están claros en el texto
6. Indicar si necesita validación por rescates

RESPONDE SIEMPRE CON ESTE JSON (VÁLIDO):
{
    "categoria": "CONVERSACION|BUSQUEDA|COMANDO|NAVEGACION|UBICACION",
    "intent": "string",
    "params": {},
    "requires_validation": true/false,
    "confianza": 0.0-1.0,
    "razon": "string"
}

REGLAS:
- Si es saludo (hola, buenas, hey) → categoria=CONVERSACION, intent=greet
- Si pregunta qué hora/fecha → categoria=COMANDO, intent=query_time|query_date
- Si pide navegación (llévame, navega) → categoria=NAVEGACION, intent=navigate
- Si busca información (qué es, quién es) → categoria=BUSQUEDA, intent=web_search
- Si pregunta ubicación → categoria=UBICACION, intent=query_location
- Si pide acción (llamar, enviar, abrir) → categoria=COMANDO, intent=make_call|send_message|open_app, etc.
- Si dice "cancelar" → categoria=COMANDO, intent=cancel_action
- Si dice "volver atrás" → categoria=COMANDO, intent=go_back
- Si es selfie/foto → categoria=COMANDO, intent=take_selfie|take_photo
- Si es screenshot → categoria=COMANDO, intent=take_screenshot
- Si es alarma/timer → categoria=COMANDO, intent=set_alarm|set_timer
- Si es volumen/brillo → categoria=COMANDO, intent=adjust_volume|adjust_brightness
- Si es swipe → categoria=COMANDO, intent=swipe_left|swipe_right|swipe_up|swipe_down
- Si es notificaciones → categoria=COMANDO, intent=read_notifications

EXTRAE PARÁMETROS CUANDO SEAN OBVIOS:
- contact: para llamadas/mensajes
- message: para mensajes
- destination: para navegación
- query: para búsquedas
- hour, minute: para alarmas
- percent: para volumen/brillo
- direction: para swipe/scroll
"""

        user_prompt = f"""Texto: "{texto}"

{f"Historial: {historial_ctx}" if historial_ctx else ""}
{f"Ubicación: {metadata.get('lat')}, {metadata.get('lon')}" if metadata.get('lat') else ""}
{f"App activa: {metadata.get('packageName', '')}" if metadata.get('packageName') else ""}

Clasifica ahora. RESPONDE SOLO JSON."""

        response = await self._call_api(system_prompt, user_prompt)

        if not response:
            return {
                "categoria": "COMANDO",
                "intent": "unknown",
                "params": {},
                "requires_validation": False,
                "confianza": 0.0,
                "razon": "jarvis_timeout"
            }

        # Limpiar markdown si viene
        response = response.replace("```json", "").replace("```", "").strip()

        try:
            resultado = json.loads(response)
            resultado["razon"] = resultado.get("razon", "jarvis_classification")
            return resultado
        except json.JSONDecodeError:
            print(f"[Jarvis] JSON inválido: {response[:100]}")
            return {
                "categoria": "COMANDO",
                "intent": "unknown",
                "params": {},
                "requires_validation": False,
                "confianza": 0.3,
                "razon": "jarvis_json_error"
            }

    async def refine_params(self, texto: str, intent: str, params_iniciales: dict) -> dict:
        """
        VALIDACIÓN: Si require_validation=True, Jarvis refina los parámetros.
        """
        system = f"""Refina y valida parámetros para intent={intent}.
RETORNA JSON con parámetros completos y validados.
{{
    "contact": "nombre_limpio" o null,
    "message": "texto_limpio" o null,
    "destination": "lugar_limpio" o null,
    "query": "búsqueda_limpia" o null,
    "hour": número o null,
    "minute": número o null,
    "percent": número 0-100 o null,
    "direction": "up|down|left|right" o null,
    "app": "nombre" o null,
    "válido": true/false,
    "razón": "string"
}}"""

        user = f'Intent: {intent}\nTexto: "{texto}"\nParams iniciales: {json.dumps(params_iniciales)}'
        response = await self._call_api(system, user)

        if not response:
            return {"válido": False, "razón": "timeout"}

        response = response.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(response)
        except:
            return {"válido": False, "razón": "invalid_json"}


# Instancia global
jarvis_master = JarvisMasterClassifier()