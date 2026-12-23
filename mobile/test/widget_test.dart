// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:pathpilot_mobile/config/app_config.dart';
import 'package:pathpilot_mobile/screens/offline_screen.dart';
import 'package:pathpilot_mobile/screens/splash_screen.dart';

void main() {
  test('AppConfig keeps PathPilot routes and OAuth in-app while isolating external links', () {
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://pathpilotai-v1.vercel.app/login')), isTrue);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://pathpilotai-v1.vercel.app/dashboard')), isTrue);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://frontend-6d161sjjn-dyp10.vercel.app/jobs')), isTrue);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://backend-api-production-f20d33c4.up.railway.app/api/v1/health')), isTrue);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://github.com/login/oauth/authorize')), isTrue);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://github.com/sessions/two-factor')), isTrue);
    // Student portfolio repos & third-party apply URLs open externally
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://github.com/student/ai-project')), isFalse);
    expect(AppConfig.shouldKeepInApp(Uri.parse('https://jobs.example.com/apply/123')), isFalse);
    expect(AppConfig.externalBrowserHosts.contains('accounts.google.com'), isTrue);
  });

  test('AppConfig.resolveDeepLink handles custom scheme and HTTPS App Links safely', () {
    final oauthCallback = AppConfig.resolveDeepLink(
      'https://pathpilotai-v1.vercel.app/auth/oauth/callback?provider=google&code=abc',
    );
    expect(oauthCallback?.host, 'pathpilotai-v1.vercel.app');
    expect(oauthCallback?.path, '/auth/oauth/callback');
    expect(oauthCallback?.queryParameters['provider'], 'google');

    final customScheme = AppConfig.resolveDeepLink('pathpilot://open/dashboard?tab=overview');
    expect(customScheme?.host, 'pathpilotai-v1.vercel.app');
    expect(customScheme?.path, '/dashboard');
    expect(customScheme?.queryParameters['tab'], 'overview');

    final customOAuthCallback = AppConfig.resolveDeepLink(
      'pathpilot://auth/oauth/callback?provider=google&code=code123&state=state456',
    );
    expect(customOAuthCallback?.host, 'pathpilotai-v1.vercel.app');
    expect(customOAuthCallback?.path, '/auth/oauth/callback');
    expect(customOAuthCallback?.queryParameters['provider'], 'google');
    expect(customOAuthCallback?.queryParameters['code'], 'code123');
    expect(customOAuthCallback?.queryParameters['state'], 'state456');

    final handoff = AppConfig.buildGoogleOAuthHandoffUri(
      Uri.parse(
        'https://accounts.google.com/o/oauth2/v2/auth?redirect_uri=https%3A%2F%2Fpathpilotai-v1.vercel.app%2Fauth%2Foauth%2Fcallback%3Fprovider%3Dgoogle&state=s1',
      ),
    );
    expect(handoff.host, 'pathpilotai-v1.vercel.app');
    expect(handoff.path, '/auth/oauth/mobile-handoff');
    expect(handoff.queryParameters['next'], contains('accounts.google.com/o/oauth2/v2/auth'));

    expect(AppConfig.resolveDeepLink('https://evil.example.com/phish'), isNull);
  });

  testWidgets('SplashScreen & OfflineScreen adapt across 320-480px, landscape, DPR, keyboard insets, and 2x font scale', (tester) async {
    final configs = <({Size size, double dpr, EdgeInsets insets})>[
      (size: const Size(320, 568), dpr: 2.0, insets: EdgeInsets.zero),
      (size: const Size(360, 800), dpr: 2.0, insets: EdgeInsets.zero),
      (size: const Size(375, 812), dpr: 3.0, insets: EdgeInsets.zero),
      (size: const Size(390, 844), dpr: 3.0, insets: EdgeInsets.zero),
      (size: const Size(412, 915), dpr: 2.6, insets: EdgeInsets.zero),
      (size: const Size(480, 854), dpr: 2.0, insets: EdgeInsets.zero),
      (size: const Size(640, 360), dpr: 2.0, insets: EdgeInsets.zero),
      (size: const Size(390, 844), dpr: 3.0, insets: const EdgeInsets.only(bottom: 260)),
    ];

    for (final cfg in configs) {
      tester.view.physicalSize = Size(cfg.size.width * cfg.dpr, cfg.size.height * cfg.dpr);
      tester.view.devicePixelRatio = cfg.dpr;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        MediaQuery(
          data: MediaQueryData(
            size: cfg.size,
            viewInsets: cfg.insets,
            textScaler: const TextScaler.linear(2.0),
          ),
          child: MaterialApp(
            home: OfflineScreen(
              errorMessage: 'Network unavailable while verifying automatic screen size scaling.',
              onRetry: () {},
            ),
          ),
        ),
      );
      await tester.pump();
      expect(find.text('Retry Connection'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        MediaQuery(
          data: MediaQueryData(
            size: cfg.size,
            viewInsets: cfg.insets,
            textScaler: const TextScaler.linear(2.0),
          ),
          child: const MaterialApp(
            home: SplashScreen(autoNavigate: false),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 250));
      expect(find.text(AppConfig.appName), findsOneWidget);
      expect(tester.takeException(), isNull);
    }
  });
}
