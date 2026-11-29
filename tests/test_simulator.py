"""Deterministic tests of the simulation logic. Run: python -m pytest tests -q"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simulator import simulate  # noqa: E402

INF = np.inf


def run(arr, svc, paid, pat, c, policy, k=0):
    return simulate(np.array(arr, float), np.array(svc, float), np.array(paid),
                    np.array(pat, float), c, policy, k)


def test_single_server_fcfs_hand_trace():
    # Lindley recursion W_{i+1} = max(0, W_i + S_i - A_{i+1}) from Lecture 7
    arr = [0, 1, 2, 10]
    svc = [3, 3, 1, 1]
    out = run(arr, svc, [0, 0, 0, 0], [INF] * 4, 1, "fcfs")
    assert np.allclose(out["start"] - np.array(arr), [0, 2, 4, 0])


def test_fcfs_ignores_class():
    # free arrives before paid; FCFS serves free first
    out = run([0, 1, 2], [5, 1, 1], [0, 0, 1], [INF] * 3, 1, "fcfs")
    assert out["start"][1] == 5 and out["start"][2] == 6


def test_priority_serves_paid_first_non_preemptive():
    out = run([0, 1, 2], [5, 1, 1], [0, 0, 1], [INF] * 3, 1, "priority")
    assert out["start"][2] == 5      # paid jumps the free line
    assert out["start"][1] == 6
    assert out["start"][0] == 0      # the request in service is not interrupted


def test_reservation_keeps_server_for_paid():
    # c=2, k=1: two free requests, only the shared server serves them
    out = run([0, 0.1, 0.2], [4, 4, 1], [0, 0, 1], [INF] * 3, 2, "reserve", k=1)
    assert out["server"][0] == 1 and out["start"][1] == 4   # second free waits for shared server
    assert out["server"][2] == 0 and out["start"][2] == 0.2  # paid uses idle reserved server


def test_reserve_k0_equals_priority():
    rng = np.random.default_rng(1)
    n = 2000
    arr = np.sort(rng.random(n) * 1000)
    svc = rng.exponential(4, n)
    paid = (rng.random(n) < 0.3).astype(int)
    pat = rng.exponential(10, n)
    a = simulate(arr, svc, paid, pat, 5, "priority")
    b = simulate(arr, svc, paid, pat, 5, "reserve", k=0)
    assert np.array_equal(np.nan_to_num(a["start"], nan=-1), np.nan_to_num(b["start"], nan=-1))
    assert np.array_equal(a["abandoned"], b["abandoned"])


def test_no_paid_fcfs_equals_priority():
    rng = np.random.default_rng(2)
    n = 2000
    arr = np.sort(rng.random(n) * 1000)
    svc = rng.exponential(4, n)
    paid = np.zeros(n, int)
    pat = rng.exponential(10, n)
    a = simulate(arr, svc, paid, pat, 5, "fcfs")
    b = simulate(arr, svc, paid, pat, 5, "priority")
    assert np.array_equal(np.nan_to_num(a["start"], nan=-1), np.nan_to_num(b["start"], nan=-1))


def test_k_equals_c_free_never_served():
    out = run([0, 1, 2], [1, 1, 1], [0, 1, 0], [5, INF, 5], 2, "reserve", k=2)
    assert out["abandoned"][0] and out["abandoned"][2]
    assert out["start"][1] == 1


def test_abandonment_and_tie_rule():
    # one server busy until t=5; free request arrives at 1 with patience 4 -> deadline 5
    # departure at 5 is processed before the abandonment at 5, so it is served
    out = run([0, 1], [5, 1], [0, 0], [INF, 4], 1, "fcfs")
    assert not out["abandoned"][1] and out["start"][1] == 5
    # patience 3.9 -> leaves at 4.9
    out = run([0, 1], [5, 1], [0, 0], [INF, 3.9], 1, "fcfs")
    assert out["abandoned"][1] and np.isclose(out["finish"][1], 4.9)


def test_conservation_and_capacity():
    rng = np.random.default_rng(3)
    n = 5000
    arr = np.sort(rng.random(n) * 2000)
    svc = rng.exponential(3, n)
    paid = (rng.random(n) < 0.3).astype(int)
    pat = rng.exponential(5, n)
    c = 4
    for pol, k in [("fcfs", 0), ("priority", 0), ("reserve", 2)]:
        out = simulate(arr, svc, paid, pat, c, pol, k)
        served = ~out["abandoned"]
        # every request is either served or abandoned, never both
        assert np.all(served == ~np.isnan(out["start"]))
        assert not np.any(out["abandoned"][paid == 1])
        assert np.all(out["start"][served] >= arr[served] - 1e-12)
        # no server ever runs two requests at once
        for s in range(c):
            m = out["server"] == s
            st = np.sort(out["start"][m])
            fn = out["finish"][m][np.argsort(out["start"][m])]
            assert np.all(st[1:] >= fn[:-1] - 1e-9)
        # reserved servers serve paid only
        if pol == "reserve":
            assert np.all(paid[np.isin(out["server"], range(k))] == 1)


def test_fcfs_matches_independent_multiserver_recursion():
    """FCFS without abandonment must equal the textbook c-server recursion:
    customer i starts at max(arrival_i, earliest time a server becomes free)."""
    import heapq
    rng = np.random.default_rng(4)
    n, c = 20000, 10
    arr = np.cumsum(rng.exponential(1 / 5.0, n))
    svc = rng.exponential(1.833, n)
    out = simulate(arr, svc, np.zeros(n, int), np.full(n, np.inf), c, "fcfs")
    free_at = [0.0] * c
    ref = np.empty(n)
    for i in range(n):
        t = heapq.heappop(free_at)
        ref[i] = max(arr[i], t)
        heapq.heappush(free_at, ref[i] + svc[i])
    assert np.allclose(out["start"], ref)
