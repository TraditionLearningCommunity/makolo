import 'package:flutter/widgets.dart';
import 'package:go_router/go_router.dart';

import '../../app/runtime/app_runtime.dart';
import 'now_screen.dart';

StatefulShellBranch nowBranch(AppRuntime runtime) => StatefulShellBranch(
  routes: [
    GoRoute(
      path: '/now',
      builder: (context, state) {
        final repository = runtime.personal!;
        final profileId = repository.store.profileId;
        final sessionProfileId = runtime.session?.profileId;
        if (sessionProfileId != null && sessionProfileId != profileId) {
          return const SizedBox.shrink();
        }
        return NowScreen(
          repository: repository,
          api: sessionProfileId == profileId ? runtime.api : null,
          profileId: profileId,
          sync: runtime.sync,
          actorContext: runtime.actorContext,
          tokens: runtime.tokens,
        );
      },
    ),
  ],
);
