import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';

final procedureDetailProvider = FutureProvider.family<Map<String, dynamic>, String>((ref, actionType) async {
  return await ApiClient.instance.getProcedure(actionType);
});

class ProcedureDetailScreen extends ConsumerWidget {
  final String actionType;
  const ProcedureDetailScreen({super.key, required this.actionType});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final procedureAsync = ref.watch(procedureDetailProvider(actionType));

    return Scaffold(
      body: procedureAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (procedure) {
          final steps = (procedure['steps'] as List<dynamic>?) ?? [];
          final portals = (procedure['official_portals'] as List<dynamic>?) ?? [];

          return CustomScrollView(
            slivers: [
              SliverAppBar(
                expandedHeight: 160,
                pinned: true,
                flexibleSpace: FlexibleSpaceBar(
                  title: Text(
                    procedure['title_en'] as String,
                    style: const TextStyle(fontSize: 16),
                  ),
                  background: Container(
                    decoration: const BoxDecoration(
                      gradient: LinearGradient(
                        colors: [AppTheme.primaryGreen, AppTheme.primaryGreenLight],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                    ),
                    child: Center(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const SizedBox(height: 40),
                          if (procedure['title_ur'] != null)
                            Text(
                              procedure['title_ur'] as String,
                              style: const TextStyle(
                                color: Colors.white70, fontSize: 18,
                                fontFamily: 'NotoNastaliqUrdu',
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),

              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (procedure['description_en'] != null) ...[
                        Text(procedure['description_en'] as String,
                            style: const TextStyle(fontSize: 14, color: Colors.black87)),
                        const SizedBox(height: 24),
                      ],

                      // ── Steps ─────────────────────────────────────────────
                      Text('Steps', style: Theme.of(context).textTheme.titleLarge),
                      const SizedBox(height: 12),
                      ...steps.asMap().entries.map((entry) {
                        final step = entry.value;
                        final stepNum = step['step'] as int;
                        final title = step['title'] as String;
                        final desc = step['description'] as String;
                        final docs = (step['required_docs'] as List<dynamic>?) ?? [];

                        return Container(
                          margin: const EdgeInsets.only(bottom: 16),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              // Step number circle
                              Container(
                                width: 36,
                                height: 36,
                                decoration: const BoxDecoration(
                                  color: AppTheme.primaryGreen,
                                  shape: BoxShape.circle,
                                ),
                                child: Center(
                                  child: Text(
                                    '$stepNum',
                                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Card(
                                  margin: EdgeInsets.zero,
                                  child: Padding(
                                    padding: const EdgeInsets.all(14),
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(title, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
                                        const SizedBox(height: 6),
                                        Text(desc, style: const TextStyle(fontSize: 13, height: 1.5)),
                                        if (docs.isNotEmpty) ...[
                                          const SizedBox(height: 10),
                                          const Text('Required Documents:', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12, color: Colors.orange)),
                                          ...docs.map((d) => Padding(
                                            padding: const EdgeInsets.only(top: 2),
                                            child: Row(children: [
                                              const Icon(Icons.circle, size: 6, color: Colors.orange),
                                              const SizedBox(width: 6),
                                              Text(d as String, style: const TextStyle(fontSize: 12)),
                                            ]),
                                          )),
                                        ],
                                      ],
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        );
                      }),

                      // ── Official portals ────────────────────────────────────
                      if (portals.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Text('Official Portals', style: Theme.of(context).textTheme.titleLarge),
                        const SizedBox(height: 4),
                        Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: Colors.amber[50],
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: const Text(
                            '🔒 These links are hardcoded from official government sources only — never AI-generated.',
                            style: TextStyle(fontSize: 11, color: Colors.amber),
                          ),
                        ),
                        const SizedBox(height: 8),
                        ...portals.map((p) => _PortalTile(portal: p)),
                      ],

                      const SizedBox(height: 24),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _PortalTile extends StatelessWidget {
  final dynamic portal;
  const _PortalTile({required this.portal});

  @override
  Widget build(BuildContext context) {
    final name = portal['name'] as String;
    final url = portal['url'] as String;
    final description = portal['description'] as String?;

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: const CircleAvatar(
          backgroundColor: AppTheme.primaryGreen,
          radius: 20,
          child: Icon(Icons.language, color: Colors.white, size: 18),
        ),
        title: Text(name, style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: description != null ? Text(description, style: const TextStyle(fontSize: 12)) : null,
        trailing: const Icon(Icons.open_in_new, color: AppTheme.primaryGreen),
        onTap: () async {
          final uri = Uri.parse(url);
          if (await canLaunchUrl(uri)) {
            await launchUrl(uri, mode: LaunchMode.externalApplication);
          }
        },
      ),
    );
  }
}
