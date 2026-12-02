import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final popular = ref.watch(popularWatchesProvider);
    final saved = ref.watch(myWatchesProvider).toList()..sort();
    final currentWatchId = ref.watch(effectiveCurrentWatchIdProvider);
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.appTitle),
        actions: [
          IconButton(
            tooltip: l10n.searchWatches,
            onPressed: () => context.go('/search'),
            icon: const Icon(Icons.search),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(popularWatchesProvider);
          if (currentWatchId != null) {
            ref.invalidate(watchDetailProvider(currentWatchId));
          }
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.md,
            AppSpacing.xs,
            AppSpacing.md,
            AppSpacing.xl,
          ),
          children: [
            _HeaderCard(
              hasWatch: currentWatchId != null,
              savedCount: saved.length,
            ),
            const SizedBox(height: AppSpacing.md),
            Semantics(
              button: true,
              label: l10n.searchWatches,
              child: InkWell(
                onTap: () => context.go('/search'),
                borderRadius: BorderRadius.circular(AppRadius.md),
                child: InputDecorator(
                  decoration: InputDecoration(
                    prefixIcon: const Icon(Icons.search),
                    hintText: l10n.watchSearchHint,
                  ),
                  child: Text(
                    l10n.watchSearchHint,
                    style: Theme.of(
                      context,
                    ).textTheme.bodyLarge?.copyWith(color: AppColors.steel),
                  ),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(
              l10n.yourWatches,
              action: TextButton(
                onPressed: () => context.go('/my-watches'),
                child: Text(l10n.viewAll),
              ),
            ),
            const SizedBox(height: AppSpacing.mdSm),
            if (saved.isEmpty)
              _NoSavedWatchesCard(onAdd: () => context.go('/search'))
            else
              _SavedWatchPreview(watchId: currentWatchId ?? saved.first),
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(l10n.exploreParts),
            const SizedBox(height: AppSpacing.mdSm),
            if (currentWatchId == null)
              EmptyView(
                title: l10n.selectWatchFirst,
                message: l10n.homeMessageEmpty,
                action: FilledButton.icon(
                  onPressed: () => context.go('/search'),
                  icon: const Icon(Icons.search),
                  label: Text(l10n.searchWatches),
                ),
              )
            else
              _HomePartExplorer(watchId: currentWatchId),
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(l10n.popularWatches),
            const SizedBox(height: AppSpacing.mdSm),
            popular.when(
              loading: () => const Column(
                children: [
                  LoadingSkeleton(),
                  SizedBox(height: AppSpacing.mdSm),
                  LoadingSkeleton(),
                ],
              ),
              error: (error, _) => SizedBox(
                height: 220,
                child: ErrorView(
                  error: error,
                  onRetry: () => ref.invalidate(popularWatchesProvider),
                ),
              ),
              data: (items) => Column(
                children: items
                    .map(
                      (watch) => Padding(
                        padding: const EdgeInsets.only(bottom: AppSpacing.mdSm),
                        child: WatchCard(
                          watch: watch,
                          onTap: () => context.push('/watches/${watch.id}'),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HeaderCard extends StatelessWidget {
  const _HeaderCard({required this.hasWatch, required this.savedCount});

  final bool hasWatch;
  final int savedCount;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(AppSpacing.lg),
    decoration: BoxDecoration(
      color: AppColors.ink,
      borderRadius: BorderRadius.circular(AppRadius.lg),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          context.l10n.homeEyebrow,
          style: Theme.of(context).textTheme.labelMedium?.copyWith(
            color: AppColors.accent,
            letterSpacing: 1.2,
          ),
        ),
        const SizedBox(height: AppSpacing.sm),
        Text(
          hasWatch ? context.l10n.homeTitleSaved : context.l10n.homeTitleEmpty,
          style: Theme.of(
            context,
          ).textTheme.headlineSmall?.copyWith(color: Colors.white),
        ),
        const SizedBox(height: AppSpacing.sm),
        Text(
          hasWatch
              ? context.l10n.homeMessageSaved
              : context.l10n.homeMessageEmpty,
          style: Theme.of(
            context,
          ).textTheme.bodyMedium?.copyWith(color: const Color(0xFFC7CBD0)),
        ),
        if (hasWatch) ...[
          const SizedBox(height: AppSpacing.mdSm),
          Text(
            context.l10n.savedWatchCount(savedCount),
            style: Theme.of(
              context,
            ).textTheme.bodySmall?.copyWith(color: const Color(0xFFC7CBD0)),
          ),
        ],
      ],
    ),
  );
}

class _NoSavedWatchesCard extends StatelessWidget {
  const _NoSavedWatchesCard({required this.onAdd});

  final VoidCallback onAdd;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.mdLg),
      child: Row(
        children: [
          const Icon(Icons.watch_outlined, color: AppColors.steel),
          const SizedBox(width: AppSpacing.mdSm),
          Expanded(child: Text(context.l10n.noWatchesAdded)),
          TextButton(onPressed: onAdd, child: Text(context.l10n.addAWatch)),
        ],
      ),
    ),
  );
}

class _SavedWatchPreview extends ConsumerWidget {
  const _SavedWatchPreview({required this.watchId});

  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(watchDetailProvider(watchId))
      .when(
        loading: () => const LoadingSkeleton(),
        error: (error, _) => SizedBox(
          height: 180,
          child: ErrorView(
            error: error,
            onRetry: () => ref.invalidate(watchDetailProvider(watchId)),
          ),
        ),
        data: (watch) => WatchCard(
          watch: watch,
          onTap: () => context.push('/watches/$watchId'),
          quickActionLabel: context.l10n.findCompatibleParts,
          onQuickAction: () => context.push('/watches/$watchId/parts'),
        ),
      );
}

class _HomePartExplorer extends ConsumerWidget {
  const _HomePartExplorer({required this.watchId});

  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(watchDetailProvider(watchId))
      .when(
        loading: () => const LoadingSkeleton(height: 280),
        error: (error, _) => SizedBox(
          height: 220,
          child: ErrorView(
            error: error,
            onRetry: () => ref.invalidate(watchDetailProvider(watchId)),
          ),
        ),
        data: (watch) => Column(
          children: [
            CurrentWatchSelector(watchId: watchId),
            const SizedBox(height: AppSpacing.mdSm),
            PartCategoryGrid(
              counts: watch.categoryCounts,
              onCategoryTap: (category) =>
                  context.push('/watches/$watchId/parts/$category'),
            ),
          ],
        ),
      );
}
