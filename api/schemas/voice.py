"""Voice interaction API schemas."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class VoiceTranscribeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    audio_base64: str = Field(..., description="Base64 encoded raw audio or WAV PCM bytes")
    sample_rate: int = Field(default=16000, description="Audio sample rate (Hz)")
    channels: int = Field(default=1, description="Number of channels (1=mono)")
    format: str | None = Field(default=None, description="Audio format (e.g., wav, raw_pcm)")


class VoiceTranscribeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., description="Transcribed text string")
    transcript: str = Field(..., description="Transcribed text string (alias)")
    provider: str
    duration_seconds: float | None = None


class VoiceSynthesizeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str = Field(..., min_length=1, max_length=4096, description="Text to synthesize to speech")
    voice: str | None = Field(default=None, description="Optional target voice name or identifier")
    sample_rate: int = Field(default=16000, description="Target sample rate (Hz)")


class VoiceSynthesizeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audio_base64: str | None = None
    sample_rate: int
    channels: int
    provider: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class VoiceInteractRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: str | None = Field(default=None, description="Optional target session ID; auto-created if None")
    audio_base64: str = Field(..., description="Base64 encoded raw audio or WAV PCM bytes")
    sample_rate: int = Field(default=16000, description="Audio sample rate")
    channels: int = Field(default=1, description="Audio channels")
    synthesize_response: bool = Field(default=True, description="Whether to synthesize speech for the assistant reply")
    synthesize_reply: bool = Field(default=True, description="Alias for synthesize_response")


class VoiceInteractResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    transcript: str
    user_transcript: str
    response_text: str
    assistant_reply: str
    assistant_turn_id: str
    audio_base64: str | None = None
    synthesized_audio: VoiceSynthesizeResponse | None = None
