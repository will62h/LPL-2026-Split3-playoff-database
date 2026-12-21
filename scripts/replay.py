"""Run from the repository root, only in an authorized private copy."""
import json, hashlib, subprocess, sys
from pathlib import Path

def validate_inputs():
    expected=json.loads(Path('scripts/inputs.json').read_text())
    bad=[f for f,digest in expected.items() if not Path(f).is_file() or hashlib.sha256(Path(f).read_bytes()).hexdigest()!=digest]
    if bad:
        raise SystemExit(f'{len(bad)} required inputs missing or changed. See DATA_SOURCES.md.')
    if set(Path('scripts/cache').glob('*.json'))!={Path(f) for f in expected if f.startswith('scripts/cache/')}:
        raise SystemExit('Unexpected snapshots')

if __name__=='__main__':
    validate_inputs()
    for command in ['scripts/extract_pem.py --offline','scripts/prepare_data.py','scripts/verify_sql.py',
                    '-m research.phase1','research/build.py','-m research.analysis','-m research.advanced',
                    '-m research.phase4','-m research.phase45']:
        subprocess.run([sys.executable,*command.split()],check=True)
