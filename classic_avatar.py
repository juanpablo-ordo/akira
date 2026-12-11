"""Express the classic director's blink and measured speech level on the Studio brain."""
from studio059.brain_widget import Brain


class ClassicBrain(Brain):
    def __init__(self, owner):
        super().__init__()
        self.setParent(owner)
        self.owner = owner
        from studio059.gestures import GestureLibrary, Motion
        self.motion = Motion(GestureLibrary(owner.fusion_root/'studio'))
        self.set_shape("Samoyedo")

    def showEvent(self, event):
        super().showEvent(event)
        if self.owner.reduce_motion:
            self.timer.stop()

    def paintEvent(self, event):
        director = self.owner.director
        self.level = max(0., min(1., float(director.mouth_level))) if director.playing else 0.
        values = self.motion.values
        saved = values['eye']
        if director.blink_frame is not None:
            values['eye'] = .08
        try:
            super().paintEvent(event)
        finally:
            values['eye'] = saved
