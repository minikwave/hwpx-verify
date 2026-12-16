# Contributing

Run `python -m unittest discover -v` with Python 3.10 or later. Use a small generated fixture. Include one accepted change and a nearby change that must be refused. Describe the supported layout and which facts are still unknown. Keep output free of document text and local paths.

Please never upload real forms, company data, signatures, seals or private URLs, including in issues. For a sensitive report use private GitHub reporting if enabled, or request a private channel without disclosing the issue publicly.

## Check your change

1. Run `python -m unittest discover -v` from the checkout. The default suite is offline and uses only the standard library. For locator changes, cover repeated amounts, ambiguous addresses and at least one rejected cell.
2. Verify that a candidate cannot be mistaken for a MATCH. Keep the locations schema separate from the comparison schema and avoid printing document identifiers in discovery.
3. With pip, setuptools 65+ and wheel already installed, run `python tools/check_install.py`. It builds a local wheel, installs it in a disposable virtual environment and checks all three entry points, the placement digest, Korean output and comparison exits 0, 1 and 2. It downloads nothing.
4. To prepare a local distribution when the optional build frontend is available, use `python -m build --no-isolation`. Check the wheel contents and test the source distribution in a clean directory. Publishing is a separate maintainer decision.

In your pull request include the Python version, platform, exact command, observed status and any compatibility limits. Share synthetic examples only. A change to the strict acceptance criteria requires an explanation of what was previously refused and why.
