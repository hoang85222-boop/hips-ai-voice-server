# Hips AI Voice Server — VieNeu-TTS

This is a real TTS backend: it loads the VieNeu model and generates speech locally on the server.
It is **not** a proxy to another paid TTS API.

## Important hosting note

VieNeu CPU inference needs a reasonably capable machine and enough RAM for model startup. A tiny free web-service instance may run out of memory, sleep, or be too slow. Free hosting is not guaranteed permanently or 24/7. The included Render file uses a paid `starter` plan as a safer baseline; change only if you have verified enough RAM on another host.

## Deploy with Docker

1. Push this folder to a GitHub repository.
2. Create a Docker Web Service on a host that supports persistent CPU workloads.
3. Set secret environment variable `HIPS_API_KEY` to a long random value.
4. Deploy and wait for `/health` to report `model_loaded: true`.

## API

- `GET /health` — health status, no key.
- `GET /v1/models` — requires `Authorization: Bearer YOUR_KEY`.
- `GET /v1/voices` — lists preset voices.
- `POST /v1/audio/speech` — accepts JSON:
  ```json
  {
    "model": "vieneu-v3-turbo",
    "input": "Xin chào, đây là Hips AI Voice.",
    "voice": "Hải Đăng",
    "response_format": "wav"
  }
  ```
  Send header `Authorization: Bearer YOUR_KEY`. The response is WAV audio.

## App connection

Server URL: `https://YOUR-DOMAIN`
API Key: the value you set as `HIPS_API_KEY`
Endpoint: `/v1/audio/speech`

## Voice cloning

This starter exposes preset voices first. Voice cloning is a separate next step because it requires a secure audio-upload flow and reference-audio storage. Do not upload someone else's voice without permission.
