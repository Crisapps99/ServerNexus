# ══════════════════════════════════════════════════════════════════════════════
# jarvis_rescate_validators_v2.py — VALIDADORES MEJORADOS CON LOGS
# ══════════════════════════════════════════════════════════════════════════════

import re
import json
import time
from typing import Optional, Dict

from core.config_and_helpers import (
    _rescue_send_message, _extraer_destino_navegacion,
    _extraer_contacto_llamada_de_texto, _extraer_contacto_videollamada_de_texto,
    _resolver_contacto, _limpiar_mensaje, _parse_percent,
    parsear_alarma, calcular_timestamp_alarma,
)


class RescateValidatorV2:
    """
    Validadores con logs detallados para cada parámetro extraído.
    Cada validador retorna {"valido": True/False, "razon": "...", **params_extraidos}
    """

    @staticmethod
    async def validate_send_message(texto: str, metadata: dict = None) -> Dict:
        """Extrae contact + message con logs."""
        metadata = metadata or {}
        contacts_ctx = metadata.get("contacts", "")
        
        print(f"  [RESCUE] send_message: analizando '{texto[:50]}'...")
        
        rescate = _rescue_send_message(texto.lower())
        if not rescate:
            print(f"    No coincide patrón de mensaje")
            return {"valido": False, "razon": "no_pattern"}

        contact, message = rescate
        print(f"    Contacto raw: '{contact}'")
        print(f"    Mensaje raw: '{message}'")
        
        # Limpiar mensaje
        message = _limpiar_mensaje(message, texto)
        print(f"    Mensaje limpio: '{message}'")

        # Resolver contacto
        if contacts_ctx and contacts_ctx != "Sin contactos disponibles.":
            resolved = _resolver_contacto(contact, contacts_ctx)
            if resolved:
                print(f"    Contacto resuelto: '{contact}' → '{resolved}'")
                contact = resolved

        return {
            "valido": True,
            "contact": contact,
            "message": message,
            "razon": "send_message_rescate"
        }

    @staticmethod
    async def validate_make_call(texto: str, metadata: dict = None) -> Dict:
        """Extrae contacto para llamada."""
        metadata = metadata or {}
        contacts_ctx = metadata.get("contacts", "")

        print(f"  [RESCUE] make_call: analizando '{texto[:50]}'...")
        
        contact = _extraer_contacto_llamada_de_texto(texto)
        if not contact or len(contact) < 2:
            print(f"    No se extrajo contacto válido")
            return {"valido": False, "razon": "no_contact"}

        print(f"    Contacto raw: '{contact}'")

        if contacts_ctx and contacts_ctx != "Sin contactos disponibles.":
            resolved = _resolver_contacto(contact, contacts_ctx)
            if resolved:
                print(f"    Contacto resuelto: '{contact}' → '{resolved}'")
                contact = resolved

        is_whatsapp = "whatsapp" in texto.lower()
        app = "whatsapp" if is_whatsapp else "phone"
        print(f"    App: {app}")

        return {
            "valido": True,
            "contact": contact,
            "app": app,
            "razon": "make_call_rescate"
        }

    @staticmethod
    async def validate_video_call(texto: str, metadata: dict = None) -> Dict:
        """Extrae contacto para videollamada."""
        metadata = metadata or {}
        contacts_ctx = metadata.get("contacts", "")

        print(f"  [RESCUE] video_call: analizando '{texto[:50]}'...")

        contact = _extraer_contacto_videollamada_de_texto(texto)
        if not contact or len(contact) < 2:
            print(f"    No se extrajo contacto válido")
            return {"valido": False, "razon": "no_contact"}

        print(f"    Contacto raw: '{contact}'")

        if contacts_ctx and contacts_ctx != "Sin contactos disponibles.":
            resolved = _resolver_contacto(contact, contacts_ctx)
            if resolved:
                print(f"    Contacto resuelto: '{contact}' → '{resolved}'")
                contact = resolved

        is_whatsapp = "whatsapp" in texto.lower()
        app = "whatsapp" if is_whatsapp else "telegram"
        print(f"    App: {app}")

        return {
            "valido": True,
            "contact": contact,
            "app": app,
            "razon": "video_call_rescate"
        }

    @staticmethod
    async def validate_navigate(texto: str, metadata: dict = None) -> Dict:
        """Extrae destino para navegación."""
        print(f"  [RESCUE] navigate: analizando '{texto[:50]}'...")

        destino = _extraer_destino_navegacion(texto)
        if not destino or len(destino) < 2:
            print(f"    No se extrajo destino válido")
            return {"valido": False, "razon": "no_destination"}

        print(f"    Destino: '{destino}'")

        return {
            "valido": True,
            "destination": destino,
            "razon": "navigate_rescate"
        }

    @staticmethod
    async def validate_set_alarm(texto: str, metadata: dict = None) -> Dict:
        """Extrae hora para alarma."""
        print(f"  [RESCUE] set_alarm: analizando '{texto[:50]}'...")

        alarm_data = parsear_alarma(texto)
        if not alarm_data:
            print(f"    No se extrajo patrón de hora")
            return {"valido": False, "razon": "no_time_pattern"}

        timestamp = calcular_timestamp_alarma(alarm_data)
        
        hour = alarm_data.get("hour", 7)
        minute = alarm_data.get("minute", 0)
        print(f"    Hora: {hour}:{minute:02d}")
        print(f"    Timestamp: {timestamp}")

        resultado = {
            "valido": True,
            "hour": hour,
            "minute": minute,
            "timestamp": timestamp,
            "razon": "set_alarm_rescate"
        }

        if "minutes_from_now" in alarm_data:
            resultado["minutes_from_now"] = alarm_data["minutes_from_now"]
            print(f"    En {alarm_data['minutes_from_now']} minutos")
        elif "hours_from_now" in alarm_data:
            resultado["hours_from_now"] = alarm_data["hours_from_now"]
            print(f"    En {alarm_data['hours_from_now']} horas")
        if "days_from_now" in alarm_data:
            resultado["days_from_now"] = alarm_data["days_from_now"]

        return resultado

    @staticmethod
    async def validate_adjust_volume(texto: str, metadata: dict = None) -> Dict:
        """Extrae porcentaje/dirección para volumen."""
        print(f"  [RESCUE] adjust_volume: analizando '{texto[:50]}'...")

        percent = _parse_percent({}, texto)
        direction = "down" if any(w in texto.lower() for w in ["baja", "reduce", "menos", "disminuye"]) else "up"
        
        print(f"    Dirección: {direction}")
        print(f"    Porcentaje: {percent if percent is not None else 'por pasos'}")

        if percent is not None:
            return {
                "valido": True,
                "percent": percent,
                "direction": direction,
                "razon": "adjust_volume_percent_rescate"
            }
        else:
            return {
                "valido": True,
                "percent": None,
                "direction": direction,
                "steps": 1,
                "razon": "adjust_volume_steps_rescate"
            }

    @staticmethod
    async def validate_adjust_brightness(texto: str, metadata: dict = None) -> Dict:
        """Extrae porcentaje/dirección para brillo."""
        print(f"  [RESCUE] adjust_brightness: analizando '{texto[:50]}'...")

        percent = _parse_percent({}, texto)
        direction = "down" if any(w in texto.lower() for w in ["baja", "reduce", "menos", "disminuye", "oscurece"]) else "up"
        
        print(f"    Dirección: {direction}")
        print(f"    Porcentaje: {percent if percent is not None else 'por pasos'}")

        if percent is not None:
            return {
                "valido": True,
                "percent": percent,
                "direction": direction,
                "razon": "adjust_brightness_percent_rescate"
            }
        else:
            return {
                "valido": True,
                "percent": None,
                "direction": direction,
                "steps": 1,
                "razon": "adjust_brightness_steps_rescate"
            }

    @staticmethod
    async def validate_take_photo(texto: str, metadata: dict = None) -> Dict:
        """Extrae parámetros para foto."""
        print(f"  [RESCUE] take_photo: analizando '{texto[:50]}'...")

        delay = 0
        if "temporizador" in texto.lower():
            delay = 3
            match = re.search(r'(\d+)\s*(?:segundos?|s)', texto.lower())
            if match:
                delay = int(match.group(1))
        
        portrait = "retrato" in texto.lower()
        
        print(f"    Delay: {delay}s")
        print(f"    Retrato: {portrait}")

        return {
            "valido": True,
            "frontal": False,
            "portrait": portrait,
            "delay_seconds": delay,
            "razon": "take_photo_rescate"
        }

    @staticmethod
    async def validate_take_selfie(texto: str, metadata: dict = None) -> Dict:
        """Extrae parámetros para selfie."""
        print(f"  [RESCUE] take_selfie: analizando '{texto[:50]}'...")

        delay = 3  # Default para selfie
        if "ahora" in texto.lower() or "inmediato" in texto.lower():
            delay = 0
        else:
            match = re.search(r'(\d+)\s*(?:segundos?|s)', texto.lower())
            if match:
                delay = int(match.group(1))
        
        print(f"    Delay: {delay}s")

        return {
            "valido": True,
            "frontal": True,
            "portrait": False,
            "delay_seconds": delay,
            "razon": "take_selfie_rescate"
        }

    @staticmethod
    async def validate_record_video(texto: str, metadata: dict = None) -> Dict:
        """Extrae parámetros para video."""
        print(f"  [RESCUE] record_video: analizando '{texto[:50]}'...")

        frontal = any(w in texto.lower() for w in ["selfie", "frontal", "delantera"])
        duration = 0
        
        match = re.search(r'(\d+)\s*(?:segundos?|minutos?|s|m)', texto.lower())
        if match:
            duration = int(match.group(1))
            if "minuto" in texto.lower():
                duration *= 60
        
        print(f"    Frontal: {frontal}")
        print(f"    Duración: {duration}s")

        return {
            "valido": True,
            "frontal": frontal,
            "mode": "video",
            "duration": duration,
            "razon": "record_video_rescate"
        }
        # jarvis_rescate_validators.py (añadir al final)

    async def validate_query_location(texto: str, metadata: dict) -> dict:
        """Extrae tipo_de_lugar del texto si no fue proporcionado."""
        texto_lower = texto.lower()
        tipos = ["farmacia", "restaurante", "cafetería", "supermercado", 
                "gasolinera", "banco", "hospital", "cine", "parque", "gimnasio"]
        for t in tipos:
            if t in texto_lower:
                return {"valido": True, "tipo_de_lugar": t, "razon": f"extraido_{t}"}
        # No hay tipo de lugar, es una consulta de ubicación general
        return {"valido": True, "razon": "consulta_ubicacion_general"}


# Mapeo de validadores
RESCATE_VALIDATORS_V2 = {
    "send_message": RescateValidatorV2.validate_send_message,
    "make_call": RescateValidatorV2.validate_make_call,
    "video_call": RescateValidatorV2.validate_video_call,
    "navigate": RescateValidatorV2.validate_navigate,
    "set_alarm": RescateValidatorV2.validate_set_alarm,
    "adjust_volume": RescateValidatorV2.validate_adjust_volume,
    "adjust_brightness": RescateValidatorV2.validate_adjust_brightness,
    "take_photo": RescateValidatorV2.validate_take_photo,
    "take_selfie": RescateValidatorV2.validate_take_selfie,
    "record_video": RescateValidatorV2.validate_record_video,
    "query_location": RescateValidatorV2.validate_query_location,
}


async def validate_intent_params(intent: str, texto: str, metadata: dict = None) -> Dict:
    """
    Punto de entrada: ejecuta validador del intent.
    Retorna {"valido": True/False, "razon": "...", **params}
    """
    validator = RESCATE_VALIDATORS_V2.get(intent)
    
    if not validator:
        return {
            "valido": False,
            "razon": f"no_validator_for_{intent}"
        }

 
    return await validator(texto, metadata)


