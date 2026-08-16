import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/constants/app_constants.dart';
import '../../../core/theme/app_theme.dart';
import '../../providers/locale_provider.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isAnonymous = ref.watch(anonymousModeProvider);
    final isUrdu = ref.watch(localeProvider).languageCode == 'ur';

    return Scaffold(
      appBar: AppBar(
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Nizam-e-Qanoon'),
            Text(
              'نظام قانون',
              style: TextStyle(fontSize: 12, fontFamily: 'NotoNastaliqUrdu'),
            ),
          ],
        ),
        actions: [
          // Anonymous mode toggle
          IconButton(
            onPressed: () => ref.read(anonymousModeProvider.notifier).toggle(),
            icon: Icon(isAnonymous ? Icons.visibility_off : Icons.visibility),
            tooltip: isAnonymous ? 'Anonymous Mode ON' : 'Anonymous Mode OFF',
            color: isAnonymous ? Colors.amber : Colors.white,
          ),
          IconButton(
            onPressed: () => context.push('/settings'),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // ── Anonymous mode banner ────────────────────────────────────
            if (isAnonymous)
              Container(
                padding: const EdgeInsets.all(12),
                margin: const EdgeInsets.only(bottom: 16),
                decoration: BoxDecoration(
                  color: Colors.amber[50],
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.amber),
                ),
                child: const Row(
                  children: [
                    Icon(Icons.visibility_off, color: Colors.amber),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Anonymous Mode: Your queries are not saved anywhere.',
                        style: TextStyle(fontSize: 13),
                      ),
                    ),
                  ],
                ),
              ),

            // ── Hero section ─────────────────────────────────────────────
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [AppTheme.primaryGreen, AppTheme.primaryGreenLight],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(16),
              ),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    AppConstants.appName,
                    style: TextStyle(
                      color: Colors.white, fontSize: 22, fontWeight: FontWeight.bold,
                    ),
                  ),
                  SizedBox(height: 4),
                  Text(
                    "Pakistan's First Intelligent Legal Infrastructure",
                    style: TextStyle(color: Colors.white70, fontSize: 13),
                  ),
                  SizedBox(height: 16),
                  Row(
                    children: [
                      _HeroStat(label: '900+', sublabel: 'Statutes'),
                      SizedBox(width: 24),
                      _HeroStat(label: '<2%', sublabel: 'Hallucination'),
                      SizedBox(width: 24),
                      _HeroStat(label: '100%', sublabel: 'Verified'),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),

            // ── Quick actions ─────────────────────────────────────────────
            Text('Quick Actions', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            GridView.count(
              crossAxisCount: 2,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              crossAxisSpacing: 12,
              mainAxisSpacing: 12,
              childAspectRatio: 1.3,
              children: [
                _QuickActionCard(
                  icon: Icons.search,
                  title: 'Search Laws',
                  subtitle: '900+ Pakistani statutes',
                  color: Colors.blue[700]!,
                  onTap: () => context.go('/search'),
                ),
                _QuickActionCard(
                  icon: Icons.smart_toy_outlined,
                  title: 'Ask Legal AI',
                  subtitle: 'Anti-hallucination RAG',
                  color: AppTheme.primaryGreen,
                  onTap: () => context.go('/qa'),
                ),
                _QuickActionCard(
                  icon: Icons.description_outlined,
                  title: 'Generate Document',
                  subtitle: 'Court-ready PDFs',
                  color: Colors.orange[700]!,
                  onTap: () => context.go('/documents'),
                ),
                _QuickActionCard(
                  icon: Icons.list_alt_outlined,
                  title: 'Legal Procedures',
                  subtitle: 'FIR, Bail, Divorce...',
                  color: Colors.purple[700]!,
                  onTap: () => context.go('/procedures'),
                ),
              ],
            ),
            const SizedBox(height: 24),

            // ── Common legal procedures ────────────────────────────────────
            Text('Common Legal Actions', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            ...AppConstants.officialPortals.entries.take(4).map(
              (e) => _ProcedureTile(
                title: e.key,
                url: e.value,
              ),
            ),

            const SizedBox(height: 24),

            // ── Disclaimer ────────────────────────────────────────────────
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.grey[100],
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: Colors.grey[300]!),
              ),
              child: const Text(
                'Disclaimer: Nizam-e-Qanoon provides legal information only, '
                'not legal advice. All responses are grounded in verified Pakistani '
                'statutes and court judgments. Please consult a qualified lawyer '
                'for specific legal advice.',
                style: TextStyle(fontSize: 12, color: Colors.grey),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HeroStat extends StatelessWidget {
  final String label;
  final String sublabel;
  const _HeroStat({required this.label, required this.sublabel});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Text(label, style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.bold)),
        Text(sublabel, style: const TextStyle(color: Colors.white60, fontSize: 11)),
      ],
    );
  }
}

class _QuickActionCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final Color color;
  final VoidCallback onTap;
  const _QuickActionCard({
    required this.icon, required this.title, required this.subtitle,
    required this.color, required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: color.withOpacity(0.1),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: color.withOpacity(0.3)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, color: color, size: 28),
            const SizedBox(height: 8),
            Text(title, style: TextStyle(fontWeight: FontWeight.w600, color: color)),
            Text(subtitle, style: const TextStyle(fontSize: 11, color: Colors.grey)),
          ],
        ),
      ),
    );
  }
}

class _ProcedureTile extends StatelessWidget {
  final String title;
  final String url;
  const _ProcedureTile({required this.title, required this.url});

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: const Icon(Icons.open_in_new, color: AppTheme.primaryGreen),
        title: Text(title, style: const TextStyle(fontSize: 14)),
        subtitle: Text(url, style: const TextStyle(fontSize: 11, color: Colors.grey)),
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
