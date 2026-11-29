"""Discrete-event simulation of a multi-server queue with paid and free requests.

Lecture 12 (discrete-event simulation): the clock jumps from event to event
("next-event time advance"); the current state plus the future event list is all we
need to move forward. State here = two waiting lines (paid, free) and which servers
are busy. Events:
  DEPARTURE  - a server finishes a request and picks the next one (or goes idle)
  ABANDON    - a free request's patience runs out; it leaves if it is still waiting
  ARRIVAL    - a request arrives; it starts at once if an allowed server is idle,
               otherwise it joins its class's waiting line

Policies (all non-preemptive; first-come-first-served within a class):
  "fcfs"     - serve the earliest arrival, whatever its class
  "priority" - serve the earliest paid request if any, else the earliest free request
  "reserve"  - servers 0..k-1 are reserved: they serve only paid requests and stay idle
               otherwise; servers k..c-1 are shared and follow "priority".
               An arriving paid request takes an idle reserved server first, then an
               idle shared server. reserve with k=0 is identical to "priority".

Tie-breaking at equal event times: DEPARTURE, then ABANDON, then ARRIVAL. So a free
request whose patience ends exactly when a server frees up is served, not lost.
Among idle servers, the lowest-numbered one is used.
"""
import heapq
from collections import deque

import numpy as np

DEPARTURE, ABANDON, ARRIVAL = 0, 1, 2


def simulate(arrival, service, is_paid, patience, c, policy="fcfs", k=0,
             free_abandons=True, paid_abandons=False):
    """Run one replication. Inputs are arrays of equal length, sorted by arrival time.

    Returns a dict of per-request arrays (start time is NaN if the request abandoned)
    and per-server busy time.
    """
    if policy not in ("fcfs", "priority", "reserve"):
        raise ValueError(policy)
    if policy != "reserve":
        k = 0
    if not 0 <= k <= c:
        raise ValueError("k must be between 0 and c")

    n = len(arrival)
    start = np.full(n, np.nan)
    finish = np.full(n, np.nan)
    abandoned = np.zeros(n, dtype=bool)
    server_of = np.full(n, -1, dtype=np.int32)

    reserved = [s < k for s in range(c)]
    idle = [True] * c
    busy_time = np.zeros(c)
    paid_q, free_q = deque(), deque()
    waiting = np.zeros(n, dtype=bool)          # True while in a waiting line

    # Event list: (time, event type, sequence number, payload)
    events = []
    seq = 0
    for i in range(n):
        heapq.heappush(events, (arrival[i], ARRIVAL, seq, i))
        seq += 1

    def start_service(i, s, now):
        nonlocal seq
        idle[s] = False
        start[i] = now
        server_of[i] = s
        finish[i] = now + service[i]
        busy_time[s] += service[i]
        heapq.heappush(events, (finish[i], DEPARTURE, seq, s))
        seq += 1

    def head(q):
        # drop requests that already abandoned (lazy removal)
        while q and not waiting[q[0]]:
            q.popleft()
        return q[0] if q else None

    def next_for_server(s):
        """Which waiting request server s should take next, or None."""
        p = head(paid_q)
        if reserved[s]:
            return p
        f = head(free_q)
        if policy == "fcfs":
            if p is None:
                return f
            if f is None:
                return p
            return p if arrival[p] <= arrival[f] else f
        return p if p is not None else f          # priority / shared server

    while events:
        now, etype, _, x = heapq.heappop(events)

        if etype == ARRIVAL:
            i = x
            paid = bool(is_paid[i])
            s_chosen = None
            if paid:
                order = [s for s in range(c) if reserved[s]] + [s for s in range(c) if not reserved[s]]
            else:
                order = [s for s in range(c) if not reserved[s]]
            for s in order:
                if idle[s]:
                    s_chosen = s
                    break
            # Under FCFS an idle server with a non-empty line cannot happen, so starting
            # immediately is consistent with arrival order.
            if s_chosen is not None:
                start_service(i, s_chosen, now)
            else:
                waiting[i] = True
                (paid_q if paid else free_q).append(i)
                can_abandon = paid_abandons if paid else free_abandons
                if can_abandon and np.isfinite(patience[i]):
                    heapq.heappush(events, (now + patience[i], ABANDON, seq, i))
                    seq += 1

        elif etype == DEPARTURE:
            s = x
            idle[s] = True
            i = next_for_server(s)
            if i is not None:
                (paid_q if is_paid[i] else free_q).popleft()
                waiting[i] = False
                start_service(i, s, now)

        else:  # ABANDON
            i = x
            if waiting[i]:
                waiting[i] = False
                abandoned[i] = True
                finish[i] = now

    return {
        "start": start,
        "finish": finish,
        "abandoned": abandoned,
        "server": server_of,
        "busy_time": busy_time,
        "reserved_mask": np.array(reserved),
    }
