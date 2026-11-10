"""Host cleanup using only the new clock-successor inventory."""
from . import clock164_guard as owner
from .shared164_cleanup import main

if __name__=='__main__':raise SystemExit(main(runtime=owner))
