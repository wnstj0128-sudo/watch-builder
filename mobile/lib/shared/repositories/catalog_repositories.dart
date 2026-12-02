import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/core/network/api_client.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';

Json _data(Response<dynamic> response) =>
    (response.data as Json)['data'] as Json;
List<dynamic> _list(Response<dynamic> response) =>
    (response.data as Json)['data'] as List<dynamic>;

Future<T> _guardApi<T>(Future<T> Function() action) async {
  try {
    return await action();
  } on DioException catch (error) {
    if (error.error case final ApiException apiError) throw apiError;
    rethrow;
  } on FormatException catch (error) {
    throw ApiException(ApiExceptionKind.parse, detail: error.message);
  } on TypeError catch (error) {
    throw ApiException(ApiExceptionKind.parse, detail: error.toString());
  } on StateError catch (error) {
    throw ApiException(ApiExceptionKind.parse, detail: error.message);
  }
}

abstract interface class WatchCatalogRepository {
  Future<List<WatchModel>> search(String query, {CancelToken? cancelToken});
  Future<List<WatchSuggestionModel>> autocomplete(
    String query, {
    CancelToken? cancelToken,
  });
  Future<List<WatchModel>> popular();
  Future<WatchModel> detail(int watchId);
  Future<void> trackSelection(int watchId, String source);
}

class WatchRepository implements WatchCatalogRepository {
  const WatchRepository(this._dio);
  final Dio _dio;

  @override
  Future<List<WatchModel>> search(
    String query, {
    CancelToken? cancelToken,
  }) async => _guardApi(() async {
    final response = await _dio.get<dynamic>(
      '/watches/search',
      queryParameters: {'q': query},
      cancelToken: cancelToken,
    );
    return _list(
      response,
    ).map((item) => WatchModel.fromJson(item as Json)).toList();
  });

  @override
  Future<List<WatchSuggestionModel>> autocomplete(
    String query, {
    CancelToken? cancelToken,
  }) async => _guardApi(() async {
    final response = await _dio.get<dynamic>(
      '/watches/autocomplete',
      queryParameters: {'q': query},
      cancelToken: cancelToken,
    );
    return _list(
      response,
    ).map((item) => WatchSuggestionModel.fromJson(item as Json)).toList();
  });

  @override
  Future<List<WatchModel>> popular() => _guardApi(() async {
    final response = await _dio.get<dynamic>(
      '/watches',
      queryParameters: {'page_size': 4},
    );
    return _list(
      response,
    ).map((item) => WatchModel.fromJson(item as Json)).toList();
  });

  @override
  Future<WatchModel> detail(int watchId) => _guardApi(() async {
    final response = await _dio.get<dynamic>('/watches/$watchId');
    return WatchModel.fromJson(_data(response));
  });

  @override
  Future<void> trackSelection(int watchId, String source) async {
    try {
      await _dio.post<dynamic>(
        '/analytics/watch-selection',
        data: {'watch_id': watchId, 'source': source},
      );
    } on DioException {
      // Analytics must never block canonical watch navigation.
    }
  }
}

class PartRepository {
  const PartRepository(this._dio);
  final Dio _dio;

  Future<List<PartModel>> compatibleParts(
    int watchId, {
    String? category,
    List<String> materials = const [],
    List<String> colors = const [],
    List<String> styles = const [],
    List<String> braceletTypes = const [],
    List<String> subcategories = const [],
    List<String> lugWidths = const [],
    List<String> endTypes = const [],
    List<String> brands = const [],
    List<String> shapes = const [],
    List<String> coatings = const [],
    List<String> outerDiameters = const [],
    List<String> innerDiameters = const [],
    List<String> thicknesses = const [],
    List<String> springBarDiameters = const [],
    List<String> shoulderTypes = const [],
    List<String> coverageTypes = const [],
    List<String> watchModels = const [],
    List<String> marketplaces = const [],
    List<String> availability = const [],
    List<String> currencies = const [],
    bool? hasPrice,
    double? minPrice,
    double? maxPrice,
    String sort = 'RECOMMENDED',
  }) => _guardApi(() async {
    final queryParameters = <String, dynamic>{};
    if (category != null) {
      queryParameters['category'] = category;
    }
    void add(String key, List<String> values) {
      if (values.isNotEmpty) queryParameters[key] = values;
    }

    add('material', materials);
    add('color', colors);
    add('style', styles);
    add('bracelet_type', braceletTypes);
    add('subcategory', subcategories);
    add('lug_width', lugWidths);
    add('end_type', endTypes);
    add('brand', brands);
    add('shape', shapes);
    add('coating', coatings);
    add('outer_diameter', outerDiameters);
    add('inner_diameter', innerDiameters);
    add('thickness', thicknesses);
    add('spring_bar_diameter', springBarDiameters);
    add('shoulder_type', shoulderTypes);
    add('coverage_type', coverageTypes);
    add('watch_model', watchModels);
    add('marketplace', marketplaces);
    add('availability', availability);
    add('currency', currencies);
    if (hasPrice != null) queryParameters['has_price'] = hasPrice;
    if (minPrice != null) queryParameters['min_price'] = minPrice;
    if (maxPrice != null) queryParameters['max_price'] = maxPrice;
    queryParameters['sort'] = sort;
    final response = await _dio.get<dynamic>(
      '/watches/$watchId/compatible-parts',
      queryParameters: queryParameters,
    );
    return _list(response)
        .map((item) => PartModel.fromJson(item as Json))
        .where(
          (part) => const {
            'VERIFIED',
            'SPEC_MATCH',
            'LIKELY',
          }.contains(part.compatibility?.status),
        )
        .toList();
  });

  Future<PartFacetsModel> facets(int watchId, String category) =>
      _guardApi(() async {
        final response = await _dio.get<dynamic>(
          '/watches/$watchId/compatible-parts/facets',
          queryParameters: {'category': category},
        );
        return PartFacetsModel.fromJson(_data(response));
      });

  Future<PartFilterOptionsModel> filterOptions(int watchId, String category) =>
      _guardApi(() async {
        final response = await _dio.get<dynamic>(
          '/watches/$watchId/compatible-parts/filter-options',
          queryParameters: {'category': category},
        );
        return PartFilterOptionsModel.fromJson(_data(response));
      });

  Future<PartModel> detail(int partId) => _guardApi(() async {
    final response = await _dio.get<dynamic>('/parts/$partId');
    return PartModel.fromJson(_data(response));
  });

  Future<CompatibilityModel> compatibility(int partId, int watchId) =>
      _guardApi(() async {
        final response = await _dio.get<dynamic>(
          '/parts/$partId/compatibility/$watchId',
        );
        return CompatibilityModel.fromJson(_data(response));
      });

  Future<List<OfferModel>> offers(int partId) => _guardApi(() async {
    final response = await _dio.get<dynamic>('/parts/$partId/offers');
    return _list(
      response,
    ).map((item) => OfferModel.fromJson(item as Json)).toList();
  });
}

abstract interface class MyWatchesRepository {
  Set<int> load();
  Future<void> save(Set<int> watchIds);
}

class RecentWatchesRepository {
  const RecentWatchesRepository(this._preferences);
  static const _key = 'recent_watch_ids_v1';
  final SharedPreferences _preferences;

  List<int> load() => (_preferences.getStringList(_key) ?? const [])
      .map(int.tryParse)
      .whereType<int>()
      .toList();

  Future<List<int>> add(int watchId) async {
    final values = load()..remove(watchId);
    values.insert(0, watchId);
    if (values.length > 5) values.removeRange(5, values.length);
    await _preferences.setStringList(_key, values.map((id) => '$id').toList());
    return values;
  }
}

class LocalMyWatchesRepository implements MyWatchesRepository {
  const LocalMyWatchesRepository(this._preferences);
  static const _key = 'my_watch_ids_v1';
  final SharedPreferences _preferences;

  @override
  Set<int> load() => (_preferences.getStringList(_key) ?? const <String>[])
      .map(int.tryParse)
      .whereType<int>()
      .toSet();

  @override
  Future<void> save(Set<int> watchIds) => _preferences.setStringList(
    _key,
    watchIds.map((id) => '$id').toList()..sort(),
  );
}
