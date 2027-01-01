import io
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import patch, call

import preflight


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'requirements.txt').write_text('numpy==2.2.6\npypdf>=6.5.0,<7\n')
        for required, _, paths, _ in preflight.GROUPS:
            if required:
                for name in paths:
                    path = self.root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b'x')

    def run_check(self, ports=(True, True)):
        out = io.StringIO()
        with patch('importlib.metadata.version', side_effect={'numpy': '2.2.6', 'pypdf': '6.6.0'}.__getitem__), \
                patch('preflight.port_free', side_effect=ports) as free, redirect_stdout(out):
            status = preflight.check(self.root)
        self.assertEqual(free.call_args_list, [call(8765), call(18089)])
        return status, out.getvalue()

    def test_optional_missing_and_no_writes(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        before = snapshot()
        status, text = self.run_check()
        self.assertEqual(status, 0)
        self.assertIn('可选·异常', text)
        self.assertEqual(before, snapshot())

    def test_missing_or_empty_blocks(self):
        (self.root / 'runtime/qwen.gguf').unlink()
        (self.root / 'data/index.json').write_bytes(b'')
        status, text = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn('qwen.gguf', text)
        self.assertIn('index.json', text)

    def test_busy_port_blocks(self):
        self.assertEqual(self.run_check((True, False))[0], 1)

    def test_bind_only(self):
        with patch('preflight.socket.socket') as factory:
            sock = factory.return_value.__enter__.return_value
            sock.bind.side_effect = OSError()
            self.assertFalse(preflight.port_free(8765))
            sock.bind.assert_called_once_with(('127.0.0.1', 8765))
            sock.listen.assert_not_called()
            sock.connect.assert_not_called()

    def test_missing_and_wrong_version(self):
        def version(name):
            if name == 'numpy':
                raise PackageNotFoundError(name)
            return '7.0.0'
        issues = preflight.dependency_issues(self.root, version)
        self.assertEqual(len(issues), 2)
        self.assertIn('未安装', issues[0])

    def test_bge_uses_vendor(self):
        (self.root/'requirements.txt').write_text('tokenizers==0.20.3\n')
        vendor=self.root/'runtime/vendor'
        meta=vendor/'tokenizers-0.20.3.dist-info'
        meta.mkdir(parents=True)
        (meta/'METADATA').write_text('Name: tokenizers\nVersion: 0.20.3\n')
        (vendor/'tokenizers').mkdir()
        (vendor/'tokenizers/__init__.py').touch()
        self.assertEqual(self.run_check()[0],0)

    def test_bad_dashboard_json(self):
        path = self.root / 'results/support.json'
        path.parent.mkdir()
        path.write_bytes(b'{')
        self.assertFalse(preflight.usable(path))


if __name__ == '__main__':
    unittest.main()
