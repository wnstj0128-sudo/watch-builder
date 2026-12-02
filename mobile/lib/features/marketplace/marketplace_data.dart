import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class MarketplaceListingModel {
  const MarketplaceListingModel({
    required this.id,
    required this.marketplace,
    required this.title,
    required this.purchaseUrl,
    required this.compatibility,
    required this.freshness,
    this.imageUrl,
    this.price,
    this.currency,
    this.seller,
    this.checkedAt,
    this.availability = 'UNKNOWN',
  });

  final int id;
  final String marketplace, title, compatibility, freshness, availability;
  final String? purchaseUrl, imageUrl, currency, seller;
  final double? price;
  final DateTime? checkedAt;

  factory MarketplaceListingModel.fromJson(Map<String, dynamic> json) =>
      MarketplaceListingModel(
        id: (json['listing_id'] as num).toInt(),
        marketplace: json['marketplace'] as String,
        title: json['title'] as String,
        // The server resolves affiliate first. Preserve its exact URL.
        purchaseUrl: json['purchase_url'] as String?,
        imageUrl: json['image_url'] as String?,
        price: double.tryParse('${json['price']}'),
        currency: json['currency'] as String?,
        seller: json['seller'] as String?,
        compatibility: json['compatibility_status'] as String? ?? 'UNKNOWN',
        freshness: json['freshness'] as String? ?? 'STALE',
        availability: json['availability'] as String? ?? 'UNKNOWN',
        checkedAt: DateTime.tryParse('${json['last_checked_at']}'),
      );
}

class MarketplaceResults {
  const MarketplaceResults({
    required this.providers,
    required this.items,
    this.groupedByCurrency = false,
  });
  final Map<String, String> providers;
  final List<MarketplaceListingModel> items;
  final bool groupedByCurrency;

  factory MarketplaceResults.fromJson(Map<String, dynamic> json) =>
      MarketplaceResults(
        providers: (json['providers'] as Map<String, dynamic>).map(
          (key, value) => MapEntry(key, '$value'),
        ),
        items: (json['results'] as List<dynamic>)
            .map(
              (item) => MarketplaceListingModel.fromJson(
                item as Map<String, dynamic>,
              ),
            )
            .toList(),
        groupedByCurrency: json['price_sort_grouped_by_currency'] == true,
      );
}

typedef MarketplaceQuery = ({int watchId, String partType, String filterKey});

class MarketplaceRepository {
  const MarketplaceRepository(this.dio);
  final Dio dio;

  Future<MarketplaceResults> search(
    MarketplaceQuery query, {
    CancelToken? cancelToken,
  }) async {
    final response = await dio.get<Map<String, dynamic>>(
      '/watches/${query.watchId}/marketplace',
      queryParameters: {
        'part_type': query.partType,
        'limit': 100,
        ...jsonDecode(query.filterKey) as Map<String, dynamic>,
      },
      cancelToken: cancelToken,
      options: Options(receiveTimeout: const Duration(seconds: 35)),
    );
    return MarketplaceResults.fromJson(
      response.data!['data'] as Map<String, dynamic>,
    );
  }

  Future<String?> recordClick(
    int watchId,
    String partType,
    MarketplaceListingModel listing,
  ) async {
    try {
      final response = await dio.post<Map<String, dynamic>>(
        '/marketplace/listings/${listing.id}/click',
        data: {'watch_id': watchId, 'part_type': partType},
        options: Options(
          sendTimeout: const Duration(seconds: 3),
          receiveTimeout: const Duration(seconds: 3),
        ),
      );
      return (response.data!['data'] as Map<String, dynamic>)['purchase_url']
          as String?;
    } on DioException catch (error) {
      // Respect an explicit server rejection of an ended/incompatible listing.
      if (error.response != null && error.response!.statusCode! < 500) {
        return null;
      }
      return listing.purchaseUrl;
    } catch (_) {
      return listing.purchaseUrl;
    }
  }
}

final marketplaceRepositoryProvider = Provider(
  (ref) => MarketplaceRepository(ref.watch(dioProvider)),
);

final marketplaceResultsProvider = FutureProvider.autoDispose
    .family<MarketplaceResults, MarketplaceQuery>((ref, query) {
      final token = CancelToken();
      ref.onDispose(token.cancel);
      return ref
          .watch(marketplaceRepositoryProvider)
          .search(query, cancelToken: token);
    });
