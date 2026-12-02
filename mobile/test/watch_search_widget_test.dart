import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/features/watch_detail/presentation/watch_detail_screen.dart';
import 'package:watch_builder/features/watch_search/presentation/watch_search_screen.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';
import 'package:watch_builder/shared/repositories/catalog_repositories.dart';

WatchModel _genericWatch({int id = 7}) => WatchModel.fromJson({
  'id': id,
  'brand': {'id': 2, 'name': 'CASIO'},
  'collection': 'G-SHOCK',
  'model_name': 'GA-2100-1A1',
  'reference_number': 'GA-2100-1A1',
  'verification_status': 'SAMPLE',
  'data_completeness': 'PARTIAL',
  'approved_media': <dynamic>[],
  'specification': {
    'case_diameter_mm': 45.4,
    'case_thickness_mm': 11.8,
    'water_resistance_m': 200,
    'case_material': 'Resin',
    'movement': {
      'manufacturer': 'CASIO',
      'caliber': 'Module 5611',
      'movement_type': 'Quartz',
    },
  },
});

class _WidgetRepository implements WatchCatalogRepository {
  var searchCalls = 0;
  var autocompleteCalls = 0;
  String? selectionSource;

  @override
  Future<List<WatchSuggestionModel>> autocomplete(
    String query, {
    CancelToken? cancelToken,
  }) async {
    autocompleteCalls++;
    return const [
      WatchSuggestionModel(
        id: 7,
        brand: 'CASIO',
        modelName: 'GA-2100-1A1',
        reference: 'GA-2100-1A1',
        status: 'SAMPLE',
      ),
    ];
  }

  @override
  Future<WatchModel> detail(int watchId) async => _genericWatch(id: watchId);

  @override
  Future<List<WatchModel>> popular() async => [];

  @override
  Future<List<WatchModel>> search(
    String query, {
    CancelToken? cancelToken,
  }) async {
    searchCalls++;
    return [_genericWatch()];
  }

  @override
  Future<void> trackSelection(int watchId, String source) async {
    selectionSource = source;
  }
}

Future<void> _pumpApp(
  WidgetTester tester,
  _WidgetRepository repository, {
  String initialLocation = '/search',
}) async {
  SharedPreferences.setMockInitialValues({});
  final preferences = await SharedPreferences.getInstance();
  final router = GoRouter(
    initialLocation: initialLocation,
    routes: [
      GoRoute(path: '/search', builder: (_, _) => const WatchSearchScreen()),
      GoRoute(
        path: '/watches/:id',
        builder: (_, state) =>
            WatchDetailScreen(watchId: int.parse(state.pathParameters['id']!)),
      ),
    ],
  );
  addTearDown(router.dispose);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        sharedPreferencesProvider.overrideWithValue(preferences),
        watchRepositoryProvider.overrideWithValue(repository),
      ],
      child: MaterialApp.router(
        locale: const Locale('en'),
        routerConfig: router,
        supportedLocales: AppLocalizations.supportedLocales,
        localizationsDelegates: const [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
      ),
    ),
  );
  await tester.pump();
}

void main() {
  testWidgets(
    'autocomplete dropdown opens and canonical suggestion navigates',
    (tester) async {
      final repository = _WidgetRepository();
      await _pumpApp(tester, repository);

      await tester.enterText(
        find.byKey(const ValueKey('watch-search-field')),
        'GA',
      );
      await tester.pump(const Duration(milliseconds: 310));
      await tester.pump();
      expect(
        find.byKey(const ValueKey('watch-autocomplete-dropdown')),
        findsOneWidget,
      );
      expect(find.textContaining('GA-2100-1A1'), findsWidgets);

      await tester.tap(find.byKey(const ValueKey('watch-suggestion-7')));
      await tester.pumpAndSettle();
      expect(find.text('Watch Detail'), findsOneWidget);
      expect(find.text('CASIO'), findsWidgets);
      expect(repository.searchCalls, 0);
      expect(repository.selectionSource, 'AUTOCOMPLETE');
    },
  );

  testWidgets('keyboard submit renders results and clear returns to idle', (
    tester,
  ) async {
    final repository = _WidgetRepository();
    await _pumpApp(tester, repository);
    final field = find.byKey(const ValueKey('watch-search-field'));

    await tester.enterText(field, 'GA-2100');
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pump();
    expect(find.byKey(const ValueKey('watch-search-results')), findsOneWidget);
    expect(repository.searchCalls, 1);

    await tester.tap(find.byKey(const ValueKey('watch-search-clear')));
    await tester.pump();
    expect(find.text('Search by model or reference'), findsOneWidget);
  });

  testWidgets('generic detail renders nullable specs and media fallback', (
    tester,
  ) async {
    await _pumpApp(tester, _WidgetRepository(), initialLocation: '/watches/7');
    await tester.pumpAndSettle();

    expect(find.textContaining('GA-2100-1A1'), findsWidgets);
    await tester.scrollUntilVisible(
      find.text('CASIO Module 5611'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('CASIO Module 5611'), findsOneWidget);
    expect(find.text('45.4 mm'), findsOneWidget);
    expect(find.text('CASIO'), findsWidgets);
    expect(tester.takeException(), isNull);
  });
}
