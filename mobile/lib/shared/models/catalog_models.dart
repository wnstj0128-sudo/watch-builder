import 'dart:ui';

typedef Json = Map<String, dynamic>;

double? _number(Object? value) =>
    value is num ? value.toDouble() : double.tryParse('$value');

DateTime _apiTimestamp(Object value) {
  final parsed = DateTime.parse(value as String);
  if (parsed.isUtc) return parsed;
  // SQLite drops timezone metadata even though backend timestamps are UTC.
  return DateTime.utc(
    parsed.year,
    parsed.month,
    parsed.day,
    parsed.hour,
    parsed.minute,
    parsed.second,
    parsed.millisecond,
    parsed.microsecond,
  );
}

class BrandModel {
  const BrandModel({
    required this.id,
    required this.name,
    this.canonicalName,
    this.koreanName,
    this.englishName,
    this.primaryLogo,
  });
  factory BrandModel.fromJson(Json json) => BrandModel(
    id: json['id'] as int,
    name: json['name'] as String,
    canonicalName: json['canonical_name'] as String?,
    koreanName: json['korean_name'] as String?,
    englishName: json['english_name'] as String?,
    primaryLogo: json['primary_logo'] == null
        ? null
        : BrandMediaModel.fromJson(json['primary_logo'] as Json),
  );
  final int id;
  final String name;
  final String? canonicalName;
  final String? koreanName;
  final String? englishName;
  final BrandMediaModel? primaryLogo;

  String? get logoUrl => primaryLogo?.logoUrl;

  String localizedName(Locale locale) => locale.languageCode == 'ko'
      ? koreanName ?? canonicalName ?? name
      : englishName ?? canonicalName ?? name;
}

class BrandMediaModel {
  const BrandMediaModel({
    required this.logoUrl,
    required this.sourceUrl,
    required this.sourceName,
    required this.rightsStatus,
    this.logoDarkUrl,
    this.logoLightUrl,
  });

  factory BrandMediaModel.fromJson(Json json) => BrandMediaModel(
    logoUrl: json['logo_url'] as String,
    logoDarkUrl: json['logo_dark_url'] as String?,
    logoLightUrl: json['logo_light_url'] as String?,
    sourceUrl: json['source_url'] as String,
    sourceName: json['source_name'] as String,
    rightsStatus: json['rights_status'] as String,
  );

  final String logoUrl;
  final String? logoDarkUrl;
  final String? logoLightUrl;
  final String sourceUrl;
  final String sourceName;
  final String rightsStatus;
}

class MediaModel {
  const MediaModel({
    required this.imageUrl,
    required this.sourceType,
    required this.sourceName,
    required this.sourceUrl,
    required this.rightsStatus,
    this.mediaRole = 'OTHER',
    this.thumbnailUrl,
    this.mediumUrl,
    this.attributionName,
    this.licenseName,
    this.licenseUrl,
    this.displayAllowed = true,
    this.cacheAllowed = true,
  });
  factory MediaModel.fromJson(Json json) => MediaModel(
    imageUrl: json['image_url'] as String,
    thumbnailUrl: json['thumbnail_url'] as String?,
    mediumUrl: json['medium_url'] as String?,
    sourceType: json['source_type'] as String,
    sourceName: json['source_name'] as String,
    sourceUrl: json['source_url'] as String,
    rightsStatus: json['rights_status'] as String,
    mediaRole: json['media_role'] as String? ?? 'OTHER',
    attributionName: json['attribution_name'] as String?,
    licenseName: json['license_name'] as String?,
    licenseUrl: json['license_url'] as String?,
    displayAllowed: json['display_allowed'] as bool? ?? true,
    cacheAllowed: json['cache_allowed'] as bool? ?? true,
  );
  final String imageUrl;
  final String? thumbnailUrl;
  final String? mediumUrl;
  final String sourceType;
  final String sourceName;
  final String sourceUrl;
  final String rightsStatus;
  final String mediaRole;
  final String? attributionName;
  final String? licenseName;
  final String? licenseUrl;
  final bool displayAllowed;
  final bool cacheAllowed;
}

class WatchSpecModel {
  const WatchSpecModel({
    this.caseDiameter,
    this.caseLength,
    this.caseThickness,
    this.lugWidth,
    this.lugToLug,
    this.waterResistance,
    this.crystalType,
    this.movement,
    this.movementDescription,
    this.powerReserveHours,
    this.caseMaterial,
    this.bezelType,
    this.bezelMaterial,
    this.crownType,
    this.dialColor,
    this.strapType,
    this.strapColor,
    this.buckleType,
    this.braceletType,
    this.weight,
    this.functions,
  });
  factory WatchSpecModel.fromJson(Json? json) {
    if (json == null) return const WatchSpecModel();
    final movementJson = json['movement'] as Json?;
    return WatchSpecModel(
      caseDiameter: _number(json['case_diameter_mm']),
      caseLength: _number(json['case_length_mm']),
      caseThickness: _number(json['case_thickness_mm']),
      lugWidth: _number(json['lug_width_mm']),
      lugToLug: _number(json['lug_to_lug_mm']),
      waterResistance: json['water_resistance_m'] as int?,
      crystalType: json['crystal_type'] as String?,
      movement: movementJson == null
          ? null
          : '${movementJson['manufacturer']} ${movementJson['caliber']}',
      movementDescription: json['movement_description'] as String?,
      powerReserveHours: _number(json['power_reserve_hours']),
      caseMaterial: json['case_material'] as String?,
      bezelType: json['bezel_type'] as String?,
      bezelMaterial: json['bezel_material'] as String?,
      crownType: json['crown_type'] as String?,
      dialColor: json['dial_color'] as String?,
      strapType: json['strap_type'] as String?,
      strapColor: json['strap_color'] as String?,
      buckleType: json['buckle_type'] as String?,
      braceletType: json['bracelet_type'] as String?,
      weight: _number(json['weight_g']),
      functions: json['functions_text'] as String?,
    );
  }
  final double? caseDiameter;
  final double? caseLength;
  final double? caseThickness;
  final double? lugWidth;
  final double? lugToLug;
  final int? waterResistance;
  final String? crystalType;
  final String? movement;
  final String? movementDescription;
  final double? powerReserveHours;
  final String? caseMaterial;
  final String? bezelType;
  final String? bezelMaterial;
  final String? crownType;
  final String? dialColor;
  final String? strapType;
  final String? strapColor;
  final String? buckleType;
  final String? braceletType;
  final double? weight;
  final String? functions;

  String? get displayMovement => movement ?? movementDescription;
}

class WatchModel {
  const WatchModel({
    required this.id,
    required this.brand,
    required this.modelName,
    required this.reference,
    required this.status,
    required this.specification,
    this.description,
    this.imageUrl,
    this.categoryCounts = const {},
    this.primaryImage,
    this.collection,
    this.regionalReference,
    this.dataCompleteness = 'MINIMAL',
    this.officialUrl,
    this.discontinued,
    this.approvedMedia = const [],
  });
  factory WatchModel.fromJson(Json json) => WatchModel(
    id: json['id'] as int,
    brand: BrandModel.fromJson(json['brand'] as Json),
    modelName: json['model_name'] as String,
    reference: json['reference_number'] as String,
    status: json['verification_status'] as String,
    description: json['description'] as String?,
    imageUrl: json['image_url'] as String?,
    primaryImage: json['primary_image'] == null
        ? null
        : MediaModel.fromJson(json['primary_image'] as Json),
    collection: json['collection'] as String?,
    regionalReference: json['regional_reference'] as String?,
    dataCompleteness: json['data_completeness'] as String? ?? 'MINIMAL',
    officialUrl: json['official_url'] as String?,
    discontinued: json['discontinued'] as bool?,
    approvedMedia: (json['approved_media'] as List<dynamic>? ?? [])
        .map((item) => MediaModel.fromJson(item as Json))
        .toList(),
    specification: WatchSpecModel.fromJson(json['specification'] as Json?),
    categoryCounts: (json['compatible_part_counts'] as Json? ?? {}).map(
      (key, value) => MapEntry(key, value as int),
    ),
  );
  final int id;
  final BrandModel brand;
  final String modelName;
  final String reference;
  final String status;
  final String? description;
  final String? imageUrl;
  final MediaModel? primaryImage;
  final String? collection;
  final String? regionalReference;
  final String dataCompleteness;
  final String? officialUrl;
  final bool? discontinued;
  final List<MediaModel> approvedMedia;
  String? get displayImageUrl => primaryImage?.imageUrl ?? imageUrl;
  String? get thumbnailUrl => primaryImage?.thumbnailUrl ?? displayImageUrl;
  String? get mediumImageUrl => primaryImage?.mediumUrl ?? displayImageUrl;
  final WatchSpecModel specification;
  final Map<String, int> categoryCounts;
}

class WatchSuggestionModel {
  const WatchSuggestionModel({
    required this.id,
    required this.brand,
    required this.modelName,
    required this.reference,
    required this.status,
    this.thumbnailUrl,
    this.brandLogoUrl,
  });
  factory WatchSuggestionModel.fromJson(Json json) => WatchSuggestionModel(
    id: json['id'] as int,
    brand: json['brand'] as String,
    modelName: json['model_name'] as String,
    reference: json['reference_number'] as String,
    status: json['verification_status'] as String,
    thumbnailUrl: json['thumbnail_url'] as String?,
    brandLogoUrl: json['brand_logo_url'] as String?,
  );
  final int id;
  final String brand;
  final String modelName;
  final String reference;
  final String status;
  final String? thumbnailUrl;
  final String? brandLogoUrl;
}

class RuleResultModel {
  const RuleResultModel({
    required this.label,
    required this.status,
    required this.explanation,
  });
  factory RuleResultModel.fromJson(Json json) => RuleResultModel(
    label: json['label'] as String,
    status: json['status'] as String,
    explanation: json['explanation'] as String,
  );
  final String label;
  final String status;
  final String explanation;
}

class CompatibilityEvidenceModel {
  const CompatibilityEvidenceModel({
    required this.type,
    required this.sourceName,
    required this.sourceUrl,
    this.note,
  });
  factory CompatibilityEvidenceModel.fromJson(Json json) =>
      CompatibilityEvidenceModel(
        type: json['evidence_type'] as String,
        sourceName: json['source_name'] as String,
        sourceUrl: json['source_url'] as String,
        note: json['note'] as String?,
      );
  final String type;
  final String sourceName;
  final String sourceUrl;
  final String? note;
}

class CompatibilityModel {
  const CompatibilityModel({
    required this.watchId,
    required this.partId,
    required this.status,
    required this.score,
    required this.method,
    required this.rules,
    this.notes,
    this.evidence = const [],
  });
  factory CompatibilityModel.fromJson(Json json) => CompatibilityModel(
    watchId: json['watch_id'] as int,
    partId: json['part_id'] as int,
    status: json['compatibility_status'] as String,
    score: json['compatibility_score'] as int,
    method: json['verification_method'] as String,
    rules: (json['rule_results'] as List<dynamic>? ?? [])
        .map((item) => RuleResultModel.fromJson(item as Json))
        .toList(),
    notes: json['notes'] as String?,
    evidence: (json['evidence'] as List<dynamic>? ?? [])
        .map((item) => CompatibilityEvidenceModel.fromJson(item as Json))
        .toList(),
  );
  final int watchId;
  final int partId;
  final String status;
  final int score;
  final String method;
  final List<RuleResultModel> rules;
  final String? notes;
  final List<CompatibilityEvidenceModel> evidence;
}

class PartSpecModel {
  const PartSpecModel({
    this.width,
    this.outerDiameter,
    this.innerDiameter,
    this.thickness,
    this.springBarDiameter,
    this.material,
    this.mountingType,
    this.endType,
    this.color,
    this.style,
    this.braceletType,
    this.shape,
    this.coating,
    this.length,
    this.shoulderType,
    this.coverageType,
    this.compatibleWatchModel,
  });
  factory PartSpecModel.fromJson(Json? json) {
    if (json == null) return const PartSpecModel();
    return PartSpecModel(
      width: _number(json['width_mm']),
      outerDiameter: _number(json['outer_diameter_mm']),
      innerDiameter: _number(json['inner_diameter_mm']),
      thickness: _number(json['thickness_mm']),
      springBarDiameter: _number(json['spring_bar_diameter_mm']),
      material: json['material'] as String?,
      mountingType: json['mounting_type'] as String?,
      endType: json['end_type'] as String?,
      color: json['color'] as String?,
      style: json['style'] as String?,
      braceletType: json['bracelet_type'] as String?,
      shape: json['shape'] as String?,
      coating: json['coating'] as String?,
      length: _number(json['length_mm']),
      shoulderType: json['shoulder_type'] as String?,
      coverageType: json['coverage_type'] as String?,
      compatibleWatchModel: json['compatible_watch_model'] as String?,
    );
  }
  final double? width;
  final double? outerDiameter;
  final double? innerDiameter;
  final double? thickness;
  final double? springBarDiameter;
  final String? material;
  final String? mountingType;
  final String? endType;
  final String? color;
  final String? style;
  final String? braceletType;
  final String? shape;
  final String? coating;
  final double? length;
  final String? shoulderType;
  final String? coverageType;
  final String? compatibleWatchModel;
}

class PartVariantModel {
  const PartVariantModel({
    required this.id,
    required this.active,
    this.sku,
    this.name,
    this.material,
    this.color,
    this.endType,
  });

  factory PartVariantModel.fromJson(Json json) => PartVariantModel(
    id: json['id'] as int,
    active: json['active'] as bool? ?? true,
    sku: json['sku'] as String?,
    name: json['name'] as String?,
    material: json['material'] as String?,
    color: json['color'] as String?,
    endType: json['end_type'] as String?,
  );

  final int id;
  final bool active;
  final String? sku;
  final String? name;
  final String? material;
  final String? color;
  final String? endType;
}

class PartModel {
  const PartModel({
    required this.id,
    required this.name,
    required this.category,
    required this.status,
    required this.specification,
    required this.offerCount,
    this.brand,
    this.partNumber,
    this.description,
    this.imageUrl,
    this.compatibility,
    this.lowestPrice,
    this.currency,
    this.primaryImage,
    this.manufacturer,
    this.manufacturerPartNumber,
    this.officialProductUrl,
    this.subcategory,
    this.fitScope = 'MODEL_SPECIFIC',
    this.variants = const [],
  });
  factory PartModel.fromJson(Json json) => PartModel(
    id: json['id'] as int,
    name: json['name'] as String,
    partNumber: json['part_number'] as String?,
    category: json['category'] as String,
    subcategory: json['subcategory'] as String?,
    fitScope: json['fit_scope'] as String? ?? 'MODEL_SPECIFIC',
    status: json['verification_status'] as String,
    brand: json['brand'] == null
        ? null
        : BrandModel.fromJson(json['brand'] as Json),
    description: json['description'] as String?,
    imageUrl: json['image_url'] as String?,
    primaryImage: json['primary_image'] == null
        ? null
        : MediaModel.fromJson(json['primary_image'] as Json),
    manufacturer: json['manufacturer'] as String?,
    manufacturerPartNumber: json['manufacturer_part_number'] as String?,
    officialProductUrl: json['official_product_url'] as String?,
    specification: PartSpecModel.fromJson(json['specification'] as Json?),
    compatibility: json['compatibility'] == null
        ? null
        : CompatibilityModel.fromJson(json['compatibility'] as Json),
    lowestPrice: _number(json['lowest_price']),
    currency: json['currency'] as String?,
    offerCount: json['offer_count'] as int? ?? 0,
    variants: (json['variants'] as List<dynamic>? ?? const [])
        .map((item) => PartVariantModel.fromJson(item as Json))
        .toList(growable: false),
  );
  final int id;
  final String name;
  final String? partNumber;
  final String category;
  final String? subcategory;
  final String fitScope;
  final String status;
  final BrandModel? brand;
  final String? description;
  final String? imageUrl;
  final MediaModel? primaryImage;
  final String? manufacturer;
  final String? manufacturerPartNumber;
  final String? officialProductUrl;
  String? get displayImageUrl => primaryImage?.imageUrl ?? imageUrl;
  String? get thumbnailUrl => primaryImage?.thumbnailUrl ?? displayImageUrl;
  String? get mediumImageUrl => primaryImage?.mediumUrl ?? displayImageUrl;
  final PartSpecModel specification;
  final CompatibilityModel? compatibility;
  final double? lowestPrice;
  final String? currency;
  final int offerCount;
  final List<PartVariantModel> variants;
}

class PartFilterOptionsModel {
  const PartFilterOptionsModel({
    this.materials = const [],
    this.colors = const [],
    this.styles = const [],
    this.braceletTypes = const [],
    this.subcategories = const [],
  });

  factory PartFilterOptionsModel.fromJson(Json json) => PartFilterOptionsModel(
    materials: (json['materials'] as List<dynamic>? ?? []).cast<String>(),
    colors: (json['colors'] as List<dynamic>? ?? []).cast<String>(),
    styles: (json['styles'] as List<dynamic>? ?? []).cast<String>(),
    braceletTypes: (json['bracelet_types'] as List<dynamic>? ?? [])
        .cast<String>(),
    subcategories: (json['subcategories'] as List<dynamic>? ?? [])
        .cast<String>(),
  );

  final List<String> materials;
  final List<String> colors;
  final List<String> styles;
  final List<String> braceletTypes;
  final List<String> subcategories;
}

class FacetValueModel {
  const FacetValueModel({required this.value, required this.count});

  factory FacetValueModel.fromJson(Json json) => FacetValueModel(
    value: json['value'] as String,
    count: json['count'] as int,
  );

  final String value;
  final int count;
}

class PartFacetsModel {
  const PartFacetsModel({
    this.materials = const [],
    this.colors = const [],
    this.lugWidths = const [],
    this.endTypes = const [],
    this.brands = const [],
    this.styles = const [],
    this.braceletTypes = const [],
    this.shapes = const [],
    this.coatings = const [],
    this.outerDiameters = const [],
    this.innerDiameters = const [],
    this.thicknesses = const [],
    this.subcategories = const [],
    this.springBarDiameters = const [],
    this.shoulderTypes = const [],
    this.coverageTypes = const [],
    this.watchModels = const [],
    this.marketplaces = const [],
    this.availability = const [],
    this.currencies = const [],
    this.pricedPartCount = 0,
  });

  factory PartFacetsModel.fromJson(Json json) {
    List<FacetValueModel> values(String key) =>
        (json[key] as List<dynamic>? ?? const [])
            .map((item) => FacetValueModel.fromJson(item as Json))
            .toList(growable: false);
    return PartFacetsModel(
      materials: values('materials'),
      colors: values('colors'),
      lugWidths: values('lug_widths'),
      endTypes: values('end_types'),
      brands: values('brands'),
      styles: values('styles'),
      braceletTypes: values('bracelet_types'),
      shapes: values('shapes'),
      coatings: values('coatings'),
      outerDiameters: values('outer_diameters'),
      innerDiameters: values('inner_diameters'),
      thicknesses: values('thicknesses'),
      subcategories: values('subcategories'),
      springBarDiameters: values('spring_bar_diameters'),
      shoulderTypes: values('shoulder_types'),
      coverageTypes: values('coverage_types'),
      watchModels: values('watch_models'),
      marketplaces: values('marketplaces'),
      availability: values('availability'),
      currencies: values('currencies'),
      pricedPartCount: json['priced_part_count'] as int? ?? 0,
    );
  }

  final List<FacetValueModel> materials;
  final List<FacetValueModel> colors;
  final List<FacetValueModel> lugWidths;
  final List<FacetValueModel> endTypes;
  final List<FacetValueModel> brands;
  final List<FacetValueModel> styles;
  final List<FacetValueModel> braceletTypes;
  final List<FacetValueModel> shapes;
  final List<FacetValueModel> coatings;
  final List<FacetValueModel> outerDiameters;
  final List<FacetValueModel> innerDiameters;
  final List<FacetValueModel> thicknesses;
  final List<FacetValueModel> subcategories;
  final List<FacetValueModel> springBarDiameters;
  final List<FacetValueModel> shoulderTypes;
  final List<FacetValueModel> coverageTypes;
  final List<FacetValueModel> watchModels;
  final List<FacetValueModel> marketplaces;
  final List<FacetValueModel> availability;
  final List<FacetValueModel> currencies;
  final int pricedPartCount;
}

class MarketplaceModel {
  const MarketplaceModel({required this.name});
  factory MarketplaceModel.fromJson(Json json) =>
      MarketplaceModel(name: json['name'] as String);
  final String name;
}

class OfferModel {
  const OfferModel({
    required this.id,
    required this.marketplace,
    required this.title,
    required this.currency,
    required this.stockStatus,
    required this.isSample,
    required this.redirectUrl,
    this.price,
    this.sellerName,
    this.lastCheckedAt,
    this.lifecycleStatus = 'UNKNOWN',
    this.freshness = 'STALE',
    this.availabilitySource = 'UNKNOWN',
    this.availabilityCheckedAt,
    this.priceCheckedAt,
    this.urlCheckedAt,
    this.variantId,
    this.marketRegion,
    this.shipsToKorea,
    this.domesticShipping = false,
    this.shippingOrigin,
    this.shippingInfo,
    this.primaryImage,
  });
  factory OfferModel.fromJson(Json json) => OfferModel(
    id: json['id'] as int,
    variantId: json['variant_id'] as int?,
    marketplace: MarketplaceModel.fromJson(json['marketplace'] as Json),
    title: json['title'] as String,
    sellerName: json['seller_name'] as String?,
    price: _number(json['price']),
    currency: json['currency'] as String,
    stockStatus: json['stock_status'] as String,
    isSample: json['is_sample'] as bool? ?? false,
    redirectUrl: json['redirect_url'] as String,
    lastCheckedAt: json['last_checked_at'] == null
        ? null
        : _apiTimestamp(json['last_checked_at']!),
    lifecycleStatus: json['lifecycle_status'] as String? ?? 'UNKNOWN',
    freshness: json['freshness'] as String? ?? 'STALE',
    availabilitySource: json['availability_source'] as String? ?? 'UNKNOWN',
    availabilityCheckedAt: json['availability_checked_at'] == null
        ? null
        : _apiTimestamp(json['availability_checked_at']!),
    priceCheckedAt: json['price_checked_at'] == null
        ? null
        : _apiTimestamp(json['price_checked_at']!),
    urlCheckedAt: json['url_checked_at'] == null
        ? null
        : _apiTimestamp(json['url_checked_at']!),
    marketRegion: json['market_region'] as String?,
    shipsToKorea: json['ships_to_korea'] as bool?,
    domesticShipping: json['domestic_shipping'] as bool? ?? false,
    shippingOrigin: json['shipping_origin'] as String?,
    shippingInfo: json['shipping_info'] as String?,
    primaryImage: json['primary_image'] == null
        ? null
        : MediaModel.fromJson(json['primary_image'] as Json),
  );
  final int id;
  final int? variantId;
  final MarketplaceModel marketplace;
  final String title;
  final String? sellerName;
  final double? price;
  final String currency;
  final String stockStatus;
  final bool isSample;
  final String redirectUrl;
  final DateTime? lastCheckedAt;
  final String lifecycleStatus;
  final String freshness;
  final String availabilitySource;
  final DateTime? availabilityCheckedAt;
  final DateTime? priceCheckedAt;
  final DateTime? urlCheckedAt;
  final String? marketRegion;
  final bool? shipsToKorea;
  final bool domesticShipping;
  final String? shippingOrigin;
  final String? shippingInfo;
  final MediaModel? primaryImage;

  String? get thumbnailUrl =>
      primaryImage?.thumbnailUrl ?? primaryImage?.imageUrl;

  bool get isKoreanStore => marketRegion == 'KR' || domesticShipping;
}
