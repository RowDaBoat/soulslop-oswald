"""Oswald's stance. Every non-loop clip starts and ends here (frame 0 of idle)."""
STANCE = dict(
    pelvis=dict(r=-.02, u=-.05, f=-.035, turn=14, bend=3, lean=0),
    chest=dict(turn=18, bend=12, lean=2), head=dict(turn=0, bend=14, lean=0),
    feet=dict(l=(-.22, .15, -14), r=(.24, -.15, 32)), knee=dict(l=4, r=4), heel=dict(l=0, r=0),
    weapon=dict(arm=(90, -76, .985), blade=(8, -28)),              # the weight pulls the arm straight: a bent elbow would make the mace look like foam
    left=dict(arm=(-42, -70, .93)),
    hands=dict(l='relaxed', r='grip'))
