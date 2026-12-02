import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:watch_builder/core/localization/locale_controller.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final language = ref.watch(appLanguageProvider);
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.settings)),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          Card(
            clipBehavior: Clip.antiAlias,
            child: ExpansionTile(
              leading: const Icon(Icons.translate),
              title: Text(l10n.language),
              subtitle: Text(_languageLabel(l10n, language)),
              childrenPadding: const EdgeInsets.only(bottom: AppSpacing.sm),
              children: [
                const Divider(height: 1),
                _LanguageTile(
                  label: l10n.systemDefault,
                  value: AppLanguage.system,
                  selected: language == AppLanguage.system,
                ),
                _LanguageTile(
                  label: l10n.korean,
                  value: AppLanguage.ko,
                  selected: language == AppLanguage.ko,
                ),
                _LanguageTile(
                  label: l10n.english,
                  value: AppLanguage.en,
                  selected: language == AppLanguage.en,
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.verified_user_outlined),
                  title: Text(l10n.dataTrust),
                  subtitle: Text(l10n.dataTrustMessage),
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const Icon(Icons.storage_outlined),
                  title: Text(l10n.localCollection),
                  subtitle: Text(l10n.localCollectionMessage),
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          Text(
            l10n.settingsNotice,
            style: Theme.of(
              context,
            ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
          ),
        ],
      ),
    );
  }

  static String _languageLabel(AppLocalizations l10n, AppLanguage language) =>
      switch (language) {
        AppLanguage.system => l10n.systemDefault,
        AppLanguage.ko => l10n.korean,
        AppLanguage.en => l10n.english,
      };
}

class _LanguageTile extends ConsumerWidget {
  const _LanguageTile({
    required this.label,
    required this.value,
    required this.selected,
  });

  final String label;
  final AppLanguage value;
  final bool selected;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ListTile(
    leading: Icon(
      selected ? Icons.radio_button_checked : Icons.radio_button_unchecked,
      color: selected ? Theme.of(context).colorScheme.primary : AppColors.steel,
    ),
    title: Text(label),
    selected: selected,
    onTap: () => ref.read(appLanguageProvider.notifier).setLanguage(value),
  );
}
