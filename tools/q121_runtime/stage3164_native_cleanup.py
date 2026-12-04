"""Explicit Stage3 configuration of the existing host-verified cleanup owner."""
from . import stage2164_native_cleanup as shared
from . import stage3164_native_guard as owner


def main():
    shared.owner=owner
    return shared.main()


if __name__=='__main__':raise SystemExit(main())
