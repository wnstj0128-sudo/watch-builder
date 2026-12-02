import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:watch_builder/core/network/purchase_launcher.dart';
import 'package:watch_builder/features/marketplace/marketplace_data.dart';
import 'package:watch_builder/features/marketplace/marketplace_screen.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

// All products below are isolated test fixtures, never runtime seed data.
final listing = MarketplaceListingModel.fromJson({
  'listing_id': 42,
  'marketplace': 'EBAY',
  'title': '22mm Bracelet for Seiko SKX007',
  'price': 19.99,
  'currency': 'USD',
  'purchase_url': 'https://www.ebay.com/itm/test-only?campid=test',
  'compatibility_status': 'PROBABLE',
  'freshness': 'ACTIVE',
  'last_checked_at': '2026-09-09T00:00:00Z',
});

class _Adapter implements HttpClientAdapter {
  _Adapter(this.body, {this.status = 200});
  final String body;
  final int status;
  RequestOptions? last;
  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    last = options;
    return ResponseBody.fromString(
      body,
      status,
      headers: {
        Headers.contentTypeHeader: ['application/json'],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  test(
    'purchase preserves affiliate URL and external application mode',
    () async {
      Uri? launched;
      LaunchMode? mode;
      expect(
        await openPurchaseUrl(
          listing.purchaseUrl,
          launcher: (uri, requestedMode) async {
            launched = uri;
            mode = requestedMode;
            return true;
          },
        ),
        isTrue,
      );
      expect(launched.toString(), listing.purchaseUrl);
      expect(mode, LaunchMode.externalApplication);
    },
  );

  test('direct purchase URL is supported', () async {
    expect(
      await openPurchaseUrl(
        'https://www.ebay.com/itm/test-only',
        launcher: (uri, mode) async => uri.query.isEmpty,
      ),
      isTrue,
    );
  });

  test('external launch failure and exceptions are recoverable', () async {
    expect(
      await openPurchaseUrl(
        listing.purchaseUrl,
        launcher: (_, _) async => false,
      ),
      isFalse,
    );
    expect(
      await openPurchaseUrl(
        listing.purchaseUrl,
        launcher: (_, _) async => throw StateError('test failure'),
      ),
      isFalse,
    );
  });

  test('invalid or absent purchase URLs never launch', () async {
    for (final value in [
      null,
      '',
      'javascript:alert(1)',
      'https://user:pass@ebay.com/test',
    ]) {
      expect(
        await openPurchaseUrl(
          value,
          launcher: (_, _) async => throw StateError('must not launch'),
        ),
        isFalse,
      );
    }
  });

  test(
    'listing parses null image and missing price without inventing values',
    () {
      expect(listing.imageUrl, isNull);
      final noPrice = MarketplaceListingModel.fromJson({
        'listing_id': 1,
        'marketplace': 'EBAY',
        'title': 'Test fixture',
      });
      expect(noPrice.price, isNull);
      expect(noPrice.purchaseUrl, isNull);
      expect(noPrice.compatibility, 'UNKNOWN');
      expect(noPrice.freshness, 'STALE');
    },
  );

  test(
    'repository sends watch category and filters to integrated endpoint',
    () async {
      final adapter = _Adapter(
        '{"data":{"providers":{"ebay":"NOT_CONFIGURED"},"results":[]}}',
      );
      final dio = Dio(BaseOptions(baseUrl: 'https://api.example.test/api/v1'))
        ..httpClientAdapter = adapter;
      final result = await MarketplaceRepository(dio).search((
        watchId: 3,
        partType: 'BEZEL',
        filterKey: '{"sort":"PRICE_ASC","marketplace":"EBAY"}',
      ));
      expect(adapter.last!.path, '/watches/3/marketplace');
      expect(adapter.last!.queryParameters['part_type'], 'BEZEL');
      expect(adapter.last!.queryParameters['marketplace'], 'EBAY');
      expect(result.providers['ebay'], 'NOT_CONFIGURED');
      expect(result.items, isEmpty);
    },
  );

  test('click tracking passes context and uses resolved purchase URL', () async {
    final adapter = _Adapter(
      '{"data":{"purchase_url":"https://www.ebay.com/itm/test-only?campid=latest"}}',
    );
    final dio = Dio(BaseOptions(baseUrl: 'https://api.example.test/api/v1'))
      ..httpClientAdapter = adapter;
    final url = await MarketplaceRepository(
      dio,
    ).recordClick(1, 'BRACELET', listing);
    expect(url, endsWith('campid=latest'));
    expect(adapter.last!.data, {'watch_id': 1, 'part_type': 'BRACELET'});
    expect(adapter.last!.path, '/marketplace/listings/42/click');
  });

  test(
    'explicit listing unavailable response prevents external launch',
    () async {
      final dio = Dio(BaseOptions(baseUrl: 'https://api.example.test/api/v1'))
        ..httpClientAdapter = _Adapter('{}', status: 410);
      expect(
        await MarketplaceRepository(dio).recordClick(1, 'BRACELET', listing),
        isNull,
      );
    },
  );

  testWidgets(
    'listing image null uses fallback and buy launches without crash',
    (tester) async {
      var clicked = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: MarketplaceListingCard(
                listing: listing,
                onPurchase: () async {
                  clicked = true;
                  return true;
                },
              ),
            ),
          ),
        ),
      );
      expect(
        find.byKey(const ValueKey('part-image-placeholder')),
        findsOneWidget,
      );
      expect(find.text('Probable compatibility'), findsOneWidget);
      await tester.ensureVisible(find.byKey(const ValueKey('purchase-42')));
      await tester.tap(find.byKey(const ValueKey('purchase-42')));
      await tester.pumpAndSettle();
      expect(clicked, isTrue);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('failed purchase shows an error instead of crashing', (
    tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: MarketplaceListingCard(
              listing: listing,
              onPurchase: () async => throw StateError('test'),
            ),
          ),
        ),
      ),
    );
    await tester.ensureVisible(find.byKey(const ValueKey('purchase-42')));
    await tester.tap(find.byKey(const ValueKey('purchase-42')));
    await tester.pumpAndSettle();
    expect(
      find.text('Could not open the purchase page. Please try again.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'marketplace screen works for image-free watch with zero catalog parts',
    (tester) async {
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            watchDetailProvider.overrideWith(
              (ref, id) async => WatchModel.fromJson({
                'id': 1,
                'brand': {'id': 1, 'name': 'Seiko'},
                'model_name': 'SKX007',
                'reference_number': 'SKX007K1',
                'verification_status': 'VERIFIED',
              }),
            ),
            marketplaceResultsProvider.overrideWith(
              (ref, query) async => const MarketplaceResults(
                providers: {
                  'aliexpress': 'NOT_CONFIGURED',
                  'ebay': 'TEMPORARY_ERROR',
                },
                items: [],
              ),
            ),
          ],
          child: const MaterialApp(
            home: Scaffold(
              body: MarketplaceScreen(watchId: 1, partType: 'BEZEL'),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        find.textContaining('No verified parts are registered'),
        findsOneWidget,
      );
      expect(find.text('ALIEXPRESS · Not connected'), findsOneWidget);
      expect(find.text('EBAY · Temporarily unavailable'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
