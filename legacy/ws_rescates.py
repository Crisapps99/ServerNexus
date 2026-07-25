# ws_rescates.py — TODOS los rescates interceptores para WebSocket streaming

import re
import json
from config_and_helpers import (
    COMMAND_INTENTS, CONVERSATIONAL_INTENTS,
    _LLEVAME_PATTERNS, _SELFIE_KEYWORDS, _ALARM_KEYWORDS,
    _HORA_PATTERNS, _BACK_WORDS, _CAMERA_KEYWORDS,
    _SCREENSHOT_KEYWORDS, _VOLUMEN_PATTERNS, _BRILLO_PATTERNS,
    _MEDIA_SIN_OBJETO, _FECHA_PATTERNS, _INICIA_VIAJE_KEYWORDS,
    _CANCELA_VIAJE_KEYWORDS, SWIPE_KEYWORDS, MESSAGING_APP_PACKAGES,
    _parse_percent, is_dynamic_action, parsear_alarma,
    calcular_timestamp_alarma, _rescue_send_message,
    _extraer_destino_navegacion,
)
from payload_builder import build_command_payload_async, _respuesta_natural_async
from llama_handlers import (
    llama_resumen_notificaciones, llama_dynamic_action
)


# Diccionario de tipos de lugares para Google Places
TIPOS_LUGARES = {
    "hospital": ["hospital"],
    "hospitales": ["hospital"],
    "farmacia": ["pharmacy"],
    "farmacias": ["pharmacy"],
    "restaurante": ["restaurant"],
    "restaurantes": ["restaurant"],
    "café": ["cafe"],
    "cafetería": ["cafe"],
    "supermercado": ["supermarket", "grocery_or_supermarket"],
    "supermercados": ["supermarket", "grocery_or_supermarket"],
    "gasolinera": ["gas_station"],
    "gasolineras": ["gas_station"],
    "banco": ["bank"],
    "bancos": ["bank"],
    "parque": ["park"],
    "parques": ["park"],
    "hotel": ["lodging"],
    "hoteles": ["lodging"],
    "cine": ["movie_theater"],
    "cines": ["movie_theater"],
    "gimnasio": ["gym"],
    "gimnasios": ["gym"],
}


async def check_rescates(texto_lower: str, texto_original: str, metadata: dict = None) -> tuple or None:
    """
    Verifica TODOS los rescates en tiempo real. Retorna (tipo, payload, response, confidence).
    Si ninguno dispara → devuelve None para continuar el pipeline normal.
    """
    metadata = metadata or {}
    user_lat = metadata.get("lat")
    user_lon = metadata.get("lon")
    elements = []

    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 0: "EN DÓNDE ESTOY" - Ubicación
    # ════════════════════════════════════════════════════════════════════════
    ubicacion_patterns = [
        r"dónde\s+estoy",
        r"donde\s+estoy",
        r"qué\s+lugar\s+es\s+este",
        r"que\s+lugar\s+es\s+este",
        r"dónde\s+me\s+encuentro",
        r"donde\s+me\s+encuentro",
        r"ubicación\s+actual",
        r"ubicacion\s+actual",
    ]
    
    if any(re.search(p, texto_lower) for p in ubicacion_patterns):
        if user_lat is not None and user_lon is not None:
            try:
                from google_places import search_by_text, get_place_details
                places = search_by_text(f"aquí", lat=user_lat, lng=user_lon)
                
                if places:
                    p = places[0]
                    response_text = f"Estás cerca de {p['name']} en {p['address']}."
                    return ("PAYLOAD", [{
                        "tipo": "show_search_result",
                        "params": {
                            "query": "ubicación actual",
                            "answer": response_text,
                            "html": f"<div><h3>{p['name']}</h3><p>{p['address']}</p></div>",
                            "sources": [],
                            "images": []
                        }
                    }], response_text, 0.98)
                else:
                    response_text = f"Estás en las coordenadas {user_lat:.6f}, {user_lon:.6f}"
                    return ("PAYLOAD", [{
                        "tipo": "show_search_result",
                        "params": {
                            "query": "ubicación actual",
                            "answer": response_text,
                            "html": f"<p>Coordenadas: {user_lat:.6f}, {user_lon:.6f}</p>",
                            "sources": [],
                            "images": []
                        }
                    }], response_text, 0.98)
            except Exception as e:
                print(f"Error obteniendo ubicación: {e}")
                return ("CONVERSATIONAL", None, "No pude obtener tu ubicación exacta.", 0.8)
        else:
            return ("CONVERSATIONAL", None, "No tengo acceso a tu ubicación. ¿Puedes activar el GPS?", 0.8)

 

    # Versión mejorada: busca "a <contacto> (dile|que) <mensaje>"
    # También maneja "por whatsapp" y "por telegram"
    # ── RESCATE A: ENVIAR MENSAJE — solo detecta intención, Jarvis extrae los datos ──
    _ENVIAR_TRIGGERS = re.compile(
        r"^(?:de\s+)?(?:envía|envíale|envia|enviale|escribe|mandale|manda|dile|decile)\b",
        re.IGNORECASE
    )
    _MENSAJE_KEYWORDS = ["mensaje", "texto", "msj", "whatsapp", "telegram", "sms",
                        "dile", "decile", "que diga", "que le diga","escribele","mandale"]

    if _ENVIAR_TRIGGERS.search(texto_lower) and any(kw in texto_lower for kw in _MENSAJE_KEYWORDS):
        # Devuelve el texto crudo con confianza baja para forzar que Jarvis lo procese
        return ("SEND_MESSAGE_RAW", None, "", 0.0)
    # ws_rescates.py - Agregar DESPUÉS del rescate de mensajes

    # ════════════════════════════════════════════════════════════════════════
    # RESCATE: LLAMAR - SOLO DETECTA INTENCIÓN Y PASA A JARVIS
    # ════════════════════════════════════════════════════════════════════════
    _LLAMAR_TRIGGERS = re.compile(
        r"^(?:de\s+)?(?:llama|llámale|llamale|marcar|llamar)\b",
        re.IGNORECASE
    )

    # También detectar "por whatsapp a X" sin "llamar" al inicio
    _LLAMAR_POR_WHATSAPP = re.compile(
        r"por\s*whatsapp\s*(?:a|al)?\s*(?P<contacto>.+)$",
        re.IGNORECASE
    )

    if _LLAMAR_TRIGGERS.search(texto_lower) or _LLAMAR_POR_WHATSAPP.search(texto_lower):
        # Siempre pasar a Jarvis para que extraiga contacto y tipo de llamada
        return ("SEND_MESSAGE_RAW", None, "", 0.0)

    # RESCATE: PANTALLA DIVIDIDA / DOBLE PANTALLA / MISMA PANTALLA
    # ════════════════════════════════════════════════════════════════════════

    # NUEVO: Soporte para "misma pantalla" y otras variantes
    patron_split = re.compile(
        r"(?:pon|abre|abrir|poner|quiero)\s*"  # Verbos
        r"(?:(?:en\s*)?(?:la\s*)?(?:misma\s*)?pantalla\s*(?:dividida|split)?|"  # "misma pantalla"
        r"(?:en\s*)?(?:la\s*)?misma\s*pantalla|"  # "misma pantalla" sin dividida
        r"(?:en\s*)?(?:pantalla\s*dividida|doble\s*pantalla|dos\s*pantallas|split\s*screen|multiventana))"  # Variantes existentes
        r"\s*(?:con|y)?\s*"  # Conector
        r"(?P<app1>.+?)\s*(?:y|e|,)\s*(?P<app2>.+)",  # Dos apps
        re.IGNORECASE
    )

    match_split = patron_split.search(texto_original)

    if not match_split:
        # También capturar "dividida" o "misma pantalla" al final
        if texto_lower.strip() in ["dividida", "pantalla dividida", "doble pantalla", "misma pantalla"]:
            return ("CONVERSATIONAL", None, "¿Qué aplicaciones quieres poner en pantalla dividida? Dime el nombre de dos apps.", 0.95)
        
        # Capturar "abre X y Y en la misma pantalla"
        patron_alternativo = re.compile(
            r"abre\s+(?P<app1>.+?)\s*(?:y|e|,)\s*(?P<app2>.+?)\s*(?:en\s*la\s*misma\s*pantalla|en\s*pantalla\s*dividida)",
            re.IGNORECASE
        )
        match_split = patron_alternativo.search(texto_original)

    if match_split:
        app1 = match_split.group("app1").strip()
        app2 = match_split.group("app2").strip()
        
        # Limpiar artículos y palabras sobrantes
        for w in ["la", "el", "las", "los", "la app", "la aplicación", "la aplicacion"]:
            app1 = app1.replace(w, "").strip()
            app2 = app2.replace(w, "").strip()
        
        # Limpiar artículos al inicio
        app1 = re.sub(r"^(la|el|las|los|app|aplicación|aplicacion)\s+", "", app1, flags=re.IGNORECASE)
        app2 = re.sub(r"^(la|el|las|los|app|aplicación|aplicacion)\s+", "", app2, flags=re.IGNORECASE)
        
        # Si app1 o app2 contienen "en la misma pantalla", limpiar
        app1 = re.sub(r"\s*en\s*la\s*misma\s*pantalla", "", app1, flags=re.IGNORECASE)
        app2 = re.sub(r"\s*en\s*la\s*misma\s*pantalla", "", app2, flags=re.IGNORECASE)
        app1 = re.sub(r"\s*en\s*pantalla\s*dividida", "", app1, flags=re.IGNORECASE)
        app2 = re.sub(r"\s*en\s*pantalla\s*dividida", "", app2, flags=re.IGNORECASE)
        
        if app1 and app2:
            payload = [{"tipo": "open_apps_in_split_screen", "params": {"apps": [app1, app2]}}]
            return ("PAYLOAD", payload, f"Abriendo {app1} y {app2} en pantalla dividida.", 0.99)

            
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE: BÚSQUEDA DE LUGARES CERCANOS (hospitales, farmacias, etc.)
    # ════════════════════════════════════════════════════════════════════════
    lugar_keywords = list(TIPOS_LUGARES.keys())
    lugar_detectado = None
    tipo_detectado = None
    
    for lugar, tipos in TIPOS_LUGARES.items():
        if lugar in texto_lower:
            lugar_detectado = lugar
            tipo_detectado = tipos
            break
    
    es_busqueda_local = (
        lugar_detectado is not None and
        (any(kw in texto_lower for kw in ["cerca", "cercano", "cercanos", "alrededor", "próximo", "proximo", "más cercano", "mas cercano"]) or
         any(kw in texto_lower for kw in ["busca", "buscar", "encuentra", "localiza"]))
    )
    
    if es_busqueda_local and user_lat is not None and user_lon is not None:
        try:
            from google_places import search_nearby, format_places_response
            
            places = search_nearby(
                lat=user_lat,
                lng=user_lon,
                radius=2000,
                types=tipo_detectado,
                max_results=8
            )
            
            if places:
                place_names = [p['name'] for p in places[:3]]
                if len(places) == 1:
                    text = f"He encontrado {places[0]['name']} cerca de ti."
                else:
                    text = f"He encontrado {len(places)} {lugar_detectado}s cerca de ti, incluyendo {', '.join(place_names)}."
                
                html = "<div style='padding: 10px;'>"
                html += f"<h3>{lugar_detectado.capitalize()}s cercanos</h3>"
                html += "<ul style='margin:0; padding-left:20px;'>"
                for p in places[:5]:
                    rating_str = f"{p['rating']}" if p.get('rating') else "Sin rating"
                    html += f"<li><b>{p['name']}</b> – {p['address']}<br/><small>{rating_str}</small></li>"
                html += "</ul></div>"
                
                payload = [{
                    "tipo": "show_search_result",
                    "params": {
                        "query": texto_original,
                        "answer": text,
                        "html": html,
                        "sources": [p['name'] for p in places[:3]],
                        "images": []
                    }
                }]
                
                return ("PAYLOAD", payload, text, 0.98)
            else:
                return ("CONVERSATIONAL", None, f"No encontré {lugar_detectado}s cerca de ti. Intenta con un radio más amplio.", 0.9)
                
        except ImportError as e:
            print(f"Error importando google_places: {e}")
            return ("CONVERSATIONAL", None, f"No pude buscar {lugar_detectado}s cercanos.", 0.7)
        except Exception as e:
            print(f"Error en búsqueda local: {e}")
            return ("CONVERSATIONAL", None, f"Hubo un error buscando {lugar_detectado}s. Por favor, intenta de nuevo.", 0.7)

    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 1: NAVEGACIÓN DIRECTO (Google Places)
    # ════════════════════════════════════════════════════════════════════════
    if (any(re.search(p, texto_lower) for p in _LLEVAME_PATTERNS) or
        any(kw in texto_lower for kw in ["navega", "llévame", "llevame", "ir a", "voy a", "cómo llego", "como llego"])):
        
        destino = _extraer_destino_navegacion(texto_original) or texto_lower
        for t in ["llévame a", "llevame a", "navega a", "ir a", "voy a", "cómo llego a", "como llego a"]:
            destino = destino.replace(t, "").strip()
        
        if destino and user_lat is not None and user_lon is not None:
            try:
                from google_places import search_by_text
                places = search_by_text(destino, lat=user_lat, lng=user_lon)
                if places:
                    p = places[0]
                    return ("PAYLOAD", [{
                        "tipo": "navigate",
                        "params": {  
                            "destination_lat": p["lat"],
                            "destination_lng": p["lng"],
                            "destination_name": p["name"],
                            "address": p.get("address", ""),
                            "place_id": p.get("place_id", "")
                        }
                    }], f"Abriendo la ruta hacia {p['name']}.", 0.96)
                else:
                    payload = await build_command_payload_async("navigate", "com.google.android.apps.maps",
                                                    {"destination": destino}, texto_original, metadata)
                    return ("PAYLOAD", payload, f"Buscando '{destino}' en mapas.", 0.92)
            except ImportError:
                pass
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 2: BÚSQUEDA LOCAL
    # ════════════════════════════════════════════════════════════════════════
    local_triggers = [
        r"\b(cerca|aqu[ií]|alrededor|pr[oó]ximo|nearby)\b",
        r"\b(restaurantes?|caf[eé]s?|farmacias?|cajeros?|gasolineras?|supermercados?|parques?|bares?|hoteles?|tiendas?)\b",
    ]
    es_local_query = (
        any(re.search(t, texto_lower) for t in local_triggers)
        and user_lat is not None and user_lon is not None
    )
    if es_local_query:
        try:
            from google_places import search_by_text, format_places_response
            places = search_by_text(texto_lower, lat=user_lat, lng=user_lon)
            formatted = format_places_response(places, texto_lower)
            return ("PAYLOAD", [{
                "tipo": "show_search_result",
                "params": {
                    "query": texto_lower,
                    "answer": formatted["text"],
                    "html": formatted["html"],
                    "sources": formatted.get("sources", []),
                    "images": []
                }
            }], formatted["text"], 0.98)
        except ImportError:
            pass
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 3: SELFIE
    # ════════════════════════════════════════════════════════════════════════
    if any(kw in texto_lower for kw in _SELFIE_KEYWORDS):
        # DELAY PREDETERMINADO: 3 segundos (sin que el usuario lo pida)
        delay = 3
        
        # Si el usuario dice explícitamente "en X segundos", sobrescribir
        match = re.search(r'(\d+)\s*(?:segundos?|s)', texto_lower)
        if match:
            delay = int(match.group(1))
        # También soportar "temporizador" (mantiene el predeterminado si no da número)
        
        # Construir parámetros
        params = {
            "frontal": True,
            "portrait": False,
            "delay_seconds": delay
        }
        respuesta = f"Tomando selfie "

        return ("PAYLOAD", [{"tipo": "take_photo_auto", "params": params}],
                respuesta, 0.99)
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 3b: TOMAR FOTO (CÁMARA TRASERA)
    # ════════════════════════════════════════════════════════════════════════
    foto_keywords = [
        "toma una foto", "tomar foto", "saca una foto", "haz una foto",
        "foto", "tira una foto", "captura una foto"
    ]
    if any(kw in texto_lower for kw in foto_keywords):
        # Por defecto sin delay (0) a menos que se especifique "en X segundos"
        delay = 0
        match = re.search(r'(\d+)\s*(?:segundos?|s)', texto_lower)
        if match:
            delay = int(match.group(1))
        # Si el usuario dice "temporizador" sin número, poner 3s por defecto
        elif "temporizador" in texto_lower:
            delay = 3
        
        params = {
            "frontal": False,      # Cámara trasera
            "portrait": False,
            "delay_seconds": delay
        }
        respuesta = "Tomando foto" + (f" en {delay} segundos" if delay > 0 else "")
        
        return ("PAYLOAD", [{"tipo": "take_photo_auto", "params": params}],
                respuesta, 0.99)    


                # ════════════════════════════════════════════════════════════════════════
    # RESCATE: GRABAR VIDEO (con cámara frontal o trasera)
    # ════════════════════════════════════════════════════════════════════════
    video_keywords = [
        "graba video", "grabar video", "graba un video", "grabar un video",
        "video", "filmar", "filma", "graba", "grabacion", "grabación",
        "empezar a grabar", "comenzar a grabar"
    ]

    if any(kw in texto_lower for kw in video_keywords):
        # Detectar cámara frontal/trasera
        frontal = any(w in texto_lower for w in ["selfie", "frontal", "delantera"])
        
        # Detectar duración si se especifica
        duracion = 0  # 0 = indefinido
        match = re.search(r'(\d+)\s*(?:segundos?|minutos?|s|m)', texto_lower)
        if match:
            duracion = int(match.group(1))
            if "minuto" in texto_lower:
                duracion *= 60  # Convertir a segundos
        
        params = {
            "frontal": frontal,
            "mode": "video",
            "duration": duracion
        }
        
        respuesta = "Abriendo cámara para grabar video"
        if frontal:
            respuesta += " con la cámara frontal"
        if duracion > 0:
            respuesta += f" por {duracion} segundos"
        
        return ("PAYLOAD", [{"tipo": "record_video_auto", "params": params}],
                respuesta, 0.99)

    # ════════════════════════════════════════════════════════════════════════
    # RESCATE: PAUSAR/REANUDAR GRABACIÓN
    # ════════════════════════════════════════════════════════════════════════
    pausa_keywords = ["pausa", "pausar", "detener grabación", "parar grabacion"]
    reanudar_keywords = ["reanudar", "continuar", "seguir grabando", "reanudar grabación"]

    if any(kw in texto_lower for kw in pausa_keywords):
        return ("PAYLOAD", [{"tipo": "pause_video", "params": {}}],
                "Pausando grabación.", 0.99)

    if any(kw in texto_lower for kw in reanudar_keywords):
        return ("PAYLOAD", [{"tipo": "resume_video", "params": {}}],
                "Reanudando grabación.", 0.99)
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 4: INICIAR VIAJE
    # ════════════════════════════════════════════════════════════════════════
    if (any(kw in texto_lower for kw in _INICIA_VIAJE_KEYWORDS) or
        texto_lower.strip() in ["iniciar", "inicia", "empieza", "comienza"]):
        
        if metadata.get("is_navigation_ready"):
            nav_lat = metadata.get("nav_destination_lat")
            nav_lng = metadata.get("nav_destination_lng")
            nav_name = metadata.get("nav_destination_name", "destino")
            if nav_lat is not None and nav_lng is not None:
                payload = await build_command_payload_async(
                    "start_navigation", None,
                    {"lat": nav_lat, "lng": nav_lng, "name": nav_name},
                    texto_original, metadata
                )
                return ("PAYLOAD", payload, f"Iniciando navegación a {nav_name}.", 0.99)
            else:
                return ("CONVERSATIONAL", None, "No tengo el destino. ¿A dónde quieres ir?", 0.8)
        else:
            return ("CONVERSATIONAL", None, "No hay ninguna navegación pendiente. ¿Quieres que busque un destino?", 0.9)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 5: CANCELAR VIAJE
    # ════════════════════════════════════════════════════════════════════════
    if any(kw in texto_lower for kw in _CANCELA_VIAJE_KEYWORDS):
        if (metadata.get("navigation_active") or
            metadata.get("packageName") == "com.google.android.apps.maps"):
            payload = await build_command_payload_async("cancel_navigation", None, {}, texto_original, metadata)
            return ("PAYLOAD", payload, "Cancelando navegación.", 0.99)
        else:
            return ("CONVERSATIONAL", None, "No estás en una navegación activa.", 0.9)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 6: VOLVER ATRÁS
    # ════════════════════════════════════════════════════════════════════════
    if texto_lower in _BACK_WORDS or any(texto_lower.startswith(w) for w in ["salir", "volver", "regresar"]):
        return ("PAYLOAD", [{"tipo": "global_action", "params": {"action": "back"}}],
                "Volviendo atrás.", 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 7: ALARMA
    # ════════════════════════════════════════════════════════════════════════
    if any(kw in texto_lower for kw in _ALARM_KEYWORDS):
        alarm_data = parsear_alarma(texto_original)
        if alarm_data:
            timestamp = calcular_timestamp_alarma(alarm_data)
            alarm_params = {
                "hour": alarm_data.get("hour", 7),
                "minute": alarm_data.get("minute", 0),
                "timestamp": timestamp,
            }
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
                h12 = alarm_params["hour"] % 12 or 12
                ampm = "am" if alarm_params["hour"] < 12 else "pm"
                resp += f"las {h12}:{alarm_params['minute']:02d} {ampm}"
                if alarm_data.get("days_from_now") == 1:
                    resp += " de mañana"
                elif alarm_data.get("days_from_now") == 2:
                    resp += " de pasado mañana"
            resp += "."
            
            payload = await build_command_payload_async("set_alarm", None, alarm_params, texto_original, metadata)
            return ("PAYLOAD", payload, resp, 0.98)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 8: HORA
    # ════════════════════════════════════════════════════════════════════════
    if any(re.search(p, texto_lower) for p in _HORA_PATTERNS):
        return ("PAYLOAD", [{"tipo": "query_time", "params": {}}],
                "Consultando la hora.", 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 9: CÁMARA
    # ════════════════════════════════════════════════════════════════════════
    for keyword, (action, base_params) in _CAMERA_KEYWORDS.items():
        if keyword in texto_lower:
            params_cam = dict(base_params)
            if action == "take_photo":
                params_cam["frontal"] = "selfie" in texto_lower or "frontal" in texto_lower
                params_cam["portrait"] = "retrato" in texto_lower
            payload =  await build_command_payload_async(action, None, params_cam, texto_original, metadata)
            return ("PAYLOAD", payload, "Abriendo cámara...", 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 10: SCREENSHOT
    # ════════════════════════════════════════════════════════════════════════
    if any(kw in texto_lower for kw in _SCREENSHOT_KEYWORDS):
        return ("PAYLOAD", [{"tipo": "global_action", "params": {"action": "screenshot"}}],
                "Capturando pantalla.", 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 11: VOLUMEN
    # ════════════════════════════════════════════════════════════════════════
    if any(re.search(p, texto_lower) for p in _VOLUMEN_PATTERNS):
        percent = _parse_percent({}, texto_original)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos", "disminuye"]) else "up"
        params_v = {"direction": direction, "percent": percent} if percent is not None else {"direction": direction, "steps": 1}
        resp = f"Volumen al {percent}%." if percent is not None else f"{'Subiendo' if direction=='up' else 'Bajando'} el volumen."
        return ("PAYLOAD", [{"tipo": "adjust_volume", "params": params_v}], resp, 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 12: BRILLO
    # ════════════════════════════════════════════════════════════════════════
    if any(re.search(p, texto_lower) for p in _BRILLO_PATTERNS):
        percent = _parse_percent({}, texto_original)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos", "disminuye", "oscurece"]) else "up"
        params_b = {"direction": direction, "percent": percent} if percent is not None else {"direction": direction, "steps": 1}
        resp = f"Brillo al {percent}%." if percent is not None else f"{'Aumentando' if direction=='up' else 'Reduciendo'} el brillo."
        return ("PAYLOAD", [{"tipo": "adjust_brightness", "params": params_b}], resp, 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 13: MEDIA SIN OBJETO
    # ════════════════════════════════════════════════════════════════════════
    if any(re.search(p, texto_lower) for p in _MEDIA_SIN_OBJETO):
        return ("CONVERSATIONAL", None, "¿Qué quieres reproducir?", 0.95)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 14: FECHA
    # ════════════════════════════════════════════════════════════════════════
    if any(re.search(p, texto_lower) for p in _FECHA_PATTERNS):
        return ("PAYLOAD", [{"tipo": "query_date", "params": {}}],
                "Consultando la fecha.", 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 15: NOTIFICACIONES
    # ════════════════════════════════════════════════════════════════════════
    notif_keywords = [
        "notificac", "qué notificac", "dime notificac", "tengo notificac",
        "mis notificac", "lee notificac", "que notificaciones", "qué tengo",
        "qué me llegó", "que me llego", "tienes mensajes", "tengo mensajes",
        "qué me mandaron", "que me mandaron",
    ]
    if any(kw in texto_lower for kw in notif_keywords):
        resumen = llama_resumen_notificaciones(metadata.get("notifications", "Sin notificaciones."))
        return ("CONVERSATIONAL", None, resumen, 0.95)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 16: SWIPE
    # ════════════════════════════════════════════════════════════════════════
    for swipe_intent, kws in SWIPE_KEYWORDS.items():
        if any(kw in texto_lower for kw in kws):
            direction = swipe_intent.split("_")[1]
            resp = await _respuesta_natural_async(swipe_intent, {}, texto_original)
            return ("PAYLOAD", [{"tipo": "swipe", "params": {"direction": direction}}], resp, 0.99)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 17: SEND MESSAGE
    # ════════════════════════════════════════════════════════════════════════
    rescate_msg = _rescue_send_message(texto_lower)
    if rescate_msg and not any(w in texto_lower for w in ["llama", "llámale", "abre", "reproduce"]):
        contacto_r, mensaje_r = rescate_msg
        pkg_activa = metadata.get("packageName", "")
        payload_msg = ([{"tipo": "write_and_confirm", "params": {"message": mensaje_r}}]
                       if pkg_activa in MESSAGING_APP_PACKAGES
                       else [{"tipo": "send_whatsapp", "params": {"contact": contacto_r, "message": mensaje_r}}])
        return ("PAYLOAD", payload_msg, f"Enviando mensaje a {contacto_r}.", 0.92)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 18: ACCIÓN DINÁMICA EN PANTALLA
    # ════════════════════════════════════════════════════════════════════════
    if is_dynamic_action(texto_original):
        result = llama_dynamic_action(texto_original, elements)
        actions = result.get("actions", [])
        resp_txt = result.get("response", "Ejecutando.")
        return ("PAYLOAD", actions if actions else None, resp_txt, 0.80)
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 19: CARACTERÍSTICAS (Google Places - horario, teléfono, dirección)
    # ════════════════════════════════════════════════════════════════════════
    patron_caracteristicas = r"(?:a\s+qué\s+hora|que\s+hora|cuál\s+es|cual\s+es|horario|teléfono|telefono|dirección|direccion|dónde|donde)\s+(?:cierra|abre|del|de\s+la|de\s+los|de\s+las)?\s*(.+?)(?:\s+del\s+|\s+de\s+la\s+|$)"
    match_caract = re.search(patron_caracteristicas, texto_lower)
    
    if match_caract and user_lat is not None and user_lon is not None:
        lugar_raw = match_caract.group(1).strip()
        lugar_nombre = re.sub(r"^(el|la|los|las|un|una|unos|unas)\s+", "", lugar_raw).strip()
        
        if len(lugar_nombre) > 2:
            try:
                from google_places import search_by_text, get_place_details
                places = search_by_text(lugar_nombre, lat=user_lat, lng=user_lon)
                if places:
                    p = places[0]
                    place_id = p.get("place_id", "")
                    details = get_place_details(place_id) if place_id else {}
                    
                    nombre = p['name']
                    direccion = p['address']
                    horarios = details.get('opening_hours', {}).get('weekday_text', ['No disponible'])
                    telefono = details.get('formatted_phone_number', 'No disponible')
                    
                    respuesta = f"{nombre}"
                    if any(kw in texto_lower for kw in ["hora", "cierra", "abre", "horario"]):
                        respuesta += f" - {horarios[0]}" if horarios else " (horarios no disponibles)"
                    elif "teléfono" in texto_lower or "telefono" in texto_lower:
                        respuesta += f" - {telefono}" if telefono != 'No disponible' else " (teléfono no disponible)"
                    elif any(kw in texto_lower for kw in ["dónde", "donde", "dirección", "direccion"]):
                        respuesta += f" - {direccion}"
                    else:
                        respuesta += f" en {direccion}"
                        respuesta += f" - {horarios[0]}" if horarios else ""
                    
                    html_content = f"""<div style="padding: 10px;">
                        <h3>{nombre}</h3>
                        <p><strong>Dirección:</strong> {direccion}</p>
                        <p><strong>Teléfono:</strong> {telefono}</p>
                        <p><strong>Horarios:</strong> {horarios[0] if horarios else 'No disponible'}</p>
                    </div>"""
                    
                    return ("PAYLOAD", [{
                        "tipo": "show_search_result",
                        "params": {
                            "query": texto_original, "answer": respuesta,
                            "html": html_content,
                            "sources": [], "images": [],
                        }
                    }], respuesta, 0.95)
            except ImportError:
                pass
    
    # ════════════════════════════════════════════════════════════════════════
    # RESCATE 20 & 21: BÚSQUEDA LOCAL POR NOMBRE + NAVEGACIÓN CONFIRM
    # ════════════════════════════════════════════════════════════════════════
    local_keywords = ["cerca", "aquí", "alrededor", "cercano", "cercanas", "próximo", "proximo"]
    nombre_keywords = ["el ", "la ", "los ", "las ", "un ", "una "]
    
    es_local = any(kw in texto_lower for kw in local_keywords) and user_lat is not None and user_lon is not None
    es_por_nombre = (not es_local) and any(w in texto_lower for w in nombre_keywords) and user_lat is not None and user_lon is not None
    
    if es_local or es_por_nombre:
        try:
            from google_places import search_nearby, search_by_text, format_places_response
            
            tipos_lugares = {
                "restaurante": ["restaurant"],
                "café": ["cafe"], "cafetería": ["cafe"],
                "farmacia": ["pharmacy"],
                "cajero": ["atm"],
                "gasolinera": ["gas_station"],
                "supermercado": ["supermarket", "grocery_or_supermarket"],
                "parque": ["park"],
                "bar": ["bar"],
                "hotel": ["lodging"],
            }
            tipos = next((v for k, v in tipos_lugares.items() if k in texto_lower), None)
            
            if es_por_nombre:
                places = search_by_text(texto_lower, lat=user_lat, lng=user_lon)
            else:
                places = search_nearby(lat=user_lat, lng=user_lon, radius=1000, types=tipos, max_results=10)
            
            formatted = format_places_response(places, texto_original)
            
            if places and any(w in texto_lower for w in ["navega", "cómo llego", "llévame", "como llego"]):
                p = places[0]
                return ("PAYLOAD", [{
                    "tipo": "show_place_and_confirm_nav",
                    "params": {
                        "name": p["name"],
                        "address": p["address"],
                        "lat": p["lat"],
                        "lng": p["lng"],
                        "place_id": p.get("place_id", "")
                    }
                }], f"He encontrado {p['name']}. ¿Quieres iniciar la navegación?", 0.95)
            
            return ("PAYLOAD", [{
                "tipo": "show_search_result",
                "params": {
                    "query": texto_original, "answer": formatted["text"],
                    "html": formatted["html"], "sources": formatted["sources"], "images": [],
                }
            }], formatted["text"], 0.95)
        
        except ImportError:
            pass
    
    # ════════════════════════════════════════════════════════════════════════
    # NINGÚN RESCATE DISPARÓ
    # ════════════════════════════════════════════════════════════════════════
    return None