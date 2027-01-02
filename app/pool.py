"""Database connections kept open between requests, so most don't have to connect.

Connecting is slow: it has to set up encryption and log in. But Neon closes
connections when the database goes to sleep, and a closed one only shows when
it is next used. So the first statement on a kept connection is also its test.

A connection is lent to one user at a time, because it can't be shared.
"""
import threading

KEEP = 2    # more than this are closed after use


class ConnectionPool:
    def __init__(self, connect, keep=KEEP):
        """connect() opens a new connection."""
        self.connect, self.keep = connect, keep
        self.idle = []                      # open and not in use
        self.lock = threading.Lock()        # requests arrive on several threads

    def begin(self):
        """Lend a connection with a read-only transaction started on it.

        Returns (connection, True if it was a kept one).
        """
        with self.lock:
            connection = self.idle.pop() if self.idle else None
        if connection is not None:
            try:
                connection.run("BEGIN READ ONLY")
                return connection, True
            except Exception:
                # Most likely the database has slept, so the other kept ones are
                # closed too. Nothing was sent yet, so it is safe to start again.
                with self.lock:
                    others, self.idle = self.idle, []
                for dead in (connection, *others):
                    close(dead)
        connection = self.connect()
        connection.run("BEGIN READ ONLY")
        return connection, False

    def give_back(self, connection, broken=False):
        """End the transaction and keep the connection, unless something went wrong.

        The transaction must end: one left open keeps the database awake.
        """
        if not broken:
            try:
                connection.run("ROLLBACK")      # nothing was written
            except Exception:
                broken = True
        if not broken:
            with self.lock:
                if len(self.idle) < self.keep:
                    self.idle.append(connection)
                    return
        close(connection)


def close(connection):
    try:
        connection.close()
    except Exception:       # closing a connection that is already dead raises
        pass
