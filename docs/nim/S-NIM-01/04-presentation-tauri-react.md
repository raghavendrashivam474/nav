# S-NIM-01: Presentation Layer & Desktop Container

## 1. React 19 Frontend (`ui/`)
- Built with React 19, TypeScript 5.7, Tailwind CSS 4, and Vite 6.
- Architecture:
  - `StatusIndicator.tsx`: Polls `/health` endpoint every 10 seconds.
  - `SessionSidebar.tsx`: Lists conversation sessions, turn counts, and manages active session switching.
  - `ChatArea.tsx`: Renders conversation history and displays real-time SSE token streams with auto-scroll.
  - Zero-Trust Design: Contains zero business reasoning, auth decisions, or capability authorization logic.

## 2. Tauri v2 Desktop Shell (`src-tauri/`)
- Cross-platform desktop shell utilizing Tauri v2.
- Configured via `src-tauri/tauri.conf.json` with strict Content Security Policy (CSP).
