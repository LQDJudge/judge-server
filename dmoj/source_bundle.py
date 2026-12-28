"""Judge-owned file layout for one student implementation and a problem's driver."""

import re
import uuid
from dataclasses import dataclass
from types import MappingProxyType
from typing import List, Mapping

from dmoj.config import ConfigNode
from dmoj.error import CompileError
from dmoj.utils.unicode import utf8bytes


def _filename(name: object) -> str:
    # Only flat source files. In particular, never let a configured header
    # escape the workspace or inject another directive into an include.
    if not isinstance(name, str) or not re.fullmatch(r'[\w][\w.+-]*', name):
        raise CompileError('Invalid signature grader filename')
    return name


@dataclass(frozen=True)
class SourceBundle:
    entrypoint: str
    source: bytes
    auxiliary: Mapping[str, bytes]

    def __post_init__(self) -> None:
        names = {_filename(self.entrypoint).casefold()}
        for name in self.auxiliary:
            key = _filename(name).casefold()
            if key in names:
                raise CompileError('Duplicate source filename')
            names.add(key)
        object.__setattr__(self, 'auxiliary', MappingProxyType(dict(self.auxiliary)))

    def cache_key(self) -> bytes:
        # Frame each filename and body separately, including their boundaries.
        parts: List[bytes] = []
        for name, body in [(self.entrypoint, self.source), *self.auxiliary.items()]:
            for part in (name.encode(), body):
                parts.extend((len(part).to_bytes(8, 'big'), part))
        return b''.join(parts)


def signature_bundle(family: str, ext: str, config, data, source: bytes) -> SourceBundle:
    if not isinstance(config, (dict, ConfigNode)):
        raise CompileError('Invalid signature grader configuration')
    handler = config if family == 'cpp' else config.get(family)
    if not isinstance(handler, (dict, ConfigNode)) or not handler.get('entry'):
        raise CompileError(f'Missing signature grader for {family}')
    allow_main = config.get('allow_main', False)
    try:
        entry = utf8bytes(data[_filename(handler['entry'])])
        if family == 'cpp':
            header = _filename(handler.get('header'))
            if header.casefold() == 'solution.' + ext:
                raise CompileError('Duplicate source filename')
            prefix = f'#include "{header}"\n'
            if not allow_main:
                prefix += '#define main main_%s\n' % uuid.uuid4().hex
            files = {'solution.' + ext: utf8bytes(prefix) + source, header: utf8bytes(data[header])}
            return SourceBundle('grader.' + ext, entry, files)
    except KeyError:
        raise CompileError(f'Missing signature grader file for {family}')

    # Python packages already import these module names. Other new families
    # use solution.<ext> for the student and grader.<ext> for the driver.
    student = '_submission' if family == 'python' else 'solution'
    driver = '_lib' if family == 'python' and allow_main else 'grader'
    if allow_main:
        entry, source = source, entry
        student, driver = driver, student
    name = 'main' if family == 'rust' else driver
    return SourceBundle(name + '.' + ext, entry, {student + '.' + ext: source})
