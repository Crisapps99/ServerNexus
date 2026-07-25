import time
import traceback
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException
from classifiers.jarvis_classifier_v2 import jarvis_classifier_v2
from services.payload_builder import build_command_payload_async
from services.payload_builder import _respuesta_natural_async

router = APIRouter()

class ClassifyActionRequest(BaseModel):
    comando: str
    session_id: Optional[str] = None
    contexto: Optional[Dict[str, Any]] = None

class ClassifyActionResponse(BaseModel):
    success: bool
    intent: str
    params: dict = {}
    payload: Optional[List[dict]] = None
    confianza: float = 0.0
    error: Optional[str] = None
    response_text: str = ""

@router.post("/classify-action", response_model=ClassifyActionResponse)
async def classify_action(req: ClassifyActionRequest):
    t0 = time.time()

    if not req.comando.strip():
        raise HTTPException(400, "El campo 'comando' no puede estar vacío.")

    print(f"\n{'='*50}")
    print(f"[classify-action] Recibido: '{req.comando}'")
    if req.session_id:
        print(f"[classify-action] Session: {req.session_id}")

    # Paso 1: Groq clasifica
    print(f"[classify-action] Paso 1: Groq clasificando...")
    try:
        resultado = await jarvis_classifier_v2.classify(
            req.comando,
            req.contexto or {}
        )
        elapsed_ms = (time.time() - t0) * 1000
        print(f"[classify-action] Groq respondió en {elapsed_ms:.0f}ms")
    except Exception as e:
        print(f"[classify-action] ERROR en Groq: {e}")
        traceback.print_exc()
        return ClassifyActionResponse(
            success=False,
            intent="error",
            params={},
            payload=None,
            confianza=0.0,
            error=f"Error en clasificador Groq: {str(e)[:100]}"
        )

    intent = resultado.get("intent", "unknown")
    params = resultado.get("params", {})
    confianza = resultado.get("confianza", 0.5)
    categoria = resultado.get("categoria", "COMANDO")

    print(f"[classify-action] Categoría: {categoria} | Intent: {intent} | Confianza: {confianza:.0%}")
    print(f"[classify-action] Parámetros: {params}")

    # Handler especial para seguridad/rechazo
    if intent == "decline_security":
        print(f"[classify-action] SEGURIDAD: Rechazando consulta peligrosa")
        motivo = params.get("motivo", "consulta no permitida")
        total_ms = (time.time() - t0) * 1000
        return ClassifyActionResponse(
            success=True,
            intent="decline_security",
            params=params,
            payload=[],
            confianza=1.0,
            response_text=f"No puedo ayudar con eso. Esta conversación infringe las políticas de seguridad."
        )

    # Paso 2: Validar parámetros con rescate
    intents_con_rescate = {
        "send_message", "make_call", "video_call",
        "navigate", "set_alarm", "query_location"
    }
    if intent in intents_con_rescate:
        try:
            print(f"[classify-action] Paso 2: Rescatando parámetros para {intent}...")
            from orchestrator.jarvis_rescate_validators import validate_intent_params
            rescate = await validate_intent_params(intent, req.comando, req.contexto or {})
            if rescate.get("valido"):
                params.update(rescate)
                params.pop("valido", None)
                params.pop("razon", None)
                print(f"[classify-action] Rescate OK: params actualizados")
            else:
                print(f"[classify-action] Rescate no aplicó: {rescate.get('razon', 'sin razón')}")
        except Exception as e:
            print(f"[classify-action] Rescate error (no crítico): {e}")

    # Paso 3: Construir payload para Android
    print(f"[classify-action] Paso 3: Construyendo payload...")
    payload = None
    response_text = ""
    try:
        payload = await build_command_payload_async(
            intent=intent,
            package=params.get("package"),
            params=params,
            texto_original=req.comando,
            metadata=req.contexto or {}
        )
        if payload and len(payload) > 0:
            # Extraer el answer real del primer show_search_result (si existe)
            answer_real = None
            for act in payload:
                if act.get("tipo") == "show_search_result":
                    ans = act.get("params", {}).get("answer", "")
                    if ans:
                        answer_real = ans
                        break
            if answer_real:
                response_text = answer_real
            else:
                try:
                    response_text = await _respuesta_natural_async(intent, params, req.comando)
                except:
                    action_names = {
                        "open_app": "Abriendo la aplicación",
                        "make_call": "Llamando",
                        "send_message": "Enviando mensaje",
                        "navigate": "Iniciando navegación",
                        "play_music": "Reproduciendo música",
                        "play_video": "Buscando en YouTube",
                        "open_note": "Abriendo notas",
                        "create_note": "Creando nota",
                        "take_photo": "Abriendo cámara",
                        "query_location": "Consultando tu ubicación",
                    }
                    response_text = action_names.get(intent, "Ejecutando acción")
        print(f"[classify-action] Payload: {len(payload) if payload else 0} acciones")
        if payload:
            for p in payload:
                print(f"  - {p.get('tipo')}: {p.get('params', {})}")
    except Exception as e:
        print(f"[classify-action] ERROR construyendo payload: {e}")
        traceback.print_exc()
        return ClassifyActionResponse(
            success=False,
            intent=intent,
            params=params,
            payload=None,
            confianza=confianza,
            error=f"Error construyendo payload: {str(e)[:100]}"
        )

    total_ms = (time.time() - t0) * 1000
    print(f"[classify-action] COMPLETADO en {total_ms:.0f}ms")
    print(f"{'='*50}\n")

    return ClassifyActionResponse(
        success=True,
        intent=intent,
        params=params,
        payload=payload,
        confianza=confianza,           # <-- coma añadida
        response_text=response_text
    )