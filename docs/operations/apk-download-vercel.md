# Android APK download on Makolo Vercel

## Public endpoints (Makolo test environment)

- `https://makolo-seven.vercel.app/makolo-app/`: downloads the current APK file `makolo-app-debug.apk`.
- `https://makolo-seven.vercel.app/makolo-app/makolo-app-debug.apk`: same file, explicitly named.
- `/makolo-app/<nom_apk>.apk/`: resolves to the corresponding APK **only if the named object has been uploaded to Vercel Blob**.
- `/makolo-apk`: backward-compatible download alias.

These routes are Vercel rewrites (HTTP 200), **not Django pages or browser redirects**. The project-level Vercel Routing rules currently serve them, and `vercel.json` contains equivalent rewrites for future code deployments. Do not add large binary APKs to Git or the Django static directory.

## Storage and initial file

- Vercel public Blob store: `makolo-apk-downloads` (`store_U5rAn9kqCgNef26W`).
- Stable public Blob pathname: `makolo-app-debug.apk`.
- The initially uploaded APK came from successful Android Build run `41455456475` (2026-11-02); it targets PythonAnywhere, not the latest PR #522 runtime.
- An APK is a test/debug package, not a production signed Play Store release.

## Lightweight automatic refresh (once configured)

`.github/workflows/mobile-android-build.yml` already builds and validates Android, then stores a GitHub artifact. After a successful build from the trusted #522 branch, it optionally uploads the same APK to Vercel Blob, **without a new Vercel deployment**.

A repository maintainer needs to configure the GitHub Actions repository secret `MAKOLO_BLOB_READ_WRITE_TOKEN` with the Vercel project's `BLOB_READ_WRITE_TOKEN`. Configure this secret inside GitHub Settings > Secrets and variables > Actions; do not paste it into a commit, issue, documentation, chat, or build logs. Before this secret exists, the upload step safely skips publication and announces that fact in the job log.

The job uses `@vercel/blob` multipart upload, validates APK ZIP integrity, preserves the stable pathname, and uses `allowOverwrite: true`. New releases become available under the same download address once the Vercel CDN/browser cache refreshes. This upload is scoped to the #522 branch within the canonical repository; forked PRs cannot publish.

For a separately named artifact, upload its APK to the same public Blob store under that filename and use `/makolo-app/<nom_apk>.apk/`; unknown names correctly return 404. Avoid accumulating unused versions in a Hobby store.

## Checks

A HEAD request to `/makolo-app/` should return `200`, `content-type: application/vnd.android.package-archive`, `content-disposition: attachment`, and the actual file's `content-length` (initially 269599907 bytes). `/makolo-app/makolo-app-debug.apk` should behave identically. The root Makolo page and API remain separate from these download rules.

SQLite on local/PythonAnywhere, Neon on Vercel, and the open PR #522 are unaffected by APK hosting. The GitHub main branch must not be merged automatically.
