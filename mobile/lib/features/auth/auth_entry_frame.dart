import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../design/makolo_mark.dart';
import '../../design/makolo_theme.dart';
import '../../platform/links/legal_page_links.dart';

/// Editorial authentication frame; the compact device chooser keeps its identity.
class AuthEntryFrame extends StatelessWidget {
  const AuthEntryFrame({
    super.key,
    required this.title,
    this.subtitle,
    required this.child,
    this.onBack,
    this.onClose,
    this.footer = '',
    this.legalBaseUri,
    this.compactIdentity = false,
    this.compactForm = false,
    this.headerMessage = 'Makolo marche pour vous.',
  });

  final String title;
  final String? subtitle;
  final Widget child;
  final VoidCallback? onBack;
  final VoidCallback? onClose;
  final String footer;
  final Uri? legalBaseUri;
  final bool compactIdentity;
  final bool compactForm;
  final String headerMessage;

  @override
  Widget build(BuildContext context) {
    if (!compactIdentity) {
      return Theme(
        data: buildMakoloLightTheme(),
        child: _EditorialAuthFrame(entry: this),
      );
    }
    final textTheme = Theme.of(context).textTheme;
    final keyboardOpen = MediaQuery.viewInsetsOf(context).bottom > 0;
    final compact = MediaQuery.sizeOf(context).height < 700 || keyboardOpen;

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: const SystemUiOverlayStyle(
        statusBarColor: Colors.transparent,
        statusBarIconBrightness: Brightness.light,
        statusBarBrightness: Brightness.dark,
        systemNavigationBarColor: MakoloColors.indigo,
        systemNavigationBarIconBrightness: Brightness.light,
      ),
      child: Scaffold(
        backgroundColor: MakoloColors.indigo,
        resizeToAvoidBottomInset: true,
        body: SafeArea(
          child: LayoutBuilder(
            builder: (context, constraints) {
              final horizontal = constraints.maxWidth < 360
                  ? MakoloSpacing.md
                  : MakoloSpacing.lg;
              final vertical = compact ? MakoloSpacing.sm : MakoloSpacing.lg;

              final content = SingleChildScrollView(
                keyboardDismissBehavior:
                    ScrollViewKeyboardDismissBehavior.onDrag,
                padding: EdgeInsets.symmetric(
                  horizontal: horizontal,
                  vertical: vertical,
                ),
                child: ConstrainedBox(
                  constraints: BoxConstraints(
                    minHeight: constraints.maxHeight > vertical * 2
                        ? constraints.maxHeight - vertical * 2
                        : 0.0,
                  ),
                  child: Align(
                    alignment: compactIdentity
                        ? Alignment.topCenter
                        : Alignment.center,
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 440),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          if (!compactIdentity &&
                              (onBack != null || onClose != null))
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                if (onBack != null)
                                  IconButton(
                                    tooltip: 'Retour',
                                    onPressed: onBack,
                                    color: Colors.white,
                                    icon: const Icon(Icons.arrow_back_rounded),
                                  )
                                else
                                  const SizedBox(width: 48),
                                if (onClose != null)
                                  IconButton(
                                    tooltip: 'Fermer',
                                    onPressed: onClose,
                                    color: Colors.white,
                                    icon: const Icon(Icons.close_rounded),
                                  ),
                              ],
                            ),
                          SizedBox(
                            height: compactIdentity
                                ? (onClose == null
                                      ? MakoloSpacing.sm
                                      : MakoloSpacing.structure)
                                : compact
                                ? MakoloSpacing.xs
                                : MakoloSpacing.md,
                          ),
                          Center(
                            child: MakoloMark(
                              size: compactIdentity
                                  ? 42
                                  : compact
                                  ? 52
                                  : 64,
                              white: true,
                            ),
                          ),
                          SizedBox(
                            height: compactIdentity
                                ? MakoloSpacing.md
                                : compact
                                ? MakoloSpacing.md
                                : MakoloSpacing.lg,
                          ),
                          Text(
                            title,
                            textAlign: TextAlign.center,
                            style: textTheme.headlineSmall?.copyWith(
                              color: Colors.white,
                              fontWeight: FontWeight.w800,
                              height: 1.18,
                            ),
                          ),
                          if (subtitle != null &&
                              subtitle!.trim().isNotEmpty) ...[
                            const SizedBox(height: MakoloSpacing.sm),
                            Text(
                              subtitle!,
                              textAlign: TextAlign.center,
                              style: textTheme.bodyLarge?.copyWith(
                                color: Colors.white.withValues(alpha: 0.90),
                                height: 1.4,
                              ),
                            ),
                          ],
                          SizedBox(
                            height: compactIdentity
                                ? MakoloSpacing.lg
                                : compact
                                ? MakoloSpacing.lg
                                : MakoloSpacing.xl,
                          ),
                          child,
                          if (!keyboardOpen && footer.isNotEmpty) ...[
                            const SizedBox(height: MakoloSpacing.xl),
                            Text(
                              footer,
                              textAlign: TextAlign.center,
                              style: textTheme.bodySmall?.copyWith(
                                color: Colors.white.withValues(alpha: 0.74),
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                          if (!keyboardOpen && legalBaseUri != null)
                            Wrap(
                              alignment: WrapAlignment.center,
                              children: [
                                for (final page in MakoloLegalPage.values)
                                  TextButton(
                                    style: TextButton.styleFrom(
                                      foregroundColor: Colors.white,
                                    ),
                                    onPressed: () => openMakoloLegalPage(
                                      context,
                                      legalBaseUri!,
                                      page,
                                    ),
                                    child: Text(page.label),
                                  ),
                              ],
                            ),
                          const SizedBox(height: MakoloSpacing.md),
                        ],
                      ),
                    ),
                  ),
                ),
              );
              if (!compactIdentity) return content;
              return DecoratedBox(
                decoration: const BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      MakoloColors.indigo,
                      Color(0xFF4727C4),
                      MakoloColors.deep,
                    ],
                  ),
                ),
                child: Stack(
                  children: [
                    Positioned.fill(child: content),
                    if (onClose != null)
                      Positioned(
                        top: MakoloSpacing.xs,
                        right: MakoloSpacing.sm,
                        child: IconButton.filledTonal(
                          key: const Key('account-chooser-close'),
                          tooltip: 'Fermer',
                          onPressed: onClose,
                          style: IconButton.styleFrom(
                            backgroundColor: Colors.white.withValues(
                              alpha: 0.16,
                            ),
                            foregroundColor: Colors.white,
                            minimumSize: const Size(48, 48),
                          ),
                          icon: const Icon(Icons.close_rounded),
                        ),
                      ),
                  ],
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}

class _EditorialAuthFrame extends StatelessWidget {
  const _EditorialAuthFrame({required this.entry});

  final AuthEntryFrame entry;

  @override
  Widget build(BuildContext context) {
    final keyboardOpen = MediaQuery.viewInsetsOf(context).bottom > 0;
    final top = MediaQuery.paddingOf(context).top;
    final compact =
        entry.compactForm ||
        keyboardOpen ||
        MediaQuery.sizeOf(context).height < 700;
    final theme = Theme.of(context);
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: const SystemUiOverlayStyle(
        statusBarColor: Colors.transparent,
        statusBarIconBrightness: Brightness.light,
        statusBarBrightness: Brightness.dark,
        systemNavigationBarColor: MakoloColors.warm,
        systemNavigationBarIconBrightness: Brightness.dark,
      ),
      child: Scaffold(
        backgroundColor: MakoloColors.warm,
        resizeToAvoidBottomInset: true,
        body: Column(
          children: [
            ColoredBox(
              color: MakoloColors.indigo,
              child: SizedBox(width: double.infinity, height: top),
            ),
            Expanded(
              child: SafeArea(
                top: false,
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final horizontal = constraints.maxWidth < 360
                        ? MakoloSpacing.md
                        : MakoloSpacing.lg;
                    Widget readable(Widget child) => Center(
                      child: ConstrainedBox(
                        constraints: BoxConstraints(
                          maxWidth: 440 + horizontal * 2,
                        ),
                        child: Padding(
                          padding: EdgeInsets.symmetric(horizontal: horizontal),
                          child: child,
                        ),
                      ),
                    );
                    return SingleChildScrollView(
                      key: const Key('auth-editorial-scroll'),
                      keyboardDismissBehavior:
                          ScrollViewKeyboardDismissBehavior.onDrag,
                      child: ConstrainedBox(
                        constraints: BoxConstraints(
                          minHeight: constraints.maxHeight,
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                ClipPath(
                                  key: const Key('auth-editorial-header'),
                                  clipper: const _EditorialCurve(),
                                  child: DecoratedBox(
                                    decoration: const BoxDecoration(
                                      gradient: LinearGradient(
                                        begin: Alignment.topLeft,
                                        end: Alignment.bottomRight,
                                        colors: [
                                          MakoloColors.indigo,
                                          MakoloColors.deep,
                                        ],
                                      ),
                                    ),
                                    child: readable(
                                      Column(
                                        children: [
                                          if (entry.onBack != null ||
                                              entry.onClose != null)
                                            Row(
                                              mainAxisAlignment:
                                                  MainAxisAlignment
                                                      .spaceBetween,
                                              children: [
                                                if (entry.onBack != null)
                                                  IconButton(
                                                    tooltip: 'Retour',
                                                    onPressed: entry.onBack,
                                                    color: Colors.white,
                                                    icon: const Icon(
                                                      Icons.arrow_back_rounded,
                                                    ),
                                                  )
                                                else
                                                  const SizedBox(width: 48),
                                                if (entry.onClose != null)
                                                  IconButton(
                                                    tooltip: 'Fermer',
                                                    onPressed: entry.onClose,
                                                    color: Colors.white,
                                                    icon: const Icon(
                                                      Icons.close_rounded,
                                                    ),
                                                  ),
                                              ],
                                            )
                                          else
                                            SizedBox(height: compact ? 12 : 32),
                                          MakoloMark(
                                            size: compact ? 44 : 64,
                                            white: true,
                                          ),
                                          const SizedBox(
                                            height: MakoloSpacing.sm,
                                          ),
                                          Text(
                                            entry.headerMessage,
                                            textAlign: TextAlign.center,
                                            style: theme.textTheme.bodyMedium
                                                ?.copyWith(
                                                  color: Colors.white,
                                                  height: 1.4,
                                                ),
                                          ),
                                          SizedBox(height: compact ? 30 : 48),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                                readable(
                                  Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.stretch,
                                    children: [
                                      const SizedBox(height: MakoloSpacing.sm),
                                      Semantics(
                                        header: true,
                                        child: Text(
                                          entry.title,
                                          style: theme.textTheme.headlineSmall
                                              ?.copyWith(
                                                fontSize: 28,
                                                fontWeight: FontWeight.w600,
                                                color: MakoloColors.ink,
                                                height: 1.2,
                                              ),
                                        ),
                                      ),
                                      if (entry.subtitle != null &&
                                          entry.subtitle!.trim().isNotEmpty &&
                                          entry.subtitle !=
                                              'Makolo marche pour vous.') ...[
                                        const SizedBox(
                                          height: MakoloSpacing.sm,
                                        ),
                                        Text(entry.subtitle!),
                                      ],
                                      SizedBox(
                                        height: entry.compactForm
                                            ? MakoloSpacing.compact
                                            : MakoloSpacing.lg,
                                      ),
                                      entry.child,
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            if (!keyboardOpen &&
                                (entry.footer.isNotEmpty ||
                                    entry.legalBaseUri != null))
                              readable(
                                Padding(
                                  padding: const EdgeInsets.only(
                                    top: MakoloSpacing.sm,
                                    bottom: MakoloSpacing.sm,
                                  ),
                                  child: Column(
                                    children: [
                                      if (entry.footer.isNotEmpty)
                                        Text(
                                          entry.footer,
                                          textAlign: TextAlign.center,
                                          style: theme.textTheme.bodySmall,
                                        ),
                                      if (entry.legalBaseUri != null)
                                        Wrap(
                                          alignment: WrapAlignment.center,
                                          children: [
                                            for (final page
                                                in MakoloLegalPage.values)
                                              TextButton(
                                                style: TextButton.styleFrom(
                                                  foregroundColor:
                                                      MakoloColors.deep,
                                                  minimumSize: const Size(
                                                    48,
                                                    48,
                                                  ),
                                                  padding:
                                                      const EdgeInsets.symmetric(
                                                        horizontal:
                                                            MakoloSpacing.sm,
                                                      ),
                                                  textStyle: const TextStyle(
                                                    fontSize: 12,
                                                    fontWeight: FontWeight.w500,
                                                  ),
                                                ),
                                                onPressed: () =>
                                                    openMakoloLegalPage(
                                                      context,
                                                      entry.legalBaseUri!,
                                                      page,
                                                    ),
                                                child: Text(
                                                  page.label,
                                                  textAlign: TextAlign.center,
                                                ),
                                              ),
                                          ],
                                        ),
                                    ],
                                  ),
                                ),
                              )
                            else
                              const SizedBox(height: MakoloSpacing.md),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _EditorialCurve extends CustomClipper<Path> {
  const _EditorialCurve();

  @override
  Path getClip(Size size) => Path()
    ..lineTo(size.width, 0)
    ..lineTo(size.width, size.height - 14)
    ..cubicTo(
      size.width * .62,
      size.height + 22,
      size.width * .30,
      size.height - 40,
      0,
      size.height - 12,
    )
    ..close();

  @override
  bool shouldReclip(covariant _EditorialCurve oldClipper) => false;
}
