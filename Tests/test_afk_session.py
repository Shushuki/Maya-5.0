"""The away stretch is kept, and later questions use the lines that were really said."""
import time
import types
import unittest
from unittest.mock import AsyncMock, patch
import conftest
import conversation
import hosting
import stage

def turn(who, text, at):
    return types.SimpleNamespace(who=who, text=text, at=at)

class Away(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import registry
        registry.discover()
    def tearDown(self):
        hosting.clear()
        conversation.turns.clear()

    def test_afk_and_return_as_people_type_them(self):
        for said in ("I am going afk.", "Im going AFK!", "I'll be afk", "gonna go afk", "I am gonna go afk"):
            self.assertEqual(hosting.parse(said, True), ('away', 0), said)
        hosting.begin()
        for said in ("Im back", "I am back.", "ok im back"):
            self.assertEqual(hosting.parse(said, True), ('back', 0), said)

    def test_the_break_stays_after_return_and_answers_from_the_record(self):
        alone = hosting.begin()
        rows = [
            turn('Robin', 'I am going afk', alone.since),
            turn('Kettlebee', 'my cat fell off the couch and pretended it was on purpose', alone.since),
            turn('', 'A cat that pretends is already winning.', alone.since),
            turn('Mossy', 'Do you prefer rain or snow?', alone.since),
            turn('', 'Rain. I like hearing it on the windows.', alone.since),
        ]
        conversation.turns.clear()
        conversation.turns.extend(rows)
        hosting.end()
        self.assertIsNotNone(hosting.session())
        self.assertTrue(hosting.asks('who was your favourite interaction'))
        self.assertTrue(hosting.asks('who wrote while I was away'))
        self.assertTrue(hosting.asks('what did you talk about'))
        self.assertTrue(hosting.asks('what happened while I was away'))
        for ordinary in ("what's your favourite colour?", "what is your favourite soup?", "what did you think of garlic bread?", "what happened in the game?", "do you remember garlic bread?", "why is chat silent?", "that is exactly right"):
            self.assertFalse(hosting.asks(ordinary), ordinary)
        import sys, registry
        from unittest.mock import patch
        registry.discover()
        plugin = sys.modules['jarvis_plugin_maya_host']
        with patch.object(plugin, '_shows', return_value=True):
            self.assertEqual(plugin.parse('was the whole stream silent?')[0], 'host_recall')
            self.assertEqual(plugin.parse('quote Kettlebee exactly')[0], 'host_recall')
            self.assertIsNone(plugin.parse("what's your favourite colour?"))
            self.assertIsNone(plugin.parse('what did you think of garlic bread?'))
        names = hosting.recall('who was your favourite interaction', stage.name)
        quote = hosting.recall('quote Kettlebee exactly', stage.name)
        silent = hosting.recall('was the stream silent? nothing happened?', stage.name)
        again = hosting.recall('what happened while I was away', stage.name)
        self.assertIn('Kettlebee', names)
        self.assertIn('Mossy', names)
        self.assertIn('my cat fell off the couch', quote)
        self.assertIn('not silent', silent.lower())
        self.assertIn('Kettlebee', silent)
        self.assertIn('Rain. I like hearing it on the windows.', again)
        self.assertLess(again.index('Kettlebee'), again.index('Mossy'))
        self.assertNotIn('Lisbon', names + quote + silent + again)
        self.assertEqual([row.who for row in hosting.session().events], ['Robin', 'Kettlebee', '', 'Mossy', ''])
        self.assertTrue(all(row.at==alone.since for row in hosting.session().events))

    def test_an_empty_break_admits_it_and_invents_nothing(self):
        hosting.begin()
        conversation.turns.clear()
        hosting.end()
        said = hosting.recall('quote that exact line', stage.name)
        self.assertIn('no recorded', said.lower())
        self.assertNotIn('Kettlebee', said)
        self.assertNotIn('“', said)

    def test_later_talk_does_not_rewrite_the_break(self):
        alone = hosting.begin()
        conversation.turns.clear()
        conversation.turns.append(turn('Kettlebee', 'hi, first time here', alone.since))
        conversation.turns.append(turn('', 'Then stay. I will do the talking.', alone.since))
        hosting.end()
        conversation.turns.append(turn('', 'Now I control the music.', time.monotonic()))
        said = hosting.recall('what did you talk about', stage.name)
        self.assertIn('first time here', said)
        self.assertNotIn('music', said)

class Recap(unittest.IsolatedAsyncioTestCase):
    def tearDown(self):
        hosting.clear()
        conversation.turns.clear()

    async def test_return_then_follow_up_does_not_claim_silence(self):
        import sys, registry
        registry.discover()
        plugin = sys.modules['jarvis_plugin_maya_host']
        alone = hosting.begin()
        conversation.turns.clear()
        conversation.turns.extend([
            turn('Kettlebee', 'I burned the garlic. again', alone.since),
            turn('', 'Garlic has one job and still fails.', alone.since),
        ])
        with patch.object(stage, 'ask', AsyncMock(side_effect=OSError)):
            first = await plugin.host_back()
            follow = await plugin.host_recall('was the whole stream silent?')
            quote = await plugin.host_recall('quote Kettlebee')
        self.assertIn('Kettlebee', first)
        self.assertIn('not silent', follow.lower())
        self.assertIn('I burned the garlic. again', quote)
        self.assertNotIn('Nothing happened', follow)
        self.assertTrue(hosting.session())
