import subprocess
from pathlib import Path


def bash(command: str, cwd: str = "/tmp/agent-work") -> str:
    result = subprocess.run(
        command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=300
    )
    return (
        f"exit_code: {result.returncode}\n"
        f"--- stdout ---\n{result.stdout}\n"
        f"--- stderr ---\n{result.stderr}"
    )


def read_file(path: str) -> str:
    return Path(path).read_text()


def write_file(path: str, content: str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"wrote {len(content)} bytes to {path}"


def edit_file(path: str, old_string: str, new_string: str) -> str:
    p = Path(path)
    content = p.read_text()
    occurrences = content.count(old_string)
    if occurrences == 0:
        return f"error: old_string not found in {path}"
    if occurrences > 1:
        return f"error: old_string appears {occurrences} times in {path}; make it unique"
    p.write_text(content.replace(old_string, new_string))
    return f"edited {path}"


TOOL_SCHEMAS = [
    {
        "name": "bash",
        "description": "Execute a shell command and return combined stdout+stderr with exit code.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to run."},
                "cwd": {
                    "type": "string",
                    "description": "Working directory. Defaults to the shared agent work dir.",
                },
            },
            "required": ["command"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to the file."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file, creating parent directories as needed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to write to."},
                "content": {"type": "string", "description": "Full file contents."},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "edit_file",
        "description": "Replace old_string with new_string in a file. old_string must appear exactly once.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File to edit."},
                "old_string": {"type": "string", "description": "Exact text to replace."},
                "new_string": {"type": "string", "description": "Replacement text."},
            },
            "required": ["path", "old_string", "new_string"],
        },
    },
]


_DISPATCH = {
    "bash": bash,
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
}


def execute_tool(name: str, tool_input: dict) -> str:
    fn = _DISPATCH.get(name)
    if fn is None:
        return f"error: unknown tool {name}"
    try:
        return fn(**tool_input)
    except Exception as e:
        return f"error: {type(e).__name__}: {e}"
