"""Exercise real desktop window, navigation, renderer JS and portable localStorage. No remote sites."""
import ctypes as C
from ctypes import wintypes as W
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os, secrets, subprocess as sp, tempfile, threading, time
def check_gui(root):
    u=C.WinDLL('user32',use_last_error=True);cb=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    u.EnumWindows.argtypes=[cb,W.LPARAM];u.IsWindowVisible.argtypes=[W.HWND]
    u.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
    u.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    u.EnumChildWindows.argtypes=[W.HWND,cb,W.LPARAM]
    u.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    u.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
    def window_text(h):
        buf=C.create_unicode_buffer(2048)
        u.GetWindowTextW(h,buf,len(buf))
        return buf.value
    def report(h):
        cls=C.create_unicode_buffer(256);u.GetClassNameW(h,cls,len(cls))
        parts=[cls.value,window_text(h)]
        if cls.value=='#32770':
            @cb
            def child(ch,_):
                if msg:=window_text(ch):parts.append(msg[:600])
                return True
            u.EnumChildWindows(h,child,0)
        return tuple(parts)
    hits=[]
    secret=secrets.token_hex(8); page='/'+secret
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            if self.path!=page:self.send_error(404);return
            hits.append(time.monotonic())
            body=f"""<!doctype html><meta charset=utf-8><title>loading</title><h1>Portable render test</h1><script>
            let i=Number(localStorage.getItem('n')||0)+1;localStorage.setItem('n',String(i));
            requestAnimationFrame(()=>requestAnimationFrame(()=>document.title='LB-{secret}-'+i));
            </script>""".encode()
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as serv,tempfile.TemporaryDirectory(prefix='lb-cwd-') as unrelated:
        threading.Thread(target=serv.serve_forever,daemon=True).start()
        try:
            for i in (1,2):
                previous_hits=len(hits);seen=set()
                proc=sp.Popen([str(root/'bin'/'ladybird.exe'),f'http://127.0.0.1:{serv.server_port}{page}'],cwd=unrelated)
                try:
                    deadline=time.monotonic()+100; good=[]
                    @cb
                    def each(h,_):
                        owner=W.DWORD();u.GetWindowThreadProcessId(h,C.byref(owner))
                        if owner.value==proc.pid and u.IsWindowVisible(h):
                            desc=report(h)
                            if len(seen)<40:seen.add(desc)
                            if f'LB-{secret}-{i}' in desc[1]:good.append(h)
                        return True
                    while time.monotonic()<deadline and proc.poll() is None and not good:
                        u.EnumWindows(each,0);time.sleep(.25)
                    if not good:
                        profile_files=[str(p.relative_to(root)) for p in (root/'Data').rglob('*') if p.is_file()][:20]
                        raise RuntimeError(f'No JS-rendered visible window on launch {i}; exit={proc.poll()}; '
                                           f'page requests={len(hits)-previous_hits}; windows={sorted(seen)!r}; profile files={profile_files!r}')
                    u.PostMessageW(good[0],0x10,0,0)
                    if proc.wait(timeout=25)!=0:raise RuntimeError('Browser exited uncleanly')
                finally:
                    if proc.poll() is None:
                        sp.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True)
                        proc.wait(timeout=10)
                if i==1:
                    if not any((root/'Data'/'Storage').rglob('*')):raise RuntimeError('No portable profile created')
                    dest=root.with_name('Renamed Portable');root.rename(dest);root=dest
        finally:serv.shutdown()
