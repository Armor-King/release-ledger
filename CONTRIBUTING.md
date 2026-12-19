# Contributing

Start with a minimal reproduction on Python 3.12. Install the package and dev.txt in a clean environment, then run make check. The verify.sh script adds integration checks and builds a wheel. Docker or Helm may be required. Never run a failure experiment against a shared environment.

For performance work, include raw observations, environment, sampling method and regressions. Explain any change to existing interfaces and how to roll it back. Exclude credentials, identifying hostnames, production records and private logs.
