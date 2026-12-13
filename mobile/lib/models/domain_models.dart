class ServiceCategoryModel {
  final int id;
  final String name;
  final String description;
  final bool requiresQuotation;
  final bool isActive;

  const ServiceCategoryModel({
    required this.id,
    required this.name,
    required this.description,
    required this.requiresQuotation,
    required this.isActive,
  });

  factory ServiceCategoryModel.fromJson(Map<String, dynamic> json) {
    return ServiceCategoryModel(
      id: (json['id'] as num).toInt(),
      name: json['name'] as String,
      description: (json['description'] ?? '') as String,
      requiresQuotation: json['requires_quotation'] as bool? ?? false,
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}

class VehicleModel {
  final int id;
  final int customerId;
  final String vehicleType;
  final String make;
  final String model;
  final String registrationNumber;
  final bool isActive;

  const VehicleModel({
    required this.id,
    required this.customerId,
    required this.vehicleType,
    required this.make,
    required this.model,
    required this.registrationNumber,
    required this.isActive,
  });

  factory VehicleModel.fromJson(Map<String, dynamic> json) {
    return VehicleModel(
      id: (json['id'] as num).toInt(),
      customerId: (json['customer_id'] as num).toInt(),
      vehicleType: json['vehicle_type'] as String,
      make: json['make'] as String,
      model: json['model'] as String,
      registrationNumber: json['registration_number'] as String,
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}

class BreakdownRequestModel {
  final int id;
  final String referenceNumber;
  final int customerId;
  final int vehicleId;
  final int categoryId;
  final String pinCode;
  final String locality;
  final String landmark;
  final String description;
  final bool hasPhoto;
  final int? assignedProviderId;
  final String status;
  final String? createdAt;
  final String? updatedAt;
  final String? assignedProviderName;
  final String? assignedProviderPhone;
  final String? customerName;
  final String? customerPhone;

  const BreakdownRequestModel({
    required this.id,
    required this.referenceNumber,
    required this.customerId,
    required this.vehicleId,
    required this.categoryId,
    required this.pinCode,
    required this.locality,
    required this.landmark,
    required this.description,
    required this.hasPhoto,
    this.assignedProviderId,
    required this.status,
    this.createdAt,
    this.updatedAt,
    this.assignedProviderName,
    this.assignedProviderPhone,
    this.customerName,
    this.customerPhone,
  });

  factory BreakdownRequestModel.fromJson(Map<String, dynamic> json) {
    final assignedProvider = json['assigned_provider'] as Map<String, dynamic>?;
    final customerContact = json['customer_contact'] as Map<String, dynamic>?;
    return BreakdownRequestModel(
      id: (json['id'] as num).toInt(),
      referenceNumber: json['reference_number'] as String,
      customerId: (json['customer_id'] as num).toInt(),
      vehicleId: (json['vehicle_id'] as num).toInt(),
      categoryId: (json['category_id'] as num).toInt(),
      pinCode: json['pin_code'] as String,
      locality: json['locality'] as String,
      landmark: json['landmark'] as String,
      description: json['description'] as String,
      hasPhoto: json['has_photo'] as bool? ?? false,
      assignedProviderId: (json['assigned_provider_id'] as num?)?.toInt(),
      status: json['status'] as String,
      createdAt: json['created_at'] as String?,
      updatedAt: json['updated_at'] as String?,
      assignedProviderName: assignedProvider?['business_name'] as String?,
      assignedProviderPhone: assignedProvider?['phone'] as String?,
      customerName: customerContact?['name'] as String?,
      customerPhone: customerContact?['phone'] as String?,
    );
  }

  bool get isTerminal => status == 'COMPLETED' || status == 'CANCELLED';
}

class MatchedProviderModel {
  final int providerId;
  final String businessName;
  final String? address;
  final int indicativeMinPrice;
  final int indicativeMaxPrice;
  final bool isEstimate;
  final bool isDemo;
  final double? ratingAvg;
  final int ratingCount;
  final String? availabilityLabel;
  final String whyMatches;

  const MatchedProviderModel({
    required this.providerId,
    required this.businessName,
    this.address,
    required this.indicativeMinPrice,
    required this.indicativeMaxPrice,
    required this.isEstimate,
    this.isDemo = false,
    this.ratingAvg,
    required this.ratingCount,
    this.availabilityLabel,
    required this.whyMatches,
  });

  factory MatchedProviderModel.fromJson(Map<String, dynamic> json) {
    return MatchedProviderModel(
      providerId: (json['provider_id'] as num).toInt(),
      businessName: json['business_name'] as String,
      address: json['address'] as String?,
      indicativeMinPrice: (json['indicative_min_price'] as num).toInt(),
      indicativeMaxPrice: (json['indicative_max_price'] as num).toInt(),
      isEstimate: json['is_estimate'] as bool? ?? true,
      isDemo: json['is_demo'] as bool? ?? false,
      ratingAvg: (json['rating_avg'] as num?)?.toDouble(),
      ratingCount: (json['rating_count'] as num?)?.toInt() ?? 0,
      availabilityLabel: json['availability_label'] as String?,
      whyMatches: json['why_matches'] as String,
    );
  }
}

class ProviderAttemptModel {
  final int id;
  final int requestId;
  final int providerId;
  final String outcome;
  final String offeredAt;
  final String expiresAt;
  final String? respondedAt;
  final String? rejectionReason;
  final int secondsRemaining;

  const ProviderAttemptModel({
    required this.id,
    required this.requestId,
    required this.providerId,
    required this.outcome,
    required this.offeredAt,
    required this.expiresAt,
    this.respondedAt,
    this.rejectionReason,
    required this.secondsRemaining,
  });

  factory ProviderAttemptModel.fromJson(Map<String, dynamic> json) {
    return ProviderAttemptModel(
      id: (json['id'] as num).toInt(),
      requestId: (json['request_id'] as num).toInt(),
      providerId: (json['provider_id'] as num).toInt(),
      outcome: json['outcome'] as String,
      offeredAt: json['offered_at'] as String,
      expiresAt: json['expires_at'] as String,
      respondedAt: json['responded_at'] as String?,
      rejectionReason: json['rejection_reason'] as String?,
      secondsRemaining: (json['seconds_remaining'] as num?)?.toInt() ?? 0,
    );
  }
}

class QuotationModel {
  final int id;
  final int requestId;
  final int providerId;
  final int version;
  final int amount;
  final String currency;
  final String? notes;
  final String status;
  final String createdAt;

  const QuotationModel({
    required this.id,
    required this.requestId,
    required this.providerId,
    required this.version,
    required this.amount,
    required this.currency,
    this.notes,
    required this.status,
    required this.createdAt,
  });

  factory QuotationModel.fromJson(Map<String, dynamic> json) {
    return QuotationModel(
      id: (json['id'] as num).toInt(),
      requestId: (json['request_id'] as num).toInt(),
      providerId: (json['provider_id'] as num).toInt(),
      version: (json['version'] as num).toInt(),
      amount: (json['amount'] as num).toInt(),
      currency: (json['currency'] ?? 'INR') as String,
      notes: json['notes'] as String?,
      status: json['status'] as String,
      createdAt: json['created_at'] as String,
    );
  }
}

class NotificationModel {
  final int id;
  final int userId;
  final String eventType;
  final String title;
  final String message;
  final String? entityType;
  final int? entityId;
  final bool isRead;
  final String createdAt;

  const NotificationModel({
    required this.id,
    required this.userId,
    required this.eventType,
    required this.title,
    required this.message,
    this.entityType,
    this.entityId,
    required this.isRead,
    required this.createdAt,
  });

  factory NotificationModel.fromJson(Map<String, dynamic> json) {
    return NotificationModel(
      id: (json['id'] as num).toInt(),
      userId: (json['user_id'] as num).toInt(),
      eventType: json['event_type'] as String,
      title: json['title'] as String,
      message: json['message'] as String,
      entityType: json['entity_type'] as String?,
      entityId: (json['entity_id'] as num?)?.toInt(),
      isRead: json['is_read'] as bool? ?? false,
      createdAt: json['created_at'] as String,
    );
  }
}
