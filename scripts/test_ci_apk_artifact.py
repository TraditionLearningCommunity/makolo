from __future__ import annotations
import unittest
from scripts.ci_apk_artifact import (BRANCH, MAIN_QUALIFICATION, select_artifact, verify_firebase_request, verify_qualified_main)

REPO = 'TraditionLearningCommunity/makolo'
SHA = '1' * 40
RUN = 100


def fixture(workflow='mobile-android-build', backend='vercel'):
    event = 'pull_request' if workflow == 'mobile-android-build' else 'workflow_dispatch'
    repo = {'id': 12, 'full_name': REPO}
    run = {'id': RUN, 'status': 'completed', 'conclusion': 'success',
           'head_branch': BRANCH, 'head_sha': SHA, 'repository': repo.copy(),
           'head_repository': repo.copy(), 'event': event,
           'path': f'.github/workflows/{workflow}.yml'}
    name = (f'makolo-dev-debug-apk-{SHA}' if workflow == 'mobile-android-build' else
            f'makolo-android-dev-{"vercel-pr522" if backend == "vercel" else backend}-{SHA}')
    art = {'id': 23, 'name': name, 'expired': False, 'size_in_bytes': 123,
           'digest': 'sha256:' + '2' * 64,
           'workflow_run': {'id': RUN, 'repository_id': 12, 'head_repository_id': 12,
                            'head_branch': BRANCH, 'head_sha': SHA}}
    job_name = 'android-debug-build' if workflow == 'mobile-android-build' else 'package-dev-debug-apk'
    names = (
        ['Validate remote DEV API', 'Upload DEV APK'] if workflow == 'mobile-android-build'
        else ['Verify canonical backend for public release eligibility',
              'Publish Android DEV debug APK (Vercel PR 522)' if backend == 'vercel'
              else 'Publish Android DEV debug APK (PythonAnywhere)',
              'Prepare stable DEV signing for all trusted DEV APKs',
              'Verify DEV Android identity and report Google OAuth SHA-1']
    )
    jobs = {'total_count': 1, 'jobs': [
        {'name': job_name, 'status': 'completed', 'conclusion': 'success',
         'run_id': RUN, 'steps': [{'name': name, 'conclusion': 'success'} for name in names]}
    ]}
    return run, {'total_count': 1, 'artifacts': [art]}, jobs


def resolve(run, listing, jobs, backend='vercel'):
    return select_artifact(run, listing, jobs, repository=REPO, run_id=RUN, sha=SHA, backend=backend)


class ApkArtifactTest(unittest.TestCase):
    def test_fresh_pr_artifact(self):
        self.assertEqual(resolve(*fixture())['artifact_id'], 23)

    def test_both_manual_backends(self):
        for backend in ('vercel', 'pythonanywhere'):
            self.assertEqual(resolve(*fixture('mobile-apk', backend), backend)['artifact_id'], 23)

    def test_old_shortname_wrong_branch_and_sha(self):
        for key, value in (('head_branch', 'other'), ('head_sha', '4'*40),
                           ('conclusion', 'failure'), ('id', 101), ('status', 'in_progress'),
                           ('head_repository', {'id': 7, 'full_name': 'fork/makolo'}),
                           ('path', '.github/workflows/other.yml')):
            run, listing, jobs = fixture()
            run[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                resolve(run, listing, jobs)
        run, listing, jobs = fixture()
        listing['artifacts'][0]['name'] = 'makolo-dev-debug-apk'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)

    def test_missing_expired_digest_or_provenance(self):
        for key, value in (('expired', True), ('digest', None), ('size_in_bytes', 0),
                           ('workflow_run', {}), ('id', -1)):
            run, listing, jobs = fixture()
            listing['artifacts'][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                resolve(run, listing, jobs)
        run, listing, jobs = fixture()
        listing['total_count'] = 2
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)
        listing['artifacts'] *= 2
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)

    def test_backend_must_match_build(self):
        with self.assertRaises(ValueError):
            resolve(*fixture(), 'pythonanywhere')
        run, listing, jobs = fixture('mobile-apk', 'pythonanywhere')
        run['event'] = 'push'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs, 'pythonanywhere')

    def test_manual_override_not_publicly_publishable(self):
        run, listing, jobs = fixture('mobile-apk', 'vercel')
        jobs['jobs'][0]['steps'][0]['conclusion'] = 'skipped'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)
        jobs['jobs'][0]['steps'].pop(0)
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)

    def test_compatible_alias_does_not_ambiguate_exact_selection(self):
        run, listing, jobs = fixture()
        alias = dict(listing['artifacts'][0], name=f'makolo-android-dev-vercel-pr522-{SHA}', id=24)
        listing['artifacts'].append(alias)
        listing['total_count'] = 2
        self.assertEqual(resolve(run, listing, jobs)['artifact_id'], 23)

    def test_main_manual_provenance_requires_stable_signing_and_oauth(self):
        run, listing, jobs = fixture('mobile-apk')
        run['head_branch'] = 'main'
        listing['artifacts'][0]['workflow_run']['head_branch'] = 'main'
        self.assertEqual(resolve(run, listing, jobs)['source_branch'], 'main')
        jobs['jobs'][0]['steps'][-1]['conclusion'] = 'skipped'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)

    def test_main_android_build_manual_only_and_stable(self):
        run, listing, jobs = fixture()
        run['head_branch'] = 'main'
        listing['artifacts'][0]['workflow_run']['head_branch'] = 'main'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)
        run['event'] = 'workflow_dispatch'
        with self.assertRaises(ValueError):
            resolve(run, listing, jobs)
        for name in ('Prepare stable DEV signing for trusted Makolo builds',
                     'Verify DEV Android identity and report Google OAuth SHA-1'):
            jobs['jobs'][0]['steps'].append({'name': name, 'conclusion': 'success'})
        self.assertEqual(resolve(run, listing, jobs)['source_branch'], 'main')


class FirebaseGateTest(unittest.TestCase):
    def test_exact_requested_policy(self):
        valid = dict(event='workflow_dispatch', ref='refs/heads/main', mode='full',
                     backend='vercel', override='')
        verify_firebase_request(**valid)
        for key,value in (
            ('event','push'), ('ref',f'refs/heads/{BRANCH}'), ('mode','quick'),
            ('backend','both'), ('backend','pythonanywhere'), ('override','https://example.invalid/')
        ):
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                verify_firebase_request(**dict(valid, **{key:value}))

    @staticmethod
    def api_fixture(*, mutate_run=None, mutate_job=None, main=SHA, extra=None, omit=None):
        runs, jobs = [], {}
        for index, (path, (job, _)) in enumerate(MAIN_QUALIFICATION.items(), 10):
            if path == omit:
                continue
            row = dict(id=index,path=path,event='push',head_sha=SHA,head_branch='main',
                       head_repository={'full_name':REPO},status='completed',conclusion='success')
            if mutate_run:
                mutate_run(row)
            runs.append(row)
            actual = dict(name=job,run_id=index,status='completed',conclusion='success')
            if mutate_job:
                mutate_job(actual)
            jobs[index]=dict(total_count=1,jobs=[actual])
        if extra:
            runs.extend(extra)
        def api(path):
            if path.endswith('/git/ref/heads/main'):
                return {'object':{'sha':main}}
            if '/actions/runs?' in path:
                return {'total_count':len(runs),'workflow_runs':runs}
            index=int(path.split('/runs/')[1].split('/')[0])
            return jobs[index]
        return api

    def qualify(self, **kwargs):
        verify_qualified_main(repository=REPO, sha=SHA, current_run_id=999,
                              api=self.api_fixture(**kwargs))

    def test_all_exact_green(self):
        self.qualify()

    def test_missing_red_stale_or_pending(self):
        for path in MAIN_QUALIFICATION:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.qualify(omit=path)
        with self.assertRaises(ValueError):
            self.qualify(main='5'*40)
        for status,conclusion in [('completed','failure'),('in_progress',None),('completed','cancelled')]:
            with self.subTest(conclusion=conclusion), self.assertRaises(ValueError):
                self.qualify(mutate_run=lambda row: row.update(status=status,conclusion=conclusion)
                             if row['path'].endswith('security-supply-chain.yml') else None)
        with self.assertRaises(ValueError):
            self.qualify(mutate_job=lambda row: row.update(conclusion='skipped')
                         if row['name']=='flutter-checks' else None)

    def test_other_applicable_red_and_newer_red_not_bypassed(self):
        def run(path):
            return dict(id=888,path=path,event='push',head_sha=SHA,head_branch='main',
                        head_repository={'full_name':REPO},status='completed',conclusion='failure')
        with self.assertRaises(ValueError):
            self.qualify(extra=[run('.github/workflows/recognition.yml')])
        with self.assertRaises(ValueError):
            self.qualify(extra=[run('.github/workflows/security-supply-chain.yml')])

    def test_fork_or_wrong_sha_rejected_even_if_conclusion_success(self):
        for key,val in [('head_sha','9'*40),('head_repository',{'full_name':'fork/makolo'})]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.qualify(mutate_run=lambda row:row.update(**{key:val}))
