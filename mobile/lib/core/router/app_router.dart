import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../presentation/screens/home/home_screen.dart';
import '../../presentation/screens/search/search_screen.dart';
import '../../presentation/screens/qa/qa_screen.dart';
import '../../presentation/screens/documents/document_list_screen.dart';
import '../../presentation/screens/documents/document_form_screen.dart';
import '../../presentation/screens/citations/citation_graph_screen.dart';
import '../../presentation/screens/procedures/procedure_list_screen.dart';
import '../../presentation/screens/procedures/procedure_detail_screen.dart';
import '../../presentation/screens/auth/login_screen.dart';
import '../../presentation/screens/auth/register_screen.dart';
import '../../presentation/screens/settings/settings_screen.dart';
import '../../presentation/screens/shell_screen.dart';

final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/',
    routes: [
      // ── Auth ───────────────────────────────────────────────
      GoRoute(path: '/login', builder: (ctx, state) => const LoginScreen()),
      GoRoute(path: '/register', builder: (ctx, state) => const RegisterScreen()),

      // ── Main shell with bottom navigation ──────────────────
      ShellRoute(
        builder: (ctx, state, child) => ShellScreen(child: child),
        routes: [
          GoRoute(path: '/', builder: (ctx, state) => const HomeScreen()),
          GoRoute(path: '/search', builder: (ctx, state) => const SearchScreen()),
          GoRoute(path: '/qa', builder: (ctx, state) => const QAScreen()),
          GoRoute(path: '/documents', builder: (ctx, state) => const DocumentListScreen()),
          GoRoute(
            path: '/documents/:type',
            builder: (ctx, state) => DocumentFormScreen(
              documentType: state.pathParameters['type']!,
            ),
          ),
          GoRoute(path: '/procedures', builder: (ctx, state) => const ProcedureListScreen()),
          GoRoute(
            path: '/procedures/:type',
            builder: (ctx, state) => ProcedureDetailScreen(
              actionType: state.pathParameters['type']!,
            ),
          ),
          GoRoute(
            path: '/citations/:statuteId',
            builder: (ctx, state) => CitationGraphScreen(
              statuteId: int.parse(state.pathParameters['statuteId']!),
            ),
          ),
          GoRoute(path: '/settings', builder: (ctx, state) => const SettingsScreen()),
        ],
      ),
    ],
  );
});
