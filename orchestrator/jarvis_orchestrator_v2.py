# ══════════════════════════════════════════════════════════════════════════════
# jarvis_orchestrator_v2.py — PIPELINE UNIFICADO CON LOGS Y RESCATES INTEGRADOS
# ══════════════════════════════════════════════════════════════════════════════

import asyncio
import json
import time
from typing import Dict

from classifiers.jarvis_classifier_v2 import jarvis_classifier_v2
from orchestrator.jarvis_rescate_validators import validate_intent_params
from services.payload_builder import build_command_payload_async, _respuesta_natural_async
from handlers.llama_handlers import llama_conversational
from services.google_places import reverse_geocode, search_by_text, build_maps_navigation_url

class JarvisOrchestratorV2:
    """
    PIPELINE MEJORADO:
    1. Jarvis clasifica con LOGS
    2. Rescates VALIDAN/EXTRAEN parámetros
    3. Si es query_location con tipo_de_lugar → búsqueda con Google Places
    4. Si no, construye payload normal
    5. Respuesta natural
    """

    def __init__(self):
        self.session_id = None
        self.logs = []
        self.paso_actual = 0

    def _log(self, msg: str, level: str = "INFO", emoji: str = ""):
        timestamp = time.strftime("%H:%M:%S")
        log_msg = f"[{timestamp}] [{level}] {emoji} {msg}"
        self.logs.append(log_msg)
        print(log_msg, flush=True)

    async def process_input(self, texto: str, metadata: dict = None, history: list = None) -> Dict:
        self.logs = []
        self.paso_actual = 0
        metadata = metadata or {}
        historia = history or []

        # ─── PASO 0: ENTRADA ──────────────────────────────────────────────────
        self.paso_actual += 1
        self._log(f"PASO {self.paso_actual}: Recibiendo input", "START", "")
        self._log(f"Texto: '{texto[:60]}...'")
        self._log(f"Contexto: {len(historia)} mensajes en historial")

        # ─── PASO 1: JARVIS CLASIFICA ─────────────────────────────────────────
        self.paso_actual += 1
        self._log(f"PASO {self.paso_actual}: Jarvis clasifica", "JARVIS", "")
        t0 = time.time()
        jarvis_result = await jarvis_classifier_v2.classify(texto, metadata, historia)
        elapsed_ms = (time.time() - t0) * 1000

        categoria = jarvis_result.get("categoria", "COMANDO")
        intent = jarvis_result.get("intent", "unknown")
        params_jarvis = jarvis_result.get("params", {})
        confianza = jarvis_result.get("confianza", 0.0)
        requiere_rescate = jarvis_result.get("requiere_rescate", False)

        self._log(f"Categoría: {categoria} | Intent: {intent} | Confianza: {confianza:.0%}", "JARVIS", "")
        self._log(f"Parámetros iniciales: {json.dumps(params_jarvis, ensure_ascii=False)}", "JARVIS")
        self._log(f"Requiere rescate: {requiere_rescate}", "JARVIS")

        # ─── PASO 2: CONVERSACIÓN ────────────────────────────────────────────
        if categoria == "CONVERSACION":
            self.paso_actual += 1
            self._log(f"PASO {self.paso_actual}: Categoría CONVERSACION", "CONV", "")
            respuesta = llama_conversational(texto, [])
            self._log(f"Respuesta: '{respuesta}'", "CONV")
            return {
                "success": True,
                "mode": "CONVERSATIONAL",
                "action": intent,
                "response_text": respuesta,
                "payload": None,
                "confidence": confianza,
                "logs": self.logs,
                "rescate_usado": None,
                "pipeline": "jarvis→conversacion"
            }

        # ─── PASO 3: PROCESAR INTENT (COMANDO, BUSQUEDA, UBICACION, NAVEGACION) ──
        self.paso_actual += 1
        self._log(f"PASO {self.paso_actual}: Procesando intent '{intent}'", "CMD", "")

        # Validar parámetros con rescate (si aplica)
        rescate_tipo = None
        params_validados = params_jarvis.copy()
        INTENTS_CON_RESCATE = {
            "send_message", "make_call", "video_call", "navigate",
            "set_alarm", "adjust_volume", "adjust_brightness",
            "take_photo", "take_selfie", "record_video",
            "query_location", "swipe_left", "swipe_right",
            "swipe_up", "swipe_down", "scroll_up", "scroll_down"
        }
        if intent in INTENTS_CON_RESCATE or requiere_rescate:
            self.paso_actual += 1
            self._log(f"PASO {self.paso_actual}: Validar parámetros con rescate", "RESCUE", "")
            try:
                rescate_result = await validate_intent_params(intent, texto, metadata)
                if rescate_result.get("valido"):
                    rescate_tipo = rescate_result.get("razon", f"rescate_{intent}")
                    params_validados.update(rescate_result)
                    params_validados.pop("valido", None)
                    params_validados.pop("razon", None)
                    self._log(f"Rescate exitoso: {rescate_tipo}", "RESCUE", "")
                    self._log(f"Parámetros validados: {json.dumps(params_validados, ensure_ascii=False)}", "RESCUE")
                else:
                    self._log(f"Rescate no validó: {rescate_result.get('razon', 'sin_razon')}", "RESCUE", "")
            except Exception as e:
                self._log(f"Error en rescate: {e}", "ERROR", "")

        # ─── PASO 4: BÚSQUEDA DE LUGARES (solo si hay tipo_de_lugar) ──
        if intent == "query_location" and params_validados.get("tipo_de_lugar"):
            lat = metadata.get("lat")
            lon = metadata.get("lon")
            tipo = params_validados.get("tipo_de_lugar")
            if lat is not None and lon is not None:
                try:
                    from services.google_places import buscar_recomendaciones
                    self._log(f"Buscando lugares tipo '{tipo}'", "PLACES", "📍")
                    resultado_places = buscar_recomendaciones(texto, lat, lon)
                    if resultado_places:
                        self._log(f"✅ Lugares encontrados para '{tipo}'", "PLACES", "✅")
                        return {
                            "success": True,
                            "mode": "SEARCH_RESULT",
                            "action": "search_nearby",
                            "response_text": resultado_places.get("response_text", "Lugares encontrados"),
                            "payload": resultado_places["payload"],
                            "confidence": 0.95,
                            "logs": self.logs,
                            "rescate_usado": rescate_tipo,
                            "pipeline": "jarvis→places_search"
                        }
                except Exception as e:
                    self._log(f"Error en búsqueda de lugares: {e}", "ERROR", "❌")
            # Si falla o no hay lat/lon, continuar al builder (no devolver nada aquí)
        # ─── NUEVO: UBICACIÓN ACTUAL (sin tipo de lugar) ────────────────
        elif intent == "query_location":
            lat = metadata.get("lat")
            lon = metadata.get("lon")
            if lat is not None and lon is not None:
                from services.google_places import reverse_geocode, build_maps_navigation_url
                self._log("Obteniendo dirección desde coordenadas", "PLACES", "📍")
                try:
                    geo = reverse_geocode(lat, lon)
                    if geo and geo.get("formatted_address"):
                        direccion = geo["formatted_address"]
                        maps_url = build_maps_navigation_url(lat, lon, "Mi ubicación")
                        
                        # Construir HTML bonito
                        html = f"""
                        <div style='padding: 12px; font-family: -apple-system, sans-serif;'>
                            <h2 style='color: #4DEEE9; margin-bottom: 8px;'>📍 Estás aquí</h2>
                            <p style='font-size: 18px; color: #E8E8F0; margin-bottom: 6px;'><b>{direccion}</b></p>
                            <p style='font-size: 14px; color: #94A3B8;'>Lat: {lat:.6f} · Lon: {lon:.6f}</p>
                            <div style='margin-top: 12px;'>
                                <a href='{maps_url}' style='display: inline-block; background: #2A2A3A; color: #4DEEE9; padding: 10px 20px; border-radius: 20px; text-decoration: none;'>Ver en Google Maps</a>
                            </div>
                        </div>
                        """
                        respuesta = f"Te encuentras en {direccion}."
                        
                        # Retornar resultado como si fuera una búsqueda
                        return {
                            "success": True,
                            "mode": "SEARCH_RESULT",
                            "action": "query_location",
                            "response_text": respuesta,
                            "payload": [{
                                "tipo": "show_search_result",
                                "params": {
                                    "answer": respuesta,
                                    "html": html,
                                    "sources": [direccion],
                                    "images": []
                                }
                            }],
                            "confidence": 0.95,
                            "logs": self.logs,
                            "rescate_usado": "reverse_geocode",
                            "pipeline": "jarvis→reverse_geocode"
                        }
                    else:
                        self._log("No se pudo obtener dirección", "PLACES", "⚠️")
                except Exception as e:
                    self._log(f"Error en reverse geocoding: {e}", "ERROR", "❌")
            else:
                self._log("No hay coordenadas disponibles", "PLACES", "⚠️")
                
        # ─── PASO 5: CONSTRUIR PAYLOAD (SIEMPRE, para cualquier intent) ──
        # Este es el único bloque de construcción de payload (eliminar duplicados)
        self.paso_actual += 1
        self._log(f"PASO {self.paso_actual}: Construir payload", "BUILD", "")
        try:
            payload = await build_command_payload_async(
                intent=intent,
                package=params_validados.get("package"),
                params=params_validados,
                texto_original=texto,
                metadata=metadata
            )
            self._log(f"Payload construido: {len(payload) if payload else 0} acciones", "BUILD", "")
            if payload:
                self._log(f"Acciones: {[p.get('tipo') for p in payload]}", "BUILD")
        except Exception as e:
            self._log(f"Error construyendo payload: {e}", "ERROR", "")
            payload = None

        # ─── PASO 6: RESPUESTA NATURAL ───────────────────────────────────────
        self.paso_actual += 1
        self._log(f"PASO {self.paso_actual}: Generar respuesta natural", "RESPONSE", "")
        respuesta = await _respuesta_natural_async(intent, params_validados, texto)
        self._log(f"Respuesta: '{respuesta}'", "RESPONSE")

        # ─── RESUMEN FINAL ────────────────────────────────────────────────────
        self._log(f"FINALIZADO: {intent.upper()}", "SUCCESS", "")
        return {
            "success": payload is not None,
            "mode": "COMMAND",
            "action": intent,
            "response_text": respuesta,
            "payload": payload,
            "confidence": confianza,
            "logs": self.logs,
            "rescate_usado": rescate_tipo,
            "pipeline": f"jarvis→{'rescate' if rescate_tipo else 'jarvis_only'}→payload"
        }


# Instancia global
jarvis_orchestrator_v2 = JarvisOrchestratorV2()