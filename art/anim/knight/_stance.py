"""The knight's fighting stance. Every non-loop clip starts and ends here (frame 0 of idle)."""
STANCE = dict(
    pelvis=dict(r=.0, u=-.055, f=.0, turn=24, bend=3, lean=0),
    chest=dict(turn=32, bend=9, lean=0), head=dict(turn=0, bend=3, lean=0),
    feet=dict(l=(-.15, .21, -4), r=(.17, -.21, 42)), knee=dict(l=0, r=0), heel=dict(l=0, r=0),
    weapon=dict(arm=(112, -76, .93), blade=(64, -33)),
    shield=dict(arm=(-26, -44), face=(-12, 4), tilt=0),
    hands=dict(l='fist', r='grip'))
