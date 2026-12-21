from sdlc.stages import Stage


def test_there_are_nine_stages_in_order():
    assert [stage.number for stage in Stage] == list(range(1, 10))
    assert list(Stage)[0] is Stage.REQUIREMENTS
    assert list(Stage)[-1] is Stage.MAINTENANCE


def test_later_stages():
    assert Stage.DEPLOYMENT.later_stages() == [Stage.MAINTENANCE]
    assert Stage.MAINTENANCE.later_stages() == []
