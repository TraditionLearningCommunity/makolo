import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../app/providers.dart';
import '../../auth/auth_repository.dart';
import '../../design/makolo_theme.dart';
import 'auth_components.dart';
import 'auth_entry_frame.dart';
import 'auth_error_messages.dart';
import 'google_auth_entry.dart';

class SignupScreen extends StatefulWidget {
  const SignupScreen({
    super.key,
    required this.runtime,
    required this.onBackToLogin,
    required this.onAuthenticated,
  });
  final AppRuntime runtime;
  final ValueChanged<String> onBackToLogin;
  final VoidCallback onAuthenticated;
  @override
  State<SignupScreen> createState() => _SignupScreenState();
}

enum _IdentifierAvailability {
  idle,
  checking,
  available,
  unavailable,
  unableToCheck,
}

class _SignupScreenState extends State<SignupScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _username = TextEditingController();
  final _firstName = TextEditingController();
  final _lastName = TextEditingController();
  final _phone = TextEditingController();
  final _password = TextEditingController();
  final _passwordConfirm = TextEditingController();
  final _emailFocus = FocusNode();
  final _usernameFocus = FocusNode();
  final _firstNameFocus = FocusNode();
  final _lastNameFocus = FocusNode();
  final _phoneFocus = FocusNode();
  final _passwordFocus = FocusNode();
  final _passwordConfirmFocus = FocusNode();
  bool _busy = false;
  bool _googleBusy = false;
  bool _showPassword = false;
  bool _showPasswordConfirm = false;
  bool _rememberOnDevice = false;
  String? _error;
  Timer? _draftTimer;
  Timer? _usernameAvailabilityTimer;
  int _usernameAvailabilityVersion = 0;
  _IdentifierAvailability _usernameAvailability = _IdentifierAvailability.idle;
  String? _usernameAvailabilityMessage;
  bool _restoringDraft = false;
  bool _showOptional = false;
  @override
  void initState() {
    super.initState();
    for (final controller in [
      _email,
      _username,
      _firstName,
      _lastName,
      _phone,
    ]) {
      controller.addListener(_scheduleDraftSave);
    }
    _username.addListener(_scheduleUsernameAvailabilityCheck);
    unawaited(_restoreDraft());
  }

  Future<void> _restoreDraft() async {
    Map<String, dynamic>? draft;
    try {
      final saved = await widget.runtime.interactions?.read('signup');
      if (saved == null) return;
      draft = Map<String, dynamic>.from(saved);
    } catch (_) {
      // An optional draft cannot prevent creating an account.
      return;
    }
    if (!mounted || draft.isEmpty) return;
    _restoringDraft = true;
    _email.text = draft['email'] is String ? draft['email'] as String : '';
    _username.text = draft['username'] is String
        ? draft['username'] as String
        : '';
    _firstName.text = draft['first_name'] is String
        ? draft['first_name'] as String
        : '';
    _lastName.text = draft['last_name'] is String
        ? draft['last_name'] as String
        : '';
    _phone.text = draft['phone'] is String ? draft['phone'] as String : '';
    _rememberOnDevice = draft['remember_on_device'] == true;
    _showOptional =
        _firstName.text.isNotEmpty ||
        _lastName.text.isNotEmpty ||
        _phone.text.isNotEmpty;
    _restoringDraft = false;
    if (mounted) setState(() {});
  }

  void _scheduleDraftSave() {
    if (_restoringDraft || _busy) return;
    _draftTimer?.cancel();
    _draftTimer = Timer(const Duration(milliseconds: 250), () {
      if (mounted) unawaited(_saveDraft());
    });
  }

  Future<void> _saveDraft() async {
    try {
      await widget.runtime.interactions?.save('signup', {
        'email': _email.text.trim(),
        'username': _username.text.trim(),
        'first_name': _firstName.text.trim(),
        'last_name': _lastName.text.trim(),
        'phone': _phone.text.trim(),
        'remember_on_device': _rememberOnDevice,
      });
    } catch (_) {
      // No passwords are persisted in this draft.
    }
  }

  @override
  void dispose() {
    _draftTimer?.cancel();
    _usernameAvailabilityTimer?.cancel();
    for (final controller in [
      _email,
      _username,
      _firstName,
      _lastName,
      _phone,
      _password,
      _passwordConfirm,
    ]) {
      controller.dispose();
    }
    for (final focus in [
      _emailFocus,
      _usernameFocus,
      _firstNameFocus,
      _lastNameFocus,
      _phoneFocus,
      _passwordFocus,
      _passwordConfirmFocus,
    ]) {
      focus.dispose();
    }
    super.dispose();
  }

  String? _optionalEmail(String? value) {
    final email = value?.trim() ?? '';
    if (email.isNotEmpty && !email.contains('@')) {
      return 'Indiquez une adresse e-mail valide ou laissez ce champ vide.';
    }
    return null;
  }

  String _loginHint() {
    final username = _normalizedUsername(_username.text);
    if (username.isNotEmpty) return '@$username';
    return _email.text.trim();
  }

  String _normalizedUsername(String value) {
    final trimmed = value.trim().toLowerCase();
    return trimmed.startsWith('@') ? trimmed.substring(1) : trimmed;
  }

  String? _localUsernameError(String value) {
    final normalized = _normalizedUsername(value);
    if (normalized.isEmpty) {
      return 'Choisissez un Identifiant Makolo.';
    }
    if (normalized.length < 3 || normalized.length > 30) {
      return 'Utilisez entre 3 et 30 caractères.';
    }
    final pattern = RegExp(r'^[a-z0-9](?:[a-z0-9._-]{1,28}[a-z0-9])?$');
    if (!pattern.hasMatch(normalized)) {
      return 'Utilisez lettres, chiffres, points, tirets ou underscores.';
    }
    const reserved = {
      'admin',
      'api',
      'help',
      'login',
      'logout',
      'makolo',
      'me',
      'support',
      'system',
    };
    if (reserved.contains(normalized)) {
      return 'Cet Identifiant Makolo est réservé.';
    }
    return null;
  }

  String? _requiredUsername(String? value) {
    final error = _localUsernameError(value ?? '');
    if (error != null) return error;
    if (_usernameAvailability == _IdentifierAvailability.unavailable) {
      return _usernameAvailabilityMessage ??
          'Cet Identifiant Makolo n’est pas disponible.';
    }
    return null;
  }

  void _scheduleUsernameAvailabilityCheck() {
    if (_restoringDraft) return;
    _usernameAvailabilityTimer?.cancel();
    _usernameAvailabilityVersion += 1;
    final version = _usernameAvailabilityVersion;
    final normalized = _normalizedUsername(_username.text);
    final localError = _localUsernameError(normalized);
    if (localError != null) {
      if (mounted) {
        setState(() {
          _usernameAvailability = _IdentifierAvailability.idle;
          _usernameAvailabilityMessage = null;
        });
      }
      return;
    }
    if (mounted) {
      setState(() {
        _usernameAvailability = _IdentifierAvailability.checking;
        _usernameAvailabilityMessage = 'Vérification…';
      });
    }
    _usernameAvailabilityTimer = Timer(
      const Duration(milliseconds: 400),
      () => unawaited(_checkUsernameAvailability(normalized, version)),
    );
  }

  Future<void> _checkUsernameAvailability(
    String normalized,
    int version,
  ) async {
    final api = widget.runtime.api;
    if (api == null) {
      if (!mounted || version != _usernameAvailabilityVersion) return;
      setState(() {
        _usernameAvailability = _IdentifierAvailability.unableToCheck;
        _usernameAvailabilityMessage =
            'Impossible de vérifier cet identifiant.';
      });
      return;
    }
    try {
      final response = await api.publicGet(
        'api/v1/accounts/auth/identifier/availability/?value=${Uri.encodeQueryComponent(normalized)}',
      );
      final payload = response.jsonObject();
      if (!mounted ||
          version != _usernameAvailabilityVersion ||
          _normalizedUsername(_username.text) != normalized) {
        return;
      }
      final available = payload['available'] == true;
      setState(() {
        _usernameAvailability = available
            ? _IdentifierAvailability.available
            : _IdentifierAvailability.unavailable;
        _usernameAvailabilityMessage = available
            ? 'Identifiant Makolo disponible.'
            : 'Cet Identifiant Makolo n’est pas disponible.';
      });
    } on Object catch (error) {
      final message = await resolvedAuthErrorMessage(
        error,
        fallback: 'Impossible de vérifier cet identifiant.',
      );
      if (!mounted ||
          version != _usernameAvailabilityVersion ||
          _normalizedUsername(_username.text) != normalized) {
        return;
      }
      setState(() {
        _usernameAvailability = _IdentifierAvailability.unableToCheck;
        _usernameAvailabilityMessage = message;
      });
    }
  }

  String? _requiredPassword(String? value) {
    if (value == null || value.length < 8) {
      return 'Utilisez au moins 8 caractères.';
    }
    return null;
  }

  String? _confirmPassword(String? value) {
    if (value != _password.text) {
      return 'Les deux mots de passe doivent être identiques.';
    }
    return null;
  }

  Future<void> _submit() async {
    if (_busy || _googleBusy || !(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    final api = widget.runtime.api;
    if (api == null) {
      setState(() {
        _error = 'Création de compte indisponible.';
      });
      return;
    }
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final email = _email.text.trim();
      await AuthRepository(api, widget.runtime.tokens).registerAndLogin(
        email: email.isEmpty ? null : email,
        username: _username.text.trim(),
        password: _password.text,
        passwordConfirm: _passwordConfirm.text,
        firstName: _firstName.text.trim(),
        lastName: _lastName.text.trim(),
        phone: _phone.text.trim(),
        rememberOnDevice: _rememberOnDevice,
      );
      TextInput.finishAutofillContext(shouldSave: true);
      _draftTimer?.cancel();
      try {
        await widget.runtime.interactions?.clear('signup');
      } catch (_) {
        // Optional draft cleanup must not undo successful registration.
      }
      if (!mounted) return;
      widget.onAuthenticated();
    } on Object catch (error) {
      final message = await resolvedSignupErrorMessage(error);
      if (!mounted) return;
      setState(() => _error = message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AuthEntryFrame(
      legalBaseUri:
          widget.runtime.api?.baseUri ?? widget.runtime.config?.api.baseUri,
      title: 'Créer un compte',
      compactForm: true,
      headerMessage: 'Avance, tout est déjà prêt.',
      onBack: (_busy || _googleBusy)
          ? null
          : () => widget.onBackToLogin(_loginHint()),
      child: AutofillGroup(
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              GoogleAuthEntry(
                runtime: widget.runtime,
                enabled: !_busy,
                onBusyChanged: (busy) => setState(() => _googleBusy = busy),
                onAuthenticated: widget.onAuthenticated,
              ),
              MakoloAuthField(
                fieldKey: const Key('signup-username'),
                label: 'Identifiant Makolo',
                hint: 'Votre identifiant',
                controller: _username,
                focusNode: _usernameFocus,
                enabled: !_busy && !_googleBusy,
                autofillHints: const [AutofillHints.username],
                textInputAction: TextInputAction.next,
                prefixIcon: Icons.person_outline,
                validator: _requiredUsername,
                onEditingComplete: () => _passwordFocus.requestFocus(),
              ),
              if (_usernameAvailability != _IdentifierAvailability.idle) ...[
                const SizedBox(height: MakoloSpacing.xs),
                Semantics(
                  liveRegion: true,
                  child: Text(
                    _usernameAvailabilityMessage ?? '',
                    key: const Key('signup-username-availability'),
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: switch (_usernameAvailability) {
                        _IdentifierAvailability.available =>
                          MakoloColors.success,
                        _IdentifierAvailability.unavailable =>
                          MakoloColors.danger,
                        _IdentifierAvailability.unableToCheck =>
                          MakoloColors.lightMuted,
                        _IdentifierAvailability.checking =>
                          MakoloColors.lightMuted,
                        _IdentifierAvailability.idle => MakoloColors.lightMuted,
                      },
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
              const SizedBox(height: MakoloSpacing.sm),
              MakoloAuthField(
                fieldKey: const Key('signup-password'),
                label: 'Mot de passe',
                hint: '8 caractères minimum',
                controller: _password,
                focusNode: _passwordFocus,
                enabled: !_busy && !_googleBusy,
                obscureText: !_showPassword,
                autofillHints: const [AutofillHints.newPassword],
                textInputAction: TextInputAction.next,
                prefixIcon: Icons.lock_outline,
                validator: _requiredPassword,
                onEditingComplete: () => _passwordConfirmFocus.requestFocus(),
                suffixIcon: IconButton(
                  tooltip: _showPassword
                      ? 'Masquer le mot de passe'
                      : 'Afficher le mot de passe',
                  onPressed: (_busy || _googleBusy)
                      ? null
                      : () => setState(() => _showPassword = !_showPassword),
                  icon: Icon(
                    _showPassword ? Icons.visibility_off : Icons.visibility,
                    color: MakoloColors.deep,
                  ),
                ),
              ),
              const SizedBox(height: MakoloSpacing.sm),
              MakoloAuthField(
                fieldKey: const Key('signup-password-confirm'),
                label: 'Confirmer le mot de passe',
                hint: 'Répétez le mot de passe',
                controller: _passwordConfirm,
                focusNode: _passwordConfirmFocus,
                enabled: !_busy && !_googleBusy,
                obscureText: !_showPasswordConfirm,
                autofillHints: const [AutofillHints.newPassword],
                textInputAction: TextInputAction.next,
                prefixIcon: Icons.lock_outline,
                validator: _confirmPassword,
                onEditingComplete: () => _emailFocus.requestFocus(),
                suffixIcon: IconButton(
                  tooltip: _showPasswordConfirm
                      ? 'Masquer la confirmation'
                      : 'Afficher la confirmation',
                  onPressed: (_busy || _googleBusy)
                      ? null
                      : () => setState(
                          () => _showPasswordConfirm = !_showPasswordConfirm,
                        ),
                  icon: Icon(
                    _showPasswordConfirm
                        ? Icons.visibility_off
                        : Icons.visibility,
                    color: MakoloColors.deep,
                  ),
                ),
              ),
              const SizedBox(height: MakoloSpacing.sm),
              MakoloAuthField(
                fieldKey: const Key('signup-email'),
                label: 'Adresse e-mail (facultatif)',
                hint: 'Votre e-mail',
                controller: _email,
                focusNode: _emailFocus,
                enabled: !_busy && !_googleBusy,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.email],
                textInputAction: _showOptional
                    ? TextInputAction.next
                    : TextInputAction.done,
                prefixIcon: Icons.alternate_email,
                validator: _optionalEmail,
                onEditingComplete: _showOptional
                    ? () => _firstNameFocus.requestFocus()
                    : null,
                onFieldSubmitted: _showOptional ? null : (_) => _submit(),
              ),
              const SizedBox(height: MakoloSpacing.sm),
              OutlinedButton(
                key: const Key('signup-optional-toggle'),
                onPressed: (_busy || _googleBusy)
                    ? null
                    : () {
                        FocusManager.instance.primaryFocus?.unfocus();
                        setState(() => _showOptional = !_showOptional);
                      },
                style: OutlinedButton.styleFrom(
                  foregroundColor: MakoloColors.deep,
                  minimumSize: const Size(48, 48),
                  side: const BorderSide(color: Color(0xFF8C859D)),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(MakoloRadii.control),
                  ),
                ),
                child: Row(
                  children: [
                    const Expanded(
                      child: Text('Autres informations facultatives'),
                    ),
                    Icon(_showOptional ? Icons.expand_less : Icons.expand_more),
                  ],
                ),
              ),
              const SizedBox(height: MakoloSpacing.sm),
              if (_showOptional) ...[
                MakoloAuthField(
                  fieldKey: const Key('signup-first-name'),
                  label: 'Prénom (facultatif)',
                  hint: 'Prénom',
                  controller: _firstName,
                  focusNode: _firstNameFocus,
                  enabled: !_busy && !_googleBusy,
                  autofillHints: const [AutofillHints.givenName],
                  textInputAction: TextInputAction.next,
                  prefixIcon: Icons.badge_outlined,
                  onEditingComplete: () => _lastNameFocus.requestFocus(),
                ),
                const SizedBox(height: MakoloSpacing.sm),
                MakoloAuthField(
                  fieldKey: const Key('signup-last-name'),
                  label: 'Nom (facultatif)',
                  hint: 'Nom',
                  controller: _lastName,
                  focusNode: _lastNameFocus,
                  enabled: !_busy && !_googleBusy,
                  autofillHints: const [AutofillHints.familyName],
                  textInputAction: TextInputAction.next,
                  prefixIcon: Icons.badge_outlined,
                  onEditingComplete: () => _phoneFocus.requestFocus(),
                ),
                const SizedBox(height: MakoloSpacing.sm),
                MakoloAuthField(
                  fieldKey: const Key('signup-phone'),
                  label: 'Téléphone (facultatif)',
                  hint: 'Numéro de téléphone',
                  controller: _phone,
                  focusNode: _phoneFocus,
                  enabled: !_busy && !_googleBusy,
                  keyboardType: TextInputType.phone,
                  autofillHints: const [AutofillHints.telephoneNumber],
                  textInputAction: TextInputAction.done,
                  prefixIcon: Icons.phone_outlined,
                  onFieldSubmitted: (_) => _submit(),
                ),
                const SizedBox(height: MakoloSpacing.sm),
              ],
              MakoloQuickAccessChoice(
                value: _rememberOnDevice,
                onChanged: (_busy || _googleBusy)
                    ? null
                    : (value) {
                        setState(() => _rememberOnDevice = value);
                        _scheduleDraftSave();
                      },
              ),
              if (_error != null) ...[
                const SizedBox(height: MakoloSpacing.sm),
                Semantics(
                  liveRegion: true,
                  child: Text(
                    _error!,
                    style: const TextStyle(
                      color: MakoloColors.danger,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
              const SizedBox(height: MakoloSpacing.compact),
              MakoloAuthPrimaryButton(
                buttonKey: const Key('signup-submit'),
                label: 'Créer mon compte',
                busy: _busy,
                onPressed: _googleBusy ? null : _submit,
              ),
              const SizedBox(height: MakoloSpacing.sm),
              Wrap(
                alignment: WrapAlignment.center,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  const Text('Déjà un compte ?'),
                  MakoloAuthTextAction(
                    label: 'Se connecter',
                    underline: true,
                    onPressed: (_busy || _googleBusy)
                        ? null
                        : () => widget.onBackToLogin(_loginHint()),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
