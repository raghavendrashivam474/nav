# NAV Voice Protocol Architecture & Integration Contract

## 1. Overview & Scope Boundary
This document defines the interface and wire protocol specifications for voice interaction within NAV (Neural Autonomous Verification). While full bidirectional low-latency audio synthesis and chunked streaming are scheduled for post-`v-nim-01` milestones, this contract standardizes the data structures, transport protocols, chunking boundaries, and security policies governing future Speech-To-Text (STT) and Text-To-Speech (TTS) integration.

---

## 2. Audio Format & Capture Specifications

### 2.1 Input Audio (Microphone / Ingest)
- **Encoding**: Linear PCM (16-bit Signed Integer, Little-Endian)
- **Sampling Rate**: `16,000 Hz` (16 kHz mono)
- **Channels**: 1 (Mono)
- **Frame Duration**: 20ms to 100ms per audio chunk (640 bytes to 3,200 bytes per frame)
- **VAD (Voice Activity Detection)**: Client-side WebRTC VAD or backend energy thresholding with a silence timeout trigger set to `700ms`.

### 2.2 Output Audio (Synthesis / Playback)
- **Format**: PCM 24 kHz or Opus 48 kHz (low-latency WebRTC/WebSocket framing)
- **Synthesizer Engine**: Faster-Whisper / PyTTSx3 / Piper ONNX
- **Latency Target**: Time-To-First-Chunk (TTFC) `< 400ms`.

---

## 3. Streaming Transport Wire Protocols

Voice interaction utilizes a dedicated bidirectional WebSocket endpoint at `/api/v1/voice/stream`.

### 3.1 Connection Handshake & Authentication
Clients connect with a Bearer authentication token in the initial HTTP upgrade handshake:

```http
GET /api/v1/voice/stream?session_id=sess_abc123 HTTP/1.1
Host: 127.0.0.1:8000
Upgrade: websocket
Connection: Upgrade
Authorization: Bearer <NAV_SESSION_TOKEN>
```

### 3.2 Client-to-Server Message Frames

#### A. Session Config / Handshake (`voice.start`)
```json
{
  "type": "voice.start",
  "session_id": "sess_abc123",
  "sample_rate": 16000,
  "channels": 1,
  "encoding": "pcm_s16le",
  "continuous": false
}
```

#### B. Raw Binary Audio Frame
Raw binary WebSocket messages containing 16-bit PCM samples.

#### C. Barge-In / Interruption Signal (`voice.interrupt`)
Sent by the client when user speech is detected during assistant playback:

```json
{
  "type": "voice.interrupt",
  "session_id": "sess_abc123",
  "timestamp": "2026-12-10T02:15:00.000Z"
}
```

Upon receiving `voice.interrupt`, the server immediately terminates TTS generation, clears downstream audio queues, and resets Cognition turn processing.

---

## 4. Server-to-Client Event Stream

### 4.1 Interim Speech Recognition (`stt.interim`)
```json
{
  "event": "stt.interim",
  "session_id": "sess_abc123",
  "transcript": "what is my current",
  "confidence": 0.88,
  "is_final": false
}
```

### 4.2 Final Speech Recognition (`stt.final`)
```json
{
  "event": "stt.final",
  "session_id": "sess_abc123",
  "transcript": "What is my current focus and project?",
  "confidence": 0.96,
  "is_final": true
}
```

### 4.3 Cognition Token Stream (`tts.chunk` & `tts.audio`)
As tokens are generated from the LLM, they are chunked into sentence boundaries (`.`, `?`, `!`, `\n`) before entering TTS synthesis:

```json
{
  "event": "tts.sentence",
  "session_id": "sess_abc123",
  "sentence_id": "sent_01",
  "text": "Your active project is Project Apex.",
  "is_terminal": false
}
```

Synthesized audio is streamed as binary frames with header metadata:

```json
{
  "event": "tts.audio_start",
  "session_id": "sess_abc123",
  "sentence_id": "sent_01",
  "sample_rate": 24000,
  "format": "pcm_s16le"
}
```

---

## 5. Security & Trust Boundaries
- **Zero Client-Side Trust**: Voice clients cannot supply capability execution metadata, security flags (`_actor`, `_security_approved`), or bypass Sx1 security filtering.
- **Context & Identity Isolation**: Audio streams are strictly bound to validated `session_id` and authenticated `user_id`. Cross-session speech mixing is strictly forbidden.
- **SSRF & Injection Prevention**: Transcripts produced by STT are passed through standard capability authorization and input sanitization before execution.