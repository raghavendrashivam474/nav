# ADR-0025: Sentence-Chunked Streaming Voice Synthesis

## Status
Accepted

## Context
Voice interaction was strictly sequential and blocking: 8.0s fixed microphone capture, followed by full LLM response generation, followed by host-speaker `pyttsx3` playback. This resulted in ~14s Time-to-First-Audio and zero support for remote UI clients.

## Decision
1. Implement client-side audio capture with dynamic Voice Activity Detection (VAD) endpointing and Push-to-Talk (PTT).
2. Implement a buffer-returning neural TTS provider (e.g. Piper ONNX) returning playable WAV bytes.
3. Stream LLM tokens through a sentence boundary buffer, synthesizing and transmitting audio chunks concurrently as sentences complete.
4. Provide instant barge-in cancellation via WebSocket control messages.

## Consequences
- **Positive**: Time-to-First-Audio drops from ~14.6s to <1.5s; full remote audio support across web and mobile.
- **Negative**: Increased complexity in WebSocket streaming and client audio queuing.
