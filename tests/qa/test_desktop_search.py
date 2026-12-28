from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'app'))
import qianxun as q


class DesktopAndSearch(unittest.TestCase):
    def test_order_after_churn_and_reverse(self):
        index = q.Index()
        root = index._new_dir(os.path.abspath('sample'), -1)
        engine = q.Engine(index, q.DEFAULT_CONFIG)
        for name in ('报告.pdf', 'old.txt', 'New.PDF', 'ab[1].txt'):
            index._add_entry(root, name, False)
        engine._compute_order()
        index._remove_entry(1, [])
        index._add_entry(root, 'new.pdf', False)
        for _ in range(2):
            for term in ('', '*.pdf', 'new*', 'ab[1]*', '!*.txt', '报告|new'):
                for desc in (False, True):
                    task = q.SearchTask(index, q.Searcher(index), q.Query(term), None, 0, desc)
                    task.run()
                    self.assertIsNone(task.error)
                    rows = list(task.result[0])
                    expected = {'': [0, 2, 3, 4], '*.pdf': [0, 2, 4], 'new*': [2, 4],
                                'ab[1]*': [], '!*.txt': [0, 2, 4], '报告|new': [0, 2, 4]}[term]
                    expected.sort(key=index.lnames.__getitem__)
                    self.assertEqual(rows, expected[::-1] if desc else expected)
            engine._compute_order()

    @unittest.skipIf(os.name == 'nt', 'Requires inotify')
    def test_watch_before_new_subtree_is_visible(self):
        with tempfile.TemporaryDirectory() as temp:
            index = q.Index()
            root = index._new_dir(temp, -1)
            engine = q.Engine(index, q.DEFAULT_CONFIG)
            engine.ino = q.Inotify()
            self.addCleanup(engine._close_watches)
            nested = Path(temp) / 'd' / 'again'
            nested.mkdir(parents=True)
            original = index._list_dir

            def list_and_change(path):
                listing = original(path)
                if Path(path) == nested:
                    (nested / 'late.txt').touch()
                return listing

            with patch.object(index, '_list_dir', list_and_change):
                engine._refresh(root)
            dirty = set()
            engine._handle_events(engine.ino.read(.5), dirty, {})
            for did in dirty:
                engine._refresh(did)
            self.assertIn('late.txt', index.names)

    @unittest.skipIf(os.name == 'nt', 'GIO desktop launch requires Linux')
    def test_desktop(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            desk = home / '桌面'
            desk.mkdir()
            data = home / '用户 数据'
            original = home / "千寻 测试 100% 'v1'"
            app = original / 'app'
            app.mkdir(parents=True)
            shutil.copy(ROOT / 'assets/icons/qianxun-256.png', app)
            entry = original / 'qianxun.sh'
            entry.write_text('#!/bin/sh\nprintf "%s" "$0" > "$HOME/hit"\n')
            menu = data / 'applications/qianxun.desktop'
            shortcut = desk / '千寻.desktop'
            with patch.object(q, 'HOME', temp), patch.dict(os.environ, {
                    'XDG_DATA_HOME': str(data), 'HOME': temp}):
                q.linux_shortcuts(app_dir=app, desktop=temp)
                self.assertEqual(shortcut.read_bytes(), menu.read_bytes())
                self.assertTrue(os.access(shortcut, os.X_OK))
                old = menu.read_text()
                self.assertIn('Icon=' + str(data / 'icons/hicolor/256x256/apps/qianxun.png'), old)
                self.assertIn('StartupWMClass=qianxun', old)
                shortcut.write_text('broken')
                q.linux_shortcuts(app_dir=app, desktop=temp)
                self.assertEqual(shortcut.read_text(), old)
                shortcut.unlink()
                moved = home / '移动 后'
                original.rename(moved)
                q.linux_shortcuts(app_dir=moved / 'app', desktop=temp)
                self.assertFalse(shortcut.exists())
                self.assertEqual(menu.read_text(), old)
                q.linux_shortcuts(force=True, app_dir=moved / 'app', desktop=temp)
                subprocess.run(['gio', 'launch', str(shortcut)], check=True, timeout=8)
                for _ in range(80):
                    if (home / 'hit').exists() and (home / 'hit').read_text():
                        break
                    time.sleep(.05)
                self.assertEqual((home / 'hit').read_text(), str(moved / 'qianxun.sh'))


if __name__ == '__main__':
    unittest.main()
