# S-NIM-01: API Contract Reference

## 1. Authentication
All endpoints under `/api/v1` require a Bearer token:

```http
Authorization: Bearer <NAV_SESSION_TOKEN>
```

---

## 2. Endpoints

### 2.1 Health Check
- **Endpoint**: `GET /health`
- **Auth**: None (Public)
- **Response**:
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2026-12-10T02:00:00Z",
  "checks": {
    "security": "ok",
    "context": "ok",
    "memory": "ok",
    "cognition": "ok"
  }
}
```

### 2.2 Create Session
- **Endpoint**: `POST /api/v1/sessions`
- **Body**:
```json
{
  "title": "Project Discussion"
}
```
- **Response** (`201 Created`):
```json
{
  "session_id": "sess_41510496b793",
  "user_id": "user_default",
  "title": "Project Discussion",
  "state": "active",
  "turn_count": 0,
  "created_at": "2026-12-10T02:00:00Z",
  "last_active_at": "2026-12-10T02:00:00Z"
}
```

### 2.3 List Sessions
- **Endpoint**: `GET /api/v1/sessions`
- **Response**:
```json
{
  "sessions": [...],
  "total": 1
}
```

### 2.4 Send Message & Stream Tokens
- **Endpoint**: `POST /api/v1/sessions/{session_id}/messages`
- **Body**:
```json
{
  "text": "Hello NAV",
  "stream": true
}
```
- **Response**: `text/event-stream` (SSE)
  - `event: start` -> `{"message_id": "msg_01", "session_id": "sess_01"}`
  - `event: token` -> `{"token": "Hello", "done": false}`
  - `event: done` -> `{"message_id": "msg_01", "session_id": "sess_01", "content": "Hello there!", "done": true}`