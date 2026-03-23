import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

def run_one_test_in_subprocess(*, code: str, function_name: str, test_input: dict[str, Any], timeout_seconds: int = 2) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        (td_path / "payload.json").write_text(json.dumps(test_input))

        runner_py = td_path / "runner.py"
        runner_py.write_text(
            code
            + "\n\n"
            + "import json\n"
            + "from pathlib import Path\n"
            + "payload = json.loads(Path('payload.json').read_text())\n"
            + f"fn = {function_name}\n"
            + "try:\n"
            + "    out = fn(**payload)\n"
            + "    print(json.dumps({'ok': True, 'value': out}, default=str))\n"
            + "except Exception as e:\n"
            + "    et = type(e).__name__\n"
            + "    em = str(e)\n"
            + "    print(json.dumps({'ok': False, 'error_type': et, 'error_message': em, 'error': f'{et}: {em}'}, default=str))\n"
        )

        try:
            p = subprocess.run(
                ["python", str(runner_py)],
                cwd=str(td_path),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error_type": "TimeoutError", "error_message": f"Timeout after {timeout_seconds}s", "error": f"TimeoutError: Timeout after {timeout_seconds}s"}

        stdout = (p.stdout or "").strip()
        if not stdout:
            stderr = (p.stderr or "").strip()
            return {"ok": False, "error_type": "RunnerError", "error_message": f"No output. stderr={stderr[:400]}", "error": f"RunnerError: No output. stderr={stderr[:400]}"}

        last = stdout.splitlines()[-1]
        try:
            return json.loads(last)
        except Exception:
            return {"ok": False, "error_type": "RunnerError", "error_message": f"Bad runner output: {last[:400]}", "error": f"RunnerError: Bad runner output: {last[:400]}"}