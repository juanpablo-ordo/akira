import copy,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QDialog,QVBoxLayout,QMessageBox
from PySide6.QtCore import QCoreApplication,QEvent
from settings import DEFAULT,load_config,save_config


class ManualGesture(unittest.TestCase):
    def test_manual_replay_runs_without_autonomous_generation(self):
        from studio059.gestures import Motion,compose,pose
        motion=Motion();motion.autonomous=False;gesture=compose('Hablando',5)
        motion.values=pose('Hablando');motion.last=100;motion.play(gesture,100)
        values=motion.step(100+gesture.duration*.32)
        self.assertTrue(motion.manual)
        self.assertTrue(any(abs(values[k]-pose('Hablando')[k])>.001 for k in values))
        motion.step(100+gesture.duration+1)
        self.assertFalse(motion.manual);self.assertFalse(motion.active)


class GestureFusion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        from desktop_qt import StudioWindow
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        cfg=load_config(DEFAULT);cfg['studio'].update(avatar_autonomous=False,avatar_learn=False)
        save_config(cfg,self.root/'akira_config.json')
        self.window=StudioWindow(self.root,preview=True,start_actor=False)
        self.window.show();self.app.processEvents()

    def tearDown(self):
        self.window.controller.close();self.window.close();self.app.processEvents();self.tmp.cleanup()

    def test_all_views_share_library_and_call_view_inherits_live_preferences(self):
        options=copy.deepcopy(self.window.cfg['studio']);options.update(avatar_motion=35,avatar_speed=150,accent='#aabbcc')
        self.window.apply_visual(options)
        dialog=QDialog(self.window);layout=QVBoxLayout(dialog)
        avatar=self.window.avatar(layout);dialog.show();self.app.processEvents();avatar.update_cortex()
        try:
            self.assertTrue(all(a.cortex.motion is self.window.avatar_motion for a in self.window.avatars))
            self.assertEqual(avatar.cortex.accent,'#aabbcc')
            self.assertEqual(avatar.cortex.motion.intensity,.35)
            self.assertEqual(avatar.cortex.motion.speed,1.5)
        finally:
            self.window.avatars.remove(avatar);dialog.close();dialog.deleteLater();self.app.processEvents()

    def test_generated_gestures_persist_and_clear_failure_keeps_saved_state(self):
        from integrated_avatar import GestureDialog
        from studio059.gestures import GestureLibrary
        dialog=GestureDialog(self.window);dialog.show();self.app.processEvents()
        try:
            dialog.generate();dialog.generate()
            library=self.window.avatar_motion.library
            self.assertEqual(len(GestureLibrary(self.root/'studio').rows),2)
            self.assertTrue(dialog.preview.motion.manual)
            with patch.object(library,'LIMIT',2):
                dialog.generate();first=dialog.saved.currentData()
                dialog.generate();self.assertNotEqual(dialog.saved.currentData(),first)
                self.assertEqual(len(library.rows),2)
            before=dict(library.rows);raw=library.path.read_bytes()
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No):dialog.clear()
            self.assertEqual(library.path.read_bytes(),raw)
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes),patch.object(library,'write',side_effect=OSError('locked')):
                dialog.clear()
            self.assertEqual(library.rows,before);self.assertEqual(library.path.read_bytes(),raw)
            marker=self.root/'risk-marker';marker.write_text('unchanged')
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):dialog.clear()
            self.assertFalse(GestureLibrary(self.root/'studio').rows)
            self.assertEqual(marker.read_text(),'unchanged')
        finally:dialog.close();self.app.processEvents()

    def test_repair_notice_uses_studio_avatar_and_destroyed_views_are_unregistered(self):
        count=len(self.window.avatars)
        self.window.handle_event({'kind':'ai_repair','data':{'ready':True}})
        self.app.processEvents()
        self.assertEqual(len(self.window.avatars),count+1)
        sticker=self.window.avatars[-1]
        self.assertEqual(sticker.cortex.avatar_shape,'Samoyedo')
        self.assertIs(sticker.cortex.motion,self.window.avatar_motion)
        dialog=sticker.window();dialog.close()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete);self.app.processEvents()
        self.window.director.publish('idle','closed dialog',force=True)
        self.window.apply_visual(self.window.cfg['studio'])
        self.assertEqual(len(self.window.avatars),count)

    def test_motion_preferences_validate_and_survive_save_reload(self):
        panel=self.window.settings_panel
        panel.fields['studio.avatar_motion'][0].setValue(42)
        panel.fields['studio.avatar_speed'][0].setValue(135)
        draft=panel.draft();save_config(draft,self.root/'gesture-settings.json')
        restored=load_config(self.root/'gesture-settings.json')
        self.assertEqual(restored['studio']['avatar_motion'],42)
        self.assertEqual(restored['studio']['avatar_speed'],135)
        invalid=copy.deepcopy(restored);invalid['studio']['avatar_speed']=0
        with self.assertRaises(ValueError):save_config(invalid,self.root/'invalid.json')
