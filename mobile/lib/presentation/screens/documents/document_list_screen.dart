import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';

final documentTypesProvider = FutureProvider<List<dynamic>>((ref) async {
  return await ApiClient.instance.getDocumentTypes();
});

class DocumentListScreen extends ConsumerWidget {
  const DocumentListScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final typesAsync = ref.watch(documentTypesProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Generate Legal Documents')),
      body: typesAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (types) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // Info card
            Container(
              padding: const EdgeInsets.all(16),
              margin: const EdgeInsets.only(bottom: 16),
              decoration: BoxDecoration(
                color: Colors.orange[50],
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.orange[200]!),
              ),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(children: [
                    Icon(Icons.info_outline, color: Colors.orange),
                    SizedBox(width: 8),
                    Text('Court-Ready Documents', style: TextStyle(fontWeight: FontWeight.w600)),
                  ]),
                  SizedBox(height: 8),
                  Text(
                    'Documents are generated using LaTeX templates formatted per Pakistani Stamp Act 1899. '
                    'Please have documents reviewed by a qualified lawyer before submission.',
                    style: TextStyle(fontSize: 13),
                  ),
                ],
              ),
            ),
            ...types.map((t) => _DocumentTypeCard(type: t)),
          ],
        ),
      ),
    );
  }
}

class _DocumentTypeCard extends StatelessWidget {
  final dynamic type;
  const _DocumentTypeCard({required this.type});

  @override
  Widget build(BuildContext context) {
    final docType = type['document_type'] as String;
    final titleEn = type['title_en'] as String;
    final titleUr = type['title_ur'] as String?;
    final description = type['description'] as String?;
    final applicableLaw = type['applicable_law'] as String?;
    final stampNote = type['stamp_duty_note'] as String?;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: InkWell(
        onTap: () => context.push('/documents/$docType'),
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: AppTheme.primaryGreen.withOpacity(0.1),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.description, color: AppTheme.primaryGreen, size: 24),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(titleEn, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16)),
                        if (titleUr != null)
                          Text(titleUr, style: const TextStyle(fontSize: 14, fontFamily: 'NotoNastaliqUrdu', color: Colors.grey)),
                      ],
                    ),
                  ),
                  const Icon(Icons.arrow_forward_ios, size: 16, color: Colors.grey),
                ],
              ),
              if (description != null) ...[
                const SizedBox(height: 8),
                Text(description, style: const TextStyle(fontSize: 13, color: Colors.black87)),
              ],
              if (applicableLaw != null) ...[
                const SizedBox(height: 6),
                Row(children: [
                  const Icon(Icons.gavel, size: 13, color: Colors.grey),
                  const SizedBox(width: 4),
                  Expanded(child: Text(applicableLaw, style: const TextStyle(fontSize: 12, color: Colors.grey))),
                ]),
              ],
              if (stampNote != null) ...[
                const SizedBox(height: 4),
                Row(children: [
                  const Icon(Icons.receipt_long, size: 13, color: Colors.orange),
                  const SizedBox(width: 4),
                  Expanded(child: Text(stampNote, style: const TextStyle(fontSize: 12, color: Colors.orange))),
                ]),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
