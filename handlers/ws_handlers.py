# ws_handlers_v2.py — WebSocket handler con Jarvis Unified Orchestrator

import asyncio
import time
import json
from typing import AsyncIterator, Optional

from orchestrator.jarvis_orchestrator_v2 import jarvis_orchestrator_v2
from core.history_db import get_history, add_message


class StreamingProcessor:
    """Procesa inputs de WebSocket con pipeline unificado Jarvis."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.texto_actual = ""
        self.debug = True
        self.max_historial = 15
        self.history_cache = []

    def _load_history(self):
        """Cargar historial de la sesión."""
        self.history_cache = get_history(self.session_id, self.max_historial)
        print(f"[{self.session_id}] Historial cargado: {len(self.history_cache)} mensajes")
        return self.history_cache

    def _add_to_history(self, role: str, content: str, tag: str = None,
                        display_text: str = None, payload: dict = None):
        """Agregar mensaje al historial."""
        add_message(self.session_id, role, content, tag, display_text, payload)
        self.history_cache.append({
            "role": role,
            "content": content,
            "tag": tag,
            "display_text": display_text
        })
        if len(self.history_cache) > self.max_historial * 2:
            self.history_cache = self.history_cache[-self.max_historial * 2:]

    def _log(self, msg: str, level: str = "INFO"):
        """Log en tiempo real."""
        if self.debug:
            timestamp = time.strftime("%H:%M:%S")
            print(f"[{timestamp}] [{self.session_id}] [{level}] {msg}", flush=True)

    def _make_event(self, event_type: str, data: dict = None) -> dict:
        """Construir evento para enviar por WebSocket."""
        return {
            "event_id": f"{self.session_id}_{event_type}",
            "stage": f"STAGE_{event_type}",
            "type": event_type,
            "payload": data or {},
            "timestamp": int(time.time() * 1000),
        }

    def _send_progress(self, step: str, message: str, status: str, percent: float) -> dict:
        """Enviar evento de progreso."""
        return self._make_event("PROGRESS", {
            "message": message,
            "percent": percent,
            "step": step,
            "status": status,
        })

    async def process_stream(self, request_iterator) -> AsyncIterator:
        """
        Pipeline principal con Jarvis Unified Orchestrator.
        
        Flujo:
        1. Recibe input
        2. Jarvis clasifica
        3. Rescates validan si aplican
        4. Construye payload
        5. Retorna respuesta con logs
        """
        self._load_history()

        try:
            async for client_msg in request_iterator:
                # ═══════════════════════════════════════════════════════════
                # EXTRAER INPUT
                # ═══════════════════════════════════════════════════════════
                text = getattr(client_msg, "text", None)
                if not text or not text.strip():
                    continue

                self.texto_actual = text.strip()
                context_data = getattr(client_msg, "context", {}) or {}

                metadata_ws = {
                    "lat": context_data.get("lat"),
                    "lon": context_data.get("lon"),
                    "packageName": context_data.get("packageName", ""),
                    "notifications": context_data.get("notifications", ""),
                    "contacts": context_data.get("contacts", ""),
                }

                self._log(f"Input: '{self.texto_actual}'")
                yield self._send_progress("recibido", "Input recibido", "done", 0.05)

                # ═══════════════════════════════════════════════════════════
                # JARVIS UNIFIED ORCHESTRATOR
                # ═══════════════════════════════════════════════════════════
                yield self._send_progress(
                    "clasificando",
                    "Jarvis clasificando...",
                    "active",
                    0.15
                )

                try:
                    result = await jarvis_orchestrator_v2.process_input(
                        texto=self.texto_actual,
                        metadata=metadata_ws,
                        history=self.history_cache
                    )
                except Exception as e:
                    self._log(f"Error en orquestrador: {e}")
                    import traceback
                    traceback.print_exc()
                    result = {
                        "success": False,
                        "mode": "ERROR",
                        "action": "error",
                        "response_text": f"Error: {str(e)[:50]}",
                        "payload": None,
                        "confidence": 0.0,
                        "logs": [str(e)]
                    }

                # ═══════════════════════════════════════════════════════════
                # PROCESAR RESULTADO
                # ═══════════════════════════════════════════════════════════
                response_text = result.get("response_text", "")
                payload = result.get("payload")
                confidence = result.get("confidence", 0.0)
                mode = result.get("mode", "COMMAND")
                pipeline = result.get("pipeline", "unknown")
                logs = result.get("logs", [])

                # Guardar en historial
                self._add_to_history("user", self.texto_actual)
                self._add_to_history(
                    "assistant",
                    response_text,
                    tag="unified_orchestrator",
                    display_text=response_text,
                    payload=payload
                )

                # ═══════════════════════════════════════════════════════════
                # EMITIR LOGS (opcional pero recomendado para debug)
                # ═══════════════════════════════════════════════════════════
                if logs:
                    self._log("=" * 60)
                    self._log("LOGS DEL PIPELINE:")
                    for log_line in logs:
                        self._log(f"  {log_line}")
                    self._log("=" * 60)

                # ═══════════════════════════════════════════════════════════
                # EMITIR RESULTADO
                # ═══════════════════════════════════════════════════════════
                yield self._send_progress(
                    "procesando",
                    f"Pipeline: {pipeline}",
                    "active",
                    0.50
                )

                yield self._make_event("PAYLOAD", {
                    "payload": payload,
                    "response": response_text,
                    "confidence": confidence,
                    "action": result.get("action"),
                    "mode": mode,
                    "pipeline": pipeline,
                    "logs": logs,  # Incluir logs en el payload si el cliente quiere
                })

                yield self._send_progress(
                    "completado",
                    "Listo",
                    "done",
                    1.0
                )

        except Exception as e:
            self._log(f"Error fatal: {e}")
            import traceback
            traceback.print_exc()
            yield self._send_progress(
                "error",
                f"Error: {str(e)[:50]}",
                "error",
                0.0
            )


# Usar en server.py:
# @app.websocket("/ws/jarvis")
# async def websocket_endpoint(websocket: WebSocket):
#     await websocket.accept()
#     session_id = f"nexus_ws_{int(time.time() * 1000)}"
#     processor = StreamingProcessor(session_id)
#     # ... resto del código