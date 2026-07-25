# # hybrid_classifier.py

# import re
# import json
# from config_and_helpers import (
#     _PATRONES_CONV, COMMAND_INTENTS, CONVERSATIONAL_INTENTS
# )
# import model_loader as _ml
# from llama_handlers import _llama_call, _build_llama3_prompt


# def classify_simple_command(texto: str) -> dict:
#     """
#     NIVEL 1: Clasificación rápida con REGEX.
#     Categorías: CONVERSACION, BUSQUEDA, UBICACION, COMANDO, NAVEGACION, UNCERTAIN
#     """
#     text_lower = texto.lower().strip()

#     # ── UBICACIÓN ─────────────────────────────────────────────────────────────
#     ubicacion_patterns = [
#         r"d[oó]nde\s+estoy", r"ubicaci[oó]n\s+actual",
#         r"qu[eé]\s+lugar\s+es\s+este", r"d[oó]nde\s+me\s+encuentro",
#         r"dime\s+d[oó]nde\s+estoy",
#     ]
#     for p in ubicacion_patterns:
#         if re.search(p, text_lower):
#             return {"categoria": "UBICACION", "confianza": 0.99,
#                     "razon": "ubicacion_clara", "intent_hint": "location"}

#     # hybrid_classifier.py - Agregar en classify_simple_command()

#     # ── COMANDOS DE LLAMADA ──────────────────────────────────────────────────────
#     llamada_patterns = [
#         (r"^(llama|llámale|llamale|marcar|llamar)\s+(?:por\s*whatsapp|a)", 0.98),
#         (r"whatsapp\s+a\s+", 0.95),
#     ]
#     for pattern, conf in llamada_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "COMANDO", "confianza": conf,
#                     "razon": "comando_llamada", "intent_hint": "call_whatsapp"}
#     # ── CONVERSACIÓN ──────────────────────────────────────────────────────────
#     conv_patterns = [
#         (r"^(hola|hi|hey|buenas|buenos|saludos|ey|oye)\b", 0.99),
#         (r"^(c[oó]mo\s+est[aá]s|c[oó]mo\s+te\s+va|qu[eé]\s+tal)\b", 0.98),
#         (r"^(gracias|de\s+nada|perd[oó]n|disculpa|lo\s+siento)\b", 0.96),
#         (r"^(qui[eé]n\s+eres|qu[eé]\s+eres|c[oó]mo\s+te\s+llamas)", 0.94),
#         (r"^(cu[eé]ntame|plat[ií]came)\s+", 0.92),
#         (r"^(qu[eé]\s+haces|qu[eé]\s+est[aá]s\s+haciendo)", 0.90),
#         (r"^(todo\s+bien|genial|perfecto|excelente|muy\s+bien)", 0.85),
#         (r"^(buenos\s+d[ií]as|buenas\s+tardes|buenas\s+noches)\b", 0.95),
#     ]
#     for pattern, conf in conv_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "CONVERSACION", "confianza": conf,
#                     "razon": "conversacion_clara", "intent_hint": "conversational"}

#     # ── BÚSQUEDA LOCAL (lugares cercanos) ─────────────────────────────────────
#     lugar_keywords = [
#         "hospital", "hospitales", "farmacia", "farmacias",
#         "restaurante", "restaurantes", "café", "cafetería",
#         "supermercado", "gasolinera", "banco", "bancos",
#         "parque", "hotel", "cine", "gimnasio", "cajero",
#     ]
#     cerca_keywords = ["cerca", "cercano", "cercanos", "cercanas",
#                       "alrededor", "próximo", "proximo"]

#     for lugar in lugar_keywords:
#         if lugar in text_lower and any(kw in text_lower for kw in cerca_keywords):
#             return {"categoria": "BUSQUEDA", "confianza": 0.96,
#                     "razon": f"busqueda_local_{lugar}", "intent_hint": "local_search"}

#     local_patterns = [
#         (r"busca\s+(?:los?\s+|las?\s+)?(\w+)\s+(?:más\s+)?cerc", 0.95),
#         (r"encuentra\s+(?:los?\s+|las?\s+)?(\w+)\s+cerc", 0.93),
#         (r"qu[eé]\s+hay\s+(?:de\s+)?(\w+)\s+cerc", 0.90),
#     ]
#     for pattern, conf in local_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "BUSQUEDA", "confianza": conf,
#                     "razon": "busqueda_local_patron", "intent_hint": "local_search"}

#     # ── NAVEGACIÓN ────────────────────────────────────────────────────────────
#     nav_patterns = [
#         (r"^(ll[eé]vame|llevame|navega|nav[eé]game|ir\s+a|voy\s+a)\s+", 0.96),
#         (r"^(c[oó]mo\s+llego|c[oó]mo\s+voy)\s+(?:a|hacia)", 0.95),
#         (r"^(d[oó]nde\s+queda|d[oó]nde\s+est[aá])\s+", 0.90),
#         (r"\b(google\s+maps|mapa|ruta|direcci[oó]n)\b", 0.84),
#     ]
#     for pattern, conf in nav_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "NAVEGACION", "confianza": conf,
#                     "razon": "navegacion_clara", "intent_hint": "navigate"}

#     # ── COMANDOS TELEFÓNICOS (incluye mensajes) ──
#     phone_patterns = [
#         (r"^(?:de\s+)?(envía|envia|manda|escríbele|escribele|dile)\s+.*(mensaje|whatsapp|sms)", 0.95),
#         (r"^(?:de\s+)?(whatsapp|telegram)\s+a\s+", 0.93),
#     ]
#     for pattern, conf in phone_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "COMANDO", "confianza": conf,
#                     "razon": "comando_telefonico", "intent_hint": "send_message"}

#     # ── COMANDOS MEDIA ────────────────────────────────────────────────────────
#     media_patterns = [
#         (r"^(reproduce|pon|ponme|toca|dale\s+play|play)\s+", 0.92),
#         (r"^(busca|pasa)\s+.*(m[uú]sica|canci[oó]n|video|youtube|spotify)", 0.90),
#     ]
#     for pattern, conf in media_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "COMANDO", "confianza": conf,
#                     "razon": "comando_media", "intent_hint": "media"}

#     # ── COMANDOS DISPOSITIVO ──────────────────────────────────────────────────
#     device_patterns = [
#         (r"^(foto|selfie|grabar|captura|screenshot)\b", 0.97),
#         (r"^(alarma|desp[ié]rtame|pon\s+alarma|despertador)", 0.98),
#         (r"^(qu[eé]\s+hora|qu[eé]\s+d[ií]a|qu[eé]\s+fecha)", 0.99),
#         (r"^(sube|baja)\s+(volumen|brillo)", 0.94),
#         (r"^(desliza|swipe|scroll)\s+(izquierda|derecha|arriba|abajo)", 0.96),
#         (r"^(atr[aá]s|salir|volver|home|inicio)\b", 0.98),
#         (r"^(silencio|mute|silencia|enmudece)", 0.95),
#         (r"^(enciende|apaga|prende)\s+(wifi|bluetooth|linterna|flash)", 0.92),
#     ]
#     for pattern, conf in device_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "COMANDO", "confianza": conf,
#                     "razon": "comando_device", "intent_hint": "device"}

#     # ── BÚSQUEDA DE INFORMACIÓN ───────────────────────────────────────────────
#     search_patterns = [
#         (r"^(qu[eé]\s+es|qui[eé]n\s+es|c[oó]mo\s+funciona)", 0.95),
#         (r"^(cu[eé]ntame|expl[ií]came|dime\s+sobre|dime\s+acerca\s+de)", 0.93),
#         (r"^(busca|investiga|averigua)\s+", 0.88),
#         (r"^(qu[eé]\s+significa|significado\s+de)", 0.92),
#         (r"^(qui[eé]n\s+fue|qu[eé]\s+pas[oó]|cu[aá]ndo\s+fue)", 0.90),
#         (r"^(h[aá]blame\s+de|h[aá]blame\s+de)", 0.88),
#         (r"^(cu[aá]l\s+es\s+la|cu[aá]les\s+son)", 0.82),
#     ]
#     for pattern, conf in search_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "BUSQUEDA", "confianza": conf,
#                     "razon": "busqueda_info", "intent_hint": "web_search"}

#     # ── VERBOS DÉBILES ────────────────────────────────────────────────────────
#     weak_patterns = [
#         (r"^(abre|abrir)\s+", 0.72),
#         (r"^(crea|genera|configura|ajusta)\s+", 0.70),
#         (r"^(instala|descarga|elimina|borra)\s+", 0.68),
#     ]
#     for pattern, conf in weak_patterns:
#         if re.search(pattern, text_lower):
#             return {"categoria": "COMANDO", "confianza": conf,
#                     "razon": "verbo_accion_debil", "intent_hint": "open_or_config"}

#     # Apps mencionadas
#     if re.search(r"\b(facebook|instagram|twitter|whatsapp|spotify|youtube|maps|chrome|gmail|telegram)\b", text_lower):
#         if any(v in text_lower for v in ["abre", "abrir", "pon", "inicia"]):
#             return {"categoria": "COMANDO", "confianza": 0.78,
#                     "razon": "comando_app", "intent_hint": "open_app"}

#     # Patrones conversacionales generales
#     if any(re.search(p, text_lower) for p in _PATRONES_CONV):
#         return {"categoria": "CONVERSACION", "confianza": 0.82,
#                 "razon": "patron_conv_general", "intent_hint": "conversational"}

#     return {"categoria": "UNCERTAIN", "confianza": 0.0,
#             "razon": "sin_patron_regex", "intent_hint": None}


# def classify_with_llama(texto: str) -> dict:
#     """NIVEL 2: Clasificación con LLaMA para casos ambiguos."""
#     if not _ml.LLAMA_AVAILABLE:
#         return {"categoria": "COMANDO", "confianza": 0.5,
#                 "razon": "llama_unavailable_fallback", "intent_hint": None}

#     system = (
#         "Clasifica el texto en UNA sola categoría.\n"
#         "Responde ÚNICAMENTE con una de estas palabras:\n"
#         "CONVERSACION, BUSQUEDA, UBICACION, COMANDO, NAVEGACION\n"
#         "Nada más, solo la palabra."
#     )

#     try:
#         raw = _llama_call(
#             _build_llama3_prompt(system, f'"{texto}"'),
#             max_new_tokens=5,  # Solo una palabra
#             temperature=0.0,
#             top_p=1.0
#         )
#         raw = raw.strip().upper()
        
#         categorias_validas = {
#             "CONVERSACION": "CONVERSACION",
#             "BUSQUEDA": "BUSQUEDA", 
#             "UBICACION": "UBICACION",
#             "COMANDO": "COMANDO",
#             "NAVEGACION": "NAVEGACION"
#         }
        
#         # Busca la palabra clave en la respuesta
#         for key, cat in categorias_validas.items():
#             if key in raw:
#                 return {
#                     "categoria": cat,
#                     "confianza": 0.78,
#                     "razon": "llama_classification",
#                     "intent_hint": None
#                 }
                
#         # Fallback si no encuentra coincidencia
#         print(f"[classify_with_llama] Sin coincidencia en: {raw[:50]}")
        
#     except Exception as e:
#         print(f"[classify_with_llama] Error: {e}")

#     return {"categoria": "COMANDO", "confianza": 0.5,
#             "razon": "llama_error_fallback", "intent_hint": None}


# def classify_intent_hybrid(texto: str) -> dict:
#     """
#     Flujo híbrido:
#     1. REGEX rápido (< 5ms)
#     2. Si confianza < 0.75 → LLaMA (200-300ms)
#     """
#     regex_result = classify_simple_command(texto)

#     if regex_result["confianza"] >= 0.80:
#         regex_result["pipeline"] = "regex"
#         print(f"   [HYBRID] REGEX confía: {regex_result['categoria']} ({regex_result['confianza']:.2f})")
#         return regex_result

#     if regex_result["categoria"] == "UNCERTAIN":
#         print(f"   [HYBRID] REGEX uncertain → llamando LLaMA")
#         llama_result = classify_with_llama(texto)
#         llama_result["pipeline"] = "llama"
#         return llama_result

#     if 0.68 <= regex_result["confianza"] < 0.80:
#         print(f"   [HYBRID] REGEX baja confianza ({regex_result['confianza']:.2f}) → verificando con LLaMA")
#         llama_result = classify_with_llama(texto)
#         if llama_result["confianza"] > regex_result["confianza"]:
#             llama_result["pipeline"] = "llama_verification"
#             return llama_result
#         regex_result["pipeline"] = "regex_verified"
#         return regex_result

#     return {"categoria": "COMANDO", "confianza": 0.5,
#             "razon": "fallback_unknown", "pipeline": "fallback", "intent_hint": None}