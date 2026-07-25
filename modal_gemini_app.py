import modal

app = modal.App("nexus-classify-groq")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi[standard]",
        "uvicorn[standard]",
        "aiohttp",
        "pydantic>=2.0",
        "requests",
    )
    .add_local_dir(".", remote_path="/root")
)

@app.function(
    image=image,
    secrets=[
        modal.Secret.from_name("groq-secret"),
    ],
    timeout=120,
    scaledown_window=300,
    min_containers=1,
)
@modal.asgi_app()
def fastapi_server():
    from server_gemini import app
    return app
