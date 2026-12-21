import os
import io
import secrets
import tempfile
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field

API_KEY = os.environ.get("HIPS_API_KEY", "")
MODEL_NAME = os.environ.get("MODEL_NAME", "vieneu-v3-turbo")

app = FastAPI(title="Hips AI Voice Server", version="1.0.0")
tts = None

class SpeechRequest(BaseModel):
    model: str = MODEL_NAME
    input: str = Field(min_length=1, max_length=12000)
    voice: Optional[str] = None
    response_format: str = "wav"

@app.on_event("startup")
def load_model():
    global tts
    from vieneu import Vieneu
    # CPU-friendly, torch-free ONNX backend is the default VieNeu install.
    tts = Vieneu()

def authorize(authorization: Optional[str]):
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Server API key is not configured")
    expected = f"Bearer {API_KEY}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": tts is not None}

@app.get("/v1/models")
def models(authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    return {"object": "list", "data": [{"id": MODEL_NAME, "object": "model"}]}

@app.get("/v1/voices")
def voices(authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    try:
        presets = tts.list_preset_voices()
        data = [{"id": str(item[1]), "name": str(item[0])} for item in presets]
        return {"voices": data}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not list voices: {exc}")

@app.post("/v1/audio/speech")
def speech(req: SpeechRequest, authorization: Optional[str] = Header(default=None)):
    authorize(authorization)
    if tts is None:
        raise HTTPException(status_code=503, detail="TTS model is still loading")
    try:
        kwargs = {"text": req.input}
        if req.voice:
            kwargs["voice"] = tts.get_preset_voice(req.voice)
        audio = tts.infer(**kwargs)
        # Save to a temporary WAV path, then stream the resulting bytes.
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
            tts.save(audio, tmp.name)
            tmp.seek(0)
            payload = tmp.read()
        buf = io.BytesIO(payload)
        return StreamingResponse(buf, media_type="audio/wav",
                                 headers={"Content-Disposition": 'attachment; filename="hips-voice.wav"'})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech generation failed: {exc}")
