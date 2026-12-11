# Google Web auth entry — CSP and presentation

PR 522: Accounts owns identity and allauth remains the OAuth Web implementation.
The CSP form-action directive permits the exact Google accounts HTTPS origin
only on /login/, /account/register/ and /auth/google/login/. Other directives
and all other surfaces retain their existing security policy; no global wildcard.
POST, CSRF, OAuth state and PKCE are unchanged.

Both Web entry pages use one full-width provider partial, a local Google G asset,
and explicit light/dark button styles. The Flutter presentation component uses
the same local image, label, dimensions and color scheme with a required caller
action. Native Google authentication is a separate Accounts/API/runtime slice:
the current Flutter runtime has no Google-to-JWT exchange, so the widget must
not be mounted as a working sign-in action until that contract is implemented.
Do not use a browser-only Web session as a Flutter session.

Verify in Chromium on the actual local server: both entry routes submit their
same-origin CSRF form, redirect to accounts.google.com, and return through the
configured 9999 callback. Inspect no secrets or OAuth state in shared logs.
Targeted Django tests: core.test_frontend_security and
accounts.test_web_account_journeys. Flutter: google_sign_in_button_test.dart,
canonical Mobile Format and Mobile CI. Real Google callback remains a separate
acceptance test; a 302 or a displayed button does not prove authentication.
