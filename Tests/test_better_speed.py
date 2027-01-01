"""Speed of work before she speaks, and a 3 pretend-hour run. Offline."""
import asyncio
import os
import time
import tracemalloc
import unittest
import conftest
import conversation
import running_jokes
import show_bits
import show_memory
import show_plan


def open_files():
    try:
        return len(os.listdir('/proc/self/fd'))
    except OSError:
        return 0


class Speed(unittest.TestCase):
    def test_cached_subjects_are_faster_than_a_fresh_read(self):
        show_bits._MORE = None
        t0 = time.perf_counter()
        for _ in range(40):
            show_bits._MORE = None
            show_bits.more_questions()
        cold = time.perf_counter() - t0
        t1 = time.perf_counter()
        for _ in range(40):
            show_bits.more_questions()
        warm = time.perf_counter() - t1
        self.assertLess(warm, cold)
        self.assertEqual(len(show_bits.more_questions()), 200)

    def test_plan_and_next_stay_quick(self):
        t0 = time.perf_counter()
        plan = show_plan.Plan()
        item = plan.next([], 0)
        dt = time.perf_counter() - t0
        self.assertIsNotNone(item)
        self.assertLess(dt, 0.2)


class Hours(unittest.TestCase):
    def tearDown(self):
        conversation.clear(); show_memory.clear(); running_jokes.clear()
        show_memory.clear()
        running_jokes.clear()

    def test_three_pretend_hours_keep_memory_files_and_tasks_bounded(self):
        conversation.clear(); show_memory.clear(); running_jokes.clear()
        show_memory.clear()
        running_jokes.clear()
        tracemalloc.start()
        before_files = open_files()
        before_mem = tracemalloc.get_traced_memory()[0]
        plan = show_plan.Plan()
        now = 0.0
        steps = 0
        # 3 hours, one step every 15 pretend seconds
        while now < 3 * 3600:
            who = f'Viewer{steps % 90}'
            show_memory.note(who, f'why is subject {steps % 40} like that?')
            if steps % 20 == 0:
                running_jokes.note(f'the goose owned path {steps % 7} again')
            item = plan.next([], now)
            if item:
                item.said('A short line about the subject.', now)
            if steps % 50 == 0:
                self.assertLessEqual(len(show_memory._rows), show_memory.MOST)
                self.assertLessEqual(len(running_jokes._jokes), 12)
            now += 15
            steps += 1
        after_files = open_files()
        after_mem = tracemalloc.get_traced_memory()[0]
        tracemalloc.stop()
        self.assertEqual(steps, 720)
        self.assertLessEqual(len(show_memory._rows), show_memory.MOST)
        self.assertLessEqual(len(running_jokes._jokes), 12)
        self.assertLessEqual(after_files, before_files + 4)
        # A leak of many megabytes would show here. The bound is wide on purpose.
        self.assertLess(after_mem - before_mem, 8_000_000)
        pending = [t for t in asyncio.all_tasks() if not t.done()] if _loop_running() else []
        self.assertEqual(pending, [])
        conversation.clear(); show_memory.clear(); running_jokes.clear()
        self.assertEqual(show_memory.asked('Viewer1'), [])
        self.assertIsNone(running_jokes.due())


def _loop_running():
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


if __name__ == '__main__':
    unittest.main()
