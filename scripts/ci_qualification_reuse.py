#!/usr/bin/env python3
"""Conservative reuse of an actually completed PR job for report-only deltas.

This does not declare a test suite executed at a new SHA. GitHub's read-only
Actions API supplies the earlier run and its successful test step; git supplies
the complete cumulative ancestry and current diff. Failure to prove any part
means run the qualification again.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import io
import json
import os
import re
import subprocess
import zipfile
from pathlib import Path
import urllib.parse

REPORT_ROOT = 'docs/implementation/functional-completion-2026-12-28/'
REPORT_FILES = frozenset(
    REPORT_ROOT + name for name in (
        'ETAT-CONSOLIDE.md', 'MATRICE-EXECUTION.md', 'MATRICE-EXECUTION.csv'
    )
)
SHA = re.compile(r'[0-9a-f]{40}\Z')
SHA256 = re.compile(r'[0-9a-f]{64}\Z')


def report_only(path: str) -> bool:
    return path in REPORT_FILES or (
        path.startswith(REPORT_ROOT + 'preuves/')
        and path.endswith(('.md', '.csv', '.txt'))
    )


def git_delta(base: str, head: str, *, cumulative: bool = False) -> list[str]:
    if not SHA.fullmatch(base) or not SHA.fullmatch(head):
        raise ValueError('invalid SHA')
    separator = '...' if cumulative else '..'
    return subprocess.check_output(
        ['git', 'diff', '--name-only', '-z', '--no-renames', base + separator + head],
        timeout=30,
    ).decode('utf-8').split('\0')[:-1]


def git_ancestor(base: str, head: str) -> bool:
    if not SHA.fullmatch(base) or not SHA.fullmatch(head):
        return False
    return subprocess.run(
        ['git', 'merge-base', '--is-ancestor', base, head], timeout=15,
        check=False,
    ).returncode == 0


def funding_nonimpact(path: str) -> bool:
    # Only categories known excluded by the previous Funding server gate.
    # Unknown paths, contracts, CI changes and non-report docs require a run.
    return report_only(path) or path.startswith(('mobile/', 'frontend/', 'static/'))


def qualification_reference(
    runs: list[dict], jobs_for, proof_for, *, repository: str, pr: int, branch: str,
    base: str, head: str, run_id: int, workflow: str, job: str, step: str,
    scope_hash: str, ancestor=git_ancestor, delta=git_delta,
) -> dict | None:
    """Return evidence for a prior run, or no reference (run this suite).

    Runs are newest first. A newer eligible failing/incomplete run is never
    bypassed. Earlier successful skip-only runs are not themselves evidence.
    """
    for candidate in runs:
        candidate_id = candidate.get('id')
        if not isinstance(candidate_id, int) or candidate_id >= run_id:
            continue
        if (
            candidate.get('event') != 'pull_request'
            or candidate.get('path') != workflow
            or candidate.get('head_branch') != branch
            or (candidate.get('head_repository') or {}).get('full_name') != repository
        ):
            continue
        source = candidate.get('head_sha')
        if not isinstance(source, str) or not SHA.fullmatch(source):
            continue
        matching_pr = [
            p for p in candidate.get('pull_requests', [])
            if p.get('number') == pr
            and p.get('base', {}).get('ref') == 'main'
        ]
        if len(matching_pr) != 1:
            continue
        if not ancestor(source, head):
            continue
        changes = delta(source, head)
        if not all(report_only(path) for path in changes):
            continue
        if candidate.get('status') != 'completed' or candidate.get('conclusion') != 'success':
            return None
        named = [j for j in jobs_for(candidate_id) if j.get('name') == job]
        if len(named) != 1:
            return None
        result = named[0]
        if result.get('status') != 'completed':
            return None
        if result.get('conclusion') == 'skipped':
            continue
        if result.get('conclusion') != 'success':
            return None
        steps = [s for s in result.get('steps', []) if s.get('name') == step]
        if len(steps) != 1 or steps[0].get('conclusion') != 'success':
            return None
        # The embedded PR metadata in Actions API is live: after a new push,
        # older runs can show the NEW PR head/base. It is not a record of
        # what was qualified. Only the post-test immutable artifact is proof.
        proof_step = [
            s for s in result.get('steps', [])
            if s.get('name') == 'Upload Funding qualification reference'
        ]
        attempt = candidate.get('run_attempt')
        if (len(proof_step) != 1 or proof_step[0].get('conclusion') != 'success'
                or not isinstance(attempt, int) or attempt < 1):
            return None
        repo_id = (candidate.get('head_repository') or {}).get('id')
        if not isinstance(repo_id, int) or repo_id <= 0:
            return None
        proof = proof_for(candidate_id, source, attempt, repo_id)
        expected = {
            'repository': repository, 'pr': pr, 'head': source, 'base': base,
            'run_id': candidate_id, 'run_attempt': attempt, 'workflow': workflow,
            'job': job, 'step': step, 'merge_parents': [base, source],
            'scope_hash': scope_hash,
        }
        if not isinstance(proof, dict) or any(proof.get(k) != v for k, v in expected.items()):
            return None
        if not SHA.fullmatch(str(proof.get('tested_commit', ''))) or not SHA.fullmatch(str(proof.get('tested_tree', ''))):
            return None
        return {'id': candidate_id, 'sha': source, 'base': base, 'paths': len(changes)}
    return None


def api_json(path: str) -> dict:
    token = os.environ.get('GH_TOKEN', '')
    if not token:
        raise ValueError('read-only Actions token unavailable')
    # Origin is fixed, request targets are relative GitHub repository paths,
    # and redirects are not followed (the bearer must never leave this host).
    if not path.startswith('repos/') or any(c.isspace() for c in path) or '#' in path:
        raise ValueError('invalid Actions API path')
    connection = http.client.HTTPSConnection('api.github.com', timeout=15)
    try:
        connection.request(
            'GET', '/' + path,
            headers={'Authorization': 'Bearer ' + token,
                     'Accept': 'application/vnd.github+json',
                     'User-Agent': 'makolo-ci-qualification'},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Actions API response not successful')
        body = response.read(8 * 1024 * 1024 + 1)
        if len(body) > 8 * 1024 * 1024:
            raise ValueError('Actions API response too large')
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError('invalid Actions API response')
        return payload
    finally:
        connection.close()


def read_proof(repository: str, run_id: int, source: str, attempt: int, repo_id: int, branch: str) -> dict | None:
    """Read a tiny exact run artifact, not mutable PR metadata."""
    name = f'funding-qualification-{source}-{attempt}'
    listing = api_json(f'repos/{repository}/actions/runs/{run_id}/artifacts?per_page=100')
    artifacts = listing.get('artifacts', [])
    if listing.get('total_count') != len(artifacts):
        return None
    matches = [a for a in artifacts if a.get('name') == name]
    if len(matches) != 1:
        return None
    artifact = matches[0]
    source_run = artifact.get('workflow_run') or {}
    size = artifact.get('size_in_bytes')
    if (
        artifact.get('expired') is not False or source_run.get('id') != run_id
        or source_run.get('head_sha') != source or source_run.get('head_branch') != branch
        or source_run.get('repository_id') != repo_id or source_run.get('head_repository_id') != repo_id
        or not SHA256.fullmatch(str(artifact.get('digest', '')).removeprefix('sha256:'))
        or not isinstance(size, int)
        or not 0 < size <= 8192
    ):
        return None
    artifact_id = artifact.get('id')
    digest = artifact.get('digest') or ''
    if not isinstance(artifact_id, int) or artifact_id <= 0 or not digest.startswith('sha256:'):
        return None
    # gh follows the GitHub artifact redirect using the existing read-only
    # token. Validate the archive's advertised SHA-256 and parse bounded JSON
    # directly in memory; never extract or execute artifact content.
    archive = subprocess.check_output(
        ['gh', 'api', f'repos/{repository}/actions/artifacts/{artifact_id}/zip'],
        timeout=30,
    )
    if not 0 < len(archive) <= 8192 or hashlib.sha256(archive).hexdigest() != digest[7:]:
        return None
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        entries = bundle.infolist()
        if len(entries) != 1 or entries[0].filename != 'funding-qualification.json':
            return None
        if not 0 < entries[0].file_size <= 4096:
            return None
        return json.loads(bundle.read(entries[0]))


def funding_scope_hash() -> str:
    """Bind the verified command and proof policy to their exact versions."""
    digest = hashlib.sha256()
    for path in (
        '.github/workflows/funding-postgresql.yml',
        'scripts/ci_qualification_reuse.py',
        'scripts/test_ci_qualification_reuse.py',
    ):
        content = Path(path).read_bytes()
        digest.update(path.encode() + b'\0' + len(content).to_bytes(8, 'big') + content)
    return digest.hexdigest()


def read_jobs(repository: str, run_id: int) -> list[dict]:
    listing = api_json(f'repos/{repository}/actions/runs/{run_id}/jobs?filter=latest&per_page=100')
    jobs = listing.get('jobs', [])
    if listing.get('total_count') != len(jobs):
        raise ValueError('incomplete job listing')
    return jobs


def write_proof(args) -> None:
    """Emit after the real Funding job succeeded, only on trusted PR merge."""
    if args.event != 'pull_request' or not args.trusted_head or not args.pr:
        raise ValueError('only a trusted PR execution can qualify for reuse')
    if not SHA.fullmatch(args.base) or not SHA.fullmatch(args.head):
        raise ValueError('exact event commit IDs required')
    checkout = subprocess.check_output(
        ['git', 'rev-list', '--parents', '-n', '1', 'HEAD'], timeout=15
    ).decode().split()
    if len(checkout) != 3 or checkout[1:] != [args.base, args.head]:
        raise ValueError('checkout is not the exact PR merge of event base and head')
    payload = {
        'repository': args.repository, 'pr': args.pr,
        'base': args.base, 'head': args.head,
        'run_id': args.run_id, 'run_attempt': args.run_attempt,
        'workflow': '.github/workflows/funding-postgresql.yml',
        'job': 'funding-postgresql',
        'step': 'Run Funding PostgreSQL contracts and concurrency',
        'tested_commit': checkout[0], 'merge_parents': checkout[1:],
        'tested_tree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], timeout=15).decode().strip(),
        'scope_hash': funding_scope_hash(),
    }
    args.write_proof.write_text(json.dumps(payload, sort_keys=True) + '\n')


def select_funding(args) -> tuple[bool, str]:
    if args.event not in ('pull_request', 'push'):
        return True, 'full gate explicitly requested'
    changed = git_delta(args.base, args.head, cumulative=args.event == 'pull_request')
    if all(funding_nonimpact(path) for path in changed):
        return False, 'complete diff has no Funding server impact'
    if args.event != 'pull_request' or not args.pr or not args.trusted_head:
        return True, 'no eligible same-repository PR reference'
    repo = args.repository
    params = urllib.parse.urlencode({
        'branch': args.branch, 'event': 'pull_request', 'per_page': 20
    })
    runs = api_json(
        f'repos/{repo}/actions/workflows/funding-postgresql.yml/runs?{params}'
    )['workflow_runs']
    # Current and all future runs excluded. A newest-first API response is
    # expected, but enforce order on IDs for deterministic qualification.
    runs = sorted(runs, key=lambda run: run.get('id', 0), reverse=True)
    reference = qualification_reference(
        runs, lambda run: read_jobs(repo, run),
        lambda run, source, attempt, repo_id: read_proof(repo, run, source, attempt, repo_id, args.branch),
        repository=repo, pr=args.pr, branch=args.branch, base=args.base,
        head=args.head, run_id=args.run_id,
        workflow='.github/workflows/funding-postgresql.yml', job='funding-postgresql',
        step='Run Funding PostgreSQL contracts and concurrency', scope_hash=funding_scope_hash(),
    )
    if reference:
        return False, (
            f"reused actual Funding job run {reference['id']}, head {reference['sha']}, "
            f"base {reference['base']}; {reference['paths']} report-only paths since proof. "
            'No new PG execution claimed.'
        )
    return True, 'no complete equivalent successful qualification'


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--event', required=True)
    parser.add_argument('--base', default='')
    parser.add_argument('--head', required=True)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--branch', default='')
    parser.add_argument('--pr', type=int, default=0)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--run-attempt', type=int, default=1)
    parser.add_argument('--write-proof', type=Path)
    parser.add_argument('--trusted-head', action='store_true')
    args = parser.parse_args()
    if args.write_proof:
        write_proof(args)
        return 0
    try:
        run, reason = select_funding(args)
    except Exception as exc:
        # Do not emit request headers or arbitrary API response data.
        run, reason = True, 'cannot prove equivalence (' + type(exc).__name__ + ')'
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        output.write('run_suite=' + str(run).lower() + '\n')
    print('Funding PostgreSQL: ' + reason)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as output:
            output.write('Funding PostgreSQL: ' + reason + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
