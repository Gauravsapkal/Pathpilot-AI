import { useQuery } from "@tanstack/react-query";
import { Github } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError, apiRequest } from "@/lib/api";

interface OAuthProvidersStatus {
  github_enabled: boolean;
  google_enabled: boolean;
}

export function OAuthButtons({ linkAccount = false }: { linkAccount?: boolean }) {
  const [oauthError, setOauthError] = useState<string | null>(null);
  const [loadingProvider, setLoadingProvider] = useState<"github" | "google" | null>(null);

  const providersQuery = useQuery({
    queryKey: ["oauth-providers"],
    queryFn: () =>
      apiRequest<OAuthProvidersStatus>("/auth/oauth/providers", { skipAuthRefresh: true }),
    staleTime: 60_000,
  });

  const startOAuth = async (provider: "github" | "google") => {
    setOauthError(null);
    setLoadingProvider(provider);
    try {
      const redirectUri = `${window.location.origin}/auth/oauth/callback?provider=${provider}`;
      const qs = new URLSearchParams({
        redirect_uri: redirectUri,
        ...(linkAccount ? { link_account: "true" } : {}),
      });
      const res = await apiRequest<{ authorize_url: string }>(
        `/auth/oauth/${provider}?${qs.toString()}`,
        { skipAuthRefresh: !linkAccount }
      );
      window.location.href = res.data.authorize_url;
    } catch (err) {
      setOauthError(
        err instanceof ApiError
          ? err.message
          : `${provider.toUpperCase()} OAuth is not available right now.`
      );
      setLoadingProvider(null);
    }
  };

  const status = providersQuery.data?.data;
  const githubEnabled = status?.github_enabled ?? false;
  const googleEnabled = status?.google_enabled ?? false;

  return (
    <div className="space-y-2.5">
      <div className="grid gap-2 sm:grid-cols-2">
        <Button
          type="button"
          variant="outline"
          disabled={loadingProvider !== null}
          onClick={() => void startOAuth("github")}
          title={
            githubEnabled
              ? "Continue with GitHub"
              : "GitHub OAuth requires GITHUB_CLIENT_ID on the server"
          }
        >
          <Github className="h-4 w-4" aria-hidden="true" />
          {loadingProvider === "github" ? "Connecting..." : "Continue with GitHub"}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={loadingProvider !== null}
          onClick={() => void startOAuth("google")}
          title={
            googleEnabled
              ? "Continue with Google"
              : "Google OAuth requires GOOGLE_CLIENT_ID on the server"
          }
        >
          <span
            className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-indigo-100 text-[10px] font-bold text-indigo-700"
            aria-hidden="true"
          >
            G
          </span>
          {loadingProvider === "google" ? "Connecting..." : "Continue with Google"}
        </Button>
      </div>
      {oauthError ? (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {oauthError}
        </p>
      ) : null}
    </div>
  );
}
