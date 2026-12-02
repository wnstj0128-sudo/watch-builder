import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class PartCategoriesScreen extends ConsumerWidget {
  const PartCategoriesScreen({required this.watchId, super.key});

  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final watch = ref.watch(watchDetailProvider(watchId));
    return Scaffold(
      appBar: AppBar(title: Text(context.l10n.exploreParts)),
      body: watch.when(
        loading: () => const LoadingList(),
        error: (error, _) => ErrorView(
          error: error,
          onRetry: () => ref.invalidate(watchDetailProvider(watchId)),
        ),
        data: (item) => ListView(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.md,
            AppSpacing.xs,
            AppSpacing.md,
            AppSpacing.xl,
          ),
          children: [
            CurrentWatchSelector(watchId: watchId),
            const SizedBox(height: AppSpacing.lg),
            AppSectionHeader(context.l10n.exploreParts),
            const SizedBox(height: AppSpacing.sm),
            Text(
              context.l10n.compatibleWith(
                '${item.brand.localizedName(Localizations.localeOf(context))} ${item.modelName}',
              ),
              style: Theme.of(
                context,
              ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
            ),
            const SizedBox(height: AppSpacing.mdSm),
            PartCategoryGrid(
              counts: item.categoryCounts,
              onCategoryTap: (category) =>
                  context.push('/watches/$watchId/parts/$category'),
            ),
          ],
        ),
      ),
    );
  }
}
