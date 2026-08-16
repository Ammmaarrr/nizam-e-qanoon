import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/api/api_client.dart';
import '../../../core/theme/app_theme.dart';
import '../../providers/locale_provider.dart';

class _Message {
  final String role; // 'user' | 'assistant'
  final String content;
  final String? confidence;
  final List<dynamic> sources;
  final bool isLoading;

  const _Message({
    required this.role,
    required this.content,
    this.confidence,
    this.sources = const [],
    this.isLoading = false,
  });
}

final qaMessagesProvider = StateProvider<List<_Message>>((ref) => []);
final qaLoadingProvider = StateProvider<bool>((ref) => false);

class QAScreen extends ConsumerWidget {
  const QAScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final messages = ref.watch(qaMessagesProvider);
    final loading = ref.watch(qaLoadingProvider);
    final isAnonymous = ref.watch(anonymousModeProvider);
    final controller = TextEditingController();

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Legal Q&A'),
            Text(
              isAnonymous ? '🔒 Anonymous Mode' : 'Anti-Hallucination AI',
              style: const TextStyle(fontSize: 11, color: Colors.white70),
            ),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.read(qaMessagesProvider.notifier).state = [],
            tooltip: 'Clear conversation',
          ),
        ],
      ),
      body: Column(
        children: [
          // ── Disclaimer banner ───────────────────────────────────────────
          Container(
            color: Colors.blue[50],
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: const Row(
              children: [
                Icon(Icons.info_outline, size: 14, color: Colors.blue),
                SizedBox(width: 6),
                Expanded(
                  child: Text(
                    'Responses are grounded ONLY in verified Pakistani statutes and judgments.',
                    style: TextStyle(fontSize: 11, color: Colors.blue),
                  ),
                ),
              ],
            ),
          ),

          // ── Messages ────────────────────────────────────────────────────
          Expanded(
            child: messages.isEmpty
                ? _QAEmptyState()
                : ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: messages.length,
                    itemBuilder: (ctx, i) => _MessageBubble(message: messages[i]),
                  ),
          ),

          // ── Input ───────────────────────────────────────────────────────
          Container(
            padding: const EdgeInsets.all(12),
            decoration: const BoxDecoration(
              color: Colors.white,
              boxShadow: [BoxShadow(color: Colors.black12, blurRadius: 4, offset: Offset(0, -2))],
            ),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller,
                    maxLines: 3,
                    minLines: 1,
                    decoration: InputDecoration(
                      hintText: 'Ask a legal question in English or Urdu...\nمثال: طلاق کا طریقہ کیا ہے؟',
                      hintMaxLines: 2,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(20)),
                      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    ),
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _send(context, ref, controller),
                  ),
                ),
                const SizedBox(width: 8),
                FloatingActionButton.small(
                  backgroundColor: loading ? Colors.grey : AppTheme.primaryGreen,
                  onPressed: loading ? null : () => _send(context, ref, controller),
                  child: loading
                      ? const CircularProgressIndicator(strokeWidth: 2, color: Colors.white)
                      : const Icon(Icons.send, color: Colors.white),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _send(BuildContext context, WidgetRef ref, TextEditingController controller) async {
    final question = controller.text.trim();
    if (question.isEmpty) return;
    controller.clear();

    final messages = ref.read(qaMessagesProvider);
    ref.read(qaMessagesProvider.notifier).state = [
      ...messages,
      _Message(role: 'user', content: question),
      const _Message(role: 'assistant', content: '', isLoading: true),
    ];
    ref.read(qaLoadingProvider.notifier).state = true;

    try {
      final isUrdu = ref.read(localeProvider).languageCode == 'ur';
      final isAnonymous = ref.read(anonymousModeProvider);

      // Build history for conversation context
      final history = messages
          .where((m) => !m.isLoading)
          .map((m) => {'role': m.role, 'content': m.content})
          .toList();

      final data = await ApiClient.instance.askQuestion(
        question: question,
        language: isUrdu ? 'ur' : 'en',
        anonymous: isAnonymous,
        conversationHistory: history,
      );

      final current = ref.read(qaMessagesProvider);
      final updated = current.where((m) => !m.isLoading).toList();
      ref.read(qaMessagesProvider.notifier).state = [
        ...updated,
        _Message(
          role: 'assistant',
          content: data['answer'] as String? ?? '',
          confidence: data['confidence'] as String?,
          sources: (data['sources'] as List<dynamic>?) ?? [],
        ),
      ];
    } catch (e) {
      final current = ref.read(qaMessagesProvider);
      final updated = current.where((m) => !m.isLoading).toList();
      ref.read(qaMessagesProvider.notifier).state = [
        ...updated,
        _Message(
          role: 'assistant',
          content: 'Network error: ${e.toString()}. Please check your connection.',
          confidence: 'error',
        ),
      ];
    } finally {
      ref.read(qaLoadingProvider.notifier).state = false;
    }
  }
}

class _MessageBubble extends StatelessWidget {
  final _Message message;
  const _MessageBubble({required this.message});

  @override
  Widget build(BuildContext context) {
    final isUser = message.role == 'user';

    if (message.isLoading) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Row(
          children: [
            const CircleAvatar(backgroundColor: AppTheme.primaryGreen, radius: 16, child: Icon(Icons.smart_toy, size: 16, color: Colors.white)),
            const SizedBox(width: 8),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: Colors.grey[100], borderRadius: BorderRadius.circular(16)),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: AppTheme.primaryGreen)),
                  SizedBox(width: 8),
                  Text('Searching legal database...', style: TextStyle(fontSize: 13, color: Colors.grey)),
                ],
              ),
            ),
          ],
        ),
      );
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: isUser ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: isUser ? MainAxisAlignment.end : MainAxisAlignment.start,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (!isUser) ...[
                CircleAvatar(
                  backgroundColor: _confidenceColor(message.confidence),
                  radius: 16,
                  child: const Icon(Icons.smart_toy, size: 16, color: Colors.white),
                ),
                const SizedBox(width: 8),
              ],
              Flexible(
                child: Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: isUser ? AppTheme.primaryGreen : Colors.grey[100],
                    borderRadius: BorderRadius.only(
                      topLeft: Radius.circular(isUser ? 16 : 4),
                      topRight: Radius.circular(isUser ? 4 : 16),
                      bottomLeft: const Radius.circular(16),
                      bottomRight: const Radius.circular(16),
                    ),
                  ),
                  child: Text(
                    message.content,
                    style: TextStyle(
                      fontSize: 14,
                      color: isUser ? Colors.white : Colors.black87,
                    ),
                  ),
                ),
              ),
              if (isUser) ...[const SizedBox(width: 8), const CircleAvatar(backgroundColor: Colors.grey, radius: 16, child: Icon(Icons.person, size: 16, color: Colors.white))],
            ],
          ),

          // ── Confidence badge ──────────────────────────────────────────
          if (!isUser && message.confidence != null) ...[
            const SizedBox(height: 4),
            Padding(
              padding: const EdgeInsets.only(left: 40),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                    decoration: BoxDecoration(
                      color: _confidenceColor(message.confidence).withOpacity(0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      _confidenceLabel(message.confidence),
                      style: TextStyle(fontSize: 11, color: _confidenceColor(message.confidence)),
                    ),
                  ),
                ],
              ),
            ),
          ],

          // ── Sources ────────────────────────────────────────────────────
          if (!isUser && message.sources.isNotEmpty) ...[
            const SizedBox(height: 8),
            Padding(
              padding: const EdgeInsets.only(left: 40),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Sources:', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.grey)),
                  ...message.sources.take(3).map((s) => Padding(
                    padding: const EdgeInsets.only(top: 2),
                    child: Text(
                      '• ${s['title'] ?? ''}${s['citation'] != null ? ' (${s['citation']})' : ''}',
                      style: const TextStyle(fontSize: 12, color: AppTheme.primaryGreen),
                    ),
                  )),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Color _confidenceColor(String? confidence) {
    switch (confidence) {
      case 'high': return Colors.green[700]!;
      case 'medium': return Colors.orange[700]!;
      case 'insufficient_context': return Colors.red[700]!;
      default: return Colors.grey;
    }
  }

  String _confidenceLabel(String? confidence) {
    switch (confidence) {
      case 'high': return '✓ High confidence — verified sources';
      case 'medium': return '~ Medium confidence — context-based';
      case 'insufficient_context': return '✗ Insufficient context — no hallucination';
      case 'error': return '✗ Error';
      default: return '';
    }
  }
}

class _QAEmptyState extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.smart_toy_outlined, size: 64, color: AppTheme.primaryGreen),
            const SizedBox(height: 16),
            const Text('Ask any legal question', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            const Text('Examples:', style: TextStyle(color: Colors.grey)),
            const SizedBox(height: 12),
            ...[
              'What is the punishment for theft under PPC?',
              'How to file an FIR under CrPC?',
              'طلاق کے بعد عدت کا کیا حکم ہے؟',
              'What are tenant rights under tenancy law?',
            ].map((q) => _ExampleChip(question: q)),
          ],
        ),
      ),
    );
  }
}

class _ExampleChip extends ConsumerWidget {
  final String question;
  const _ExampleChip({required this.question});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: ActionChip(
        label: Text(question, style: const TextStyle(fontSize: 12), textAlign: TextAlign.center),
        onPressed: () {
          // Pre-fill the question
          final messages = ref.read(qaMessagesProvider);
          ref.read(qaMessagesProvider.notifier).state = [
            ...messages,
            _Message(role: 'user', content: question),
          ];
        },
        backgroundColor: Colors.green[50],
      ),
    );
  }
}
