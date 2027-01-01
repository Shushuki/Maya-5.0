"""Without a headset, a TV or Maya's own echo must not count as the user. Made levels only."""
import unittest
import conftest
import realtime


def learn(echo, hers=2000, back=500):
    now = 10.0
    for i in range(echo.LEARN):
        echo.out(hers, now + i * 0.02)
        echo.user(back, now + i * 0.02)
    return now + echo.LEARN * 0.02


class Room(unittest.TestCase):
    def test_maya_echo_is_not_the_user(self):
        echo = realtime.Echo()
        now = learn(echo)
        echo.out(2000, now)
        self.assertFalse(echo.user(520, now))
        self.assertFalse(echo.user(700, now))

    def test_a_tv_near_the_echo_is_not_the_user(self):
        echo = realtime.Echo()
        now = learn(echo)
        echo.out(2000, now)
        for mic in (900, 1100, 1300, 1400):
            self.assertFalse(echo.user(mic, now), mic)

    def test_a_clear_user_voice_still_counts(self):
        echo = realtime.Echo()
        now = learn(echo)
        echo.out(2000, now)
        self.assertTrue(echo.user(1600, now))

    def test_a_headset_still_hears_a_real_word(self):
        echo = realtime.Echo()
        now = learn(echo, hers=2000, back=20)
        echo.out(2000, now)
        self.assertFalse(echo.user(25, now))
        self.assertTrue(echo.user(900, now))


if __name__ == '__main__':
    unittest.main()
