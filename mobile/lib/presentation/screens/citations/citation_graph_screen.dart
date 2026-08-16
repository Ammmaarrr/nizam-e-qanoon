import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';

final citationGraphProvider = FutureProvider.family<Map<String, dynamic>, int>((ref, statuteId) async {
  return await ApiClient.instance.getStatuteCitationGraph(statuteId);
});

class CitationGraphScreen extends ConsumerWidget {
  final int statuteId;
  const CitationGraphScreen({super.key, required this.statuteId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final graphAsync = ref.watch(citationGraphProvider(statuteId));

    return Scaffold(
      appBar: AppBar(title: const Text('Citation Network')),
      body: graphAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (graph) {
          final nodes = (graph['nodes'] as List<dynamic>?) ?? [];
          final edges = (graph['edges'] as List<dynamic>?) ?? [];

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              // Summary card
              Card(
                color: Colors.green[50],
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Row(children: [
                    const Icon(Icons.account_tree, color: AppTheme.primaryGreen),
                    const SizedBox(width: 8),
                    Text(
                      '${nodes.length} nodes  •  ${edges.length} citation links',
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ]),
                ),
              ),
              const SizedBox(height: 16),

              // Nodes
              Text('Statutes & Judgments', style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 8),
              ...nodes.map((node) => _NodeCard(node: node)),

              if (edges.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text('Citation Relationships', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 8),
                ...edges.map((edge) => _EdgeCard(edge: edge, nodes: nodes)),
              ],
            ],
          );
        },
      ),
    );
  }
}

class _NodeCard extends StatelessWidget {
  final dynamic node;
  const _NodeCard({required this.node});

  @override
  Widget build(BuildContext context) {
    final type = node['node_type'] as String;
    final title = node['title'] as String;
    final citation = node['citation'] as String?;
    final year = node['year'] as int?;

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: Icon(type == 'statute' ? Icons.menu_book : Icons.gavel,
            color: type == 'statute' ? AppTheme.primaryGreen : Colors.brown),
        title: Text(title, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500)),
        subtitle: citation != null ? Text(citation, style: const TextStyle(fontSize: 12, color: Colors.grey)) : null,
        trailing: year != null ? Text('$year', style: const TextStyle(color: Colors.grey)) : null,
      ),
    );
  }
}

class _EdgeCard extends StatelessWidget {
  final dynamic edge;
  final List<dynamic> nodes;
  const _EdgeCard({required this.edge, required this.nodes});

  @override
  Widget build(BuildContext context) {
    final sourceId = edge['source_id'];
    final targetId = edge['target_id'];
    final type = edge['citation_type'] as String;
    final section = edge['section_reference'] as String?;

    final sourceNode = nodes.firstWhere(
      (n) => '${n['node_type']}_${n['id']}' == sourceId || n['id'].toString() == sourceId.toString(),
      orElse: () => {'title': 'Unknown'},
    );
    final targetNode = nodes.firstWhere(
      (n) => '${n['node_type']}_${n['id']}' == targetId || n['id'].toString() == targetId.toString(),
      orElse: () => {'title': 'Unknown'},
    );

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            Expanded(child: Text(sourceNode['title'] as String, style: const TextStyle(fontSize: 12), maxLines: 2, overflow: TextOverflow.ellipsis)),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8),
              child: Column(
                children: [
                  const Icon(Icons.arrow_forward, size: 16, color: AppTheme.primaryGreen),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                    decoration: BoxDecoration(
                      color: AppTheme.primaryGreen.withOpacity(0.1),
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: Text(type, style: const TextStyle(fontSize: 10, color: AppTheme.primaryGreen, fontWeight: FontWeight.w600)),
                  ),
                  if (section != null)
                    Text(section, style: const TextStyle(fontSize: 10, color: Colors.grey)),
                ],
              ),
            ),
            Expanded(child: Text(targetNode['title'] as String, style: const TextStyle(fontSize: 12), maxLines: 2, overflow: TextOverflow.ellipsis, textAlign: TextAlign.right)),
          ],
        ),
      ),
    );
  }
}
