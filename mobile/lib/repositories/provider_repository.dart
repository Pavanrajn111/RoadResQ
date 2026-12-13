import 'package:dio/dio.dart';
import 'package:uuid/uuid.dart';

import '../core/network/api_client.dart';
import '../models/domain_models.dart';

class ProviderRepository {
  final ApiClient _client;
  static const _uuid = Uuid();

  const ProviderRepository(this._client);

  Future<Map<String, dynamic>?> getMyProfile() async {
    return _client.guard(() async {
      try {
        final resp = await _client.dio.get<Map<String, dynamic>>('/providers/me');
        return resp.data;
      } on DioException catch (e) {
        if (e.response?.statusCode == 404) return null;
        rethrow;
      }
    });
  }

  Future<Map<String, dynamic>> registerProfile({
    required String businessName,
    required String address,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/providers/register',
        data: {'business_name': businessName.trim(), 'address': address.trim()},
      );
      return resp.data!;
    });
  }

  Future<Map<String, dynamic>> setAvailability(String availabilityStatus) async {
    return _client.guard(() async {
      final resp = await _client.dio.put<Map<String, dynamic>>(
        '/providers/me/availability',
        data: {'availability_status': availabilityStatus},
      );
      return resp.data!;
    });
  }

  Future<List<Map<String, dynamic>>> listMyServices() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/providers/me/services');
      return (resp.data?['items'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();
    });
  }

  Future<void> addService({
    required int categoryId,
    required int minPaise,
    required int maxPaise,
  }) async {
    await _client.guard(() async {
      await _client.dio.post(
        '/providers/me/services',
        data: {
          'category_id': categoryId,
          'indicative_min_price': minPaise,
          'indicative_max_price': maxPaise,
        },
      );
    });
  }

  Future<void> deleteService(int serviceId) async {
    await _client.guard(() => _client.dio.delete('/providers/me/services/$serviceId'));
  }

  Future<List<Map<String, dynamic>>> listMyAreas() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/providers/me/areas');
      return (resp.data?['items'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();
    });
  }

  Future<void> addArea({required String pinCode, required String locality}) async {
    await _client.guard(() async {
      await _client.dio.post(
        '/providers/me/areas',
        data: {'pin_code': pinCode.trim(), 'locality': locality.trim()},
      );
    });
  }

  Future<void> deleteArea(int areaId) async {
    await _client.guard(() => _client.dio.delete('/providers/me/areas/$areaId'));
  }

  Future<List<Map<String, dynamic>>> listMyDocuments() async {
    return _client.guard(() async {
      final response = await _client.dio.get<Map<String, dynamic>>('/providers/me/documents');
      return (response.data?['items'] as List<dynamic>? ?? []).cast<Map<String, dynamic>>();
    });
  }

  Future<Map<String, dynamic>> uploadDocument({
    required String documentType,
    required String filePath,
    required String fileName,
  }) async {
    return _client.guard(() async {
      final response = await _client.dio.post<Map<String, dynamic>>(
        '/providers/me/documents',
        data: FormData.fromMap({
          'document_type': documentType,
          'document': await MultipartFile.fromFile(filePath, filename: fileName),
        }),
      );
      return response.data!;
    });
  }

  Future<List<({BreakdownRequestModel request, ProviderAttemptModel attempt})>> listRequests() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/provider/requests');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items.map((e) {
        final m = e as Map<String, dynamic>;
        return (
          request: BreakdownRequestModel.fromJson(m['request'] as Map<String, dynamic>),
          attempt: ProviderAttemptModel.fromJson(m['attempt'] as Map<String, dynamic>),
        );
      }).toList();
    });
  }

  Future<BreakdownRequestModel> acceptRequest(int requestId) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/provider/requests/$requestId/accept',
      );
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }

  Future<ProviderAttemptModel> rejectRequest(int requestId, String reason) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/provider/requests/$requestId/reject',
        data: {'reason': reason.trim()},
      );
      return ProviderAttemptModel.fromJson(resp.data!);
    });
  }

  Future<QuotationModel> submitQuotation({
    required int requestId,
    required int amountPaise,
    String? notes,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/provider/requests/$requestId/quotation',
        data: {
          'amount': amountPaise,
          if (notes != null && notes.trim().isNotEmpty) 'notes': notes.trim(),
        },
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
      return QuotationModel.fromJson(resp.data!);
    });
  }

  Future<BreakdownRequestModel> updateStatus(
    int requestId,
    String status, {
    String? note,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/provider/requests/$requestId/status',
        data: {'status': status, if (note != null) 'note': note.trim()},
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }
}
