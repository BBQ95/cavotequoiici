"""Start an existing container only; identity and evidence are review-controlled."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

QUALIFICATION = Path(__file__).resolve().parents[1] / 'config/database-qualification.json'
CONTAINER = 'cavote-db'


def qualified_image():
    """Environment selects an identity, never grants trust to an arbitrary image.

    New qualification requires a reviewed change to the committed trust anchor.
    An external report is accepted only byte-for-byte, not by self-attestation.
    """
    anchor = json.loads(QUALIFICATION.read_text())
    image = os.environ.get('CAVOTE_DB_IMAGE_ID', anchor['image_id'])
    if not isinstance(image, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', image) or image != anchor['image_id']:
        raise ValueError('image sans qualification revue')
    if 'CAVOTE_DB_IMAGE_ID' in os.environ or 'CAVOTE_DB_QUALIFICATION' in os.environ:
        report = Path(os.environ['CAVOTE_DB_QUALIFICATION']).read_bytes()
        if hashlib.sha256(report).hexdigest() != anchor['qualification_sha256']:
            raise ValueError('preuve différente de la qualification revue')
        if json.loads(report)['image_after'] != image:
            raise ValueError('preuve associée à une autre image')
    return image


def main():
    try:
        image = qualified_image()
    except (OSError, ValueError, KeyError, TypeError):
        print('SEC-0025: configuration ou preuve de qualification invalide. '
              'Voir docs/database-redeployment.md.', file=sys.stderr)
        return 1
    inspected = subprocess.run(
        ['docker', 'inspect', '--type', 'container', '--format',
         '{{.Image}} {{.State.Running}}', CONTAINER],
        capture_output=True, text=True, check=False,
    )
    state = inspected.stdout.strip().split()
    if inspected.returncode or len(state) != 2 or state[0] != image or state[1] not in ('true', 'false'):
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
