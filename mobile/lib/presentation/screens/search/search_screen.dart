import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';
import '../../providers/locale_provider.dart';

final searchQueryProvider = StateProvider<String>((ref) => '');
final searchResultsProvider = StateProvider<List<dynamic>>((ref) => []);
final searchLoadingProvider = StateProvider<bool>((ref) => false);
final selectedCategoryProvider = StateProvider<String?>((ref) => null);
final selectedSearchTypeProvider = StateProvider<String>((ref) => 'hybrid');

class SearchScreen extends ConsumerWidget {
  const SearchScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final results = ref.watch(searchResultsProvider);
    final loading = ref.watch(searchLoadingProvider);
    final category = ref.watch(selectedCategoryProvider);
    final searchType = ref.watch(selectedSearchTypeProvider);
    final controller = TextEditingController(text: ref.watch(searchQueryProvider));

    return Scaffold(
      appBar: AppBar(
        title: const Text('Search Pakistani Laws'),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(60),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller,
                    decoration: InputDecoration(
                      hintText: 'Search laws, sections, judgments... (English or Urdu)',
                      filled: true,
                      fillColor: Colors.white,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(30), borderSide: BorderSide.none),
                      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                      prefixIcon: const Icon(Icons.search, color: AppTheme.primaryGreen),
                      suffixIcon: loading
                          ? const Padding(padding: EdgeInsets.all(10), child: CircularProgressIndicator(strokeWidth: 2))
                          : null,
                    ),
                    textInputAction: TextInputAction.search,
                    onSubmitted: (query) => _performSearch(context, ref, query),
                  ),
                ),
                const SizedBox(width: 8),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.white,
                    foregroundColor: AppTheme.primaryGreen,
                    shape: const CircleBorder(),
                    padding: const EdgeInsets.all(12),
                  ),
                  onPressed: () => _performSearch(context, ref, controller.text),
                  child: const Icon(Icons.search),
                ),
              ],
            ),
          ),
        ),
      ),
      body: Column(
        children: [
          // ── Filters ────────────────────────────────────────────────────
          Container(
            color: Colors.grey[50],
            padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 16),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  // Search type
                  _FilterChip(
                    label: 'Hybrid',
                    selected: searchType == 'hybrid',
                    onSelected: (_) => ref.read(selectedSearchTypeProvider.notifier).state = 'hybrid',
                  ),
                  const SizedBox(width: 6),
                  _FilterChip(
                    label: 'Semantic',
                    selected: searchType == 'semantic',
                    onSelected: (_) => ref.read(selectedSearchTypeProvider.notifier).state = 'semantic',
                  ),
                  const SizedBox(width: 6),
                  _FilterChip(
                    label: 'Keyword',
                    selected: searchType == 'bm25',
                    onSelected: (_) => ref.read(selectedSearchTypeProvider.notifier).state = 'bm25',
                  ),
                  const SizedBox(width: 16),
                  // Category
                  ...['Criminal', 'Civil', 'Family', 'Property', 'Constitutional'].map((cat) =>
                    Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: _FilterChip(
                        label: cat,
                        selected: category == cat,
                        onSelected: (v) => ref.read(selectedCategoryProvider.notifier).state = v ? cat : null,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),

          // ── Results ────────────────────────────────────────────────────
          Expanded(
            child: results.isEmpty
                ? _EmptySearch()
                : ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: results.length,
                    itemBuilder: (ctx, i) => _SearchResultCard(result: results[i]),
                  ),
          ),
        ],
      ),
    );
  }

  Future<void> _performSearch(BuildContext context, WidgetRef ref, String query) async {
    if (query.trim().isEmpty) return;
    ref.read(searchQueryProvider.notifier).state = query;
    ref.read(searchLoadingProvider.notifier).state = true;

    try {
      final isUrdu = ref.read(localeProvider).languageCode == 'ur';
      final data = await ApiClient.instance.search(
        query: query,
        language: isUrdu ? 'ur' : 'en',
        category: ref.read(selectedCategoryProvider),
        searchType: ref.read(selectedSearchTypeProvider),
      );
      ref.read(searchResultsProvider.notifier).state =
          (data['results'] as List<dynamic>?) ?? [];
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Search failed: ${e.toString()}'), backgroundColor: Colors.red),
      );
    } finally {
      ref.read(searchLoadingProvider.notifier).state = false;
    }
  }
}

class _FilterChip extends StatelessWidget {
  final String label;
  final bool selected;
  final ValueChanged<bool> onSelected;
  const _FilterChip({required this.label, required this.selected, required this.onSelected});

  @override
  Widget build(BuildContext context) {
    return FilterChip(
      label: Text(label, style: TextStyle(fontSize: 12, color: selected ? Colors.white : Colors.black87)),
      selected: selected,
      onSelected: onSelected,
      backgroundColor: Colors.white,
      selectedColor: AppTheme.primaryGreen,
      checkmarkColor: Colors.white,
    );
  }
}

class _SearchResultCard extends StatelessWidget {
  final dynamic result;
  const _SearchResultCard({required this.result});

  @override
  Widget build(BuildContext context) {
    final sourceType = result['source_type'] as String? ?? 'statute';
    final title = result['title'] as String? ?? '';
    final snippet = result['snippet'] as String? ?? '';
    final citation = result['citation'] as String?;
    final score = result['relevance_score'] as double? ?? 0.0;
    final category = result['category'] as String?;

    final icon = sourceType == 'judgment' ? Icons.gavel : Icons.menu_book;
    final color = sourceType == 'judgment' ? Colors.brown[700]! : AppTheme.primaryGreen;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, color: color, size: 18),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                  decoration: BoxDecoration(
                    color: _scoreColor(score).withOpacity(0.1),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    '${(score * 100).toStringAsFixed(0)}%',
                    style: TextStyle(fontSize: 11, color: _scoreColor(score), fontWeight: FontWeight.w600),
                  ),
                ),
              ],
            ),
            if (citation != null) ...[
              const SizedBox(height: 4),
              Text(citation, style: TextStyle(fontSize: 12, color: color, fontWeight: FontWeight.w500)),
            ],
            if (category != null) ...[
              const SizedBox(height: 4),
              Chip(
                label: Text(category, style: const TextStyle(fontSize: 11)),
                padding: EdgeInsets.zero,
                materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
            ],
            const SizedBox(height: 8),
            Text(snippet, style: const TextStyle(fontSize: 13, color: Colors.black87), maxLines: 3, overflow: TextOverflow.ellipsis),
          ],
        ),
      ),
    );
  }

  Color _scoreColor(double score) {
    if (score >= 0.7) return Colors.green[700]!;
    if (score >= 0.5) return Colors.orange[700]!;
    return Colors.grey;
  }
}

class _EmptySearch extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.search, size: 64, color: Colors.grey[300]),
          const SizedBox(height: 16),
          Text('Search Pakistani Statutes & Judgments', style: Theme.of(context).textTheme.titleMedium?.copyWith(color: Colors.grey)),
          const SizedBox(height: 8),
          const Text('Type in English or Urdu', style: TextStyle(color: Colors.grey, fontSize: 13)),
        ],
      ),
    );
  }
}
