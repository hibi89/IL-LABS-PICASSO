"""Desktop shell for the packaged local application. No Windows service or network listener."""
import argparse
import ctypes
import logging
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser

from src.app import serve


def main():
    p = argparse.ArgumentParser(description="IL LABS RuleLens")
    p.add_argument("--test-home", type=Path, help="Separate local store for acceptance; no browser launch")
    opts = p.parse_args()
    logging.disable(logging.CRITICAL)
    home = opts.test_home or Path(os.environ["LOCALAPPDATA"]) / "IL-LABS" / "RuleLens" / "data"
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    root.title("IL LABS  ·  RuleLens")
    root.resizable(False, False)
    root.configure(bg="white")
    root.iconbitmap(default=str(Path(__file__).with_name("RuleLens.ico")))
    guide = Path(sys.executable).with_name("Guide.html")
    jobs = queue.Queue()
    endpoint = {}
    def started(url, server):
        jobs.put(("ready", (url, server)))
    def run():
        try:
            serve(home, 0, notify=started)
        except Exception:
            jobs.put(("error", None))
        finally:
            jobs.put(("end", None))

    def open_browser():
        try:
            if webbrowser.open(endpoint["url"], new=2):
                return
        except OSError:
            pass
        messagebox.showinfo("브라우저 열기", "아래 주소를 이 PC의 브라우저에 입력하세요.\n"+endpoint["url"], parent=root)

    def open_guide():
        try:
            os.startfile(guide)
        except OSError:
            messagebox.showinfo("사용 안내", "납품본의 Guide.html을 브라우저로 열어 주세요.", parent=root)
    def finish():
        if endpoint.get("closing"):
            return
        if endpoint and not messagebox.askokcancel("RuleLens 종료", "저장하지 않은 작업은 사라집니다.\n업무 화면에서 로그아웃하고 백업 확인을 마쳤나요?", parent=root):
            return
        endpoint["closing"] = True
        root.withdraw()
        if "server" in endpoint:
            srv = endpoint["server"]
            # Stop admitting work first, then let queued requests finish in their transaction.
            def stop():
                srv.close()
                srv.task_dispatcher.shutdown(cancel_pending=False, timeout=30)
                for channel in list(srv._map.values()):
                    channel.close()
            threading.Thread(target=stop, daemon=True).start()
        else:
            root.quit()

    root.protocol("WM_DELETE_WINDOW", finish)
    fmt = dict(bg="white", anchor="w", justify="left")
    dark = "#101c34"
    tk.Label(root, text="IL LABS     /     사내 규정", fg="#435676", font=("Malgun Gothic",10,"bold"), **fmt).pack(fill="x",padx=28,pady=(22,5))
    tk.Label(root, text="RuleLens", fg=dark, font=("Segoe UI",24,"bold"), **fmt).pack(fill="x",padx=26)
    tk.Label(root, text="이 PC에서만 실행 중입니다.\n자리를 비우기 전에 업무 화면에서 로그아웃하세요.",
             fg=dark, font=("Malgun Gothic",10), **fmt).pack(fill="x",padx=28,pady=(8,3))
    status = tk.Label(root, text="", fg="#627089", font=("Segoe UI",10), **fmt)
    status.pack(fill="x",padx=28,pady=(0,16))
    controls = tk.Frame(root,bg="white")
    controls.pack(fill="x",padx=28,pady=(0,26))
    for title,cmd,primary in [("업무 화면 열기",open_browser,True),("사용 안내",open_guide,False),("종료",finish,False)]:
        tk.Button(controls, text=title, command=cmd, relief="flat", cursor="hand2",
                  font=("Malgun Gothic",10,"bold"), padx=15, pady=7,
                  bg=dark if primary else "#eef2f7",fg="white" if primary else dark).pack(side="left",padx=(0,7))

    def poll():
        while not jobs.empty():
            kind, data=jobs.get_nowait()
            if kind=="ready":
                url, server=data
                endpoint.update(url=url, server=server)
                status.config(text=url)
                if opts.test_home:
                    (home/"local.port").write_text(str(server.effective_port), encoding="ascii")
                else:
                    root.deiconify()
                    root.after(100,open_browser)
            elif kind=="error" and not opts.test_home and not endpoint.get("closing"):
                messagebox.showerror("RuleLens", "실행 상태와 저장소를 확인하세요.\n이미 실행 중이라면 기존 창에서 업무 화면을 여세요.",parent=root)
            elif kind=="end":
                root.quit()
                return
        root.after(120,poll)

    threading.Thread(target=run,daemon=True).start()
    root.after(50,poll)
    root.mainloop()
    root.destroy()


if __name__=="__main__":
    main()
