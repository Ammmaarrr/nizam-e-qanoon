import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';

final proceduresProvider = FutureProvider<List<dynamic>>((ref) async {
  final data = await ApiClient.instance.getProcedures();
  return (data['procedures'] as List<dynamic>?) ?? [];
});

class ProcedureListScreen extends ConsumerWidget {
  const ProcedureListScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final proceduresAsync = ref.watch(proceduresProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Legal Procedures')),
      body: proceduresAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (procedures) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              margin: const EdgeInsets.only(bottom: 16),
              decoration: BoxDecoration(
                color: Colors.blue[50],
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: Colors.blue[200]!),
              ),
              child: const Text(
                'Step-by-step guides for common legal procedures. '
                'All information verified from official Pakistani law sources.',
                style: TextStyle(fontSize: 13),
              ),
            ),
            ...procedures.map((p) => _ProcedureCard(procedure: p)),
          ],
        ),
      ),
    );
  }
}

class _ProcedureCard extends StatelessWidget {
  final dynamic procedure;
  const _ProcedureCard({required this.procedure});

  static const _icons = {
    'file_fir': Icons.report,
    'habeas_corpus': Icons.lock_open,
    'divorce_dmma': Icons.family_restroom,
    'property_transfer': Icons.home,
    'succession_certificate': Icons.account_balance_wallet,
    'consumer_complaint': Icons.shopping_bag,
    'bail_application': Icons.gavel,
    'nikah_registration': Icons.favorite,
  };

  @override
  Widget build(BuildContext context) {
    final actionType = procedure['action_type'] as String;
    final titleEn = procedure['title_en'] as String;
    final titleUr = procedure['title_ur'] as String?;
    final category = procedure['category'] as String;
    final steps = (procedure['steps'] as List<dynamic>?) ?? [];
    final icon = _icons[actionType] ?? Icons.description;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: InkWell(
        onTap: () => context.push('/procedures/$actionType'),
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppTheme.primaryGreen.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(icon, color: AppTheme.primaryGreen, size: 26),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(titleEn, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
                    if (titleUr != null)
                      Text(titleUr, style: const TextStyle(fontSize: 13, fontFamily: 'NotoNastaliqUrdu', color: Colors.grey)),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Chip(
                          label: Text(category, style: const TextStyle(fontSize: 11)),
                          padding: EdgeInsets.zero,
                          materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                        ),
                        const SizedBox(width: 8),
                        Text('${steps.length} steps', style: const TextStyle(fontSize: 12, color: Colors.grey)),
                      ],
                    ),
                  ],
                ),
              ),
              const Icon(Icons.arrow_forward_ios, size: 14, color: Colors.grey),
            ],
          ),
        ),
      ),
    );
  }
}
