const APK_OAUTH_SESSION_KEY = "pathpilot_apk_oauth";
const APK_OAUTH_LOCAL_KEY = "pathpilot_apk_oauth_at";
const APK_OAUTH_TTL_MS = 10 * 60 * 1000;

export function markApkOAuthPending(): void {
  try {
    window.sessionStorage.setItem(APK_OAUTH_SESSION_KEY, "1");
    window.localStorage.setItem(APK_OAUTH_LOCAL_KEY, String(Date.now()));
  } catch {
    // Ignore restricted storage environments cleanly.
  }
}

export function hasApkOAuthPending(): boolean {
  try {
    if (window.sessionStorage.getItem(APK_OAUTH_SESSION_KEY) === "1") {
      return true;
    }
    const rawTs = window.localStorage.getItem(APK_OAUTH_LOCAL_KEY);
    if (!rawTs) return false;
    const ts = Number(rawTs);
    return Number.isFinite(ts) && Date.now() - ts >= 0 && Date.now() - ts < APK_OAUTH_TTL_MS;
  } catch {
    return false;
  }
}

export function clearApkOAuthPending(): void {
  try {
    window.sessionStorage.removeItem(APK_OAUTH_SESSION_KEY);
    window.localStorage.removeItem(APK_OAUTH_LOCAL_KEY);
  } catch {
    // Ignore storage cleanup errors cleanly.
  }
}

export function isAllowedGoogleAuthorizeUrl(rawUrl: string | null): rawUrl is string {
  if (!rawUrl) return false;
  try {
    const parsed = new URL(rawUrl);
    return (
      parsed.protocol === "https:" &&
      parsed.hostname.toLowerCase() === "accounts.google.com" &&
      parsed.pathname.startsWith("/o/oauth2/")
    );
  } catch {
    return false;
  }
}

export function buildApkOAuthCallbackUrl(searchParams: URLSearchParams): string {
  const qs = searchParams.toString();
  return qs ? `pathpilot://auth/oauth/callback?${qs}` : "pathpilot://auth/oauth/callback";
}
