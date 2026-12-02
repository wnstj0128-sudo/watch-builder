import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:watch_builder/core/network/api_client.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

enum PartIconType { strap, bracelet, bezel, crystal, other }

class PartCategoryDefinition {
  const PartCategoryDefinition(this.value, this.icon);

  final String value;
  final PartIconType icon;
}

const partCategories = <PartCategoryDefinition>[
  PartCategoryDefinition('STRAP', PartIconType.strap),
  PartCategoryDefinition('BRACELET', PartIconType.bracelet),
  PartCategoryDefinition('BEZEL', PartIconType.bezel),
  PartCategoryDefinition('CRYSTAL', PartIconType.crystal),
  PartCategoryDefinition('OTHER', PartIconType.other),
];

class AppSectionHeader extends StatelessWidget {
  const AppSectionHeader(this.title, {super.key, this.action});

  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Row(
    crossAxisAlignment: CrossAxisAlignment.center,
    children: [
      Expanded(
        child: Text(title, style: Theme.of(context).textTheme.titleLarge),
      ),
      ?action,
    ],
  );
}

typedef SectionHeader = AppSectionHeader;

class WatchImage extends StatelessWidget {
  const WatchImage({super.key, this.imageUrl, this.size = 88});

  final String? imageUrl;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
    width: size,
    height: size,
    clipBehavior: Clip.antiAlias,
    decoration: BoxDecoration(
      color: const Color(0xFFECE8E0),
      borderRadius: BorderRadius.circular(AppRadius.md),
    ),
    child: CatalogImage(
      imageUrl: imageUrl,
      kind: CatalogImageKind.watch,
      width: size,
      height: size,
    ),
  );
}

class BrandMark extends StatelessWidget {
  const BrandMark({
    required this.brandName,
    super.key,
    this.logoUrl,
    this.width = 88,
    this.height = 88,
  });

  final String brandName;
  final String? logoUrl;
  final double width;
  final double height;

  Widget _textFallback(BuildContext context) => Padding(
    padding: const EdgeInsets.all(AppSpacing.sm),
    child: FittedBox(
      fit: BoxFit.scaleDown,
      child: Text(
        brandName.toUpperCase(),
        maxLines: 2,
        textAlign: TextAlign.center,
        style: Theme.of(context).textTheme.titleMedium?.copyWith(
          letterSpacing: 1.1,
          fontWeight: FontWeight.w700,
          color: AppColors.ink,
        ),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final url = logoUrl;
    return Container(
      width: width,
      height: height,
      alignment: Alignment.center,
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: const Color(0xFFF3F0EA),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: url == null || url.isEmpty
          ? _textFallback(context)
          : CachedNetworkImage(
              imageUrl: url,
              width: width,
              height: height,
              fit: BoxFit.contain,
              memCacheWidth: (width * MediaQuery.devicePixelRatioOf(context))
                  .round(),
              placeholder: (_, _) => const Center(
                child: SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
              ),
              errorWidget: (_, _, _) => _textFallback(context),
            ),
    );
  }
}

class WatchVisual extends StatelessWidget {
  const WatchVisual({required this.watch, super.key, this.size = 88});

  final WatchModel watch;
  final double size;

  @override
  Widget build(BuildContext context) {
    if (watch.thumbnailUrl case final imageUrl?) {
      return WatchImage(imageUrl: imageUrl, size: size);
    }
    // Missing watch imagery consumes no card space; identity/spec text is primary.
    return const SizedBox.shrink();
  }
}

enum CatalogImageKind { watch, part }

class CatalogImage extends StatelessWidget {
  const CatalogImage({
    required this.imageUrl,
    required this.kind,
    required this.width,
    required this.height,
    super.key,
    this.fit = BoxFit.contain,
    this.cacheAllowed = true,
  });

  final String? imageUrl;
  final CatalogImageKind kind;
  final double width;
  final double height;
  final BoxFit fit;
  final bool cacheAllowed;

  Widget _fallback() => Icon(
    kind == CatalogImageKind.watch
        ? Icons.watch_outlined
        : Icons.extension_outlined,
    key: ValueKey('${kind.name}-image-placeholder'),
    size: math.min(width, height) * .46,
    color: AppColors.steel,
  );

  @override
  Widget build(BuildContext context) {
    final url = imageUrl;
    if (url == null || url.isEmpty) return Center(child: _fallback());
    if (!cacheAllowed) {
      return Image.network(
        url,
        width: width,
        height: height,
        fit: fit,
        cacheWidth: null,
        frameBuilder: (context, child, frame, wasSynchronouslyLoaded) =>
            wasSynchronouslyLoaded || frame != null
            ? child
            : const Center(
                child: SizedBox.square(
                  key: ValueKey('catalog-image-loading'),
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
              ),
        errorBuilder: (_, _, _) => Center(child: _fallback()),
      );
    }
    return CachedNetworkImage(
      imageUrl: url,
      width: width,
      height: height,
      fit: fit,
      memCacheWidth: (width * MediaQuery.devicePixelRatioOf(context)).round(),
      placeholder: (_, _) => const Center(
        child: SizedBox.square(
          key: ValueKey('catalog-image-loading'),
          dimension: 20,
          child: CircularProgressIndicator(strokeWidth: 2),
        ),
      ),
      errorWidget: (_, _, _) => Center(child: _fallback()),
    );
  }
}

typedef WatchPlaceholder = WatchImage;

class CompatibilityBadge extends StatelessWidget {
  const CompatibilityBadge(this.status, {super.key});

  final String status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status) {
      'VERIFIED' => AppColors.verified,
      'SPEC_MATCH' => AppColors.specMatch,
      'LIKELY' => AppColors.likely,
      'INCOMPATIBLE' => Colors.red.shade700,
      _ => AppColors.unverified,
    };
    final label = context.l10n.compatibilityStatus(status);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .1),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: Theme.of(context).textTheme.labelMedium?.copyWith(
          color: color,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

typedef StatusBadge = CompatibilityBadge;

class WatchCard extends StatelessWidget {
  const WatchCard({
    required this.watch,
    required this.onTap,
    super.key,
    this.trailing,
    this.quickActionLabel,
    this.onQuickAction,
  });

  final WatchModel watch;
  final VoidCallback onTap;
  final Widget? trailing;
  final String? quickActionLabel;
  final VoidCallback? onQuickAction;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final diameter = watch.specification.caseDiameter == null
        ? l10n.unknown
        : '${_compactNumber(watch.specification.caseDiameter!)} mm';
    final lug = watch.specification.lugWidth == null
        ? l10n.unknown
        : '${_compactNumber(watch.specification.lugWidth!)} mm';
    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Column(
            children: [
              Row(
                children: [
                  WatchVisual(watch: watch),
                  const SizedBox(width: AppSpacing.md),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          watch.brand
                              .localizedName(Localizations.localeOf(context))
                              .toUpperCase(),
                          style: Theme.of(context).textTheme.labelSmall
                              ?.copyWith(
                                letterSpacing: 1.2,
                                color: AppColors.steel,
                              ),
                        ),
                        const SizedBox(height: AppSpacing.xs),
                        Text(
                          watch.modelName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                        Text(
                          l10n.referenceShort(watch.reference),
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                        const SizedBox(height: AppSpacing.sm),
                        Text(
                          l10n.watchSpecsSummary(
                            diameter,
                            lug,
                            watch.specification.movement ?? l10n.unknown,
                          ),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: Theme.of(context).textTheme.bodySmall
                              ?.copyWith(color: AppColors.steel),
                        ),
                      ],
                    ),
                  ),
                  trailing ?? const Icon(Icons.chevron_right),
                ],
              ),
              if (quickActionLabel != null && onQuickAction != null) ...[
                const SizedBox(height: AppSpacing.mdSm),
                const Divider(height: 1),
                SizedBox(
                  width: double.infinity,
                  child: TextButton.icon(
                    onPressed: onQuickAction,
                    icon: const Icon(Icons.extension_outlined),
                    label: Text(quickActionLabel!),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class PartCategoryCard extends StatelessWidget {
  const PartCategoryCard({
    required this.category,
    required this.count,
    required this.onTap,
    super.key,
  });

  final PartCategoryDefinition category;
  final int count;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Card(
    child: InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            PartCategoryIcon(type: category.icon),
            const SizedBox(height: AppSpacing.mdSm),
            Text(
              context.l10n.partCategory(category.value),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(
              context.l10n.compatibleCount(count),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(
                context,
              ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
            ),
          ],
        ),
      ),
    ),
  );
}

class PartCategoryGrid extends StatelessWidget {
  const PartCategoryGrid({
    required this.counts,
    required this.onCategoryTap,
    super.key,
  });

  final Map<String, int> counts;
  final ValueChanged<String> onCategoryTap;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) {
      final ratio = constraints.maxWidth < 360 ? 1.05 : 1.18;
      return GridView.builder(
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        itemCount: partCategories.length,
        gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
          crossAxisCount: 2,
          childAspectRatio: ratio,
          crossAxisSpacing: AppSpacing.mdSm,
          mainAxisSpacing: AppSpacing.mdSm,
        ),
        itemBuilder: (_, index) {
          final category = partCategories[index];
          return PartCategoryCard(
            category: category,
            count: counts[category.value] ?? 0,
            onTap: () => onCategoryTap(category.value),
          );
        },
      );
    },
  );
}

class PartCard extends StatelessWidget {
  const PartCard({required this.part, required this.onTap, super.key});

  final PartModel part;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final category = partCategories.where(
      (item) => item.value == part.category,
    );
    final icon = category.isEmpty ? PartIconType.bezel : category.first.icon;
    final specifications = <String>[
      if (part.specification.material case final value?)
        context.l10n.partFilterValue(value),
      if (part.specification.width case final value?)
        '${value.toStringAsFixed(value % 1 == 0 ? 0 : 1)}mm',
      if (part.specification.braceletType case final value?)
        context.l10n.partFilterValue(value),
      if (part.specification.style case final value?)
        context.l10n.partFilterValue(value),
    ];
    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Row(
            children: [
              Container(
                width: 82,
                height: 82,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: const Color(0xFFECE8E0),
                  borderRadius: BorderRadius.circular(AppRadius.sm),
                ),
                clipBehavior: Clip.antiAlias,
                child: part.thumbnailUrl == null
                    ? PartCategoryIcon(type: icon, size: 48)
                    : CatalogImage(
                        imageUrl: part.thumbnailUrl,
                        kind: CatalogImageKind.part,
                        width: 82,
                        height: 82,
                        cacheAllowed: part.primaryImage?.cacheAllowed ?? true,
                      ),
              ),
              const SizedBox(width: AppSpacing.mdSm),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      (part.brand?.name ?? part.manufacturer)?.toUpperCase() ??
                          context.l10n.unbranded.toUpperCase(),
                      style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        letterSpacing: 1,
                        color: AppColors.steel,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      part.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    CompatibilityBadge(
                      part.compatibility?.status ?? 'UNVERIFIED',
                    ),
                    if (specifications.isNotEmpty) ...[
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        specifications.take(3).join(' · '),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(
                          context,
                        ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                      ),
                    ],
                    const SizedBox(height: AppSpacing.sm),
                    Text(
                      part.lowestPrice == null
                          ? (part.offerCount == 0
                                ? context.l10n.noPricedOffers
                                : context.l10n.priceUnavailableWithSellers(
                                    part.offerCount,
                                  ))
                          : context.l10n.fromPrice(
                              formatPrice(
                                context,
                                part.lowestPrice!,
                                part.currency,
                              ),
                              part.offerCount,
                            ),
                      style: Theme.of(
                        context,
                      ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right),
            ],
          ),
        ),
      ),
    );
  }
}

class CurrentWatchSelector extends ConsumerWidget {
  const CurrentWatchSelector({
    required this.watchId,
    super.key,
    this.showHeading = true,
  });

  final int watchId;
  final bool showHeading;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final savedIds = ref.watch(myWatchesProvider).toList()..sort();
    return ref
        .watch(watchDetailProvider(watchId))
        .when(
          loading: () => const SizedBox(height: 72, child: LoadingSkeleton()),
          error: (_, _) => const SizedBox.shrink(),
          data: (watch) => Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(AppRadius.md),
              border: Border.all(color: const Color(0xFFE6E2DA)),
            ),
            child: Row(
              children: [
                WatchVisual(watch: watch, size: 44),
                const SizedBox(width: AppSpacing.mdSm),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (showHeading)
                        Text(
                          context.l10n.currentWatch,
                          style: Theme.of(context).textTheme.labelMedium
                              ?.copyWith(color: AppColors.steel),
                        ),
                      Text(
                        '${watch.brand.localizedName(Localizations.localeOf(context))} ${watch.modelName}',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ],
                  ),
                ),
                TextButton(
                  onPressed: () => savedIds.length > 1
                      ? _showWatchSheet(context, ref, savedIds)
                      : context.go('/search'),
                  child: Text(context.l10n.changeWatch),
                ),
              ],
            ),
          ),
        );
  }

  Future<void> _showWatchSheet(
    BuildContext context,
    WidgetRef ref,
    List<int> ids,
  ) => showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    builder: (context) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          AppSpacing.md,
          0,
          AppSpacing.md,
          AppSpacing.lg,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              context.l10n.selectWatch,
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: AppSpacing.mdSm),
            ...ids.map(
              (id) => _WatchOption(
                watchId: id,
                selected: id == watchId,
                onTap: () {
                  ref.read(currentWatchProvider.notifier).select(id);
                  Navigator.pop(context);
                },
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class _WatchOption extends ConsumerWidget {
  const _WatchOption({
    required this.watchId,
    required this.selected,
    required this.onTap,
  });

  final int watchId;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(watchDetailProvider(watchId))
      .when(
        loading: () => const ListTile(title: LinearProgressIndicator()),
        error: (_, _) => ListTile(title: Text('Watch #$watchId'), onTap: onTap),
        data: (watch) => ListTile(
          contentPadding: EdgeInsets.zero,
          leading: WatchVisual(watch: watch, size: 48),
          title: Text(
            '${watch.brand.localizedName(Localizations.localeOf(context))} ${watch.modelName}',
          ),
          subtitle: Text(context.l10n.referenceShort(watch.reference)),
          trailing: selected
              ? const Icon(Icons.check, color: AppColors.verified)
              : null,
          onTap: onTap,
        ),
      );
}

class PartCategoryIcon extends StatelessWidget {
  const PartCategoryIcon({required this.type, super.key, this.size = 44});

  final PartIconType type;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
    width: size,
    height: size,
    padding: EdgeInsets.all(size * .18),
    decoration: BoxDecoration(
      color: AppColors.accent.withValues(alpha: .12),
      borderRadius: BorderRadius.circular(AppRadius.sm),
    ),
    child: CustomPaint(painter: _PartIconPainter(type)),
  );
}

class _PartIconPainter extends CustomPainter {
  const _PartIconPainter(this.type);

  final PartIconType type;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = AppColors.accent
      ..style = PaintingStyle.stroke
      ..strokeWidth = math.max(1.7, size.shortestSide * .065)
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final w = size.width;
    final h = size.height;
    switch (type) {
      case PartIconType.strap:
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(w * .35, 0, w * .3, h),
            Radius.circular(w * .08),
          ),
          paint,
        );
        canvas.drawCircle(Offset(w * .5, h * .24), w * .035, paint);
        canvas.drawCircle(Offset(w * .5, h * .76), w * .035, paint);
        break;
      case PartIconType.bracelet:
        for (var i = 0; i < 3; i++) {
          final top = h * (.04 + i * .31);
          canvas.drawRRect(
            RRect.fromRectAndRadius(
              Rect.fromLTWH(w * .18, top, w * .64, h * .25),
              Radius.circular(w * .08),
            ),
            paint,
          );
          canvas.drawLine(
            Offset(w * .4, top),
            Offset(w * .4, top + h * .25),
            paint,
          );
          canvas.drawLine(
            Offset(w * .6, top),
            Offset(w * .6, top + h * .25),
            paint,
          );
        }
        break;
      case PartIconType.bezel:
        canvas.drawCircle(Offset(w / 2, h / 2), w * .4, paint);
        canvas.drawCircle(Offset(w / 2, h / 2), w * .27, paint);
        canvas.drawLine(Offset(w / 2, h * .1), Offset(w / 2, h * .21), paint);
        break;
      case PartIconType.crystal:
        canvas.drawOval(
          Rect.fromLTWH(w * .12, h * .2, w * .76, h * .62),
          paint,
        );
        canvas.drawArc(
          Rect.fromLTWH(w * .22, h * .3, w * .45, h * .28),
          math.pi,
          math.pi * .7,
          false,
          paint,
        );
        break;
      case PartIconType.other:
        canvas.drawCircle(Offset(w * .28, h * .3), w * .1, paint);
        canvas.drawCircle(Offset(w * .72, h * .3), w * .1, paint);
        canvas.drawCircle(Offset(w * .28, h * .7), w * .1, paint);
        canvas.drawCircle(Offset(w * .72, h * .7), w * .1, paint);
        canvas.drawLine(
          Offset(w * .38, h * .3),
          Offset(w * .62, h * .3),
          paint,
        );
        canvas.drawLine(
          Offset(w * .38, h * .7),
          Offset(w * .62, h * .7),
          paint,
        );
        canvas.drawLine(
          Offset(w * .28, h * .4),
          Offset(w * .28, h * .6),
          paint,
        );
        canvas.drawLine(
          Offset(w * .72, h * .4),
          Offset(w * .72, h * .6),
          paint,
        );
        break;
    }
  }

  @override
  bool shouldRepaint(covariant _PartIconPainter oldDelegate) =>
      oldDelegate.type != type;
}

class LoadingSkeleton extends StatefulWidget {
  const LoadingSkeleton({super.key, this.height = 112});

  final double height;

  @override
  State<LoadingSkeleton> createState() => _LoadingSkeletonState();
}

class _LoadingSkeletonState extends State<LoadingSkeleton>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
    opacity: Tween<double>(begin: .35, end: .8).animate(_controller),
    child: Container(
      height: widget.height,
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
    ),
  );
}

class LoadingList extends StatelessWidget {
  const LoadingList({super.key});

  @override
  Widget build(BuildContext context) => ListView.separated(
    padding: const EdgeInsets.all(AppSpacing.md),
    itemCount: 5,
    separatorBuilder: (_, _) => const SizedBox(height: AppSpacing.mdSm),
    itemBuilder: (_, _) => const LoadingSkeleton(),
  );
}

class ErrorView extends StatelessWidget {
  const ErrorView({required this.onRetry, super.key, this.message, this.error});

  final VoidCallback onRetry;
  final String? message;
  final Object? error;

  @override
  Widget build(BuildContext context) {
    final effectiveMessage =
        message ??
        switch (error) {
          ApiException(kind: ApiExceptionKind.connection) =>
            context.l10n.connectionError,
          ApiException(kind: ApiExceptionKind.timeout) =>
            context.l10n.timeoutError,
          ApiException(detail: final detail?) => detail,
          _ => context.l10n.loadError,
        };
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.cloud_off_outlined,
              size: 52,
              color: AppColors.steel,
            ),
            const SizedBox(height: AppSpacing.md),
            Text(effectiveMessage, textAlign: TextAlign.center),
            const SizedBox(height: AppSpacing.md),
            FilledButton.tonal(
              onPressed: onRetry,
              child: Text(context.l10n.retry),
            ),
          ],
        ),
      ),
    );
  }
}

class EmptyView extends StatelessWidget {
  const EmptyView({
    required this.title,
    required this.message,
    super.key,
    this.action,
  });

  final String title;
  final String message;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(
            Icons.watch_later_outlined,
            size: 52,
            color: AppColors.steel,
          ),
          const SizedBox(height: AppSpacing.md),
          Text(
            title,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            message,
            textAlign: TextAlign.center,
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
          ),
          if (action != null) ...[
            const SizedBox(height: AppSpacing.mdLg),
            action!,
          ],
        ],
      ),
    ),
  );
}

String formatPrice(BuildContext context, double price, String? currency) {
  final code = currency ?? 'KRW';
  if (code == 'KRW') {
    return NumberFormat.currency(
      locale: 'ko_KR',
      symbol: '₩',
      decimalDigits: 0,
    ).format(price);
  }
  return NumberFormat.currency(name: code, decimalDigits: 2).format(price);
}

String _compactNumber(double value) =>
    value % 1 == 0 ? value.toStringAsFixed(0) : value.toStringAsFixed(1);
