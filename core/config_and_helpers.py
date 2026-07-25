import re, unicodedata
from datetime import datetime, timedelta
# config_and_helpers.py

INTENTS_SOPORTADOS = [
    "navigate",
    "query_location",
    "open_app",
    "pedir_taxi",
    "make_call",
    "video_call",
    "send_message",
    "play_music",
    "play_video",
    "take_photo",
    "take_selfie",
    "record_video",
    "adjust_volume",
    "adjust_brightness",
    "set_alarm",
    "web_search",
    "go_back",
    "go_home",
    "take_screenshot",
    "lock_screen",
    "scroll_down",
    "scroll_up",
    "swipe_left",
    "swipe_right",
    "swipe_up",
    "swipe_down",
    "query_time",
    "query_date",
    "whatsapp_call",
]
# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTES / TABLAS
# ══════════════════════════════════════════════════════════════════════════════
COMMAND_INTENTS = {
    "open_app","play_music","play_video","make_call","video_call",
    "send_message","send_email","navigate","web_search",
    "set_alarm","set_timer","set_reminder","create_note","translate",
    "take_photo","take_screenshot","scan_qr",
    "adjust_volume","adjust_brightness",
    "toggle_wifi","toggle_bluetooth","toggle_flashlight","toggle_hotspot",
    "toggle_data","toggle_location","airplane_mode","toggle_nfc",
    "toggle_rotation","mute_phone","do_not_disturb",
    "check_weather","check_battery","check_storage",
    "query_time","query_date","lock_screen","unlock_screen","reboot_device",
    "open_settings","open_contacts",
    "go_home","go_back","open_recent_apps",
    "scroll_down","scroll_up","swipe_left","swipe_right",
    "read_notifications","clear_notifications",
    "open_notification","reply_notification","summarize_notifications",
    "record_video","take_selfie","portrait_mode","switch_camera","open_camera",
    "start_navigation","cancel_navigation",
}

CONVERSATIONAL_INTENTS = {"greet","farewell","unknown","chat","question"}

DYNAMIC_KEYWORDS = [
    "click","da click","haz click","clic","da clic","haz clic","un clic",
    "toca","toca en","tócalo","tócala","presiona","pulsa",
    "escribe","escríbele","escríbelo","tipea","ingresa",
    "pon en el campo","escribe en","desliza","desplaza",
    "sube la pantalla","baja la pantalla","súbele","bájale",
    "busca en pantalla","el botón","la opción","el campo",
    "abre el","entra al","entra a",
]

SWIPE_KEYWORDS = {
    "swipe_left":  ["desliza a la izquierda","desliza izquierda","swipe izquierda","pasa a la izquierda","desliza hacia la izquierda","pasa la pantalla a la izquierda","mueve a la izquierda"],
    "swipe_right": ["desliza a la derecha","desliza derecha","swipe derecha","pasa a la derecha","desliza hacia la derecha","pasa la pantalla a la derecha","mueve a la derecha"],
    "swipe_up":    ["desliza hacia arriba","desliza arriba","swipe arriba","sube la pantalla","desplaza hacia arriba"],
    "swipe_down":  ["desliza hacia abajo","desliza abajo","swipe abajo","baja la pantalla","desplaza hacia abajo"],
}

FALLBACK_PACKAGES = {
    "play_music":"com.spotify.music","navigate":"com.google.android.apps.maps",
    "send_email":"com.google.android.gm","set_alarm":"com.google.android.deskclock",
    "set_timer":"com.google.android.deskclock","make_call":"com.android.phone",
    "video_call":"com.whatsapp","send_message":"com.whatsapp",
    "web_search":"com.android.chrome","set_reminder":"com.google.android.calendar",
    "create_note":"com.google.android.keep","translate":"com.google.android.apps.translate",
    "take_photo":"com.android.camera2","scan_qr":"com.google.android.apps.lens",
    "check_weather":"com.google.android.apps.weather","open_settings":"com.android.settings",
    "open_contacts":"com.android.contacts","play_video":"com.google.android.youtube",
    "toggle_wifi":"com.android.settings","toggle_bluetooth":"com.android.settings",
    "toggle_hotspot":"com.android.settings","toggle_data":"com.android.settings",
    "toggle_location":"com.android.settings","airplane_mode":"com.android.settings",
    "toggle_nfc":"com.android.settings","toggle_rotation":"com.android.settings",
    "do_not_disturb":"com.android.settings",
    "start_navigation":"com.google.android.apps.maps","cancel_navigation":"com.google.android.apps.maps",
}

GLOBAL_ACTIONS = {
    "go_home":"home","go_back":"back","open_recent_apps":"recents",
    "read_notifications":"notifications","clear_notifications":"notifications",
    "lock_screen":"lock","take_screenshot":"screenshot","close_all": "close_all",
    "clear_recents": "clear_recents",
}

FALLBACK_ACTIONS = {
    "open_app":"OPEN","play_music":"PLAY","play_video":"PLAY","make_call":"CALL",
    "video_call":"CALL","send_message":"SEND","send_email":"SEND","navigate":"NAVIGATE",
    "web_search":"SEARCH","set_alarm":"SET","set_timer":"SET","set_reminder":"SET",
    "create_note":"CREATE","translate":"TRANSLATE","take_photo":"CAPTURE",
    "take_screenshot":"SCREENSHOT","scan_qr":"SCAN","adjust_volume":"ADJUST",
    "adjust_brightness":"ADJUST","toggle_wifi":"TOGGLE","toggle_bluetooth":"TOGGLE",
    "toggle_flashlight":"TOGGLE","toggle_hotspot":"TOGGLE","toggle_data":"TOGGLE",
    "toggle_location":"TOGGLE","airplane_mode":"TOGGLE","toggle_nfc":"TOGGLE",
    "toggle_rotation":"TOGGLE","mute_phone":"TOGGLE","do_not_disturb":"TOGGLE",
    "check_weather":"QUERY","check_battery":"QUERY","check_storage":"QUERY",
    "query_time":"QUERY","query_date":"QUERY","lock_screen":"LOCK",
    "unlock_screen":"UNLOCK","reboot_device":"REBOOT","open_settings":"OPEN",
    "open_contacts":"OPEN","go_home":"NAVIGATE","go_back":"NAVIGATE",
    "open_recent_apps":"NAVIGATE","scroll_down":"SCROLL","scroll_up":"SCROLL",
    "swipe_left":"SWIPE","swipe_right":"SWIPE","read_notifications":"READ",
    "clear_notifications":"CLEAR","start_navigation":"NAVIGATE","cancel_navigation":"CANCEL",
}

MESSAGING_APP_PACKAGES = {
    "com.whatsapp","com.whatsapp.w4b","org.telegram.messenger","org.telegram.plus",
    "com.facebook.orca","com.google.android.apps.messaging","com.samsung.android.messaging",
    "com.android.mms","com.viber.voip","com.instagram.android","com.twitter.android",
    "com.discord","com.snapchat.android",
}

PACKAGE_ALIASES = {
    "com.youtube.music":"com.google.android.apps.youtube.music",
    "com.google.android.youtube.music":"com.google.android.apps.youtube.music",
    "com.spotify":"com.spotify.music",
}

_MEDIA_APP_MAP = {
    "com.google.android.youtube":"play_video",
    "com.spotify.music":"play_music",
    "com.google.android.apps.youtube.music":"play_music",
}

_MEDIA_TRIGGERS = [
    "reproduce","pon ","ponme","escucha","escúchame","toca ",
    "busca ","busca en","quiero escuchar","quiero ver","play",
    "dale play","abre y busca","abre y reproduce",
]

_APP_STRIP_WORDS = [
    "en youtube","en spotify","en youtube music","en yt music",
    "en ytmusic","por youtube","por spotify","en la música","youtube","spotify",
]

_TRIGGER_STRIP = [
    "reproduce","ponme","pon ","escúchame","escucha","toca ",
    "quiero escuchar","quiero ver","dale play",
    "abre y busca","abre y reproduce","busca en youtube","busca en spotify","busca ",
]

_VOLUMEN_PATTERNS = [
    r"pon(?:me)?\s+(?:el\s+)?volumen", r"sube?\s+(?:el\s+)?volumen",
    r"baja?\s+(?:el\s+)?volumen", r"volumen\s+(?:al?\s+)?\d",
    r"(?:aumenta|reduce|sube|baja)\s+(?:el\s+)?volumen",
    r"volumen\s+(?:al?\s+)?(?:máximo|maximo|mínimo|minimo|mitad)",
]

_BRILLO_PATTERNS = [
    r"pon(?:me)?\s+(?:el\s+)?brillo", r"sube?\s+(?:el\s+)?brillo",
    r"baja?\s+(?:el\s+)?brillo", r"brillo\s+(?:al?\s+)?\d",
    r"(?:ajusta|aumenta|reduce)\s+(?:el\s+)?brillo",
    r"brillo\s+(?:al?\s+)?(?:máximo|maximo|mínimo|minimo|mitad)",
]

_HORA_PATTERNS = [
    r"qué hora es", r"que hora es", r"dime la hora", r"hora actual",
    r"qué horas son", r"que horas son", r"qué hora tienes", r"la hora",
]

_FECHA_PATTERNS = [
    r"qué día es", r"que dia es", r"qué fecha", r"que fecha",
    r"día de hoy", r"dia de hoy", r"fecha de hoy", r"qué día es hoy",
]

_CAMERA_KEYWORDS = {
    "tomar foto":("take_photo",{}),"foto":("take_photo",{}),"tira una foto":("take_photo",{}),
    "selfie":("take_selfie",{}),"foto frontal":("take_selfie",{}),
    "grabar video":("record_video",{}),"video":("record_video",{}),"graba un video":("record_video",{}),
    "retrato":("portrait_mode",{"enable":True}),"modo retrato":("portrait_mode",{"enable":True}),
    "apagar retrato":("portrait_mode",{"enable":False}),
    "cambiar cámara":("switch_camera",{"target":"toggle"}),
    "cámara frontal":("take_selfie",{}),"cámara trasera":("take_photo",{}),
}

_SEND_MSG_PATTERNS = [
    r"^envía(?:me)?\s+(?:un\s+)?(?:mensaje\s+)?(?:por\s+\w+\s+)?a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
    r"^envia(?:me)?\s+(?:un\s+)?(?:mensaje\s+)?(?:por\s+\w+\s+)?a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
    r"^manda(?:me)?\s+(?:un\s+)?(?:mensaje\s+)?a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
    r"^escríbele\s+a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
    r"^(?:un\s+)?mensaje\s+(?:por\s+\w+\s+)?a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
    r"^whatsapp\s+a\s+(?:mi\s+)?([a-záéíóúüñ][a-záéíóúüñ\s]{0,30}?)(?:\s+y\s+dile\s+que|\s+dile\s+que|\s+diciéndole\s+que|\s+que\s+diga|\s+con\s+el\s+mensaje|\s+diciendo\s+que|$)",
]

_SEND_MSG_EXTRAER_MENSAJE = [
    r"(?:y\s+)?dile\s+que\s+(.+?)$", r"diciéndole\s+que\s+(.+?)$",
    r"diciendo\s+que\s+(.+?)$", r"que\s+diga\s+(.+?)$",
    r"con\s+el\s+mensaje\s+(.+?)$", r"mensaje:\s*(.+?)$",
]

_CALL_PATTERNS = [
    r"llama\s+(?:a\s+)?(?:mi\s+)?(.+?)(?:\s+por\s+\w+)?$",
    r"llamar\s+(?:a\s+)?(?:mi\s+)?(.+?)(?:\s+por\s+\w+)?$",
    r"llámale\s+(?:a\s+)?(?:mi\s+)?(.+?)$",
    r"marca\s+(?:a\s+)?(?:mi\s+)?(.+?)$",
    r"comunícame\s+con\s+(.+?)$", r"comunícate\s+con\s+(.+?)$",
]

_VIDEO_CALL_PATTERNS = [
    r"videollamada\s+(?:a\s+|con\s+)?(?:mi\s+)?(.+?)$",
    r"video\s*llamada\s+(?:a\s+|con\s+)?(?:mi\s+)?(.+?)$",
    r"llama\s+(?:a\s+)?(?:mi\s+)?(.+?)\s+por\s+video",
    r"videollamar\s+(?:a\s+|con\s+)?(.+?)$",
]

_CANCEL_KEYWORDS = {
    "cancelar","cancela","cancelado","cancele","detener","deten","para","parar",
    "alto","alta","ya no","mejor no","olvídalo","olvidalo","deja eso","quita eso",
    "quítalo","borra","borrar","no quiero","ya no quiero","me arrepentí",
    "me arrepenti","no lo hagas","no hagas eso","detente","para ya",
}

_CANCEL_PRIMARY = {"cancelar","cancela","detener","para","alto","olvídalo","deja"}

_CANCEL_PATTERNS = [
    r"^cancelar\s+(?:la\s+)?(?:alarma|temporizador|acción|comando|tarea)$",
    r"^cancela\s+(?:la\s+)?(?:alarma|temporizador|acción)$",
    r"^detener\s+(?:la\s+)?(?:alarma|temporizador|reproducción|música|video)$",
    r"^para\s+(?:la\s+)?(?:música|video|alarma)$",
    r"^ya\s+no\s+(?:quiero|hagas|lo\s+hagas)$",
]

_SELFIE_KEYWORDS = [
    "selfie","toma un selfie","saca un selfie","foto frontal",
    "cámara frontal","camara frontal","selfie frontal",
]

_SCREENSHOT_KEYWORDS = [
    "captura de pantalla","capturar pantalla","screenshot",
    "haz una captura","toma captura","captura la pantalla",
    "pantalla captura","guardar pantalla",
]

_ALARM_KEYWORDS = [
    "alarma","despiértame","despiertame","pon alarma","configura alarma",
    "despertador","recordatorio","lembratorio",
]

_BACK_WORDS = {"salir","salí","sal","volver","regresar","regresa","atrás","atras"}

_MEDIA_SIN_OBJETO = [r"^reproduce\.?$", r"^pon\.?$", r"^dale\s+play\.?$", r"^play\.?$"]

_PATRONES_CONV = [
    r"^(hola|buenas|hey|oye)\b",
    r"^(cómo|como)\s+(estás|estas|te\s+va|andas)",
    r"^(qué|que)\s+(tal|hay|pasa|onda|hubo)",
    r"^(buenos\s+(días|dia|tardes|noches))",
    r"^(gracias|perdón|perdon|disculpa)",
    r"(qué|que)\s+(eres|puedes|sabes|significa)",
    r"^(cuéntame|cuentame|explícame|explicame)",
    r"(quién|quien)\s+(eres|es|fue)",
    r"^(por\s+qué|porque|para\s+qué|como\s+funciona)",
    r"^(háblame|hablame|platícame)\s+de",
    r"^(qué\s+opinas|que\s+opinas|qué\s+piensas)",
]

_PALABRAS_NO_COMANDO = [
    "cómo estás","como estas","qué tal","que tal","qué onda","que onda",
    "qué pasa","que pasa","buenos días","buenas tardes","buenas noches",
    "gracias","de nada","ok gracias","muy bien","todo bien","genial","perfecto",
    "no entiendo","ayúdame","qué eres","quién te hizo","cómo te llamas",
    "como te llamas","cuál es tu nombre",
]

_OPEN_TRIGGERS = ["abre","abrir","entra a","ve a","ir a","ir al","abre la"]

_RESCATE_POST_FAREWELL = {
    "aceptar":("ui_tap","Aceptar"),"cancelar":("ui_tap","Cancelar"),
    "confirmar":("ui_tap","Confirmar"),"guardar":("ui_tap","Guardar"),
    "siguiente":("ui_tap","Siguiente"),"continuar":("ui_tap","Continuar"),
    "enviar":("ui_tap","Enviar"),"ok":("ui_tap","OK"),
    "sí":("ui_tap","Sí"),"no":("ui_tap","No"),
}

_WEB_TRIGGERS = [
    "busca","buscar","investiga",
    "que es","que significa","quien es",
    "dime sobre","dime acerca de",
    "como funciona","para que sirve",
]

_LLEVAME_PATTERNS = [
    r"^(?:llévame|llevame|navega|navégame|navegame)\s+(?:a\s+)?(.+?)$",
    r"^(?:ir|voy)\s+(?:a\s+|hacia\s+|al\s+)?(.+?)$",
    r"^(?:cómo|como)\s+(?:llego|voy)\s+(?:a\s+|hacia\s+)?(.+?)$",
]

_INICIA_VIAJE_KEYWORDS = [
    "inicia el viaje","inicia viaje","empieza el viaje","empieza viaje",
    "comenzar viaje","comienza viaje","comienza el viaje","empezar viaje",
    "adelante","vamos","dale","voy",
]

_CANCELA_VIAJE_KEYWORDS = [
    "cancela el viaje","cancela viaje","cancela navegación","cancela la navegación",
    "detén el viaje","deten el viaje","para el viaje","para la navegación",
    "detén la navegación","deten la navegacion","para el viaje",
]

# ══════════════════════════════════════════════════════════════════════════════
# FUNCIONES HELPER
# ══════════════════════════════════════════════════════════════════════════════

def strip_accents(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )


def _extract_query(texto: str) -> str:
    q = texto.lower().strip()
    for w in sorted(_TRIGGER_STRIP, key=len, reverse=True):
        if q.startswith(w.strip()):
            q = q[len(w.strip()):].strip()
            break
    for w in sorted(_APP_STRIP_WORDS, key=len, reverse=True):
        q = q.replace(w, "").strip()
    return q.strip(" ,.")


def _build_music_query(params: dict, texto_original: str) -> str:
    parts = []
    for key in ("song","artist","genre","query"):
        val = params.get(key,"")
        if val and val.lower() not in ("none","null",""):
            parts.append(val)
    return " ".join(parts) if parts else _extract_query(texto_original)


def _rescue_send_message(texto_lower):
    for patron in _SEND_MSG_PATTERNS:
        m = re.search(patron, texto_lower, re.IGNORECASE)
        if m:
            contacto = m.group(1).strip().rstrip(" .,")
            for w in ["por whatsapp","por telegram","por sms","en whatsapp","por whats"]:
                contacto = contacto.replace(w,"").strip()
            texto_despues = texto_lower[m.end():].strip()
            mensaje = ""
            for p_msg in _SEND_MSG_EXTRAER_MENSAJE:
                mm = re.search(p_msg, texto_despues, re.IGNORECASE) or \
                     re.search(p_msg, texto_lower, re.IGNORECASE)
                if mm:
                    mensaje = mm.group(1).strip(" .,")
                    break
            if contacto and len(contacto) > 1:
                return contacto, mensaje
    return None


def _extraer_contacto_llamada_de_texto(texto):
    t = texto.lower().strip(" .")
    for patron in _CALL_PATTERNS:
        m = re.search(patron, t)
        if m:
            nombre = m.group(1).strip()
            for d in ["por favor","ahora","urgente","rápido","rápida"]:
                nombre = nombre.replace(d,"").strip()
            return nombre
    for pref in ["llama a ","llama al ","llama ","llamar a ","llamar "]:
        if t.startswith(pref):
            return t[len(pref):].strip()
    return texto.strip()


def _extraer_contacto_videollamada_de_texto(texto):
    t = texto.lower().strip(" .")
    for patron in _VIDEO_CALL_PATTERNS:
        m = re.search(patron, t)
        if m:
            return m.group(1).strip()
    return texto.strip()


def _rescue_open_app(intent, package, params, texto):
    if intent != "open_app" or not package:
        return intent, params
    pkg_norm = PACKAGE_ALIASES.get(package, package)
    target_intent = _MEDIA_APP_MAP.get(pkg_norm)
    if not target_intent:
        return intent, params
    if not any(t in texto.lower() for t in _MEDIA_TRIGGERS):
        return intent, params
    query = _extract_query(texto)
    new_params = dict(params)
    new_params["query"] = query or texto
    new_params["song"]  = query or texto
    new_params["artist"]= query or texto
    print(f"   [RESCUE] open_app → {target_intent}  query='{query}'")
    
    return target_intent, new_params

def _resolver_contacto(nombre_buscado, contacts_context):
    if not contacts_context or contacts_context == "Sin contactos disponibles.":
        return None
    nombre_lower = nombre_buscado.lower().strip()
    contactos = [c.strip() for c in contacts_context.split(",")]
    for c in contactos:
        if c.lower() == nombre_lower: return c
    for c in contactos:
        if nombre_lower in c.lower() or c.lower() in nombre_lower: return c
    def lev(s1, s2):
        if len(s1) < len(s2): return lev(s2, s1)
        if not s2: return len(s1)
        prev = list(range(len(s2)+1))
        for c1 in s1:
            curr = [prev[0]+1]
            for j, c2 in enumerate(s2):
                curr.append(min(prev[j+1]+1, curr[j]+1, prev[j]+(0 if c1==c2 else 1)))
            prev = curr
        return prev[-1]
    mejor, mejor_sim = None, 0.0
    for c in contactos:
        longer = max(len(nombre_lower), len(c.lower()))
        if longer == 0: continue
        sim = (longer - lev(nombre_lower, c.lower())) / longer
        if sim > mejor_sim and sim > 0.55:
            mejor_sim, mejor = sim, c
    return mejor


def _limpiar_mensaje(message, texto_original):
    if message and len(message) > 2 and message.lower() not in ("none","null"):
        return message
    for patron in [
        r"diciendo (?:que )?(.+)", r"diciéndole (?:que )?(.+)",
        r"con (?:el )?(?:mensaje|texto)(?: de)? [\"']?(.+)[\"']?",
        r"que diga[: ]+(.+)", r"escríbele[: ]+(.+)", r"mensaje[: ]+(.+)",
        r"dile que (.+)", r"dile (.+)",
    ]:
        m = re.search(patron, texto_original.lower())
        if m: return m.group(1).strip(" \"'.")
    return message or ""


def _rescatar_contacto_de_texto(texto_original, contacts_context):
    if not contacts_context or contacts_context == "Sin contactos disponibles.": return ""
    contactos = [c.strip() for c in contacts_context.split(",") if c.strip()]
    texto_lower = texto_original.lower()
    for patron in [
        r"(?:envía|envia|manda|mensaje|whatsapp|escribe|dile)\s+(?:un\s+)?(?:mensaje\s+)?(?:a\s+(?:mi\s+)?|al\s+)(.+?)(?:\s+(?:diciendo|que|por|sobre|con)|$)",
        r"(?:a\s+)([a-záéíóúñ]+(?:\s+[a-záéíóúñ]+)?)\s+(?:diciendo|que|por)",
    ]:
        m = re.search(patron, texto_lower)
        if m:
            c = _resolver_contacto(m.group(1).strip(), contacts_context)
            if c: return c
    palabras = texto_lower.split()
    for contacto in contactos:
        for parte in contacto.lower().split():
            if len(parte) > 3 and parte in palabras: return contacto
    return ""


def _arreglar_mensaje_sin_espacios(message, texto_original):
    if not message: return ""
    if " " in message or len(message) <= 5: return message
    for patron in [
        r"(?:y\s+)?dile\s+que\s+(.+?)$", r"(?:y\s+)?dile\s+(.+?)$",
        r"diciendo\s+(?:que\s+)?(.+?)$", r"diciéndole\s+(?:que\s+)?(.+?)$",
        r"que\s+diga[:\s]+(.+?)$", r"con\s+(?:el\s+)?(?:mensaje|texto)[:\s]+(.+?)$",
        r"(?:escríbele|escribele)[:\s]+(.+?)$", r"mensaje[:\s]+(.+?)$",
        r"(?:a|al|para)\s+\w+\s+(?:que|diciendo\s+que)\s+(.+?)$",
    ]:
        m = re.search(patron, texto_original.lower())
        if m:
            msg = m.group(1).strip(" \"'.,")
            if msg and len(msg) > 2: return msg
    return message


def _validar_y_corregir_params_mensaje(contact, message, texto_original, contacts_context):
    c = _rescatar_contacto_de_texto(texto_original, contacts_context)
    return (c if c else contact), _arreglar_mensaje_sin_espacios(message, texto_original)


def _parse_percent(params, texto_original=""):
    for key in ("percent","level","value"):
        val = params.get(key)
        if val is not None:
            try:
                n = int(str(val).replace("%","").strip())
                if 0 <= n <= 100: return n
            except (ValueError, TypeError): continue
    m = re.search(r'(\d+)\s*%', texto_original)
    if m: return int(m.group(1))
    niveles = {
        "máximo":100,"maximo":100,"al máximo":100,"al maximo":100,
        "mínimo":0,"minimo":0,"al mínimo":0,"al minimo":0,
        "mitad":50,"la mitad":50,"medio":50,
    }
    for palabra, valor in niveles.items():
        if palabra in texto_original.lower(): return valor
    return None


def _url_encode_simple(text):
    encoded = text.strip().replace(" ","+")
    safe = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.+~áéíóúüñÁÉÍÓÚÜÑ")
    result = []
    for ch in encoded:
        if ch in safe or ch == "+":
            result.append(ch)
        else:
            try: result.append("".join(f"%{b:02X}" for b in ch.encode("utf-8")))
            except: result.append(ch)
    return "".join(result)


def parsear_alarma(texto):
    texto_lower = texto.lower()
    result = {}
    if "pasado mañana" in texto_lower: result["days_from_now"] = 2
    elif "mañana" in texto_lower:      result["days_from_now"] = 1
    m = re.search(r'en\s+(\d+)\s+minutos?', texto_lower)
    if m: result["minutes_from_now"] = int(m.group(1)); return result
    m = re.search(r'en\s+(\d+)\s+horas?', texto_lower)
    if m: result["hours_from_now"] = int(m.group(1)); return result
    for pattern in [
        r'(?:a\s+las?|a\s+la|para\s+las?|a)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?',
        r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:de\s+la\s+(?:mañana|tarde|noche))?',
    ]:
        m = re.search(pattern, texto_lower, re.IGNORECASE)
        if m:
            hour   = int(m.group(1))
            minute = int(m.group(2)) if m.group(2) else 0
            ampm   = m.group(3) if len(m.groups()) > 2 else None
            if ampm:
                if ampm.lower() == "pm" and hour < 12: hour += 12
                elif ampm.lower() == "am" and hour == 12: hour = 0
            result["hour"]   = max(0, min(23, hour))
            result["minute"] = max(0, min(59, minute))
            break
    return result


def calcular_timestamp_alarma(parsed):
    now = datetime.now()
    if "minutes_from_now" in parsed:
        return int((now + timedelta(minutes=parsed["minutes_from_now"])).timestamp() * 1000)
    if "hours_from_now" in parsed:
        return int((now + timedelta(hours=parsed["hours_from_now"])).timestamp() * 1000)
    hour        = parsed.get("hour", 7)
    minute      = parsed.get("minute", 0)
    days_offset = parsed.get("days_from_now", 0)
    alarm_time  = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if alarm_time <= now and days_offset == 0: alarm_time += timedelta(days=1)
    if days_offset > 0:                        alarm_time += timedelta(days=days_offset)
    return int(alarm_time.timestamp() * 1000)


def is_dynamic_action(text):
    text_lower = text.lower()
    if any(kw in text_lower for kw in DYNAMIC_KEYWORDS):
        for kws in SWIPE_KEYWORDS.values():
            if any(kw in text_lower for kw in kws): return False
        return True
    return False


def _extraer_destino_navegacion(texto: str) -> str:
    """Extrae el destino de patrones 'Llévame a X', 'Navega a X'"""
    for patron in _LLEVAME_PATTERNS:
        m = re.search(patron, texto.lower())
        if m:
            destino = m.group(1).strip().rstrip(" .,")
            return destino
    return ""