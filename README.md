# VaniOPS (Voice-Powered Vernacular IT Field Copilot)
> Built for the "Build with Google Gemini" Hackathon by Team **DishaYantra AI**

VaniOPS is a hands-free, voice-first vernacular copilot designed for IT networking field engineers troubleshooting switches and routers inside noisy server racks and datacenter MDF/IDF closets.

## Architecture & Tech Stack
- **Foundation Model**: Gemini 2.0 Flash Multimodal Live API (Bidirectional Audio Streaming over WebSocket)
- **Audio & Orchestration Gateway**: FastAPI on Google Cloud Run with Web Audio API (120Hz high-pass noise filtering)
- **Cross-Lingual Enterprise RAG**: Vertex AI Search (Agent Builder) indexing OEM technical manuals (Cisco, Arista, Juniper) and historical post-mortems
- **Deterministic Action Guardrail**: Restricts ticket creation (ServiceNow/Jira) until the engineer speaks the explicit confirmation phrase: *"Haan, proceed karo"*

## Project Structure
```text
├── main.py              # WebSocket Gateway, Gemini Live session & audio proxy
├── tools.py             # Vertex AI Search grounding & ITSM action tools
├── index.html           # Web Audio client with noise filtering & Live HUD
├── Dockerfile           # Cloud Run container deployment specification
└── requirements.txt     # Python runtime dependencies
