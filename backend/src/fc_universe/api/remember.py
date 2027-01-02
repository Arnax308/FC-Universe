"""Keeping the answers that take long to work out until something in the database changes."""

import json
import logging
import threading
from collections import OrderedDict
from functools import wraps
from weakref import WeakKeyDictionary

from fastapi import Response
from fastapi.encoders import jsonable_encoder
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

KEEP = 200  # answers


class Memory:
    """The answers given from one database, as the JSON that was sent."""

    def __init__(self, engine: Engine):
        # SQLite tells a connection when anyone else, another program included, has changed the database
        self.watch = engine.raw_connection()
        self.lock = threading.Lock()
        self.version = None
        self.answers: OrderedDict[tuple, bytes] = OrderedDict()

    def current(self) -> OrderedDict[tuple, bytes]:
        """The answers that still hold."""
        connection = self.watch.driver_connection
        version = connection.execute("PRAGMA data_version").fetchone()[0], connection.total_changes
        if version != self.version:
            self.version, self.answers = version, OrderedDict()
        return self.answers


_memories: WeakKeyDictionary[Engine, Memory] = WeakKeyDictionary()
_lock = threading.Lock()


def _memory(db: Session) -> Memory:
    with _lock:
        engine = db.get_bind()
        if engine not in _memories:
            _memories[engine] = Memory(engine)
        return _memories[engine]


def remembered(register):
    """``@remembered(router.get("/..."))``: answers the same question again without working it out,
    for as long as the database stays as it was. Only for answers that come from the database alone."""
    def use(endpoint):
        @wraps(endpoint)
        def answer(**asked):
            memory = _memory(asked["db"])
            question = endpoint, *((k, tuple(v) if isinstance(v, list) else v)
                                   for k, v in sorted(asked.items()) if k != "db")
            with memory.lock:
                answers = memory.current()
                body = answers.get(question)
                if body:
                    answers.move_to_end(question)
            if not body:
                body = json.dumps(endpoint(**asked), default=jsonable_encoder, ensure_ascii=False,
                                  allow_nan=False, separators=(",", ":")).encode()
                with memory.lock:
                    answers[question] = body  # thrown away with the rest if the database changed meanwhile
                    while len(answers) > KEEP:
                        answers.popitem(last=False)
            return Response(body, media_type="application/json")

        register(answer)
        return endpoint
    return use
