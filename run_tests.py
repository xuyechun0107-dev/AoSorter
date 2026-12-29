"""Run unit tests without discovering or pairing with physical devices."""
import os
from pathlib import Path
import sys
import tempfile
import unittest


async def offline(*args, **kwargs):
    raise ConnectionRefusedError("offline test")


async def no_routes(**kwargs):
    if False:
        yield


def main():
    root = Path(__file__).resolve().parent
    os.chdir(root)
    sys.path.insert(0, str(root / "src"))
    with tempfile.TemporaryDirectory() as tmp:
        for key in ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
            os.environ[key] = tmp
        os.environ.update(HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1",
                          NO_PROXY="localhost,127.0.0.1")
        import device
        device.list_devices = device.create_using_usbmux = device.create_using_mobdev2 = offline
        device.get_mobdev2_lockdowns = no_routes
        suite = unittest.defaultTestLoader.discover("tests")
        return not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
