import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:network_image_mock/network_image_mock.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';

Widget _host(Widget child) => MaterialApp(home: Scaffold(body: child));

Widget _localizedHost(Widget child) => MaterialApp(
  locale: const Locale('en'),
  supportedLocales: AppLocalizations.supportedLocales,
  localizationsDelegates: const [
    AppLocalizations.delegate,
    GlobalMaterialLocalizations.delegate,
    GlobalWidgetsLocalizations.delegate,
    GlobalCupertinoLocalizations.delegate,
  ],
  home: Scaffold(body: SizedBox(width: 320, child: child)),
);

void main() {
  testWidgets('watch image renders successfully through cached provider', (
    tester,
  ) async {
    await mockNetworkImagesFor(() async {
      await tester.pumpWidget(
        _host(
          const CatalogImage(
            imageUrl: 'https://example.com/watch.jpg',
            kind: CatalogImageKind.watch,
            width: 120,
            height: 120,
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 100));
      await tester.pump(const Duration(milliseconds: 100));
    });
    expect(find.byType(CachedNetworkImage), findsOneWidget);
    expect(find.byKey(const ValueKey('watch-image-placeholder')), findsNothing);
  });

  testWidgets('watch and part images have deterministic fallbacks', (
    tester,
  ) async {
    await tester.pumpWidget(
      _host(
        const Column(
          children: [
            CatalogImage(
              imageUrl: null,
              kind: CatalogImageKind.watch,
              width: 120,
              height: 120,
            ),
            CatalogImage(
              imageUrl: '',
              kind: CatalogImageKind.part,
              width: 120,
              height: 120,
            ),
          ],
        ),
      ),
    );
    expect(
      find.byKey(const ValueKey('watch-image-placeholder')),
      findsOneWidget,
    );
    expect(
      find.byKey(const ValueKey('part-image-placeholder')),
      findsOneWidget,
    );
  });

  testWidgets('provider-restricted product image bypasses disk cache', (
    tester,
  ) async {
    await mockNetworkImagesFor(() async {
      await tester.pumpWidget(
        _host(
          const CatalogImage(
            imageUrl: 'https://cdn.example.com/live-product.jpg',
            kind: CatalogImageKind.part,
            width: 120,
            height: 120,
            cacheAllowed: false,
          ),
        ),
      );
      await tester.pump();
    });
    expect(find.byType(Image), findsOneWidget);
    expect(find.byType(CachedNetworkImage), findsNothing);
  });

  testWidgets('search and part cards keep image layout on narrow screens', (
    tester,
  ) async {
    final watch = WatchModel.fromJson({
      'id': 1,
      'brand': {'id': 1, 'name': 'SEIKO'},
      'model_name': 'SKX007',
      'reference_number': 'SKX007K1',
      'verification_status': 'VERIFIED',
      'specification': {'case_diameter_mm': 42.5, 'lug_width_mm': 22},
    });
    final part = PartModel.fromJson({
      'id': 1,
      'name': 'Rollball 22mm Stainless Steel Bracelet for Seiko SKX007',
      'category': 'BRACELET',
      'verification_status': 'VERIFIED',
      'specification': {'width_mm': 22},
      'offer_count': 1,
      'brand': {'id': 2, 'name': 'MiLTAT'},
    });
    await tester.pumpWidget(
      _localizedHost(
        ListView(
          children: [
            WatchCard(watch: watch, onTap: () {}),
            PartCard(part: part, onTap: () {}),
          ],
        ),
      ),
    );
    await tester.pump();
    expect(tester.takeException(), isNull);
    expect(find.text('SKX007'), findsOneWidget);
    expect(find.textContaining('Rollball'), findsOneWidget);
  });
}
