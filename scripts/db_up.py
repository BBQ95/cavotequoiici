"""Start only the already-qualified Cavote container; never provision a database.

This image ID is local to the qualified VPS, NOT a registry manifest digest.
CI uses an independently qualified public PostGIS image on empty databases.
Updating this identity requires a new package/extension/data qualification.
"""
import subprocess
import sys
import time

QUALIFIED_IMAGE_ID = 'sha256:2a2c6a2c6a94c08d857db8d878bece0b1167e5c71c2bef4395994c39d9403070'
CONTAINER = 'cavote-db'


def main():
    inspected = subprocess.run(
        ['docker', 'inspect', '--type', 'container', '--format',
         '{{.Image}} {{.State.Running}}', CONTAINER],
        capture_output=True, text=True, check=False,
    )
    state = inspected.stdout.strip().split()
    if inspected.returncode or len(state) != 2 or state[0] != QUALIFIED_IMAGE_ID or state[1] not in ('true', 'false'):
        print('SEC-0025: cavote-db absent ou image non qualifiée. Aucun démarrage ni '
              'fallback automatique. Voir docs/database-redeployment.md.', file=sys.stderr)
        return 1
    if state[1] == 'false':
        started = subprocess.run(['docker', 'start', CONTAINER], check=False)
        if started.returncode:
            return 1
    # TCP avoids accepting the temporary initdb server on its Unix socket.
    for _ in range(60):
        ready = subprocess.run(
            ['docker', 'exec', CONTAINER, 'pg_isready', '-h', 'localhost', '-U', 'postgres', '-q'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        if ready.returncode == 0:
            return 0
        time.sleep(1)
    print('PostGIS toujours injoignable après 60 s (voir : docker logs cavote-db)', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
