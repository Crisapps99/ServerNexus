# ══════════════════════════════════════════════════════════════════════════════
# server.py  —  MASTER: FastAPI + WebSocket + REST
# ══════════════════════════════════════════════════════════════════════════════

import hashlib, os, random, re, time
import requests as _req
import asyncio
from typing import Optional 
import torch
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from orchestrator.jarvis_orchestrator_v2 import jarvis_orchestrator_v2
from handlers.ws_handlers import StreamingProcessor

from core.config_and_helpers import (
    COMMAND_INTENTS, CONVERSATIONAL_INTENTS,
    SWIPE_KEYWORDS, MESSAGING_APP_PACKAGES,
    _SELFIE_KEYWORDS, _CANCEL_KEYWORDS, _CANCEL_PRIMARY, _CANCEL_PATTERNS,
    _BACK_WORDS, _ALARM_KEYWORDS, _HORA_PATTERNS, _CAMERA_KEYWORDS,
    _SCREENSHOT_KEYWORDS, _VOLUMEN_PATTERNS, _BRILLO_PATTERNS,
    _MEDIA_SIN_OBJETO, _FECHA_PATTERNS, _PATRONES_CONV, _PALABRAS_NO_COMANDO,
    _OPEN_TRIGGERS, _RESCATE_POST_FAREWELL,
    _rescue_send_message, _extraer_contacto_llamada_de_texto,
    _extraer_contacto_videollamada_de_texto,
    _parse_percent, is_dynamic_action,
    parsear_alarma, calcular_timestamp_alarma, strip_accents,
    FALLBACK_ACTIONS,
)
from core.schemas import (
    ElementoDetallado, JarvisRequest, JarvisAndroidResponse,
    response_cache, normalize_text,
)
from core.model_loader import (
    inicializar_modelos_en_vram, jv_generate,
    LLAMA_AVAILABLE, BRAVE_API_KEY, DEVICE,
    jv_model, llama_tokenizer, llama_model,
)
import core.model_loader as _ml
from handlers.llama_handlers import (
    llama_conversational, cached_conversational,
    llama_resumen_notificaciones, llama_dynamic_action,
    llama_refinar_intent,
    
)
from services.payload_builder import build_command_payload_async, _respuesta_natural_async

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
SERPER_API_KEY = os.environ.get("SERPER_API_KEY", "")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")


app = FastAPI(title="Nexus AI - Assistant API Gateway")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Adaptador de entrada WebSocket ────────────────────────────────────────────
class IncomingMessage:
    def __init__(self, text, session_id, timestamp, context=None):
        self.text = text
        self.session_id = session_id
        self.timestamp = timestamp
        self.context = context or {}
        self.audio = None
        self.control = None


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS INTERNOS
# ══════════════════════════════════════════════════════════════════════════════

def _buscar_brave(query: str) -> dict:
    """
    Búsqueda híbrida mejorada para Nexus:
    - Texto completo con Answer Box + Knowledge Graph + Snippets
    - Fuentes con enlaces y títulos
    - Imágenes con Brave Search API
    - Preguntas relacionadas (People Also Ask)
    - Resultados de noticias
    - Lugares/Mapas
    """
    resultado = {
        "answer": "",
        "fuentes": [],
        "image_urls": [],
        "mapa": None,
        "preguntas_relacionadas": [],  # 🆕 People Also Ask
        "noticias": [],                # 🆕 Noticias
        "respuesta_detallada": "",     # 🆕 Respuesta enriquecida
        "titulos_fuentes": []          # 🆕 Títulos de las fuentes
    }

    # ──────────────────────────────────────────────────────────────
    # 1. BÚSQUEDA PRINCIPAL CON SERPER (Google Index)
    # ──────────────────────────────────────────────────────────────
    if SERPER_API_KEY:
        try:
            headers = {
                "X-API-KEY": SERPER_API_KEY,
                "Content-Type": "application/json"
            }
            payload = {
                "q": query,
                "gl": "ec",
                "hl": "es",
                "num": 10  # ✅ Más resultados
            }
            
            resp = _req.post(
                "https://google.serper.dev/search",
                headers=headers,
                json=payload,
                timeout=8
            )
            
            if resp.status_code == 200:
                data = resp.json()
                
                # ── A. ANSWER BOX (respuesta directa) ──
                if "answerBox" in data:
                    answer_box = data["answerBox"]
                    resultado["answer"] = (
                        answer_box.get("answer") or 
                        answer_box.get("snippet") or 
                        ""
                    )
                    if answer_box.get("title"):
                        resultado["fuentes"].append(answer_box.get("title"))
                
                # ── B. KNOWLEDGE GRAPH (información estructurada) ──
                if "knowledgeGraph" in data:
                    kg = data["knowledgeGraph"]
                    kg_texto = []
                    
                    if kg.get("description"):
                        kg_texto.append(f"📌 {kg['description']}")
                    
                    # Atributos del Knowledge Graph
                    atributos = kg.get("attributes", {})
                    for key, value in list(atributos.items())[:5]:
                        kg_texto.append(f"• {key}: {value}")
                    
                    if kg_texto:
                        resultado["respuesta_detallada"] = "\n".join(kg_texto)
                        
                    if kg.get("imageUrl"):
                        resultado["image_urls"].append(kg["imageUrl"])
                
                # ── C. RESULTADOS ORGÁNICOS (snippets) ──
                web_results = data.get("organic", [])
                if web_results:
                    # Construir respuesta con snippets
                    snippets = []
                    for r in web_results[:4]:
                        if r.get("snippet"):
                            snippets.append(r["snippet"])
                            # Guardar título y enlace
                            resultado["titulos_fuentes"].append({
                                "title": r.get("title", "Fuente"),
                                "url": r.get("link", "")
                            })
                    
                    if snippets:
                        # Si no hay Answer Box, usar snippets
                        if not resultado["answer"]:
                            resultado["answer"] = " ".join(snippets[:2])
                        
                        # Añadir más detalles
                        if len(snippets) > 2:
                            resultado["respuesta_detallada"] += "\n\n" + "\n".join(snippets[2:])
                    
                    # Guardar enlaces de fuentes
                    for r in web_results:
                        if r.get("link") and r["link"] not in resultado["fuentes"]:
                            resultado["fuentes"].append(r["link"])
                
                # ── D. PEOPLE ALSO ASK (preguntas relacionadas) ──
                if "relatedQuestions" in data:
                    for q in data["relatedQuestions"][:3]:
                        resultado["preguntas_relacionadas"].append({
                            "pregunta": q.get("question", ""),
                            "respuesta": q.get("answer", "")
                        })
                
                # ── E. NOTICIAS ──
                if "news" in data:
                    for news in data["news"][:3]:
                        resultado["noticias"].append({
                            "titulo": news.get("title", ""),
                            "fuente": news.get("source", ""),
                            "fecha": news.get("date", ""),
                            "url": news.get("link", "")
                        })
                
                # ── F. LUGARES (Google Places) ──
                if "places" in data and len(data["places"]) > 0:
                    place = data["places"][0]
                    resultado["mapa"] = {
                        "title": place.get("title"),
                        "address": place.get("address"),
                        "rating": place.get("rating"),
                        "latitude": place.get("latitude"),
                        "longitude": place.get("longitude"),
                        "phone": place.get("phoneNumber", ""),
                        "website": place.get("website", "")
                    }
                    # Añadir a la respuesta
                    if place.get("title"):
                        resultado["answer"] += f"\n\n📍 {place['title']}"
                        if place.get("address"):
                            resultado["answer"] += f"\n   Dirección: {place['address']}"
                        if place.get("rating"):
                            resultado["answer"] += f"\n   ⭐ {place['rating']}/5"

        except Exception as e:
            print(f"[Serper] Error: {e}")

    # ──────────────────────────────────────────────────────────────
    # 2. BÚSQUEDA DE IMÁGENES CON BRAVE API
    # ──────────────────────────────────────────────────────────────
    if BRAVE_API_KEY:
        try:
            r_img = _req.get(
                "https://api.search.brave.com/res/v1/images/search",
                headers={"Accept": "application/json", "X-Subscription-Token": BRAVE_API_KEY},
                params={"q": query, "count": 8},  # ✅ Más imágenes
                timeout=5,
            )
            if r_img.status_code == 200:
                for img in r_img.json().get("results", []):
                    src = img.get("thumbnail", {}).get("src") or img.get("properties", {}).get("url")
                    if src and src not in resultado["image_urls"]:
                        resultado["image_urls"].append(src)
        except Exception as e:
            print(f"[Brave Images] Error: {e}")

    # ──────────────────────────────────────────────────────────────
    # 3. CONSTRUIR RESPUESTA FINAL ENRIQUECIDA
    # ──────────────────────────────────────────────────────────────
    
    # Si hay Knowledge Graph, usarlo como respuesta principal
    if resultado["respuesta_detallada"] and not resultado["answer"]:
        resultado["answer"] = resultado["respuesta_detallada"]
    
    # Si hay preguntas relacionadas, añadirlas
    if resultado["preguntas_relacionadas"]:
        resultado["answer"] += "\n\n❓ Preguntas relacionadas:\n"
        for p in resultado["preguntas_relacionadas"][:2]:
            resultado["answer"] += f"\n• {p['pregunta']}"
    
    # Si hay noticias, añadirlas
    if resultado["noticias"]:
        resultado["answer"] += "\n\n📰 Noticias recientes:\n"
        for n in resultado["noticias"][:2]:
            resultado["answer"] += f"\n• {n['titulo']} ({n['fuente']})"
    
    # Fallback final
    if not resultado["answer"]:
        resultado["answer"] = f"No encontré información sobre '{query}'. Intenta ser más específico."

    return resultado
# En server.py - Agregar esta función

def _buscar_recomendaciones(texto: str, user_lat: float, user_lon: float) -> Optional[dict]:
    """Busca recomendaciones de lugares usando Google Places"""
    if user_lat is None or user_lon is None:
        return None
    
    try:
        from services.google_places import buscar_recomendaciones
        return buscar_recomendaciones(texto, user_lat, user_lon)
    except ImportError:
        print("[Recomendaciones] Google Places no disponible")
        return None
# ══════════════════════════════════════════════════════════════════════════════
# REST ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/health")
def health():
    vram_gb = torch.cuda.memory_allocated() / 1e9 if torch.cuda.is_available() else 0
    return {
        "status": "ok",
        "jarvoice": _ml.jv_model is not None,
        "llama": _ml.LLAMA_AVAILABLE,
        "device": str(DEVICE),
        "vram_used_gb": round(vram_gb, 2),
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
    }


@app.get("/jarvis")
def jarvis_greeting():
    saludo = (
        llama_conversational("saluda brevemente como Nexus al iniciar")
        if _ml.LLAMA_AVAILABLE
        else "Sistemas en línea. ¿En qué puedo ayudarle?"
    )
    return {"saludo": saludo}


@app.post("/jarvis", response_model=JarvisAndroidResponse)
async def jarvis_endpoint(req: JarvisRequest):
    if not req.texto.strip():
        raise HTTPException(400, "El campo 'texto' no puede estar vacío.")
    if _ml.jv_model is None:
        raise HTTPException(503, "Modelo JarVoice no cargado.")

    t0    = time.time()
    texto = req.texto.strip()

    cache_key = normalize_text(texto)
    if cache_key in response_cache:
        print(f"\n'{texto}' (CACHÉ HIT)")
        return JarvisAndroidResponse(**response_cache[cache_key])

    print(f"\n{'='*60}\n'{texto}'\n{'='*60}")

    texto_lower       = texto.lower().strip(" .")
    notifications_ctx = req.metadata.get("notifications", "")
    contacts_ctx      = req.metadata.get("contacts", "")
    elements          = [e.model_dump() for e in req.contexto_detallado]
    user_lat          = req.metadata.get("lat")
    user_lon          = req.metadata.get("lon")

  # En server.py - dentro del endpoint POST /jarvis, después de los rescates de taxi y selfie

    # ── RESCATE PARA UBICACIÓN ──────────────────────────────────────────────
    ubicacion_patterns = [
        r"dónde estoy",
        r"dónde me encuentro",
        r"ubicación actual",
        r"en qué lugar estoy",
        r"qué dirección tengo",
        r"dame mi ubicación",
    ]
    if any(re.search(p, texto_lower) for p in ubicacion_patterns):
        return JarvisAndroidResponse(
            success=True,
            mode="COMMAND",
            action="QUERY_LOCATION",
            response_text="Obteniendo tu ubicación...",
            payload=await build_command_payload_async(
                intent="query_location",
                package=None,
                params={},
                texto_original=texto,
                metadata=req.metadata
            ),
            confidence=0.99
        )
    # ── RESCATE PARA PEDIR TAXI ──────────────────────────────────────────────
    taxi_patterns = [
        r"pide\s+un\s+taxi",
        r"llama\s+un\s+uber",
        r"necesito\s+un\s+taxi",
        r"taxi\s+a\s+(.+)",
        r"uber\s+a\s+(.+)",
        r"pedir\s+taxi\s+(?:a|para)\s+(.+)",
        r"quiero\s+un\s+taxi",
        r"llévame\s+en\s+taxi",
        r"taxi\s+hacia\s+(.+)",
    ]
    for pattern in taxi_patterns:
        match = re.search(pattern, texto_lower)
        if match:
            destino = match.group(1) if match.groups() else None
            params = {}
            if destino:
                params["destination"] = destino.strip()
            return JarvisAndroidResponse(
                success=True,
                mode="COMMAND",
                action="PEDIR_TAXI",
                response_text=f"Abriendo Uber hacia {destino if destino else 'tu destino'}.",
                payload=await build_command_payload_async(
                    intent="pedir_taxi",
                    package=None,
                    params=params,
                    texto_original=texto,
                    metadata=req.metadata
                ),
                confidence=0.95
            )

    if any(kw in texto_lower for kw in _SELFIE_KEYWORDS):
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="TAKE_SELFIE",
            response_text="Tomando selfie.",
            payload=[{"tipo": "take_photo_auto", "params": {"frontal": True, "portrait": False}}],
            confidence=0.99)

    texto_simple = texto_lower.strip(" .!,?")
    es_cancelacion = (
        texto_simple in _CANCEL_KEYWORDS or
        any(re.search(p, texto_lower) for p in _CANCEL_PATTERNS) or
        (len(texto_simple.split()) <= 3 and texto_simple in _CANCEL_PRIMARY)
    )
    if es_cancelacion:
        resp = random.choice([
            "Acción cancelada. Volviendo al inicio.",
            "Cancelado. ¿En qué más puedo ayudarte?",
            "Entendido, acción cancelada.",
        ])
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="CANCEL", response_text=resp,
            payload=[{"tipo": "global_action", "params": {"action": "cancel_current"}},
                     {"tipo": "global_action", "params": {"action": "home"}}],
            confidence=0.99)

    if texto_lower in _BACK_WORDS or any(texto_lower.startswith(w) for w in ["salir", "volver", "regresar"]):
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="BACK",
            response_text="Volviendo atrás.",
            payload=[{"tipo": "global_action", "params": {"action": "back"}}],
            confidence=0.99)

    if any(kw in texto_lower for kw in _ALARM_KEYWORDS):
        alarm_data = parsear_alarma(texto)
        if alarm_data:
            timestamp    = calcular_timestamp_alarma(alarm_data)
            alarm_params = {"hour": alarm_data.get("hour", 7),
                            "minute": alarm_data.get("minute", 0),
                            "timestamp": timestamp}
            if "minutes_from_now" in alarm_data:
                alarm_params["minutes_from_now"] = alarm_data["minutes_from_now"]
            elif "hours_from_now" in alarm_data:
                alarm_params["hours_from_now"] = alarm_data["hours_from_now"]
            if "label" in alarm_data:
                alarm_params["label"] = alarm_data["label"]
            resp = "Alarma configurada para "
            if "minutes_from_now" in alarm_data:
                resp += f"dentro de {alarm_data['minutes_from_now']} minutos"
            elif "hours_from_now" in alarm_data:
                resp += f"dentro de {alarm_data['hours_from_now']} horas"
            else:
                h12  = alarm_params["hour"] % 12 or 12
                ampm = "am" if alarm_params["hour"] < 12 else "pm"
                resp += f"las {h12}:{alarm_params['minute']:02d} {ampm}"
            resp += "."
            return JarvisAndroidResponse(
                success=True, mode="COMMAND", action="SET_ALARM", response_text=resp,
                payload=await build_command_payload_async("set_alarm", None, alarm_params, texto, req.metadata),
                confidence=0.98)

    if any(re.search(p, texto_lower) for p in _HORA_PATTERNS):
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="QUERY_TIME",
            response_text="Consultando la hora.",
            payload=[{"tipo": "query_time", "params": {}}], confidence=0.99)

    for keyword, (action, base_params) in _CAMERA_KEYWORDS.items():
        if keyword in texto_lower:
            params_cam = dict(base_params)
            if action == "take_photo":
                params_cam["frontal"]  = "selfie" in texto_lower or "frontal" in texto_lower
                params_cam["portrait"] = "retrato" in texto_lower
            return JarvisAndroidResponse(
                success=True, mode="COMMAND", action="CAMERA",
                response_text="Abriendo cámara...",
                payload=await build_command_payload_async(action, None, params_cam, texto, req.metadata),
                confidence=0.99)

    if any(kw in texto_lower for kw in _SCREENSHOT_KEYWORDS):
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="SCREENSHOT",
            response_text="Capturando pantalla.",
            payload=[{"tipo": "global_action", "params": {"action": "screenshot"}}],
            confidence=0.99)

    if any(re.search(p, texto_lower) for p in _VOLUMEN_PATTERNS):
        percent   = _parse_percent({}, texto)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos", "disminuye"]) else "up"
        params_v  = {"direction": direction, "percent": percent} if percent is not None else {"direction": direction, "steps": 1}
        resp      = f"Volumen al {percent}%." if percent is not None else f"{'Subiendo' if direction=='up' else 'Bajando'} el volumen."
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="ADJUST", response_text=resp,
            payload=[{"tipo": "adjust_volume", "params": params_v}], confidence=0.99)

    if any(re.search(p, texto_lower) for p in _BRILLO_PATTERNS):
        percent   = _parse_percent({}, texto)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos", "disminuye", "oscurece"]) else "up"
        params_b  = {"direction": direction, "percent": percent} if percent is not None else {"direction": direction, "steps": 1}
        resp      = f"Brillo al {percent}%." if percent is not None else f"{'Aumentando' if direction=='up' else 'Reduciendo'} el brillo."
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="ADJUST", response_text=resp,
            payload=[{"tipo": "adjust_brightness", "params": params_b}], confidence=0.99)

    if any(re.search(p, texto_lower) for p in _MEDIA_SIN_OBJETO):
        return JarvisAndroidResponse(
            success=True, mode="CONVERSATIONAL", action=None,
            response_text="¿Qué quieres reproducir?", confidence=0.95)

    if any(re.search(p, texto_lower) for p in _FECHA_PATTERNS):
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="QUERY_DATE",
            response_text="Consultando la fecha.",
            payload=[{"tipo": "query_date", "params": {}}], confidence=0.99)

    notif_keywords = [
        "notificac", "qué notificac", "dime notificac", "tengo notificac",
        "mis notificac", "lee notificac", "qué tengo", "qué me llegó",
        "que me llego", "tengo mensajes", "qué me mandaron",
    ]
    if any(kw in texto_lower for kw in notif_keywords):
        resumen = llama_resumen_notificaciones(req.metadata.get("notifications", "Sin notificaciones."))
        return JarvisAndroidResponse(
            success=True, mode="CONVERSATIONAL", action=None,
            response_text=resumen, confidence=0.95)

    for swipe_intent, kws in SWIPE_KEYWORDS.items():
        if any(kw in texto_lower for kw in kws):
            direction = swipe_intent.split("_")[1]
            return JarvisAndroidResponse(
                success=True, mode="COMMAND", action="SWIPE",
                response_text=await _respuesta_natural_async(swipe_intent, {}, texto),
                payload=[{"tipo": "swipe", "params": {"direction": direction}}],
                confidence=0.99)

    rescate_msg = _rescue_send_message(texto_lower)
    if rescate_msg and not any(w in texto_lower for w in ["llama", "llámale", "abre", "reproduce"]):
        contacto_r, mensaje_r = rescate_msg
        pkg_activa  = req.metadata.get("packageName", "")
        payload_msg = (
            [{"tipo": "write_and_confirm", "params": {"message": mensaje_r}}]
            if pkg_activa in MESSAGING_APP_PACKAGES
            else [{"tipo": "send_whatsapp", "params": {"contact": contacto_r, "message": mensaje_r}}]
        )
        return JarvisAndroidResponse(
            success=True, mode="COMMAND", action="SEND",
            response_text=f"Enviando mensaje a {contacto_r}.",
            payload=payload_msg, confidence=0.92)

    if is_dynamic_action(texto) and req.contexto_detallado:
        result   = llama_dynamic_action(texto, elements)
        actions  = result.get("actions", [])
        resp_txt = result.get("response", "Ejecutando.")
        return JarvisAndroidResponse(
            success=True, mode="DYNAMIC_ACTION", action="UI_INTERACTION",
            response_text=resp_txt,
            payload=actions if actions else None, confidence=0.80)

    # ── NUEVO FLUJO: JARVIS ORCHESTRATOR ────────────────────────────────────────
    # El orquestrador maneja todo: Jarvis → Validadores → Ejecución

    try:
        result = await jarvis_orchestrator_v2.process_input(
            texto=texto,
            metadata=req.metadata,
            history=[]
        )
    except Exception as e:
        print(f"[Jarvis Orchestrator V2] Error: {e}")
        import traceback
        traceback.print_exc()
        result = {
            "success": False,
            "mode": "ERROR",
            "action": None,
            "response_text": f"Error: {str(e)[:100]}",
            "payload": None,
            "confidence": 0.0,
            "logs": [],
            "rescate_usado": None,
            "pipeline": "error"
        }

    # Mapear resultado del orquestador a JarvisAndroidResponse
    return JarvisAndroidResponse(
        success=result.get("success", True),
        mode=result.get("mode", "COMMAND"),
        action=result.get("action"),
        response_text=result.get("response_text", ""),
        payload=result.get("payload"),
        confidence=result.get("confidence", 0.8)
    )


@app.post("/retroalimentacion")
def retroalimentacion(reporte: dict):
    resultado = reporte.get("resultado", "?")
    frase     = reporte.get("texto_original", "")
    if resultado != "exito" and frase:
        key = normalize_text(frase)
        if key in response_cache:
            del response_cache[key]
    return {"ok": True}


@app.get("/cache/stats")
def cache_stats():
    return {"size": len(response_cache), "maxsize": response_cache.maxsize,
            "ttl_seconds": response_cache.ttl}


@app.get("/context-schema")
def context_schema():
    return {
        "metadata": {
            "packageName": "com.app.actual",
            "contacts": "Mamá, Juan, ...",
            "notifications": "WhatsApp: 3 msgs de Mamá",
            "lat": -0.2295, "lon": -78.5243,
        }
    }


# ══════════════════════════════════════════════════════════════════════════════
# WEBSOCKET
# ══════════════════════════════════════════════════════════════════════════════

@app.websocket("/ws/jarvis")
async def websocket_jarvis_endpoint(websocket: WebSocket):
    await websocket.accept()
    session_id = f"nexus_ws_{int(time.time() * 1000)}"
    print(f"[WebSocket] Conexión aceptada. Sesión: {session_id}", flush=True)

    await websocket.send_json({
        "event_id": f"{session_id}_init",
        "timestamp": int(time.time() * 1000),
        "stage": "STAGE_LISTENING",
        "type": "PROGRESS",
        "payload": {"message": "Conexión establecida", "percent": 0.0}
    })

    input_queue = asyncio.Queue()

    async def request_iterator():
        while True:
            msg = await input_queue.get()
            if msg is None:
                break
            yield msg

    processor = StreamingProcessor(session_id)

    async def run_processor_pipeline():
        try:
            async for event in processor.process_stream(request_iterator()):
                print(f"[WebSocket] Evento enviado: {event.get('event_id')}", flush=True)
                await websocket.send_json(event)
                await asyncio.sleep(0.001)
        except Exception as e:
            print(f"[WebSocket] Error en pipeline: {e}", flush=True)
            import traceback
            traceback.print_exc()

    pipeline_task = asyncio.create_task(run_processor_pipeline())

    try:
        while True:
            print("[WebSocket] Esperando mensaje del cliente...", flush=True)
            data = await websocket.receive_json()
            print(f"[WebSocket] Mensaje RECIBIDO: {data}", flush=True)

            texto_comando = data.get("text", "")
            timestamp_cliente = data.get("timestamp", int(time.time() * 1000))
            context_data = data.get("context", {})

            adapted_msg = IncomingMessage(
                text=texto_comando,
                session_id=session_id,
                timestamp=timestamp_cliente,
                context=context_data,
            )
            await input_queue.put(adapted_msg)

    except WebSocketDisconnect:
        print(f"[WebSocket] Desconectado: {session_id}")
    except Exception as e:
        print(f"[WebSocket] Error en recepción: {e}", flush=True)
        import traceback
        traceback.print_exc()
    finally:
        await input_queue.put(None)
        pipeline_task.cancel()