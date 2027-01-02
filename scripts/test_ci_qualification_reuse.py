from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.ci_qualification_reuse import (
    git_delta, git_ancestor, qualification_reference, report_only, select_funding, write_proof, read_proof, api_json,
)

BASE = '1' * 40
PRIOR = '2' * 40
HEAD = '3' * 40
REPO = 'TraditionLearningCommunity/makolo'
BRANCH = 'feature'
WORKFLOW = '.github/workflows/funding-postgresql.yml'
JOB = 'funding-postgresql'
STEP = 'Run Funding PostgreSQL contracts and concurrency'
SCOPE = 'a' * 64
REPORT = 'docs/implementation/functional-completion-2026-12-28/preuves/palier-48/rapport.md'


def prior_run(run_id=100):
    return {
        'id': run_id, 'event': 'pull_request', 'path': WORKFLOW,
        'head_branch': BRANCH, 'head_sha': PRIOR,
        'head_repository': {'full_name': REPO, 'id': 12}, 'status': 'completed', 'run_attempt': 1,
        'conclusion': 'success', 'pull_requests': [
            {'number': 522, 'head': {'sha': PRIOR}, 'base': {'sha': BASE, 'ref': 'main'}}
        ],
    }


def prior_job(conclusion='success', step='success'):
    return [{
        'name': JOB, 'status': 'completed', 'conclusion': conclusion,
        'steps': [{'name': STEP, 'conclusion': step}, {'name': 'Upload Funding qualification reference', 'conclusion': 'success'}]
    }]


def proof(run_id, source, attempt, repository_id):
    return {
        'repository': REPO, 'pr': 522, 'head': source, 'base': BASE, 'run_id': run_id,
        'run_attempt': attempt, 'workflow': WORKFLOW, 'job': JOB, 'step': STEP,
        'merge_parents': [BASE, source], 'tested_commit': '4'*40, 'tested_tree': '5'*40,
        'scope_hash': SCOPE,
    }


def decide(runs=None, job_func=lambda _: prior_job(), paths=(REPORT,), ancestor=True, proof_func=proof):
    return qualification_reference(
        runs if runs is not None else [prior_run()], job_func, proof_func, repository=REPO,
        pr=522, branch=BRANCH, base=BASE, head=HEAD, run_id=500,
        workflow=WORKFLOW, job=JOB, step=STEP, scope_hash=SCOPE,
        ancestor=lambda *_: ancestor, delta=lambda *_: list(paths),
    )


class QualificationPolicyTest(unittest.TestCase):
    def test_verified_reference_and_reports(self):
        self.assertEqual(decide(), {'id': 100, 'sha': PRIOR, 'base': BASE, 'paths': 1})

    def test_change_from_reference_not_just_last_commit(self):
        for path in ('funding/models.py', 'tests/funding_test.py',
                     '.github/workflows/funding-postgresql.yml',
                     'docs/ux/Makolo_Contrat.md', 'docs/ux/makolo-2027/implementation/README.md',
                     'readiness/services.py', 'scripts/new_tool.py', 'new_library/code.py'):
            with self.subTest(path=path):
                self.assertIsNone(decide(paths=(REPORT, path)))

    def test_nonancestor_rebase_or_force_push_rejected(self):
        self.assertIsNone(decide(ancestor=False))

    def test_reference_metadata_required(self):
        for key, value in (
            ('head_repository', {'full_name': 'fork/makolo'}),
            ('head_branch', 'other'), ('event', 'push'), ('path', 'other.yml'),
            ('pull_requests', []), ('head_sha', 'not_a_sha'), ('id', 500),
        ):
            run = prior_run()
            run[key] = value
            with self.subTest(key=key):
                self.assertIsNone(decide([run]))
        for key, val in (('base', {'sha': '4' * 40, 'ref': 'other'}), ('number', 523)):
            run = prior_run()
            run['pull_requests'][0][key] = val
            with self.subTest(mismatch=key):
                self.assertIsNone(decide([run]))

    def test_more_recent_red_or_cancelled_cannot_be_bypassed(self):
        for conclusion in ('failure', 'cancelled', 'timed_out'):
            run = prior_run(101)
            run['conclusion'] = conclusion
            self.assertIsNone(decide([run, prior_run()]))
        run = prior_run(101)
        run['status'] = 'in_progress'
        self.assertIsNone(decide([run, prior_run()]))

    def test_actual_job_and_test_step_required(self):
        for job in ([], prior_job('failure'), prior_job(step='skipped'),
                    [{'name': JOB, 'status': 'completed', 'conclusion': 'success'}]):
            self.assertIsNone(decide(job_func=lambda _: job))

    def test_reused_skip_is_not_fresh_evidence(self):
        self.assertIsNone(decide(job_func=lambda _: prior_job('skipped')))
        ref = decide(
            [prior_run(101), prior_run(100)],
            job_func=lambda id: prior_job('skipped') if id == 101 else prior_job(),
        )
        self.assertEqual(ref['id'], 100)

    def test_manual_and_unknown_paths_run(self):
        args = argparse.Namespace(event='workflow_dispatch', base='', head=HEAD)
        self.assertTrue(select_funding(args)[0])
        args.event = 'push'
        args.base = BASE
        with patch('scripts.ci_qualification_reuse.git_delta', return_value=['unknown/file.py']):
            self.assertTrue(select_funding(args)[0])
        with patch('scripts.ci_qualification_reuse.git_delta', return_value=[REPORT]):
            self.assertFalse(select_funding(args)[0])

    def test_only_evidence_reports_classified(self):
        self.assertTrue(report_only(REPORT))
        self.assertFalse(report_only('docs/ux/makolo-2027/implementation/README.md'))
        self.assertFalse(report_only(REPORT + '.py'))

    def test_actual_git_ancestry_and_cumulative_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            try:
                os.chdir(tmp)
                def git(*command):
                    return subprocess.check_output(['git', *command], stderr=subprocess.DEVNULL).decode().strip()
                git('init', '-q')
                git('config', 'user.email', 'test@example.invalid')
                git('config', 'user.name', 'test')
                def commit(path, data):
                    p = Path(path)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(data)
                    git('add', '--', path)
                    git('commit', '-qm', path)
                    return git('rev-parse', 'HEAD')
                base = commit('initial.txt', 'base')
                prior = commit('funding/test.py', 'runtime')
                head = commit(REPORT, 'report')
                self.assertTrue(git_ancestor(prior, head))
                self.assertFalse(git_ancestor(head, prior))
                self.assertEqual(git_delta(prior, head), [REPORT])
                self.assertEqual(set(git_delta(base, head, cumulative=True)), {REPORT, 'funding/test.py'})
                later = commit('new_module/test.py', 'new')
                self.assertFalse(all(report_only(p) for p in git_delta(prior, later)))
            finally:
                os.chdir(old)

    def test_mutable_pr_metadata_is_not_proof(self):
        run = prior_run()
        run['pull_requests'][0]['head']['sha'] = HEAD
        run['pull_requests'][0]['base']['sha'] = '9' * 40
        self.assertIsNone(decide([run], proof_func=lambda *_: None))
        self.assertEqual(decide([run])['id'], 100)

    def test_exact_immutable_base_head_scope_attempt_and_merge_parents(self):
        for key, val in (
            ('base', '9'*40), ('head', HEAD), ('run_id', 999),
            ('run_attempt', 2), ('pr', 523), ('scope_hash', 'b'*64),
            ('merge_parents', [HEAD, BASE]), ('tested_tree', None),
            ('workflow', 'other.yml'), ('job', 'other'), ('repository', 'fork/repo')
        ):
            def mutated(*args):
                return dict(proof(*args), **{key: val})
            with self.subTest(key=key):
                self.assertIsNone(decide(proof_func=mutated))

    def test_no_prior_artifact_step_or_untrusted_repository_id(self):
        job = prior_job()
        job[0]['steps'].pop()
        self.assertIsNone(decide(job_func=lambda _: job))
        run = prior_run()
        del run['head_repository']['id']
        self.assertIsNone(decide([run]))

    def test_actual_merge_parents_recorded_and_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            try:
                os.chdir(tmp)
                def git(*command):
                    return subprocess.check_output(['git', *command], stderr=subprocess.DEVNULL).decode().strip()
                git('init', '-q')
                git('config', 'user.email', 'test@example.invalid')
                git('config', 'user.name', 'test')
                def change(file, value):
                    Path(file).write_text(value)
                    git('add', file)
                    git('commit', '-qm', file)
                    return git('rev-parse', 'HEAD')
                change('initial', 'common')
                git('branch', 'feature')
                base = change('base', 'base')
                git('checkout', '-q', 'feature')
                head = change('feature.txt', 'head')
                git('checkout', '--detach', '-q', base)
                git('merge', '--no-ff', '-m', 'PR merge', head)
                checkout = git('rev-parse', 'HEAD')
                args = argparse.Namespace(
                    event='pull_request', trusted_head=True, pr=522, base=base,
                    head=head, run_id=100, run_attempt=2, repository=REPO,
                    write_proof=Path(tmp) / 'proof.json',
                )
                with patch('scripts.ci_qualification_reuse.funding_scope_hash', return_value=SCOPE):
                    write_proof(args)
                    actual = json.loads(args.write_proof.read_text())
                    self.assertEqual(actual['merge_parents'], [base, head])
                    self.assertEqual(actual['tested_commit'], checkout)
                    self.assertEqual(actual['run_attempt'], 2)
                    args.base = head
                    with self.assertRaises(ValueError):
                        write_proof(args)
            finally:
                os.chdir(old)

    def test_bounded_digest_bound_artifact_parsing(self):
        def archive(name, payload):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as data:
                data.writestr(name, payload)
            return buf.getvalue()
        def get(payload, filename='funding-qualification.json', digest=True):
            raw = archive(filename, payload)
            listing = {'total_count': 1, 'artifacts': [{
                'name': f'funding-qualification-{PRIOR}-1', 'id': 23,
                'digest': 'sha256:' + (hashlib.sha256(raw).hexdigest() if digest else 'c'*64),
                'size_in_bytes': len(raw), 'expired': False,
                'workflow_run': {'id': 100, 'head_sha': PRIOR, 'head_branch': BRANCH,
                                 'repository_id': 12, 'head_repository_id': 12},
            }]}
            with patch('scripts.ci_qualification_reuse.api_json', return_value=listing), patch(
                    'scripts.ci_qualification_reuse.subprocess.check_output', return_value=raw):
                return read_proof(REPO, 100, PRIOR, 1, 12, BRANCH)
        payload = json.dumps(proof(100, PRIOR, 1, 12))
        self.assertEqual(get(payload)['base'], BASE)
        self.assertIsNone(get(payload, digest=False))
        self.assertIsNone(get(payload, filename='../funding-qualification.json'))
        self.assertIsNone(get('x'*4097))

class ActionsApiTransportTests(unittest.TestCase):
    def test_exact_https_origin_relative_get_and_bounded_json(self):
        with patch.dict(os.environ, {'GH_TOKEN': 'synthetic-token'}), patch(
                'scripts.ci_qualification_reuse.http.client.HTTPSConnection') as connect:
            client = connect.return_value
            response = client.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"jobs":[]}'
            self.assertEqual(api_json('repos/owner/repo/actions/runs/1/jobs?per_page=100'), {'jobs': []})
            connect.assert_called_once_with('api.github.com', timeout=15)
            client.request.assert_called_once_with(
                'GET', '/repos/owner/repo/actions/runs/1/jobs?per_page=100',
                headers={'Authorization': 'Bearer synthetic-token',
                         'Accept': 'application/vnd.github+json',
                         'User-Agent': 'makolo-ci-qualification'})
            response.read.assert_called_once_with(8 * 1024 * 1024 + 1)
            client.close.assert_called_once()

    def test_invalid_targets_and_missing_token_never_connect(self):
        with patch('scripts.ci_qualification_reuse.http.client.HTTPSConnection') as connect:
            with patch.dict(os.environ, {'GH_TOKEN': 'synthetic-token'}):
                for path in ('https://external.example/a', '//external.example/a',
                             'repos/owner/repo\r\nBad: 1', 'repos/owner/repo#fragment'):
                    with self.subTest(path=path), self.assertRaises(ValueError):
                        api_json(path)
            with patch.dict(os.environ, {'GH_TOKEN': ''}):
                with self.assertRaises(ValueError):
                    api_json('repos/owner/repo/actions/runs')
            connect.assert_not_called()

    def test_redirect_error_malformed_and_oversize_fail_closed(self):
        with patch.dict(os.environ, {'GH_TOKEN': 'synthetic-token'}):
            for code, body in ((302, b'{}'), (403, b'{}'), (200, b'[]'),
                               (200, b'x' * (8 * 1024 * 1024 + 1))):
                with self.subTest(status=code, count=len(body)), patch(
                        'scripts.ci_qualification_reuse.http.client.HTTPSConnection') as connect:
                    client = connect.return_value
                    response = client.getresponse.return_value
                    response.status = code
                    response.read.return_value = body
                    with self.assertRaises(ValueError):
                        api_json('repos/owner/repo/actions/runs')
                    connect.assert_called_once_with('api.github.com', timeout=15)
                    client.close.assert_called_once()
