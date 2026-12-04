"""One hash-locked bootstrap library, with financial/network denials throughout."""
from pathlib import Path

from ..qualify import digest


class BootstrapGuard:
    def __init__(self, library, sha256):
        self.library = Path(library)
        if (not self.library.is_absolute() or self.library.is_symlink()
                or self.library.resolve(strict=True) != self.library
                or not self.library.is_file() or digest(self.library) != sha256):
            raise ValueError("BOOTSTRAP_LIBRARY_IDENTITY")
        self.sha256 = sha256
        self.bootstrap = True
        self.loads, self.denied = [], []

    def close(self):
        self.bootstrap = False

    def audit(self, event, args):
        forbidden = event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.posix_spawn"}
        if event == "ctypes.dlopen" and args and args[0] is not None:
            if (self.bootstrap and type(args[0]) is str and args[0] == str(self.library)
                    and not self.library.is_symlink() and self.library.resolve(strict=True) == self.library
                    and digest(self.library) == self.sha256):
                self.loads.append(dict(path=args[0], sha256=self.sha256))
                return
            forbidden = True
        if forbidden:
            self.denied.append(event)
            raise RuntimeError("CONTROLLER_BOOTSTRAP_IO_DENIED: " + event)


class FinanceGuard:
    def __init__(self):
        self.denied = []

    def profile(self, frame, event, arg):
        name = getattr(arg, "__name__", "") if event == "c_call" else frame.f_code.co_name if event == "call" else ""
        if name in {"run_financial_account_v1", "from_financial_request", "run_financial_replay"}:
            self.denied.append(name)
            raise RuntimeError("CONTROLLER_FINANCIAL_CALL_NOT_AUTHORIZED")
