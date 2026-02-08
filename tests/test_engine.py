import pytest
import subprocess
import sys
import os
from pathlib import Path
from py_dataonly import data_only

CASES_DIR = Path(__file__).parent / "cases"

# Robustness fix: Ensure subprocess knows where 'src' is
PROJECT_ROOT = Path(__file__).parent.parent
SRC_DIR = PROJECT_ROOT / "src"

def get_cases(prefix):
    return [f for f in CASES_DIR.glob(f"{prefix}*.py")]

@pytest.mark.parametrize("filepath", get_cases("valid"), ids=lambda p: p.name)
def test_valid_concepts(filepath):
    # SMUGGLING TEST
    context = {}
    if "injection" in filepath.name:
        context = {"ENV": "PROD", "VERSION": 2}
    elif "fstring" in filepath.name:
        context = {"name": "User"}

    result = data_only.load(str(filepath), context=context)
    
    if "injection" in filepath.name:
        assert result["service_id"] == "service-PROD-v2"
    elif "fstring" in filepath.name:
        assert result["greeting"] == "Hello User"
    else:
        assert isinstance(result, dict)

@pytest.mark.parametrize("filepath", get_cases("strict"), ids=lambda p: p.name)
def test_strict_policy_violations(filepath):
    with pytest.raises(data_only.StrictPolicyError):
        data_only.load(str(filepath))

@pytest.mark.parametrize("filepath", get_cases("safety"), ids=lambda p: p.name)
def test_safety_violations(filepath):
    with pytest.raises(data_only.SafetyViolation):
        data_only.load(str(filepath))

def test_poisoned_chalice_protection():
    """Verify that attempting to override context variables is now BLOCKED."""
    filepath = CASES_DIR / "warning_poison.py"
    # By default, load() protects keys found in the context
    context = {"MAX_RETRIES": 10}
    with pytest.raises(data_only.StrictPolicyError, match="Poison Attempt"):
        data_only.load(str(filepath), context=context)

def test_explicit_protected_names():
    """Verify that we can protect names even if they aren't in the current context."""
    filepath = CASES_DIR / "valid_math.py" 
    
    # Protect 'seconds_per_hour' specifically, as it exists in the file
    with pytest.raises(data_only.StrictPolicyError, match="Cannot override protected variable 'seconds_per_hour'"):
        data_only.load(str(filepath), protected_names=["seconds_per_hour"])

def test_cli_verification():
    """
    Test the 'Automation Pipeline' use case.
    We run the verifier as a separate process.
    We explicitly inject PYTHONPATH to ensure it finds the module.
    """
    valid_file = CASES_DIR / "valid_math.py"
    
    # Run: python -m py_dataonly verify ...
    cmd = [sys.executable, "-m", "py_dataonly", "verify", str(valid_file)]
    
    # Inject src/ into PYTHONPATH for the subprocess
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    
    process = subprocess.run(cmd, capture_output=True, text=True, env=env)
    assert process.returncode == 0
    assert "OK" in process.stdout

def test_cli_rejection():
    """Test that the CLI correctly rejects bad files."""
    bad_file = CASES_DIR / "strict_loop.py"
    cmd = [sys.executable, "-m", "py_dataonly", "verify", str(bad_file)]
    
    # Inject src/ into PYTHONPATH for the subprocess
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    
    process = subprocess.run(cmd, capture_output=True, text=True, env=env)
    
    assert process.returncode == 1
    assert "VIOLATION" in process.stderr
