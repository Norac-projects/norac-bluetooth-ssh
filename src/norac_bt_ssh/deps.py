import importlib.util
import os
import shutil
import subprocess
import sys
import sysconfig

from . import ui

APT_PACKAGES = ["bluez", "dbus", "python3-pip"]

# module name -> (apt package or None, pip package)
PY_PACKAGES = {
    "bcrypt": ("python3-bcrypt", "bcrypt"),
    "dbus_fast": (None, "dbus-fast"),
}


def _have_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _apt_installed(pkg: str) -> bool:
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${Status}", pkg],
        capture_output=True, text=True,
    )
    return "install ok installed" in result.stdout


def check() -> dict:
    missing_apt = [p for p in APT_PACKAGES if not _apt_installed(p)]
    missing_pip = []
    for module, (apt_pkg, pip_pkg) in PY_PACKAGES.items():
        if _have_module(module):
            continue
        if apt_pkg and not _apt_installed(apt_pkg):
            missing_apt.append(apt_pkg)
        else:
            missing_pip.append(pip_pkg)
    return {"apt": missing_apt, "pip": missing_pip}


def install(missing: dict):
    if missing["apt"]:
        _install_apt(missing["apt"])
    remaining = [
        pip for module, (_, pip) in PY_PACKAGES.items()
        if pip in missing["pip"] and not _have_module(module)
    ]
    if remaining:
        _install_pip(remaining)


def _externally_managed() -> bool:
    """Debian 12+ / PEP 668 marks the system interpreter as off limits to pip."""
    marker = os.path.join(sysconfig.get_path("stdlib"), "EXTERNALLY-MANAGED")
    return os.path.exists(marker)


def _quiet_run(cmd: list[str], label: str):
    with ui.Spinner(label):
        result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout).strip().splitlines()[-6:]
        raise RuntimeError(label + " failed\n  " + "\n  ".join(tail))


def _install_apt(packages: list[str]):
    if not shutil.which("apt-get"):
        raise RuntimeError(
            "apt-get not found. Install these manually: " + ", ".join(packages)
        )
    env_cmd = ["env", "DEBIAN_FRONTEND=noninteractive"]
    _quiet_run(env_cmd + ["apt-get", "update"], "Refreshing package lists")
    _quiet_run(
        env_cmd + ["apt-get", "install", "-y", *packages],
        f"Installing {', '.join(packages)}",
    )


def _install_pip(packages: list[str]):
    cmd = [sys.executable, "-m", "pip", "install", "--no-input", *packages]
    if _externally_managed():
        cmd.append("--break-system-packages")
    _quiet_run(cmd, f"Installing {', '.join(packages)}")


def ensure(auto: bool = True) -> bool:
    missing = check()
    if not missing["apt"] and not missing["pip"]:
        print("  " + ui.ok("Everything needed is already here"))
        return True
    for pkg in missing["apt"] + missing["pip"]:
        print("  " + ui.warn(f"missing: {pkg}"))
    print()
    if not auto and not ui.confirm("Install them now?"):
        return False
    install(missing)
    remaining = check()
    if remaining["apt"] or remaining["pip"]:
        return False
    print("  " + ui.ok("Dependencies ready"))
    return True
