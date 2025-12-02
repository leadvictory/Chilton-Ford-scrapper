# runner.py
import signal
import os, sys, time, random, subprocess, logging

SLEEP_BASE = 60
SLEEP_MAX = 15 * 60
BACKOFF_FACTOR = 2
MAX_BACKOFF_STEPS = 6
JITTER = 0.25

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def supervisor():
    attempt = 0
    last_ctrl_c = 0.0
    while True:
        logging.info("Launching worker attempt #%s…", attempt + 1)

        # IMPORTANT: start_new_session=True isolates the worker from Ctrl+C
        p = subprocess.Popen(
            [sys.executable, __file__, "--worker"],
            start_new_session=True  # posix: setsid(); windows: new process group
        )

        try:
            code = p.wait()
        except KeyboardInterrupt:
            now = time.time()
            # double Ctrl+C within 2s => exit supervisor for real
            if now - last_ctrl_c < 2.0:
                logging.warning("CTRL+C pressed twice — exiting supervisor.")
                _terminate_child_tree(p)
                sys.exit(130)
            last_ctrl_c = now
            logging.warning("CTRL+C: restarting worker (press again quickly to exit).")
            _terminate_child_tree(p)
            attempt = 0  # reset backoff on manual restart
            continue  # immediately relaunch worker

        if code == 0:
            logging.info("Worker finished successfully. Exiting.")
            sys.exit(0)

        # worker failed -> backoff + retry
        attempt += 1
        backoff_step = min(attempt - 1, MAX_BACKOFF_STEPS)
        base = min(SLEEP_BASE * (BACKOFF_FACTOR ** backoff_step), SLEEP_MAX)
        delay = int(base + random.uniform(-base * JITTER, base * JITTER))
        delay = max(delay, 5)
        try:
            logging.warning("Worker exit code %s. Sleeping %ss before retry…", code, delay)
            time.sleep(delay)
        except KeyboardInterrupt:
            # Same semantics during sleep
            now = time.time()
            if now - last_ctrl_c < 2.0:
                logging.warning("CTRL+C pressed twice — exiting supervisor.")
                sys.exit(130)
            last_ctrl_c = now
            logging.warning("CTRL+C: skipping backoff and restarting worker.")
            # loop continues -> relaunch immediately


def _terminate_child_tree(p: subprocess.Popen, timeout=10):
    """Best-effort, cross-platform worker shutdown."""
    try:
        if os.name == "posix":
            # kill the whole process group started by the worker
            os.killpg(p.pid, signal.SIGTERM)
        else:
            # Windows fallback
            p.terminate()
    except Exception:
        pass

    # wait a bit, then hard-kill if needed
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(p.pid, signal.SIGKILL)
            else:
                p.kill()
        except Exception:
            pass
        try:
            p.wait(timeout=3)
        except Exception:
            pass

def worker():
    # import here so the parent process never loads requests/Playwright/etc.
    from crawler import GaleAutomation  # adjust import
    import json, logging, os

    # ---- build a brand-new session each time, no env proxies ----
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    def new_session():
        s = requests.Session()
        s.trust_env = False  # ignore HTTP(S)_PROXY and friends
        s.headers["Connection"] = "close"  # avoid reusing possibly-stale keep-alive sockets
        retry = Retry(
            total=5, connect=5, read=5, backoff_factor=0.8,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods={"HEAD", "GET", "OPTIONS", "POST"}
        )
        adapter = HTTPAdapter(pool_connections=4, pool_maxsize=20, max_retries=retry)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        return s

    def run_once():
        gale = None
        try:
            gale = GaleAutomation(
                os.environ.get("LOGIN_URL"),
                os.environ.get("PASSWORD"),
                os.environ.get("YEAR"),
                os.environ.get("MAKE"),
                os.environ.get("MODEL"),
                os.environ.get("TOC_URL"),
                session_factory=new_session,   # <— pass factory if your class supports it
            )

            # your original pipeline here — unchanged
            gale.login()
            gale.set_selectors()
            gale.download_toc_json()

            if not os.path.exists("articles_json_data.json"):
                gale.find_all_articles(gale.manual_toc)

                last_idx = 0
                if os.path.exists("current_crawled_index.txt"):
                    if os.path.exists("articles_json_data_temp.json"):
                        with open("articles_json_data_temp.json", "r", encoding="utf-8") as f:
                            gale.articles = json.load(f)
                    with open("current_crawled_index.txt", "r", encoding="utf-8") as f:
                        s = f.read().strip()
                        last_idx = int(s) if s else 0

                gale.generate_children_toc_html(last_finished_index=last_idx)
                with open("articles_json_data_temp.json", "w", encoding="utf-8") as f:
                    json.dump(gale.articles, f, ensure_ascii=False)

            if os.path.exists("articles_json_data.json"):
                with open("articles_json_data.json", "r", encoding="utf-8") as f:
                    gale.articles = json.load(f)

                if gale.generate_article_content():
                    gale.generate_index_page(gale.manual_toc)
                    gale.fix_broken_links()
                    gale.handle_broken_hyperlinks()
                    gale.download_and_convert_images()
                    logging.info("All process completed successfully!")
                    return 0

            logging.warning("Run incomplete; exiting non-zero for supervisor retry.")
            return 2
        finally:
            # HARD cleanup so nothing leaks between attempts
            try:
                if gale and hasattr(gale, "close"):
                    gale.close()  # ensure this closes browser & session
            except Exception:
                pass

    code = run_once()
    sys.exit(code)

if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker()
    else:
        supervisor()
