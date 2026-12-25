"""The Windows branch of the plan lock, with a stand-in msvcrt."""

import io
import unittest
from unittest import mock

import support  # noqa: F401 - sets the import path

import pvstore


class WindowsLockTest(unittest.TestCase):
    def test_locks_and_unlocks_without_fcntl(self) -> None:
        fake = mock.Mock(LK_LOCK=1, LK_UNLCK=0)
        handle = mock.Mock(spec=io.StringIO, fileno=mock.Mock(return_value=7))
        with mock.patch.object(pvstore, "fcntl", None), mock.patch.object(pvstore, "msvcrt", fake, create=True):
            pvstore._lock(handle)
            pvstore._unlock(handle)
        self.assertEqual(fake.locking.call_args_list, [mock.call(7, 1, 1), mock.call(7, 0, 1)])


if __name__ == "__main__":
    unittest.main()
