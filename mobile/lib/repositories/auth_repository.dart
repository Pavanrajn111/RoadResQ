import 'dart:convert';

import '../core/network/api_client.dart';
import '../models/auth_models.dart';

class AuthRepository {
  final ApiClient _client;

  const AuthRepository(this._client);

  Future<UserModel> login({required String email, required String password}) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/auth/login',
        data: {'email': email.trim(), 'password': password},
      );
      final auth = AuthResponseModel.fromJson(resp.data!);
      await _client.tokenStorage.saveTokens(
        accessToken: auth.accessToken,
        refreshToken: auth.refreshToken,
        userJson: jsonEncode(auth.user.toJson()),
      );
      return auth.user;
    });
  }

  Future<UserModel> register({
    required String name,
    required String email,
    required String phone,
    required String password,
    required String role,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/auth/register',
        data: {
          'name': name.trim(),
          'email': email.trim(),
          'phone': phone.trim(),
          'password': password,
          'role': role,
        },
      );
      final auth = AuthResponseModel.fromJson(resp.data!);
      await _client.tokenStorage.saveTokens(
        accessToken: auth.accessToken,
        refreshToken: auth.refreshToken,
        userJson: jsonEncode(auth.user.toJson()),
      );
      return auth.user;
    });
  }

  Future<UserModel?> restoreSession() async {
    final token = await _client.tokenStorage.getAccessToken();
    if (token == null || token.isEmpty) {
      return null;
    }

    Future<void> requestPasswordReset(String email) async {
      await _client.guard(() async {
        await _client.dio.post('/auth/forgot-password', data: {'email': email.trim()});
      });
    }

    Future<void> resetPassword({required String token, required String newPassword}) async {
      await _client.guard(() async {
        await _client.dio.post(
          '/auth/reset-password',
          data: {'token': token.trim(), 'new_password': newPassword},
        );
      });
    }

    Future<void> changePassword({
      required String currentPassword,
      required String newPassword,
    }) async {
      await _client.guard(() async {
        await _client.dio.post(
          '/auth/change-password',
          data: {'current_password': currentPassword, 'new_password': newPassword},
        );
      });
    }
    try {
      return await _client.guard(() async {
        final resp = await _client.dio.get<Map<String, dynamic>>('/auth/me');
        return UserModel.fromJson(resp.data!);
      });
    } catch (_) {
      await _client.tokenStorage.clearAll();
      return null;
    }
  }

  Future<void> logout() async {
    final refreshToken = await _client.tokenStorage.getRefreshToken();
    try {
      await _client.dio.post(
        '/auth/logout',
        data: refreshToken != null ? {'refresh_token': refreshToken} : null,
      );
    } catch (_) {
      // Clear local session regardless of network failure
    } finally {
      await _client.tokenStorage.clearAll();
    }
  }
}
