import argparse
import socket

from .agent import Agent, Options
from .media import dump
from .provider import APIError, settings


def main():
    parser = argparse.ArgumentParser(prog="patternagent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    chat = sub.add_parser("chat")
    chat.add_argument("--message", "-m", required=True)
    import json

    chat.add_argument("--criteria", type=json.loads)
    chat.add_argument("--image")
    chat.add_argument("--lock-image", action="store_true")
    chat.add_argument("--session-id")
    chat.add_argument("--model", default=settings()["model"])
    chat.add_argument("--variant", default="math")
    for k in ("calls", "tokens", "pdes"):
        chat.add_argument("--" + k, type=int, default=0, help="0 不另设上限")
    chat.add_argument("--cny", type=float, default=100)
    for name in ("status", "events", "pause", "stop", "resume", "history", "rename"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "rename":
            p.add_argument("title")
    for name in ("new", "sessions", "check", "usage", "recover"):
        sub.add_parser(name)
    p = sub.add_parser("serve")
    p.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    a = Agent()
    db = a.db
    c = args.cmd
    if c == "serve":
        import uvicorn

        from .api import create_app

        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", args.port))
            except OSError:
                s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        a.recover()
        print(f"PatternAgent http://127.0.0.1:{port}", flush=True)
        uvicorn.run(create_app(a), host="127.0.0.1", port=port, access_log=False)
        return
    if c == "chat":
        o = {k: vars(args)[k] for k in Options.model_fields}
        sid = args.session_id or a.create_session(args.message[:24])
        print("session", sid, flush=True)
        r = a.send(args.message, sid, args.image, o, background=True)
        print("job", r["id"], flush=True)
        import time

        while r["state"] in ("running", "pausing", "stopping"):
            time.sleep(0.25)
            r = db.job(r["id"])
        print(r["state"], r["answer"] or r["error"], dump(db.usage(r["id"])))
        return int(r["state"] not in ("verified", "done"))
    if c in ("pause", "stop", "resume"):
        result = a.control(args.id, c, background=False)
    else:
        result = {
            "new": db.new,
            "sessions": db.sessions,
            "check": a.provider.check,
            "usage": db.usage,
            "status": lambda: db.job(args.id),
            "events": lambda: db.events(args.id),
            "history": lambda: db.experiments(args.id),
            "rename": lambda: db.rename(args.id, args.title),
            "recover": a.recover,
        }[c]()
    print(dump(result))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, APIError, OSError) as e:
        raise SystemExit(str(e))
