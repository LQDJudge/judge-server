import unittest

from dmoj.config import ConfigNode
from dmoj.error import CompileError
from dmoj.source_bundle import SourceBundle, signature_bundle


class SignatureBundleTest(unittest.TestCase):
    def test_driver_and_student_never_overwrite_one_another(self):
        for family, ext in (
            ('java', 'java'),
            ('go', 'go'),
            ('javascript', 'js'),
            ('csharp', 'cs'),
            ('kotlin', 'kt'),
            ('rust', 'rs'),
            ('pascal', 'pas'),
        ):
            with self.subTest(family=family):
                config = ConfigNode({family: {'entry': 'solution.' + ext}})
                data = {'solution.' + ext: b'driver'}
                bundle = signature_bundle(family, ext, config, data, b'implementation')
                self.assertEqual(bundle.source, b'driver')
                self.assertEqual(bundle.auxiliary, {'solution.' + ext: b'implementation'})
                self.assertNotIn(bundle.entrypoint, bundle.auxiliary)

    def test_python_module_names_with_both_entrypoint_modes(self):
        for allow_main in (False, True):
            config = ConfigNode({'allow_main': allow_main, 'python': {'entry': 'handler.py'}})
            bundle = signature_bundle('python', 'py', config, {'handler.py': b'handler'}, b'student')
            self.assertEqual(bundle.source, b'student' if allow_main else b'handler')
            self.assertEqual(
                bundle.auxiliary, {'_lib.py': b'handler'} if allow_main else {'_submission.py': b'student'}
            )

    def test_cpp_header_and_main_handling(self):
        config = {'entry': 'handler.cpp', 'header': 'task.h'}
        data = {'handler.cpp': b'grader', 'task.h': b'header'}
        for allow_main in (False, True):
            bundle = signature_bundle('cpp', 'cpp', dict(config, allow_main=allow_main), data, b'student')
            self.assertEqual(bundle.auxiliary['task.h'], b'header')
            student = bundle.auxiliary['solution.cpp']
            self.assertTrue(student.startswith(b'#include "task.h"\n'))
            self.assertEqual(b'#define main' in student, not allow_main)
            self.assertTrue(student.endswith(b'student'))

    def test_missing_grader_does_not_fall_back_to_another_language(self):
        with self.assertRaises(CompileError):
            signature_bundle('go', 'go', ConfigNode({'entry': 'cpp.cpp'}), {}, b'')
        with self.assertRaises(CompileError):
            signature_bundle('go', 'go', ConfigNode({'go': {'entry': 'missing.go'}}), {}, b'')

    def test_invalid_and_colliding_filenames_are_rejected(self):
        with self.assertRaises(CompileError):
            signature_bundle(
                'cpp', 'cpp', {'entry': 'driver', 'header': 'solution.cpp'}, {'driver': b'', 'solution.cpp': b''}, b''
            )
        for name in ('../other', '/tmp/file', 'dir/file', 'bad\\name', 'a"b', 'a\nb', '-flag', 'GRADER.CPP'):
            with self.subTest(name=name), self.assertRaises(CompileError):
                SourceBundle('grader.cpp', b'driver', {name: b'student'})

    def test_cache_key_includes_names_and_contents(self):
        first = SourceBundle('main.rs', b'a', {'solution.rs': b'bc'})
        for other in (
            SourceBundle('main.rs', b'ab', {'solution.rs': b'c'}),
            SourceBundle('main.rs', b'a', {'lib.rs': b'bc'}),
            SourceBundle('main.rs', b'a', {'solution.rs': b'bd'}),
        ):
            self.assertNotEqual(first.cache_key(), other.cache_key())
