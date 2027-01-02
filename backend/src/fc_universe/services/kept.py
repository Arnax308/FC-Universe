"""Results that take seconds to work out, kept per career until the career changes."""

import threading

_working = threading.RLock()  # one result may need another


class Kept:
    def __init__(self):
        self.results: dict[int, tuple] = {}

    def get(self, career_id: int, stamp, work_out):
        """The result for ``stamp``, which changes when the career does. Whoever asks while it is being
        worked out waits for it, instead of doing the same work at the same time."""
        hit = self.results.get(career_id)
        if not hit or hit[0] != stamp:
            with _working:
                hit = self.results.get(career_id)
                if not hit or hit[0] != stamp:
                    hit = self.results[career_id] = (stamp, work_out())
        return hit[1]

    def forget(self, career_id: int) -> None:
        self.results.pop(career_id, None)

    def clear(self) -> None:
        self.results.clear()
