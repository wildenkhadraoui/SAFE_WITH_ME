# SAFE_WITH_ME — User Guide

1. **Launch:** Start Docker Compose via `scripts\start_stack.ps1` and open `http://127.0.0.1:3000`.
2. **Overview:** Inspect live event/alert/incident/RAG counts, `Autonomous Response: Disabled`, `Response Mode: Simulation Only`, and click **Check Dependencies** for real-time 8-dependency probing.
3. **Sign In:** Open **Administration** (or click **Sign in (RBAC enforced)** in the sidebar). The very first registered user on an empty database becomes bootstrap `admin`; subsequent registrations await admin approval.
4. **Explore Modules:** Use the left sidebar to access Events, Rules, Alerts, Correlation, Risk Analysis, Threat Intel, MITRE ATT&CK, AI Analyst, Knowledge Base, Dataset Intelligence, AI Model Laboratory, Incidents, Integrations, Administration, and Settings.
5. **Sign Out:** Click the sign-out icon in the sidebar footer (revokes the server-side SHA-256 session immediately).
