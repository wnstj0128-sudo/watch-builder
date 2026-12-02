import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

enum PartSort { recommended, priceLow, priceHigh, newest }

class PartListScreen extends ConsumerStatefulWidget {
  const PartListScreen({
    required this.watchId,
    required this.category,
    super.key,
  });

  final int watchId;
  final String category;

  @override
  ConsumerState<PartListScreen> createState() => _PartListScreenState();
}

class _PartListScreenState extends ConsumerState<PartListScreen> {
  final _filters = _FilterSelection();
  final _scrollController = ScrollController();
  PartSort _sort = PartSort.recommended;

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  PartsQuery get _partsQuery => (
    watchId: widget.watchId,
    category: widget.category,
    filterKey: _filters.serialized,
    sort: _sort.apiValue,
  );

  void _resetFilters() => setState(_filters.clear);

  @override
  Widget build(BuildContext context) {
    final query = _partsQuery;
    final parts = ref.watch(compatiblePartsProvider(query));
    final facets = ref.watch(
      partFacetsProvider((watchId: widget.watchId, category: widget.category)),
    );
    final watch = ref.watch(watchDetailProvider(widget.watchId));
    final l10n = context.l10n;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.partCategory(widget.category))),
      body: CustomScrollView(
        key: PageStorageKey('parts-${widget.watchId}-${widget.category}'),
        controller: _scrollController,
        slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.md,
              AppSpacing.xs,
              AppSpacing.md,
              AppSpacing.md,
            ),
            sliver: SliverToBoxAdapter(
              child: watch.when(
                loading: () => const LoadingSkeleton(height: 150),
                error: (_, _) => const SizedBox.shrink(),
                data: (item) => Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    CurrentWatchSelector(watchId: widget.watchId),
                    const SizedBox(height: AppSpacing.mdLg),
                    Text(
                      l10n.partCategory(widget.category),
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      l10n.compatibleWith(
                        '${item.brand.localizedName(Localizations.localeOf(context))} ${item.modelName}',
                      ),
                      style: Theme.of(
                        context,
                      ).textTheme.bodyMedium?.copyWith(color: AppColors.steel),
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    parts.maybeWhen(
                      data: (items) => Text(
                        l10n.partCount(items.length),
                        style: Theme.of(
                          context,
                        ).textTheme.bodySmall?.copyWith(color: AppColors.steel),
                      ),
                      orElse: () => const SizedBox(height: 18),
                    ),
                  ],
                ),
              ),
            ),
          ),
          SliverPersistentHeader(
            pinned: true,
            delegate: _StickyFilterDelegate(
              child: facets.when(
                loading: () => const Center(
                  child: SizedBox(
                    width: 22,
                    height: 22,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                ),
                error: (_, _) => _FilterBar(
                  definitions: const [],
                  filters: _filters,
                  sort: _sort,
                  onAllFilters: null,
                  onFacet: null,
                  onSort: _openSort,
                  onReset: _resetFilters,
                ),
                data: (data) {
                  final definitions = _definitions(context, data);
                  return _FilterBar(
                    definitions: definitions,
                    filters: _filters,
                    sort: _sort,
                    onAllFilters: () => _openAllFilters(definitions),
                    onFacet: _openFacet,
                    onSort: _openSort,
                    onReset: _resetFilters,
                  );
                },
              ),
            ),
          ),
          ...parts.when(
            loading: () => [
              SliverPadding(
                padding: const EdgeInsets.all(AppSpacing.md),
                sliver: SliverList.separated(
                  itemCount: 5,
                  separatorBuilder: (_, _) =>
                      const SizedBox(height: AppSpacing.mdSm),
                  itemBuilder: (_, _) => const LoadingSkeleton(height: 114),
                ),
              ),
            ],
            error: (error, _) => [
              SliverFillRemaining(
                hasScrollBody: false,
                child: ErrorView(
                  error: error,
                  onRetry: () => ref.invalidate(compatiblePartsProvider(query)),
                ),
              ),
            ],
            data: (items) => items.isEmpty
                ? [
                    SliverFillRemaining(
                      hasScrollBody: false,
                      child: EmptyView(
                        title: l10n.noCompatibleParts,
                        message: l10n.noCompatiblePartsMessage,
                        action: _filters.activeCount == 0
                            ? null
                            : OutlinedButton(
                                onPressed: _resetFilters,
                                child: Text(l10n.reset),
                              ),
                      ),
                    ),
                  ]
                : [
                    SliverPadding(
                      padding: const EdgeInsets.fromLTRB(
                        AppSpacing.md,
                        AppSpacing.md,
                        AppSpacing.md,
                        AppSpacing.xl,
                      ),
                      sliver: SliverList.separated(
                        itemCount: items.length,
                        separatorBuilder: (_, _) =>
                            const SizedBox(height: AppSpacing.mdSm),
                        itemBuilder: (_, index) => PartCard(
                          part: items[index],
                          onTap: () => context.push(
                            '/watches/${widget.watchId}/parts/${widget.category}/${items[index].id}',
                          ),
                        ),
                      ),
                    ),
                  ],
          ),
        ],
      ),
    );
  }

  List<_FacetDefinition> _definitions(
    BuildContext context,
    PartFacetsModel facets,
  ) {
    final l10n = context.l10n;
    _FacetDefinition facet(
      String key,
      String label,
      List<FacetValueModel> values, {
      String? suffix,
      bool price = false,
    }) => _FacetDefinition(
      key: key,
      label: label,
      values: values,
      valueSuffix: suffix,
      isPrice: price,
    );

    final price = facet(
      'currencies',
      l10n.price,
      facets.currencies,
      price: true,
    );
    return switch (widget.category) {
      'STRAP' => [
        facet('materials', l10n.material, facets.materials),
        facet('colors', l10n.color, facets.colors),
        facet('lugWidths', l10n.lugWidth, facets.lugWidths, suffix: 'mm'),
        facet('brands', l10n.brand, facets.brands),
        facet('endTypes', l10n.endType, facets.endTypes),
        facet('marketplaces', l10n.marketplace, facets.marketplaces),
        price,
      ],
      'BRACELET' => [
        facet('materials', l10n.material, facets.materials),
        facet('braceletTypes', l10n.braceletType, facets.braceletTypes),
        facet('endTypes', l10n.endLink, facets.endTypes),
        facet('lugWidths', l10n.lugWidth, facets.lugWidths, suffix: 'mm'),
        facet('brands', l10n.brand, facets.brands),
        price,
      ],
      'BEZEL' => [
        facet('materials', l10n.material, facets.materials),
        facet('colors', l10n.color, facets.colors),
        facet('styles', l10n.style, facets.styles),
        facet(
          'outerDiameters',
          l10n.outerDiameter,
          facets.outerDiameters,
          suffix: 'mm',
        ),
        facet(
          'innerDiameters',
          l10n.innerDiameter,
          facets.innerDiameters,
          suffix: 'mm',
        ),
        facet('brands', l10n.brand, facets.brands),
      ],
      'CRYSTAL' => [
        facet('materials', l10n.material, facets.materials),
        facet('shapes', l10n.shape, facets.shapes),
        facet('coatings', l10n.coating, facets.coatings),
        facet(
          'outerDiameters',
          l10n.diameter,
          facets.outerDiameters,
          suffix: 'mm',
        ),
        facet('thicknesses', l10n.thickness, facets.thicknesses, suffix: 'mm'),
        facet('brands', l10n.brand, facets.brands),
      ],
      _ => _otherDefinitions(context, facets, price),
    }..removeWhere((item) => item.values.isEmpty && !item.isPrice);
  }

  List<_FacetDefinition> _otherDefinitions(
    BuildContext context,
    PartFacetsModel facets,
    _FacetDefinition price,
  ) {
    final l10n = context.l10n;
    final selectedSubcategories = _filters.values('subcategories');
    final definitions = <_FacetDefinition>[
      _FacetDefinition(
        key: 'subcategories',
        label: l10n.partType,
        values: facets.subcategories,
      ),
    ];
    if (selectedSubcategories.contains('SPRING_BAR')) {
      definitions.addAll([
        _FacetDefinition(
          key: 'lugWidths',
          label: l10n.length,
          values: facets.lugWidths,
          valueSuffix: 'mm',
        ),
        _FacetDefinition(
          key: 'springBarDiameters',
          label: l10n.diameter,
          values: facets.springBarDiameters,
          valueSuffix: 'mm',
        ),
        _FacetDefinition(
          key: 'shoulderTypes',
          label: l10n.shoulderType,
          values: facets.shoulderTypes,
        ),
      ]);
    } else if (selectedSubcategories.contains('WATCH_FILM')) {
      definitions.addAll([
        _FacetDefinition(
          key: 'watchModels',
          label: l10n.watchModel,
          values: facets.watchModels,
        ),
        _FacetDefinition(
          key: 'materials',
          label: l10n.material,
          values: facets.materials,
        ),
        _FacetDefinition(
          key: 'coverageTypes',
          label: l10n.coverageType,
          values: facets.coverageTypes,
        ),
      ]);
    } else {
      definitions.add(
        _FacetDefinition(
          key: 'materials',
          label: l10n.material,
          values: facets.materials,
        ),
      );
    }
    definitions.addAll([
      _FacetDefinition(key: 'brands', label: l10n.brand, values: facets.brands),
      price,
    ]);
    return definitions;
  }

  Future<void> _openFacet(_FacetDefinition definition) async {
    final result = await showModalBottomSheet<_FacetResult>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _FacetSheet(
        definition: definition,
        selected: _filters.values(definition.key),
        hasPrice: _filters.hasPrice,
        minPrice: _filters.minPrice,
        maxPrice: _filters.maxPrice,
      ),
    );
    if (result == null || !mounted) return;
    setState(() {
      _filters.replace(definition.key, result.values);
      if (definition.isPrice) {
        _filters
          ..hasPrice = result.hasPrice
          ..minPrice = result.minPrice
          ..maxPrice = result.maxPrice;
      }
    });
  }

  Future<void> _openAllFilters(List<_FacetDefinition> definitions) async {
    final result = await showModalBottomSheet<_FilterSnapshot>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _AllFiltersSheet(
        definitions: definitions,
        initial: _filters.snapshot,
      ),
    );
    if (result == null || !mounted) return;
    setState(() => _filters.restore(result));
  }

  Future<void> _openSort() async {
    final result = await showModalBottomSheet<PartSort>(
      context: context,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _SortSheet(selected: _sort),
    );
    if (result != null && mounted) setState(() => _sort = result);
  }
}

extension on PartSort {
  String get apiValue => switch (this) {
    PartSort.recommended => 'RECOMMENDED',
    PartSort.priceLow => 'PRICE_LOW',
    PartSort.priceHigh => 'PRICE_HIGH',
    PartSort.newest => 'NEWEST',
  };

  String label(BuildContext context) => switch (this) {
    PartSort.recommended => context.l10n.sortRecommended,
    PartSort.priceLow => context.l10n.sortPriceLow,
    PartSort.priceHigh => context.l10n.sortPriceHigh,
    PartSort.newest => context.l10n.sortNewest,
  };
}

class _FilterSelection {
  final Map<String, Set<String>> _selected = {};
  bool hasPrice = false;
  double? minPrice;
  double? maxPrice;

  Set<String> values(String key) =>
      Set.unmodifiable(_selected[key] ?? const <String>{});

  int get activeCount =>
      _selected.values.fold(0, (sum, values) => sum + values.length) +
      (hasPrice && minPrice == null && maxPrice == null ? 1 : 0) +
      (minPrice != null ? 1 : 0) +
      (maxPrice != null ? 1 : 0);

  String get serialized {
    final data = <String, dynamic>{};
    for (final key in _selected.keys.toList()..sort()) {
      final values = _selected[key]!.toList()..sort();
      if (values.isNotEmpty) data[key] = values;
    }
    if (hasPrice) data['hasPrice'] = true;
    if (minPrice != null) data['minPrice'] = minPrice;
    if (maxPrice != null) data['maxPrice'] = maxPrice;
    return jsonEncode(data);
  }

  _FilterSnapshot get snapshot => _FilterSnapshot(
    values: {
      for (final entry in _selected.entries) entry.key: {...entry.value},
    },
    hasPrice: hasPrice,
    minPrice: minPrice,
    maxPrice: maxPrice,
  );

  void replace(String key, Set<String> values) {
    if (values.isEmpty) {
      _selected.remove(key);
    } else {
      _selected[key] = {...values};
    }
  }

  void clear() {
    _selected.clear();
    hasPrice = false;
    minPrice = null;
    maxPrice = null;
  }

  void restore(_FilterSnapshot snapshot) {
    _selected
      ..clear()
      ..addAll({
        for (final entry in snapshot.values.entries)
          entry.key: {...entry.value},
      });
    hasPrice = snapshot.hasPrice;
    minPrice = snapshot.minPrice;
    maxPrice = snapshot.maxPrice;
  }
}

class _FilterSnapshot {
  const _FilterSnapshot({
    required this.values,
    required this.hasPrice,
    required this.minPrice,
    required this.maxPrice,
  });
  final Map<String, Set<String>> values;
  final bool hasPrice;
  final double? minPrice;
  final double? maxPrice;
}

class _FacetDefinition {
  const _FacetDefinition({
    required this.key,
    required this.label,
    required this.values,
    this.valueSuffix,
    this.isPrice = false,
  });

  final String key;
  final String label;
  final List<FacetValueModel> values;
  final String? valueSuffix;
  final bool isPrice;
}

class _FilterBar extends StatelessWidget {
  const _FilterBar({
    required this.definitions,
    required this.filters,
    required this.sort,
    required this.onAllFilters,
    required this.onFacet,
    required this.onSort,
    required this.onReset,
  });

  final List<_FacetDefinition> definitions;
  final _FilterSelection filters;
  final PartSort sort;
  final VoidCallback? onAllFilters;
  final ValueChanged<_FacetDefinition>? onFacet;
  final VoidCallback onSort;
  final VoidCallback onReset;

  @override
  Widget build(BuildContext context) => Material(
    color: AppColors.canvas,
    child: SizedBox(
      height: 64,
      child: ListView(
        key: const Key('part-filter-bar'),
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.md,
          vertical: AppSpacing.sm,
        ),
        children: [
          _FilterChip(
            key: const Key('all-filters-chip'),
            label: filters.activeCount == 0
                ? context.l10n.filters
                : '${context.l10n.filters} ${filters.activeCount}',
            active: filters.activeCount > 0,
            leading: Icons.tune,
            onTap: onAllFilters,
          ),
          if (filters.activeCount > 0) ...[
            const SizedBox(width: AppSpacing.xs),
            TextButton(
              key: const Key('filter-reset-button'),
              onPressed: onReset,
              child: Text(context.l10n.reset),
            ),
          ],
          for (final definition in definitions) ...[
            const SizedBox(width: AppSpacing.sm),
            _FilterChip(
              key: Key('filter-${definition.key}'),
              label: _chipLabel(context, definition),
              active:
                  filters.values(definition.key).isNotEmpty ||
                  (definition.isPrice &&
                      (filters.hasPrice ||
                          filters.minPrice != null ||
                          filters.maxPrice != null)),
              onTap: onFacet == null ? null : () => onFacet!(definition),
            ),
          ],
          const SizedBox(width: AppSpacing.sm),
          _FilterChip(
            key: const Key('sort-chip'),
            label: sort.label(context),
            active: sort != PartSort.recommended,
            leading: Icons.swap_vert,
            onTap: onSort,
          ),
        ],
      ),
    ),
  );

  String _chipLabel(BuildContext context, _FacetDefinition definition) {
    final selected = filters.values(definition.key);
    final priceCount = definition.isPrice
        ? (filters.hasPrice &&
                      filters.minPrice == null &&
                      filters.maxPrice == null
                  ? 1
                  : 0) +
              (filters.minPrice != null ? 1 : 0) +
              (filters.maxPrice != null ? 1 : 0)
        : 0;
    final count = selected.length + priceCount;
    if (count == 0) return '${definition.label}  ▾';
    if (selected.length == 1 && priceCount == 0) {
      return '${definition.label} · ${_displayValue(context, definition, selected.first)}';
    }
    return '${definition.label} $count';
  }
}

class _FilterChip extends StatelessWidget {
  const _FilterChip({
    required this.label,
    required this.active,
    required this.onTap,
    super.key,
    this.leading,
  });

  final String label;
  final bool active;
  final VoidCallback? onTap;
  final IconData? leading;

  @override
  Widget build(BuildContext context) => Material(
    color: active ? AppColors.ink : AppColors.surface,
    shape: StadiumBorder(
      side: BorderSide(color: active ? AppColors.ink : const Color(0xFFD9D5CC)),
    ),
    clipBehavior: Clip.antiAlias,
    child: InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.mdSm,
          vertical: AppSpacing.sm,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (leading != null) ...[
              Icon(
                leading,
                size: 18,
                color: active ? Colors.white : AppColors.ink,
              ),
              const SizedBox(width: AppSpacing.xs),
            ],
            Text(
              label,
              style: Theme.of(context).textTheme.labelLarge?.copyWith(
                color: active ? Colors.white : AppColors.ink,
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class _StickyFilterDelegate extends SliverPersistentHeaderDelegate {
  const _StickyFilterDelegate({required this.child});
  final Widget child;

  @override
  double get minExtent => 64;
  @override
  double get maxExtent => 64;
  @override
  Widget build(
    BuildContext context,
    double shrinkOffset,
    bool overlapsContent,
  ) => DecoratedBox(
    decoration: BoxDecoration(
      boxShadow: overlapsContent
          ? const [
              BoxShadow(
                color: Color(0x1A000000),
                blurRadius: 8,
                offset: Offset(0, 2),
              ),
            ]
          : const [],
    ),
    child: child,
  );
  @override
  bool shouldRebuild(covariant _StickyFilterDelegate oldDelegate) => true;
}

class _FacetResult {
  const _FacetResult({
    required this.values,
    required this.hasPrice,
    required this.minPrice,
    required this.maxPrice,
  });
  final Set<String> values;
  final bool hasPrice;
  final double? minPrice;
  final double? maxPrice;
}

class _FacetSheet extends StatefulWidget {
  const _FacetSheet({
    required this.definition,
    required this.selected,
    required this.hasPrice,
    required this.minPrice,
    required this.maxPrice,
  });
  final _FacetDefinition definition;
  final Set<String> selected;
  final bool hasPrice;
  final double? minPrice;
  final double? maxPrice;

  @override
  State<_FacetSheet> createState() => _FacetSheetState();
}

class _FacetSheetState extends State<_FacetSheet> {
  late final Set<String> _selected = {...widget.selected};
  late bool _hasPrice = widget.hasPrice;
  late final TextEditingController _minPriceController = TextEditingController(
    text: widget.minPrice?.toString() ?? '',
  );
  late final TextEditingController _maxPriceController = TextEditingController(
    text: widget.maxPrice?.toString() ?? '',
  );

  @override
  void dispose() {
    _minPriceController.dispose();
    _maxPriceController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => SafeArea(
    top: false,
    child: Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.md,
        0,
        AppSpacing.md,
        AppSpacing.md,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  widget.definition.label,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
              TextButton(
                onPressed: () => setState(() {
                  _selected.clear();
                  if (widget.definition.isPrice) {
                    _hasPrice = false;
                    _minPriceController.clear();
                    _maxPriceController.clear();
                  }
                }),
                child: Text(context.l10n.reset),
              ),
            ],
          ),
          if (widget.definition.isPrice)
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(context.l10n.pricedProductsOnly),
              value: _hasPrice,
              onChanged: (value) => setState(() => _hasPrice = value ?? false),
            ),
          if (widget.definition.isPrice)
            Row(
              children: [
                Expanded(
                  child: TextField(
                    key: const Key('min-price-field'),
                    controller: _minPriceController,
                    keyboardType: const TextInputType.numberWithOptions(
                      decimal: true,
                    ),
                    decoration: InputDecoration(
                      labelText: context.l10n.minPrice,
                    ),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: TextField(
                    key: const Key('max-price-field'),
                    controller: _maxPriceController,
                    keyboardType: const TextInputType.numberWithOptions(
                      decimal: true,
                    ),
                    decoration: InputDecoration(
                      labelText: context.l10n.maxPrice,
                    ),
                  ),
                ),
              ],
            ),
          Flexible(
            child: ListView(
              shrinkWrap: true,
              children: [
                for (final item in widget.definition.values)
                  CheckboxListTile(
                    key: Key('facet-${widget.definition.key}-${item.value}'),
                    contentPadding: EdgeInsets.zero,
                    title: Text(
                      _displayValue(context, widget.definition, item.value),
                    ),
                    secondary: Text('${item.count}'),
                    value: _selected.contains(item.value),
                    onChanged: (selected) => setState(() {
                      selected == true
                          ? _selected.add(item.value)
                          : _selected.remove(item.value);
                    }),
                  ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          FilledButton(
            onPressed: () => Navigator.pop(
              context,
              _FacetResult(
                values: _selected,
                hasPrice:
                    _hasPrice ||
                    _minPriceController.text.isNotEmpty ||
                    _maxPriceController.text.isNotEmpty,
                minPrice: double.tryParse(_minPriceController.text),
                maxPrice: double.tryParse(_maxPriceController.text),
              ),
            ),
            child: Text(context.l10n.showResults),
          ),
        ],
      ),
    ),
  );
}

class _AllFiltersSheet extends StatefulWidget {
  const _AllFiltersSheet({required this.definitions, required this.initial});
  final List<_FacetDefinition> definitions;
  final _FilterSnapshot initial;

  @override
  State<_AllFiltersSheet> createState() => _AllFiltersSheetState();
}

class _AllFiltersSheetState extends State<_AllFiltersSheet> {
  late Map<String, Set<String>> _selected = {
    for (final entry in widget.initial.values.entries)
      entry.key: {...entry.value},
  };
  late bool _hasPrice = widget.initial.hasPrice;
  late final TextEditingController _minPriceController = TextEditingController(
    text: widget.initial.minPrice?.toString() ?? '',
  );
  late final TextEditingController _maxPriceController = TextEditingController(
    text: widget.initial.maxPrice?.toString() ?? '',
  );

  @override
  void dispose() {
    _minPriceController.dispose();
    _maxPriceController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => SizedBox(
    height: MediaQuery.sizeOf(context).height * .86,
    child: Column(
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  context.l10n.filters,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
              TextButton(
                onPressed: () => setState(() {
                  _selected = {};
                  _hasPrice = false;
                  _minPriceController.clear();
                  _maxPriceController.clear();
                }),
                child: Text(context.l10n.reset),
              ),
            ],
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: ListView(
            children: [
              for (final definition in widget.definitions)
                ExpansionTile(
                  title: Text(definition.label),
                  trailing: _selectedCount(definition) == 0
                      ? const Icon(Icons.expand_more)
                      : Badge(
                          label: Text('${_selectedCount(definition)}'),
                          child: const Icon(Icons.expand_more),
                        ),
                  children: [
                    if (definition.isPrice)
                      CheckboxListTile(
                        title: Text(context.l10n.pricedProductsOnly),
                        value: _hasPrice,
                        onChanged: (value) =>
                            setState(() => _hasPrice = value ?? false),
                      ),
                    if (definition.isPrice)
                      Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: AppSpacing.md,
                        ),
                        child: Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _minPriceController,
                                keyboardType:
                                    const TextInputType.numberWithOptions(
                                      decimal: true,
                                    ),
                                decoration: InputDecoration(
                                  labelText: context.l10n.minPrice,
                                ),
                              ),
                            ),
                            const SizedBox(width: AppSpacing.sm),
                            Expanded(
                              child: TextField(
                                controller: _maxPriceController,
                                keyboardType:
                                    const TextInputType.numberWithOptions(
                                      decimal: true,
                                    ),
                                decoration: InputDecoration(
                                  labelText: context.l10n.maxPrice,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    for (final item in definition.values)
                      CheckboxListTile(
                        title: Text(
                          _displayValue(context, definition, item.value),
                        ),
                        secondary: Text('${item.count}'),
                        value:
                            _selected[definition.key]?.contains(item.value) ??
                            false,
                        onChanged: (selected) => setState(() {
                          final values = _selected.putIfAbsent(
                            definition.key,
                            () => <String>{},
                          );
                          selected == true
                              ? values.add(item.value)
                              : values.remove(item.value);
                        }),
                      ),
                  ],
                ),
            ],
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () => Navigator.pop(
                  context,
                  _FilterSnapshot(
                    values: _selected,
                    hasPrice:
                        _hasPrice ||
                        _minPriceController.text.isNotEmpty ||
                        _maxPriceController.text.isNotEmpty,
                    minPrice: double.tryParse(_minPriceController.text),
                    maxPrice: double.tryParse(_maxPriceController.text),
                  ),
                ),
                child: Text(context.l10n.showResults),
              ),
            ),
          ),
        ),
      ],
    ),
  );

  int _selectedCount(_FacetDefinition definition) =>
      (_selected[definition.key]?.length ?? 0) +
      (definition.isPrice &&
              _hasPrice &&
              _minPriceController.text.isEmpty &&
              _maxPriceController.text.isEmpty
          ? 1
          : 0) +
      (definition.isPrice && _minPriceController.text.isNotEmpty ? 1 : 0) +
      (definition.isPrice && _maxPriceController.text.isNotEmpty ? 1 : 0);
}

class _SortSheet extends StatelessWidget {
  const _SortSheet({required this.selected});
  final PartSort selected;

  @override
  Widget build(BuildContext context) => Padding(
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
        Text(context.l10n.sort, style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: AppSpacing.sm),
        for (final value in PartSort.values)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(value.label(context)),
            trailing: Icon(
              value == selected
                  ? Icons.radio_button_checked
                  : Icons.radio_button_off,
            ),
            onTap: () => Navigator.pop(context, value),
          ),
      ],
    ),
  );
}

String _displayValue(
  BuildContext context,
  _FacetDefinition definition,
  String value,
) {
  final translated = context.l10n.partFilterValue(value);
  return definition.valueSuffix == null
      ? translated
      : '$translated ${definition.valueSuffix}';
}
