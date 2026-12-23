# PathPilot AI — Android Mobile Application Documentation

> **Project:** PathPilot AI — *Your Skills. Your Potential. Your Career.*  
> **Module:** `mobile/` (Android Companion Application)  
> **Generated APK:** `mobile/build/app/outputs/flutter-apk/app-release.apk` (`49,374,871` bytes / `47.1 MB`)

---

## 1. Complete Project Overview

**PathPilot AI** is a full-stack AI-powered career guidance, resume intelligence, skill-gap analysis, learning roadmap, and campus placement (TPO) platform serving three distinct roles:

1. **Student** — Career discovery & readiness assessments, AI resume analysis & ATS resume builder, resume-to-profile autofill, personalized learning roadmaps, job/internship filtering, and eligibility-matched TPO placement drive notifications.
2. **TPO (Training and Placement Officer)** — Dedicated institutional portal to create, review, publish, edit, close, manage, and export applicants for campus jobs and internships.
3. **Admin** — Account moderation, TPO approval governance, and immutable audit oversight.

The Android mobile application packages PathPilot AI inside a dedicated `mobile/` directory while sharing the **exact same live Vercel frontend, FastAPI backend on Railway, authentication cookies, WebSocket channel, and PostgreSQL 16 database** — with zero changes to backend logic or database schema.

---

## 2. Conversion Approach (Honest Architectural Summary)

**Approach Used:** **Combination of Native Flutter Screens + Flutter WebView Shell with Native Android Bridges.**

- **Native Flutter Screens & Controls:**
  - `SplashScreen` ([splash_screen.dart](file:///e:/GitHub%20Projects/PathpailotAi/mobile/lib/screens/splash_screen.dart)): Responsive animated dark-navy/blue/cyan launch screen and startup connectivity check using `SafeArea`, `LayoutBuilder`, and `MediaQuery`.
  - `OfflineScreen` ([offline_screen.dart](file:///e:/GitHub%20Projects/PathpailotAi/mobile/lib/screens/offline_screen.dart)): Native network/error recovery screen supporting portrait, landscape, tablets, and accessibility font scaling (`2.0x`), with a **Retry Connection** button.
  - Native Material 3 Alert/Confirm Dialogs, Pull-to-Refresh Spinner Pill, and Image/Document Picker Bottom Sheet ([webview_shell_screen.dart](file:///e:/GitHub%20Projects/PathpailotAi/mobile/lib/screens/webview_shell_screen.dart)).
- **Flutter WebView Application Shell:**
  - `WebViewShellScreen` hosts the mobile-optimized React + Tailwind SPA (`https://pathpilotai-v1.vercel.app`) inside Chromium WebView (`webview_flutter` + `webview_flutter_android`) with injected JS and `MethodChannel` bridges so all 21+ routes stay inside the application with identical business logic and RBAC enforcement.

---

## 3. Existing & Mobile Technology Stacks

| Layer | Technology Stack |
|---|---|
| **Existing Web Frontend** | React `18.3.1`, TypeScript `~5.6.2`, Vite `7.x`, Tailwind CSS `3.4.17`, TanStack Query, Recharts, Lucide Icons (deployed on Vercel: `https://pathpilotai-v1.vercel.app`) |
| **Existing Backend API** | Python `>= 3.12`, FastAPI, SQLAlchemy 2.0, Alembic (`0016_resume_pro_report`), PyJWT, Argon2-CFFI, PyMuPDF, Google Gemini SDK, Celery + Redis (hosted on Railway: `https://backend-api-production-f20d33c4.up.railway.app`) |
| **Existing Database & Cache** | PostgreSQL 16 + Redis 7 (unmodified and shared) |
| **Mobile Framework** | Flutter `3.50.3` (stable), Dart `3.14.3` |
| **Mobile Dependencies** | `webview_flutter`, `webview_flutter_android`, `connectivity_plus`, `file_picker` (`13.6.3`), `image_picker`, `path_provider`, `share_plus` (`13.3.1`), `url_launcher` |
| **Android Build Toolchain** | Gradle `9.5.0`, Android Gradle Plugin `9.3.1`, Kotlin `2.4.20`, `compileSdk 36`, `targetSdk 36`, `minSdk 24`, JDK `23` |

---

## 4. System Architecture

```mermaid
flowchart LR
    subgraph AndroidApp["PathPilot AI Android APK (com.pathpilot.ai)"]
        Splash["SplashScreen (Native Flutter\nSafeArea + LayoutBuilder)"]
        Offline["OfflineScreen (connectivity_plus)"]
        Shell["WebViewShellScreen (Chromium WebView)"]
        NativeBridge["Native Android Bridges\n• Sub-frame & target=_blank / window.open Guard\n• MethodChannel Deep Link Return (MainActivity.kt)\n• File Chooser (PDF/DOCX/Camera)\n• Blob & Print Share Bridge\n• Scroll-Aware Pull-to-Refresh & Material Dialogs\n• 3rd-Party Cookie Jar"]
        Splash -->|No network| Offline
        Offline -->|Retry / Reconnected| Shell
        Splash -->|Online| Shell
        Shell <--> NativeBridge
    end

    subgraph Cloud["Shared Production Platform"]
        Vercel["Vercel Frontend\npathpilotai-v1.vercel.app\n(Mobile-Responsive React + Tailwind SPA)"]
        Railway["Railway Backend API\nbackend-api-production-f20d33c4.up.railway.app\n(FastAPI + 16 v1 Routers + WebSocket)"]
        DB[("PostgreSQL 16 + Redis 7\nUsers, Profiles, Resumes,\nTPO Opportunities, Audit Logs")]
        Vercel -->|HTTPS REST & wss://| Railway
        Railway --> DB
    end

    Shell -->|HTTPS + App Links| Vercel
    Shell -->|API + Cookies + WSS| Railway
```

---

## 5. Database Integration

- **Zero Duplicate Databases:** The Android app contains **no** local database copy, `DATABASE_URL`, or private API keys.
- **Shared PostgreSQL 16 Persistence:** All actions on Web and Android read and write to the same PostgreSQL 16 instance via Railway FastAPI `/api/v1/*` endpoints. Any student registration, profile update, resume autofill, or TPO job post on one platform appears on the other immediately upon refresh.
- **Cross-Origin Session Persistence:** `AndroidWebViewCookieManager` enables third-party cookies (`setAcceptThirdPartyCookies(..., true)`) so Railway's `HttpOnly` refresh cookie (`COOKIE_SAMESITE=none`, `COOKIE_SECURE=true`) works alongside `localStorage` (`pathpilot_has_session`) inside the WebView.

---

## 6. Folder Structure

```text
PathpailotAi/
├── frontend/                              # Existing React web app (mobile/dark-mode polished, desktop preserved)
├── backend/                               # Existing FastAPI backend (untouched)
├── docs/
│   ├── ...                                # Existing docs (untouched)
│   └── android-mobile-app.md              # This documentation
├── docker-compose.yml                     # Untouched
└── mobile/
    ├── android/
    │   ├── app/
    │   │   ├── build.gradle               # com.pathpilot.ai, minSdk 24, targetSdk 36
    │   │   └── src/main/
    │   │       ├── AndroidManifest.xml    # Permissions, HTTPS strictness, App Links & pathpilot:// scheme
    │   │       ├── kotlin/com/pathpilot/ai/MainActivity.kt
    │   │       └── res/
    │   │           ├── drawable/launch_background.xml
    │   │           ├── drawable-{mdpi..xxxhdpi}/ic_launcher_foreground.png
    │   │           ├── mipmap-anydpi-v26/ic_launcher.xml
    │   │           ├── mipmap-{mdpi..xxxhdpi}/ic_launcher.png
    │   │           ├── values/colors.xml, styles.xml
    │   │           ├── values-night/styles.xml
    │   │           └── xml/network_security_config.xml
    │   ├── build.gradle
    │   ├── gradle.properties
    │   ├── gradle/wrapper/gradle-wrapper.properties
    │   └── settings.gradle
    ├── assets/icon/app_icon.png           # 512x512 PathPilot AI emblem
    ├── build/app/outputs/flutter-apk/
    │   └── app-release.apk                # Release APK (47.0 MB)
    ├── lib/
    │   ├── config/app_config.dart         # In-app host allowlist & deep-link resolver
    │   ├── main.dart                      # App bootstrap, Material 3 themes, edge-to-edge UI
    │   └── screens/
    │       ├── offline_screen.dart        # Responsive offline/error screen + retry action
    │       ├── splash_screen.dart         # Responsive branded launch screen + network check
    │       └── webview_shell_screen.dart  # WebView + navigation/deep-link/upload/download/back bridges
    ├── test/
    │   └── widget_test.dart               # AppConfig, deep-link, and multi-size OfflineScreen tests
    ├── analysis_options.yaml
    ├── pubspec.yaml
    └── README.md
```

---

## 7. WebView Implementation & Navigation Safeguards

1. **Stopping Accidental External Browser Redirects ([webview_shell_screen.dart](file:///e:/GitHub%20Projects/PathpailotAi/mobile/lib/screens/webview_shell_screen.dart), [app_config.dart](file:///e:/GitHub%20Projects/PathpailotAi/mobile/lib/config/app_config.dart)):**
   - `onNavigationRequest` allows non-main-frame requests (`if (!request.isMainFrame) return NavigationDecision.navigate;`) so subresources/iframes never launch Chrome.
   - `AppConfig.shouldKeepInApp` keeps `pathpilotai-v1.vercel.app`, `www.pathpilotai-v1.vercel.app`, `backend-api-production-f20d33c4.up.railway.app`, team Vercel aliases (`pathpilot`, `frontend`, `dyp10`), local dev origins, and GitHub OAuth sign-in paths (`/login`, `/sessions`, `/oauth`, `/signup`, `/account`) inside WebView, while opening external apply links and student GitHub repo URLs externally via `url_launcher`.
   - `_bridgeScript` intercepts `a[target="_blank"]` and overrides `window.open(...)` so internal routes (including `/portfolio/:slug` in `StudentDashboardPage` and `ProfilePage`) navigate inside the same WebView instead of leaving the app.
2. **Google OAuth Custom Tabs + Return-to-App Deep Links ([AndroidManifest.xml](file:///e:/GitHub%20Projects/PathpailotAi/mobile/android/app/src/main/AndroidManifest.xml), [MainActivity.kt](file:///e:/GitHub%20Projects/PathpailotAi/mobile/android/app/src/main/kotlin/com/pathpilot/ai/MainActivity.kt), [OAuthMobileHandoffPage.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/pages/OAuthMobileHandoffPage.tsx), [OAuthCallbackPage.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/pages/OAuthCallbackPage.tsx)):**
   - Google blocks `accounts.google.com` inside embedded WebViews (`disallowed_useragent`). When tapping **Continue with Google**, `WebViewShellScreen` hands the authorize URL to Chrome Custom Tabs (`LaunchMode.inAppBrowserView`) via `/auth/oauth/mobile-handoff`, which records a scoped browser-session APK marker (`pathpilot_apk_oauth`) and forwards to Google.
   - Upon Google redirecting back to `/auth/oauth/callback`, `OAuthCallbackPage` detects the APK marker, preserves the one-time OAuth `code`, and bounces back via `pathpilot://auth/oauth/callback?...` (with an explicit **Open PathPilot AI App** fallback button).
   - `MainActivity` uses `android:launchMode="singleTask"`, automatically dismissing Chrome Custom Tabs and delivering the deep link over `MethodChannel('com.pathpilot.ai/deeplink')` so the APK's WebView exchanges the code and stores the authenticated session in-app.
3. **Native Experience Bridges:**
   - **File Upload:** `setOnShowFileSelector` wires `FilePicker` (`.pdf`/`.docx`/`.doc`) and `ImagePicker` (Camera/Gallery).
   - **Downloads & Print:** Hooks `URL.createObjectURL`, `HTMLAnchorElement.prototype.click`, DOM clicks, and `window.print()` via `PathPilotNativeBridge` + `path_provider` + `share_plus`.
   - **Back Button:** Closes open `[role="dialog"]` / `[role="menu"]` overlays with `Escape` first, then `WebViewController.goBack()`, then double-back exit (`SystemNavigator.pop()`).
   - **Pull-to-Refresh & Native Dialogs:** Scroll-top touch gestures trigger `pull_state` / `pull_refresh` reload pill cleanly, and JS `alert`/`confirm` render via Material `AlertDialog`.

---

## 8. Responsive Design Implementation

- **Viewport & Cutouts:** `viewport-fit=cover` in [index.html](file:///e:/GitHub%20Projects/PathpailotAi/frontend/index.html) paired with Flutter `SafeArea(maintainBottomViewPadding: true)` and `setUseWideViewPort(true)`.
- **Overflow & Dark-Mode Contrast:** Global `overflow-x: clip` ([index.css](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/index.css)), portaled viewport-centered modals with body scroll lock ([modal.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/ui/modal.tsx)), mobile-anchored header dropdowns ([Menus.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/shared/Menus.tsx)), portaled mobile drawer ([Sidebar.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/shared/Sidebar.tsx)), and dark-mode background/text contrast fixes across all pages.
- **Standardized Tokens:** `12px` compact `<360px` / `16px` mobile / `20–24px` desktop spacing ([AppShell.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/shared/AppShell.tsx), [card.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/ui/card.tsx)), `44px` mobile form controls (`text-base sm:text-sm` preventing auto-zoom in [input.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/ui/input.tsx), [select.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/ui/select.tsx), [SearchBar.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/components/shared/SearchBar.tsx)).
- **Mobile Cards for Wide Tables:** Stacked `md:hidden` card views alongside `hidden md:block` desktop tables in [SkillGapsPage.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/pages/SkillGapsPage.tsx), [TpoDashboardPage.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/pages/TpoDashboardPage.tsx), and [AdminDashboardPage.tsx](file:///e:/GitHub%20Projects/PathpailotAi/frontend/src/pages/AdminDashboardPage.tsx).

---

## 9. Installation, Running & APK Generation Instructions

### Run Website
- **Live Production:** `https://pathpilotai-v1.vercel.app` (API: `https://backend-api-production-f20d33c4.up.railway.app`)
- **Local:** `docker compose up --build` (or `uvicorn app.main:app --reload` in `backend/` and `npm run dev` in `frontend/`).

### Run Android App & Build Release APK
Prerequisites: Flutter `>= 3.24` (`3.50.3` at `C:\src\flutter`), Android SDK Platform `36`, NDK `28.2.13676358`, JDK `21+` (`flutter config --jdk-dir="C:\Program Files\Java\jdk-23"`).

```powershell
cd mobile
flutter pub get
flutter analyze
flutter test
flutter run
flutter build apk --release
```

Generated APK: `mobile/build/app/outputs/flutter-apk/app-release.apk` (`49,374,871` bytes). Install to connected device/emulator:

```powershell
adb install -r mobile/build/app/outputs/flutter-apk/app-release.apk
```

---

## 10. Important Code Explanations for College Demo & Viva

1. **Why did internal links or modals behave poorly before the upgrade, and how were they fixed?**
   - *External redirects:* `onNavigationRequest` originally checked non-main-frame requests and internal `target="_blank"` links (`Share Portfolio`) were not routed in-app. Filtering `!request.isMainFrame`, expanding `AppConfig.shouldKeepInApp`, and intercepting `target="_blank"` + `window.open()` in `_bridgeScript` keeps all app routes inside WebView.
   - *Modal scroll offset:* `<main className="animate-fade-in-up">` kept an active CSS `transform`, trapping `fixed` modals inside `<main>`. Portaling `Modal` onto `document.body`, clearing terminal `transform: none` on `fadeInUp`, locking body scroll, and intercepting Android Back with `Escape` fixes modal centering across all screens.
2. **How are authentication cookies persisted without a duplicate database?**
   - `AndroidWebViewCookieManager` enables third-party cookies for `SameSite=None; Secure` refresh cookies issued by Railway FastAPI, while `WebView` communicates directly with the shared PostgreSQL 16 database via `/api/v1/*`.
3. **Why convert wide tables (`SkillGapsPage`, `TpoDashboardPage`, `AdminDashboardPage`) into mobile cards?**
   - Displaying 6–7 columns inside a `320px–390px` viewport forces horizontal scrolling to reach action buttons (`Verify Skill`, `Publish`, `Approve`). Using `md:hidden` stacked cards on phones and `hidden md:block` `<Table>` on tablets/desktops keeps both mobile usability and desktop productivity intact.

---

## 11. Testing & Verification Results

| Check | Scope / Command | Observed Result |
|---|---|---|
| **Frontend Lint, Typecheck & Build** | `npm run lint`, `npm run typecheck`, `npm run build` | **Passed** (`0` errors) |
| **Live Production Deployment** | `vercel --prod --yes` (`pathpilotai-v1.vercel.app`) | **Passed** (`readyState: READY`) |
| **Live Railway Backend Health & Auth** | `/api/v1/health`, `/careers`, `/jobs` (unauth), `/auth/oauth/providers` | **Passed** (`200 ok`, `200`, `401` auth enforced, `200`) |
| **Multi-Screen Responsive Matrix** | Playwright across `320`, `360`, `375`, `390`, `412`, `480px`, landscape (`640x360`), keyboard (`390x420`), `135%` font scale (`198` checks across `22` routes) | **Passed** (`PHASE4_PAGE_ERRORS: 0`, `PHASE4_EMPTY_PAGES: 0`, `PHASE4_FINDINGS_COUNT: 0`) |
| **Flutter Static Analysis & Tests** | `flutter analyze` & `flutter test` (`AppConfig`, `resolveDeepLink`, `SplashScreen` & `OfflineScreen` across `320–480px`, landscape, DPR `1.0–3.0`, keyboard insets, `2.0x` font scale) | **Passed** (`No issues found!`, `+3: All tests passed!`) |
| **Release APK Build** | `flutter build apk --release` | **Passed** (`49,374,871` bytes / `47.1 MB`) |
| **OAuth Mobile Handoff Verification** | Live Playwright checks on `/auth/oauth/mobile-handoff` & `/auth/oauth/callback` | **Passed** (`INVALID_HANDOFF_REJECTED: true`, `INTERCEPTED_GOOGLE_URL: true`, `pathpilot://auth/oauth/callback?...` return link generated without consuming code in browser) |
| **Emulator Install & Launch** | `Pixel_3a_API_36_extension_level_17_x86_64` (`adb install -r` + launch `com.pathpilot.ai/.MainActivity`) | **Passed** (`Success`, updated Landing UI rendered, `0` `AndroidRuntime` crashes) |

---

## 12. Known Limitations

1. **Google OAuth Custom Tab Sheet:** Google enforces RFC 8252 (`disallowed_useragent`) against embedded WebViews, so Google sign-in presents an in-app **Chrome Custom Tab** sheet (`LaunchMode.inAppBrowserView`) and automatically returns to the APK via `pathpilot://auth/oauth/callback?...` to complete sign-in inside the WebView (if a particular Android browser blocks automatic custom-scheme jumps without a gesture, a single **Open PathPilot AI App** tap returns immediately). Note: `android:autoVerify` for HTTPS App Links also requires hosting `/.well-known/assetlinks.json` matching your release keystore SHA-256 on Vercel.
2. **Release Signing Key:** `mobile/android/app/build.gradle` uses `signingConfigs.debug` so the release APK installs easily for college demonstrations; configure a production `.jks` keystore before Play Store distribution.
3. **Interactive Auth Testing Scope:** Authenticated Playwright tests used intercepted API responses, and the headless emulator showed a cold-boot `"System UI isn't responding"` software-rendering overlay during deep-link capture; verify full interactive sign-in, file upload, and camera permissions directly on a physical Android phone.

---

## 13. Complete List of Modified & Created Files

- **Backend / Database Modified:** **None** (`backend/`, Alembic migrations, `docker-compose.yml`, and prior `docs/*` preserved untouched).
- **Frontend Files Updated (`frontend/`):**
  - Core & Layout: `index.html`, `src/index.css`, `tailwind.config.ts`
  - UI Primitives: `button.tsx`, `card.tsx`, `checkbox.tsx`, `input.tsx`, `modal.tsx`, `select.tsx`, `table.tsx`, `tabs.tsx`, `textarea.tsx`
  - Shared Components: `AppShell.tsx`, `Charts.tsx`, `DemoBanner.tsx`, `Header.tsx`, `Menus.tsx`, `MobileBottomNav.tsx`, `NotificationPreferencesCard.tsx`, `OAuthButtons.tsx`, `PublicNav.tsx`, `RouteGuards.tsx`, `SearchBar.tsx`, `Sidebar.tsx`, `States.tsx`, `AdminTpoOpportunitiesCard.tsx`, `ResumeAutofillModal.tsx`, `SkillVerificationModal.tsx`, `TpoOpportunityManageModal.tsx`, `TpoOpportunityModal.tsx`
  - Pages: `AdminDashboardPage.tsx`, `AssessmentPage.tsx`, `AssistantPage.tsx`, `CareersPage.tsx`, `InterviewPrepPage.tsx`, `JobsPage.tsx`, `LandingPage.tsx`, `LoginPage.tsx`, `OAuthCallbackPage.tsx`, `OAuthMobileHandoffPage.tsx`, `PortfolioPage.tsx`, `ProfilePage.tsx`, `ProjectsPage.tsx`, `RegisterPage.tsx`, `ResetPasswordPage.tsx`, `RoadmapPage.tsx`, `SettingsPage.tsx`, `SkillGapsPage.tsx`, `StudentDashboardPage.tsx`, `TpoDashboardPage.tsx`, `TpoLoginPage.tsx`, `TpoRegisterPage.tsx`, `VerifyEmailPage.tsx`
  - Shared Helpers: `src/lib/mobileOAuth.ts`, `src/lib/scrollLock.ts`
- **New Documentation:** `docs/android-mobile-app.md`
- **New Android Application (`mobile/`):**
  - `pubspec.yaml`, `analysis_options.yaml`, `.gitignore`, `README.md`
  - `lib/main.dart`, `lib/config/app_config.dart`, `lib/screens/splash_screen.dart`, `lib/screens/offline_screen.dart`, `lib/screens/webview_shell_screen.dart`
  - `test/widget_test.dart`
  - `assets/icon/app_icon.png`
  - `android/` (`build.gradle`, `settings.gradle`, `gradle.properties`, `gradle/wrapper/gradle-wrapper.properties`, `app/build.gradle`, `app/src/main/AndroidManifest.xml`, `app/src/main/kotlin/com/pathpilot/ai/MainActivity.kt`, `res/**`)
  - `build/app/outputs/flutter-apk/app-release.apk` (`47.1 MB`)
