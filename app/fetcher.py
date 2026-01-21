import time
import random
import requests
from .config import CrawlConfig

class Fetcher:
    def __init__(self, cfg: CrawlConfig):
        self.cfg = cfg
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": cfg.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ja,en-US;q=0.8,en;q=0.6",
        })

    def _sleep(self) -> None:
        time.sleep(self.cfg.delay_sec + random.random() * self.cfg.jitter_sec)

    def get_html(self, url: str) -> tuple[int, str]:
        last_err: Exception | None = None

        for attempt in range(self.cfg.max_retries + 1):
            t0 = time.time()
            try:
                print(f"[fetch] start attempt={attempt+1}/{self.cfg.max_retries+1} url={url}")
                self._sleep()

                r = self.session.get(url, timeout=self.cfg.timeout_sec)
                r.encoding = r.apparent_encoding or r.encoding

                elapsed = time.time() - t0
                print(f"[fetch] done  status={r.status_code} sec={elapsed:.2f} url={url}")
                return r.status_code, r.text

            except Exception as e:
                elapsed = time.time() - t0
                last_err = e
                print(f"[fetch] fail  sec={elapsed:.2f} url={url} err={e}")

                if attempt >= self.cfg.max_retries:
                    break

        raise RuntimeError(f"fetch failed: url={url}, err={last_err}")
