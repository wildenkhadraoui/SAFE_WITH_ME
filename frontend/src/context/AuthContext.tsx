import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  AUTH_UNAUTHORIZED_EVENT,
  fetchCurrentUser,
  getStoredAuthToken,
  loginUser,
  logoutUser,
  setStoredAuthToken,
  type AuthenticatedUser,
} from "../services/api";

interface AuthContextValue {
  user: AuthenticatedUser | null;
  token: string | null;
  authLoading: boolean;
  sessionExpired: boolean;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => getStoredAuthToken());
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(() => Boolean(getStoredAuthToken()));
  const [sessionExpired, setSessionExpired] = useState(false);

  const hydrateUser = useCallback(async () => {
    const activeToken = getStoredAuthToken();
    if (!activeToken) {
      setToken(null);
      setUser(null);
      setAuthLoading(false);
      return;
    }
    setAuthLoading(true);
    try {
      const profile = await fetchCurrentUser();
      setUser(profile);
      setToken(activeToken);
      setSessionExpired(false);
    } catch {
      setStoredAuthToken(null);
      setToken(null);
      setUser(null);
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    void hydrateUser();
  }, [hydrateUser]);

  useEffect(() => {
    const onUnauthorized = () => {
      setToken(null);
      setUser(null);
      setSessionExpired(true);
    };
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const signIn = useCallback(async (username: string, password: string) => {
    const res = await loginUser({ username, password });
    setStoredAuthToken(res.access_token);
    setToken(res.access_token);
    setSessionExpired(false);
    try {
      const profile = await fetchCurrentUser();
      setUser(profile);
    } catch {
      setUser({
        id: res.user.id,
        username: res.user.username,
        email: "",
        full_name: res.user.username,
        role: res.user.role,
        role_label: res.user.role,
        is_active: true,
        is_approved: true,
        permissions: [],
        last_login_at: null,
        created_at: new Date().toISOString(),
      });
    }
  }, []);

  const signOut = useCallback(async () => {
    try {
      if (getStoredAuthToken()) {
        await logoutUser();
      }
    } finally {
      setStoredAuthToken(null);
      setToken(null);
      setUser(null);
      setSessionExpired(false);
    }
  }, []);

  const hasPermission = useCallback(
    (permission: string) => {
      if (!user) return false;
      if (user.role === "admin") return true;
      return user.permissions.includes(permission);
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{ user, token, authLoading, sessionExpired, signIn, signOut, hasPermission }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
