"""Checks the flashing scripts without any hardware. Only common.ps1 is loaded,
and no function that starts OpenOCD is called."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

FLASH = Path(__file__).parents[1] / "flash"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="PowerShell 5.1")

LOCKED = "Device ID (PDID) = 0x10012008 (expected ...)\nCONFIG0 = 0xf8affffc\n"
OPEN = LOCKED.replace("0xf8affffc", "0xf8affffe")
BLANK = LOCKED.replace("0xf8affffc", "0xffffffff")


def ps(code):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-Command", ". '%s'; %s" % (FLASH / "common.ps1", code)],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_scripts_parse():
    code, out = ps("Get-ChildItem '%s' -Filter *.ps1 | %% { $e = $null; [void][Management.Automation."
                   "Language.Parser]::ParseFile($_.FullName, [ref]$null, [ref]$e); $e }" % FLASH)
    assert code == 0 and not out.strip(), out


def test_no_script_can_erase():
    for f in FLASH.glob("*.ps1"):
        text = f.read_text()
        assert not re.search("NUC_ERASE_CONFIRM|ERASE-NUC120|chip_erase", text), f.name


@pytest.mark.parametrize("name, check, erase_log, backup, ok", [
    ("locked", LOCKED, None, True, False),
    ("open, no backup", OPEN, None, False, False),
    ("open with backup", OPEN, None, True, True),
    ("blank after erase", BLANK, "Config words are blank (LOCK ...)", False, True),
    ("blank, no erase log", BLANK, None, False, False),
    ("wrong chip", BLANK.replace("0x10012008", "0x10012000"), "Config words are blank", True, False),
    ("no lock state", "Device ID (PDID) = 0x10012008\n", None, True, False),
    ("no check", None, None, True, False),
])
def test_gate_before_flashing(tmp_path, name, check, erase_log, backup, ok):
    if check:
        (tmp_path / "nuc120_check.txt").write_text(check)
    if erase_log:
        (tmp_path / "nuc120_erase.txt").write_text(erase_log)
    if backup:
        (tmp_path / "compared-ok.txt").write_text("x")
    code, out = ps("Assert-ReadyToFlash '%s' '%s'; 'PASSED'" % (tmp_path, tmp_path))
    assert ("PASSED" in out) is ok, out


def test_old_check_is_refused(tmp_path):
    f = tmp_path / "nuc120_check.txt"
    f.write_text(OPEN)
    (tmp_path / "compared-ok.txt").write_text("x")
    code, out = ps("(Get-Item '%s').LastWriteTime = (Get-Date).AddHours(-1); "
                   "Assert-ReadyToFlash '%s' '%s'; 'PASSED'" % (f, tmp_path, tmp_path))
    assert "PASSED" not in out and "30 minutes" in out


def test_wrong_checksum_is_refused(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"not the firmware")
    code, out = ps("Test-FileHash '%s' ('0' * 64); 'PASSED'" % f)
    assert "PASSED" not in out and "Wrong checksum" in out


def test_openocd_wrapper_with_a_stand_in(tmp_path):
    """Arguments with spaces arrive whole, the working folder is right and only
    the log path comes back. A small Python script takes OpenOCD's place."""
    (tmp_path / "logs").mkdir()
    fake = tmp_path / "fake.py"
    fake.write_text("import os, sys, json\n"
                    "open(sys.argv[-1], 'w').write(json.dumps([os.getcwd()] + sys.argv[1:]))\n"
                    "print('noise on stdout')\n")
    code, out = ps(
        "$Vendor = '{0}'; $Logs = '{0}\\logs'; "
        "function Fake {{ & '{1}' '{2}' @args }}; $OpenOcd = '{0}\\logs'; "
        "Set-Alias -Name '{0}\\logs' -Value Fake; "
        "$r = Invoke-OpenOcd @('-c', 'set A b/c', '-f', 'x.tcl') 'l.txt'; "
        "'RETURNED ' + @($r).Count + ' ' + $r".format(tmp_path, sys.executable, fake))
    assert "RETURNED 1 %s\\logs\\l.txt" % tmp_path in out, out
    import json
    cwd, *args = json.loads((tmp_path / "logs" / "l.txt").read_text())
    assert Path(cwd) == tmp_path
    assert args == ["-f", "interface/cmsis-dap.cfg", "-c", "transport select swd", "-f",
                    "target/numicro.cfg", "-c", "set A b/c", "-f", "x.tcl", "-l", "logs/l.txt"]
