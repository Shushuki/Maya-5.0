# ComfyUI workflows for Jarvis

Jarvis runs the workflows in this folder with your own prompt. He looks for `flux_9x16.json` unless you name another file.

## What is here now

`flux_9x16.json` makes a picture of 1088 x 1920 with FLUX.2 [klein] 4B, a free model that you may also use commercially (Apache 2.0). It takes about 25 seconds on the RX 7800 XT, and a little longer for the first one.

`hud_theme_api.json` is the same model with a lying picture of 1920 x 1088. Jarvis paints the backgrounds of his themes with it.

ComfyUI is in `C:\Jarvis\ComfyUI`. Jarvis starts it by himself when he needs it, in a small window in the taskbar. You can close that window whenever he is not making something. To use this ComfyUI yourself, open http://127.0.0.1:8288 while it runs. The ComfyUI desktop app is a separate program with its own models. Jarvis does not use it.

Do not use `run_amd_gpu_enable_dynamic_vram.bat`. In our test on this PC, it gave pictures with broken colours.

## Pictures and videos by voice

"Draw a wolf in the snow" uses `image_workflow_api.json` and "Create a video of a wolf running" uses `video_workflow_api.json`. The files go to the folder `outputs`, next to Start.cmd. You can replace both with an export of your own, with the same name. For a video that starts from a picture, the workflow needs a **Load Image** node or a node such as **Wan22ImageToVideoLatent**.

`video_workflow_api.json` uses Wan 2.2 TI2V 5B with FastWan, both free with the Apache 2.0 licence. `wan2.2_ti2v_5B_fastwan_fp8_scaled.safetensors` was made on this PC from the two downloaded files, `wan2.2_ti2v_5B_fp16.safetensors` and `Wan2_2_5B_FastWanFullAttn_lora_rank_128_bf16.safetensors`, because the large file needs more memory than this PC can spare.

## Maya Chronicles

`maya_avatar_api.json` paints Maya in a new place, from her portrait. It is the model of `flux_9x16.json` with a Load Image node in front. You can replace it with an export of your own that has a Load Image node and a prompt.

## Use another workflow

1. Open the page of ComfyUI.
2. Open a workflow and run it once. If ComfyUI cannot make a picture with it, Jarvis cannot either.
3. Set the size to a standing picture, 9:16. For Flux, 768 x 1344 works well. The short videos enlarge it to 1080 x 1920.
4. Open the menu and choose **File**, then **Export (API)**. Newer versions call it **Export Workflow (API)**.
5. Save the file in this folder. With the name `flux_9x16.json` it takes the place of the present one, so keep a copy of that first.

**The normal Save does not work here.** It makes another kind of file. Jarvis tells you when he gets one.

If you do not see Export (API), search for "dev mode" in the settings of ComfyUI and switch it on. Older versions hide the choice until then, and call it **Save (API Format)**.

## What Jarvis changes

- **The prompt.** He starts at the sampler and follows its `positive` line back to the text node (`CLIPTextEncode`). The negative prompt stays as you wrote it.
- **The seed.** Every `seed` and `noise_seed` gets a new number, so each picture is different.

The model, size, steps, LoRAs and everything else stay as you exported them.

If he says that he cannot find the positive prompt, give that text node a title with the word `Positive` in ComfyUI, and export again.

## What the workflow needs

- A **Save Image** or **Save Video** node at the end.
- Models that fit in 16 GB. For Flux, choose an fp8 or GGUF version.

## More workflows

Put as many files here as you like, and name one: "Make a picture of a lighthouse with the workflow sdxl_9x16."

The short videos always use `flux_9x16.json`. If that workflow makes video, they use its clips. If it makes pictures, the camera moves slowly over each picture.

## Memory on the graphics card

Before each job, Jarvis takes the Ollama models off the graphics card. Afterwards he asks ComfyUI to empty it again. His first answer after that takes a few seconds longer, because his own model has to load.

Pictures you ask for are saved in `C:\Jarvis\Comfy_Output`.
