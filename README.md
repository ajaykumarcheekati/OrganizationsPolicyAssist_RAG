# OrganizationsPolicyAssist_RAG
Enterprise-grade AI-powered HR policy assistant using RAG, FastAPI, React, and OpenAI

## Conversation memory

Chat requests include a UUID conversation ID. The backend combines it with
the authenticated employee identity to isolate LangGraph threads, and
checkpoints conversations in `data/checkpoints/hr_conversations.db` by default.
Set `CHAT_CHECKPOINT_DB_PATH` to use a different SQLite file. The chat keeps
the most recent eight turns in model context and resets PTO eligibility and
policy validation state before classifying each new request. Use **New
conversation** to start a separate thread.
