import json
import logging
import platform
import tempfile
from pathlib import Path
from zipfile import ZipFile

from dmoj import judgeenv
from dmoj.citest import ci_test
from dmoj.executors import get_available
from dmoj.executors.SCAT import Executor as ScatExecutor
from dmoj.executors.SCRATCH import Executor as ScratchExecutor
from dmoj.utils.fixture_server import serve_fixture

arch = platform.machine()
ALLOW_FAIL = {'DART', 'GASARM', 'ICK', 'SBCL', 'SCALA', 'SWIFT'}
EXECUTORS = get_available()

if arch == 'aarch64':
    ALLOW_FAIL -= {'GASARM'}
    ALLOW_FAIL |= {'D', 'GAS32', 'GAS64', 'LEAN4', 'NASM', 'NASM64', 'TUR'}
elif arch != 'x86_64':
    raise AssertionError('invalid architecture')


def configure_scratch(home):
    # The CI image ships scratch-run. Exercise the legacy JSON-to-SB3
    # adapter with the media belonging to our checked-in echo project.
    media = home / 'media_files'
    media.mkdir()
    with ZipFile('asset/scratch_test_program.sb3') as archive:
        source = archive.read('project.json').decode()
        for target in json.loads(source)['targets']:
            for item in target['costumes'] + target['sounds']:
                filename = item['name'] + '.' + item['dataFormat']
                if Path(filename).name != filename:
                    raise ValueError('Invalid media filename')
                (media / filename).write_bytes(archive.read(item['md5ext']))
    ScatExecutor.test_program = source
    ScatExecutor.syscalls = ScratchExecutor.syscalls
    return {'scratch': '/usr/bin/scratch-run', 'scat_home': str(home), 'scat_env': {'HOME': str(home)}}


def main():
    logging.basicConfig(level=logging.INFO)

    judgeenv.env['runtime'] = {}
    # SCAT uses the same bundled Node runtime as SCRATCH in this image.
    judgeenv.env['extra_fs'] = {'SCAT': [{'exact_file': '/etc/ssl/openssl.cnf'}]}

    print('Testing executors...')

    signature_runtimes = {'CPP17', 'JAVA8', 'PY3', 'GO', 'NODEJS', 'MONOCS', 'KOTLIN', 'RUST', 'PAS'}
    with tempfile.TemporaryDirectory() as home, serve_fixture(Path('asset/scratch_test_program.sb3')) as url:
        ScratchExecutor.test_program = url
        overrides = {'SCAT': configure_scratch(Path(home))}
        ci_test(EXECUTORS, overrides, ALLOW_FAIL, required=signature_runtimes | {'SCAT', 'SCRATCH', 'PYPY', 'PYPY3'})


if __name__ == '__main__':
    main()
