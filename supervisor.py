#!/usr/bin/env python3
"""مشرف نعناع: يشغّل الخادم، يحدّث ذاتيًا من GitHub، ويتراجع عند الفشل.
البيانات والجلسات في app/data (خارج Git) فلا تمسها التحديثات.
لا تثبيت أدوات خارجية ولا نشر/إرسال/شراء هنا إطلاقًا."""
import hashlib, json, os, py_compile, subprocess, sys, threading, time, urllib.request
import packages as pkgcat
from pathlib import Path

REPO = Path(__file__).resolve().parent
DATA = Path(os.environ.get("NAANAA_DATA", REPO / "app" / "data"))
LOG_FILE = DATA / "update-log.json"
CONFIG = Path.home() / ".naanaa" / "config.json"
INTERVAL = int(os.environ.get("NAANAA_UPDATE_INTERVAL", "180"))
PACKAGE_INTERVAL = int(os.environ.get("NAANAA_PACKAGE_INTERVAL", str(7*24*3600)))
PORT = os.environ.get("PORT", "8765")
BRANCH = os.environ.get("NAANAA_BRANCH", "main")

def log(kind, detail):
    DATA.mkdir(parents=True, exist_ok=True)
    try: rows = json.loads(LOG_FILE.read_text(encoding="utf-8"))
    except Exception: rows = []
    rows.append({"time": int(time.time()), "kind": kind, "detail": str(detail)[:500]})
    tmp = LOG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows[-100:], ensure_ascii=False), encoding="utf-8")
    tmp.replace(LOG_FILE)
    print(f"[naanaa-update] {kind}: {detail}", flush=True)

def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return r

def head(repo): return git(repo, "rev-parse", "HEAD").stdout.strip()
def remote_head(repo):
    git(repo, "fetch", "--quiet", "origin", BRANCH)
    return git(repo, "rev-parse", f"origin/{BRANCH}").stdout.strip()
def dirty(repo): return bool(git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip())

def compile_check(repo):
    for f in [repo/"app/server.py", repo/"app/naanaa_core.py", repo/"supervisor.py", repo/"packages.py"]:
        if f.exists(): py_compile.compile(str(f), doraise=True)

def check_and_update(repo=REPO, restart=None, healthy=None):
    """يرجع: none|updated|rollback|skipped. restart()/healthy() قابلان للحقن للاختبار."""
    restart = restart or (lambda: None); healthy = healthy or (lambda: True)
    try: new = remote_head(repo)
    except Exception as e: log("check_failed", f"تعذر فحص GitHub: {e}"); return "skipped"
    old = head(repo)
    if new == old: return "none"
    if dirty(repo):
        log("skipped", "يوجد تعديل محلي غير محفوظ، أجلت التحديث حتى لا أضيعه"); return "skipped"
    log("update_found", f"نسخة جديدة {new[:7]} بدل {old[:7]}، أحدث تلقائيًا")
    try:
        git(repo, "pull", "--ff-only", "--quiet", "origin", BRANCH)
        compile_check(repo); restart()
        if not healthy(): raise RuntimeError("الخادم لم يجتز فحص الصحة بعد التحديث")
    except Exception as e:
        log("rollback", f"فشل التحديث ({e})، أتراجع للنسخة السابقة {old[:7]}")
        git(repo, "reset", "--hard", "--quiet", old)
        try: restart()
        except Exception: pass
        return "rollback"
    log("updated", f"اكتمل التحديث إلى {new[:7]} وأعيد تشغيل الخادم، البيانات والجلسات محفوظة")
    return "updated"

PACKAGE_STATE = DATA / "package-update.json"
def package_due(now_ts=None, interval=None):
    now_ts = int(now_ts or time.time()); interval = PACKAGE_INTERVAL if interval is None else interval
    try: last = int(json.loads(PACKAGE_STATE.read_text(encoding="utf-8")).get("last_attempt", 0))
    except Exception: last = 0
    return last > 0 and now_ts - last >= interval

def run_package_update(server=None):
    """تحديث دوري آمن لكل الحزم مع تسجيل؛ فشل الاختياري لا يكسر الخادم."""
    DATA.mkdir(parents=True, exist_ok=True)
    PACKAGE_STATE.write_text(json.dumps({"last_attempt": int(time.time())}), encoding="utf-8")
    log("packages_start", "بدأ التحديث الدوري الآمن لكل حزم نعناع المفتوحة المصدر")
    result = pkgcat.update_all(log=log)
    if server is not None and not server.healthy(tries=6):
        log("packages_health", "الخادم لم يرد بعد تحديث الحزم، أعيد تشغيله")
        server.start()
    log("packages_done", "اكتمل التحديث الدوري للحزم" if result["ok"] else "اكتملت المحاولة مع تعذر بعض الحزم، التفاصيل في السجل")
    return result

def load_config():
    cfg = {}
    if CONFIG.exists():
        try: cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        except Exception: cfg = {}
    email = os.environ.get("NAANAA_EMAIL") or cfg.get("email", "")
    code = os.environ.get("NAANAA_INBOX_CODE") or cfg.get("inbox_code", "")
    if (not email or not code) and sys.stdin.isatty():
        print("إعداد لمرة واحدة فقط، سيحفظ خارج المستودع في جهازك:")
        email = email or input("Email: ").strip()
        if not code:
            import getpass; code = getpass.getpass("Inbox code: ").strip()
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps({"email": email, "inbox_code": code}), encoding="utf-8")
        try: os.chmod(CONFIG, 0o600)
        except Exception: pass
    return email, code

class Server:
    def __init__(self, email, code):
        self.env = {**os.environ, "NAANAA_EMAIL": email, "NAANAA_INBOX_CODE": code, "PORT": PORT}
        self.proc = None
    def start(self):
        self.stop()
        self.proc = subprocess.Popen([sys.executable, str(REPO/"app/server.py")], cwd=REPO, env=self.env)
    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=5)
            except Exception: self.proc.kill()
        self.proc = None
    def healthy(self, tries=30):
        for _ in range(tries):
            if self.proc and self.proc.poll() is not None: return False
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=2) as r:
                    if r.status == 200: return True
            except Exception: time.sleep(0.5)
        return False

def self_hash():
    try: return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    except Exception: return ""

def main():
    DATA.mkdir(parents=True, exist_ok=True)
    pidfile = DATA / "supervisor.pid"
    if pidfile.exists():
        try:
            old = int(pidfile.read_text()); os.kill(old, 0)
            print("نعناع يعمل بالفعل، لن أشغل نسخة ثانية."); return
        except Exception: pass
    pidfile.write_text(str(os.getpid()))
    if subprocess.run(["sh","-c","command -v termux-wake-lock"], capture_output=True).returncode == 0:
        subprocess.run(["termux-wake-lock"], capture_output=True)
    email, code = load_config()
    server = Server(email, code); server.start()
    print(f"نعناع يعمل: http://localhost:{PORT} — تحديث ذاتي كل {INTERVAL} ثانية من GitHub", flush=True)
    log("started", f"بدأ المشرف والخادم، النسخة {head(REPO)[:7] if (REPO/'.git').exists() else 'محلية'}")
    before = self_hash(); last = 0; pkg_thread = None
    if not PACKAGE_STATE.exists():
        PACKAGE_STATE.write_text(json.dumps({"last_attempt": int(time.time())}), encoding="utf-8")
    try:
        while True:
            time.sleep(5)
            if server.proc and server.proc.poll() is not None:
                log("server_restart", "توقف الخادم فأعدت تشغيله تلقائيًا"); server.start()
            if package_due() and (pkg_thread is None or not pkg_thread.is_alive()):
                pkg_thread = threading.Thread(target=run_package_update, args=(server,), daemon=True); pkg_thread.start()
            if time.time() - last >= INTERVAL and (REPO/".git").exists():
                last = time.time()
                check_and_update(REPO, restart=server.start, healthy=server.healthy)
                if self_hash() != before:  # المشرف نفسه تحدث: أعد تشغيله بالنسخة الجديدة
                    server.stop(); os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve())])
    except KeyboardInterrupt:
        server.stop()

if __name__ == "__main__": main()
