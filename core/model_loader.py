import os, sys, json, re
import asyncio
import concurrent.futures
import torch

from core.config_and_helpers import FALLBACK_PACKAGES, FALLBACK_ACTIONS

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

jv_tokenizer    = None
jv_model        = None
llama_tokenizer = None
llama_model     = None
LLAMA_AVAILABLE = False

JARVOICE_PROJECT   = os.environ.get("JARVOICE_PROJECT", "/assets/JarVoice_v6_proyecto")
JARVOICE_WEIGHTS   = os.environ.get("JARVOICE_WEIGHTS", "/assets/JarVoice_v6_proyecto/weights/jarvoice_v6_best.pt")
JARVOICE_TOKENIZER = os.environ.get("JARVOICE_TOKENIZER", "/assets/JarVoice_v6_proyecto/weights/tokenizer_v6.json")
JARVOICE_H5        = os.environ.get("JARVOICE_H5", "/assets/JarVoice_v6_proyecto/weights/jarvoice_v6.h5")
LLAMA_PATH         = os.environ.get("LLAMA_PATH", "/assets/Llama-3-8B-Original")
BRAVE_API_KEY      = os.environ.get("BRAVE_API_KEY", "")


def inicializar_modelos_en_vram():
    global jv_tokenizer, jv_model, llama_tokenizer, llama_model, LLAMA_AVAILABLE

    if JARVOICE_PROJECT not in sys.path:
        sys.path.insert(0, JARVOICE_PROJECT)

    try:
        from train_colab import JarVoiceTokenizer, JarVoiceTransformer

        jv_tokenizer = JarVoiceTokenizer()
        jv_tokenizer.load(JARVOICE_TOKENIZER)
        print(f"[JarVoice] Tokenizer cargado — vocab: {jv_tokenizer.vocab_size} tokens")

        if os.path.exists(JARVOICE_WEIGHTS):
            print(f"[JarVoice] Cargando checkpoint: {JARVOICE_WEIGHTS}")
            jv_model = JarVoiceTransformer(jv_tokenizer.vocab_size).to(DEVICE)
            ckpt = torch.load(JARVOICE_WEIGHTS, map_location=DEVICE)
            jv_model.load_state_dict(ckpt["model_state"])
            jv_model.eval()
            print("[JarVoice] Listo y en memoria GPU")
    except Exception as e:
        print(f"[JarVoice] Error al cargar: {e}")
        jv_model = None

    from transformers import AutoTokenizer, LlamaForCausalLM, BitsAndBytesConfig
    try:
        print(f"[LLaMA] Inicializando desde {LLAMA_PATH}...")
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )
        llama_tokenizer = AutoTokenizer.from_pretrained(LLAMA_PATH, trust_remote_code=False)
        if llama_tokenizer.pad_token is None:
            llama_tokenizer.pad_token = llama_tokenizer.eos_token

        llama_model = LlamaForCausalLM.from_pretrained(
            LLAMA_PATH,
            quantization_config=bnb_config,
            device_map="auto",
            torch_dtype=torch.bfloat16,
            trust_remote_code=False,
        )
        llama_model.eval()
        vram = torch.cuda.memory_allocated() / 1e9
        print(f"[LLaMA] Cargado. VRAM: {vram:.2f} GB")
        LLAMA_AVAILABLE = True
    except Exception as e:
        print(f"[LLaMA] Error al cargar: {e}")
        LLAMA_AVAILABLE = False


def parse_jarvoice_raw_v2(raw: str) -> dict:
    """
    Parser robusto para JarVoice.
    Maneja formatos quebrados y valida antes de retornar.
    
    Formatos soportados:
    - INTENT:open_app | PKG:com.spotify.music | PARAMS:query=música
    - {"intent": "play_music", "package": "com.spotify.music"}
    - Salida quebrada/mezclada (intenta limpiar)
    """
    result = {
        "intent": "unknown",
        "package": None,
        "action": None,
        "params": {},
        "response": "",
        "valid": False
    }
    
    if not raw or not raw.strip():
        return result
    
    raw = raw.strip()
    
    # ── INTENTO 1: Detectar si es JSON ──────────────────────────────────
    try:
        json_match = re.search(r'\{[^{}]*\}', raw)
        if json_match:
            parsed_json = json.loads(json_match.group())
            result["intent"] = parsed_json.get("intent", "unknown").lower()
            result["package"] = parsed_json.get("package") or parsed_json.get("pkg")
            result["action"] = parsed_json.get("action")
            result["response"] = parsed_json.get("response", "")
            result["params"] = parsed_json.get("params", {})
            
            # Validar intent
            if result["intent"] in ["unknown", "error", "fail", ""]:
                result["intent"] = "unknown"
            
            result["valid"] = result["intent"] != "unknown"
            print(f"   [JarVoice] JSON parsed: intent={result['intent']}")
            return result
    except json.JSONDecodeError:
        pass
    
    # ── INTENTO 2: Formato pipe-separated (INTENT:x | PKG:y | ...) ──────
    try:
        for seg in raw.split("|"):
            if ":" not in seg:
                continue
            
            k, _, v = seg.partition(":")
            k = k.strip().upper()
            v = v.strip()
            
            if not k or not v:
                continue
            
            if k == "INTENT":
                result["intent"] = v.lower()
            elif k in ("PKG", "PACKAGE"):
                if v.lower() not in ("none", "", "unknown", "null"):
                    result["package"] = v.replace(" ", "")
            elif k == "ACT":
                result["action"] = v.upper()
            elif k == "RESP":
                result["response"] = v
            elif k == "PARAMS":
                if v.lower() not in ("none", "", "null"):
                    for kv in v.replace(" ", "").split("&"):
                        if "=" in kv:
                            ki, _, vi = kv.partition("=")
                            if ki and vi:
                                result["params"][ki] = vi
        
        # Validar
        if result["intent"] and result["intent"] not in ("unknown", "error", "fail", ""):
            result["valid"] = True
            print(f"   [JarVoice] Pipe-format parsed: intent={result['intent']}")
            return result
    except Exception as e:
        print(f"   [JarVoice] Error en pipe-format: {e}")
    
    # ── INTENTO 3: Búsqueda de intent en cualquier parte del string ──────
    try:
        # Buscar palabras clave de intents conocidos
        raw_lower = raw.lower()
        
        intent_keywords = {
            "play_music": ["play_music", "reproducir", "música"],
            "navigate": ["navigate", "navega", "mapas"],
            "make_call": ["make_call", "llamar"],
            "send_message": ["send_message", "enviar mensaje"],
            "open_app": ["open_app", "abre"],
            "take_photo": ["take_photo", "foto"],
            "set_alarm": ["set_alarm", "alarma"],
        }
        
        for intent_name, keywords in intent_keywords.items():
            if any(kw in raw_lower for kw in keywords):
                result["intent"] = intent_name
                result["valid"] = True
                print(f"   [JarVoice] Keyword match: intent={intent_name}")
                return result
    except Exception as e:
        print(f"   [JarVoice] Error en keyword search: {e}")
    
    # ── FALLBACK: Aplicar reglas por defecto ────────────────────────────
    if not result["package"] and result["intent"] in FALLBACK_PACKAGES:
        result["package"] = FALLBACK_PACKAGES[result["intent"]]
    
    if not result["action"] and result["intent"] in FALLBACK_ACTIONS:
        result["action"] = FALLBACK_ACTIONS[result["intent"]]
    
    if result["intent"] != "unknown":
        result["valid"] = True
    
    print(f"   [JarVoice] Final result: intent={result['intent']}, valid={result['valid']}")
    return result


@torch.no_grad()
def jv_generate(text: str) -> tuple:
    """
    Ejecuta JarVoice y retorna el resultado parseado.
    
    Retorna: (parsed_result, raw_output, is_valid)
    """
    if jv_model is None:
        print("[JarVoice] Modelo no disponible")
        return (
            {"intent": "unknown", "package": None, "action": None, "params": {}, "valid": False},
            "",
            False
        )
    
    try:
        from train_colab import greedy_decode
        
        text_processed = text.lower().strip()
        result = greedy_decode(jv_model, jv_tokenizer, text_processed, DEVICE)
        raw = result[0] if isinstance(result, (tuple, list)) else result
        
        parsed = parse_jarvoice_raw_v2(raw)
        is_valid = parsed.get("valid", False)
        
        return parsed, raw, is_valid
    
    except Exception as e:
        print(f"[JarVoice] Error en generación: {e}")
        import traceback
        traceback.print_exc()
        
        return (
            {"intent": "unknown", "package": None, "action": None, "params": {}, "valid": False},
            "",
            False
        )


# ══════════════════════════════════════════════════════════════════════════════
# MÉTODOS ASÍNCRONOS PARA PIPELINE DE WEBSOCKETS (Thread-Safe para CUDA)
# ══════════════════════════════════════════════════════════════════════════════

async def jv_generate_async(text: str) -> tuple:
    """
    Ejecuta JarVoice de forma asíncrona sin bloquear el WebSocket.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    with concurrent.futures.ThreadPoolExecutor() as pool:
        return await loop.run_in_executor(pool, lambda: jv_generate(text))


async def llama_refinar_intent_async(texto, intent, params, metadata=None):
    """
    Refina las intenciones complejas delegando en LLaMA de manera asíncrona.
    """
    from llama_handlers import llama_refinar_intent
    
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    with concurrent.futures.ThreadPoolExecutor() as pool:
        return await loop.run_in_executor(
            pool,
            lambda: llama_refinar_intent(texto, intent, params, metadata)
        )