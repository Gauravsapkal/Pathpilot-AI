import { ArrowUpRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { LoadingState } from "@/components/shared/States";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  buildApkOAuthCallbackUrl,
  clearApkOAuthPending,
  hasApkOAuthPending,
} from "@/lib/mobileOAuth";

export function OAuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { exchangeOAuthCode } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [apkReturnUrl, setApkReturnUrl] = useState<string | null>(() => {
    if (typeof window === "undefined") return null;
    if (!hasApkOAuthPending()) return null;
    return buildApkOAuthCallbackUrl(new URLSearchParams(window.location.search));
  });

  useEffect(() => {
    if (apkReturnUrl) {
      clearApkOAuthPending();
      window.location.replace(apkReturnUrl);
      return;
    }

    const oauthError = searchParams.get("error");
    if (oauthError) {
      setError(`Sign-in was cancelled or denied (${oauthError}).`);
      return;
    }

    const provider = searchParams.get("provider");
    const code = searchParams.get("code");
    const state = searchParams.get("state");

    if ((provider !== "github" && provider !== "google") || !code || !state) {
      setError("Missing OAuth provider, authorization code, or state parameter.");
      return;
    }

    const redirectUri = `${window.location.origin}/auth/oauth/callback?provider=${provider}`;
    let active = true;
    void (async () => {
      try {
        const signedInUser = await exchangeOAuthCode(provider, code, state, redirectUri);
        if (!active) return;
        navigate(
          signedInUser.role === "student"
            ? "/dashboard"
            : signedInUser.role === "tpo"
              ? "/tpo"
              : "/admin",
          { replace: true }
        );
      } catch (err) {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "OAuth sign-in failed.");
      }
    })();
    return () => {
      active = false;
    };
  }, [apkReturnUrl, searchParams, exchangeOAuthCode, navigate]);

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />
      <main id="main-content" className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-12">
        <Card>
          <CardHeader>
            <CardTitle>
              {apkReturnUrl ? "Returning to PathPilot AI" : "Completing Social Sign-In"}
            </CardTitle>
            <CardDescription>
              {apkReturnUrl
                ? "Google verification succeeded. Opening the PathPilot AI app to finish signing you in..."
                : "Verifying OAuth credentials securely with PathPilot AI"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {apkReturnUrl ? (
              <>
                <Button asChild className="w-full">
                  <a href={apkReturnUrl}>
                    Open PathPilot AI App
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </a>
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  className="w-full"
                  onClick={() => setApkReturnUrl(null)}
                >
                  Continue in browser instead
                </Button>
              </>
            ) : error ? (
              <>
                <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
                  {error}
                </p>
                <Button asChild variant="outline">
                  <Link to="/login">Return to Sign In</Link>
                </Button>
              </>
            ) : (
              <LoadingState rows={2} />
            )}
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
