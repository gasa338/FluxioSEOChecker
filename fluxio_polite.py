"""
fluxIO systems — PAŽLJIVO PREUZIMANJE (zaštita servera koji analiziramo).

Problem: deljeni hosting (CloudLinux LVE / LiteSpeed / Imunify360) ima ograničenja po nalogu — broj istovremenih
PHP procesa (EP), CPU, memorija, IO. Kada ih analiza premaši, server beleži „faults“, vraća 508 „Resource Limit
Is Reached“ / 503 / 429 ili privremeno blokira IP. Bez ograničenja aplikacija je slala do (niti × 10) istovremenih
zahteva istom sajtu.

Rešenje — jedna „kapija“ po domenu, zajednička za sve zahteve u procesu (stranice, slike, CSS, provere servera,
pregled i preuzimanje slika):
  * najviše `max_conn` istovremenih zahteva prema domenu (broj „Niti“ u traci),
  * najmanji razmak između početaka zahteva (`delay` — Pauza u podešavanjima projekta, ili Crawl-delay iz robots.txt),
  * prilagođavanje: na 429/503/508/509 ili prekid veze/timeout → poštuje Retry-After, prepolovi broj veza,
    udvostruči pauzu, sačeka i ponovi zahtev (najviše 2 puta); posle niza uspešnih zahteva postepeno vraća tempo,
  * ako server i posle najsporijeg tempa stalno javlja preopterećenje → domen se označi kao „blokiran“ i analiza
    se zaustavlja (aplikacija ne sme da bude uzrok pada sajta).
"""
import logging
import threading
import time
from urllib.parse import urlparse

import requests

fluxio_log = logging.getLogger("fluxio")

FLUXIO_OVERLOAD_CODES = {429, 503, 508, 509, 520, 521, 522, 524}
FLUXIO_MAX_DELAY = 8.0           # s — najsporiji tempo pri preopterećenju
FLUXIO_MAX_PAUSE = 120.0         # s — najduže čekanje posle 429/503 (Retry-After)
FLUXIO_RETRIES = 2               # ponovni pokušaji posle preopterećenja
FLUXIO_GIVE_UP = 6               # uzastopnih preopterećenja na najsporijem tempu → zaustavi

FLUXIO_POLITE = {"max_conn": 4, "delay": 0.0, "stop": lambda: False, "log": lambda m: None}
FLUXIO_GATES = {}
FLUXIO_GATES_LOCK = threading.Lock()


class FluxioStopped(requests.ConnectionError):
    """Zahtev nije poslat: korisnik je zaustavio analizu ili je server označen kao preopterećen."""


class FluxioGate:
    def __init__(self, host, max_conn, delay):
        self.host = host
        self.cond = threading.Condition()
        self.base_conn, self.base_delay = max(1, max_conn), max(0.0, delay)
        self.limit, self.delay = self.base_conn, self.base_delay
        self.active = 0
        self.next_at = 0.0
        self.pause_until = 0.0
        self.streak_bad = 0
        self.streak_ok = 0
        self.overloads = 0          # ukupno u ovoj analizi (za izveštaj u logu)
        self.blocked = False
        self.epoch = 0              # raste pri svakom usporavanju; zahtevi poslati pre toga ga ne pojačavaju

    def configure(self, max_conn, delay):
        with self.cond:
            self.base_conn, self.base_delay = max(1, max_conn), max(0.0, delay)
            self.limit, self.delay = self.base_conn, self.base_delay
            self.streak_bad = self.streak_ok = self.overloads = 0
            self.pause_until = 0.0
            self.blocked = False
            self.cond.notify_all()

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
                    return self.epoch
                self.cond.wait(min(wait, 0.5) if wait > 0 else 0.5)

    def release(self, status=None, retry_after=None, error=False, ticket=None):
        """Vraća koliko sekundi treba sačekati pre ponovnog pokušaja (0 = bez ponavljanja).
        ticket = epoch iz acquire(): odgovori na zahteve poslate PRE poslednjeg usporavanja (isti talas) se samo
        broje — ne usporavaju dalje, inače bi 8 istovremenih 508 odmah oborilo tempo na najsporiji."""
        msg = None
        with self.cond:
            self.active -= 1
            overload = error or status in FLUXIO_OVERLOAD_CODES
            wait = 0.0
            stale = overload and ticket is not None and ticket < self.epoch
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
                wait = min(FLUXIO_MAX_PAUSE, retry_after if retry_after else 2.0 * min(self.overloads, 10))
                self.pause_until = max(self.pause_until, time.monotonic() + wait)
                what = f"HTTP {status}" if status else "prekid veze / isteklo vreme"
                msg = (f"Server {self.host} javlja opterećenje ({what}) — usporavam: {self.limit} istovremeno, "
                       f"pauza {self.delay:.1f} s, čekam {wait:.0f} s.")
                if self.streak_bad >= FLUXIO_GIVE_UP:
                    self.blocked = True
                    msg = (f"Server {self.host} i dalje javlja preopterećenje i pri najsporijem tempu — analiza se "
                           f"zaustavlja da ne bi dodatno opteretila sajt. Pokušajte kasnije ili povećajte Pauzu.")
            else:
                self.streak_bad = 0
                self.streak_ok += 1
                if self.streak_ok >= 10 and (self.limit < self.base_conn or self.delay > self.base_delay):
                    self.streak_ok = 0
                    self.limit = min(self.base_conn, self.limit + 1)
                    self.delay = max(self.base_delay, self.delay / 2 if self.delay > 0.25 else 0.0)
            self.cond.notify_all()
        if msg and not stale:
            fluxio_log.warning(msg)
            try:
                FLUXIO_POLITE["log"](msg)
            except Exception:
                pass
        return wait if overload and not self.blocked else 0.0


def fluxio_gate(host):
    with FLUXIO_GATES_LOCK:
        g = FLUXIO_GATES.get(host)
        if g is None:
            g = FluxioGate(host, FLUXIO_POLITE["max_conn"], FLUXIO_POLITE["delay"])
            FLUXIO_GATES[host] = g
        return g


def fluxio_polite_begin(max_conn=4, delay=0.0, stop=lambda: False, log=lambda m: None):
    """Početak analize: novi tempo za sve domene (resetuje usporavanja iz prethodne analize)."""
    FLUXIO_POLITE.update(max_conn=max(1, int(max_conn)), delay=max(0.0, float(delay)), stop=stop, log=log)
    with FLUXIO_GATES_LOCK:
        for g in FLUXIO_GATES.values():
            g.configure(FLUXIO_POLITE["max_conn"], FLUXIO_POLITE["delay"])


def fluxio_polite_end():
    """Kraj analize: zaustavljanje više ne važi za pregled/preuzimanje slika koji dolaze posle."""
    FLUXIO_POLITE.update(stop=lambda: False, log=lambda m: None)


def fluxio_polite_delay(host, delay):
    """Npr. Crawl-delay iz robots.txt za jedan domen (ne smanjuje već veću pauzu)."""
    g = fluxio_gate(host)
    with g.cond:
        g.base_delay = max(g.base_delay, delay)
        g.delay = max(g.delay, delay)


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
            ticket = gate.acquire()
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
                                ticket=ticket)
            if wait and attempt < FLUXIO_RETRIES and method.upper() in ("GET", "HEAD"):
                r.close()
                continue
            return r
        return r
