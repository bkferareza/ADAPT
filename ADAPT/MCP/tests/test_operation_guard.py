"""Read-only MCP observation of recoverable-operation metadata."""
import copy
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_runtime as fixtures
from adapt_mcp import access, server


class OperationGuardChecks(unittest.TestCase):
    def setUp(self):
        fixtures.RuntimeChecks.setUp(self)
        self.metadata = self.root / '.adapt-operations'

    def put(self, name, value):
        self.metadata.mkdir(exist_ok=True)
        path = self.metadata / name
        path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
        return path

    def owner(self):
        return {'schemaVersion':1, 'operationId':'SYNTHETIC-901',
                'manifestSha256':'a'*64, 'kind':'SOURCE_PROMOTION'}

    def head(self, sequence=1):
        return {'schemaVersion':1, 'operationId':'SYNTHETIC-901',
                'manifestSha256':'a'*64, 'commitSha256':'b'*64, 'sequence':sequence}

    def refuse_readonly(self):
        before = fixtures.inventory(self.root)
        with self.assertRaises(access.AccessError) as result:
            server.get_state(self.binding)
        self.assertLessEqual(len(str(result.exception).encode()), 1024)
        self.assertNotIn(str(self.root), str(result.exception))
        self.assertEqual(fixtures.inventory(self.root), before)

    def test_absent_or_completed_metadata_preserves_literal_state_without_writes(self):
        for completed in [False, True]:
            if completed:
                self.put('HEAD.json', self.head())
            before = fixtures.inventory(self.root)
            for _ in range(3):
                self.assertEqual(server.get_state(self.binding), {'controlPlane':self.expected})
            self.assertEqual(fixtures.inventory(self.root), before)

    def test_prepared_owner_blocks_before_control_plane_access(self):
        self.put('OWNER.json', self.owner())
        with patch.object(server, 'read_control_plane', side_effect=AssertionError('CP must not be read')):
            self.refuse_readonly()

    def test_malformed_wrongtype_duplicate_and_oversized_metadata_fail_closed(self):
        for filename, template in [('OWNER.json', self.owner()), ('HEAD.json', self.head())]:
            candidates = [b'{', b'[]', b'null', b'\xff', b'x'*8193,
                          b'{"schemaVersion":1,"schemaVersion":1}']
            for key in template:
                for wrong in [None, [], {}, True, 0, '']:
                    candidate = copy.deepcopy(template)
                    candidate[key] = wrong
                    if candidate != template:
                        candidates.append(candidate)
            for candidate in candidates:
                with self.subTest(filename=filename, candidate=repr(candidate)[:60]):
                    self.put(filename, candidate)
                    self.refuse_readonly()
            (self.metadata/filename).unlink()

    def test_hardlink_and_wrong_metadata_object_types_are_refused(self):
        path = self.put('HEAD.json', self.head())
        link = self.base/'other-link'
        os.link(path, link)
        self.refuse_readonly()
        link.unlink();path.unlink()
        path.mkdir()
        self.refuse_readonly()
        path.rmdir();self.metadata.rmdir()
        self.metadata.write_bytes(b'not a directory')
        self.refuse_readonly()

    @unittest.skipUnless(os.name=='nt', 'Windows sharing-denial evidence')
    def test_metadata_sharing_denial_is_not_optional_absence(self):
        path = self.put('HEAD.json', self.head())
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        create = kernel.CreateFileW
        create.argtypes = [wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                           wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        create.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = create(str(path), 0x80000000, 0, None, 3, 0, None)
        self.assertNotEqual(handle, ctypes.c_void_p(-1).value)
        try:
            with self.assertRaises(access.AccessError):
                server.get_state(self.binding)
        finally:
            self.assertTrue(kernel.CloseHandle(handle))

    def test_epoch_change_or_new_owner_during_control_plane_read_is_rejected(self):
        original = server.read_control_plane
        for action in ['epoch', 'owner']:
            self.put('HEAD.json', self.head())
            def interleave(root):
                data = original(root)
                self.put('HEAD.json', self.head(2)) if action=='epoch' else self.put('OWNER.json', self.owner())
                return data
            with patch.object(server, 'read_control_plane', side_effect=interleave):
                with self.assertRaises(access.AccessError):
                    server.get_state(self.binding)
            if action=='owner':
                (self.metadata/'OWNER.json').unlink()

    def test_optional_reader_only_accepts_fixed_paths_and_genuine_absence(self):
        self.assertIsNone(access.read_operation_metadata(self.binding, '.adapt-operations/HEAD.json'))
        for reference in ['../HEAD.json', '02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md', '.adapt-operations/other']:
            with self.assertRaises(access.AccessError):
                access.read_operation_metadata(self.binding, reference)
        path = self.put('HEAD.json', self.head())
        original = access.reject_links
        seen = []
        def changed(path, missing_ok=False):
            seen.append(missing_ok)
            if len(seen)==1:
                return original(path, missing_ok)
            raise access.MissingArtifact('unavailable')
        with patch.object(access, 'reject_links', side_effect=changed):
            with self.assertRaises(access.AccessError) as result:
                access.read_exact(path, 8192, binding=self.binding, missing_ok=True)
        self.assertNotIsInstance(result.exception, access.MissingArtifact)

    def test_actual_prepared_promotion_is_unreadable_until_bounded_recovery(self):
        tools = Path(__file__).resolve().parents[2]/'TOOLS'
        sys.path.insert(0, str(tools/'tests'))
        import test_guarded_promotion as promotion_fixture
        helper = promotion_fixture.PromotionTests()
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        root = helper.root
        info = root.stat()
        binding = access.RootBinding(root, info.st_dev, info.st_ino)
        plan, approval, prepared = helper.prepared()
        before = fixtures.inventory(root)
        with self.assertRaises(access.AccessError):
            server.get_state(binding)
        self.assertEqual(fixtures.inventory(root), before)
        tx = promotion_fixture.tx
        tx.recover(root, prepared['operationId'], prepared['manifestSha256'], helper.recovery(prepared))
        before = fixtures.inventory(root)
        result = server.get_state(binding)['controlPlane']
        self.assertEqual(list(result), list(fixtures.EXPECTED_FIELDS))
        self.assertEqual(result['SourceTruthVersion'], 'SOURCE_TRUTH_V0.1')
        self.assertEqual(result['LastConsolidatedAt'], 'UNCHANGED_LITERAL_2026-12-08')
        self.assertEqual(result['ExecutionReadiness'], 'NEEDS_CONTEXT')
        self.assertEqual(fixtures.inventory(root), before)


if __name__=='__main__':
    unittest.main(verbosity=2)
