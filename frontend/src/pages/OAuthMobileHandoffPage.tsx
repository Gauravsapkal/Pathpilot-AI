import { ExternalLink } from "lucide-react";
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { LoadingState } from "@/components/shared/States";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { isAllowedGoogleAuthorizeUrl, markApkOAuthPending } from "@/lib/mobileOAuth";

export function OAuthMobileHandoffPage() {
  const [searchParams] = useSearchParams();
  const nextUrl = searchParams.get("next");
  const isValid = isAllowedGoogleAuthorizeUrl(nextUrl);

  useEffect(() => {
    if (!isValid) return;
    markApkOAuthPending();
    window.location.replace(nextUrl);
  }, [isValid, nextUrl]);

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />
      <main
        id="main-content"
        className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-12"
      >
        <Card>
          <CardHeader>
            <CardTitle>
              {isValid ? "Continue with Google" : "Invalid Sign-In Request"}
            </CardTitle>
            <CardDescription>
              {isValid
                ? "Connecting securely to Google Sign-In for PathPilot AI..."
                : "This Google sign-in link is missing or not permitted."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {isValid ? (
              <>
                <LoadingState rows={2} />
                <Button asChild className="w-full">
                  <a href={nextUrl}>
                    Continue to Google
                    <ExternalLink className="h-4 w-4" aria-hidden="true" />
                  </a>
                </Button>
              </>
            ) : (
              <Button asChild variant="outline" className="w-full">
                <Link to="/login">Return to Sign In</Link>
              </Button>
            )}
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
