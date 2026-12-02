import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:watch_builder/features/parts/presentation/part_list_screen.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';
import 'package:watch_builder/shared/repositories/catalog_repositories.dart';

class _EmptyMyWatchesRepository implements MyWatchesRepository {
  @override
  Set<int> load() => <int>{};

  @override
  Future<void> save(Set<int> watchIds) async {}
}

final _watch = WatchModel.fromJson({
  'id': 1,
  'brand': {'id': 1, 'name': 'SEIKO'},
  'model_name': 'SKX007',
  'reference_number': 'SKX007K1',
  'verification_status': 'VERIFIED',
  'specification': {'lug_width_mm': 22},
});

const _facets = PartFacetsModel(
  materials: [
    FacetValueModel(value: 'Leather', count: 3),
    FacetValueModel(value: 'Rubber', count: 2),
  ],
  colors: [FacetValueModel(value: 'Black', count: 2)],
  lugWidths: [FacetValueModel(value: '22', count: 5)],
  styles: [FacetValueModel(value: 'Dive', count: 1)],
  braceletTypes: [FacetValueModel(value: 'Jubilee', count: 1)],
  subcategories: [
    FacetValueModel(value: 'CONSUMABLE', count: 1),
    FacetValueModel(value: 'SPRING_BAR', count: 2),
    FacetValueModel(value: 'WATCH_FILM', count: 1),
  ],
  currencies: [FacetValueModel(value: 'KRW', count: 2)],
  pricedPartCount: 2,
);

Widget _host({required String category, required List<PartsQuery> queries}) =>
    ProviderScope(
      overrides: [
        myWatchesRepositoryProvider.overrideWithValue(
          _EmptyMyWatchesRepository(),
        ),
        watchDetailProvider.overrideWith((ref, id) async => _watch),
        compatiblePartsProvider.overrideWith((ref, query) async {
          queries.add(query);
          return const <PartModel>[];
        }),
        partFacetsProvider.overrideWith((ref, query) async => _facets),
      ],
      child: MaterialApp(
        locale: const Locale('en'),
        supportedLocales: AppLocalizations.supportedLocales,
        localizationsDelegates: const [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        home: PartListScreen(watchId: 1, category: category),
      ),
    );

Map<String, dynamic> _filters(PartsQuery query) =>
    jsonDecode(query.filterKey) as Map<String, dynamic>;

Future<void> _selectFacet(
  WidgetTester tester,
  String filterKey,
  String value,
) async {
  await tester.tap(find.byKey(Key('filter-$filterKey')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(Key('facet-$filterKey-$value')));
  await tester.tap(find.text('Show results'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('filter bar is horizontal and sticky with server filter state', (
    tester,
  ) async {
    final queries = <PartsQuery>[];
    await tester.pumpWidget(_host(category: 'STRAP', queries: queries));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('part-filter-bar')), findsOneWidget);
    expect(
      tester
          .widget<ListView>(find.byKey(const Key('part-filter-bar')))
          .scrollDirection,
      Axis.horizontal,
    );
    await _selectFacet(tester, 'materials', 'Leather');
    expect(_filters(queries.last)['materials'], ['Leather']);
    expect(find.text('Filters 1'), findsOneWidget);
  });

  testWidgets('strap supports multiple material selections and reset', (
    tester,
  ) async {
    final queries = <PartsQuery>[];
    await tester.pumpWidget(_host(category: 'STRAP', queries: queries));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('filter-materials')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('facet-materials-Leather')));
    await tester.tap(find.byKey(const Key('facet-materials-Rubber')));
    await tester.tap(find.text('Show results'));
    await tester.pumpAndSettle();
    expect(_filters(queries.last)['materials'], ['Leather', 'Rubber']);

    await tester.tap(find.byKey(const Key('filter-reset-button')));
    await tester.pumpAndSettle();
    expect(find.text('Filters'), findsOneWidget);
    expect(find.text('Filters 2'), findsNothing);
    expect(find.text('Material  ▾'), findsOneWidget);
  });

  testWidgets('price range is sent to the server query', (tester) async {
    final queries = <PartsQuery>[];
    await tester.pumpWidget(_host(category: 'STRAP', queries: queries));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('filter-currencies')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('min-price-field')), '50');
    await tester.enterText(find.byKey(const Key('max-price-field')), '100');
    await tester.tap(find.text('Show results'));
    await tester.pumpAndSettle();

    expect(_filters(queries.last)['hasPrice'], isTrue);
    expect(_filters(queries.last)['minPrice'], 50);
    expect(_filters(queries.last)['maxPrice'], 100);
    expect(find.text('Filters 2'), findsOneWidget);
  });

  testWidgets('bracelet exposes bracelet type in a bottom sheet', (
    tester,
  ) async {
    final queries = <PartsQuery>[];
    await tester.pumpWidget(_host(category: 'BRACELET', queries: queries));
    await tester.pumpAndSettle();
    await _selectFacet(tester, 'braceletTypes', 'Jubilee');
    expect(_filters(queries.last)['braceletTypes'], ['Jubilee']);
  });

  testWidgets('other exposes spring bars as a subcategory', (tester) async {
    final queries = <PartsQuery>[];
    await tester.pumpWidget(_host(category: 'OTHER', queries: queries));
    await tester.pumpAndSettle();
    await _selectFacet(tester, 'subcategories', 'SPRING_BAR');
    expect(_filters(queries.last)['subcategories'], ['SPRING_BAR']);
  });
}
