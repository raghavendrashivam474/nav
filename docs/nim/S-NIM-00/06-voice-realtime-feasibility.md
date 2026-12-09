# S-NIM-00 Deliverable 06: Voice, Audio & Realtime Interaction Feasibility Assessment

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Voice & Realtime Systems Architecture  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary

NAV contains a clean, well-abstracted voice interface foundation in `interfaces/voice/` built across S4, S9, S10, and S19. It enforces a strict architectural invariant:

> *"A voice-originated request is indistinguishable from a text-originated request once it reaches the Orchestrator."*

However, the current implementation is strictly **synchronous, single-process, and blocking press-to-talk**:

1. **Fixed-Duration Blocking Capture**: `Microphone.record(max_seconds=8.0)` blocks the calling thread using `sounddevice.rec()` + `sd.wait()` for a fixed duration (no continuous VAD endpointing, no streaming frames).
2. **OS-Coupled Blocking TTS**: `Pyttsx3TTS.synthesize()` invokes `engine.say()` + `engine.runAndWait()`, which plays audio directly out of the host OS speaker and returns an empty `b""` byte buffer (`self_played=True`). It cannot return audio bytes to a web, desktop UI, or mobile client.
3. **No Sentence-Chunked Streaming Synthesis**: TTS waits for the entire LLM response to finish before synthesizing a single word.
4. **No Barge-In / Interruption**: Because recording, inference, and playback run sequentially on a single blocking thread, the user cannot interrupt NAV while it is thinking or speaking.

This assessment documents the existing voice architecture, evaluates latency and client-server constraints, and defines the non-blocking realtime voice architecture for S-NIM-01/S-NIM-02.

---

## 2. Inventory of Existing Voice Components

| Component | Path | Contract / Class | Implementation Characteristics |
| :--- | :--- | :--- | :--- |
| **Audio Data Models** | `interfaces/voice/audio.py` | `AudioInput`, `AudioOutput` | Frozen dataclasses holding `samples`, `sample_rate` (default 16kHz), `channels` (1), `duration_seconds`, and `metadata`. |
| **Voice Contracts** | `interfaces/voice/contracts.py` | `SpeechToText`, `TextToSpeech` | Abstract Base Classes (`transcribe(AudioInput) -> str`, `synthesize(str) -> AudioOutput`). |
| **Microphone Capture** | `interfaces/voice/microphone.py` | `MicrophoneProtocol`, `Microphone`, `FakeMicrophone` | Uses `sounddevice` (`sd.rec` + `sd.wait`). Checks RMS `< 1e-4` for silence rejection. |
| **Speaker Playback** | `interfaces/voice/speaker.py` | `SpeakerProtocol`, `Speaker`, `FakeSpeaker` | Uses `sounddevice` (`sd.play` + `sd.wait`). |
| **Whisper STT** | `interfaces/voice/stt/whisper_stt.py` | `WhisperSTT` | Uses local `faster-whisper` (`model_size="base"`, `device="cpu"`, `compute_type="int8"`, `vad_filter=True`). |
| **Pyttsx3 TTS** | `interfaces/voice/tts/pyttsx3_tts.py` | `Pyttsx3TTS` | Uses OS-native `pyttsx3` (`engine.say` + `engine.runAndWait`). Plays directly on host; returns `samples=b""` with `metadata={"self_played": True}`. |
| **Legacy Voice Loop** | `interfaces/voice/interface.py` | `VoiceInterface` | S4 press-to-talk loop + S10 research `session_id` continuity. |
| **Interaction Adapter** | `interfaces/voice/interaction_voice_adapter.py` | `InteractionVoiceAdapter` | S19 adapter connecting `Microphone`/`STT`/`TTS`/`Speaker` to `InteractionLayer` (`is_listening`, `is_thinking`, `is_speaking`). |
| **Voice Progress** | `interfaces/voice/progress.py` | `VoiceProgressReporter` | S9 callback reporter that speaks intermediate status phases ("Searching sources...", "Synthesizing findings...") during long research tasks. |

---

## 3. Technical Limitations & Bottlenecks

### 3.1 Fixed-Duration Capture vs Dynamic VAD Endpointing

In `interfaces/voice/microphone.py`:

```python
frames = int(max_seconds * self._sample_rate)
samples = sd.rec(frames, samplerate=self._sample_rate, channels=self._channels, dtype="float32")
sd.wait()
```

**Consequence**: If `max_seconds=8.0` and the user says *"Hello NAV"* (1.2 seconds), the user must wait an additional 6.8 seconds of dead silence before transcription even begins. Conversely, if the user speaks for 10 seconds, their sentence is truncated at 8.0 seconds.

### 3.2 Host-Coupled `Pyttsx3TTS` Cannot Serve UI Clients

In `interfaces/voice/tts/pyttsx3_tts.py`:

```python
engine.say(text)
engine.runAndWait()
return AudioOutput(samples=b"", sample_rate=0, channels=1, metadata={"self_played": True})
```

**Consequence**:
- `pyttsx3.runAndWait()` blocks the Python event loop for the entire duration of speech playback.
- Because `samples=b""`, the backend cannot transmit synthesized audio (WAV/PCM/Opus) over WebSockets or HTTP to a Desktop/Web/Mobile frontend client.
- `pyttsx3` robotic SAPI5/NSSpeechSynthesizer voices do not meet modern conversational presence standards.

### 3.3 End-to-End Turn Latency Accumulation

In the current sequential pipeline:

$$\text{Total Latency} = T_{\text{fixed\_record}} + T_{\text{STT}} + T_{\text{LLM\_full}} + T_{\text{TTS\_full}}$$

- **Fixed record**: 8.0s
- **Whisper base CPU transcription**: ~0.4s – 0.8s
- **Full LLM generation** (e.g., 150 tokens @ 25 tok/s): ~6.0s
- **TTS synthesis start**: ~0.2s
- **Total Time-to-First-Audio (TTFA)**: ~14.6 seconds from starting speech

---

## 4. Target Realtime Voice Architecture (S-NIM-01 & S-NIM-02)

To achieve a natural, low-latency (<1.5s TTFA after end-of-speech) voice manifestation across Desktop, Web, and Mobile clients without breaking existing `SpeechToText` and `TextToSpeech` contracts:

### 4.1 Client-Side Capture & VAD Endpointing
- **Audio Capture Moves to Client / Edge**: The UI client (Web Audio API / Desktop WebView / Mobile native mic) or a non-blocking local audio daemon captures 16kHz mono PCM frames.
- **Voice Activity Detection (VAD)**: Use client-side Silero VAD (or WebRTC VAD / energy + zero-crossing detector) to detect Start-of-Speech and End-of-Speech (e.g., 600ms of trailing silence) dynamically, eliminating fixed 8-second waits.
- **Push-to-Talk & Hands-Free Toggle**: S-NIM-01 must support explicit Push-to-Talk (PTT) in the UI as the rock-solid primary mode, plus optional VAD auto-endpointing.

### 4.2 Buffer-Producing Neural TTS Provider
- Retain `TextToSpeech.synthesize(text: str) -> AudioOutput` contract, but implement a local neural TTS provider (e.g., Piper TTS / Kokoro ONNX / `edge-tts` fallback) that returns actual WAV/PCM audio bytes in `AudioOutput.samples` (`self_played=False`).
- Keep `Pyttsx3TTS` and `MockTTS` intact so all existing voice unit tests continue to pass without modification.

### 4.3 Sentence-Chunked Streaming TTS Pipeline
Instead of waiting for the full LLM response before calling TTS:

```text
LLM Token Stream ──► Sentence Boundary Buffer (". ", "? ", "! ", "\n")
                         │
                         ├──► Sentence 1 ──► TTS.synthesize() ──► Audio Chunk 1 ──► Client Playback
                         ├──► Sentence 2 ──► TTS.synthesize() ──► Audio Chunk 2 ──► Client Playback
                         └──► Sentence N ──► TTS.synthesize() ──► Audio Chunk N ──► Client Playback
```

- **Latency Reduction**: Time-to-First-Audio drops from ~14.6s to ~1.2s – 1.8s after the user finishes speaking (STT 0.4s + LLM first sentence 0.7s + Piper TTS 0.15s).

### 4.4 Barge-In and Cancellation
When the user presses Push-to-Talk or triggers VAD while `session.is_speaking == True` or `session.is_thinking == True`:
1. Client immediately halts audio buffer playback.
2. Client sends `{"type": "cancel"}` over the WebSocket/control channel.
3. Backend sets the request `CancellationToken`, aborting ongoing LLM token streaming and discarding queued TTS sentences.
4. `InteractionLayer.session` transitions cleanly to `LISTENING`.

---

## 5. Phased Implementation Plan

| Phase | Scope | Target Sprint |
| :--- | :--- | :--- |
| **Phase 1: Backend Audio Transport & Neural TTS** | Add HTTP/WebSocket audio upload endpoint (`/api/v1/voice/transcribe` wrapping `WhisperSTT`) and audio synthesis endpoint (`/api/v1/voice/synthesize` returning WAV bytes). Add buffer-returning TTS provider alongside `Pyttsx3TTS`. | S-NIM-01 |
| **Phase 2: UI Push-to-Talk & Sentence Streaming** | Integrate Microphone Push-to-Talk in the NIM UI, visual state indicators (`IDLE`, `LISTENING`, `THINKING`, `SPEAKING` mapped from `InteractionLayer.session`), sentence-chunked TTS playback, and barge-in cancellation. | S-NIM-01 |
| **Phase 3: Continuous VAD & Wake-Word** | Add hands-free continuous VAD endpointing and local wake-word detection (openWakeWord / Porcupine) for ambient desktop/mobile operation. | S-NIM-02 |