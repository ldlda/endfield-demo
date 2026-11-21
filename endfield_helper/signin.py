"""Compatibility entry point for existing akef-signin scheduled tasks."""

from endfield_helper.browser_workflow import main

__all__ = ["main"]

if __name__ == "__main__":
    raise SystemExit(main())
