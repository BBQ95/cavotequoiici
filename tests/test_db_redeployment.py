"""SEC-0025: launch policy tests. Docker is always a fake executable here."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
QUALIFIED = 'sha256:2a2c6a2c6a94c08d857db8d878bece0b1167e5c71c2bef4395994c39d9403070'
CI_IMAGE = 'postgis/postgis@sha256:5c1b02c6b5e08d0ee5b05b07c0be45d82b4e7b6c7c8510709a443e094a9016e9'


class RedeploymentTests(unittest.TestCase):
    def launch(self, image=QUALIFIED, running='true', missing=False, start_error=False):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            log = tmp / 'calls.jsonl'
            fake = tmp / 'docker'
            fake.write_text('''#!/usr/bin/env python3
import json, os, sys
with open(os.environ['DOCKER_CALLS'], 'a') as f:
    f.write(json.dumps(sys.argv[1:]) + '\\n')
cmd = sys.argv[1]
if cmd == 'inspect':
    if os.environ['MISSING'] == '1': sys.exit(1)
    print(os.environ['IMAGE'] + ' ' + os.environ['RUNNING'])
elif cmd == 'start':
    sys.exit(1 if os.environ['START_ERROR'] == '1' else 0)
elif cmd == 'exec':
    sys.exit(0)
elif cmd == 'run':
    sys.exit(0)
else:
    sys.exit(1)
''')
            fake.chmod(0o700)
            env = dict(os.environ, PATH=str(tmp) + os.pathsep + os.environ['PATH'],
                       DOCKER_CALLS=str(log), IMAGE=image, RUNNING=running,
                       MISSING=str(int(missing)), START_ERROR=str(int(start_error)))
            result = subprocess.run(['make', 'db-up'], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=10)
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            return result, calls

    def test_missing_container_never_falls_back_to_run(self):
        result, calls = self.launch(missing=True, start_error=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(c[0] in ('start', 'run') for c in calls))

    def test_unqualified_image_is_not_started(self):
        for image in ('sha256:' + '0' * 64, 'postgis/postgis:16-3.4', QUALIFIED[:19]):
            with self.subTest(image=image):
                result, calls = self.launch(image=image, running='false')
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(c[0] in ('start', 'run') for c in calls))

    def test_running_qualified_container_is_not_restarted(self):
        result, calls = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(c[0] in ('start', 'run') for c in calls))
        self.assertTrue(any(c[0] == 'exec' and 'pg_isready' in c for c in calls))

    def test_stopped_qualified_container_can_start(self):
        result, calls = self.launch(running='false')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sum(c[0] == 'start' for c in calls), 1)
        self.assertEqual(calls[0][0], 'inspect')
        self.assertFalse(any(c[0] == 'run' for c in calls))

    def test_start_failure_never_creates_replacement(self):
        result, calls = self.launch(running='false', start_error=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(c[0] in ('run', 'exec') for c in calls))

    def test_ci_uses_public_qualified_digest_not_vps_image(self):
        for name in ('ci.yml', 'integration.yml', 'data-release.yml'):
            text = (ROOT / '.github/workflows' / name).read_text()
            self.assertIn('image: ' + CI_IMAGE, text)
            self.assertNotIn(QUALIFIED, text)
            self.assertNotIn('hermes-security-', text)

    def test_no_vulnerable_fallback_in_launch_sources(self):
        paths = [ROOT / 'Makefile', * (ROOT / '.github/workflows').glob('*.yml')]
        if (ROOT / 'docker-compose.yml').exists():
            paths.append(ROOT / 'docker-compose.yml')
        for path in paths:
            self.assertNotIn('postgis/postgis:16-3.4', path.read_text(), str(path))


if __name__ == '__main__':
    unittest.main()
