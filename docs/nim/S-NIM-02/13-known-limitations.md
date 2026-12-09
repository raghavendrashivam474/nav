# S-NIM-02: Known Limitations Register

1. **Local Edge Model Constraints**: Local inference on resource-constrained edge nodes (e.g. mobile or low-VRAM laptops) is limited to small quantized models (e.g., 1B-3B parameters). Complex multi-hop tool execution requiring larger context windows should be routed to Private Core when privacy permits.
2. **Delta Sync Polling**: In S-NIM-02, sync delta retrieval is driven by client-initiated batch requests (polling on reconnect/timer). Real-time server push over persistent WebSockets is scheduled for a future protocol evolution.
3. **Voice TTS Local Hardware Dependency**: Sentence-chunked audio output requires system audio device availability (`pyttsx3` / ALSA / CoreAudio / SAPI5). Headless Core instances operate in text/token streaming mode.