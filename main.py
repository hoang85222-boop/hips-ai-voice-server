import os
import io
import secrets
import threading
import tempfile
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

API_KEY = os.environ.get("HIPS_API_KEY", "")
MODEL_NAME = os.environ.get("MODEL_NAME", "vieneu-v3-nano")

app = FastAPI(title="Hips AI Voice Server", version="1.1.0")

tts = None
tts_error = None
tts_lock = threading.Lock()


class SpeechRequest(BaseModel):
    model: str = MODEL_NAME
    input: str = Field(min_length=1, max_length=3000)
    voice: Optional[str] = None
    response_format: str = "wav"


def get_tts():
    """Load the smaller VieNeu Nano model only when speech is first requested."""
    global tts, tts_error
    if tts is not None:
        return tts

    with tts_lock:
        if tts is not None:
            return tts
        try:
            from vieneu import Vieneu
            # Nano is designed for weaker CPUs / edge devices and uses ONNX on CPU.
            tts = Vieneu(mode="v3nano")
            tts_error = None
            return tts
        except Exception as exc:
            tts_error = str(exc)
            raise HTTPException(
                status_code=503,
                detail=f"VieNeu model could not be loaded: {tts_error}"
            )


def authorize(authorization: Optional[str]):
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Server API key is not configured")
    expected = f"Bearer {API_KEY}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/")
def root():
    return {"service": "Hips AI Voice Server", "status": "running"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": tts is not None,
        "model": MODEL_NAME,
        "model_error": tts_error,
    }


@app.get("/v1/models")
def models(authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    return {"object": "list", "data": [{"id": MODEL_NAME, "object": "model"}]}


@app.get("/v1/voices")
def voices(authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    engine = get_tts()
    try:
        presets = engine.list_preset_voices()
        return {"voices": [{"id": str(voice_id), "name": str(name)}
                           for name, voice_id in presets]}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not list voices: {exc}")


@app.post("/v1/audio/speech")
def speech(req: SpeechRequest, authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    engine = get_tts()

    try:
        # VieNeu SDK accepts preset voice names directly.
        if req.voice:
            audio = engine.infer(req.input, voice=req.voice)
        else:
            audio = engine.infer(req.input)

        with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
            engine.save(audio, tmp.name)
            tmp.seek(0)
            payload = tmp.read()

        return StreamingResponse(
            io.BytesIO(payload),
            media_type="audio/wav",
            headers={"Content-Disposition": 'attachment; filename="hips-voice.wav"'}
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech generation failed: {exc}")
