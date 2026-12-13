import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/network/api_client.dart';
import '../core/storage/token_storage.dart';
import '../models/auth_models.dart';
import '../repositories/auth_repository.dart';
import '../repositories/customer_repository.dart';
import '../repositories/notification_repository.dart';
import '../repositories/provider_repository.dart';

final tokenStorageProvider = Provider<TokenStorage>((ref) => const TokenStorage());

final themeModeProvider = StateProvider<ThemeMode>((ref) => ThemeMode.system);

final authStateProvider = StateNotifierProvider<AuthNotifier, AsyncValue<UserModel?>>((ref) {
  final storage = ref.watch(tokenStorageProvider);
  final client = ApiClient(
    tokenStorage: storage,
    onSessionExpired: () => ref.read(authStateProvider.notifier).forceSignedOut(),
  );
  return AuthNotifier(AuthRepository(client));
});

final apiClientProvider = Provider<ApiClient>((ref) {
  final storage = ref.watch(tokenStorageProvider);
  return ApiClient(
    tokenStorage: storage,
    onSessionExpired: () => ref.read(authStateProvider.notifier).forceSignedOut(),
  );
});

final customerRepositoryProvider = Provider<CustomerRepository>(
  (ref) => CustomerRepository(ref.watch(apiClientProvider)),
);

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => AuthRepository(ref.watch(apiClientProvider)),
);

final providerRepositoryProvider = Provider<ProviderRepository>(
  (ref) => ProviderRepository(ref.watch(apiClientProvider)),
);

final notificationRepositoryProvider = Provider<NotificationRepository>(
  (ref) => NotificationRepository(ref.watch(apiClientProvider)),
);

class AuthNotifier extends StateNotifier<AsyncValue<UserModel?>> {
  final AuthRepository _repo;

  AuthNotifier(this._repo) : super(const AsyncValue.loading()) {
    restore();
  }

  Future<void> restore() async {
    state = const AsyncValue.loading();
    final user = await _repo.restoreSession();
    state = AsyncValue.data(user);
  }

  Future<UserModel> login(String email, String password) async {
    final user = await _repo.login(email: email, password: password);
    state = AsyncValue.data(user);
    return user;
  }

  Future<UserModel> register({
    required String name,
    required String email,
    required String phone,
    required String password,
    required String role,
  }) async {
    final user = await _repo.register(
      name: name,
      email: email,
      phone: phone,
      password: password,
      role: role,
    );
    state = AsyncValue.data(user);
    return user;
  }

  Future<void> logout() async {
    await _repo.logout();
    state = const AsyncValue.data(null);
  }

  void forceSignedOut() {
    state = const AsyncValue.data(null);
  }
}
