"""R19A preflight, exact fixture membership and stale-context tests."""
from functools import lru_cache
from math import radians

import support
from lisp import TRUE
from profile_mock import custom
from test_profile_loop import ProfileFixture, FLAT, turn
import test_profile_commit as commit
from unittest.mock import Mock, patch
from unittest import TestCase

from lisp import Runtime, Sym, cons
import build_profile_fix as release
import test_profile_prep as parent


@lru_cache(maxsize=1)
def fixed_core():
    return Runtime(release.render_profile_fix()[release.CORE])


class ProfileFixTests(TestCase):
    load = parent.ProfilePrepTests.load
    use_typed_ledger = parent.ProfilePrepTests.use_typed_ledger
    invoke = parent.ProfilePrepTests.invoke
    rejected = parent.ProfilePrepTests.rejected
    prepared = parent.ProfilePrepTests.prepared

    def setUp(self):
        with patch.multiple(parent, profile_core=fixed_core, release=release):
            parent.ProfilePrepTests.setUp(self)
        for key in tuple(self.g):
            if key.startswith("c3d_ci22_") and key.endswith("_11"):
                self.g[key[:-2]+"12"] = self.g.pop(key)
        self.preflight = self.g['c3d_ci22_preflight_12'] = Mock(return_value='EMPTY')
        self.g['atoi'] = lambda s: int(s) if s.isdigit() else 0

    def build(self):
        return self.invoke('C3DPROFILEBUILD')

    def extra(self, handle, kind, *extra):
        self.env.entities[handle] = [cons(0, kind), cons(8, 'Template'), *extra]
        self.host.selection.insert(0, handle)
        self.host.scene[1] += 1

    def test_screenshot_custom_flat_on_clean_mm(self):
        self.host.ask.side_effect = ['Custom', None]
        self.assertIn('하단 정지각 40° / 생성 완료', self.build())
        self.preflight.assert_called_once_with()
        self.builder.assert_called_once_with('CUSTOM',10.,4.,140.,40.,140.,0.)
        self.g['command-s'].assert_called_once_with('_.ZOOM','_Extents')

    def test_preflight_blocks_before_any_prompt(self):
        for error, hint in [('BUILDER_MODEL_NOT_EMPTY TYPE=INSERT HANDLE=1D LAYER=도면', 'C3DEX18_BLANK.dxf'),
                            ('BUILDER_BLOCK_EXISTS CAM', '블록 정의'),
                            ('SAMPLE_LAYER_UNAVAILABLE C3D_MOVE', '도면층'),
                            ('BUILDER_REFERENCE_BUDGET LIMIT=253','253개'),
                            ('BUILDER_MODEL_TAB_REQUIRED','INSUNITS=4')]:
            self.preflight.return_value = 'CI22_ERROR '+error+' STAGE=BUILDER_CONTEXT'
            out = self.build()
            self.assertIn('HOLD',out)
            self.assertIn(error,out)
            self.assertIn(hint,out)
            self.assertNotIn('상승각',out)
        self.host.ask.assert_not_called()
        self.g['getreal'].assert_not_called()
        self.builder.assert_not_called()
        self.g['command-s'].assert_not_called()

    def test_missing_preflight_dll_wrong_units_or_layout(self):
        for units,tab in [(1,1),(4,0)]:
            self.host.vars.update(INSUNITS=units,TILEMODE=tab)
            self.assertIn('C3DEX18_BLANK.dxf', self.build())
        self.host.vars.update(TILEMODE=1)
        self.names.remove(Sym('C3D_CI22_PREFLIGHT_12'))
        self.assertIn('C3D_Collision_12.dll',self.build())
        self.preflight.assert_not_called()
        self.host.ask.assert_not_called()
        self.builder.assert_not_called()

    def test_bad_preflight_responses(self):
        for reply in [None, '', 'OK', 'REFS 0', 'REFS 254', 'REFS 01', 'REFS -1','REFS 1Z', 'REFS 1000', 1]:
            self.preflight.return_value = reply
            self.assertIn('HOLD',self.build())
        self.host.ask.assert_not_called()
        self.builder.assert_not_called()

    def test_existing_guide_default_no_and_explicit_refusal(self):
        for response in [None, 'No']:
            self.preflight.return_value = 'REFS 1'
            self.host.ask.side_effect = ['Custom','Flat',response]
            out = self.build()
            self.assertIn('참고 객체 1개',out)
            self.assertIn('생성 취소',out)
            self.assertIn('<No>', self.host.ask.call_args.args[0])
        self.builder.assert_not_called()
        self.g['command-s'].assert_not_called()

    def test_existing_reference_explicit_add_then_focus_on_cam(self):
        self.preflight.return_value = 'REFS 253'
        self.host.ask.side_effect = ['Custom','Roller','Yes']
        self.g['getint'].side_effect = [120,60,135]
        self.g['getreal'].side_effect = [8.5,4.5]
        self.assertIn('45° / 생성 완료',self.build())
        self.builder.assert_called_once_with('CUSTOM',8.5,4.5,120.,60.,135.,3.,'REFS 253')
        self.g['command-s'].assert_called_once_with('_.ZOOM','_Center','_non',[0.,5.,5.],60.)

    def test_context_switched_during_input(self):
        def change(_):
            self.host.doc = 'another'
        self.host.ask.side_effect = change
        self.assertIn('BUILDER_DOCUMENT_CHANGED', self.build())
        self.builder.assert_not_called()
        self.g['command-s'].assert_not_called()

    def test_error_at_final_check_preserved_without_zoom(self):
        for code,info in [('BUILDER_REFERENCE_CONSENT','참고 객체 수'),
                          ('BUILDER_CURVATURE','볼록한 캠'), ('BUILDER_TIMING', '360°'),
                          ('BUILDER_DIMENSIONS','0.01 mm')]:
            self.host.ask.side_effect=['Custom','Flat']
            self.builder.return_value = 'CI22_ERROR '+code
            self.assertIn(info, self.build())
        self.g['command-s'].assert_not_called()

    def test_reference_types_and_r18_isolation(self):
        for i,t in enumerate(['LINE','CIRCLE','ARC','LWPOLYLINE','POINT','ATTDEF','TEXT','MTEXT']):
            self.extra(f'{i+101:X}',t,cons(70,2))
        for command in ['C3DSPRINGPREP','C3DROTARYPREP','C3DCAMPREP',None]:
            self.g['*rtp-command*'] = command
            self.assertIsNone(self.call('c3d-rts-fixture','doc'))
        for command in ['C3DPROFILEPREP','C3DPROFILESET']:
            self.g['*rtp-command*'] = command
            fx = self.call('c3d-rts-fixture','doc')
            self.assertEqual(fx[:2],[['34','3B'],'3E'])
            self.assertEqual(len(fx[2]),8)

    def test_extra_shapes_and_unsafe_references_block_prep(self):
        self.extra('D7','3DSOLID')
        for typ,more in [('3DSOLID',[]),('INSERT',[]),('ACAD_PROXY_ENTITY',[]),
                         ('CIRCLE',[cons(39,1.)]), ('LINE',[cons(360,'EX')]),
                         ('ATTDEF',[cons(70,0)])]:
            self.env.entities['D7'] = [cons(0,typ),*more]
            self.rejected()

    def test_mismatched_full_scan_blocks_prep(self):
        self.extra('D1','TEXT')
        for refs in (0,2):
            self.host.scene[1]=refs
            self.rejected()

    def test_clean_custom_18c_prepares_without_references(self):
        self.load(False, True)
        self.prepared('FLAT',10.,14.)

    def test_prep_with_guides_reaches_pin_and_slider(self):
        self.load(False,True)
        self.extra('A1','LINE')
        self.extra('A2','MTEXT')
        self.prepared('FLAT',10.,14.)

    def test_roller_references_remain_in_scan(self):
        self.load(True)
        self.extra('CE','CIRCLE')
        self.prepared('ROLLER',13.9,16.1)
        self.assertEqual(self.field(self.g['*ci-source*'], 'REFERENCE-COUNT'),1)

    def test_changed_reference_id_at_undo_cancels_prep(self):
        self.extra('A1','TEXT')
        self.host.vars['UNDOCTL'] = 61
        def change(_):
            self.host.selection[0]='A2'
            self.env.entities['A2']=self.env.entities.pop('A1')
            return 'End'
        self.host.ask.side_effect = change
        self.rejected()


class ProfileReferenceTests(ProfileFixture, TestCase):
    put = commit.ProfileCommitTests.put
    backend = commit.ProfileCommitTests.backend
    finish_input = commit.ProfileCommitTests.finish_input
    publish = commit.ProfileCommitTests.publish

    def setUp(self):
        with patch.object(support, 'profile_core', fixed_core):
            super().setUp()
        for name in tuple(self.g):
            if name.startswith('c3d_ci22_') and name.endswith('_11'):
                self.g[name[:-2]+'12'] = self.g.pop(name)

    def setup_count(self, count, start):
        self.profile(FLAT, radians(start), vertices=custom(360), reference_count=count)
        self.assertEqual(self.get(self.g["*ci-source*"],"reference-count"), count)
        self.assertEqual(len(self.g["*ci-bodies*"]), 3)
        self.assertEqual(len(self.g["*r17-profile*"][6]), 360)
        self.raw = self.get(self.g["*ci-source*"],"raw")
        self.assertEqual(self.raw[:2], ["OK",count])
        self.assertEqual(len(self.raw),5)
        # Use the actual capture/decoder through the 2022 path for both
        # rechecks. SCAN is the only CAD entity inventory simulated here.
        self.g.pop("c3d-ci-capture")
        self.scan = Mock(return_value=[self.raw])
        self.g.update({"c3d_ci22_scan_12":self.scan, "c3d-ci22-ready":lambda:TRUE})
        self.assertEqual(self.call("c3d-ci-capture", self.get(self.g["*c3d-g6b-context*"], "bodies")),
                         self.g["*ci-source*"])
        self.scan.reset_mock()

    def test_one_reference_custom_rise_and_hard_commit(self):
        self.setup_count(1,69.)
        goal = radians(71.)
        self.finish_input([turn(50,goal)], "PUSH")
        self.frame(0,goal)
        self.publish(goal)
        self.assertEqual(self.scan.call_count,2)
        self.assertEqual(self.get(self.g["*ci-source*"],"reference-count"),1)
        self.assertEqual(self.get(self.g["*ci-check*"],"facets"),360)

    def test_two_references_across_positive_full_turn_and_hard_commit(self):
        self.setup_count(2,358.)
        goal = radians(362.)
        self.finish_input([turn(50,radians(360.)), turn(90,goal)],"PUSH")
        self.frame(0,radians(360.))
        self.frame(1,goal)
        self.publish(goal)
        self.assertEqual(self.scan.call_count,2)
        self.assertAlmostEqual(self.get(self.g["*ci-check*"],"angle-deg"),362.)
        self.assertAlmostEqual(self.get(self.g["*ci-check*"],"phase-deg"),2.)
        self.assertEqual(self.get(self.g["*ci-source*"],"reference-count"),2)

    def test_reference_count_changes_before_final_recheck_no_commit(self):
        self.setup_count(1,69.)
        self.finish_input([turn(50,radians(71.))],"PUSH")
        self.scan.side_effect=[self.raw,["OK",2,*self.raw[2:]]]
        with self.assertRaisesRegex(ValueError,"COLLISION_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.scan.call_count,2)
        self.assertEqual(self.ops,[])
        self.assertEqual(self.drawing,self.before)
