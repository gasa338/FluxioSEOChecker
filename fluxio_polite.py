"""
fluxIO systems — PAŽLJIVO PREUZIMANJE (zaštita servera koji analiziramo).

Većina servera nema problem sa analizom — tada se radi punom brzinom (bez pauze, `niti × FLUXIO_CONN_PER_THREAD`
istovremenih zahteva). Deljeni hosting (CloudLinux LVE / LiteSpeed / Imunify360) ima ograničenja po nalogu (broj PHP
procesa, CPU, memorija, IO); kad ih analiza premaši, server beleži „faults“, vraća 508 „Resource Limit Is Reached“ /
503 / 429 ili privremeno blokira IP.

Jedna „kapija“ po domenu, zajednička za sve zahteve u procesu (stranice, slike, CSS, provere servera, pregled i
preuzimanje slika, monitoring):
  * najviše `limit` istovremenih zahteva prema domenu i najmanji razmak `delay` između početaka zahteva,
  * TEK kad server javi opterećenje (429/503/508/509/52x, isteklo vreme, prekinuta veza): poštuje Retry-After,
    prepolovi broj veza, udvostruči pauzu, sačeka i ponovi zahtev (najviše 2×); posle niza uspešnih zahteva
    postepeno vraća tempo,
  * ako server i pri najsporijem tempu stalno javlja preopterećenje → domen „blokiran“, analiza se zaustavlja.

Sve što se dešava vidi korisnik: fluxio_polite_state() (trenutni tempo, broj zahteva, prosečan odziv, poslednji kôd)
i fluxio_polite_events() (usporeno / oporavak / zaustavljeno / sporo odgovara) čita prozor napretka analize.
"""
import logging
import threading
import time
from urllib.parse import urlparse

import requests

fluxio_log = logging.getLogger("fluxio")

FLUXIO_OVERLOAD_CODES = {429, 503, 508, 509, 520, 521, 522, 524}
FLUXIO_CODE_TEXT = {429: "previše zahteva", 503: "servis privremeno nedostupan", 508: "dostignuto ograničenje resursa",
                    509: "prekoračen protok", 520: "nepoznata greška servera (CDN)", 521: "server ne odgovara (CDN)",
                    522: "veza sa serverom istekla (CDN)", 524: "server nije odgovorio na vreme (CDN)"}
FLUXIO_CONN_PER_THREAD = 3       # „Niti“ = stranice paralelno; veza prema sajtu najviše niti × 3 (slike, CSS…)
FLUXIO_MAX_DELAY = 8.0           # s — najsporiji tempo pri preopterećenju
FLUXIO_MAX_PAUSE = 120.0         # s — najduže čekanje posle 429/503 (Retry-After)
FLUXIO_RETRIES = 2               # ponovni pokušaji posle preopterećenja
FLUXIO_GIVE_UP = 6               # uzastopnih preopterećenja na najsporijem tempu → zaustavi
FLUXIO_SLOW_MS = 3000            # prosečan odziv iznad ovoga → upozorenje „server sporo odgovara“ (bez usporavanja)

FLUXIO_POLITE = {"max_conn": 12, "delay": 0.0, "stop": lambda: False, "log": lambda m: None}
FLUXIO_GATES = {}
FLUXIO_GATES_LOCK = threading.Lock()
FLUXIO_EVENTS = []               # [{"t", "host", "kind": slow|overload|recover|blocked|info, "text"}]
FLUXIO_EVENTS_LOCK = threading.Lock()


class FluxioStopped(requests.ConnectionError):
    """Zahtev nije poslat: korisnik je zaustavio analizu ili je server označen kao preopterećen."""


def fluxio_event(host, kind, text):
    with FLUXIO_EVENTS_LOCK:
        FLUXIO_EVENTS.append({"t": time.time(), "host": host, "kind": kind, "text": text})
        del FLUXIO_EVENTS[:-300]
    (fluxio_log.warning if kind in ("overload", "blocked", "slow") else fluxio_log.info)(f"{host}: {text}")
    try:
        FLUXIO_POLITE["log"](f"{host}: {text}")
    except Exception:
        pass


class FluxioGate:
    def __init__(self, host, max_conn, delay):
        self.host = host
        self.cond = threading.Condition()
        self.configure(max_conn, delay, lock=False)

    def configure(self, max_conn, delay, lock=True):
        if lock:
            self.cond.acquire()
        try:
            self.base_conn, self.base_delay = max(1, max_conn), max(0.0, delay)
            self.limit, self.delay = self.base_conn, self.base_delay
            self.active = getattr(self, "active", 0)
            self.next_at = self.pause_until = 0.0
            self.streak_bad = self.streak_ok = self.overloads = 0
            self.blocked = False
            self.epoch = getattr(self, "epoch", 0)   # raste pri svakom usporavanju; stari talas ga ne pojačava
            self.requests = self.errors = 0
            self.ms_total, self.ms_n, self.recent_ms = 0.0, 0, []
            self.last_code = None
            self.slow_warned = False
            self.codes = {}
            self.min_limit, self.max_delay = self.base_conn, self.base_delay   # najsporiji tempo u ovoj analizi
            if lock:
                self.cond.notify_all()
        finally:
            if lock:
                self.cond.release()

    def acquire(self):
        with self.cond:
            while True:
                if self.blocked:
                    raise FluxioStopped(f"{self.host}: server javlja preopterećenje — zahtevi su obustavljeni")
                if FLUXIO_POLITE["stop"]():
                    raise FluxioStopped("analiza je zaustavljena")
                now = time.monotonic()
                wait = max(self.pause_until, self.next_at) - now
                if self.active < self.limit and wait <= 0:
                    self.active += 1
                    self.next_at = now + self.delay
                    return self.epoch, now
                self.cond.wait(min(wait, 0.5) if wait > 0 else 0.5)

    def release(self, status=None, retry_after=None, error=False, ticket=None, started=None):
        """Vraća koliko sekundi treba sačekati pre ponovnog pokušaja (0 = bez ponavljanja).
        ticket = epoch iz acquire(): odgovori na zahteve poslate PRE poslednjeg usporavanja (isti talas) se samo
        broje — ne usporavaju dalje, inače bi 8 istovremenih 508 odmah oborilo tempo na najsporiji."""
        events = []
        with self.cond:
            self.active -= 1
            self.requests += 1
            if status is not None:
                self.last_code = status
                self.codes[status] = self.codes.get(status, 0) + 1
            if error:
                self.errors += 1
                self.last_code = "prekid / isteklo vreme"
            if started is not None and status is not None:
                ms = (time.monotonic() - started) * 1000
                self.ms_total += ms
                self.ms_n += 1
                self.recent_ms = (self.recent_ms + [ms])[-20:]
                avg = sum(self.recent_ms) / len(self.recent_ms)
                if len(self.recent_ms) >= 8 and avg > FLUXIO_SLOW_MS and not self.slow_warned:
                    self.slow_warned = True
                    events.append(("slow", f"server sporo odgovara (prosečno {avg / 1000:.1f} s po zahtevu). "
                                           "Ovo nije greška aplikacije, ali može značiti da je server opterećen."))
            overload = error or status in FLUXIO_OVERLOAD_CODES
            stale = overload and ticket is not None and ticket < self.epoch
            wait = 0.0
            if overload and stale:
                self.overloads += 1
                wait = max(0.0, self.pause_until - time.monotonic()) or 1.0
            elif overload:
                self.epoch += 1
                self.overloads += 1
                self.streak_ok = 0
                slowest = self.limit == 1 and self.delay >= FLUXIO_MAX_DELAY
                self.streak_bad = self.streak_bad + 1 if slowest else max(self.streak_bad, 1)
                self.limit = max(1, self.limit // 2)
                self.delay = min(FLUXIO_MAX_DELAY, max(0.5, self.delay * 2))
                self.min_limit = min(self.min_limit, self.limit)
                self.max_delay = max(self.max_delay, self.delay)
                wait = min(FLUXIO_MAX_PAUSE, retry_after if retry_after else 2.0 * min(self.overloads, 10))
                self.pause_until = max(self.pause_until, time.monotonic() + wait)
                what = (f"HTTP {status} — {FLUXIO_CODE_TEXT.get(status, 'preopterećenje')}" if status
                        else "veza prekinuta / isteklo vreme")
                if self.streak_bad >= FLUXIO_GIVE_UP:
                    self.blocked = True
                    events.append(("blocked", f"server i pri najsporijem tempu javlja preopterećenje ({what}). "
                                              "Analiza je zaustavljena da ne bi dodatno opteretila sajt."))
                else:
                    events.append(("overload", f"server je javio opterećenje ({what}). Usporavam: {self.limit} "
                                               f"istovremeno, pauza {self.delay:.1f} s; nastavljam za {wait:.0f} s."))
            else:
                self.streak_bad = 0
                self.streak_ok += 1
                if self.streak_ok >= 10 and (self.limit < self.base_conn or self.delay > self.base_delay):
                    self.streak_ok = 0
                    self.limit = min(self.base_conn, self.limit + 1)
                    self.delay = max(self.base_delay, self.delay / 2 if self.delay > 0.25 else 0.0)
                    full = self.limit == self.base_conn and self.delay == self.base_delay
                    events.append(("recover", f"server ponovo odgovara normalno — tempo "
                                              f"{'vraćen na zadati' if full else 'se postepeno vraća'}: "
                                              f"{self.limit} istovremeno, pauza {self.delay:.1f} s."))
            self.cond.notify_all()
            blocked = self.blocked
        for kind, text in events:
            fluxio_event(self.host, kind, text)
        return wait if overload and not blocked else 0.0

    def state(self):
        with self.cond:
            now = time.monotonic()
            if self.blocked:
                level = "blocked"
            elif self.limit < self.base_conn or self.delay > self.base_delay or self.pause_until > now:
                level = "slowed"
            elif self.slow_warned:
                level = "slow"
            else:
                level = "ok"
            return {"host": self.host, "level": level, "limit": self.limit, "base_conn": self.base_conn,
                    "delay": self.delay, "base_delay": self.base_delay, "active": self.active,
                    "requests": self.requests, "errors": self.errors, "overloads": self.overloads,
                    "avg_ms": (self.ms_total / self.ms_n) if self.ms_n else None,
                    "recent_ms": (sum(self.recent_ms) / len(self.recent_ms)) if self.recent_ms else None,
                    "last_code": self.last_code, "codes": dict(self.codes), "slow_warned": self.slow_warned,
                    "min_limit": self.min_limit, "max_delay": self.max_delay,
                    "pause_left": max(0.0, self.pause_until - now)}


def fluxio_gate(host):
    with FLUXIO_GATES_LOCK:
        g = FLUXIO_GATES.get(host)
        if g is None:
            g = FluxioGate(host, FLUXIO_POLITE["max_conn"], FLUXIO_POLITE["delay"])
            FLUXIO_GATES[host] = g
        return g


def fluxio_polite_begin(threads=4, delay=0.0, stop=lambda: False, log=lambda m: None):
    """Početak analize: pun tempo za sve domene (resetuje usporavanja i statistiku iz prethodne analize)."""
    FLUXIO_POLITE.update(max_conn=max(1, int(threads)) * FLUXIO_CONN_PER_THREAD, delay=max(0.0, float(delay)),
                         stop=stop, log=log)
    with FLUXIO_GATES_LOCK:
        for g in FLUXIO_GATES.values():
            g.configure(FLUXIO_POLITE["max_conn"], FLUXIO_POLITE["delay"])
    with FLUXIO_EVENTS_LOCK:
        FLUXIO_EVENTS.clear()


def fluxio_polite_end():
    """Kraj analize: zaustavljanje više ne važi za pregled/preuzimanje slika koji dolaze posle."""
    FLUXIO_POLITE.update(stop=lambda: False, log=lambda m: None)


def fluxio_polite_delay(host, delay, reason="robots.txt Crawl-delay"):
    """Npr. Crawl-delay iz robots.txt za jedan domen (ne smanjuje već veću pauzu)."""
    g = fluxio_gate(host)
    with g.cond:
        g.base_delay = max(g.base_delay, delay)
        g.delay = max(g.delay, delay)
    fluxio_event(host, "info", f"{reason}: pauza {delay:g} s između zahteva.")


def fluxio_polite_state(hosts=None):
    """[stanje kapije] — za prozor napretka; hosts=None → svi domeni sa bar jednim zahtevom."""
    with FLUXIO_GATES_LOCK:
        gates = list(FLUXIO_GATES.values())
    out = [g.state() for g in gates if (hosts is None or g.host in hosts)]
    return [s for s in out if s["requests"] or s["level"] != "ok" or hosts is not None]


def fluxio_polite_events(since=0):
    with FLUXIO_EVENTS_LOCK:
        return list(FLUXIO_EVENTS[since:])


def fluxio_polite_report():
    """{domen: broj preopterećenja} + lista blokiranih — za poruku na kraju analize."""
    with FLUXIO_GATES_LOCK:
        return ({h: g.overloads for h, g in FLUXIO_GATES.items() if g.overloads},
                [h for h, g in FLUXIO_GATES.items() if g.blocked])


def fluxio_retry_after(r):
    v = (r.headers.get("Retry-After") or "").strip()
    if v.isdigit():
        return float(v)
    if v:
        try:
            from email.utils import parsedate_to_datetime
            return max(0.0, parsedate_to_datetime(v).timestamp() - time.time())
        except Exception:
            return None
    return None


def fluxio_is_overload_error(e):
    """Isteklo vreme ili server prekinuo vezu = znak opterećenja. DNS, TLS i odbijena veza (npr. port 80) nisu."""
    if isinstance(e, requests.exceptions.SSLError):
        return False
    if isinstance(e, requests.Timeout):
        return True
    text = str(e).lower()
    return any(k in text for k in ("reset", "aborted", "remotedisconnected", "remote end closed", "broken pipe"))


class FluxioSession(requests.Session):
    """requests.Session čiji svaki zahtev prolazi kroz kapiju svog domena."""

    def request(self, method, url, *args, **kwargs):
        host = (urlparse(url).netloc or "").lower()
        if not host:
            return super().request(method, url, *args, **kwargs)
        gate = fluxio_gate(host)
        for attempt in range(FLUXIO_RETRIES + 1):
            ticket, started = gate.acquire()
            try:
                r = super().request(method, url, *args, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as e:
                if isinstance(e, FluxioStopped) or not fluxio_is_overload_error(e):
                    gate.release()
                    raise
                wait = gate.release(error=True, ticket=ticket)
                if attempt < FLUXIO_RETRIES and wait:
                    continue          # acquire() sačeka pause_until
                raise
            wait = gate.release(r.status_code, fluxio_retry_after(r) if r.status_code in FLUXIO_OVERLOAD_CODES else None,
                                ticket=ticket, started=started)
            if wait and attempt < FLUXIO_RETRIES and method.upper() in ("GET", "HEAD"):
                r.close()
                continue
            return r
        return r
