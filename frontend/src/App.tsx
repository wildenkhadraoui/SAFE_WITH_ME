import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  BrainCircuit,
  Crosshair,
  Database,
  FileBarChart,
  FlaskConical,
  Gauge,
  GitMerge,
  LayoutDashboard,
  Loader2,
  LogOut,
  Plug,
  Radar,
  Settings,
  ShieldAlert,
  SlidersHorizontal,
  UserCheck,
} from "lucide-react";
import { EmptyState } from "./components/EmptyState";
import { SafeWithMeLogo } from "./components/Logo";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { OverviewPage } from "./pages/OverviewPage";
import { fetchSystemStatus } from "./services/api";
import type { SystemStatusResponse } from "./types/system";

// Route-level code splitting keeps the initial JS bundle well under 500 kB.
const EventsExplorerPage = lazy(() =>
  import("./pages/EventsExplorerPage").then((m) => ({ default: m.EventsExplorerPage }))
);
const DetectionRulesPage = lazy(() =>
  import("./pages/DetectionRulesPage").then((m) => ({ default: m.DetectionRulesPage }))
);
const AlertsPage = lazy(() =>
  import("./pages/AlertsPage").then((m) => ({ default: m.AlertsPage }))
);
const CorrelationPage = lazy(() =>
  import("./pages/CorrelationPage").then((m) => ({ default: m.CorrelationPage }))
);
const RiskAnalysisPage = lazy(() =>
  import("./pages/RiskAnalysisPage").then((m) => ({ default: m.RiskAnalysisPage }))
);
const MitrePage = lazy(() =>
  import("./pages/MitrePage").then((m) => ({ default: m.MitrePage }))
);
const ThreatIntelPage = lazy(() =>
  import("./pages/ThreatIntelPage").then((m) => ({ default: m.ThreatIntelPage }))
);
const AIAssistantPage = lazy(() =>
  import("./pages/AIAssistantPage").then((m) => ({ default: m.AIAssistantPage }))
);
const KnowledgeBasePage = lazy(() =>
  import("./pages/KnowledgeBasePage").then((m) => ({ default: m.KnowledgeBasePage }))
);
const DatasetIntelligencePage = lazy(() =>
  import("./pages/DatasetIntelligencePage").then((m) => ({ default: m.DatasetIntelligencePage }))
);
const AIModelLabPage = lazy(() =>
  import("./pages/AIModelLabPage").then((m) => ({ default: m.AIModelLabPage }))
);
const AdminPage = lazy(() =>
  import("./pages/AdminPage").then((m) => ({ default: m.AdminPage }))
);
const IncidentsPage = lazy(() =>
  import("./pages/IncidentsPage").then((m) => ({ default: m.IncidentsPage }))
);
const IntegrationsPage = lazy(() =>
  import("./pages/IntegrationsPage").then((m) => ({ default: m.IntegrationsPage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

type NavKey =
  | "overview"
  | "events"
  | "rules"
  | "alerts"
  | "correlation"
  | "risk"
  | "incidents"
  | "ai_analyst"
  | "knowledge_base"
  | "datasets"
  | "threat_intel"
  | "mitre"
  | "ai_lab"
  | "integrations"
  | "admin"
  | "settings";

type NavItem = {
  key: NavKey;
  label: string;
  icon: typeof LayoutDashboard;
  group: string;
  phase?: string;
  requiredPermission?: string;
};

const NAV_ITEMS: NavItem[] = [
  { key: "overview", label: "Overview", icon: LayoutDashboard, group: "Overview" },
  { key: "events", label: "Events Explorer", icon: Activity, group: "Monitoring & Threats", requiredPermission: "events:read" },
  { key: "rules", label: "Detection Rules", icon: SlidersHorizontal, group: "Monitoring & Threats", requiredPermission: "rules:read" },
  { key: "alerts", label: "Alerts", icon: AlertTriangle, group: "Monitoring & Threats", requiredPermission: "alerts:read" },
  { key: "correlation", label: "Correlation", icon: GitMerge, group: "Monitoring & Threats", requiredPermission: "incidents:read" },
  { key: "risk", label: "Risk Analysis", icon: Gauge, group: "Monitoring & Threats", requiredPermission: "alerts:read" },
  { key: "incidents", label: "Incidents", icon: ShieldAlert, group: "Monitoring & Threats", requiredPermission: "incidents:read" },
  { key: "threat_intel", label: "Threat Intelligence", icon: Radar, group: "Monitoring & Threats", requiredPermission: "threat_intel:read" },
  { key: "mitre", label: "MITRE ATT&CK", icon: Crosshair, group: "Monitoring & Threats", requiredPermission: "threat_intel:read" },
  { key: "ai_analyst", label: "AI Security Analyst", icon: BrainCircuit, group: "AI & Research", requiredPermission: "ai:read" },
  { key: "knowledge_base", label: "Knowledge Base", icon: BookOpen, group: "AI & Research", requiredPermission: "knowledge_base:read" },
  { key: "datasets", label: "Dataset Intelligence", icon: Database, group: "AI & Research", requiredPermission: "datasets:read" },
  { key: "ai_lab", label: "AI Model Laboratory", icon: FlaskConical, group: "AI & Research", requiredPermission: "ai:read" },
  { key: "integrations", label: "Integrations", icon: Plug, group: "Operations & System", requiredPermission: "system:read" },
  { key: "admin", label: "Administration", icon: Settings, group: "Operations & System", requiredPermission: "users:manage" },
  { key: "settings", label: "Settings", icon: FileBarChart, group: "Operations & System", requiredPermission: "system:read" },
];

const NAV_GROUPS = [
  "Overview",
  "Monitoring & Threats",
  "AI & Research",
  "Operations & System",
];

// Top quick-access bar echoing the clean SIEM layout (Image 1)
const TOP_TABS: Array<{ key: NavKey; label: string; matches: NavKey[] }> = [
  { key: "overview", label: "Dashboard", matches: ["overview"] },
  { key: "events", label: "Logs & Events", matches: ["events"] },
  {
    key: "alerts",
    label: "Threats",
    matches: ["alerts", "rules", "correlation", "risk", "incidents", "threat_intel", "mitre"],
  },
  { key: "ai_analyst", label: "AI Analyst", matches: ["ai_analyst", "knowledge_base", "ai_lab", "datasets"] },
  { key: "settings", label: "Reports & Settings", matches: ["settings", "integrations", "admin"] },
];

function PageLoader() {
  return (
    <div className="flex items-center justify-center gap-2 py-20 text-xs text-soc-muted">
      <Loader2 className="h-4 w-4 animate-spin text-soc-accent" />
      <span>Loading module...</span>
    </div>
  );
}

function AppShell() {
  const { user, sessionExpired, signOut } = useAuth();
  const [activeNav, setActiveNav] = useState<NavKey>("overview");
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchSystemStatus();
      setStatus(result);
    } catch (err) {
      setStatus(null);
      setError(err instanceof Error ? err.message : "Failed to reach backend API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const activeItem = NAV_ITEMS.find((i) => i.key === activeNav) ?? NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen flex-col text-soc-ink">
      {/* Sleek Top Bar (Image 1 navigation clarity + Image 2 glowing cyber border) */}
      <header className="sticky top-0 z-30 border-b border-soc-border bg-[#07081a]/90 backdrop-blur-md">
        <div className="flex h-14 items-center justify-between gap-4 px-4 md:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setActiveNav("overview")}
              className="flex items-center gap-2.5 text-left"
            >
              <SafeWithMeLogo className="h-8 w-8 shrink-0" />
              <div className="hidden sm:block">
                <div className="font-mono text-sm font-bold tracking-wider text-soc-ink">
                  SAFE_WITH_ME
                </div>
                <div className="text-[10px] leading-none text-soc-muted">
                  AI Security Operations
                </div>
              </div>
            </button>

            <div className="hidden h-6 w-px bg-soc-border md:block" />

            <div className="hidden items-center gap-1 md:flex" role="tablist" aria-label="Quick sections">
              {TOP_TABS.map((tab) => {
                const isActive = tab.matches.includes(activeNav);
                return (
                  <button
                    key={tab.key}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    onClick={() => setActiveNav(tab.key)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                      isActive
                        ? "border border-[#00d4ff]/40 bg-gradient-to-r from-[#00d4ff]/15 to-[#ff2e97]/15 text-[#eef3ff] shadow-[0_0_16px_-6px_rgba(0,212,255,0.45)]"
                        : "border border-transparent text-soc-muted hover:bg-soc-elevated/70 hover:text-[#eef3ff]"
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[10px] sm:inline-flex ${
                status?.database_connected
                  ? "border-emerald-400/35 bg-emerald-500/10 text-[#6ee7b7]"
                  : "border-amber-400/35 bg-amber-400/10 text-amber-200"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  status?.database_connected
                    ? "bg-[#00e0c6] shadow-[0_0_6px_#00e0c6]"
                    : "bg-amber-400"
                }`}
              />
              {status ? (status.database_connected ? "DB LIVE" : "DB OFFLINE") : "CONNECTING"}
            </span>

            {user ? (
              <div className="flex items-center gap-2 rounded-full border border-[#00d4ff]/35 bg-soc-elevated/80 px-2.5 py-1 text-[11px]">
                <UserCheck className="h-3.5 w-3.5 text-[#00e0c6]" />
                <span className="max-w-[110px] truncate font-mono text-[#eef3ff]">
                  {user.username}
                </span>
                <span className="hidden font-mono text-[10px] text-[#ff93ca] sm:inline">
                  {user.role}
                </span>
                <button
                  type="button"
                  title="Sign out"
                  onClick={() => void signOut()}
                  className="ml-0.5 rounded p-0.5 text-soc-muted hover:text-[#ff8cb8]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setActiveNav("admin")}
                className="rounded-md border border-[#00d4ff]/45 bg-gradient-to-r from-[#00d4ff]/15 to-[#7c3aed]/20 px-3 py-1.5 text-xs font-medium text-[#7be6ff] transition hover:from-[#00d4ff]/25 hover:to-[#ff2e97]/25"
              >
                Login
              </button>
            )}
          </div>
        </div>
        <div className="cyber-gradient-bar h-[1.5px] w-full opacity-75" />
      </header>

      <div className="flex flex-1">
        {/* Grouped Sidebar preserving all 16 modules & exact labels */}
        <aside className="hidden w-60 shrink-0 flex-col border-r border-soc-border bg-[#07081a]/75 backdrop-blur-sm md:flex">
          <nav className="flex-1 space-y-4 overflow-y-auto p-3" aria-label="Primary navigation">
            {NAV_GROUPS.map((group) => (
              <div key={group} className="space-y-1">
                <div className="px-2.5 pb-1 font-mono text-[10px] font-semibold uppercase tracking-widest text-[#6e77a8]">
                  {group}
                </div>
                {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
                  const Icon = item.icon;
                  const selected = item.key === activeNav;
                  const restricted =
                    item.requiredPermission === "users:manage" &&
                    user !== null &&
                    user.role !== "admin";
                  return (
                    <button
                      key={item.key}
                      type="button"
                      onClick={() => setActiveNav(item.key)}
                      className={`flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-xs font-medium transition ${
                        selected
                          ? "border border-[#00d4ff]/45 bg-gradient-to-r from-[#00d4ff]/16 via-[#7c3aed]/14 to-[#ff2e97]/12 text-[#eef3ff] shadow-[0_0_18px_-8px_rgba(0,212,255,0.6)]"
                          : "border border-transparent text-soc-muted hover:bg-soc-elevated/70 hover:text-[#e2e8ff]"
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            selected ? "text-[#00d4ff]" : "text-[#7882b0]"
                          }`}
                        />
                        <span>{item.label}</span>
                      </span>
                      {restricted ? (
                        <span className="font-mono text-[9px] text-amber-300">ADMIN</span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ))}
          </nav>

          <div className="space-y-2 border-t border-soc-border p-3 text-[11px]">
            {!user && (
              <button
                type="button"
                onClick={() => setActiveNav("admin")}
                className="w-full rounded border border-[#00d4ff]/40 bg-[#00d4ff]/10 px-2.5 py-1.5 font-mono text-[10px] text-[#7be6ff] transition hover:bg-[#00d4ff]/20"
              >
                Sign in (RBAC enforced)
              </button>
            )}
            <div className="font-mono text-[10px] text-[#6e77a8]">
              {status ? `v${status.version} · ${status.environment}` : "API offline"}
            </div>
          </div>
        </aside>

        <main className="min-w-0 flex-1 overflow-y-auto p-4 md:p-6">
          <div className="mx-auto max-w-[1320px] space-y-4">
            {sessionExpired && (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-400/45 bg-amber-400/12 px-3 py-2 text-xs text-amber-200"
              >
                <span>Your session expired or was revoked. Please sign in again.</span>
                <button
                  type="button"
                  onClick={() => setActiveNav("admin")}
                  className="rounded border border-amber-400/45 px-2 py-0.5 font-mono text-[10px] hover:bg-amber-400/20"
                >
                  Go to Sign In
                </button>
              </div>
            )}

            <Suspense fallback={<PageLoader />}>
              {activeNav === "overview" ? (
                <OverviewPage
                  data={status}
                  loading={loading}
                  error={error}
                  onRefresh={() => void loadStatus()}
                  onNavigate={(key) => setActiveNav(key as NavKey)}
                />
              ) : activeNav === "events" ? (
                <EventsExplorerPage />
              ) : activeNav === "rules" ? (
                <DetectionRulesPage />
              ) : activeNav === "alerts" ? (
                <AlertsPage />
              ) : activeNav === "correlation" ? (
                <CorrelationPage />
              ) : activeNav === "risk" ? (
                <RiskAnalysisPage />
              ) : activeNav === "mitre" ? (
                <MitrePage />
              ) : activeNav === "threat_intel" ? (
                <ThreatIntelPage />
              ) : activeNav === "ai_analyst" ? (
                <AIAssistantPage />
              ) : activeNav === "knowledge_base" ? (
                <KnowledgeBasePage />
              ) : activeNav === "datasets" ? (
                <DatasetIntelligencePage />
              ) : activeNav === "ai_lab" ? (
                <AIModelLabPage />
              ) : activeNav === "admin" ? (
                <AdminPage />
              ) : activeNav === "incidents" ? (
                <IncidentsPage />
              ) : activeNav === "integrations" ? (
                <IntegrationsPage />
              ) : activeNav === "settings" ? (
                <SettingsPage />
              ) : (
                <div className="space-y-4">
                  <div>
                    <h1 className="text-xl font-semibold tracking-tight text-soc-ink">
                      {activeItem.label}
                    </h1>
                    <p className="mt-0.5 text-xs text-soc-muted">
                      SAFE_WITH_ME — Module scheduled in the phased implementation roadmap
                    </p>
                  </div>
                  <EmptyState
                    icon={activeItem.icon}
                    title={`${activeItem.label} is not yet implemented`}
                    description="This module will be connected to live backend APIs and real data in its scheduled phase. No mock records or fabricated metrics are displayed."
                    phaseLabel={activeItem.phase ? `Planned: ${activeItem.phase}` : "Planned"}
                  />
                </div>
              )}
            </Suspense>
          </div>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
