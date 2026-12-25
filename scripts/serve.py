"""만든 사이트를 이 컴퓨터에서 열어 본다: python scripts/serve.py [포트] → http://127.0.0.1:8765/"""
import functools
import http.server
import sys
import time
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".webp": "image/webp", ".ics": "text/calendar"}

    broken = {}  # 깨진 답 시험용: {주소에 든 글: 상태 번호, 또는 200 자리에 보낼 엉뚱한 글}

    slow = {}  # 느린 망 시험용: {주소에 든 글: 늦출 초}

    dead = False  # 끊긴 망 시험용: 답 없이 연결을 닫는다. 브라우저의 오프라인 흉내는 서비스 워커의 요청까지 끊지 못한다
    hits = 0
    asked = []  # 받은 주소 전부. 번호가 서버로 오지 않는지 시험에서 본다

    def do_GET(self):
        Handler.asked.append(self.path)
        time.sleep(max((s for k, s in self.slow.items() if k in self.path), default=0))
        if self.dead:
            self.close_connection = True
            return
        Handler.hits += 1
        bad = next((v for k, v in self.broken.items() if k in self.path), None)
        if bad:
            body = b"" if isinstance(bad, int) else bad.encode()
            self.send_response(bad if isinstance(bad, int) else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        try:
            super().do_GET()
        except ConnectionError:
            pass  # 기다리다 떠난 손님

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # 고친 것이 바로 보이고, 느린 망 시험이 브라우저 보관본에 속지 않게
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        """없는 주소면 배포했을 때처럼 404.html을 보여 준다."""
        if code != 404 or not (SITE / "404.html").exists():
            return super().send_error(code, message, explain)
        body = (SITE / "404.html").read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, *a):
        pass


def serve(port=0):
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(SITE)))


if __name__ == "__main__":
    srv = serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    print(f"http://127.0.0.1:{srv.server_address[1]}/ (멈추려면 Ctrl+C)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
