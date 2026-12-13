import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../providers/app_providers.dart';
import '../screens/customer/breakdown_wizard_screen.dart';
import '../screens/customer/customer_shell_screen.dart';
import '../screens/customer/request_detail_screen.dart';
import '../screens/customer/vehicle_list_screen.dart';
import '../screens/forgot_password_screen.dart';
import '../screens/login_screen.dart';
import '../screens/notifications_screen.dart';
import '../screens/onboarding_screen.dart';
import '../screens/profile_screen.dart';
import '../screens/provider/provider_requests_screen.dart';
import '../screens/provider/provider_services_areas_screen.dart';
import '../screens/provider/provider_shell_screen.dart';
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
      final isPublic = loc == '/onboarding' || loc == '/login' || loc == '/register' || loc == '/forgot-password';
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
      GoRoute(path: '/forgot-password', builder: (_, __) => const ForgotPasswordScreen()),
      GoRoute(
        path: '/home',
        builder: (_, __) {
          final user = ref.read(authStateProvider).valueOrNull!;
          if (user.role == 'CUSTOMER') {
            return CustomerShellScreen(user: user);
          }
          if (user.role == 'PROVIDER') {
            return ProviderShellScreen(user: user);
          }
          return RoleHomePlaceholder(user: user);
        },
      ),
      GoRoute(path: '/customer/vehicles', builder: (_, __) => const VehicleListScreen()),
      GoRoute(path: '/customer/request/new', builder: (_, __) => const BreakdownWizardScreen()),
      GoRoute(
        path: '/customer/requests/:id',
        builder: (_, state) {
          final id = int.parse(state.pathParameters['id']!);
          return RequestDetailScreen(requestId: id);
        },
      ),
      GoRoute(path: '/provider/requests', builder: (_, __) => const ProviderRequestsScreen()),
      GoRoute(
        path: '/provider/requests/:id',
        builder: (_, state) => ProviderRequestsScreen(
          focusRequestId: int.parse(state.pathParameters['id']!),
        ),
      ),
      GoRoute(path: '/provider/services', builder: (_, __) => const ProviderServicesAreasScreen()),
      GoRoute(path: '/notifications', builder: (_, __) => const NotificationsScreen()),
      GoRoute(path: '/profile', builder: (_, __) => const ProfileScreen()),
    ],
  );
});
