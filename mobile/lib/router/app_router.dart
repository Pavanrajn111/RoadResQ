import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../providers/app_providers.dart';
import '../screens/login_screen.dart';
import '../screens/onboarding_screen.dart';
import '../screens/register_screen.dart';
import '../screens/role_home_placeholder.dart';
import '../screens/splash_screen.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final authState = ref.watch(authStateProvider);

  return GoRouter(
    initialLocation: '/splash',
    redirect: (context, state) {
      final loc = state.matchedLocation;
      if (authState.isLoading) {
        return loc == '/splash' ? null : '/splash';
      }
      final user = authState.valueOrNull;
      final isPublic = loc == '/onboarding' || loc == '/login' || loc == '/register';
      if (user == null) {
        if (loc == '/splash') return '/onboarding';
        return isPublic ? null : '/onboarding';
      }
      if (loc == '/splash' || isPublic) {
        return '/home';
      }
      return null;
    },
    routes: [
      GoRoute(path: '/splash', builder: (_, __) => const SplashScreen()),
      GoRoute(path: '/onboarding', builder: (_, __) => const OnboardingScreen()),
      GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, __) => const RegisterScreen()),
      GoRoute(
        path: '/home',
        builder: (_, __) {
          final user = ref.read(authStateProvider).valueOrNull!;
          return RoleHomePlaceholder(user: user);
        },
      ),
    ],
  );
});
