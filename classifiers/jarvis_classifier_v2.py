# jarvis_classifier_v2.py — CON JSON SCHEMA (STRUCTURED OUTPUTS) Y LOGS DETALLADOS

import asyncio
import json
import time
import aiohttp
import os

from core.config_and_helpers import INTENTS_SOPORTADOS

JARVIS_API_KEY = os.environ.get("GROQ_API_KEY", "")
print(f"[Jarvis] JARVIS_API_KEY presente: {bool(JARVIS_API_KEY)}")
if JARVIS_API_KEY:
    print(f"[Jarvis] Prefijo: {JARVIS_API_KEY[:8]}...")

class JarvisClassifierV2:
    def __init__(self):
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"
        # CAMBIA EL MODELO: este soporta JSON Schema
        self.model = "meta-llama/llama-4-scout-17b-16e-instruct"  # o "mixtral-8x7b-32768"
        self.max_retries = 2
        print(f"[Jarvis] Modelo: {self.model}")

    async def _call_api(self, system: str, user_prompt: str) -> str:
        if not JARVIS_API_KEY or not JARVIS_API_KEY.strip().startswith("gsk_"):
            print("[Jarvis] Clave API inválida o ausente")
            return ""

        headers = {
            "Authorization": f"Bearer {JARVIS_API_KEY.strip()}",
            "Content-Type": "application/json"
        }

        # JSON Schema
        json_schema = {
            "name": "nexus_classification",
            "schema": {
                "type": "object",
                "properties": {
                    "categoria": {
                        "type": "string",
                        "enum": ["CONVERSACION", "BUSQUEDA", "COMANDO", "NAVEGACION", "UBICACION"],
                        "description": "Categoría principal del texto"
                    },
                    "intent": {
                        "type": "string",
                        "enum": INTENTS_SOPORTADOS,
                        "description": "Intent específico a ejecutar"
                    },
                    "params": {
                        "type": "object",
                        "description": "Parámetros extraídos del texto",
                        "additionalProperties": True
                    },
                    "confianza": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 1.0,
                        "description": "Confianza en la clasificación"
                    },
                    "requiere_rescate": {
                        "type": "boolean",
                        "description": "Si necesita validación adicional"
                    },
                    "razonamiento": {
                        "type": "string",
                        "description": "Breve explicación de la decisión"
                    }
                },
                "required": ["categoria", "intent", "confianza"],
                "additionalProperties": False
            }
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": 600,
            "temperature": 0.1,
            "top_p": 1.0,
            "response_format": {
                "type": "json_schema",
                "json_schema": json_schema
            }
        }

      

        for attempt in range(self.max_retries):
            try:
                t0 = time.time()
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        self.api_url,
                        headers=headers,
                        json=payload,
                        timeout=30  # Aumentado a 30s
                    ) as resp:
                        elapsed = (time.time() - t0) * 1000
                        print(f"[Jarvis] Respuesta en {elapsed:.0f}ms, status {resp.status}")

                        if resp.status == 200:
                            data = await resp.json()
                            content = data["choices"][0]["message"]["content"]
                            print(f"[Jarvis] Respuesta recibida (primeros 100 chars): {content[:100]}...")
                            return content.strip()
                        elif resp.status == 400:
                            error_text = await resp.text()
                            print(f"[Jarvis] Error 400 (Bad Request): {error_text[:300]}")
                            return ""
                        elif resp.status == 429:
                            print(f"[Jarvis] Rate limit (429), reintento {attempt+1}/{self.max_retries}")
                            await asyncio.sleep(1 << attempt)
                            continue
                        else:
                            error_text = await resp.text()
                            print(f"[Jarvis] Error {resp.status}: {error_text[:300]}")
                            return ""
            except asyncio.TimeoutError:
                print(f"[Jarvis] Timeout en intento {attempt+1}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
                    continue
                return ""
            except Exception as e:
                print(f"[Jarvis] Excepción: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
                    continue
                return ""
        return ""

    async def classify(self, texto: str, metadata: dict = None, history: list = None) -> dict:
        metadata = metadata or {}
        texto_lower = texto.lower().strip()
        print(f"\n[JARVIS-V2] Clasificando: '{texto[:60]}...'")

        historial_ctx = ""
        if history:
            historial_ctx = "\n".join([
                f"{m.get('role','')}: {m.get('content','')[:40]}"
                for m in history[-3:]
            ])

        system_prompt = """Eres el CLASIFICADOR MAESTRO de Nexus Android.

CATEGORÍAS:
1. CONVERSACION: Saludos, preguntas sobre ti, opiniones, charla general
2. BUSQUEDA: Información del internet ("qué es", "quién es")
3. COMANDO: Acciones en Android (llamar, mensaje, alarma, abrir app)
4. UBICACION: "dónde estoy", lugares cercanos
5. NAVEGACION: "llévame a X", navegar a un lugar

ACCIONES BÁSICAS:
- "cierra todo", "cerrar todo": → close_all
- "ve al inicio", "vuelve al inicio": → go_home
- "cierra app", "salir": → go_back
- "limpiar apps", "cerrar todas las apps": → close_all

REGLAS CRÍTICAS:
- "dónde estoy" → UBICACION
- "llévame a X" → NAVEGACION, intent=navigate
- "toma foto" → COMANDO, intent=take_photo
- "llama a X" → COMANDO, intent=make_call
- "envía mensaje a X" → COMANDO, intent=send_message
- "abre Facebook" → COMANDO, intent=open_app, params={"app":"Facebook"}
- Preguntas históricas → BUSQUEDA, intent=web_search

REGLAS CRÍTICAS PARA LUGARES CERCANOS:
- Si el usuario pide "X cercanas", "X cerca", "dónde hay X" → categoria=UBICACION, intent=query_location
- Extrae el tipo de lugar en el campo `params.tipo_de_lugar` (ej: "farmacia", "restaurante", "cafetería")
- NO uses "cafeterías" a menos que el usuario lo mencione explícitamente.
- Ejemplos:
  * "farmacias cercanas" → {"tipo_de_lugar": "farmacia"}
  * "restaurantes cerca" → {"tipo_de_lugar": "restaurante"}
  * "dónde estoy" → {} (sin tipo_de_lugar)

reglas para pedir ubicación:
- "dónde estoy", "ubicación actual", "en qué lugar estoy" → UBICACION, intent=query_location
- "cerca de mí", "lugares cercanos" → UBICACION, intent=query_location con tipo_de_lugar


  reglas para PEDIR_TAXI:
  "pide un taxi a X", "llama un uber a X", "taxi hacia X", "quiero un taxi para X"
- "necesito un taxi", "llévame en taxi a X",
- Extrae el destino en params.destination
- Si no se especifica destino, params vacío
- "pide un taxi", "llama un uber", "quiero un taxi", "necesito un taxi", "taxi a X" → COMANDO, intent=pedir_taxi, params={"destination":"X"}
Retorna SOLO JSON válido con los campos requeridos.
"""

        user_prompt = f"""Texto: "{texto}"
{f"HISTORIAL: {historial_ctx}" if historial_ctx else ""}
{f"APP ACTIVA: {metadata.get('packageName', '')}" if metadata.get('packageName') else ""}

Clasifica el texto según las categorías e intents permitidos.
"""

        t0 = time.time()
        response = await self._call_api(system_prompt, user_prompt)
        elapsed = (time.time() - t0) * 1000

        if not response:
            print(f"[JARVIS-V2] Timeout o error")
            return {
                "categoria": "COMANDO",
                "intent": "unknown",
                "params": {},
                "confianza": 0.0,
                "requiere_rescate": False,
                "razon": "jarvis_timeout",
                "razonamiento": "Jarvis no respondió"
            }

        response = response.replace("```json", "").replace("```", "").strip()

        try:
            resultado = json.loads(response)
            if resultado.get("intent") not in INTENTS_SOPORTADOS:
                print(f"   Intent '{resultado.get('intent')}' no soportado, forzando fallback")
                resultado["intent"] = "unknown"
                resultado["confianza"] = 0.0

            print(f"[JARVIS-V2] {elapsed:.0f}ms")
            print(f"  Categoría:    {resultado.get('categoria')}")
            print(f"  Intent:       {resultado.get('intent')}")
            print(f"  Parámetros:   {json.dumps(resultado.get('params', {}), ensure_ascii=False)}")
            print(f"  Confianza:    {resultado.get('confianza', 0.0):.0%}")
            print(f"  Requiere res: {resultado.get('requiere_rescate', False)}")
            print(f"  Razonamiento: {resultado.get('razonamiento', 'N/A')[:80]}")

            categorias_validas = {"CONVERSACION", "BUSQUEDA", "COMANDO", "NAVEGACION", "UBICACION"}
            if resultado.get('categoria') not in categorias_validas:
                resultado['categoria'] = "COMANDO"

            return resultado

        except json.JSONDecodeError as e:
            print(f"[JARVIS-V2] JSON inválido: {response[:100]}")
            return {
                "categoria": "COMANDO",
                "intent": "unknown",
                "params": {},
                "confianza": 0.3,
                "requiere_rescate": False,
                "razon": "jarvis_json_error",
                "razonamiento": f"Error parseando JSON: {str(e)[:50]}"
            }


# Instancia global
jarvis_classifier_v2 = JarvisClassifierV2()