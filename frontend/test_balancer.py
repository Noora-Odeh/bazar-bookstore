"""Quick checks for the load balancer. Run: python3 test_balancer.py"""
from balancer import RoundRobin


def test_rotation_with_two_replicas():
    rr = RoundRobin(["a", "b"])
    assert rr.order() == ["a", "b"]
    assert rr.order() == ["b", "a"]     # the next request starts at b
    assert rr.order() == ["a", "b"]


def test_rotation_with_three_replicas():
    rr = RoundRobin(["a", "b", "c"])
    firsts = [rr.order()[0] for _ in range(6)]
    assert firsts == ["a", "b", "c", "a", "b", "c"]


def test_fallbacks_contain_every_replica_once():
    rr = RoundRobin(["a", "b", "c"])
    rr.order()
    assert sorted(rr.order()) == ["a", "b", "c"]


def test_single_replica():
    rr = RoundRobin(["only"])
    assert rr.order() == ["only"]
    assert rr.order() == ["only"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok  ", name)
    print("all balancer tests passed")
