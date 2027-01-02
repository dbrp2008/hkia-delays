import unittest

from app.pool import ConnectionPool


class Connection:
    """Stands in for a database connection. It can be made to die."""

    def __init__(self):
        self.ran, self.dead, self.closed = [], False, False

    def run(self, sql):
        if self.dead:
            raise OSError("network error")
        self.ran.append(sql.split()[0])

    def close(self):
        self.closed = True
        if self.dead:
            raise OSError("network error")


class PoolTest(unittest.TestCase):
    def setUp(self):
        self.made = []

        def connect():
            self.made.append(Connection())
            return self.made[-1]

        self.pool = ConnectionPool(connect, keep=2)

    def test_a_connection_is_kept_and_used_again(self):
        first, kept = self.pool.begin()
        self.assertFalse(kept)
        self.pool.give_back(first)
        again, kept = self.pool.begin()
        self.assertTrue(kept)
        self.assertIs(again, first)
        self.assertEqual((len(self.made), first.ran), (1, ["BEGIN", "ROLLBACK", "BEGIN"]))

    def test_two_users_at_once_get_their_own(self):
        self.assertIsNot(self.pool.begin()[0], self.pool.begin()[0])

    def test_dead_connections_are_all_dropped_and_a_new_one_made(self):
        lent = [self.pool.begin()[0] for _ in range(2)]
        for connection in lent:
            self.pool.give_back(connection)
            connection.dead = True              # the database went to sleep
        fresh, kept = self.pool.begin()
        self.assertFalse(kept)
        self.assertNotIn(fresh, lent)
        self.assertEqual([c.closed for c in lent], [True, True])
        self.assertEqual(self.pool.idle, [])

    def test_only_so_many_are_kept(self):
        lent = [self.pool.begin()[0] for _ in range(3)]
        for connection in lent:
            self.pool.give_back(connection)
        self.assertEqual([c.closed for c in lent], [False, False, True])

    def test_a_connection_with_trouble_is_not_kept(self):
        broken, _ = self.pool.begin()
        self.pool.give_back(broken, broken=True)
        died, _ = self.pool.begin()
        died.dead = True                        # it fails as its transaction is ended
        self.pool.give_back(died)
        self.assertEqual((broken.closed, died.closed, self.pool.idle), (True, True, []))


if __name__ == "__main__":
    unittest.main()
