import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:watch_builder/core/network/purchase_launcher.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/features/marketplace/marketplace_data.dart';
import 'package:watch_builder/features/parts/presentation/part_list_screen.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

String marketplaceText(BuildContext context, String ko, String en) =>
    Localizations.localeOf(context).languageCode == 'ko' ? ko : en;

class PartResultsScreen extends StatelessWidget {
  const PartResultsScreen({
    required this.watchId,
    required this.category,
    super.key,
  });
  final int watchId;
  final String category;

  @override
  Widget build(BuildContext context) => DefaultTabController(
    length: 2,
    child: Scaffold(
      appBar: AppBar(
        title: Text(context.l10n.partCategory(category)),
        bottom: TabBar(
          tabs: [
            const Tab(text: 'Marketplace'),
            Tab(text: marketplaceText(context, '등록된 호환 부품', 'Catalog parts')),
          ],
        ),
      ),
      body: TabBarView(
        children: [
          MarketplaceScreen(watchId: watchId, partType: category),
          PartListScreen(watchId: watchId, category: category),
        ],
      ),
    ),
  );
}

class MarketplaceScreen extends ConsumerStatefulWidget {
  const MarketplaceScreen({
    required this.watchId,
    required this.partType,
    super.key,
  });
  final int watchId;
  final String partType;

  @override
  ConsumerState<MarketplaceScreen> createState() => _MarketplaceScreenState();
}

class _MarketplaceScreenState extends ConsumerState<MarketplaceScreen> {
  final Map<String, dynamic> _filters = {'sort': 'RECOMMENDED'};

  MarketplaceQuery get query => (
    watchId: widget.watchId,
    partType: widget.partType,
    filterKey: jsonEncode(_filters),
  );

  void _select(String key, String? value) => setState(() {
    if (value == null || value.isEmpty) {
      _filters.remove(key);
    } else {
      _filters[key] = value;
    }
    if (key == 'currency') {
      _filters.remove('min_price');
      _filters.remove('max_price');
    }
  });

  Widget _choice(String key, String label, Map<String, String> options) =>
      SizedBox(
        width: 165,
        child: DropdownButtonFormField<String>(
          key: ValueKey('market-filter-$key-${_filters[key]}'),
          initialValue: _filters[key] as String? ?? '',
          isExpanded: true,
          decoration: InputDecoration(
            labelText: label,
            border: const OutlineInputBorder(),
            isDense: true,
          ),
          items: options.entries
              .map(
                (e) => DropdownMenuItem(
                  value: e.key,
                  child: Text(e.value, overflow: TextOverflow.ellipsis),
                ),
              )
              .toList(),
          onChanged: (value) => _select(key, value),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final result = ref.watch(marketplaceResultsProvider(query));
    final watch = ref.watch(watchDetailProvider(widget.watchId));
    String t(String ko, String en) => marketplaceText(context, ko, en);
    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(marketplaceResultsProvider(query));
      },
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          watch.maybeWhen(
            data: (w) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${w.brand.name} · ${w.reference}',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                if ((w.categoryCounts[widget.partType] ?? 0) == 0)
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Text(
                      t(
                        '현재 검증된 호환 부품 데이터가 없습니다. Marketplace에서 후보 상품을 검색합니다.',
                        'No verified parts are registered for this category. Searching marketplace candidates.',
                      ),
                    ),
                  ),
              ],
            ),
            orElse: () => const SizedBox.shrink(),
          ),
          const SizedBox(height: 12),
          Text(
            t(
              '판매자 설명을 기준으로 찾은 후보입니다. 구매 전 모델·규격·재고를 확인하세요.',
              'Candidates are evaluated from seller descriptions. Check model, dimensions and stock before buying.',
            ),
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            runSpacing: 12,
            children: [
              _choice('marketplace', t('판매처', 'Marketplace'), {
                '': t('전체', 'All'),
                'ALIEXPRESS': 'AliExpress',
                'EBAY': 'eBay',
                'AMAZON': 'Amazon',
                'COUPANG': 'Coupang',
              }),
              _choice('sort', t('정렬', 'Sort'), {
                'RECOMMENDED': t('추천순', 'Recommended'),
                'PRICE_ASC': t('가격 낮은순', 'Price: low first'),
                'PRICE_DESC': t('가격 높은순', 'Price: high first'),
                'COMPATIBILITY': t('호환성 높은순', 'Compatibility'),
              }),
              _choice('compatibility_status', t('호환성', 'Compatibility'), {
                '': t('전체 후보', 'All candidates'),
                'CONFIRMED': t('확인된 호환', 'Confirmed'),
                'PROBABLE': t('호환 가능성 높음', 'Probable'),
                'UNKNOWN': t('추가 확인 필요', 'Unknown'),
              }),
              _choice('material', t('재질', 'Material'), {
                '': t('전체', 'All'),
                'stainless steel': t('스테인리스', 'Stainless steel'),
                'rubber': t('고무', 'Rubber'),
                'leather': t('가죽', 'Leather'),
                'nylon': t('나일론', 'Nylon'),
                'silicone': t('실리콘', 'Silicone'),
                'sapphire': t('사파이어', 'Sapphire'),
                'ceramic': t('세라믹', 'Ceramic'),
                'titanium': t('티타늄', 'Titanium'),
              }),
              _choice('color', t('색상', 'Color'), {
                '': t('전체', 'All'),
                'black': t('검정', 'Black'),
                'blue': t('파랑', 'Blue'),
                'silver': t('실버', 'Silver'),
                'gold': t('골드', 'Gold'),
                'green': t('초록', 'Green'),
                'white': t('흰색', 'White'),
                'red': t('빨강', 'Red'),
                'brown': t('갈색', 'Brown'),
              }),
              _choice('currency', t('통화', 'Currency'), {
                '': t('전체', 'All'),
                'USD': 'USD',
                'KRW': 'KRW',
                'EUR': 'EUR',
                'GBP': 'GBP',
              }),
              OutlinedButton(
                onPressed: _priceRange,
                child: Text(t('가격 범위', 'Price range')),
              ),
              if (_filters.length > 1)
                TextButton(
                  onPressed: () => setState(() {
                    _filters
                      ..clear()
                      ..['sort'] = 'RECOMMENDED';
                  }),
                  child: Text(t('초기화', 'Reset')),
                ),
            ],
          ),
          const SizedBox(height: 20),
          result.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (error, _) => ErrorView(
              error: error,
              onRetry: () => ref.invalidate(marketplaceResultsProvider(query)),
            ),
            data: (data) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ...data.providers.entries.map(
                  (e) => Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      '${e.key.toUpperCase()} · ${_status(e.value)}',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ),
                ),
                if (data.groupedByCurrency)
                  Text(
                    t(
                      '환율 변환 없이 통화별로 가격을 정렬합니다.',
                      'Prices are grouped by currency; no exchange conversion.',
                    ),
                  ),
                const SizedBox(height: 12),
                if (data.items.isEmpty)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 30),
                    child: Text(
                      t(
                        '표시할 상품이 없습니다. 판매처 상태와 필터를 확인해 주세요.',
                        'No listings to display. Check marketplace availability and filters.',
                      ),
                    ),
                  ),
                ...data.items.map(
                  (listing) => MarketplaceListingCard(
                    listing: listing,
                    onPurchase: () async {
                      final url = await ref
                          .read(marketplaceRepositoryProvider)
                          .recordClick(
                            widget.watchId,
                            widget.partType,
                            listing,
                          );
                      return openPurchaseUrl(url);
                    },
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  String _status(String value) {
    final texts = <String, (String, String)>{
      'OK': ('조회 완료', 'Available'),
      'NOT_CONFIGURED': ('아직 연결되지 않은 판매처', 'Not connected'),
      'NOT_IMPLEMENTED': ('연동 준비 중', 'Integration pending'),
      'TEMPORARY_ERROR': ('일시적으로 조회할 수 없음', 'Temporarily unavailable'),
      'AUTH_ERROR': ('판매처 연결 확인 필요', 'Connection needs attention'),
      'RATE_LIMITED': ('잠시 후 다시 조회 가능', 'Rate limited; try later'),
      'PARTIAL': ('일부 결과만 조회됨', 'Partial results'),
      'REFRESHING': ('갱신 중 · 잠시 후 새로고침', 'Refreshing; refresh again shortly'),
    };
    final text = texts[value] ?? ('조회 상태 확인 필요', 'Status unavailable');
    return marketplaceText(context, text.$1, text.$2);
  }

  Future<void> _priceRange() async {
    var min = '${_filters['min_price'] ?? ''}';
    var max = '${_filters['max_price'] ?? ''}';
    final selected = _filters['currency'];
    final currency = selected is String && selected.isNotEmpty
        ? selected
        : 'USD';
    final applied = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(
          '${marketplaceText(context, '가격 범위', 'Price range')} ($currency)',
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextFormField(
              initialValue: min,
              onChanged: (value) => min = value,
              keyboardType: TextInputType.number,
              decoration: InputDecoration(
                labelText: marketplaceText(context, '최소 가격', 'Minimum'),
              ),
            ),
            TextFormField(
              initialValue: max,
              onChanged: (value) => max = value,
              keyboardType: TextInputType.number,
              decoration: InputDecoration(
                labelText: marketplaceText(context, '최대 가격', 'Maximum'),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(marketplaceText(context, '적용', 'Apply')),
          ),
        ],
      ),
    );
    if (applied == true && mounted) {
      final lower = double.tryParse(min);
      final upper = double.tryParse(max);
      if ((lower == null || lower >= 0) &&
          (upper == null || upper >= 0) &&
          (lower == null || upper == null || lower <= upper)) {
        setState(() {
          _filters['currency'] = currency;
          _filters.remove('min_price');
          _filters.remove('max_price');
          if (lower != null) _filters['min_price'] = lower;
          if (upper != null) _filters['max_price'] = upper;
        });
      }
    }
  }
}

class MarketplaceListingCard extends StatefulWidget {
  const MarketplaceListingCard({
    required this.listing,
    required this.onPurchase,
    super.key,
  });
  final MarketplaceListingModel listing;
  final Future<bool> Function() onPurchase;

  @override
  State<MarketplaceListingCard> createState() => _MarketplaceListingCardState();
}

class _MarketplaceListingCardState extends State<MarketplaceListingCard> {
  bool _opening = false;

  Future<void> _open() async {
    setState(() => _opening = true);
    var success = false;
    try {
      success = await widget.onPurchase();
    } catch (_) {
      /* Display the same recoverable error. */
    }
    if (!mounted) return;
    setState(() => _opening = false);
    if (!success) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            marketplaceText(
              context,
              '구매 페이지를 열 수 없습니다. 다시 시도해 주세요.',
              'Could not open the purchase page. Please try again.',
            ),
          ),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final item = widget.listing;
    String t(String ko, String en) => marketplaceText(context, ko, en);
    final compatibility = switch (item.compatibility) {
      'CONFIRMED' => t('확인된 호환', 'Confirmed compatibility'),
      'PROBABLE' => t('호환 가능성 높음', 'Probable compatibility'),
      _ => t('추가 확인 필요', 'Fitment unknown'),
    };
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SizedBox(
              height: 180,
              child: CatalogImage(
                imageUrl: item.imageUrl,
                kind: CatalogImageKind.part,
                width: 300,
                height: 180,
                cacheAllowed: false,
              ),
            ),
            const SizedBox(height: 12),
            Text(item.title, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Text(
              item.price == null
                  ? t('가격 확인 필요', 'Check seller for price')
                  : '${item.currency ?? ''} ${NumberFormat('#,##0.##').format(item.price)}',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            Text(
              '${item.marketplace}${item.seller == null ? '' : ' · ${item.seller}'}',
            ),
            Text(compatibility),
            Text(
              item.freshness == 'STALE'
                  ? t(
                      '오래된 판매 정보 · 현재 가격과 재고는 판매처에서 확인',
                      'Stale listing · verify current price and stock with seller',
                    )
                  : item.availability == 'AVAILABLE'
                  ? t('최근 재고 확인됨', 'Stock recently checked')
                  : t(
                      '최근 검색된 상품 · 재고는 판매처에서 확인',
                      'Recently found · check stock with seller',
                    ),
            ),
            if (item.checkedAt != null)
              Text(
                '${t('확인 시각', 'Checked')}: ${DateFormat('yyyy-MM-dd HH:mm').format(item.checkedAt!.toLocal())}',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            const SizedBox(height: 12),
            FilledButton.icon(
              key: ValueKey('purchase-${item.id}'),
              onPressed:
                  _opening ||
                      item.purchaseUrl == null ||
                      item.availability == 'UNAVAILABLE'
                  ? null
                  : _open,
              icon: const Icon(Icons.open_in_new),
              label: Text(_opening ? t('여는 중…', 'Opening…') : t('구매하기', 'Buy')),
            ),
          ],
        ),
      ),
    );
  }
}
