# Claude's fourth review of `codex/maya-avatar-performance` (d1d3b72)

2 January 2027. Tested in a throwaway folder. Nothing installed, nothing merged into main, no stream.

**In short: accepted.** Everything from reviews 1 to 3 is done. Nothing is left that has to be changed before a private test on Robin's PC.

## Tried again

| What | Result |
|---|---|
| Brain change, Ollama needs 0, 0.05, 0.5 and 2 s to let go | All right now |
| Small brain in for a game, and back | Right, also when only the way back is slow |
| The unload takes longer than the limit at the end of a game | She says so, tries again after 30 s, and the old brain is back |
| Faces on a real VTube Studio model without expressions | Work, without writing into the model. The mouth keeps its own movement. Shocked and blush are weak on this model |
| Zoom and height | Work. 260 % and height -120 % show head and body well, in both shapes |
| Setup from the real source, and rollback | 7 of 7 tests, with the real source tree |
| `.venv` in the two `.cmd` files | Read, right |

## Small, can wait

- When the old brain can not be loaded at all any more, she tries every 30 seconds for ever, and unloads the small brain each time. Three tries and then a message would be better.
- The start values for the height could be -120 with a zoom of 260, with a button "Head and shoulders".

## Tests

All suites passed with both branches together, except:
- test_live_show: its 4 known errors of this Linux computer.
- test_learning: 2 failures under load, 45 of 45 alone. Known.
- test_maya61: one failure once, by chance. Not from ChatGPT: now and then she is dry on purpose and answers with one word, and my test did not allow that. The test is repaired.
- 16 of the 27 in `test_avatar_performance` can not run here, they need the real aiohttp. I tried the brain part of them in another way, see above.

Still only Robin's PC can show: a real change of model, Lumi Spark with the lips, Edge behind a game, OBS, LIVE Studio, and how much of the card it takes.
