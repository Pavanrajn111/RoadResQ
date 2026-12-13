import 'package:dio/dio.dart';
import 'package:image_picker/image_picker.dart';
import 'package:uuid/uuid.dart';

import '../core/network/api_client.dart';
import '../models/domain_models.dart';

class CustomerRepository {
  final ApiClient _client;
  static const _uuid = Uuid();

  const CustomerRepository(this._client);

  Future<List<ServiceCategoryModel>> listCategories() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/categories');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items
          .map((e) => ServiceCategoryModel.fromJson(e as Map<String, dynamic>))
          .toList();
    });
  }

  Future<Map<String, dynamic>> getMyProfile() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/me');
      return resp.data!;
    });
  }

  Future<Map<String, dynamic>> updateMyProfile({
    String? name,
    String? phone,
    String? preferredArea,
    String? emergencyContact,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.put<Map<String, dynamic>>(
        '/me',
        data: {
          if (name != null) 'name': name.trim(),
          if (phone != null) 'phone': phone.trim(),
          if (preferredArea != null) 'preferred_area': preferredArea.trim(),
          if (emergencyContact != null) 'emergency_contact': emergencyContact.trim(),
        },
      );
      return resp.data!;
    });
  }

  Future<List<VehicleModel>> listVehicles() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/vehicles');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items.map((e) => VehicleModel.fromJson(e as Map<String, dynamic>)).toList();
    });
  }

  Future<VehicleModel> addVehicle({
    required String vehicleType,
    required String make,
    required String model,
    required String registrationNumber,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/vehicles',
        data: {
          'vehicle_type': vehicleType,
          'make': make.trim(),
          'model': model.trim(),
          'registration_number': registrationNumber.trim().toUpperCase(),
        },
      );
      return VehicleModel.fromJson(resp.data!);
    });
  }

  Future<void> deleteVehicle(int vehicleId) async {
    await _client.guard(() => _client.dio.delete('/vehicles/$vehicleId'));
  }

  Future<List<BreakdownRequestModel>> listRequests() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/requests');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items
          .map((e) => BreakdownRequestModel.fromJson(e as Map<String, dynamic>))
          .toList();
    });
  }

  Future<BreakdownRequestModel> getRequest(int requestId) async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/requests/$requestId');
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }

  Future<BreakdownRequestModel> createRequest({
    required int vehicleId,
    required int categoryId,
    required String pinCode,
    required String locality,
    required String landmark,
    required String description,
    XFile? photo,
    String? idempotencyKey,
  }) async {
    final key = idempotencyKey ?? _uuid.v4();
    return _client.guard(() async {
      final Response<Map<String, dynamic>> resp;
      if (photo != null) {
        final formData = FormData.fromMap({
          'vehicle_id': vehicleId,
          'category_id': categoryId,
          'pin_code': pinCode.trim(),
          'locality': locality.trim(),
          'landmark': landmark.trim(),
          'description': description.trim(),
          'photo': await MultipartFile.fromFile(photo.path, filename: photo.name),
        });
        resp = await _client.dio.post<Map<String, dynamic>>(
          '/requests',
          data: formData,
          options: Options(headers: {'Idempotency-Key': key}),
        );
      } else {
        resp = await _client.dio.post<Map<String, dynamic>>(
          '/requests',
          data: {
            'vehicle_id': vehicleId,
            'category_id': categoryId,
            'pin_code': pinCode.trim(),
            'locality': locality.trim(),
            'landmark': landmark.trim(),
            'description': description.trim(),
          },
          options: Options(headers: {'Idempotency-Key': key}),
        );
      }
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }

  Future<({List<MatchedProviderModel> items, String message})> getMatches(int requestId) async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/requests/$requestId/matches');
      final items = (resp.data?['items'] as List<dynamic>? ?? [])
          .map((e) => MatchedProviderModel.fromJson(e as Map<String, dynamic>))
          .toList();
      final msg = (resp.data?['message'] ?? '') as String;
      return (items: items, message: msg);
    });
  }

  Future<ProviderAttemptModel> selectProvider({
    required int requestId,
    required int providerId,
    String? idempotencyKey,
  }) async {
    final key = idempotencyKey ?? _uuid.v4();
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/requests/$requestId/select-provider',
        data: {'provider_id': providerId},
        options: Options(headers: {'Idempotency-Key': key}),
      );
      return ProviderAttemptModel.fromJson(resp.data!);
    });
  }

  Future<BreakdownRequestModel> cancelRequest(int requestId, {String? note}) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/requests/$requestId/cancel',
        data: note != null ? {'note': note} : null,
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }

  Future<BreakdownRequestModel> switchProvider({
    required int requestId,
    required String note,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/requests/$requestId/switch-provider',
        data: {'note': note.trim()},
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
      return BreakdownRequestModel.fromJson(resp.data!);
    });
  }

  Future<List<QuotationModel>> listQuotations(int requestId) async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/requests/$requestId/quotations');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items.map((e) => QuotationModel.fromJson(e as Map<String, dynamic>)).toList();
    });
  }

  Future<QuotationModel> decideQuotation({
    required int requestId,
    required String decision,
  }) async {
    return _client.guard(() async {
      final resp = await _client.dio.post<Map<String, dynamic>>(
        '/requests/$requestId/quotation/decision',
        data: {'decision': decision},
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
      return QuotationModel.fromJson(resp.data!);
    });
  }

  Future<void> submitReview({
    required int requestId,
    required int rating,
    String? comment,
  }) async {
    await _client.guard(() async {
      await _client.dio.post(
        '/requests/$requestId/review',
        data: {'rating': rating, if (comment != null && comment.trim().isNotEmpty) 'comment': comment.trim()},
        options: Options(headers: {'Idempotency-Key': _uuid.v4()}),
      );
    });
  }
}
