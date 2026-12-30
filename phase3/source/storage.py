import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .media import dump
from .provider import PRICES, ROOT, cost


def uid():
    return uuid4().hex[:16]


class BudgetError(Exception):
    pass


class Store:
    ceiling = 100.0

    def __init__(self, root=ROOT / "results"):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True, parents=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,title TEXT,created REAL);
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,sid TEXT,created REAL,state TEXT,
              question TEXT,image TEXT,opts TEXT,messages TEXT,answer TEXT,error TEXT,progress TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS active ON jobs(sid)
              WHERE state IN ('running','pausing','stopping','paused');
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,job TEXT,ts REAL,kind TEXT,data TEXT);
            CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY,job TEXT,sid TEXT,ts REAL,
              call_id TEXT,idx INTEGER,data TEXT,UNIQUE(job,call_id,idx));
            CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY,job TEXT,tokens INTEGER,cny REAL,
              reserved INTEGER);
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.root / "agent.sqlite", timeout=20)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def rows(self, sql, *args):
        with self.db() as db:
            rows = [dict(x) for x in db.execute(sql, args)]
        for row in rows:
            for k in ("data", "messages", "opts"):
                if k in row:
                    row[k] = json.loads(row[k])
        return rows

    def new(self, title="新研究"):
        sid = uid()
        with self.db() as db:
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (sid, title, time.time()))
        return sid

    def sessions(self):
        return self.rows("SELECT * FROM sessions ORDER BY created DESC")

    def rename(self, sid, title):
        with self.db() as db:
            db.execute("UPDATE sessions SET title=? WHERE id=?", (title, sid))

    def job(self, j):
        rows = self.rows("SELECT * FROM jobs WHERE id=?", j)
        if not rows:
            raise ValueError("任务不存在")
        return rows[0]

    def start(self, sid, q, image, opts, messages):
        j = uid()
        with self.db() as db:
            if not db.execute("SELECT 1 FROM sessions WHERE id=?", (sid,)).fetchone():
                raise ValueError("会话不存在")
            try:
                db.execute(
                    "INSERT INTO jobs VALUES(?,?,?,'running',?,?,?,?,'','','')",
                    (j, sid, time.time(), q, image, dump(opts), dump(messages)),
                )
            except sqlite3.IntegrityError:
                raise ValueError("请先结束当前会话中的任务") from None
        return j

    def update(self, j, **kw):
        if not set(kw) <= set(["messages", "state", "answer", "error", "progress"]):
            raise ValueError("不支持的字段")
        with self.db() as db:
            db.execute(
                "UPDATE jobs SET " + ",".join(k + "=?" for k in kw) + " WHERE id=?",
                (*kw.values(), j),
            )

    def transition(self, j, states, new):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            r = db.execute("SELECT state FROM jobs WHERE id=?", (j,)).fetchone()
            if not r or r[0] not in states:
                raise ValueError("当前状态不支持该操作")
            db.execute('UPDATE jobs SET state=?,error="" WHERE id=?', (new, j))

    def log(self, j, kind, data):
        with self.db() as db:
            db.execute(
                "INSERT INTO events(job,ts,kind,data) VALUES(?,?,?,?)",
                (j, time.time(), kind, dump(data)),
            )

    def events(self, j):
        return self.rows("SELECT * FROM events WHERE job=? ORDER BY id", j)

    def experiments(self, sid):
        return self.rows("SELECT * FROM experiments WHERE sid=? ORDER BY ts", sid)

    def save(self, j, sid, call, idx, meta, stamp):
        with self.db() as db:
            db.execute(
                "INSERT INTO experiments VALUES(?,?,?,?,?,?,?)",
                (meta["id"], j, sid, time.time(), call, idx, dump(meta)),
            )

            db.execute(
                "INSERT INTO events(job,ts,kind,data) VALUES(?,?,?,?)",
                (j, time.time(), "sealed", dump(stamp)),
            )

    def usage(self, j=None):
        return self.rows(
            "SELECT count(*) calls,coalesce(sum(tokens),0) tokens,coalesce(sum(cny),0) cny,coalesce(sum(reserved),0) pending FROM usage"
            + (" WHERE job=?" if j else ""),
            *([j] if j else []),
        )[0]

    def reserve(self, j, payload, opts):
        # Conservative byte-based estimate with chat format overhead.
        n = len(dump(payload).encode()) + 1024 + 32 * len(payload["messages"])
        _, inp, out = PRICES[payload["model"]]
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            u = self.usage(j)
            if opts["calls"] and u["calls"] >= opts["calls"]:
                raise BudgetError("已达请求次数上限")
            money = min(opts["cny"] - u["cny"], self.ceiling - self.usage()["cny"])
            limit = min(payload["max_tokens"], int((money * 1e6 - n * inp) / out))
            if opts["tokens"]:
                limit = min(limit, opts["tokens"] - u["tokens"] - n)
            if limit < 128:
                raise BudgetError("剩余费用或 Token 不足以预留本轮请求")
            payload["max_tokens"] = limit
            return db.execute(
                "INSERT INTO usage(job,tokens,cny,reserved) VALUES(?,?,?,1)",
                (j, n + limit, (n * inp + limit * out) / 1e6),
            ).lastrowid

    def settle(self, rid, model, u):
        with self.db() as db:
            db.execute(
                "UPDATE usage SET tokens=?,cny=?,reserved=0 WHERE id=?",
                (u["total_tokens"], cost(model, u), rid),
            )
