# SAFE_WITH_ME — Frontend Architecture

The frontend (`frontend/src/`) is a React 18 + TypeScript + Vite 6 + Tailwind CSS single-page application styled with a dark SOC theme and code-split with `React.lazy` (`index-*.js ~193 kB`, zero Vite chunk warnings).

## 1. Core Building Blocks

- **`src/App.tsx`**: Responsive sidebar shell, `AuthProvider` wrapper, role-aware navigation badges (`ADMIN`), session-expiration banner, `Suspense` lazy page loader.
- **`src/context/AuthContext.tsx`**: Centralized session state (`user`, `token`, `authLoading`, `sessionExpired`, `signIn`, `signOut`, `hasPermission`) synchronized via `safe-with-me:unauthorized` events.
- **`src/services/api.ts`**: Typed REST client with `apiFetch()` Bearer attachment (`sessionStorage`), automatic `401` cleanup, `403` error wrapping, and authenticated file downloads.
- **`src/components/`**: Shared `Logo`, `EmptyState`, `SeverityBadge`, `OriginBadge`.

## 2. Implemented Pages (16 Modules)

| Navigation Label | Component | Primary Backend API |
| --- | --- | --- |
| Overview | `OverviewPage.tsx` | `/system/status`, `/health/dependencies` |
| Events Explorer | `EventsExplorerPage.tsx` | `/events`, `/events/stats`, `/events/ingest/*` |
| Detection Rules | `DetectionRulesPage.tsx` | `/detection-rules`, `/detection/run` |
| Alerts | `AlertsPage.tsx` | `/alerts`, `/alerts/*/status`, bulk triage |
| Correlation | `CorrelationPage.tsx` | `/correlation`, `/correlation/run` |
| Risk Analysis | `RiskAnalysisPage.tsx` | `/risk/summary`, `/risk/calculate` |
| Threat Intelligence | `ThreatIntelPage.tsx` | `/threat-intel/indicators`, `/providers` |
| MITRE ATT&CK | `MitrePage.tsx` | `/mitre/techniques` |
| AI Security Analyst | `AIAssistantPage.tsx` | `/ai/*`, `/rag/chat` |
| Knowledge Base | `KnowledgeBasePage.tsx` | `/rag/documents`, `/rag/search`, `/rag/stats` |
| Dataset Intelligence | `DatasetIntelligencePage.tsx` | `/datasets/*` |
| AI Model Laboratory | `AIModelLabPage.tsx` | `/ai/evaluation/*` |
| Incidents | `IncidentsPage.tsx` | `/incidents/*` (lifecycle + `SIMULATED` actions) |
| Integrations | `IntegrationsPage.tsx` | `/operations/integrations` |
| Administration | `AdminPage.tsx` | `/auth/*`, `/admin/*` |
| Settings | `SettingsPage.tsx` | `/operations/settings`, `/operations/reports/*` |

## 3. Testing

- **Unit/Component (Vitest + RTL):** `frontend/src/App.test.tsx` (`11 passed`)
- **Live Browser E2E (Playwright + Edge):** `frontend/e2e/safe_with_me.spec.ts` (`e2e/**` excluded from Vitest in `vite.config.ts`)
