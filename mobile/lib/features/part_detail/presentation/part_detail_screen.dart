import 'package:flutter/material.dart';
import 'package:watch_builder/core/network/purchase_launcher.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class PartDetailScreen extends ConsumerWidget {
  const PartDetailScreen({
    required this.partId,
    required this.watchId,
    super.key,
  });

  final int partId;
  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final part = ref.watch(partDetailProvider(partId));
    final watch = ref.watch(watchDetailProvider(watchId));
    final compatibility = ref.watch(
      compatibilityProvider((partId: partId, watchId: watchId)),
    );
    final offers = ref.watch(offersProvider(partId));
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.partDetail)),
      body: part.when(
        loading: () => const LoadingList(),
        error: (error, _) => ErrorView(
          error: error,
          onRetry: () => ref.invalidate(partDetailProvider(partId)),
        ),
        data: (item) {
          final category = partCategories.where(
            (entry) => entry.value == item.category,
          );
          final icon = category.isEmpty
              ? PartIconType.bezel
              : category.first.icon;
          return ListView(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.md,
              AppSpacing.xs,
              AppSpacing.md,
              AppSpacing.xl,
            ),
            children: [
              watch.when(
                loading: () => const LoadingSkeleton(height: 88),
                error: (_, _) => const SizedBox.shrink(),
                data: (_) => CurrentWatchSelector(watchId: watchId),
              ),
              const SizedBox(height: AppSpacing.mdSm),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.lg),
                  child: Column(
                    children: [
                      item.mediumImageUrl == null
                          ? Container(
                              width: 150,
                              height: 150,
                              alignment: Alignment.center,
                              decoration: BoxDecoration(
                                color: const Color(0xFFECE8E0),
                                borderRadius: BorderRadius.circular(
                                  AppRadius.lg,
                                ),
                              ),
                              child: PartCategoryIcon(type: icon, size: 76),
                            )
                          : ClipRRect(
                              borderRadius: BorderRadius.circular(AppRadius.lg),
                              child: CatalogImage(
                                imageUrl: item.mediumImageUrl,
                                kind: CatalogImageKind.part,
                                width: 260,
                                height: 260,
                                cacheAllowed:
                                    item.primaryImage?.cacheAllowed ?? true,
                              ),
                            ),
                      const SizedBox(height: AppSpacing.mdLg),
                      Text(
                        item.brand?.name.toUpperCase() ??
                            l10n.unbranded.toUpperCase(),
                        style: Theme.of(context).textTheme.labelMedium
                            ?.copyWith(
                              letterSpacing: 1.3,
                              color: AppColors.steel,
                            ),
                      ),
                      const SizedBox(height: AppSpacing.xs),
                      Text(
                        item.name,
                        textAlign: TextAlign.center,
                        style: Theme.of(context).textTheme.headlineSmall,
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      CompatibilityBadge(item.status),
                      if (item.manufacturerPartNumber != null) ...[
                        const SizedBox(height: AppSpacing.sm),
                        Text(
                          item.manufacturerPartNumber!,
                          style: Theme.of(context).textTheme.bodySmall
                              ?.copyWith(color: AppColors.steel),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: AppSpacing.lg),
              AppSectionHeader(l10n.compatibility),
              const SizedBox(height: AppSpacing.mdSm),
              watch.when(
                loading: () => const LoadingSkeleton(height: 180),
                error: (_, _) => const SizedBox.shrink(),
                data: (watchItem) => Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.currentWatchCompatibility(
                        '${watchItem.brand.localizedName(Localizations.localeOf(context))} ${watchItem.modelName}',
                      ),
                      style: Theme.of(
                        context,
                      ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    compatibility.when(
                      loading: () => const LoadingSkeleton(height: 180),
                      error: (error, _) => SizedBox(
                        height: 180,
                        child: ErrorView(
                          error: error,
                          onRetry: () => ref.invalidate(
                            compatibilityProvider((
                              partId: partId,
                              watchId: watchId,
                            )),
                          ),
                        ),
                      ),
                      data: (match) => _CompatibilityCard(match: match),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: AppSpacing.lg),
              AppSectionHeader(l10n.specifications),
              const SizedBox(height: AppSpacing.mdSm),
              Card(
                child: Column(
                  children: [
                    if (item.specification.width != null)
                      _DetailRow(
                        l10n.width,
                        _mm(context, item.specification.width),
                      ),
                    if (item.specification.material != null)
                      _DetailRow(
                        l10n.material,
                        l10n.partFilterValue(item.specification.material!),
                      ),
                    if (item.specification.color != null)
                      _DetailRow(
                        l10n.color,
                        l10n.partFilterValue(item.specification.color!),
                      ),
                    if (item.variants.any((variant) => variant.color != null))
                      _DetailRow(
                        l10n.color,
                        item.variants
                            .map((variant) => variant.color)
                            .whereType<String>()
                            .toSet()
                            .map(l10n.partFilterValue)
                            .join(' · '),
                      ),
                    if (item.specification.braceletType != null)
                      _DetailRow(
                        l10n.braceletType,
                        l10n.partFilterValue(item.specification.braceletType!),
                      ),
                    if (item.specification.style != null)
                      _DetailRow(
                        l10n.style,
                        l10n.partFilterValue(item.specification.style!),
                      ),
                    if (item.specification.shape != null)
                      _DetailRow(
                        l10n.shape,
                        l10n.partFilterValue(item.specification.shape!),
                      ),
                    if (item.specification.coating != null)
                      _DetailRow(
                        l10n.coating,
                        l10n.partFilterValue(item.specification.coating!),
                      ),
                    if (item.specification.mountingType != null)
                      _DetailRow(
                        l10n.mounting,
                        item.specification.mountingType!,
                      ),
                    if (item.specification.endType != null)
                      _DetailRow(
                        l10n.endType,
                        l10n.partFilterValue(item.specification.endType!),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: AppSpacing.lg),
              AppSectionHeader(l10n.whereToBuy),
              const SizedBox(height: AppSpacing.mdSm),
              offers.when(
                loading: () => const LoadingSkeleton(height: 180),
                error: (error, _) => SizedBox(
                  height: 180,
                  child: ErrorView(
                    error: error,
                    onRetry: () => ref.invalidate(offersProvider(partId)),
                  ),
                ),
                data: (items) => items.isEmpty
                    ? EmptyView(
                        title: l10n.noOffersYet,
                        message: l10n.noOffersMessage,
                      )
                    : _OfferSections(items: items),
              ),
            ],
          );
        },
      ),
    );
  }

  static String _mm(BuildContext context, double? value) => value == null
      ? context.l10n.unknown
      : '${value.toStringAsFixed(value % 1 == 0 ? 0 : 1)} mm';
}

class _CompatibilityCard extends StatelessWidget {
  const _CompatibilityCard({required this.match});

  final CompatibilityModel match;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.mdLg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  context.l10n.compatibility,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              CompatibilityBadge(match.status),
            ],
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(
            context.l10n.verificationMethod(context.l10n.method(match.method)),
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
          ),
          const Divider(height: AppSpacing.xl),
          ...match.rules.map(
            (rule) => Padding(
              padding: const EdgeInsets.only(bottom: AppSpacing.mdSm),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    switch (rule.status) {
                      'passed' || 'PASS' => Icons.check_circle,
                      'failed' || 'FAIL' => Icons.cancel,
                      _ => Icons.help,
                    },
                    size: 20,
                    color: switch (rule.status) {
                      'passed' || 'PASS' => AppColors.verified,
                      'failed' || 'FAIL' => Colors.red.shade700,
                      _ => AppColors.unverified,
                    },
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          context.l10n.compatibilityRuleLabel(rule.label),
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        Text(
                          context.l10n.compatibilityRuleExplanation(
                            rule.status,
                          ),
                          style: Theme.of(context).textTheme.bodySmall
                              ?.copyWith(color: AppColors.steel),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (match.notes != null && match.evidence.isEmpty)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.mdSm),
              decoration: BoxDecoration(
                color: const Color(0xFFF2EFE9),
                borderRadius: BorderRadius.circular(AppRadius.sm),
              ),
              child: Text(
                match.notes!,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
          if (match.evidence.isNotEmpty) ...[
            const Divider(height: AppSpacing.xl),
            Text(
              context.l10n.compatibilitySources,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.sm),
            ...match.evidence.map(
              (evidence) => ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.verified_outlined),
                title: Text(evidence.sourceName),
                subtitle: Text(
                  context.l10n.compatibilityEvidenceSummary(evidence.type),
                ),
                trailing: const Icon(Icons.open_in_new, size: 18),
                onTap: () => launchUrl(
                  Uri.parse(evidence.sourceUrl),
                  mode: LaunchMode.externalApplication,
                ),
              ),
            ),
          ],
        ],
      ),
    ),
  );
}

class _DetailRow extends StatelessWidget {
  const _DetailRow(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.md,
      vertical: AppSpacing.mdSm,
    ),
    child: Row(
      children: [
        Expanded(
          child: Text(
            label,
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
          ),
        ),
        Flexible(
          child: Text(
            value,
            textAlign: TextAlign.end,
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
          ),
        ),
      ],
    ),
  );
}

class _OfferCard extends StatelessWidget {
  const _OfferCard({required this.offer});

  final OfferModel offer;

  Future<void> _open(BuildContext context) async {
    final success = await openPurchaseUrl(offer.redirectUrl);
    if (!success && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(context.l10n.openMarketplaceError)),
      );
    }
  }

  String _availability(BuildContext context) => switch (offer.lifecycleStatus) {
    'ACTIVE_VERIFIED' => context.l10n.stockInStock,
    'ACTIVE_URL_ONLY' => context.l10n.sellerAvailabilityCheck,
    'OUT_OF_STOCK' => context.l10n.stockOutOfStock,
    _ => switch (offer.stockStatus) {
      'IN_STOCK' => context.l10n.stockInStock,
      'OUT_OF_STOCK' => context.l10n.stockOutOfStock,
      _ => context.l10n.stockUnknown,
    },
  };

  String _checkedAt(BuildContext context, DateTime value) {
    final elapsed = DateTime.now().difference(value.toLocal());
    if (!elapsed.isNegative && elapsed.inHours < 24) {
      return context.l10n.availabilityCheckedHours(elapsed.inHours);
    }
    return context.l10n.availabilityCheckedDate(
      DateFormat.yMd(
        Localizations.localeOf(context).toLanguageTag(),
      ).format(value.toLocal()),
    );
  }

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Row(
        children: [
          if (offer.thumbnailUrl case final imageUrl?) ...[
            ClipRRect(
              borderRadius: BorderRadius.circular(AppRadius.sm),
              child: ColoredBox(
                color: const Color(0xFFECE8E0),
                child: CatalogImage(
                  imageUrl: imageUrl,
                  kind: CatalogImageKind.part,
                  width: 64,
                  height: 64,
                  cacheAllowed: offer.primaryImage?.cacheAllowed ?? true,
                ),
              ),
            ),
            const SizedBox(width: AppSpacing.mdSm),
          ],
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Flexible(
                      child: Text(
                        offer.marketplace.name,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ),
                    if (offer.isSample) ...[
                      const SizedBox(width: AppSpacing.sm),
                      const CompatibilityBadge('SAMPLE'),
                    ],
                    if (offer.isKoreanStore) ...[
                      const SizedBox(width: AppSpacing.sm),
                      _StoreBadge(label: context.l10n.domesticShipping),
                    ] else if (offer.shipsToKorea == true) ...[
                      const SizedBox(width: AppSpacing.sm),
                      _StoreBadge(label: context.l10n.shipsToKorea),
                    ],
                  ],
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(
                  offer.title,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(
                  offer.price == null
                      ? context.l10n.priceUnavailable
                      : formatPrice(context, offer.price!, offer.currency),
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                Text(
                  offer.isSample
                      ? context.l10n.samplePriceNotice
                      : offer.freshness == 'STALE'
                      ? context.l10n.sellerAvailabilityCheck
                      : _availability(context),
                  style: Theme.of(
                    context,
                  ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                ),
                if ((offer.availabilityCheckedAt ?? offer.lastCheckedAt)
                    case final checkedAt?) ...[
                  const SizedBox(height: AppSpacing.xs),
                  Text(
                    _checkedAt(context, checkedAt),
                    style: Theme.of(
                      context,
                    ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                  ),
                ],
                if (offer.lastCheckedAt != null) ...[
                  if (DateTime.now()
                          .difference(
                            (offer.priceCheckedAt ?? offer.lastCheckedAt!)
                                .toLocal(),
                          )
                          .inHours >
                      24)
                    Text(
                      context.l10n.priceMayBeOutdated,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: AppColors.unverified,
                      ),
                    ),
                ],
              ],
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          FilledButton(
            onPressed: offer.lifecycleStatus == 'OUT_OF_STOCK'
                ? null
                : () => _open(context),
            child: Text(context.l10n.buy),
          ),
        ],
      ),
    ),
  );
}

class _OfferSections extends StatelessWidget {
  const _OfferSections({required this.items});

  final List<OfferModel> items;

  @override
  Widget build(BuildContext context) {
    final korean = items.where((item) => item.isKoreanStore).toList();
    final international = items.where((item) => !item.isKoreanStore).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (korean.isNotEmpty) ...[
          Text(
            context.l10n.koreanStores,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          ...korean.map(_offerPadding),
        ],
        if (international.isNotEmpty) ...[
          if (korean.isNotEmpty) const SizedBox(height: AppSpacing.mdSm),
          Text(
            context.l10n.internationalStores,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          ...international.map(_offerPadding),
        ],
      ],
    );
  }

  Widget _offerPadding(OfferModel offer) => Padding(
    padding: const EdgeInsets.only(bottom: AppSpacing.mdSm),
    child: _OfferCard(offer: offer),
  );
}

class _StoreBadge extends StatelessWidget {
  const _StoreBadge({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.sm,
      vertical: AppSpacing.xs,
    ),
    decoration: BoxDecoration(
      color: AppColors.verified.withValues(alpha: 0.10),
      borderRadius: BorderRadius.circular(AppRadius.sm),
    ),
    child: Text(
      label,
      style: Theme.of(context).textTheme.labelSmall?.copyWith(
        color: AppColors.verified,
        fontWeight: FontWeight.w600,
      ),
    ),
  );
}
