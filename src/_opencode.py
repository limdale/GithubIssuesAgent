import subprocess
import sys
from pathlib import Path


def run_opencode(agent: str, model: str, prompt: str, cwd: str, timeout: int = 3600) -> str:
    """Run `opencode run` with live tee of output. Returns full stdout.

    Streams the subprocess output prefixed with the agent name so you can watch
    it in real time. Raises RuntimeError with the captured output on non-zero
    exit.
    """
    abs_cwd = str(Path(cwd).resolve())
    print(f"[{agent}] starting  model={model}  cwd={abs_cwd}", flush=True)

    process = subprocess.Popen(
        ["opencode", "run", prompt, "--auto", "--model", model, "--dir", abs_cwd],
        cwd=abs_cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    output_lines: list[str] = []
    assert process.stdout is not None
    for line in process.stdout:
        sys.stdout.write(f"[{agent}] {line}")
        sys.stdout.flush()
        output_lines.append(line)

    process.wait(timeout=timeout)
    stdout = "".join(output_lines)

    print(f"[{agent}] finished  exit={process.returncode}", flush=True)

    if process.returncode != 0:
        raise RuntimeError(
            f"{agent}: opencode exited {process.returncode}\n"
            f"--- output ---\n{stdout}"
        )

    return stdout
