# S-NIM-04 — API Contracts & SSE Protocol

## 1. Conversational SSE Event Specification

When streaming conversation messages via `POST /api/v1/sessions/{session_id}/messages`:

### Event: `start`

```json
{
  "message_id": "msg_abc123",
  "session_id": "sess_xyz789"
}

```

### Event: `progress` *(Emitted during Research Stages)*

```json
{
  "stage": "discovery",
  "message": "Discovered 4 source(s)",
  "completed": 4,
  "total": 4
}

```

* **Stages:** `started`, `discovery`, `retrieval`, `extraction`, `synthesis`, `completed`.

### Event: `token`

```json
{
  "token": "## Executive Summary\n...",
  "done": false
}

```

### Event: `done`

```json
{
  "message_id": "msg_abc123",
  "session_id": "sess_xyz789",
  "content": "...",
  "done": true,
  "sources": [
    {
      "source_id": "src_001",
      "url": "[https://example.org/article](https://example.org/article)",
      "title": "Example Article"
    }
  ]
}

```