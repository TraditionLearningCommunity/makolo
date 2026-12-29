#!/usr/bin/env python3
"""Select the exact archive of a verified, trusted Android workflow run."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

SHA = re.compile(r'[0-9a-f]{40}\Z')
DIGEST = re.compile(r'sha256:([0-9a-f]{64})\Z')
BRANCH = 'fix/discover-a-continuation-context-20261014'
TRUSTED_BRANCHES = {BRANCH, 'main'}


def verify_firebase_request(*, event: str, ref: str, mode: str, backend: str, override: str) -> None:
    if (
        event != 'workflow_dispatch' or ref != 'refs/heads/main'
        or mode != 'full' or backend != 'vercel' or override
    ):
        raise ValueError(
            'Firebase requires explicit main dispatch, full validation, canonical Vercel only, no API override'
        )


def gh_json(path: str) -> dict:
    return json.loads(subprocess.check_output(['gh', 'api', path], timeout=30))


MAIN_QUALIFICATION = {
    '.github/workflows/ci.yml': ('aggregate-main-status', {'push'}),
    '.github/workflows/security-supply-chain.yml': ('security-supply-chain', {'push', 'schedule', 'workflow_dispatch'}),
    '.github/workflows/mobile-ci.yml': ('flutter-checks', {'push', 'workflow_dispatch'}),
    '.github/workflows/api-contract.yml': ('openapi', {'push'}),
}


def verify_qualified_main(*, repository: str, sha: str, current_run_id: int, api=gh_json) -> None:
    """Conservative exact-SHA release gate; missing evidence refuses distribution."""
    if not SHA.fullmatch(sha):
        raise ValueError('expected main commit must be a full SHA')
    ref = api(f'repos/{repository}/git/ref/heads/main')
    if ref.get('object', {}).get('sha') != sha:
        raise ValueError('main advanced or source does not match current main')
    params = urllib.parse.urlencode({'branch': 'main', 'head_sha': sha, 'per_page': 100})
    listing = api(f'repos/{repository}/actions/runs?{params}')
    runs = listing.get('workflow_runs', [])
    if listing.get('total_count') != len(runs):
        raise ValueError('incomplete main qualification listing')
    latest = {}
    for run in sorted(runs, key=lambda item: item.get('id', 0), reverse=True):
        path = run.get('path')
        event = run.get('event')
        if run.get('id') == current_run_id or not path:
            continue
        allowed = MAIN_QUALIFICATION.get(path, (None, {'push'}))[1]
        if event not in allowed:
            continue
        if (
            run.get('head_sha') != sha or run.get('head_branch') != 'main'
            or (run.get('head_repository') or {}).get('full_name') != repository
        ):
            raise ValueError('unexpected main qualification source')
        latest.setdefault(path, run)
    for path, run in latest.items():
        if run.get('status') != 'completed' or run.get('conclusion') != 'success':
            raise ValueError(f'main qualification not successful: {path}')
    for path, (job_name, _) in MAIN_QUALIFICATION.items():
        run = latest.get(path)
        if run is None:
            raise ValueError(f'no exact main qualification: {path}')
        run_id = run['id']
        jobs_listing = api(f'repos/{repository}/actions/runs/{run_id}/jobs?filter=latest&per_page=100')
        jobs = jobs_listing.get('jobs', [])
        actual = [j for j in jobs if j.get('name') == job_name]
        if jobs_listing.get('total_count') != len(jobs) or len(actual) != 1:
            raise ValueError(f'missing or ambiguous main qualification job: {job_name}')
        if (
            actual[0].get('run_id') != run_id or actual[0].get('status') != 'completed'
            or actual[0].get('conclusion') != 'success'
        ):
            raise ValueError(f'main qualification job not successful: {job_name}')



def select_artifact(
    run: dict, listing: dict, job_listing: dict, *, repository: str, run_id: int, sha: str,
    backend: str,
) -> dict:
    if not SHA.fullmatch(sha):
        raise ValueError('expected commit must be a full SHA')
    repo = run.get('repository') or {}
    head_repo = run.get('head_repository') or {}
    source_branch = run.get('head_branch')
    if (
        run.get('id') != run_id or run.get('status') != 'completed'
        or run.get('conclusion') != 'success'
        or source_branch not in TRUSTED_BRANCHES or run.get('head_sha') != sha
        or repo.get('full_name') != repository or head_repo.get('full_name') != repository
        or not repo.get('id') or repo.get('id') != head_repo.get('id')
    ):
        raise ValueError('run is not a successful exact-SHA trusted-branch build')

    workflow = run.get('path')
    if workflow == '.github/workflows/mobile-android-build.yml' and backend == 'vercel':
        if run.get('event') not in ('pull_request', 'workflow_dispatch') or (
            source_branch == 'main' and run.get('event') != 'workflow_dispatch'
        ):
            raise ValueError('unexpected Android build event')
        name = f'makolo-dev-debug-apk-{sha}'
        expected_job = 'android-debug-build'
        required_steps = {'Validate remote DEV API', 'Upload DEV APK'}
        if source_branch == 'main':
            required_steps |= {'Prepare stable DEV signing for trusted Makolo builds',
                               'Verify DEV Android identity and report Google OAuth SHA-1'}
    elif workflow == '.github/workflows/mobile-apk.yml':
        if run.get('event') != 'workflow_dispatch':
            raise ValueError('package publication requires explicit manual packaging')
        if backend == 'pythonanywhere' and run.get('event') != 'workflow_dispatch':
            raise ValueError('PythonAnywhere requires explicit packaging')
        label = {'vercel': 'vercel-pr522', 'pythonanywhere': 'pythonanywhere'}.get(backend)
        if not label:
            raise ValueError('unknown backend')
        name = f'makolo-android-dev-{label}-{sha}'
        expected_job = 'package-dev-debug-apk'
        upload = (
            'Publish Android DEV debug APK (Vercel PR 522)' if backend == 'vercel'
            else 'Publish Android DEV debug APK (PythonAnywhere)'
        )
        # Manual overrides remain available for private/test downloads, but
        # the backend label alone does not prove the actual API configuration.
        required_steps = {
            'Verify canonical backend for public release eligibility', upload,
            'Prepare stable DEV signing for all trusted DEV APKs',
            'Verify DEV Android identity and report Google OAuth SHA-1',
        }
    else:
        raise ValueError('not a supported Android build for this backend')

    jobs = job_listing.get('jobs', [])
    if job_listing.get('total_count') != len(jobs):
        raise ValueError('incomplete job listing')
    matches = [j for j in jobs if j.get('name') == expected_job]
    if len(matches) != 1:
        raise ValueError('source build job missing or ambiguous')
    job = matches[0]
    successful = {s.get('name') for s in job.get('steps', []) if s.get('conclusion') == 'success'}
    if (
        job.get('run_id') != run_id or job.get('status') != 'completed'
        or job.get('conclusion') != 'success' or not required_steps <= successful
    ):
        raise ValueError('canonical backend and artifact-upload steps were not successful')

    artifacts = listing.get('artifacts', [])
    if listing.get('total_count') != len(artifacts):
        raise ValueError('incomplete artifact listing')
    matches = [a for a in artifacts if a.get('name') == name]
    if len(matches) != 1:
        raise ValueError('missing or ambiguous exact artifact')
    artifact = matches[0]
    from_run = artifact.get('workflow_run') or {}
    digest = DIGEST.fullmatch(artifact.get('digest') or '')
    if (
        artifact.get('expired') is not False
        or not isinstance(artifact.get('id'), int) or artifact['id'] <= 0
        or not isinstance(artifact.get('size_in_bytes'), int) or artifact['size_in_bytes'] <= 0
        or not digest
        or from_run.get('id') != run_id or from_run.get('head_sha') != sha
        or from_run.get('head_branch') != source_branch
        or from_run.get('repository_id') != repo['id']
        or from_run.get('head_repository_id') != repo['id']
    ):
        raise ValueError('artifact provenance, availability or SHA-256 not established')
    return {'artifact_id': artifact['id'], 'sha256': digest.group(1), 'name': name, 'source_branch': source_branch}


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == 'verify-firebase-request':
        parser = argparse.ArgumentParser()
        parser.add_argument('--event', required=True)
        parser.add_argument('--ref', required=True)
        parser.add_argument('--mode', required=True)
        parser.add_argument('--backend', required=True)
        parser.add_argument('--override', required=True)
        args = parser.parse_args(sys.argv[2:])
        try:
            verify_firebase_request(**vars(args))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == 'verify-qualified-main':
        parser = argparse.ArgumentParser()
        parser.add_argument('--repository', required=True)
        parser.add_argument('--sha', required=True)
        parser.add_argument('--current-run-id', type=int, required=True)
        args = parser.parse_args(sys.argv[2:])
        try:
            verify_qualified_main(**vars(args))
        except (ValueError, subprocess.SubprocessError) as exc:
            parser.error(str(exc))
        return 0
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-json', type=Path, required=True)
    parser.add_argument('--artifacts-json', type=Path, required=True)
    parser.add_argument('--jobs-json', type=Path, required=True)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--sha', required=True)
    parser.add_argument('--backend', choices=('vercel', 'pythonanywhere'), required=True)
    args = parser.parse_args()
    try:
        artifact = select_artifact(
            json.loads(args.run_json.read_text()),
            json.loads(args.artifacts_json.read_text()),
            json.loads(args.jobs_json.read_text()), repository=args.repository,
            run_id=args.run_id, sha=args.sha, backend=args.backend,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(artifact))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
