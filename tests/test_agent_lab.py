import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent_lab import Database, LabError, MockModel, OllamaModel, Orchestrator, Workspace, init, normalize_plan, normalize_analysis


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Workspace(Path(self.tmp.name) / 'workspace')
        init(self.ws)
        self.db = Database(self.ws.base / 'state.sqlite')
        self.orch = Orchestrator(self.ws, self.db)

    def tearDown(self):
        self.db.connection.close()
        self.tmp.cleanup()

    def test_mock_workflow_approves_only_after_review(self):
        run_id = self.db.create('Summarize project documents', 'mock', 'not_used')
        self.assertEqual(self.orch.execute(run_id), 'pending_approval')
        self.assertEqual(list(self.ws.reports.iterdir()), [])
        row = self.db.get(run_id)
        self.assertIn('MOCK DEMONSTRATION ONLY', row['report'])
        self.assertEqual(self.orch.execute(run_id), 'pending_approval')
        out = self.orch.approve(run_id)
        self.assertTrue(out.exists())
        self.assertEqual(self.db.get(run_id)['state'], 'approved')
        self.assertEqual(out, self.orch.approve(run_id))
        events = [x['event'] for x in self.db.connection.execute(
            'SELECT event FROM events WHERE run_id=? ORDER BY id', (run_id,))]
        self.assertEqual(events, ['created', 'planned', 'observed', 'pending_approval', 'approved'])

    def test_path_traversal_and_symlink_rejected(self):
        for name in ('../other.txt', '/etc/passwd', '.env', 'x.exe'):
            with self.assertRaises(LabError):
                self.ws.read_file(name)
        outside = Path(self.tmp.name) / 'outside.txt'
        outside.write_text('private', encoding='utf-8')
        link = self.ws.input / 'link.txt'
        try:
            link.symlink_to(outside)
        except OSError:
            pass  # Some Windows configurations lack symlink permission.
        else:
            self.assertNotIn('link.txt', self.ws.list_files())
            with self.assertRaises(LabError):
                self.ws.read_file('link.txt')

    def test_planner_must_use_allowlisted_files(self):
        with self.assertRaises(LabError):
            normalize_plan({'files': ['../../secrets.txt'], 'focus':'oops'}, self.ws.list_files())
        with self.assertRaises(LabError):
            normalize_plan({'files': [], 'focus':'oops'}, self.ws.list_files())
        plan = normalize_plan({'files': ['project_brief.md'], 'focus':'ok'}, self.ws.list_files())
        self.assertEqual(plan['files'], ['project_brief.md'])

    def test_changed_document_prevents_resumption(self):
        run_id = self.db.create('Read', 'mock', 'none')
        # Set up an observed state with a valid plan and deliberately incorrect hash.
        plan = {'files': ['project_brief.md'], 'focus': 'Read'}
        self.db.advance(run_id, 'observed', 'observed', {},
                        plan_json=json.dumps(plan),
                        snapshot_json=json.dumps([{'file':'project_brief.md','sha256':'bad'}]))
        with self.assertRaisesRegex(LabError, 'changed'):
            self.orch.execute(run_id)
        self.assertIsNone(self.db.get(run_id)['report'])

    def test_approval_cannot_overwrite_modified_report(self):
        run_id = self.db.create('Research', 'mock', 'none')
        self.orch.execute(run_id)
        target = self.ws.reports / (run_id + '.md')
        target.write_text('manually edited file', encoding='utf-8')
        with self.assertRaisesRegex(LabError, 'refusing overwrite'):
            self.orch.approve(run_id)

    def test_bad_analysis_rejected(self):
        with self.assertRaises(LabError):
            normalize_analysis({'summary':'ok', 'findings':'not a list',
                                'recommendations':[], 'limitations':[]})

    def test_stored_ids_checked(self):
        with self.assertRaises(LabError):
            self.db.get('../../bad')


if __name__ == '__main__':
    unittest.main(verbosity=2)
