import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../config/app_config.dart';
import 'offline_screen.dart';
import 'webview_shell_screen.dart';

class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key, this.autoNavigate = true});

  final bool autoNavigate;

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _animController;
  late final Animation<double> _fadeAnim;

  @override
  void initState() {
    super.initState();
    _animController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 650),
    );
    _fadeAnim = CurvedAnimation(
      parent: _animController,
      curve: Curves.easeOutCubic,
    );
    _animController.forward();
    if (widget.autoNavigate) {
      unawaited(_bootstrap());
    }
  }

  Future<void> _bootstrap() async {
    await Future<void>.delayed(const Duration(milliseconds: 950));
    final results = await Connectivity().checkConnectivity();
    final hasNetwork =
        results.isNotEmpty && !results.every((r) => r == ConnectivityResult.none);
    if (!mounted) return;

    if (!hasNetwork) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute<void>(
          builder: (_) => OfflineScreen(
            errorMessage: 'No active internet connection detected.',
            onRetry: () {
              Navigator.of(context).pushReplacement(
                MaterialPageRoute<void>(builder: (_) => const SplashScreen()),
              );
            },
          ),
        ),
      );
      return;
    }

    Navigator.of(context).pushReplacement(
      MaterialPageRoute<void>(builder: (_) => const WebViewShellScreen()),
    );
  }

  @override
  void dispose() {
    _animController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final screenSize = MediaQuery.sizeOf(context);
    final isCompactHeight = screenSize.height < 520;
    final horizontalPadding = screenSize.width < 360 ? 16.0 : 28.0;
    final badgeSize = isCompactHeight ? 64.0 : 84.0;

    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              Color(0xFF091020),
              Color(0xFF101D3B),
              Color(0xFF0B162C),
            ],
          ),
        ),
        child: SafeArea(
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              padding: EdgeInsets.symmetric(
                horizontal: horizontalPadding,
                vertical: isCompactHeight ? 16 : 24,
              ),
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  minHeight: (constraints.maxHeight - (isCompactHeight ? 32 : 48))
                      .clamp(0.0, double.infinity),
                ),
                child: Center(
                  child: FadeTransition(
                    opacity: _fadeAnim,
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 420),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            width: badgeSize,
                            height: badgeSize,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(isCompactHeight ? 18 : 24),
                              gradient: const LinearGradient(
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                                colors: [
                                  Color(0xFF2563EB),
                                  Color(0xFF4F46E5),
                                  Color(0xFF06B6D4),
                                ],
                              ),
                              boxShadow: const [
                                BoxShadow(
                                  color: Color(0x552563EB),
                                  blurRadius: 28,
                                  offset: Offset(0, 10),
                                ),
                              ],
                            ),
                            child: Icon(
                              Icons.auto_awesome_rounded,
                              size: isCompactHeight ? 32 : 42,
                              color: Colors.white,
                            ),
                          ),
                          SizedBox(height: isCompactHeight ? 14 : 24),
                          const FittedBox(
                            fit: BoxFit.scaleDown,
                            child: Text(
                              AppConfig.appName,
                              textAlign: TextAlign.center,
                              maxLines: 1,
                              style: TextStyle(
                                fontSize: 28,
                                fontWeight: FontWeight.w800,
                                letterSpacing: -0.5,
                                color: Colors.white,
                              ),
                            ),
                          ),
                          const SizedBox(height: 8),
                          const Text(
                            AppConfig.tagline,
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w500,
                              color: Color(0xFF94A3B8),
                            ),
                          ),
                          SizedBox(height: isCompactHeight ? 22 : 36),
                          const SizedBox(
                            width: 28,
                            height: 28,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.6,
                              valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF06B6D4)),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
