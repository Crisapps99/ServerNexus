# payload_builder.py — VERSIÓN CORREGIDA Y COMPLETA CON ACCIONES BÁSICAS
import re
import asyncio
import concurrent.futures
from core.config_and_helpers import (
    PACKAGE_ALIASES, GLOBAL_ACTIONS, FALLBACK_PACKAGES, MESSAGING_APP_PACKAGES,
    _extract_query, _build_music_query, _rescue_open_app,
    _extraer_contacto_llamada_de_texto, _extraer_contacto_videollamada_de_texto,
    _resolver_contacto, _limpiar_mensaje, _validar_y_corregir_params_mensaje,
    _parse_percent, _url_encode_simple, _extraer_destino_navegacion
)
import core.model_loader as _ml
from handlers.llama_handlers import _llama_call, _build_llama3_prompt
_CONTACT_PARAM_KEYS = ("contact", "contacto", "destinatario", "recipient", "para", "nombre_contacto")

def _get_contact_param(params: dict) -> str:
    for k in _CONTACT_PARAM_KEYS:
        v = params.get(k)
        if v:
            return v
    return ""

# ============================================================
# CONSTRUCCIÓN DE PAYLOAD (CORREGIDA)
# ============================================================

async def build_command_payload_async(intent, package, params, texto_original="", metadata=None):
    """
    Construye el payload para Android según el intent y parámetros.
    Retorna lista de acciones (cada una con "tipo" y "params").
    """
    params = params or {}
    metadata = metadata or {}
    texto_lower = texto_original.lower() if texto_original else ""
    contacts_context = metadata.get("contacts", "")
    user_lat = metadata.get("lat")
    user_lon = metadata.get("lon")

    texto_limpio = re.sub(r'[^\w\s]', '', texto_lower).strip()

    # --- CERRAR TODO (MULTI-ACCIÓN) ---
    if any(p in texto_lower for p in ["cierra todo", "cerrar todo", "close all", "cierra todas", "cerrar todas"]):
        return [
            {"tipo": "global_action", "params": {"action": "home"}},        # Ir a inicio
            {"tipo": "global_action", "params": {"action": "recents"}},     # Abrir recientes
            {"tipo": "global_action", "params": {"action": "back"}},        # Volver atrás
        ]
    
    # --- VOLVER AL INICIO ---
    if any(p in texto_lower for p in ["vuelve al inicio", "ve a inicio", "ir a inicio", "home", "inicio"]):
        return [{"tipo": "global_action", "params": {"action": "home"}}]
    
    # --- CERRAR APP ACTUAL ---
    if any(p in texto_lower for p in ["cerrar app", "cierra app", "close app", "cerrar aplicación", "salir app"]):
        return [{"tipo": "global_action", "params": {"action": "back"}}]
    
    # --- CERRAR TODAS LAS APPS (limpiar memoria) ---
    if any(p in texto_lower for p in ["cerrar todas las apps", "limpiar apps", "clear all apps", "matar apps"]):
        return [{"tipo": "global_action", "params": {"action": "recents"}}]
    
    # ============================================================
    # FIN BLOQUE - CONTINÚA CON EL CÓDIGO NORMAL
    # ============================================================

    
    # ========== BLOQUE DE DETECCIÓN DE ACCIONES BÁSICAS (por palabras clave) ==========
    # Se ejecuta ANTES de la normalización para capturar comandos directos

    # --- Linterna ---
    if any(p in texto_lower for p in ["linterna", "flashlight"]):
        state = "on" if any(p in texto_lower for p in ["prende", "enciende", "activar", "on"]) else "off"
        return [{"tipo": "toggle_flashlight", "params": {"state": state}}]

    # --- WiFi ---
    if "wifi" in texto_lower or "wi-fi" in texto_lower:
        state = "on" if any(p in texto_lower for p in ["prende", "enciende", "activar", "on"]) else "off"
        return [{"tipo": "toggle_wifi", "params": {"state": state}}]

    # --- Bluetooth ---
    if "bluetooth" in texto_lower:
        state = "on" if any(p in texto_lower for p in ["prende", "enciende", "activar", "on"]) else "off"
        return [{"tipo": "toggle_bluetooth", "params": {"state": state}}]

    # --- Modo avión ---
    if "avión" in texto_lower or "modo avion" in texto_lower:
        state = "on" if any(p in texto_lower for p in ["activar", "prender", "on"]) else "off"
        return [{"tipo": "toggle_airplane", "params": {"state": state}}]

    # --- No molestar (DND) ---
    if "no molestar" in texto_lower or "dnd" in texto_lower:
        state = "on" if any(p in texto_lower for p in ["activar", "prender", "on"]) else "off"
        return [{"tipo": "toggle_dnd", "params": {"state": state}}]

    # --- Abrir configuración ---
    if any(p in texto_lower for p in ["configuración", "ajustes", "settings"]):
        return [{"tipo": "open_app", "params": {"package": "com.android.settings"}}]

    # --- Abrir notificaciones ---
    if any(p in texto_lower for p in ["notificaciones", "notificacion", "panel de notificaciones"]):
        return [{"tipo": "global_action", "params": {"action": "notifications"}}]

    # --- Apps recientes (multitarea) ---
    if any(p in texto_lower for p in ["recientes", "multitarea", "apps recientes"]):
        return [{"tipo": "global_action", "params": {"action": "recents"}}]


# ========== COMANDOS DE YOUTUBE (por palabras clave) ==========
    texto_lower = texto_original.lower()
    
    # --- Reproducir (play) ---
    if any(p in texto_lower for p in ["reproduce", "pon", "play", "reanuda", "continuar"]):
        # Si es específicamente YouTube
        if "youtube" in texto_lower or "yt" in texto_lower:
            return [{"tipo": "youtube_control", "params": {"comando": "play"}}]
        # Si es música, ya se maneja en otros bloques
    
    # --- Pausar ---
    if any(p in texto_lower for p in ["pausa", "pausar", "pause", "deten"]):
        return [{"tipo": "youtube_control", "params": {"comando": "pausar"}}]
    
    # --- Siguiente canción ---
    if any(p in texto_lower for p in ["siguiente", "next", "siguiente canción", "siguiente tema"]):
        return [{"tipo": "youtube_control", "params": {"comando": "siguiente"}}]
    
    # --- Canción anterior ---
    if any(p in texto_lower for p in ["anterior", "previous", "canción anterior", "tema anterior", "atrás"]):
        return [{"tipo": "youtube_control", "params": {"comando": "anterior"}}]
    
    # --- Adelantar (con segundos) ---
    adelantar_match = re.search(r'adelanta\s*(\d+)\s*(?:segundos?|s)?', texto_lower)
    if adelantar_match:
        segundos = int(adelantar_match.group(1))
        return [{"tipo": "youtube_control", "params": {"comando": "adelantar", "valor": segundos}}]
    
    # --- Retroceder (con segundos) ---
    retroceder_match = re.search(r'retrocede\s*(\d+)\s*(?:segundos?|s)?', texto_lower)
    if retroceder_match:
        segundos = int(retroceder_match.group(1))
        return [{"tipo": "youtube_control", "params": {"comando": "retroceder", "valor": segundos}}]
    
    # --- Pantalla completa ---
    if "pantalla completa" in texto_lower and not any(p in texto_lower for p in ["salir", "quitar", "cerrar"]):
        return [{"tipo": "youtube_control", "params": {"comando": "pantalla_completa"}}]
    
    # --- Salir pantalla completa ---
    if any(p in texto_lower for p in ["salir pantalla completa", "quitar pantalla completa", "cerrar pantalla completa"]):
        return [{"tipo": "youtube_control", "params": {"comando": "salir_pantalla_completa"}}]
    
    # --- Subir volumen (YouTube) ---
    if "sube volumen" in texto_lower and "youtube" in texto_lower:
        return [{"tipo": "youtube_control", "params": {"comando": "subir_volumen"}}]
    
    # --- Bajar volumen (YouTube) ---
    if "baja volumen" in texto_lower and "youtube" in texto_lower:
        return [{"tipo": "youtube_control", "params": {"comando": "bajar_volumen"}}]

    # ========== FIN BLOQUE DE DETECCIÓN ==========

    # NORMALIZACIÓN DE INTENTS
    intent_normalized = intent
    if intent in ("navigate_to", "navegar_a_lugar", "navegar", "navigate", "navegacion"):
        intent_normalized = "navigate"
    elif intent in ("informacion_historica", "buscar_info", "web_search", "busqueda", "search"):
        intent_normalized = "web_search"
    elif intent in ("get_current_location", "query_location", "ubicacion", "ubicación"):
        intent_normalized = "query_location"
    elif intent in ("abrir_app", "open_app", "abrir"):
        intent_normalized = "open_app"
    elif intent in ("pedir_taxi", "request_taxi", "taxi"):
        intent_normalized = "pedir_taxi"
    elif intent in ("expresar_sentimiento", "conversacion", "greet", "chat"):
        intent_normalized = "conversacion"

    if intent_normalized != intent:
        print(f"   [PAYLOAD] Intent normalizado: '{intent}' -> '{intent_normalized}'")
   
    if intent_normalized == "make_call" and "whatsapp" in texto_lower:
        intent_normalized = "whatsapp_call"
        print("   [PAYLOAD] Forzado make_call -> whatsapp_call (mención de 'whatsapp' en el texto)")

    if intent_normalized == "send_message":
        empieza_con_llamar = bool(re.match(r"^\s*(llama|llamale|llamame|llámale|llámame)\b", texto_lower))
        tiene_mensaje = bool((params.get("message") or params.get("mensaje", "")).strip())
        if empieza_con_llamar and not tiene_mensaje:
            intent_normalized = "whatsapp_call" if "whatsapp" in texto_lower else "make_call"
            print(f"   [PAYLOAD] Forzado send_message -> {intent_normalized} (texto de llamada sin mensaje real)")

    # --- 1. INTENTS GLOBALES (acciones sin parámetros) ---
    if intent_normalized in GLOBAL_ACTIONS:
        return [{"tipo": "global_action", "params": {"action": GLOBAL_ACTIONS[intent_normalized]}}]

    # --- WHATSAPP CALL ---
    if intent_normalized == "whatsapp_call":
        contact = _get_contact_param(params) or _extraer_contacto_llamada_de_texto(texto_original)
        if contacts_context:
            resolved = _resolver_contacto(contact, contacts_context)
            if resolved: contact = resolved
        if contact:
            return [{"tipo": "call_whatsapp", "params": {"contact": contact}}]
        return []

    # --- 2. SWIPES Y SCROLL ---
    if intent_normalized == "scroll_down":   return [{"tipo": "scroll", "params": {"direction": "down"}}]
    if intent_normalized == "scroll_up":     return [{"tipo": "scroll", "params": {"direction": "up"}}]
    if intent_normalized == "swipe_left":    return [{"tipo": "swipe", "params": {"direction": "left"}}]
    if intent_normalized == "swipe_right":   return [{"tipo": "swipe", "params": {"direction": "right"}}]
    if intent_normalized == "swipe_up":      return [{"tipo": "swipe", "params": {"direction": "up"}}]
    if intent_normalized == "swipe_down":    return [{"tipo": "swipe", "params": {"direction": "down"}}]

    # --- 3. CONSULTAS DE HORA/FECHA ---
    if intent_normalized == "query_time":    return [{"tipo": "query_time", "params": {}}]
    if intent_normalized == "query_date":    return [{"tipo": "query_date", "params": {}}]

    # --- 4. NAVEGACIÓN ---
    if intent_normalized == "navigate":
        destino = params.get("destination") or params.get("destino") or _extraer_destino_navegacion(texto_original)
        if not destino:
            return []

        if user_lat is not None and user_lon is not None:
            try:
                from services.google_places import search_by_text
                places = search_by_text(destino, lat=user_lat, lng=user_lon)
                if places:
                    p = places[0]
                    return [{
                        "tipo": "navigate",
                        "params": {
                            "destination_lat": p["lat"],
                            "destination_lng": p["lng"],
                            "destination_name": p["name"],
                            "address": p.get("address", ""),
                            "place_id": p.get("place_id", "")
                        }
                    }]
            except ImportError:
                pass

        # Fallback: abrir maps con la búsqueda
        return [{"tipo": "open_app", "params": {"package": "com.google.android.apps.maps", "query": destino}}]

    # --- 5. UBICACIÓN ACTUAL ---
    if intent_normalized == "query_location":
        if user_lat is not None and user_lon is not None:
            try:
                from services.google_places import reverse_geocode, search_nearby

                direccion = reverse_geocode(user_lat, user_lon)
                if not direccion:
                    raise Exception("No se obtuvo dirección")

                components = direccion.get("address_components", [])
                calles = []
                ciudad = ""
                for comp in components:
                    tipos = comp.get("types", [])
                    if "route" in tipos:
                        calles.append(comp.get("long_name", ""))
                    if "locality" in tipos or "administrative_area_level_1" in tipos:
                        ciudad = comp.get("long_name", "")

                if not calles:
                    formatted = direccion.get("formatted_address", "")
                    if "," in formatted:
                        calles_texto = formatted.split(",")[0].strip()
                    else:
                        calles_texto = formatted
                else:
                    calles_texto = " y ".join(calles[:2]) if len(calles) >= 2 else calles[0]

                referencia = ""
                try:
                    lugares = search_nearby(user_lat, user_lon, radius=300, max_results=1)
                    if lugares and lugares[0].get("name"):
                        referencia = f" cerca de <b>{lugares[0]['name']}</b>"
                except Exception as e:
                    print(f"[PAYLOAD] Error buscando referencia: {e}")

                respuesta = f"Estás en {calles_texto}{referencia}. {ciudad}"
                html = f"""
                <div style='font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
                            padding: 16px; background: #1E1E2E; border-radius: 20px; margin: 8px 4px;'>
                    <div style='display: flex; align-items: center; gap: 10px; margin-bottom: 14px;'>
                        <span style='font-size: 28px;'></span>
                        <span style='font-size: 20px; font-weight: 700; color: #FFFFFF;'>Ubicación actual</span>
                    </div>
                    <div style='font-size: 17px; color: #E2E8F0; line-height: 1.5; margin-bottom: 10px;'>
                        Estás en <b>{calles_texto}</b>{referencia}.
                    </div>
                    <div style='font-size: 15px; color: #94A3B8;'>
                         {ciudad if ciudad else "Ubicación cercana"}
                    </div>
                    <div style='margin-top: 16px; padding: 12px; background: rgba(255,255,255,0.05); border-radius: 16px; text-align: center;'>
                        <a href='https://www.google.com/maps?q={user_lat},{user_lon}' 
                           style='color: #38BDF8; text-decoration: none; font-weight: 600;'>
                            Ver en Google Maps →
                        </a>
                    </div>
                </div>
                """
                return [{
                    "tipo": "show_search_result",
                    "params": {
                        "query": "ubicación actual",
                        "answer": respuesta,
                        "html": html,
                        "sources": ["Google Maps"],
                        "images": []
                    }
                }]
            except Exception as e:
                print(f"[PAYLOAD] Error en query_location: {e}")
                import traceback
                traceback.print_exc()
                try:
                    from services.google_places import reverse_geocode
                    direccion = reverse_geocode(user_lat, user_lon)
                    direccion_texto = direccion.get("formatted_address", "Ubicación desconocida")
                except:
                    direccion_texto = f"Coordenadas: {user_lat:.6f}, {user_lon:.6f}"

                respuesta = f"Estás en {direccion_texto}"
                html = f"""
                <div style='padding: 16px; background: #1E1E2E; border-radius: 20px;'>
                    <p style='color: #E2E8F0; font-size: 16px;'>📍 <b>Ubicación actual</b></p>
                    <p style='color: #94A3B8;'>{direccion_texto}</p>
                    <a href='https://www.google.com/maps?q={user_lat},{user_lon}' style='color: #38BDF8;'>Ver en mapa</a>
                </div>
                """
                return [{
                    "tipo": "show_search_result",
                    "params": {
                        "query": "ubicación actual",
                        "answer": respuesta,
                        "html": html,
                        "sources": ["Google Maps"],
                        "images": []
                    }
                }]
        return []

    # --- 6. ABRIR APP ---
    if intent_normalized == "open_app":
        app_name = params.get("app") or params.get("app_name") or texto_lower
        for prefix in ["abre", "abrir", "la app", "la aplicación"]:
            app_name = app_name.replace(prefix, "").strip()
        app_map = {
            "facebook": "com.facebook.katana",
            "whatsapp": "com.whatsapp",
            "spotify": "com.spotify.music",
            "youtube": "com.google.android.youtube",
            "maps": "com.google.android.apps.maps",
            "chrome": "com.android.chrome",
            "gmail": "com.google.android.gm",
            "instagram": "com.instagram.android",
            "twitter": "com.twitter.android",
            "telegram": "org.telegram.messenger",
            "tiktok": "com.zhiliaoapp.musically",
            "netflix": "com.netflix.mediaclient",
            "rappi": "com.rappi",
            "uber": "com.ubercab",
            "didí": "com.didiglobal.passenger",
        }
        pkg = app_map.get(app_name.lower())
        if not pkg:
            pkg = PACKAGE_ALIASES.get(app_name.lower())
        if pkg:
            return [{"tipo": "open_app", "params": {"package": pkg}}]
        return []

        # --- 7. PEDIR TAXI ---
    if intent_normalized == "pedir_taxi":
        destino = params.get("destination") or params.get("destino") or texto_original
        # Intentar extraer destino de la frase completa
        if destino == texto_original or destino == texto_lower:
            match = re.search(r'(?:taxi|uber|pedir|llamar)\s+(?:un\s+)?(?:taxi|uber)?\s*(?:a|para|hacia|al|a la)?\s+(.+)', texto_original, re.IGNORECASE)
            if match:
                destino = match.group(1).strip()
        if not destino:
            # Si no hay destino, solo abrir la app
            return [{"tipo": "open_app", "params": {"package": "com.ubercab"}}]

        # Intentar obtener coordenadas del destino
        lat = metadata.get("lat")
        lon = metadata.get("lon")
        coords_destino = None
        destino_nombre = destino

        if lat is not None and lon is not None:
            try:
                from services.google_places import search_by_text
                places = search_by_text(destino, lat=lat, lng=lon)
                if places:
                    p = places[0]
                    coords_destino = (p["lat"], p["lng"])
                    destino_nombre = p["name"]
            except Exception as e:
                print(f"[PAYLOAD] Error en Places: {e}")

        if coords_destino:
            # Deeplink con coordenadas
            dropoff_lat, dropoff_lng = coords_destino
            deeplink = f"uber://?action=setPickup&pickup=my_location&dropoff[latitude]={dropoff_lat}&dropoff[longitude]={dropoff_lng}&dropoff[nickname]={destino_nombre}"
            return [{
                "tipo": "open_uber",
                "params": {
                    "pickup_lat": lat,
                    "pickup_lng": lon,
                    "dropoff_lat": dropoff_lat,
                    "dropoff_lng": dropoff_lng,
                    "dropoff_name": destino_nombre,
                    "deeplink": deeplink
                }
            }]
        else:
            # Fallback: abrir Uber con búsqueda del destino (usando intent)
            # Algunas versiones de Uber soportan deep link con dropoff
            deeplink_fallback = f"uber://?dropoff[nickname]={destino_nombre}"
            return [{
                "tipo": "android_intent",
                "action": "android.intent.action.VIEW",
                "data": deeplink_fallback,
                "package": "com.ubercab"
            }]

    # --- 8. LLAMADAS Y MENSAJES ---
    if intent_normalized == "make_call":
        contact = _get_contact_param(params) or _extraer_contacto_llamada_de_texto(texto_original)
        if contacts_context:
            resolved = _resolver_contacto(contact, contacts_context)
            if resolved: contact = resolved
        if contact:
            return [{"tipo": "call_contact", "params": {"contact": contact}}]
        return []

    if intent_normalized == "video_call":
        contact = _get_contact_param(params) or _extraer_contacto_videollamada_de_texto(texto_original)
        if contacts_context:
            resolved = _resolver_contacto(contact, contacts_context)
            if resolved: contact = resolved
        if contact:
            return [{"tipo": "video_call_contact", "params": {"contact": contact, "package": "com.whatsapp"}}]
        return []

    if intent_normalized == "send_message":
        contact = _get_contact_param(params) or _extraer_contacto_llamada_de_texto(texto_original)
        message = params.get("message") or params.get("mensaje", "")
        message = _limpiar_mensaje(message, texto_original)
        contact, message = _validar_y_corregir_params_mensaje(contact, message, texto_original, contacts_context)
        if contact and message:
            return [{"tipo": "send_whatsapp", "params": {"contact": contact, "message": message}}]
        return []

    # --- 9. REPRODUCCIÓN ---
    if intent_normalized == "play_music":
        query = _build_music_query(params, texto_original)
        return [{"tipo": "android_intent", "action": "android.intent.action.VIEW",
                 "data": f"spotify:play?uri=spotify:search:{_url_encode_simple(query)}",
                 "package": "com.spotify.music"}]

    if intent_normalized == "play_video":
        query = _build_music_query(params, texto_original)
        return [{"tipo": "android_intent", "action": "android.intent.action.VIEW",
                 "data": f"https://www.youtube.com/results?search_query={_url_encode_simple(query)}&autoplay=1",
                 "package": "com.google.android.youtube"}]

    # --- 10. CÁMARA ---
    if intent_normalized == "take_photo":
        frontal = "selfie" in texto_lower or "frontal" in texto_lower
        portrait = "retrato" in texto_lower
        delay = params.get("delay_seconds", 0)
        return [{"tipo": "take_photo_auto", "params": {"frontal": frontal, "portrait": portrait, "delay_seconds": delay}}]

    if intent_normalized == "take_selfie":
        delay = params.get("delay_seconds", 3)
        return [{"tipo": "take_photo_auto", "params": {"frontal": True, "portrait": False, "delay_seconds": delay}}]

    if intent_normalized == "record_video":
        frontal = "selfie" in texto_lower or "frontal" in texto_lower
        duration = params.get("duration", 0)
        return [{"tipo": "record_video_auto", "params": {"frontal": frontal, "duration": duration}}]

    # --- 11. AJUSTES ---
    if intent_normalized == "adjust_volume":
        percent = _parse_percent(params, texto_original)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos"]) else "up"
        return [{"tipo": "adjust_volume", "params": {"direction": direction, "percent": percent}} if percent is not None
                else {"tipo": "adjust_volume", "params": {"direction": direction, "steps": 1}}]

    if intent_normalized == "adjust_brightness":
        percent = _parse_percent(params, texto_original)
        direction = "down" if any(w in texto_lower for w in ["baja", "reduce", "menos", "oscurece"]) else "up"
        return [{"tipo": "adjust_brightness", "params": {"direction": direction, "percent": percent}} if percent is not None
                else {"tipo": "adjust_brightness", "params": {"direction": direction, "steps": 1}}]

    # --- 12. ALARMA ---
    if intent_normalized == "set_alarm":
        return [{"tipo": "set_alarm", "params": {"hour": params.get("hour", 7), "minute": params.get("minute", 0), "label": params.get("label", "")}}]

            # --- 13. BÚSQUEDA WEB ---
    if intent_normalized == "web_search":
        query = params.get("query") or texto_original

        # Primero, si es búsqueda de lugares, usar Google Places (ya lo tienes)
        palabras_lugares = ["restaurante", "hotel", "café", "cafetería", "bar", "farmacia",
                            "supermercado", "parque", "cine", "gimnasio", "cerca", "cercano",
                            "recomienda", "recomendación", "dónde comer", "donde comer",
                            "lugares", "comer", "cenar", "almorzar"]
        es_busqueda_lugares = any(palabra in texto_lower for palabra in palabras_lugares)

        if es_busqueda_lugares and user_lat is not None and user_lon is not None:
            try:
                from services.google_places import buscar_recomendaciones
                resultado = buscar_recomendaciones(query, user_lat, user_lon)
                if resultado:
                    return [{
                        "tipo": "show_search_result",
                        "params": {
                            "query": query,
                            "answer": resultado.get("response_text", "No encontré recomendaciones."),
                            "html": resultado.get("html", ""),
                            "sources": resultado.get("sources", []),
                            "images": resultado.get("images", [])
                        }
                    }]
            except Exception as e:
                print(f"[Recomendaciones] Error: {e}")

        # Búsqueda web general con Brave/Serper
        try:
            from server import _buscar_brave
            resultado = _buscar_brave(query)

            # ============================================================
            # CONSTRUIR HTML ELEGANTE (estilo Nexus) - SIN BARRAS INVERTIDAS DENTRO DE F-STRINGS
            # ============================================================
            html_parts = []

            # Respuesta principal 
            answer = resultado.get("answer", "No encontré información.")
            if answer:
                # Preprocesar para evitar backslashes dentro de f-string
                answer_html = answer.replace('\n', '<br/>')
                html_parts.append(f"""
                <div style="background: #1E1E2E; border-radius: 24px; padding: 20px; margin-bottom: 16px; 
                            border: 1px solid rgba(255,255,255,0.06);">
                    <div style="color: #E8E8F0; font-size: 16px; line-height: 1.6;">
                        {answer_html}
                    </div>
                </div>
                """)

            # 2. Imágenes 
            if resultado.get("image_urls"):
                html_parts.append("""
                <div style="margin-bottom: 16px;">
                    <div style="display: flex; gap: 12px; overflow-x: auto; padding: 4px 2px;">
                """)
                for img in resultado["image_urls"][:6]:
                    html_parts.append(f"""
                    <img src="{img}" style="min-width: 120px; height: 120px; object-fit: cover; 
                                border-radius: 16px; flex-shrink: 0; background: #2A2A3A;" />
                    """)
                html_parts.append("</div></div>")

            # 3. Mapa / lugar 
            if resultado.get("mapa"):
                mapa = resultado["mapa"]
                title = mapa.get('title', 'Lugar')
                address = mapa.get('address', '')
                rating = mapa.get('rating', 'N/A')
                html_parts.append(f"""
                <div style="background: #1A1A2E; border-radius: 20px; padding: 16px; margin-bottom: 16px; 
                            border: 1px solid rgba(255,255,255,0.05);">
                    <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px;">
                        <span style="font-size: 20px;">📍</span>
                        <span style="font-weight: 700; color: #FFFFFF; font-size: 16px;">{title}</span>
                    </div>
                    <div style="color: #94A3B8; font-size: 14px; margin-bottom: 4px;">
                        {address}
                    </div>
                    <div style="color: #FBBF24; font-size: 14px;">
                         {rating}/5
                    </div>
                </div>
                """)

            # 4. Fuentes 
            if resultado.get("titulos_fuentes"):
                html_parts.append("""
                <div style="margin-bottom: 16px; padding: 12px; background: #13131A; border-radius: 16px;">
                    <div style="color: #94A3B8; font-size: 13px; font-weight: 600; margin-bottom: 8px;">📚 FUENTES</div>
                """)
                for f in resultado["titulos_fuentes"][:5]:
                    title = f.get("title", "Fuente")
                    url = f.get("url", "#")
                    html_parts.append(f"""
                    <div style="margin-bottom: 6px;">
                        <a href="{url}" style="color: #4DEEE9; text-decoration: none; font-size: 14px; display: flex; gap: 6px; align-items: center;">
                            <span style="color: #4DEEE9;">•</span> {title}
                        </a>
                    </div>
                    """)
                html_parts.append("</div>")

            # 5. Noticias 
            if resultado.get("noticias"):
                html_parts.append("""
                <div style="margin-bottom: 16px; padding: 12px; background: #13131A; border-radius: 16px;">
                    <div style="color: #94A3B8; font-size: 13px; font-weight: 600; margin-bottom: 8px;">📰 NOTICIAS RECIENTES</div>
                """)
                for n in resultado["noticias"][:3]:
                    titulo = n.get('titulo', '')
                    fuente = n.get('fuente', '')
                    html_parts.append(f"""
                    <div style="margin-bottom: 6px; font-size: 14px; color: #E8E8F0; display: flex; gap: 8px;">
                        <span style="color: #4DEEE9;">▸</span>
                        {titulo}
                        <span style="color: #94A3B8; font-size: 12px;">({fuente})</span>
                    </div>
                    """)
                html_parts.append("</div>")

            # 6. Preguntas relacionadas
            if resultado.get("preguntas_relacionadas"):
                html_parts.append("""
                <div style="margin-bottom: 16px; padding: 12px; background: #13131A; border-radius: 16px;">
                    <div style="color: #94A3B8; font-size: 13px; font-weight: 600; margin-bottom: 8px;">❓ PREGUNTAS RELACIONADAS</div>
                """)
                for p in resultado["preguntas_relacionadas"][:3]:
                    pregunta = p.get('pregunta', '')
                    html_parts.append(f"""
                    <div style="margin-bottom: 6px; font-size: 14px; color: #4DEEE9; display: flex; gap: 6px;">
                        <span>•</span> {pregunta}
                    </div>
                    """)
                html_parts.append("</div>")

            # 7. Botón Ver más 
            query_encoded = query.replace(' ', '+')
            html_parts.append(f"""
            <div style="text-align: center; margin-top: 8px;">
                <a href="https://www.google.com/search?q={query_encoded}" 
                   style="display: inline-block; background: #2A2A3A; color: #4DEEE9; 
                          padding: 12px 24px; border-radius: 40px; text-decoration: none; font-weight: 600; 
                          border: 1px solid rgba(77, 238, 233, 0.3); font-size: 14px;">
                    Ver más en Google ↗
                </a>
            </div>
            """)

            html_completo = "\n".join(html_parts)

            return [{
                "tipo": "show_search_result",
                "params": {
                    "query": query,
                    "answer": resultado.get("answer", "No encontré información."),
                    "html": html_completo,
                    "sources": resultado.get("fuentes", []),
                    "images": resultado.get("image_urls", [])
                }
            }]
        except ImportError:
            print("[PAYLOAD] Error: no se pudo importar _buscar_brave")
            return []

# ============================================================
# RESPUESTA NATURAL ASÍNCRONA (CORREGIDA)
# ============================================================

async def _respuesta_natural_async(intent: str, params: dict, texto: str) -> str:
    """Genera una respuesta de confirmación de acción."""
    p = params or {}
    plantillas = {
        "open_app": lambda: f"Abriendo {p.get('app','la aplicación')}.",
        "navigate": lambda: f"Iniciando navegación hacia {p.get('destination','el destino')}.",
        "make_call": lambda: f"Llamando a {p.get('contact','el contacto')}.",
        "send_message": lambda: f"Enviando mensaje a {p.get('contact','el contacto')}.",
        "take_photo": lambda: "Abriendo la cámara.",
        "take_selfie": lambda: "Abriendo cámara frontal para selfie.",
        "adjust_volume": lambda: (f"Volumen al {p['percent']}%." if "percent" in p else f"{'Subiendo' if p.get('direction','up')=='up' else 'Bajando'} el volumen."),
        "adjust_brightness": lambda: (f"Brillo al {p['percent']}%." if "percent" in p else f"{'Aumentando' if p.get('direction','up')=='up' else 'Reduciendo'} el brillo."),
        "web_search": lambda: f"Buscando '{p.get('query',texto)}' en la web.",
        "query_time": lambda: "Consultando la hora.",
        "query_date": lambda: "Consultando la fecha.",
        "go_back": lambda: "Regresando atrás.",
        "go_home": lambda: "Volviendo a inicio.",
        "take_screenshot": lambda: "Capturando pantalla.",
        "set_alarm": lambda: f"Alarma configurada para las {p.get('hour','?')}:{p.get('minute','00')}.",
        "record_video": lambda: "Abriendo cámara para grabar video.",
        "play_music": lambda: f"Reproduciendo {p.get('query','música')}.",
        "play_video": lambda: f"Buscando '{p.get('query',texto)}' en YouTube.",
        "pedir_taxi": lambda: "Abriendo aplicación de taxi.",
        "query_location": lambda: "Obteniendo tu ubicación.",
        "toggle_flashlight": lambda: f"Linterna {p.get('state','toggle')}.",
        "toggle_wifi": lambda: f"WiFi {p.get('state','toggle')}.",
        "toggle_bluetooth": lambda: f"Bluetooth {p.get('state','toggle')}.",
        "toggle_airplane": lambda: f"Modo avión {p.get('state','toggle')}.",
        "toggle_dnd": lambda: f"No molestar {p.get('state','toggle')}.",
    }
    fn = plantillas.get(intent)
    if fn:
        return fn()
    return f"Ejecutando {intent.replace('_',' ')}."