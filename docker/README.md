# The OpenMontage stack, in containers

## Why

The host used to carry all of this:

| On the host | Now |
|---|---|
| a 24 GB ComfyUI checkout with its own `.venv` and torch build | a container image + the models, mounted read-only |
| the Backlot board, as a host python process | a container |
| a node toolchain and a browser daemon per render | inside the pipeline container |
| a console window for every one of those | nothing |

The GPU is passed through, so the renders are the same renders - just
not your problem any more.

## The models

The Wan 2.2 TI2V-5B checkpoints are ~24 GB and they are **not** copied
into the image. They are bind-mounted read-only from wherever they
already live:

```yaml
- "${COMFYUI_MODELS:-C:/repos/nico/comfyui-wan22/ComfyUI/models}:/root/ComfyUI/models:ro"
```

Read-only means the container cannot modify them, and a bind mount
means there is no second 24 GB copy. Point `COMFYUI_MODELS` somewhere
else - or at a named volume - and nothing else moves.

Everything the container *writes* (output, input, temp, the user's
settings) lives on named volumes, so the host tree stays clean.

## Running it

```bash
# one-time: build the images
docker compose -f docker/compose.yaml build

# free the ports, then start the containers
python scripts/docker_stack.py up --stop-host

# what is running where
python scripts/docker_stack.py status

# follow the logs
python scripts/docker_stack.py logs

# back to the old way
python scripts/docker_stack.py down
python scripts/docker_stack.py start-host
```

The host services and the containers want the **same ports** (8188 for
ComfyUI, 4750 for the board), so exactly one of them can hold them at
a time. `docker_stack.py` makes that switch explicit instead of leaving
it to a "port already in use" error at 2am.

## Running the pipeline in a container

The `pipeline` service is on the `tools` profile, so it does not start
with the stack:

```bash
docker compose -f docker/compose.yaml --profile tools run --rm pipeline \
    python scripts/prepare_assets_chibi.py
```

Inside the compose network, ComfyUI is `http://comfyui:8188`, not
`localhost`. The service sets `COMFYUI_SERVER_URL` for you.

The repository is bind-mounted, so the container and the host always
see the same tree.

## The console windows

Three separate things allocated a console on Windows and opened a
window:

- `detach.py` starts the services with `DETACHED_PROCESS`, so when
  ComfyUI's `main.py` spawns its own child, that child has no console
  to inherit and Windows allocates one;
- `cleanup_bg.py` shelled out to `powershell.exe` from a console-less
  parent;
- the agent harness runs each shell command as `pwsh.exe
  -NonInteractive -Command`, which also allocates one.

Every helper this repo spawns now uses `CREATE_NO_WINDOW`. A watchdog
hides the ones that get allocated anyway:

```bash
python scripts/console_watchdog.py --daemon   # start it (detached)
python scripts/console_watchdog.py --status
python scripts/console_watchdog.py --stop
```

The rule it applies: a console window whose **title is an absolute path
to an executable** is a console something allocated behind your back. A
terminal you opened has a human title - `claude`, `PowerShell`, a
project name - and is never touched.

It also reaps what the pipeline leaks: the browser daemon a HyperFrames
render leaves behind for five minutes, and a `playwright install` that
gets stuck for hours.

## GPU

The compose file asks for `gpus: all`, which uses Docker's NVIDIA
runtime. Verified on this machine:

```
$ docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
|   0  NVIDIA GeForce RTX 3060  On  |  12288MiB |
```

The base image is `cu130` because the host ran `torch 2.14.1+cu130` -
the same CUDA major version, so the same checkpoints load without a
surprise conversion on the first render.

ComfyUI-GGUF is pinned to the exact commit the host used
(`6ea2651`), so the node names in the workflow graph still resolve.
