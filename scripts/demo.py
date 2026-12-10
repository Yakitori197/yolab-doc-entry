"""Bootstrap the loopback demo, or check the index in the current environment."""

import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
HOST, PORT = "127.0.0.1", 8767


def serve():
    import uvicorn
    from entry.web import create_app

    class DemoServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets)
            if self.started:
                print(
                    f"開啟 http://{HOST}:{PORT} ，按 Enter 或 Ctrl+C 結束。", flush=True
                )

                def wait_for_enter():
                    try:
                        input()
                    except (EOFError, OSError):
                        return
                    self.should_exit = True

                Thread(target=wait_for_enter, daemon=True).start()

    server = DemoServer(
        uvicorn.Config(create_app(), host=HOST, port=PORT, access_log=False)
    )
    server.run()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT))
    if len(sys.argv) > 1 and sys.argv[1] != "--serve":
        import runpy

        runpy.run_path(str(ROOT / "scripts/preview.py"), run_name="__main__")
        return 0
    if "--serve" in sys.argv:
        from entry.web import SAMPLES

        if any(
            not (ROOT / "samples" / name).with_suffix(ext).is_file()
            for name, _ in SAMPLES.values()
            for ext in (".pdf", ".jpg")
        ):
            from entry.samples import generate

            generate(ROOT / "samples", 4218, 9)
        serve()
        return 0
    with socket.socket() as probe:
        try:
            probe.bind((HOST, PORT))
        except OSError:
            sys.exit(f"無法使用連接埠 {PORT}，請先關閉占用該埠的程式。")
    python = (
        ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    scratch = ROOT / ".tmp" / "runtime"
    scratch.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "TEMP": str(scratch),
        "TMP": str(scratch),
        "TMPDIR": str(scratch),
    }
    if not python.exists():
        subprocess.run(
            [sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True, env=env
        )
    subprocess.run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(ROOT / "requirements.txt"),
        ],
        check=True,
        env=env,
    )
    return subprocess.call([str(python), __file__, "--serve"], cwd=ROOT, env=env)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
    except subprocess.CalledProcessError:
        sys.exit("環境安裝未完成，請確認 Python 版本、網路及套件安裝訊息。")
