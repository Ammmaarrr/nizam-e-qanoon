import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:open_file/open_file.dart';
import '../../../core/api/api_client.dart';

class DocumentFormScreen extends ConsumerStatefulWidget {
  final String documentType;
  const DocumentFormScreen({super.key, required this.documentType});

  @override
  ConsumerState<DocumentFormScreen> createState() => _DocumentFormScreenState();
}

class _DocumentFormScreenState extends ConsumerState<DocumentFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final Map<String, TextEditingController> _controllers = {};
  bool _loading = false;
  int _currentStep = 0;
  Map<String, dynamic>? _templateInfo;
  List<dynamic> _questions = [];

  @override
  void initState() {
    super.initState();
    _loadTemplate();
  }

  Future<void> _loadTemplate() async {
    try {
      final types = await ApiClient.instance.getDocumentTypes();
      final template = types.firstWhere(
        (t) => t['document_type'] == widget.documentType,
        orElse: () => null,
      );
      if (template != null) {
        setState(() {
          _templateInfo = template as Map<String, dynamic>;
          _questions = (template['interview_questions'] as List<dynamic>?) ?? [];
          for (final q in _questions) {
            final varName = q['variable'] as String;
            _controllers[varName] = TextEditingController();
          }
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to load template: $e'), backgroundColor: Colors.red),
        );
      }
    }
  }

  @override
  void dispose() {
    for (final c in _controllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_templateInfo?['title_en'] as String? ?? 'Generate Document'),
      ),
      body: _templateInfo == null
          ? const Center(child: CircularProgressIndicator())
          : Form(
              key: _formKey,
              child: Stepper(
                currentStep: _currentStep,
                onStepContinue: _onStepContinue,
                onStepCancel: _onStepCancel,
                controlsBuilder: (ctx, details) => Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Row(
                    children: [
                      ElevatedButton(
                        onPressed: _loading ? null : details.onStepContinue,
                        child: _loading && _currentStep == _questions.length
                            ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : Text(_currentStep == _questions.length ? 'Generate PDF' : 'Next'),
                      ),
                      if (_currentStep > 0) ...[
                        const SizedBox(width: 8),
                        TextButton(onPressed: details.onStepCancel, child: const Text('Back')),
                      ],
                    ],
                  ),
                ),
                steps: [
                  ..._questions.asMap().entries.map((entry) {
                    final q = entry.value;
                    final varName = q['variable'] as String;
                    final question = q['question'] as String;

                    return Step(
                      title: Text(question, style: const TextStyle(fontSize: 14)),
                      isActive: _currentStep >= entry.key,
                      state: _currentStep > entry.key ? StepState.complete : StepState.indexed,
                      content: TextFormField(
                        controller: _controllers[varName],
                        decoration: InputDecoration(
                          labelText: varName.replaceAll('_', ' ').toUpperCase(),
                          hintText: q['placeholder'] as String? ?? '',
                        ),
                        keyboardType: q['input_type'] == 'number'
                            ? TextInputType.number
                            : q['input_type'] == 'date'
                                ? TextInputType.datetime
                                : TextInputType.multiline,
                        maxLines: q['input_type'] == 'textarea' ? 5 : 1,
                        validator: (v) => (v == null || v.isEmpty) ? 'This field is required' : null,
                      ),
                    );
                  }),

                  // Final confirmation step
                  Step(
                    title: const Text('Generate Document'),
                    isActive: _currentStep >= _questions.length,
                    content: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Ready to generate your court-ready PDF document.'),
                        const SizedBox(height: 8),
                        Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: Colors.orange[50],
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: const Text(
                            '⚠️ Disclaimer: Please have this document reviewed by a qualified Pakistani lawyer before use in court.',
                            style: TextStyle(fontSize: 12),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
    );
  }

  void _onStepContinue() {
    if (_currentStep < _questions.length) {
      // Validate current step
      final q = _questions[_currentStep];
      final varName = q['variable'] as String;
      final controller = _controllers[varName];
      if (controller?.text.isEmpty ?? true) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Please fill in this field'), backgroundColor: Colors.red),
        );
        return;
      }
      setState(() => _currentStep++);
    } else {
      _generateDocument();
    }
  }

  void _onStepCancel() {
    if (_currentStep > 0) setState(() => _currentStep--);
  }

  Future<void> _generateDocument() async {
    setState(() => _loading = true);

    try {
      final variables = <String, dynamic>{};
      for (final entry in _controllers.entries) {
        variables[entry.key] = entry.value.text;
      }

      final result = await ApiClient.instance.generateDocument(
        documentType: widget.documentType,
        variables: variables,
      );

      final pdfBase64 = result['pdf_base64'] as String;
      final filename = result['filename'] as String;

      // Save PDF to device
      final bytes = base64Decode(pdfBase64);
      final dir = await getApplicationDocumentsDirectory();
      final file = File('${dir.path}/$filename');
      await file.writeAsBytes(bytes);

      if (mounted) {
        // Show success + open PDF
        showDialog(
          context: context,
          builder: (ctx) => AlertDialog(
            title: const Text('Document Generated!'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.check_circle, color: Colors.green, size: 48),
                const SizedBox(height: 8),
                Text('Saved as: $filename'),
                const SizedBox(height: 8),
                Text(result['disclaimer'] as String? ?? '', style: const TextStyle(fontSize: 11, color: Colors.grey)),
              ],
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
              ElevatedButton(
                onPressed: () {
                  Navigator.pop(ctx);
                  OpenFile.open(file.path);
                },
                child: const Text('Open PDF'),
              ),
            ],
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Generation failed: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      setState(() => _loading = false);
    }
  }
}
