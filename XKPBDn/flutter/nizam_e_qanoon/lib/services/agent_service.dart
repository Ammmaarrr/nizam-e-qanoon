import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/models.dart';

class AgentService {
  final String baseUrl;
  AgentService({this.baseUrl = 'http://localhost:8000'});

  Map<String, String> get _headers => {'Content-Type': 'application/json'};

  Future<AgentReply> opponent({
    required String side, required int round, required String phase,
    required String userArg, required String transcript, bool appealMode = false,
  }) async {
    return _post('/agent/opponent', {
      'side': side, 'round': round, 'phase': phase,
      'user_arg': userArg, 'transcript': transcript, 'appeal_mode': appealMode,
    });
  }

  Future<AgentReply> judge({
    required String side, required int round, required String phase,
    required String userArg, String zaraText = '', required String transcript,
    bool repeated = false, int temperament = 0, bool appealMode = false,
    String judgePersonality = 'neutral',
  }) async {
    return _post('/agent/judge', {
      'side': side, 'round': round, 'phase': phase,
      'user_arg': userArg, 'zara_text': zaraText, 'transcript': transcript,
      'repeated': repeated, 'temperament': temperament, 'appeal_mode': appealMode,
      'judge_personality': judgePersonality,
    });
  }

  Future<AgentReply> witness({
    required String side, required String question,
    required String history, required String witnessId, bool intro = false,
  }) async {
    return _post('/agent/witness', {
      'side': side, 'question': question, 'history': history,
      'witness_id': witnessId, 'intro': intro,
    });
  }

  /// Check if Zara wants to object to the user's argument/question.
  Future<ObjectionResult> objection({
    required String side, required String userArg,
    required String phase, required String transcript,
  }) async {
    final body = await _postRaw('/agent/objection', {
      'side': side, 'user_arg': userArg, 'phase': phase, 'transcript': transcript,
    });
    return ObjectionResult(
      objects: body['objects'] == true,
      type: body['type']?.toString() ?? 'none',
      text: body['text']?.toString() ?? '',
      textUr: body['text_ur']?.toString() ?? '',
      judgeRuling: body['judge_ruling']?.toString() ?? 'none',
      judgeText: body['judge_text']?.toString() ?? '',
    );
  }

  Future<VerdictResult> verdict({
    required String side, required String transcript,
    String burdenOfProof = 'beyond reasonable doubt', bool appealMode = false,
  }) async {
    final body = await _postRaw('/agent/verdict', {
      'side': side, 'transcript': transcript,
      'burden_of_proof': burdenOfProof, 'appeal_mode': appealMode,
    });
    return VerdictResult(
      outcome: body['outcome'] ?? 'acquittal',
      text: body['text'] ?? '',
      textUr: body['text_ur'],
    );
  }

  Future<Scorecard> scorecard({required String side, required String transcript}) async {
    final body = await _postRaw('/agent/scorecard', {'side': side, 'transcript': transcript});
    ScoreItem si(Map<String, dynamic>? m) => ScoreItem(m?['score'] ?? 0, m?['note'] ?? '');
    return Scorecard(
      legal: si(body['legal']),
      precedent: si(body['precedent']),
      persuasion: si(body['persuasion']),
      procedure: si(body['procedure']),
      total: body['total'] ?? 0,
      grade: body['grade'] ?? '—',
      overall: body['overall'] ?? '',
      zara: body['zara'] ?? 'Well argued, learned friend.',
    );
  }

  /// Detailed post-trial coaching report.
  Future<CoachReport> coach({required String side, required String transcript}) async {
    final body = await _postRaw('/agent/coach', {'side': side, 'transcript': transcript});
    return CoachReportJson.fromJson(body);
  }

  /// Generate a new practice case dynamically.
  Future<GeneratedCase> generateCase({
    String caseType = 'criminal', String difficulty = 'intermediate', String extraNotes = '',
  }) async {
    final body = await _postRaw('/agent/generate_case', {
      'case_type': caseType, 'difficulty': difficulty, 'extra_notes': extraNotes,
    });
    return GeneratedCase.fromJson(body);
  }

  /// Analyse a legal document text — extract facts, contradictions, missing evidence.
  Future<Map<String, dynamic>> analyzeEvidence({
    required String documentText, String docType = 'FIR',
  }) async {
    return _postRaw('/agent/analyze_evidence', {
      'document_text': documentText, 'doc_type': docType,
    });
  }

  Future<String> transcribeAudio(List<int> wavBytes) async {
    final uri = Uri.parse('$baseUrl/voice/stt');
    final req = http.MultipartRequest('POST', uri)
      ..files.add(http.MultipartFile.fromBytes('audio', wavBytes, filename: 'recording.wav'));
    final res = await req.send();
    final respBody = await res.stream.bytesToString();
    final json = jsonDecode(respBody);
    return json['text'] ?? '';
  }

  Future<List<int>> synthesize({required String text, required String voice}) async {
    final uri = Uri.parse('$baseUrl/voice/tts');
    final res = await http.post(uri, headers: _headers, body: jsonEncode({'text': text, 'voice': voice}));
    if (res.statusCode == 200 && res.bodyBytes.isNotEmpty) return res.bodyBytes;
    return [];
  }

  /// Whether the backend has Piper voice models installed.
  Future<bool> isTtsAvailable() async {
    try {
      final uri = Uri.parse('$baseUrl/health');
      final res = await http.get(uri);
      if (res.statusCode != 200) return false;
      final body = jsonDecode(res.body) as Map<String, dynamic>;
      return body['tts_available'] == true;
    } catch (_) {
      return false;
    }
  }

  Future<AgentReply> _post(String path, Map<String, dynamic> payload) async {
    final body = await _postRaw(path, payload);
    return AgentReply(
      text: body['text'] ?? '',
      textUr: body['text_ur'],
      expr: body['expr'] ?? 'neutral',
      citations: (body['citations'] as List<dynamic>?)
              ?.map((c) => Citation(c['ref']?.toString() ?? '', c['note']?.toString() ?? ''))
              .toList() ?? [],
      score: body['score'],
      conceded: body['conceded'] == true,
      referencesPrior: body['references_prior'] == true,
      witnessName: body['witness_name'],
      witnessPersonality: body['witness_personality'],
    );
  }

  Future<Map<String, dynamic>> _postRaw(String path, Map<String, dynamic> payload) async {
    try {
      final uri = Uri.parse('$baseUrl$path');
      final res = await http.post(uri, headers: _headers, body: jsonEncode(payload));
      if (res.statusCode == 200) return jsonDecode(res.body) as Map<String, dynamic>;
    } catch (e) {
      // ignore: avoid_print
      print('AgentService $path failed: $e');
    }
    return {};
  }
}

class AgentReply {
  final String text;
  final String? textUr;
  final String expr;
  final List<Citation> citations;
  final String? score;
  final bool conceded;
  final bool referencesPrior;
  final String? witnessName;       // set on witness replies
  final String? witnessPersonality;
  const AgentReply({
    required this.text, this.textUr, this.expr = 'neutral',
    this.citations = const [], this.score, this.conceded = false,
    this.referencesPrior = false,
    this.witnessName, this.witnessPersonality,
  });
}
