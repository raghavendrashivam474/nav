# S-NIM-02: Voice Foundation & Streaming Contract

## 1. Preservation of ADR-0025
S-NIM-02 retains the streaming voice architecture established in ADR-0025:
- **Sentence-Chunked Speech Synthesis**: Token streams from LLM inference are buffered into sentence boundaries and piped immediately into local TTS adapters (`pyttsx3`, Android TTS, or Sherpa-ONNX).
- **Asynchronous Audio Capture**: Streaming STT feeds transcribed text segments directly into the `InteractionLayer`.

## 2. Voice Across Hybrid Nodes
- Desktop and Android nodes perform voice capture and synthesis locally on-device to minimize round-trip audio latency.
- Audio payloads are transcribed to structured `InteractionRequest` text before hitting the `AdaptiveExecutionRouter`.