"""One-position order simulator following TradingView's rules: orders placed at a bar close work from the next bar.

Price path inside a bar: open -> nearer extreme -> other extreme -> close (TradingView's assumption), or the same walk over
finer bars when they are supplied. Stops and market orders pay slippage, limits do not.
"""


def bar_path(o, h, l, c):
    return (h, l, c) if h - o < o - l else (l, h, c)


class Broker:
    def __init__(self, tick, point_value, commission, slip_ticks, limit_through=0):
        self.pv, self.comm = point_value, commission
        self.slip, self.thru = slip_ticks * tick, limit_through * tick
        self.pos = 0  # signed contracts
        self.avg = self.stop = self.cur = None
        self.legs = []       # [name, qty, limit]
        self.entry = None    # dict(dir, limit, stop, legs, info)
        self.close_req = False
        self.trade, self.trades = None, []

    # --- fills
    def _enter(self, price, t):
        e, self.entry = self.entry, None
        self.legs = [list(x) for x in e["legs"] if x[1] > 0]
        q = sum(x[1] for x in self.legs)
        self.pos, self.avg, self.stop = e["dir"] * q, price, e["stop"]
        self.trade = dict(e["info"], dir=e["dir"], qty=q, entry_time=t, entry=price, stop=e["stop"], pnl=0.0, exits=[])

    def _exit(self, leg, price, t, why):
        d = 1 if self.pos > 0 else -1
        self.legs.remove(leg)
        self.pos -= d * leg[1]
        self.trade["pnl"] += (d * (price - self.avg) * self.pv - 2 * self.comm) * leg[1]
        self.trade["exits"].append((why, leg[1], price))
        if self.pos == 0:
            tr = self.trade
            tr["exit_time"] = t
            tr["risk"] = abs(tr["entry"] - tr["stop"]) * self.pv * tr["qty"]
            self.trades.append(tr)
            self.trade, self.close_req = None, False

    def _exit_all(self, price, t, why):
        d = 1 if self.pos > 0 else -1
        for leg in list(self.legs):
            self._exit(leg, price - d * self.slip, t, why)

    # --- price movement
    def _jump(self, p, t):
        """Price appears at p (bar open): everything already marketable fills at p."""
        self.cur = p
        if self.pos and self.close_req:
            self._exit_all(p, t, "flat")
        self.close_req = False
        e = self.entry
        if e and not self.pos:
            if e["limit"] is None:
                self._enter(p + e["dir"] * self.slip, t)
            elif e["dir"] * (e["limit"] - p) >= self.thru:
                self._enter(p, t)
        self._marketable(t)

    def _marketable(self, t):
        if not self.pos:
            return
        d, p = (1 if self.pos > 0 else -1), self.cur
        if d * (p - self.stop) <= 0:
            self._exit_all(p, t, "stop")
            return
        for leg in list(self.legs):
            if d * (p - leg[2]) >= self.thru:
                self._exit(leg, p, t, leg[0])

    def _move(self, b, t):
        """Price trades continuously from self.cur to b."""
        while True:
            s = 1 if b > self.cur else -1
            hits = []
            if self.pos:
                d = 1 if self.pos > 0 else -1
                if s == -d:
                    hits.append((self.stop, 0, None))
                else:
                    hits += [(leg[2] + d * self.thru, 1, leg) for leg in self.legs]
            elif self.entry and self.entry["limit"] is not None and s == -self.entry["dir"]:
                hits.append((self.entry["limit"] + s * self.thru, 2, None))
            hits = [x for x in hits if 0 <= s * (x[0] - self.cur) <= s * (b - self.cur)]
            if not hits:
                self.cur = b
                return
            lvl, kind, leg = min(hits, key=lambda x: s * x[0])
            self.cur = lvl
            if kind == 0:
                self._exit_all(lvl, t, "stop")
            elif kind == 1:
                self._exit(leg, leg[2], t, leg[0])
            else:
                self._enter(self.entry["limit"], t)
                self._marketable(t)

    def quiet(self, h, l):
        """True if a bar with this range cannot fill anything, so its finer bars need not be walked."""
        if not self.pos or self.close_req:
            return False
        if self.pos > 0:
            return l > self.stop and all(h < x[2] for x in self.legs)
        return h < self.stop and all(l > x[2] for x in self.legs)

    def bar(self, t, ohlc_list):
        """Advance one chart bar; ohlc_list = [(o, h, l, c)] of that bar, or of its finer bars in order."""
        if not self.pos and self.entry is None:
            return
        for o, h, l, c in ohlc_list:
            self._jump(o, t)
            for p in bar_path(o, h, l, c):
                self._move(p, t)
