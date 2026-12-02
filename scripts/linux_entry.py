import sys

if __name__ == "__main__":
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        from echoscope.presentation.cli import main
    else:
        from echoscope.presentation.web import main
    main()
