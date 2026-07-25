import modal
import asyncio

app = modal.App("jarvoice-nexus-api")

model_volume = modal.Volume.from_name("jarvoice-assets", create_if_missing=False)
MOUNT_DIR = "/assets"

JARVOICE_PROJECT   = f"{MOUNT_DIR}/JarVoice_v6_proyecto"
JARVOICE_WEIGHTS   = f"{JARVOICE_PROJECT}/weights/jarvoice_v6_best.pt"
JARVOICE_TOKENIZER = f"{JARVOICE_PROJECT}/weights/tokenizer_v6.json"
JARVOICE_H5        = f"{JARVOICE_PROJECT}/weights/jarvoice_v6.h5"
LLAMA_PATH         = f"{MOUNT_DIR}/Llama-3-8B-Original"

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git")
    .pip_install(
        "numpy==1.26.4",
        "fastapi[standard]",
        "uvicorn[standard]",
        "torch==2.5.1",
        "transformers==4.40.2",
        "bitsandbytes==0.43.3",
        "accelerate==0.30.1",
        "scipy",
        "sentencepiece",
        "h5py",
        "python-dateutil",
        "pydantic>=2.0",
        "cachetools",
        "requests",
        "pymongo",
    )
    .add_local_dir(".", remote_path="/root")
)

@app.function(
    image=image,
    gpu="A10G",
    memory=16384, 
    volumes={MOUNT_DIR: model_volume},
    secrets=[
        modal.Secret.from_name("brave-secret"),
        modal.Secret.from_name("google-places"),
        modal.Secret.from_name("groq-secret"),
        
    ],
    timeout=600,
    
    scaledown_window=600,
    max_containers=1,
    env={
        "JARVOICE_PROJECT": JARVOICE_PROJECT,
        "JARVOICE_WEIGHTS": JARVOICE_WEIGHTS,
        "JARVOICE_TOKENIZER": JARVOICE_TOKENIZER,
        "JARVOICE_H5": JARVOICE_H5,
        "LLAMA_PATH": LLAMA_PATH,
    },
)
@modal.asgi_app()
def fastapi_server():
    import sys
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")

    # Importamos la app de FastAPI y la función de carga directamente
    from server import app as web_app, inicializar_modelos_en_vram

    print("[Modal] Cargando modelos de IA en la VRAM de la GPU...")
    inicializar_modelos_en_vram()
    print("Modelos listos para recibir conexiones en tiempo real.")

    return web_app