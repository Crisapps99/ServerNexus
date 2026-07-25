# llama_handlers.py - MEJORADO

import json as _json
import json
import re
from functools import lru_cache

import torch
import core.model_loader as _ml
from core.config_and_helpers import DYNAMIC_KEYWORDS, COMMAND_INTENTS, CONVERSATIONAL_INTENTS


def _llama_call(prompt: str, max_new_tokens: int = 60,
                temperature: float = 0.7, top_p: float = 0.9) -> str:
    if not _ml.LLAMA_AVAILABLE:
        return ""
    inputs = _ml.llama_tokenizer(
        prompt, return_tensors="pt", truncation=True, max_length=1024
    ).to(_ml.llama_model.device)
    do_sample = temperature > 0.01
    with torch.no_grad():
        output = _ml.llama_model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature if do_sample else None,
            top_p=top_p if do_sample else None,
            pad_token_id=_ml.llama_tokenizer.eos_token_id,
        )
    new_tokens = output[0][inputs["input_ids"].shape[-1]:]
    return _ml.llama_tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


def _build_llama3_prompt(system: str, user: str) -> str:
    return (
        "<|begin_of_text|>"
        "<|start_header_id|>system<|end_header_id|>\n"
        f"{system}\n"
        "<|eot_id|>"
        "<|start_header_id|>user<|end_header_id|>\n"
        f"{user}\n"
        "<|eot_id|>"
        "<|start_header_id|>assistant<|end_header_id|>\n"
    )


def _clean_llama_response(text: str) -> str:
    """Limpia respuestas de LLaMA eliminando markdown, código, etc."""
    text = text.strip()
    text = re.sub(r'```(?:json|python|text)?', '', text)
    text = re.sub(r'`+', '', text)
    lines = text.split('\n')
    clean_lines = [line.strip() for line in lines if line.strip()]
    result = '\n'.join(clean_lines)
    result = re.sub(r'\s+', ' ', result).strip()
    return result


def llama_conversational(user_input: str, context_texts: list = None) -> str:
    """Respuestas conversacionales mejoradas con limpieza"""
    ctx = ""
    if context_texts:
        sample = [c for c in context_texts[:5] if c and len(c) > 3]
        ctx = f"\nContexto: {'; '.join(sample)}" if sample else ""

    system = (
        "Eres Nexus, asistente personal integrado en Android. "
        "Hablas como una persona real, inteligente y directa.\n\n"
        "REGLAS ESTRICTAS:\n"
        "- Respuesta EN ESPAÑOL, máximo 30 palabras.\n"
        "- Responde DIRECTAMENTE, sin preámbulos.\n"
        "- PROHIBIDO: 'claro', 'por supuesto', 'con gusto', 'como asistente', 'como IA'.\n"
        "- Tono natural, como hablarías con un amigo.\n"
        "- Si preguntan qué eres, di: 'Soy Nexus, tu asistente en Android.'"
    )
    
    prompt = _build_llama3_prompt(system, f"{user_input}{ctx}")
    
    try:
        resp = _llama_call(prompt, max_new_tokens=70, temperature=0.8, top_p=0.92)
        resp = _clean_llama_response(resp)
        
        if not resp or len(resp) < 2:
            return "Dime."
        
        if len(resp) > 150:
            resp = resp[:150].rsplit(' ', 1)[0] + "."
        
        return resp
    except Exception as e:
        print(f"[llama_conversational] Error: {e}")
        return "Dime."


@lru_cache(maxsize=500)
def cached_conversational(user_input: str, context_hash: str = "") -> str:
    """Cache para respuestas conversacionales frecuentes"""
    return llama_conversational(user_input)


def llama_clasificar_intent(texto: str) -> dict:
    """Clasifica intención con LLaMA"""
    if not _ml.LLAMA_AVAILABLE:
        return {"categoria": "COMANDO", "confianza": 0.5, "razon": "llama_no_disponible"}

    system = (
        "Clasifica en UNA categoría (JSON):\n"
        "- CONVERSACIONAL: saludos, charla general\n"
        "- BUSQUEDA: información ('qué es', 'quién es', 'cómo funciona')\n"
        "- COMANDO: acciones ('llama a', 'abre', 'envía')\n\n"
        "Responde SOLO JSON sin markdown."
    )
    
    try:
        raw = _llama_call(
            _build_llama3_prompt(system, f'"{texto}"'),
            max_new_tokens=50, temperature=0.0, top_p=1.0
        )
        raw = _clean_llama_response(raw)
        
        json_match = re.search(r'\{[^{}]*\}', raw)
        if json_match:
            result = _json.loads(json_match.group())
            categoria = result.get("categoria", "COMANDO")
            if categoria not in {"CONVERSACIONAL", "BUSQUEDA", "COMANDO"}:
                categoria = "COMANDO"
            return {
                "categoria": categoria,
                "confianza": min(1.0, float(result.get("confianza", 0.5))),
                "razon": result.get("razon", "llama_ok"),
            }
    except Exception as e:
        print(f"[llama_clasificar_intent] Error: {e}")
    
    return {"categoria": "COMANDO", "confianza": 0.5, "razon": "fallback"}


def llama_resumen_notificaciones(notificaciones_texto: str) -> str:
    """Resume notificaciones para respuesta TTS"""
    if not notificaciones_texto or notificaciones_texto == "Sin notificaciones.":
        return "No tienes notificaciones nuevas."
    
    system = (
        "Resume notificaciones EN ESPAÑOL en máximo 35 palabras.\n"
        "Agrupa por app. Ejemplo: 'Tienes 2 mensajes de Juan en WhatsApp y 1 de María en Telegram.'"
    )
    
    prompt = _build_llama3_prompt(system, f"Notificaciones:\n{notificaciones_texto}")
    
    try:
        resumen = _llama_call(prompt, max_new_tokens=50, temperature=0.7, top_p=0.9)
        resumen = _clean_llama_response(resumen)
        
        if len(resumen) > 150:
            resumen = resumen[:150].rsplit(" ", 1)[0] + "."
        
        return resumen if resumen and len(resumen) > 5 else "No puedo resumir las notificaciones."
    except Exception as e:
        print(f"[llama_resumen] Error: {e}")
        return "No puedo resumir las notificaciones."


@lru_cache(maxsize=200)
def cached_resumen_notificaciones(texto: str) -> str:
    return llama_resumen_notificaciones(texto)


def llama_dynamic_action(user_input: str, context_elements: list) -> dict:
    """Ejecuta acciones dinámicas en pantalla"""
    elem_summary = []
    for i, e in enumerate(context_elements[:40]):
        text = (e.get("text", "") or e.get("content_description", "")).strip()
        tipo = e.get("type", "").split(".")[-1]
        if text or e.get("clickable") or e.get("editable"):
            clickable = "TAP" if e.get("clickable") else ""
            editable = "ESCRIBIR" if e.get("editable") else ""
            elem_summary.append(f'ID:{i} | "{text}" | TIPO:{tipo} | ACCIÓN:{clickable}{editable}')
    
    elements_str = "\n".join(elem_summary) if elem_summary else "No hay elementos visibles."
    
    system = (
        "Eres el motor de decisión de Android. "
        "Responde ÚNICAMENTE con JSON array:\n"
        '[{"tipo": "ocr_tap", "params": {"texto": "ejemplo"}}]\n'
        f"ELEMENTOS:\n{elements_str}"
    )
    
    prompt = _build_llama3_prompt(system, f'Comando: "{user_input}"')
    
    try:
        raw = _llama_call(prompt, max_new_tokens=150, temperature=0.0, top_p=1.0)
        raw = _clean_llama_response(raw)
        
        start = raw.find("[")
        end = raw.rfind("]") + 1
        
        if start != -1 and end > start:
            actions = _json.loads(raw[start:end])
            return {"actions": actions, "response": f"Ejecutando: {user_input}"}
    except Exception as e:
        print(f"[llama_dynamic] Error: {e}")

    text_lower = user_input.lower()
    target = user_input
    
    for kw in DYNAMIC_KEYWORDS:
        if kw in text_lower:
            target = text_lower.split(kw, 1)[-1].strip()
            break
    
    for e in context_elements:
        val = (e.get("text", "") or e.get("content_description", "")).lower()
        if target and target in val and val:
            actual = e.get("text") or e.get("content_description")
            return {"actions": [{"tipo": "ocr_tap", "params": {"texto": actual}}],
                    "response": f"Tocando {actual}"}
    
    return {"actions": [], "response": "No logré identificar el elemento en pantalla."}


def llama_refinar_intent(texto, intent_jv, params_jv, metadata=None):
    """Refina intent y parámetros con LLaMA"""
    if not _ml.LLAMA_AVAILABLE:
        return None

    # Corrección rápida: destino de navegación
    if intent_jv == "navigate":
        patrones_lugares = {
            "recreo": r"\brecre(?:o|ación)\b",
            "parque": r"\bparque\b",
            "farmacia": r"\bfarmaci(?:a|as)\b",
            "hospital": r"\bhospital(?:es)?\b",
            "restaurante": r"\brestaurant(?:e|es)?\b",
        }
        for lugar, patron in patrones_lugares.items():
            if re.search(patron, texto.lower()):
                destino_jv = params_jv.get("destination", "").lower().strip()
                if destino_jv and destino_jv != lugar:
                    params_jv["destination"] = lugar
                    return {
                        "intent": intent_jv,
                        "params": params_jv,
                        "package": "com.google.android.apps.maps",
                        "tts_response": f"Llevándote a {lugar}"
                    }

    system_prompt = (
        "Refina intent y parámetros de comando de voz.\n"
        "Responde SOLO JSON válido sin markdown:\n"
        '{"intent":"...","params":{...},"package":"...","tts_response":"..."}'
    )
    
    user_message = (
        f'Texto: "{texto}"\n'
        f"Intent: {intent_jv}\n"
        f"Parámetros: {json.dumps(params_jv)}\n"
        "¿Corrección necesaria? Solo JSON."
    )
    
    prompt = _build_llama3_prompt(system_prompt, user_message)

    try:
        response_text = _llama_call(prompt, max_new_tokens=250, temperature=0.2)
        response_text = _clean_llama_response(response_text)

        refined = json.loads(response_text)
        if refined.get("intent") not in (COMMAND_INTENTS | CONVERSATIONAL_INTENTS):
            refined["intent"] = intent_jv
        
        print(f"  [LLaMA Refinado] intent={refined.get('intent')}")
        return refined

    except json.JSONDecodeError as e:
        print(f"  [LLaMA] Error JSON: {e}")
        return None
    except Exception as e:
        print(f"  [LLaMA] Error: {e}")
        return None