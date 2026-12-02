import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';

void main() {
  test(
    'selects localized master brand names without changing canonical data',
    () {
      final brand = BrandModel.fromJson({
        'id': 1,
        'name': 'Seiko',
        'canonical_name': 'Seiko',
        'korean_name': '세이코',
        'english_name': 'Seiko',
      });
      expect(brand.localizedName(const Locale('ko')), '세이코');
      expect(brand.localizedName(const Locale('en')), 'Seiko');
    },
  );

  test('parses compatibility evidence without promoting status', () {
    final model = CompatibilityModel.fromJson({
      'watch_id': 1,
      'part_id': 2,
      'compatibility_status': 'SPEC_MATCH',
      'compatibility_score': 95,
      'verification_method': 'RULE_ENGINE',
      'notes': 'Rule based only',
      'rule_results': [
        {'label': 'Lug Width', 'status': 'passed', 'explanation': 'Matches'},
      ],
    });
    expect(model.status, 'SPEC_MATCH');
    expect(model.status, isNot('VERIFIED'));
    expect(model.rules.single.label, 'Lug Width');
  });

  test('uses approved primary media and parses evidence source', () {
    final watch = WatchModel.fromJson({
      'id': 1,
      'brand': {'id': 1, 'name': 'SEIKO'},
      'model_name': 'SKX007',
      'reference_number': 'SKX007K1',
      'verification_status': 'VERIFIED',
      'specification': null,
      'primary_image': {
        'image_url': 'https://example.com/full.jpg',
        'thumbnail_url': 'https://example.com/thumb.jpg',
        'source_type': 'LICENSED_PROVIDER',
        'source_name': 'Licensed source',
        'source_url': 'https://example.com/license',
        'rights_status': 'APPROVED',
      },
    });
    expect(watch.displayImageUrl, endsWith('full.jpg'));
    expect(watch.thumbnailUrl, endsWith('thumb.jpg'));

    final compatibility = CompatibilityModel.fromJson({
      'watch_id': 1,
      'part_id': 2,
      'compatibility_status': 'VERIFIED',
      'compatibility_score': 100,
      'verification_method': 'MANUFACTURER',
      'rule_results': <dynamic>[],
      'evidence': [
        {
          'evidence_type': 'MANUFACTURER_COMPATIBILITY',
          'source_name': 'Manufacturer',
          'source_url': 'https://example.com/product',
        },
      ],
    });
    expect(compatibility.evidence.single.sourceName, 'Manufacturer');
  });

  test('parses offer availability provenance and UTC timestamps', () {
    final offer = OfferModel.fromJson({
      'id': 3,
      'marketplace': {'name': 'Official Store'},
      'title': 'Verified product',
      'currency': 'USD',
      'stock_status': 'IN_STOCK',
      'is_sample': false,
      'redirect_url': '/r/3',
      'lifecycle_status': 'ACTIVE_URL_ONLY',
      'availability_source': 'OFFICIAL_SELLER',
      'availability_checked_at': '2026-08-19T03:00:00',
      'price_checked_at': '2026-08-19T03:10:00Z',
      'market_region': 'KR',
      'ships_to_korea': true,
      'domestic_shipping': true,
      'primary_image': {
        'image_url': 'https://cdn.example.com/product.jpg',
        'source_type': 'SELLER',
        'source_name': 'Official Store',
        'source_url': 'https://store.example.com/product',
        'rights_status': 'APPROVED_REMOTE',
        'display_allowed': true,
        'cache_allowed': false,
      },
    });

    expect(offer.lifecycleStatus, 'ACTIVE_URL_ONLY');
    expect(offer.availabilitySource, 'OFFICIAL_SELLER');
    expect(offer.availabilityCheckedAt!.isUtc, isTrue);
    expect(offer.priceCheckedAt!.isUtc, isTrue);
    expect(offer.isKoreanStore, isTrue);
    expect(offer.shipsToKorea, isTrue);
    expect(offer.primaryImage!.displayAllowed, isTrue);
    expect(offer.primaryImage!.cacheAllowed, isFalse);
  });
}
