# Vendored PyYAML

`yaml/` is PyYAML 6.0.3's pure-Python package, copied unchanged from `lib/yaml/` in its sdist, so the scripts beside this folder run with python3 alone and nothing to `pip install`. Without the C extension, `cyaml.py` fails to import and PyYAML falls back to its Python loader, as it does on any install without libyaml. `PyYAML-LICENSE` is its MIT license.

Source: `pyyaml-6.0.3.tar.gz` from PyPI, sha256 `d76623373421df22fb4cf8817020cbb7ef15c725b9d5e45f17e189bfc384190f`.

skills-audit and skills-replay each hold a copy, since either can be installed alone. To upgrade, replace both `yaml/` folders from the new sdist and update the version and sha256 here and in the other copy's README.
