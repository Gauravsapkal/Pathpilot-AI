# PathPilot AI — Android Mobile Application (`mobile/`)

Flutter Android application packaging **PathPilot AI** (`https://pathpilotai-v1.vercel.app`) as a hybrid **Native Flutter + Chromium WebView** companion app sharing the live Railway FastAPI backend (`https://backend-api-production-f20d33c4.up.railway.app`) and PostgreSQL 16 database.

## Key Features Implemented

- **In-App Navigation & Google OAuth Return-to-App:** Sub-frame guard (`!request.isMainFrame`), `target="_blank"` + `window.open()` interception in JS, Chrome Custom Tabs (`LaunchMode.inAppBrowserView`) + `/auth/oauth/mobile-handoff` -> `pathpilot://auth/oauth/callback` return-to-APK flow, and `MainActivity.kt` (`singleTask`) `MethodChannel` deep-link handler.
- **Native Screens & Controls:** Responsive `SplashScreen` and `OfflineScreen` (`SafeArea` + `LayoutBuilder` + `MediaQuery` supporting portrait, landscape, tablets, cutouts, and `2.0x` font scale), scroll-aware Pull-to-Refresh, Material 3 JS `alert`/`confirm` dialogs, and Back-button overlay dismissal (`[role="dialog"]`/`[role="menu"]` -> `goBack()` -> double-back exit).
- **Platform Bridges:** Third-party cookie support (`AndroidWebViewCookieManager`), native `.pdf`/`.docx`/camera/gallery uploads (`file_picker` + `image_picker`), Blob/`window.print()` share bridge (`path_provider` + `share_plus`), and strict HTTPS (`usesCleartextTraffic="false"`).

## Toolchain & Verification

- **Flutter:** `3.50.3` (stable), **Dart:** `3.14.3`
- **Gradle:** `9.5.0`, **AGP:** `9.3.1`, **Kotlin:** `2.4.20`, `minSdk 24`, `targetSdk 36`, `JDK 23`
- **Verified:** `flutter analyze` (`No issues found!`), `flutter test` (`+3: All tests passed!`), `flutter build apk --release` (`mobile/build/app/outputs/flutter-apk/app-release.apk`, `47.1 MB`).

## Build & Run Commands

```powershell
cd mobile
flutter pub get
flutter analyze
flutter test
flutter run
flutter build apk --release
```

For full architecture, database integration, responsive design details, test matrix, viva Q&A, and limitations, see [docs/android-mobile-app.md](../docs/android-mobile-app.md).
