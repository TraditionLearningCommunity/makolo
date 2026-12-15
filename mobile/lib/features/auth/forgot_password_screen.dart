import 'package:flutter/material.dart';

import '../../app/providers.dart';
import '../../auth/auth_repository.dart';
import '../../design/makolo_theme.dart';
import 'auth_error_messages.dart';
import 'auth_components.dart';
import 'auth_entry_frame.dart';

Future<String?> showForgotPasswordDialog(
  BuildContext context, {
  required AppRuntime runtime,
  String initialEmail = '',
}) {
  return Navigator.of(context).push<String>(
    MaterialPageRoute<String>(
      fullscreenDialog: true,
      builder: (_) =>
          _ForgotPasswordDialog(runtime: runtime, initialEmail: initialEmail),
    ),
  );
}

class _ForgotPasswordDialog extends StatefulWidget {
  const _ForgotPasswordDialog({
    required this.runtime,
    required this.initialEmail,
  });

  final AppRuntime runtime;
  final String initialEmail;

  @override
  State<_ForgotPasswordDialog> createState() => _ForgotPasswordDialogState();
}

class _ForgotPasswordDialogState extends State<_ForgotPasswordDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _email;
  bool _busy = false;
  bool _sent = false;
  bool _externalDelivery = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _email = TextEditingController(text: widget.initialEmail);
  }

  @override
  void dispose() {
    _email.dispose();
    super.dispose();
  }

  String? _validateEmail(String? value) {
    final email = value?.trim() ?? '';
    if (email.isEmpty || !email.contains('@')) {
      return 'Indiquez une adresse e-mail valide.';
    }
    return null;
  }

  Future<void> _submit() async {
    if (_busy || !_formKey.currentState!.validate()) return;
    final api = widget.runtime.api;
    if (api == null) {
      setState(() {
        _error = 'La récupération est indisponible sur cette installation pour le moment.';
      });
      return;
    }

    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await AuthRepository(
        api,
        widget.runtime.tokens,
      ).forgotPassword(email: _email.text.trim());
      if (!mounted) return;
      setState(() {
        _sent = true;
        _externalDelivery = result.externalDelivery;
      });
    } on Object catch (error) {
      final message = await resolvedAuthErrorMessage(
        error,
        fallback: 'Envoi impossible pour le moment. Réessayez dans un instant.',
      );
      if (!mounted) return;
      setState(() {
        _error = message;
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final dialogTitle = !_sent
        ? 'Mot de passe oublié ?'
        : _externalDelivery
        ? 'Consultez votre boîte de réception'
        : 'Demande prise en compte';
    final confirmationMessage = _externalDelivery
        ? 'Si un compte possède l’adresse vérifiée ${_email.text.trim()}, Makolo a traité '
              'la demande de réinitialisation. Consultez votre boîte de '
              'réception et le dossier spam. Ouvrez le lien reçu pour choisir '
              'un nouveau mot de passe, puis revenez vous connecter.'
        : 'La demande a été prise en compte. Cet environnement Makolo ne '
              'délivre pas encore les e-mails vers une boîte réelle. Aucun '
              'message ne peut donc arriver ici pour le moment.';

    return PopScope(
      canPop: !_busy,
      child: AuthEntryFrame(
        title: dialogTitle,
        onBack: _busy ? null : () => Navigator.of(context).pop(),
        legalBaseUri:
            widget.runtime.api?.baseUri ?? widget.runtime.config?.api.baseUri,
        child: _sent
            ? Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Semantics(
                    liveRegion: true,
                    child: Text(
                      confirmationMessage,
                      style: const TextStyle(height: 1.45),
                    ),
                  ),
                  const SizedBox(height: MakoloSpacing.lg),
                  MakoloAuthPrimaryButton(
                    label: 'Fermer',
                    onPressed: () =>
                        Navigator.of(context).pop(_email.text.trim()),
                  ),
                ],
              )
            : Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text(
                      'Indiquez l’adresse e-mail vérifiée de votre compte. Par sécurité, Makolo ne confirme pas ici si un compte y est associé.',
                    ),
                    const SizedBox(height: MakoloSpacing.lg),
                    MakoloAuthField(
                      fieldKey: const Key('forgot-email'),
                      label: 'Adresse e-mail',
                      hint: 'Votre e-mail',
                      controller: _email,
                      enabled: !_busy,
                      keyboardType: TextInputType.emailAddress,
                      autofillHints: const [AutofillHints.email],
                      textInputAction: TextInputAction.done,
                      validator: _validateEmail,
                      onFieldSubmitted: (_) => _submit(),
                      prefixIcon: Icons.alternate_email,
                    ),
                    if (_error != null) ...[
                      const SizedBox(height: MakoloSpacing.md),
                      Semantics(
                        liveRegion: true,
                        child: Text(
                          _error!,
                          style: const TextStyle(
                            color: MakoloColors.danger,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: MakoloSpacing.lg),
                    MakoloAuthPrimaryButton(
                      buttonKey: const Key('forgot-submit'),
                      label: 'Envoyer',
                      busy: _busy,
                      onPressed: _submit,
                    ),
                    MakoloAuthTextAction(
                      label: 'Annuler',
                      onPressed: _busy
                          ? null
                          : () => Navigator.of(context).pop(),
                    ),
                  ],
                ),
              ),
      ),
    );
  }
}
