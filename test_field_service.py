from field_service import WorkOrder, should_follow_up


def test_dispatch_keeps_a_job_open_when_follow_up_is_present():
    order = WorkOrder("WO-7", "store-7", "technician_complete", ["after.jpg"], "Confirm replacement part")
    assert should_follow_up(order) is True


def test_complete_job_with_photos_does_not_need_follow_up():
    order = WorkOrder("WO-8", "store-7", "technician_complete", ["before.jpg", "after.jpg"], "")
    assert should_follow_up(order) is False
