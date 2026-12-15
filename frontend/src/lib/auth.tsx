import * as React from "react";

import { apiRequest, bindAuthTokenHandlers } from "@/lib/api";

export type UserRole = "student" | "tpo" | "admin" | "super_admin";
export type TpoApprovalStatus = "pending" | "approved" | "rejected" | "suspended";

export type EducationLevel =
  | "class_10"
  | "class_12"
  | "diploma"
  | "undergraduate"
  | "postgraduate"
  | "graduate_fresher";

export interface AuthUser {
  id: string;
  email: string;
  role: UserRole;
  is_verified: boolean;
  is_active: boolean;
  ai_data_consent: boolean;
  tpo_approval_status?: TpoApprovalStatus | null;
  created_at: string;
  last_login_at: string | null;
}

interface SessionPayload {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: AuthUser;
}

export interface RegisterInput {
  full_name: string;
  email: string;
  education_level: EducationLevel;
  password: string;
  age_confirmed: boolean;
}

export interface TpoRegisterInput {
  full_name: string;
  official_email: string;
  institution_name: string;
  department: string;
  designation: string;
  contact_number: string;
  password: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  isInitializing: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  loginTpo: (email: string, password: string) => Promise<AuthUser>;
  registerAccount: (input: RegisterInput) => Promise<AuthUser>;
  registerTpo: (input: TpoRegisterInput) => Promise<AuthUser>;
  exchangeOAuthCode: (
    provider: "github" | "google",
    code: string,
    state: string,
    redirectUri?: string
  ) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<string | null>;
  refreshUser: () => Promise<AuthUser | null>;
}

const AuthContext = React.createContext<AuthContextValue | undefined>(undefined);
const SESSION_HINT_KEY = "pathpilot_has_session";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = React.useState<string | null>(null);
  const [isInitializing, setIsInitializing] = React.useState(true);

  const tokenRef = React.useRef<string | null>(null);
  const refreshPromiseRef = React.useRef<Promise<string | null> | null>(null);

  const setSession = React.useCallback((token: string | null, nextUser: AuthUser | null) => {
    tokenRef.current = token;
    setAccessToken(token);
    setUser(nextUser);
    if (token && nextUser) {
      window.localStorage.setItem(SESSION_HINT_KEY, "1");
    } else {
      window.localStorage.removeItem(SESSION_HINT_KEY);
    }
  }, []);

  const refreshSession = React.useCallback(async (): Promise<string | null> => {
    if (refreshPromiseRef.current) {
      return refreshPromiseRef.current;
    }
    const promise = (async () => {
      try {
        const res = await apiRequest<SessionPayload>("/auth/refresh", {
          method: "POST",
          skipAuthRefresh: true,
        });
        setSession(res.data.access_token, res.data.user);
        return res.data.access_token;
      } catch {
        setSession(null, null);
        return null;
      } finally {
        refreshPromiseRef.current = null;
      }
    })();
    refreshPromiseRef.current = promise;
    return promise;
  }, [setSession]);

  React.useEffect(() => {
    bindAuthTokenHandlers(() => tokenRef.current, refreshSession);
  }, [refreshSession]);

  React.useEffect(() => {
    let active = true;
    void (async () => {
      if (window.localStorage.getItem(SESSION_HINT_KEY) === "1") {
        await refreshSession();
      }
      if (active) {
        setIsInitializing(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const login = React.useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const res = await apiRequest<SessionPayload>("/auth/login", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({ email, password }),
      });
      setSession(res.data.access_token, res.data.user);
      return res.data.user;
    },
    [setSession]
  );

  const loginTpo = React.useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const res = await apiRequest<SessionPayload>("/tpo/auth/login", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({ email, password }),
      });
      setSession(res.data.access_token, res.data.user);
      return res.data.user;
    },
    [setSession]
  );

  const registerAccount = React.useCallback(async (input: RegisterInput): Promise<AuthUser> => {
    const res = await apiRequest<AuthUser>("/auth/register", {
      method: "POST",
      skipAuthRefresh: true,
      body: JSON.stringify(input),
    });
    return res.data;
  }, []);

  const registerTpo = React.useCallback(async (input: TpoRegisterInput): Promise<AuthUser> => {
    const res = await apiRequest<AuthUser>("/tpo/auth/register", {
      method: "POST",
      skipAuthRefresh: true,
      body: JSON.stringify(input),
    });
    return res.data;
  }, []);

  const exchangeOAuthCode = React.useCallback(
    async (
      provider: "github" | "google",
      code: string,
      state: string,
      redirectUri?: string
    ): Promise<AuthUser> => {
      const res = await apiRequest<SessionPayload>(`/auth/oauth/${provider}/exchange`, {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({
          code,
          state,
          redirect_uri: redirectUri ?? null,
        }),
      });
      setSession(res.data.access_token, res.data.user);
      return res.data.user;
    },
    [setSession]
  );

  const logout = React.useCallback(async (): Promise<void> => {
    try {
      await apiRequest<{ message: string }>("/auth/logout", {
        method: "POST",
        skipAuthRefresh: true,
      });
    } finally {
      setSession(null, null);
    }
  }, [setSession]);

  const refreshUser = React.useCallback(async (): Promise<AuthUser | null> => {
    try {
      const res = await apiRequest<AuthUser>("/users/me");
      setUser(res.data);
      return res.data;
    } catch {
      return null;
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isInitializing,
        login,
        loginTpo,
        registerAccount,
        registerTpo,
        exchangeOAuthCode,
        logout,
        refreshSession,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
