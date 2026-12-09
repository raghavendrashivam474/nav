# S-NIM-01: Voice Integration Contract Reference

Detailed specifications are maintained in `docs/architecture/voice_contract.md`.

### Core Protocols
- **Transport**: Bidirectional WebSocket at `/api/v1/voice/stream`.
- **Ingest**: 16 kHz Mono PCM (16-bit Signed LE).
- **Synthesis**: Sentence-boundary chunked streaming to TTS (Time-To-First-Chunk target < 400ms).
- **Barge-In**: Client emits `voice.interrupt` on VAD trigger to abort in-flight generation.
