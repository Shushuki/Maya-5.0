How python\models\hey_maya.onnx was made (25 December 2026). Not needed to run Maya.

gen.py    lets many Microsoft voices say "Hey Maya", the old name and ordinary sentences
prep.py   mixes them with other sound and turns them into numbers for openWakeWord (run it for part 0 to 3 of 4)
prep2.py  the same for "Hey Maya, what time is it?" in one breath
train.py  trains the small model and writes final.onnx, which became hey_maya.onnx

WAKE_THRESHOLD in .env: higher than 0.55 means fewer false starts, lower means she hears her name sooner.
