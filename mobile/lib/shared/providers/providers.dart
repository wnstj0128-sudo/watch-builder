import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/core/localization/locale_controller.dart';
import 'package:watch_builder/core/network/api_client.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/repositories/catalog_repositories.dart';

final sharedPreferencesProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError(),
);

class AppLanguageNotifier extends Notifier<AppLanguage> {
  late LanguagePreferences _preferences;

  @override
  AppLanguage build() {
    _preferences = LanguagePreferences(ref.watch(sharedPreferencesProvider));
    return _preferences.load();
  }

  Future<void> setLanguage(AppLanguage language) async {
    state = language;
    await _preferences.save(language);
  }
}

final appLanguageProvider = NotifierProvider<AppLanguageNotifier, AppLanguage>(
  AppLanguageNotifier.new,
);
final dioProvider = Provider<Dio>((ref) {
  final dio = buildDio();
  ref.onDispose(dio.close);
  return dio;
});
final watchRepositoryProvider = Provider<WatchCatalogRepository>(
  (ref) => WatchRepository(ref.watch(dioProvider)),
);
final partRepositoryProvider = Provider(
  (ref) => PartRepository(ref.watch(dioProvider)),
);
final myWatchesRepositoryProvider = Provider<MyWatchesRepository>(
  (ref) => LocalMyWatchesRepository(ref.watch(sharedPreferencesProvider)),
);

enum WatchSearchPhase { idle, loading, success, empty, error, timeout }

class WatchSearchState {
  const WatchSearchState({
    this.query = '',
    this.phase = WatchSearchPhase.idle,
    this.suggestions = const [],
    this.results = const [],
    this.showSuggestions = false,
    this.error,
  });

  final String query;
  final WatchSearchPhase phase;
  final List<WatchSuggestionModel> suggestions;
  final List<WatchModel> results;
  final bool showSuggestions;
  final Object? error;

  WatchSearchState copyWith({
    String? query,
    WatchSearchPhase? phase,
    List<WatchSuggestionModel>? suggestions,
    List<WatchModel>? results,
    bool? showSuggestions,
    Object? error,
    bool clearError = false,
  }) => WatchSearchState(
    query: query ?? this.query,
    phase: phase ?? this.phase,
    suggestions: suggestions ?? this.suggestions,
    results: results ?? this.results,
    showSuggestions: showSuggestions ?? this.showSuggestions,
    error: clearError ? null : error ?? this.error,
  );
}

class RecentWatchesNotifier extends Notifier<List<int>> {
  late RecentWatchesRepository _repository;
  @override
  List<int> build() {
    _repository = RecentWatchesRepository(ref.watch(sharedPreferencesProvider));
    return _repository.load();
  }

  Future<void> add(int watchId) async => state = await _repository.add(watchId);
}

final recentWatchesProvider =
    NotifierProvider<RecentWatchesNotifier, List<int>>(
      RecentWatchesNotifier.new,
    );

class WatchSearchController extends Notifier<WatchSearchState> {
  Timer? _debounce;
  CancelToken? _cancelToken;
  int _queryVersion = 0;
  late WatchCatalogRepository _repository;

  @override
  WatchSearchState build() {
    _repository = ref.watch(watchRepositoryProvider);
    ref.onDispose(() {
      _queryVersion++;
      _debounce?.cancel();
      _cancelToken?.cancel('Search controller disposed');
    });
    return const WatchSearchState();
  }

  void queryChanged(String value) {
    final query = value.trim();
    final version = ++_queryVersion;
    _debounce?.cancel();
    _cancelToken?.cancel('Superseded by a newer query');
    _cancelToken = null;
    if (query.isEmpty) {
      state = const WatchSearchState();
      return;
    }
    if (query.length < 2) {
      state = WatchSearchState(query: query);
      return;
    }
    state = WatchSearchState(
      query: query,
      phase: WatchSearchPhase.loading,
      showSuggestions: true,
    );
    _debounce = Timer(
      const Duration(milliseconds: 300),
      () => _loadSuggestions(query, version),
    );
  }

  Future<void> _loadSuggestions(String query, int version) async {
    final token = CancelToken();
    _cancelToken = token;
    try {
      final suggestions = await _repository.autocomplete(
        query,
        cancelToken: token,
      );
      if (version != _queryVersion) return;
      state = state.copyWith(
        suggestions: suggestions,
        phase: suggestions.isEmpty
            ? WatchSearchPhase.empty
            : WatchSearchPhase.success,
        showSuggestions: true,
        clearError: true,
      );
    } catch (error) {
      if (version != _queryVersion || _isCancelled(error)) return;
      state = state.copyWith(
        phase: _isTimeout(error)
            ? WatchSearchPhase.timeout
            : WatchSearchPhase.error,
        suggestions: const [],
        showSuggestions: true,
        error: error,
      );
    } finally {
      if (version == _queryVersion && state.phase == WatchSearchPhase.loading) {
        state = state.copyWith(
          phase: WatchSearchPhase.error,
          error: const ApiException(ApiExceptionKind.request),
        );
      }
      if (identical(_cancelToken, token)) _cancelToken = null;
    }
  }

  Future<void> submit([String? value]) async {
    final query = (value ?? state.query).trim();
    if (query.isEmpty) {
      clear();
      return;
    }
    _debounce?.cancel();
    _cancelToken?.cancel('Superseded by submitted search');
    final token = CancelToken();
    _cancelToken = token;
    final version = ++_queryVersion;
    state = WatchSearchState(query: query, phase: WatchSearchPhase.loading);
    try {
      final results = await _repository.search(query, cancelToken: token);
      if (version != _queryVersion) return;
      state = state.copyWith(
        results: results,
        phase: results.isEmpty
            ? WatchSearchPhase.empty
            : WatchSearchPhase.success,
        clearError: true,
      );
    } catch (error) {
      if (version != _queryVersion || _isCancelled(error)) return;
      state = state.copyWith(
        phase: _isTimeout(error)
            ? WatchSearchPhase.timeout
            : WatchSearchPhase.error,
        error: error,
      );
    } finally {
      if (version == _queryVersion && state.phase == WatchSearchPhase.loading) {
        state = state.copyWith(
          phase: WatchSearchPhase.error,
          error: const ApiException(ApiExceptionKind.request),
        );
      }
      if (identical(_cancelToken, token)) _cancelToken = null;
    }
  }

  void clear() {
    _queryVersion++;
    _debounce?.cancel();
    _cancelToken?.cancel('Search cleared');
    _cancelToken = null;
    state = const WatchSearchState();
  }

  void dismissSuggestions() => state = state.copyWith(showSuggestions: false);

  void showCurrentSuggestions() {
    if (state.query.length >= 2 && state.suggestions.isNotEmpty) {
      state = state.copyWith(showSuggestions: true);
    }
  }

  Future<void> recordSelection(int watchId, {String source = 'SEARCH'}) async {
    await ref.read(recentWatchesProvider.notifier).add(watchId);
    unawaited(_repository.trackSelection(watchId, source));
  }

  static bool _isTimeout(Object error) =>
      error is ApiException && error.kind == ApiExceptionKind.timeout;
  static bool _isCancelled(Object error) =>
      error is ApiException && error.kind == ApiExceptionKind.cancelled ||
      error is DioException && error.type == DioExceptionType.cancel;
}

final watchSearchControllerProvider =
    NotifierProvider.autoDispose<WatchSearchController, WatchSearchState>(
      WatchSearchController.new,
    );
final popularWatchesProvider = FutureProvider<List<WatchModel>>(
  (ref) => ref.watch(watchRepositoryProvider).popular(),
);
final watchDetailProvider = FutureProvider.family<WatchModel, int>(
  (ref, id) => ref.watch(watchRepositoryProvider).detail(id),
);

typedef PartsQuery = ({
  int watchId,
  String? category,
  String filterKey,
  String sort,
});
final compatiblePartsProvider =
    FutureProvider.family<List<PartModel>, PartsQuery>((ref, query) {
      final filters = jsonDecode(query.filterKey) as Map<String, dynamic>;
      List<String> values(String key) =>
          (filters[key] as List<dynamic>? ?? const []).cast<String>();
      return ref
          .watch(partRepositoryProvider)
          .compatibleParts(
            query.watchId,
            category: query.category,
            materials: values('materials'),
            colors: values('colors'),
            styles: values('styles'),
            braceletTypes: values('braceletTypes'),
            subcategories: values('subcategories'),
            lugWidths: values('lugWidths'),
            endTypes: values('endTypes'),
            brands: values('brands'),
            shapes: values('shapes'),
            coatings: values('coatings'),
            outerDiameters: values('outerDiameters'),
            innerDiameters: values('innerDiameters'),
            thicknesses: values('thicknesses'),
            springBarDiameters: values('springBarDiameters'),
            shoulderTypes: values('shoulderTypes'),
            coverageTypes: values('coverageTypes'),
            watchModels: values('watchModels'),
            marketplaces: values('marketplaces'),
            availability: values('availability'),
            currencies: values('currencies'),
            hasPrice: filters['hasPrice'] as bool?,
            minPrice: (filters['minPrice'] as num?)?.toDouble(),
            maxPrice: (filters['maxPrice'] as num?)?.toDouble(),
            sort: query.sort,
          );
    });
typedef PartFilterQuery = ({int watchId, String category});
final partFacetsProvider =
    FutureProvider.family<PartFacetsModel, PartFilterQuery>(
      (ref, query) => ref
          .watch(partRepositoryProvider)
          .facets(query.watchId, query.category),
    );
final partFilterOptionsProvider =
    FutureProvider.family<PartFilterOptionsModel, PartFilterQuery>(
      (ref, query) => ref
          .watch(partRepositoryProvider)
          .filterOptions(query.watchId, query.category),
    );
final partDetailProvider = FutureProvider.family<PartModel, int>(
  (ref, id) => ref.watch(partRepositoryProvider).detail(id),
);
typedef CompatibilityQuery = ({int partId, int watchId});
final compatibilityProvider =
    FutureProvider.family<CompatibilityModel, CompatibilityQuery>(
      (ref, query) => ref
          .watch(partRepositoryProvider)
          .compatibility(query.partId, query.watchId),
    );
final offersProvider = FutureProvider.family<List<OfferModel>, int>(
  (ref, id) => ref.watch(partRepositoryProvider).offers(id),
);

class MyWatchesNotifier extends Notifier<Set<int>> {
  late MyWatchesRepository _repository;
  @override
  Set<int> build() {
    _repository = ref.watch(myWatchesRepositoryProvider);
    return _repository.load();
  }

  void toggle(int watchId) {
    final next = {...state};
    next.contains(watchId) ? next.remove(watchId) : next.add(watchId);
    state = next;
    unawaited(_repository.save(next));
  }
}

final myWatchesProvider = NotifierProvider<MyWatchesNotifier, Set<int>>(
  MyWatchesNotifier.new,
);

class CurrentWatchNotifier extends Notifier<int?> {
  @override
  int? build() => null;

  void select(int watchId) => state = watchId;
}

final currentWatchProvider = NotifierProvider<CurrentWatchNotifier, int?>(
  CurrentWatchNotifier.new,
);

final effectiveCurrentWatchIdProvider = Provider<int?>((ref) {
  final saved = ref.watch(myWatchesProvider);
  final selected = ref.watch(currentWatchProvider);
  if (selected != null && saved.contains(selected)) return selected;
  if (saved.isEmpty) return null;
  final sorted = saved.toList()..sort();
  return sorted.first;
});
