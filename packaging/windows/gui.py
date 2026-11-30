"""Windowless entry point for the frozen Windows executable."""

from endfield_helper.app.launcher import main

if __name__ == "__main__":
    raise SystemExit(main())
