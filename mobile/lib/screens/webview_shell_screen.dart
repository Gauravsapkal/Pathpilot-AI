import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';

import '../config/app_config.dart';
import 'offline_screen.dart';

class WebViewShellScreen extends StatefulWidget {
  const WebViewShellScreen({super.key});

  @override
  State<WebViewShellScreen> createState() => _WebViewShellScreenState();
}

class _WebViewShellScreenState extends State<WebViewShellScreen> {
  static const MethodChannel _deepLinkChannel = MethodChannel(
    'com.pathpilot.ai/deeplink',
  );

  late final WebViewController _controller;
  StreamSubscription<List<ConnectivityResult>>? _connectivitySub;

  int _loadingProgress = 0;
  bool _initialLoadComplete = false;
  bool _isOffline = false;
  bool _isRefreshing = false;
  double _pullProgress = 0.0;
  String? _mainFrameError;
  DateTime? _lastBackPressed;

  static const String _bridgeScript = r'''
(function() {
  if (window.__pathPilotNativeWired) return;
  window.__pathPilotNativeWired = true;
  window.__ppBlobStore = window.__ppBlobStore || {};

  // Retain blob references briefly so immediate URL.revokeObjectURL() after click works
  if (window.URL && typeof URL.createObjectURL === 'function') {
    var origCreate = URL.createObjectURL.bind(URL);
    var origRevoke = typeof URL.revokeObjectURL === 'function' ? URL.revokeObjectURL.bind(URL) : null;
    URL.createObjectURL = function(obj) {
      var u = origCreate(obj);
      if (obj instanceof Blob) {
        window.__ppBlobStore[u] = obj;
      }
      return u;
    };
    if (origRevoke) {
      URL.revokeObjectURL = function(u) {
        setTimeout(function() {
          delete window.__ppBlobStore[u];
          try { origRevoke(u); } catch (_) {}
        }, 5000);
      };
    }
  }

  function dispatchNativeDownload(href, fileName) {
    if (!href || (!href.startsWith('blob:') && !href.startsWith('data:'))) return false;
    var sendDataUrl = function(dataUrl) {
      if (window.PathPilotNativeBridge) {
        window.PathPilotNativeBridge.postMessage(JSON.stringify({
          type: 'download',
          filename: fileName || 'pathpilot-export.txt',
          dataUrl: dataUrl
        }));
      }
    };
    var storedBlob = window.__ppBlobStore ? window.__ppBlobStore[href] : null;
    if (storedBlob) {
      var reader = new FileReader();
      reader.onloadend = function() { sendDataUrl(reader.result); };
      reader.readAsDataURL(storedBlob);
      return true;
    }
    if (href.startsWith('data:')) {
      sendDataUrl(href);
      return true;
    }
    fetch(href)
      .then(function(r) { return r.blob(); })
      .then(function(blob) {
        var reader = new FileReader();
        reader.onloadend = function() { sendDataUrl(reader.result); };
        reader.readAsDataURL(blob);
      })
      .catch(function() {});
    return true;
  }

  // Intercept detached <a download>.click() calls (e.g., Resume Builder Markdown export)
  if (window.HTMLAnchorElement && HTMLAnchorElement.prototype) {
    var origAnchorClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function() {
      var dl = this.getAttribute ? this.getAttribute('download') : null;
      if ((dl !== null || (this.href && this.href.startsWith('blob:'))) &&
          dispatchNativeDownload(this.href, dl || 'pathpilot-export.txt')) {
        return;
      }
      return origAnchorClick.apply(this, arguments);
    };
  }

  // Intercept attached <a download> DOM clicks (e.g., TPO CSV applicants export)
  document.addEventListener('click', function(ev) {
    var link = ev.target && ev.target.closest ? ev.target.closest('a[download]') : null;
    if (!link || !link.href) return;
    if (dispatchNativeDownload(link.href, link.getAttribute('download'))) {
      ev.preventDefault();
    }
  }, true);

  // Handle target="_blank" and window.open() so internal SPA routes stay in-app
  // while genuinely external URLs open in the device browser cleanly.
  function handleBlankOrOpen(rawUrl) {
    if (!rawUrl) return false;
    try {
      var resolved = new URL(rawUrl, window.location.href);
      var h = (resolved.hostname || '').toLowerCase();
      var sameHost = resolved.origin === window.location.origin ||
        h === 'pathpilotai-v1.vercel.app' ||
        h === 'www.pathpilotai-v1.vercel.app' ||
        h === 'backend-api-production-f20d33c4.up.railway.app' ||
        (h.endsWith('.vercel.app') && (h.indexOf('pathpilot') !== -1 || h.indexOf('frontend') !== -1 || h.indexOf('dyp10') !== -1));
      if (sameHost) {
        window.location.assign(resolved.href);
        return true;
      }
      if (window.PathPilotNativeBridge) {
        window.PathPilotNativeBridge.postMessage(JSON.stringify({
          type: 'open_external',
          url: resolved.href
        }));
        return true;
      }
    } catch (_) {}
    return false;
  }

  document.addEventListener('click', function(ev) {
    var link = ev.target && ev.target.closest ? ev.target.closest('a[target]') : null;
    if (!link || !link.href) return;
    var tgt = (link.getAttribute('target') || '').toLowerCase();
    if (tgt && tgt !== '_self' && tgt !== '_top' && tgt !== '_parent') {
      if (link.hasAttribute('download') || link.href.startsWith('blob:') || link.href.startsWith('data:')) {
        return;
      }
      if (handleBlankOrOpen(link.href)) {
        ev.preventDefault();
      }
    }
  }, true);

  window.open = function(url) {
    handleBlankOrOpen(url);
    return null;
  };

  // Intercept window.print() (e.g., Resume Builder Print / Save PDF)
  window.print = function() {
    var sheet = document.getElementById('printable-resume-sheet');
    var text = sheet ? sheet.innerText : document.body.innerText;
    if (window.PathPilotNativeBridge) {
      window.PathPilotNativeBridge.postMessage(JSON.stringify({
        type: 'print_resume',
        filename: 'pathpilot-resume.txt',
        text: text || ''
      }));
    }
  };

  // Native-feel pull-to-refresh only when page is scrolled to top and not inside overlays/scroll areas
  var pullStartY = null;
  var pullTriggered = false;
  document.addEventListener('touchstart', function(ev) {
    if (ev.touches.length !== 1) return;
    if (window.scrollY > 1) { pullStartY = null; return; }
    var el = ev.target;
    if (el && el.closest && el.closest('[role="dialog"], [role="menu"], .sidebar-scroll, aside, input, textarea, select, [contenteditable="true"]')) {
      pullStartY = null;
      return;
    }
    pullStartY = ev.touches[0].clientY;
    pullTriggered = false;
  }, { passive: true });

  document.addEventListener('touchmove', function(ev) {
    if (pullStartY === null || ev.touches.length !== 1) return;
    if (window.scrollY > 1) {
      pullStartY = null;
      if (window.PathPilotNativeBridge) {
        window.PathPilotNativeBridge.postMessage(JSON.stringify({ type: 'pull_state', progress: 0 }));
      }
      return;
    }
    var dy = ev.touches[0].clientY - pullStartY;
    if (dy > 18) {
      var progress = Math.min(1, (dy - 18) / 90);
      pullTriggered = progress >= 1;
      if (window.PathPilotNativeBridge) {
        window.PathPilotNativeBridge.postMessage(JSON.stringify({ type: 'pull_state', progress: progress }));
      }
    }
  }, { passive: true });

  document.addEventListener('touchend', function() {
    if (pullStartY === null) return;
    var shouldRefresh = pullTriggered;
    pullStartY = null;
    pullTriggered = false;
    if (window.PathPilotNativeBridge) {
      window.PathPilotNativeBridge.postMessage(JSON.stringify({
        type: shouldRefresh ? 'pull_refresh' : 'pull_state',
        progress: 0
      }));
    }
  }, { passive: true });
})();
''';

  @override
  void initState() {
    super.initState();
    _initController();
    _listenConnectivity();
    _initDeepLinks();
  }

  Future<void> _initDeepLinks() async {
    _deepLinkChannel.setMethodCallHandler((MethodCall call) async {
      if (call.method == 'onDeepLink') {
        final raw = call.arguments as String?;
        final resolved = AppConfig.resolveDeepLink(raw);
        if (resolved != null && mounted) {
          await _controller.loadRequest(resolved);
        }
      }
    });
    try {
      final initial = await _deepLinkChannel.invokeMethod<String>('getInitialLink');
      final resolved = AppConfig.resolveDeepLink(initial);
      if (mounted) {
        await _controller.loadRequest(resolved ?? Uri.parse(AppConfig.webAppUrl));
      }
    } catch (_) {
      if (mounted) {
        await _controller.loadRequest(Uri.parse(AppConfig.webAppUrl));
      }
    }
  }

  void _initController() {
    final controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..enableZoom(false)
      ..setBackgroundColor(const Color(0xFF091020))
      ..setOnJavaScriptAlertDialog((JavaScriptAlertDialogRequest request) async {
        if (!mounted) return;
        await showDialog<void>(
          context: context,
          builder: (ctx) => AlertDialog(
            title: const Text(AppConfig.appName),
            content: Text(request.message),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(),
                child: const Text('OK'),
              ),
            ],
          ),
        );
      })
      ..setOnJavaScriptConfirmDialog((JavaScriptConfirmDialogRequest request) async {
        if (!mounted) return false;
        final confirmed = await showDialog<bool>(
          context: context,
          builder: (ctx) => AlertDialog(
            title: const Text(AppConfig.appName),
            content: Text(request.message),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(false),
                child: const Text('Cancel'),
              ),
              FilledButton(
                onPressed: () => Navigator.of(ctx).pop(true),
                child: const Text('Confirm'),
              ),
            ],
          ),
        );
        return confirmed ?? false;
      })
      ..addJavaScriptChannel(
        'PathPilotNativeBridge',
        onMessageReceived: (JavaScriptMessage message) {
          unawaited(_handleBridgeMessage(message.message));
        },
      )
      ..setNavigationDelegate(
        NavigationDelegate(
          onProgress: (int progress) {
            if (!mounted) return;
            setState(() {
              _loadingProgress = progress;
              if (progress >= 100) {
                _initialLoadComplete = true;
              }
            });
          },
          onPageStarted: (String _) {
            if (!mounted) return;
            setState(() {
              _mainFrameError = null;
            });
          },
          onPageFinished: (String _) async {
            if (mounted) {
              setState(() {
                _initialLoadComplete = true;
                _loadingProgress = 100;
                _isRefreshing = false;
                _pullProgress = 0.0;
              });
            }
            try {
              await _controller.runJavaScript(_bridgeScript);
            } catch (_) {
              // Ignore script injection errors on external OAuth pages
            }
          },
          onWebResourceError: (WebResourceError error) {
            if (error.isForMainFrame == true && mounted) {
              setState(() {
                _mainFrameError = error.description.isNotEmpty
                    ? error.description
                    : 'Failed to load ${AppConfig.appName}.';
              });
            }
          },
          onNavigationRequest: (NavigationRequest request) {
            final uri = Uri.tryParse(request.url);
            if (uri == null) return NavigationDecision.prevent;

            // Allow non-main-frame subresources/iframes inside the WebView
            // so background frames never trigger an external browser launch.
            if (!request.isMainFrame) {
              return NavigationDecision.navigate;
            }

            // Always hand tel:/mailto: and external links/Google OAuth to OS browser
            if (uri.scheme == 'mailto' || uri.scheme == 'tel') {
              unawaited(_launchExternal(uri));
              return NavigationDecision.prevent;
            }
            if (!uri.isScheme('http') && !uri.isScheme('https')) {
              return NavigationDecision.prevent;
            }
            if (AppConfig.externalBrowserHosts.contains(uri.host.toLowerCase())) {
              unawaited(_launchGoogleOAuth(uri));
              return NavigationDecision.prevent;
            }
            if (AppConfig.shouldKeepInApp(uri)) {
              return NavigationDecision.navigate;
            }

            // External job application URLs, GitHub repos, and third-party resources open externally
            unawaited(_launchExternal(uri));
            return NavigationDecision.prevent;
          },
        ),
      );

    final platformController = controller.platform;
    if (platformController is AndroidWebViewController) {
      AndroidWebViewController.enableDebugging(kDebugMode);
      platformController.setMediaPlaybackRequiresUserGesture(false);
      platformController.setUseWideViewPort(true);
      platformController.setOverScrollMode(WebViewOverScrollMode.never);
      platformController.setOnShowFileSelector(_handleAndroidFileChooser);
      final cookieManager = WebViewCookieManager().platform;
      if (cookieManager is AndroidWebViewCookieManager) {
        cookieManager.setAcceptThirdPartyCookies(platformController, true);
      }
    }

    _controller = controller;
  }

  void _listenConnectivity() {
    _connectivitySub = Connectivity().onConnectivityChanged.listen((results) {
      final offline =
          results.isEmpty || results.every((r) => r == ConnectivityResult.none);
      if (!mounted) return;
      final wasOffline = _isOffline;
      setState(() {
        _isOffline = offline;
      });
      if (wasOffline && !offline && _mainFrameError != null) {
        _retryLoad();
      }
    });
  }

  Future<List<String>> _handleAndroidFileChooser(FileSelectorParams params) async {
    final acceptsImages = params.acceptTypes.any(
      (t) => t.toLowerCase().contains('image') || t.toLowerCase().contains('.png') || t.toLowerCase().contains('.jpg'),
    );
    final acceptsDocs = params.acceptTypes.any(
      (t) => t.toLowerCase().contains('pdf') || t.toLowerCase().contains('word') || t.toLowerCase().contains('.doc'),
    );

    try {
      if (acceptsImages && !acceptsDocs && mounted) {
        final choice = await _pickImageSourceSheet();
        if (choice == 'camera') {
          final photo = await ImagePicker().pickImage(source: ImageSource.camera);
          if (photo != null) return [Uri.file(photo.path).toString()];
          return [];
        }
        if (choice == 'gallery') {
          final img = await ImagePicker().pickImage(source: ImageSource.gallery);
          if (img != null) return [Uri.file(img.path).toString()];
          return [];
        }
        if (choice == null) return [];
      }

      if (params.mode == FileSelectorMode.openMultiple) {
        final files = await FilePicker.pickFiles(
          type: acceptsDocs ? FileType.custom : FileType.any,
          allowedExtensions: acceptsDocs ? ['pdf', 'docx', 'doc'] : null,
        );
        return files
            .map((f) => f.path)
            .whereType<String>()
            .map((p) => Uri.file(p).toString())
            .toList();
      }

      final file = await FilePicker.pickFile(
        type: acceptsDocs ? FileType.custom : FileType.any,
        allowedExtensions: acceptsDocs ? ['pdf', 'docx', 'doc'] : null,
      );
      final filePath = file?.path;
      if (filePath == null) return [];
      return [Uri.file(filePath).toString()];
    } catch (_) {
      return [];
    }
  }

  Future<String?> _pickImageSourceSheet() {
    return showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      useSafeArea: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.photo_camera_outlined),
              title: const Text('Take Photo with Camera'),
              onTap: () => Navigator.of(ctx).pop('camera'),
            ),
            ListTile(
              leading: const Icon(Icons.photo_library_outlined),
              title: const Text('Choose from Gallery'),
              onTap: () => Navigator.of(ctx).pop('gallery'),
            ),
            ListTile(
              leading: const Icon(Icons.insert_drive_file_outlined),
              title: const Text('Browse Files (PDF / DOCX)'),
              onTap: () => Navigator.of(ctx).pop('file'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _handleBridgeMessage(String raw) async {
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      final type = decoded['type'] as String?;
      if (type == 'pull_state') {
        final rawProg = (decoded['progress'] as num?)?.toDouble() ?? 0.0;
        if (mounted) {
          setState(() {
            _pullProgress = rawProg.clamp(0.0, 1.0);
          });
        }
        return;
      }

      if (type == 'pull_refresh') {
        if (mounted) {
          setState(() {
            _pullProgress = 0.0;
            _isRefreshing = true;
          });
        }
        await _controller.reload();
        return;
      }

      if (type == 'open_external') {
        final rawUrl = decoded['url'] as String?;
        final uri = rawUrl != null ? Uri.tryParse(rawUrl) : null;
        if (uri == null) return;
        if (AppConfig.externalBrowserHosts.contains(uri.host.toLowerCase())) {
          await _launchGoogleOAuth(uri);
        } else if (AppConfig.shouldKeepInApp(uri)) {
          await _controller.loadRequest(uri);
        } else {
          await _launchExternal(uri);
        }
        return;
      }

      final dir = await getTemporaryDirectory();
      final rawName = (decoded['filename'] as String? ?? 'pathpilot-export.txt')
          .replaceAll(RegExp(r'[^A-Za-z0-9._-]'), '_');
      final outFile = File('${dir.path}/$rawName');

      if (type == 'download') {
        final dataUrl = decoded['dataUrl'] as String? ?? '';
        final commaIdx = dataUrl.indexOf(',');
        if (commaIdx == -1) return;
        final bytes = base64Decode(dataUrl.substring(commaIdx + 1));
        await outFile.writeAsBytes(bytes);
        await SharePlus.instance.share(
          ShareParams(
            files: [XFile(outFile.path)],
            text: 'PathPilot AI Export',
          ),
        );
      } else if (type == 'print_resume') {
        final text = decoded['text'] as String? ?? '';
        if (text.trim().isEmpty) return;
        await outFile.writeAsString(text);
        await SharePlus.instance.share(
          ShareParams(
            files: [XFile(outFile.path)],
            text: 'PathPilot AI Resume',
          ),
        );
      }
    } catch (_) {
      // Ignore bridge errors cleanly
    }
  }

  Future<void> _launchGoogleOAuth(Uri authorizeUri) async {
    final handoffUri = AppConfig.buildGoogleOAuthHandoffUri(authorizeUri);
    final supportsCustomTab =
        await supportsLaunchMode(LaunchMode.inAppBrowserView);
    final mode = supportsCustomTab
        ? LaunchMode.inAppBrowserView
        : LaunchMode.externalApplication;
    final launched = await launchUrl(
      handoffUri,
      mode: mode,
      browserConfiguration: const BrowserConfiguration(showTitle: true),
    );
    if (!launched && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Could not open Google sign-in. Please ensure a browser is installed or use Email / GitHub.',
          ),
        ),
      );
    }
  }

  Future<void> _launchExternal(Uri uri) async {
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
  }

  void _retryLoad() {
    setState(() {
      _mainFrameError = null;
      _loadingProgress = 0;
    });
    _controller.reload();
  }

  Future<void> _handleBackNavigation() async {
    try {
      final closedOverlay = await _controller.runJavaScriptReturningResult('''
        (function() {
          var overlay = document.querySelector('[role="dialog"], [role="menu"]');
          if (!overlay) return false;
          window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
          return true;
        })()
      ''');
      if (closedOverlay == true || closedOverlay.toString() == 'true') {
        return;
      }
    } catch (_) {
      // Ignore JS evaluation errors on external/loading pages
    }

    if (await _controller.canGoBack()) {
      await _controller.goBack();
      return;
    }
    final now = DateTime.now();
    if (_lastBackPressed == null ||
        now.difference(_lastBackPressed!) > const Duration(seconds: 2)) {
      _lastBackPressed = now;
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            duration: Duration(seconds: 2),
            content: Text('Press back again to exit PathPilot AI'),
          ),
        );
      }
      return;
    }
    await SystemNavigator.pop();
  }

  @override
  void dispose() {
    _connectivitySub?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_isOffline || _mainFrameError != null) {
      return OfflineScreen(
        errorMessage: _isOffline
            ? 'Internet connection lost. Reconnect to continue using ${AppConfig.appName}.'
            : _mainFrameError,
        onRetry: _retryLoad,
      );
    }

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          unawaited(_handleBackNavigation());
        }
      },
      child: Scaffold(
        resizeToAvoidBottomInset: true,
        body: SafeArea(
          maintainBottomViewPadding: true,
          child: Stack(
            children: [
              WebViewWidget(controller: _controller),
              if (_pullProgress > 0.08 || _isRefreshing)
                Positioned(
                  top: 14,
                  left: 0,
                  right: 0,
                  child: Center(
                    child: Material(
                      elevation: 4,
                      color: const Color(0xFF0F1A33),
                      shape: const CircleBorder(),
                      child: Padding(
                        padding: const EdgeInsets.all(8),
                        child: SizedBox(
                          width: 22,
                          height: 22,
                          child: CircularProgressIndicator(
                            value: _isRefreshing ? null : _pullProgress,
                            strokeWidth: 2.5,
                            valueColor: const AlwaysStoppedAnimation<Color>(Color(0xFF06B6D4)),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              if (_loadingProgress < 100)
                Positioned(
                  top: 0,
                  left: 0,
                  right: 0,
                  child: LinearProgressIndicator(
                    value: _loadingProgress > 0 ? _loadingProgress / 100.0 : null,
                    minHeight: 3,
                    backgroundColor: Colors.transparent,
                    valueColor: const AlwaysStoppedAnimation<Color>(Color(0xFF06B6D4)),
                  ),
                ),
              if (!_initialLoadComplete)
                const Positioned.fill(
                  child: ColoredBox(
                    color: Color(0xFF091020),
                    child: Center(
                      child: CircularProgressIndicator(
                        valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF06B6D4)),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
