/// Runtime configuration for the PathPilot AI Android application.
///
/// No secrets, database credentials, or private API keys are stored here;
/// all API traffic and authentication are handled securely over HTTPS by the
/// live PathPilot AI backend.
class AppConfig {
  const AppConfig._();

  static const String appName = 'PathPilot AI';
  static const String tagline = 'Your Skills. Your Potential. Your Career.';

  /// Base web app URL; override cleanly via:
  /// flutter build apk --release --dart-define=PATHPILOT_APP_URL=https://...
  static const String webAppUrl = String.fromEnvironment(
    'PATHPILOT_APP_URL',
    defaultValue: 'https://pathpilotai-v1.vercel.app',
  );

  /// Hosts that stay inside the in-app WebView (PathPilot SPA & backend API).
  static const Set<String> inAppAllowedHosts = {
    'pathpilotai-v1.vercel.app',
    'www.pathpilotai-v1.vercel.app',
    'backend-api-production-f20d33c4.up.railway.app',
  };

  /// Embedded WebView requests to these hosts must launch in the system browser
  /// (e.g., Google blocks OAuth inside embedded WebViews).
  static const Set<String> externalBrowserHosts = {
    'accounts.google.com',
  };

  /// Returns true if [uri] belongs to PathPilot's own app, backend, or OAuth
  /// authorization flow and should stay inside the in-app WebView.
  static bool shouldKeepInApp(Uri uri) {
    final host = uri.host.toLowerCase();
    final configuredHost = Uri.tryParse(webAppUrl)?.host.toLowerCase();
    if (configuredHost != null &&
        configuredHost.isNotEmpty &&
        host == configuredHost) {
      return true;
    }
    if (inAppAllowedHosts.contains(host)) {
      return true;
    }
    if (host.endsWith('.vercel.app') &&
        (host.contains('pathpilot') ||
            host.contains('frontend') ||
            host.contains('dyp10'))) {
      return true;
    }
    // Keep GitHub OAuth sign-in/2FA pages in-app, while opening student project
    // repositories (e.g. github.com/user/repo) externally.
    if (host == 'github.com') {
      final path = uri.path.toLowerCase();
      return path.startsWith('/login') ||
          path.startsWith('/sessions') ||
          path.startsWith('/oauth') ||
          path.startsWith('/signup') ||
          path.startsWith('/account');
    }
    if (host == 'api.github.com') {
      return true;
    }
    if (host == 'localhost' || host == '10.0.2.2' || host == '127.0.0.1') {
      return true;
    }
    return false;
  }

  /// Wraps a Google OAuth authorization URI inside PathPilot's mobile handoff
  /// route so Chrome Custom Tabs returns directly to the APK callback scheme.
  static Uri buildGoogleOAuthHandoffUri(Uri authorizeUri) {
    final redirectParam = authorizeUri.queryParameters['redirect_uri'];
    final redirectUri = redirectParam != null ? Uri.tryParse(redirectParam) : null;
    final base = (redirectUri != null &&
            (redirectUri.isScheme('https') || redirectUri.isScheme('http')) &&
            shouldKeepInApp(redirectUri))
        ? Uri(
            scheme: redirectUri.scheme,
            host: redirectUri.host,
            port: redirectUri.hasPort ? redirectUri.port : null,
          )
        : Uri.parse(webAppUrl);

    return base.replace(
      path: '/auth/oauth/mobile-handoff',
      queryParameters: {'next': authorizeUri.toString()},
    );
  }

  /// Resolves an Android App Link (`https://pathpilotai-v1.vercel.app/...`) or
  /// custom scheme deep link (`pathpilot://...`) into an in-app HTTPS [Uri].
  static Uri? resolveDeepLink(String? rawUrl) {
    if (rawUrl == null || rawUrl.trim().isEmpty) return null;
    final parsed = Uri.tryParse(rawUrl.trim());
    if (parsed == null) return null;

    if (parsed.scheme == 'pathpilot') {
      final base = Uri.parse(webAppUrl);
      String normalizedPath;
      if (parsed.host.isNotEmpty && parsed.host != 'open') {
        normalizedPath = '/${parsed.host}${parsed.path}';
      } else {
        normalizedPath = parsed.path.isNotEmpty ? parsed.path : '/';
      }
      return base.replace(
        path: normalizedPath.startsWith('/') ? normalizedPath : '/$normalizedPath',
        query: parsed.hasQuery ? parsed.query : null,
      );
    }

    if ((parsed.isScheme('https') || parsed.isScheme('http')) &&
        shouldKeepInApp(parsed)) {
      return parsed;
    }
    return null;
  }
}
