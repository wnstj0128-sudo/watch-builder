import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class WatchDetailScreen extends ConsumerWidget {
  const WatchDetailScreen({required this.watchId, super.key});

  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final detail = ref.watch(watchDetailProvider(watchId));
    final saved = ref.watch(myWatchesProvider).contains(watchId);
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.watchDetail)),
      body: detail.when(
        loading: () => const LoadingList(),
        error: (error, _) => ErrorView(
          error: error,
          onRetry: () => ref.invalidate(watchDetailProvider(watchId)),
        ),
        data: (watch) => ListView(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.md,
            AppSpacing.xs,
            AppSpacing.md,
            AppSpacing.xl,
          ),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.lg),
                child: Column(
                  children: [
                    if (watch.mediumImageUrl != null)
                      _WatchMediaGallery(watch: watch),
                    if (watch.primaryImage != null) ...[
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        '${l10n.imageSource}: ${watch.primaryImage!.sourceName}'
                        '${watch.primaryImage!.attributionName == null ? '' : ' · ${watch.primaryImage!.attributionName}'}',
                        textAlign: TextAlign.center,
                        style: Theme.of(
                          context,
                        ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                      ),
                    ],
                    const SizedBox(height: AppSpacing.mdLg),
                    Text(
                      watch.brand
                          .localizedName(Localizations.localeOf(context))
                          .toUpperCase(),
                      style: Theme.of(context).textTheme.labelMedium?.copyWith(
                        letterSpacing: 1.7,
                        color: AppColors.steel,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      watch.modelName,
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.headlineMedium,
                    ),
                    Text(
                      l10n.reference(watch.reference),
                      style: Theme.of(
                        context,
                      ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
                    ),
                    const SizedBox(height: AppSpacing.mdSm),
                    CompatibilityBadge(watch.status),
                    const SizedBox(height: AppSpacing.mdLg),
                    SizedBox(
                      width: double.infinity,
                      child: saved
                          ? OutlinedButton.icon(
                              onPressed: () => _toggleSaved(context, ref, true),
                              icon: const Icon(Icons.bookmark_remove_outlined),
                              label: Text(l10n.removeWatch),
                            )
                          : OutlinedButton.icon(
                              onPressed: () =>
                                  _toggleSaved(context, ref, false),
                              icon: const Icon(Icons.bookmark_add_outlined),
                              label: Text(l10n.addWatch),
                            ),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        onPressed: () {
                          ref
                              .read(currentWatchProvider.notifier)
                              .select(watch.id);
                          context.push('/watches/$watchId/parts');
                        },
                        icon: const Icon(Icons.extension_outlined),
                        label: Text(l10n.findCompatibleParts),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(l10n.keySpecifications),
            const SizedBox(height: AppSpacing.mdSm),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.sm),
                child: Column(
                  children: [
                    _SpecRow(
                      l10n.caseDiameter,
                      _mm(context, watch.specification.caseDiameter),
                    ),
                    if (watch.specification.caseLength != null)
                      _SpecRow(
                        l10n.caseLength,
                        _mm(context, watch.specification.caseLength),
                      ),
                    _SpecRow(
                      l10n.thickness,
                      _mm(context, watch.specification.caseThickness),
                    ),
                    _SpecRow(
                      l10n.lugWidth,
                      _mm(context, watch.specification.lugWidth),
                    ),
                    _SpecRow(
                      l10n.lugToLug,
                      _mm(context, watch.specification.lugToLug),
                    ),
                    _SpecRow(
                      l10n.movement,
                      watch.specification.displayMovement ?? l10n.unknown,
                    ),
                    if (watch.specification.powerReserveHours != null)
                      _SpecRow(
                        l10n.powerReserve,
                        '${watch.specification.powerReserveHours!.toStringAsFixed(watch.specification.powerReserveHours! % 1 == 0 ? 0 : 1)} h',
                      ),
                    _SpecRow(
                      l10n.waterResistance,
                      watch.specification.waterResistance == null
                          ? l10n.unknown
                          : '${watch.specification.waterResistance} m',
                    ),
                    _SpecRow(
                      l10n.caseMaterial,
                      watch.specification.caseMaterial ?? l10n.unknown,
                    ),
                    _SpecRow(
                      l10n.crystalType,
                      watch.specification.crystalType ?? l10n.unknown,
                    ),
                    _SpecRow(
                      l10n.dialColor,
                      watch.specification.dialColor ?? l10n.unknown,
                    ),
                    _SpecRow(
                      l10n.bezelType,
                      watch.specification.bezelType ?? l10n.unknown,
                    ),
                    if (watch.specification.bezelMaterial != null)
                      _SpecRow(
                        l10n.bezelMaterial,
                        watch.specification.bezelMaterial!,
                      ),
                    _SpecRow(
                      l10n.crownType,
                      watch.specification.crownType ?? l10n.unknown,
                    ),
                    if (watch.specification.weight != null)
                      _SpecRow(
                        l10n.weight,
                        '${watch.specification.weight!.toStringAsFixed(watch.specification.weight! % 1 == 0 ? 0 : 1)} g',
                      ),
                    if (watch.specification.functions != null)
                      _SpecRow(l10n.functions, watch.specification.functions!),
                  ],
                ),
              ),
            ),
            if (watch.status == 'SAMPLE') ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                l10n.sampleDataNotice,
                style: Theme.of(
                  context,
                ).textTheme.bodySmall?.copyWith(color: AppColors.unverified),
              ),
            ],
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(l10n.compatibleParts),
            const SizedBox(height: AppSpacing.mdSm),
            PartCategoryGrid(
              counts: watch.categoryCounts,
              onCategoryTap: (category) {
                ref.read(currentWatchProvider.notifier).select(watch.id);
                context.push('/watches/$watchId/parts/$category');
              },
            ),
          ],
        ),
      ),
    );
  }

  void _toggleSaved(BuildContext context, WidgetRef ref, bool wasSaved) {
    ref.read(myWatchesProvider.notifier).toggle(watchId);
    if (!wasSaved) ref.read(currentWatchProvider.notifier).select(watchId);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          wasSaved
              ? context.l10n.removedFromMyWatches
              : context.l10n.addedToMyWatches,
        ),
      ),
    );
  }

  static String _mm(BuildContext context, double? value) => value == null
      ? context.l10n.unknown
      : '${value.toStringAsFixed(value % 1 == 0 ? 0 : 1)} mm';
}

class _WatchMediaGallery extends StatefulWidget {
  const _WatchMediaGallery({required this.watch});

  final WatchModel watch;

  @override
  State<_WatchMediaGallery> createState() => _WatchMediaGalleryState();
}

class _WatchMediaGalleryState extends State<_WatchMediaGallery> {
  var _page = 0;

  @override
  Widget build(BuildContext context) {
    final media = widget.watch.approvedMedia.isNotEmpty
        ? widget.watch.approvedMedia
        : widget.watch.primaryImage == null
        ? const <MediaModel>[]
        : <MediaModel>[widget.watch.primaryImage!];
    final urls = media.isEmpty
        ? <String?>[widget.watch.mediumImageUrl]
        : media.map((item) => item.mediumUrl ?? item.imageUrl).toList();

    if (media.isEmpty && widget.watch.mediumImageUrl == null) {
      return Hero(
        tag: 'watch-${widget.watch.id}',
        child: Material(
          color: Colors.transparent,
          child: LayoutBuilder(
            builder: (context, constraints) => BrandMark(
              brandName: widget.watch.brand.localizedName(
                Localizations.localeOf(context),
              ),
              logoUrl: widget.watch.brand.logoUrl,
              width: constraints.maxWidth,
              height: 180,
            ),
          ),
        ),
      );
    }

    return Hero(
      tag: 'watch-${widget.watch.id}',
      child: Material(
        color: Colors.transparent,
        child: Column(
          children: [
            SizedBox(
              width: double.infinity,
              height: 280,
              child: ClipRRect(
                borderRadius: BorderRadius.circular(AppRadius.lg),
                child: PageView.builder(
                  itemCount: urls.length,
                  onPageChanged: (value) => setState(() => _page = value),
                  itemBuilder: (_, index) => ColoredBox(
                    color: const Color(0xFFECE8E0),
                    child: CatalogImage(
                      imageUrl: urls[index],
                      kind: CatalogImageKind.watch,
                      width: 600,
                      height: 280,
                    ),
                  ),
                ),
              ),
            ),
            if (urls.length > 1) ...[
              const SizedBox(height: AppSpacing.xs),
              Text('${_page + 1} / ${urls.length}'),
            ],
          ],
        ),
      ),
    );
  }
}

class _SpecRow extends StatelessWidget {
  const _SpecRow(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.mdSm,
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
