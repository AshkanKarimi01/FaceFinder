"""
setup_bootstrap.py
Installs required libraries and launches the app.
Called by Setup_and_Run.bat after it locates Python.
Written in Python so there are no cmd.exe or PowerShell encoding issues.
"""
import sys
import os
import subprocess

ROOT    = os.path.dirname(os.path.abspath(__file__))
MIRROR  = "https://package-mirror.liara.ir/repository/pypi/simple"
REQ     = os.path.join(ROOT, "requirements.txt")
MAIN    = os.path.join(ROOT, "main.py")
MARKER  = os.path.join(ROOT, "python_path.txt")

SEP = "=" * 60

def run(*args):
    return subprocess.run(list(args), cwd=ROOT).returncode

def die(msg):
    print()
    print("[ERROR]", msg)
    print()
    input("Press Enter to close this window ...")
    sys.exit(1)

# ----------------------------------------------------------------
print()
print(SEP)
print(" My Face Sorter - Setup")
print(SEP)
print()
print(f"Python  : {sys.executable}")
print(f"Version : {sys.version.split()[0]}")
print()

# ----------------------------------------------------------------
# Step 1: upgrade pip quietly
print("[Step 1/2] Upgrading pip ...")
run(sys.executable, "-m", "pip", "install", "--upgrade", "pip",
    "--index-url", MIRROR, "--quiet")

# ----------------------------------------------------------------
# Step 2: install requirements (Liara mirror, fallback to PyPI)
print()
print("[Step 2/2] Installing required libraries from Liara mirror ...")
print("  (Falls back to PyPI automatically if the mirror is unreachable)")
print()

rc = run(sys.executable, "-m", "pip", "install",
         "-r", REQ, "--index-url", MIRROR)

if rc != 0:
    print()
    print("[Warning] Liara mirror failed. Retrying from main PyPI server ...")
    print()
    rc = run(sys.executable, "-m", "pip", "install", "-r", REQ)

if rc != 0:
    die("Library installation failed.\n"
        "Please check your internet connection and try again.")

# ----------------------------------------------------------------
# Save the Python executable path so Run_App.bat can find it later
try:
    with open(MARKER, "w", encoding="ascii", errors="replace") as f:
        f.write(sys.executable)
except Exception:
    pass   # non-fatal; Run_App.bat has its own fallback detection

# ----------------------------------------------------------------
print()
print(SEP)
print(" Setup complete!  Launching the app ...")
print(SEP)
print()
print("Note: the first launch may take extra time while the")
print("AI face-recognition models are downloaded (~37 MB).")
print("You can also download them from inside the app later.")
print()

rc = run(sys.executable, MAIN)

# Only keep the window open on error so the user can read the message
if rc != 0:
    print()
    print(f"[Warning] The app exited with code {rc}.")
    input("Press Enter to close this window ...")
