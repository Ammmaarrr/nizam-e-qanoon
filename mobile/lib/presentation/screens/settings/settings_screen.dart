import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../../core/constants/app_constants.dart';
import '../../../core/theme/app_theme.dart';
import '../../providers/locale_provider.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isUrdu = ref.watch(localeProvider).languageCode == 'ur';
    final isAnonymous = ref.watch(anonymousModeProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        children: [
          // ── Language ────────────────────────────────────────────────────
          const _SectionHeader('Language / زبان'),
          ListTile(
            leading: const Icon(Icons.language, color: AppTheme.primaryGreen),
            title: const Text('Interface Language'),
            trailing: SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'en', label: Text('English')),
                ButtonSegment(value: 'ur', label: Text('اردو')),
              ],
              selected: {isUrdu ? 'ur' : 'en'},
              onSelectionChanged: (v) => ref.read(localeProvider.notifier).setLanguage(v.first),
            ),
          ),

          // ── Privacy ────────────────────────────────────────────────────
          const _SectionHeader('Privacy / رازداری'),
          SwitchListTile(
            title: const Text('Anonymous Mode'),
            subtitle: const Text('Queries are processed in RAM only — nothing saved'),
            value: isAnonymous,
            activeColor: AppTheme.primaryGreen,
            secondary: Icon(isAnonymous ? Icons.visibility_off : Icons.visibility,
                color: isAnonymous ? Colors.amber : AppTheme.primaryGreen),
            onChanged: (_) => ref.read(anonymousModeProvider.notifier).toggle(),
          ),

          // ── Legal disclaimer ────────────────────────────────────────────
          const _SectionHeader('Disclaimer'),
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Text(
              'Nizam-e-Qanoon provides legal information based on verified Pakistani statutes '
              'and court judgments. This is NOT legal advice. No attorney-client relationship '
              'is established. For specific legal matters, please consult a qualified Pakistani lawyer.',
              style: TextStyle(fontSize: 13, color: Colors.grey, height: 1.5),
            ),
          ),

          // ── Official sources ────────────────────────────────────────────
          const _SectionHeader('Official Sources'),
          ...AppConstants.officialPortals.entries.map(
            (e) => ListTile(
              dense: true,
              leading: const Icon(Icons.open_in_new, color: AppTheme.primaryGreen, size: 18),
              title: Text(e.key, style: const TextStyle(fontSize: 14)),
              subtitle: Text(e.value, style: const TextStyle(fontSize: 11)),
              onTap: () async {
                final uri = Uri.parse(e.value);
                if (await canLaunchUrl(uri)) launchUrl(uri, mode: LaunchMode.externalApplication);
              },
            ),
          ),

          // ── About ────────────────────────────────────────────────────────
          const _SectionHeader('About'),
          const ListTile(
            leading: Icon(Icons.info_outline, color: AppTheme.primaryGreen),
            title: Text('Nizam-e-Qanoon v1.0.0'),
            subtitle: Text('Senior Design Project — GIKI 2023-2027'),
          ),
          const ListTile(
            leading: Icon(Icons.school, color: AppTheme.primaryGreen),
            title: Text('Ghulam Ishaq Khan Institute'),
            subtitle: Text('Faculty of Computer Science & Engineering'),
          ),

          // ── Logout ────────────────────────────────────────────────────────
          const SizedBox(height: 16),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: OutlinedButton.icon(
              icon: const Icon(Icons.logout, color: Colors.red),
              label: const Text('Logout', style: TextStyle(color: Colors.red)),
              style: OutlinedButton.styleFrom(side: const BorderSide(color: Colors.red)),
              onPressed: () async {
                const storage = FlutterSecureStorage();
                await storage.deleteAll();
              },
            ),
          ),
          const SizedBox(height: 32),
        ],
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  final String title;
  const _SectionHeader(this.title);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 4),
      child: Text(
        title.toUpperCase(),
        style: const TextStyle(
          fontSize: 12, fontWeight: FontWeight.w700,
          color: AppTheme.primaryGreen, letterSpacing: 1.2,
        ),
      ),
    );
  }
}
