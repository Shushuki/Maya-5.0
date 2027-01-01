"""Echo without a headset, made levels only. No microphone is opened."""
import unittest
import conftest
import realtime
import sound_device
import voice


def learn(echo, hers=2000, back=500):
    now = 10.0
    for i in range(echo.LEARN):
        echo.out(hers, now + i * 0.02)
        echo.user(back, now + i * 0.02)
    return now + echo.LEARN * 0.02


class Echo(unittest.TestCase):
    def test_her_own_echo_is_not_taken_for_the_user(self):
        echo = realtime.Echo()
        now = learn(echo)
        echo.out(2000, now)
        self.assertFalse(echo.user(520, now))
        self.assertFalse(echo.user(700, now))

    def test_the_user_is_heard_over_the_echo(self):
        echo = realtime.Echo()
        now = learn(echo, back=500)
        echo.out(2000, now)
        self.assertTrue(echo.user(1600, now))

    def test_while_it_learns_a_loud_user_is_not_lost(self):
        echo = realtime.Echo()
        echo.out(2000, 1.0)
        self.assertTrue(echo.user(3000, 1.0))
        echo2 = realtime.Echo()
        echo2.out(2000, 1.0)
        self.assertFalse(echo2.user(400, 1.0))

    def test_a_headset_still_hears_a_quiet_word(self):
        echo = realtime.Echo()
        now = learn(echo, hers=2000, back=20)
        echo.out(2000, now)
        self.assertFalse(echo.user(25, now))
        self.assertTrue(echo.user(900, now))


class Hang(unittest.TestCase):
    def test_a_microphone_that_gives_sound_is_read(self):
        class Stream:
            read_available = 320
            def read(self, n):
                return (b'\x01\x00'*n, False)
        self.assertEqual(len(sound_device.piece(Stream())), 640)

    def test_a_microphone_that_hangs_does_not_wait_forever(self):
        class Stream:
            read_available = 0
            def read(self, n):
                raise AssertionError('a hung microphone must not be read')
        began = __import__('time').monotonic()
        with self.assertRaises(TimeoutError):
            sound_device.piece(Stream(), seconds=0.2)
        self.assertLess(__import__('time').monotonic()-began, 1.0)


class Devices(unittest.TestCase):
    def test_the_gone_microphone_is_told_only_as_a_log_line(self):
        text = voice.Voice.miss.__doc__ or ''
        src = __import__('pathlib').Path(voice.__file__).read_text(encoding='utf-8')
        self.assertIn('I keep trying to get it back.', src)
        self.assertIn('The {what} device is back.', src)
        self.assertNotIn('stage.say', src[src.find('def miss'):src.find('def back')])


if __name__ == '__main__':
    unittest.main()
